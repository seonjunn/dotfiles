"""Fixture check at the `command` point."""
import sstack_shell
from sstack_run import check


@check(
    rule="Files change through the edit tools, not the shell",
    refuse=[{"command": "sed -i 's/a/b/' f.py"}],
    allow=[{"command": "sed -n 1,20p f.md"}, {"command": "echo \"use sed -i only on scratch files\""}],
)
def shell_edit(event, ctx):
    found = sstack_shell.edit_problem(event.get("command", ""))
    return found[1] if found else None
