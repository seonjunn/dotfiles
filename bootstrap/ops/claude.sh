#!/usr/bin/env bash

run_claude() {
  if ! command -v claude &>/dev/null; then
    run "curl -fsSL https://claude.ai/install.sh | bash"
    # The installer creates ~/.local/bin/ which may not have been in PATH
    # when setup_init_env ran.
    export PATH="$SETUP_HOME/.local/bin:$PATH"
  fi

  run mkdir -p "$SETUP_HOME/.claude"
  # Home Manager links these files on HM machines (dotfiles nix/home/agents.nix, decision D30 in infra).
  # ~/.claude/CLAUDE.md (global instructions) is the user's own; this repo does not ship one.
  if ! hm_active; then
    run ln -sf "$SETUP_DOTFILES_DIR/config/claude/statusline.py" "$SETUP_HOME/.claude/statusline.py"
    run mkdir -p "$SETUP_HOME/.claude/hooks"
    run ln -sf "$SETUP_DOTFILES_DIR/config/claude/hooks/memory-inbox.py" "$SETUP_HOME/.claude/hooks/memory-inbox.py"
    run mkdir -p "$SETUP_HOME/.claude/rules"
    run ln -sf "$SETUP_DOTFILES_DIR/config/claude/rules/pstack-models.md" "$SETUP_HOME/.claude/rules/pstack-models.md"

    # settings.json: a real file (not a symlink) so ~/.claude is never a symlink target
    # inside a git repo, which triggers Claude Code's circular-symlink detection.
    # Claude Code and other tools write their own keys into it (/model, autoMode, marketplaces,
    # hooks), so merge the managed keys in as Home Manager does (settings-merge.py) instead of
    # replacing the file. The merge also turns a leftover symlink into a real file.
    # A machine with ~/.claude/settings.host.json builds settings.json with `claude-settings apply`; leave it.
    if [ ! -e "$SETUP_HOME/.claude/settings.host.json" ]; then
      run python3 -I "$SETUP_DOTFILES_DIR/nix/home/settings-merge.py" "claude settings" \
        "$SETUP_DOTFILES_DIR/config/claude/settings.json" "$SETUP_HOME/.claude/settings.json" \
        "$SETUP_HOME/.local/state/dotfiles/claude-settings.json"
    fi

    # commands/agents/skills: real directories with per-entry symlinks inside.
    # Claude Code only checks top-level ~/.claude/* entries for circular symlinks,
    # so keeping the directories real avoids the false-positive detection.
    run rm -rf "$SETUP_HOME/.claude/commands"
    run mkdir -p "$SETUP_HOME/.claude/commands"
    for f in "$SETUP_DOTFILES_DIR/config/claude/commands/"*; do
      [ -e "$f" ] || continue
      run ln -sf "$f" "$SETUP_HOME/.claude/commands/"
    done

    run rm -rf "$SETUP_HOME/.claude/agents"
    run mkdir -p "$SETUP_HOME/.claude/agents"
    for f in "$SETUP_DOTFILES_DIR/config/claude/agents/"*; do
      [ -e "$f" ] || continue
      run ln -sf "$f" "$SETUP_HOME/.claude/agents/"
    done

    run rm -rf "$SETUP_HOME/.claude/skills"
    run mkdir -p "$SETUP_HOME/.claude/skills"
    for f in "$SETUP_DOTFILES_DIR/config/agents/skills/"*; do
      [ -e "$f" ] || continue
      run ln -sf "$f" "$SETUP_HOME/.claude/skills/"
    done
  fi
  install_shared_mcp_servers
  # The pinned command (install_shared_mcp_servers). Not uvx: it prefers any older `uv tool install` copy.
  register_claude_mcp arxiv -- /bin/sh -c 'PATH=$HOME/.local/bin:$PATH exec arxiv-mcp-server'
  register_claude_mcp sequential-thinking -- npx -y @modelcontextprotocol/server-sequential-thinking
}

verify_claude() {
  command -v claude &>/dev/null \
    && [ -f "$SETUP_HOME/.claude/settings.json" ] && ! [ -L "$SETUP_HOME/.claude/settings.json" ] \
    && { hm_active || {
      [ "$(readlink "$SETUP_HOME/.claude/statusline.py" 2>/dev/null || true)" = "$SETUP_DOTFILES_DIR/config/claude/statusline.py" ] \
        && [ -d "$SETUP_HOME/.claude/commands" ] && ! [ -L "$SETUP_HOME/.claude/commands" ] \
        && [ -d "$SETUP_HOME/.claude/skills" ] && ! [ -L "$SETUP_HOME/.claude/skills" ] \
        && [ -d "$SETUP_HOME/.claude/agents" ] && ! [ -L "$SETUP_HOME/.claude/agents" ]
    }; } \
    && python3 -c "
import json, sys, glob
required = {'arxiv', 'sequential-thinking'}
paths = ['$SETUP_HOME/.claude.json'] + glob.glob('$SETUP_HOME/.ccs/instances/*/.claude.json')
for path in paths:
    try:
        s = json.load(open(path)).get('mcpServers', {})
        if not required.issubset(s):
            sys.exit(1)
    except Exception:
        sys.exit(1)
sys.exit(0)
"
}

declare -A OP_CLAUDE=(
  [name]="claude"
  [category]="configuration"
  [deps]="dotfiles node uv"
  [run_fn]="run_claude"
  [verify_fn]="verify_claude"
  [desc]="Claude"
)
register_operation OP_CLAUDE
