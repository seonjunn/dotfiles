#!/usr/bin/env bash

# Recover SSH_AUTH_SOCK when sudo has stripped it from the environment.
# On Linux, walks /proc looking for a live agent socket in SUDO_USER's processes.
# On macOS, sudo typically preserves it via env_keep so this is a no-op.
recover_ssh_auth_sock() {
  [ -n "${SSH_AUTH_SOCK:-}" ] && return 0
  [ -z "${SUDO_USER:-}" ] && return 0
  [ "$(id -u)" -eq 0 ] || return 0
  [ "$(uname -s)" = "Linux" ] || return 0
  local pid sock
  for pid in $(pgrep -u "$SUDO_USER" 2>/dev/null); do
    sock=$(tr '\0' '\n' < "/proc/$pid/environ" 2>/dev/null \
           | grep '^SSH_AUTH_SOCK=' | head -1 | cut -d= -f2-) || true
    if [ -n "$sock" ] && [ -S "$sock" ]; then
      export SSH_AUTH_SOCK="$sock"
      return 0
    fi
  done
}

setup_init_env() {
  [ "$(uname -s)" = "Linux" ] && export DEBIAN_FRONTEND=noninteractive

  OS=$(uname -s)
  ARCH=$(uname -m)
  export OS ARCH

  TARGET_USER="${SUDO_USER:-${USER:-$(id -un)}}"
  if [ -n "${SUDO_USER:-}" ] && [ "$(id -u)" -eq 0 ]; then
    TARGET_HOME="$(eval echo "~$SUDO_USER")"
  else
    TARGET_HOME="$HOME"
  fi

  # Point HOME at the real user so every tool (git, nvm, cargo, …) uses
  # the right home directory.  We still run as uid 0 for privilege.
  export HOME="$TARGET_HOME"

  SETUP_HOME="$TARGET_HOME"
  SETUP_DOTFILES_DIR="${DOTFILES_DIR:-$SETUP_HOME/.dotfiles}"
  export TARGET_USER TARGET_HOME SETUP_HOME SETUP_DOTFILES_DIR

  [ -d "$SETUP_HOME/.local/bin" ] && export PATH="$SETUP_HOME/.local/bin:$PATH"
  NVM_DIR="${NVM_DIR:-$SETUP_HOME/.nvm}"
  # Home Manager machines get node from Nix and set NPM_CONFIG_PREFIX, which nvm refuses (exit 11)
  if [ -s "$NVM_DIR/nvm.sh" ] && ! hm_active; then
    . "$NVM_DIR/nvm.sh"
    export NVM_DIR
  fi
  [ -f "$SETUP_HOME/.cargo/env" ] && . "$SETUP_HOME/.cargo/env"

  HAS_SUDO=false
  [ -n "${SUDO_USER:-}" ] && HAS_SUDO=true
  export HAS_SUDO

  recover_ssh_auth_sock

  SECTION=""
  trap '[ -n "${SECTION:-}" ] && echo "[fail] $SECTION"' ERR
}

