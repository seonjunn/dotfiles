"""Fixture project check at the `command` point."""
import re

import sstack_shell
from sstack_run import check

GH = re.compile(r"\bgh\s+pr\b")


@check(
    rule="No reviewer is requested by an agent",
    refuse=[{"command": "gh pr edit 12 --add-reviewer someone"}],
    allow=[{"command": "gh pr view 12"},
           {"command": "git commit -m \"guard: refuse gh pr edit --add-reviewer\" -- tools/guard.py"}],
)
def no_reviewer(event, ctx):
    cmd = event.get("command", "")
    if sstack_shell.runs(cmd, GH) and re.search(r"--reviewer|--add-reviewer", cmd):
        return "do not add PR reviewers: the owner looks at the PR first and adds them"
    return None
