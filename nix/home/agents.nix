# Settings, commands and skills for coding agents (Claude Code, Codex), and the IPython profile.
# Files are linked. ~/.claude/settings.json is Claude's own (it writes /model, "always allow", ...),
# so each switch merges config/claude/settings.json into it instead (settings-merge.py).
# Session state stays the tools' own. The global rules (~/.claude/CLAUDE.md, ~/.codex/AGENTS.md) are
# config/agents/global.md; their private lines are infra's (~/.claude/rules/private.md).
# ~/.claude/{skills,commands,agents} stay real directories with one link per entry, so local
# additions (e.g. a synced skill) live next to these.
{ lib, pkgs, ... }:
let
  cfg = ../../config;
  linkEach = dst: dir:
    lib.optionalAttrs (builtins.pathExists dir)
      (lib.mapAttrs' (n: _: lib.nameValuePair "${dst}/${n}" { source = dir + "/${n}"; }) (lib.filterAttrs (n: _: !lib.hasPrefix "." n) (builtins.readDir dir))); # skip .gitkeep
in
{
  # The executable is pinned too; account/session data stays outside the store.
  home.packages = [ (pkgs.callPackage ../packages/ccs { }) (pkgs.callPackage ../packages/codex { }) (pkgs.callPackage ../packages/beads { }) ];

  home.file = {
    ".claude/CLAUDE.md".source = cfg + "/agents/global.md";
    ".codex/AGENTS.md".source = cfg + "/agents/global.md";
    ".claude/statusline.py".source = cfg + "/claude/statusline.py";
    ".claude/hooks/memory-inbox.py".source = cfg + "/claude/hooks/memory-inbox.py";
    ".claude/hooks/no-shell-file-write.py".source = cfg + "/claude/hooks/no-shell-file-write.py";
    ".agents/skills".source = cfg + "/agents/skills";
    ".ipython/profile_default/ipython_config.py".source = cfg + "/ipython/profile_default/ipython_config.py";
  }
  // linkEach ".claude/rules" (cfg + "/claude/rules")
  // linkEach ".claude/skills" (cfg + "/agents/skills")
  // linkEach ".claude/commands" (cfg + "/claude/commands")
  // linkEach ".claude/agents" (cfg + "/claude/agents");

  home.activation.claudeSettings = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${pkgs.python3}/bin/python3 -I ${./settings-merge.py} "claude settings" ${cfg + "/claude/settings.json"} \
      "$HOME/.claude/settings.json" "$HOME/.local/state/dotfiles/claude-settings.json"
  '';
}