run() {
  if [ "$DRY_RUN" = true ]; then
    if [ $# -eq 1 ]; then
      echo "  $1"
    else
      printf ' '
      printf ' %q' "$@"
      printf '\n'
    fi
  elif [ "$VERBOSE" = true ]; then
    if [ $# -eq 1 ]; then
      eval "$1"
    else
      "$@"
    fi
  else
    if [ $# -eq 1 ]; then
      eval "$1" >/dev/null
    else
      "$@" >/dev/null
    fi
  fi
}

# Run a command as the target (non-root) user when invoked via sudo.
# Used for commands that create files in the user's home (git, etc.)
# so they are owned by the user, not root.  HOME is already set globally;
# SSH_AUTH_SOCK is forwarded so SSH uses the user's agent.
as_user() {
  if [ -n "${SUDO_USER:-}" ] && [ "$(id -u)" -eq 0 ]; then
    local env_args=("HOME=$HOME")
    [ -n "${SSH_AUTH_SOCK:-}" ] && env_args+=("SSH_AUTH_SOCK=$SSH_AUTH_SOCK")
    sudo -u "$TARGET_USER" env "${env_args[@]}" "$@"
  else
    "$@"
  fi
}

# Like as_user but wrapped in run() for dry-run / verbose support.
run_as_user() {
  if [ -n "${SUDO_USER:-}" ] && [ "$(id -u)" -eq 0 ]; then
    local env_args=("HOME=$HOME")
    [ -n "${SSH_AUTH_SOCK:-}" ] && env_args+=("SSH_AUTH_SOCK=$SSH_AUTH_SOCK")
    run sudo -u "$TARGET_USER" env "${env_args[@]}" "$@"
  else
    run "$@"
  fi
}


# A file is owned by Home Manager when it is a link into the Nix store. Setup leaves those alone.
hm_owns() {
  case "$(readlink "$1" 2>/dev/null || true)" in
    /nix/store/*) return 0 ;;
  esac
  return 1
}
# Home Manager is in use on this machine (it then installs the CLI tools, not apt or brew).
hm_active() { [ -e "$SETUP_HOME/.local/state/nix/profiles/home-manager" ]; }

section() { SECTION="$1"; echo "[....] $1"; }
ok() { echo "[ ok ] $SECTION"; SECTION=""; }
skip() { echo "[skip] $1"; SECTION=""; }

refresh_brew_path() {
  [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
  [ -x /usr/local/bin/brew ] && eval "$(/usr/local/bin/brew shellenv)"
}

ensure_brew() {
  if command -v brew &>/dev/null; then
    return 0
  fi

  run "NONINTERACTIVE=1 /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""

  if [ "$DRY_RUN" = false ]; then
    refresh_brew_path
    command -v brew &>/dev/null
  fi
}

has_all_commands() {
  local cmd
  for cmd in "$@"; do
    if ! command -v "$cmd" &>/dev/null; then
      return 1
    fi
  done
  return 0
}

prune_stale_dotfile_symlinks() {
  local scan_dirs=(
    "$SETUP_HOME"
    "$SETUP_HOME/.config"
    "$SETUP_HOME/.ipython"
    "$SETUP_HOME/.claude"
    "$SETUP_HOME/.codex"
    "$SETUP_HOME/.agents"
  )
  local dir link target
  for dir in "${scan_dirs[@]}"; do
    [ -d "$dir" ] || continue
    while IFS= read -r -d '' link; do
      target="$(readlink "$link")"
      if [[ "$target" == "$SETUP_DOTFILES_DIR"* ]] && [ ! -e "$target" ]; then
        echo "[prune] Removing stale symlink: $link -> $target"
        rm -f "$link"
      fi
    done < <(find "$dir" -maxdepth 1 -type l -print0 2>/dev/null)
  done
}

link_shared_skills() {
  local target_dir="$1"
  run rm -rf "$target_dir"
  run ln -sf "$SETUP_DOTFILES_DIR/config/agents/skills" "$target_dir"
}

# The global rules every agent reads (config/agents/global.md) at $1: ~/.claude/CLAUDE.md or ~/.codex/AGENTS.md.
# This repo is public, so a few lines are in a private file that infra copies to ~/.claude/rules/private.md. A file
# that is there already may be the older whole version: without the private file, linking over it would lose those
# lines, so it stays until the private file is there, and is then moved aside, never overwritten.
link_global_rules() {
  local src="$SETUP_DOTFILES_DIR/config/agents/global.md" dst="$1"
  [ "$dst" -ef "$src" ] && return 0
  if [ -e "$dst" ] && [ ! -e "$SETUP_HOME/.claude/rules/private.md" ]; then
    echo "  $dst stays: ~/.claude/rules/private.md is not here yet"
    return 0
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    run mv -n "$dst" "$dst.before-dotfiles-$(date +%Y%m%d)"
  fi
  run mkdir -p "$(dirname "$dst")"
  run ln -s "$src" "$dst" # no -f: fails when the old file could not be moved aside
}

# arxiv-mcp-server at the version and hashes pinned in nix/packages/arxiv, exposed as ~/.local/bin/arxiv-mcp-server.
# Home Manager does the same with the same script (nix/home/uv.nix), so skip it there.
install_shared_mcp_servers() {
  hm_active && return 0
  local lock="$SETUP_DOTFILES_DIR/nix/packages/arxiv" version
  version="$(sed -n 's/^arxiv-mcp-server==//p' "$lock/requirements.in")"
  run python3 -I "$SETUP_DOTFILES_DIR/nix/home/uv-locked.py" "$(command -v uv)" arxiv-mcp-server "$version" \
    "$lock/requirements.txt"
}

# Write an mcpServers entry into a Claude-format settings JSON (idempotent).
# Usage: _write_mcp_settings <json_path> <name> <command> <args_json> <env_json>
_write_mcp_settings() {
  python3 - "$1" "$2" "$3" "$4" "$5" <<'PYEOF'
import json, sys
path, name, cmd, args_json, env_json = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
args = json.loads(args_json)
env = json.loads(env_json)
try:
    with open(path) as f:
        data = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    data = {}
servers = data.setdefault("mcpServers", {})
entry = {"command": cmd, "args": args}
if env:
    entry["env"] = env
if servers.get(name) != entry:
    servers[name] = entry
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Registered MCP server '{name}' in {path}")
PYEOF
}

# Register an MCP server in all CCS instance configs (idempotent).
# Falls back to claude mcp add --scope user when no CCS instances exist.
# Usage: register_claude_mcp <name> [-e KEY=VAL]... -- <command> [args...]
register_claude_mcp() {
  local name="$1"
  shift

  # Collect -e/--env KEY=VAL pairs before the -- separator.
  local env_args=()
  while [[ "${1:-}" == "-e" || "${1:-}" == "--env" ]]; do
    env_args+=("$2")
    shift 2
  done
  [[ "${1:-}" == "--" ]] && shift

  local cmd="$1"; shift
  local args_json env_json
  args_json=$(python3 -c "import json,sys; print(json.dumps(sys.argv[1:]))" "$@")
  env_json=$(python3 -c "
import json, sys
d = {}
for p in sys.argv[1:]:
    k, v = p.split('=', 1)
    d[k] = v
print(json.dumps(d))
" "${env_args[@]+"${env_args[@]}"}")

  # Always register in ~/.claude.json for non-CCS claude and as a baseline
  # for new CCS instances that inherit from it.
  local claude_env_flags=()
  for ev in "${env_args[@]+"${env_args[@]}"}"; do
    claude_env_flags+=(-e "$ev")
  done
  run claude mcp remove "$name" --scope user 2>/dev/null || true
  run claude mcp add --scope user "${claude_env_flags[@]+"${claude_env_flags[@]}"}" "$name" -- "$cmd" "$@"

  # Also write to every existing CCS instance config.
  local ccs_instances_dir="$SETUP_HOME/.ccs/instances"
  if [ -d "$ccs_instances_dir" ]; then
    local instance_claude_json
    for instance_claude_json in "$ccs_instances_dir"/*/.claude.json; do
      [ -f "$instance_claude_json" ] || continue
      # not through `run` (python reads a heredoc), so honour --dry-run here
      if [ "$DRY_RUN" = true ]; then echo "[dry-run] register MCP '$name' in $instance_claude_json"; continue; fi
      _write_mcp_settings "$instance_claude_json" "$name" "$cmd" "$args_json" "$env_json"
    done
  fi
}
