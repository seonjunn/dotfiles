#!/usr/bin/env python3
"""PreToolUse hook (Bash): refuse shell commands that write files; agents use their edit tools instead.

The global rule says files are created and changed with the agent's own edit tools (Edit/Write), never
with `sed -i`, heredocs or scripts in the shell: those bypass the permission model and leave no reviewable
edit. Agents broke the rule three times in one project in one day (2026-12-22: `sed -i` twice, a heredoc
probe file once), so it is checked here instead of repeated as a warning.

Caught: `sed -i`/`--in-place`, `perl -i`, `cat > f`/`cat >> f`, `cat <<X > f`, `tee f` (not /dev/*),
and Python run from the command line (`-c` or a heredoc) that calls open(..., 'w'/'a') or write_text.
Not caught on purpose: redirects in general (`> /dev/null`, `2>&1`, output of real programs), and scripts
in files, which may write as they are meant to. Prints nothing (allow) on anything unexpected.
"""
import json
import re
import sys

SEP = r"(?:^|[;&|(`]\s*|\b(?:then|do|else|sudo)\s+)"
PATTERNS = [
    (re.compile(SEP + r"sed\b[^;&|\n]*\s(?:-[a-zA-Z]*i\b|-i\S*|--in-place)"), "sed -i"),
    (re.compile(SEP + r"perl\b[^;&|\n]*\s-[a-zA-Z]*i"), "perl -i"),
    (re.compile(SEP + r"cat\s*>>?\s*[^\s&]"), "cat > file"),
    (re.compile(SEP + r"cat\s+<<-?\s*['\"]?\w+['\"]?\s*>>?\s*[^\s&]"), "cat <<X > file"),
    (re.compile(SEP + r"tee\s+(?:-a\s+)?(?!/dev/)[^\s|;&-]"), "tee file"),
]
PY_WRITE = re.compile(r"""\bpython[0-9.]*\b[^\n]*?(?:\s-c\s|<<)[\s\S]*?(?:open\([^)]*['"][wa]b?\+?['"]|\.write_(?:text|bytes)\()""")


def reason(cmd):
    for pattern, name in PATTERNS:
        if pattern.search(cmd):
            return name
    if PY_WRITE.search(cmd):
        return "python writing a file from the command line"
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if data.get("tool_name") != "Bash":
        return
    why = reason(data.get("tool_input", {}).get("command", ""))
    if why:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"[no-shell-file-write] {why}: create and change files with the Edit/Write "
                                        "tools (Codex: apply_patch), not the shell. Read-only shell use is fine.",
        }}))


if __name__ == "__main__":
    main()
