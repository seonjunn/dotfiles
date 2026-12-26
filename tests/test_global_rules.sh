#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

echo "[global-rules]"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
src="$ROOT_DIR/config/agents/global.md"

link() { # link <home>: as setup.sh links the rules for Claude and then for Codex
  SETUP_HOME="$1" SETUP_DOTFILES_DIR="$ROOT_DIR" DRY_RUN=false VERBOSE=true bash -euc '
    source "$SETUP_DOTFILES_DIR/bootstrap/lib/common.sh"
    link_global_rules "$SETUP_HOME/.claude/CLAUDE.md"
    link_global_rules "$SETUP_HOME/.codex/AGENTS.md"' >/dev/null
}
linked() { [ "$1/.claude/CLAUDE.md" -ef "$src" ] && [ "$1/.codex/AGENTS.md" -ef "$src" ] || { echo "FAIL: $1 not linked"; return 1; }; }

# A new machine: both are links, and a second run changes nothing.
link "$tmp/new"
link "$tmp/new"
linked "$tmp/new"

# An older whole file stays as it is while the private lines are not there, and is kept aside once they are.
mkdir -p "$tmp/old/.claude/rules" "$tmp/old/.codex"
echo whole >"$tmp/old/.claude/CLAUDE.md"
ln -s "$tmp/old/.claude/CLAUDE.md" "$tmp/old/.codex/AGENTS.md"
link "$tmp/old"
[ "$(cat "$tmp/old/.claude/CLAUDE.md")" = whole ] || { echo "FAIL: linked without the private file"; exit 1; }
touch "$tmp/old/.claude/rules/private.md"
link "$tmp/old"
linked "$tmp/old"
[ "$(cat "$tmp/old/.claude/"CLAUDE.md.before-dotfiles-*)" = whole ] || { echo "FAIL: the older file is lost"; exit 1; }

echo "PASS global-rules"
