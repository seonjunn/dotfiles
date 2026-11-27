"""Core checks at the `command` point: what a shell command may not do in any repository.

Both judge the command without knowing a project. A layer narrows them through settings:

  shared_checkouts   the checkouts the staging rule covers (absent: every place)
"""
import sstack_shell
from sstack_run import check


def _command(event):
    return event.get("command") or ""


@check(
    rule="Files change through the edit tools, not the shell",
    refuse=[{"command": "sed -i 's/a/b/' f.py"},
            {"command": "cat > out.md <<'EOF'\nx\nEOF"},
            {"command": "python3 -c \"import pathlib; pathlib.Path('f').write_text('x')\""},
            {"command": "bash -c \"sed -i 's/a/b/' f.py\""}],
    allow=[{"command": "sed -n 1,20p f.md"},
           {"command": "echo \"use sed -i only on scratch files\""},
           {"command": "git commit -m \"guard: no sed -i in jobs\" -- tools/guard.py"},
           {"command": "python3 -c \"import sys; sys.stdout.write('x')\""},
           {"tool": "Edit", "path": "f.py"}],
)
def shell_edit(event, ctx):
    found = sstack_shell.edit_problem(_command(event))
    return found[1] if found else None


@check(
    rule="Commits take only named paths, after reading the staged diff",
    refuse=[{"command": "git add -A"},
            {"command": "git commit -am 'x'"},
            {"command": "git add tools/"},
            {"command": "bash -c 'git add -A && git commit -m x'"}],
    allow=[{"command": "git add tools/a.py tools/b.py"},
           {"command": "git commit -m x -- tools/a.py tools/b.py"},
           {"command": "git commit -m 'git add -A takes every file' -- tools/a.py"},
           {"command": "git add -A", "cwd": "/tmp", "_settings": {"shared_checkouts": ["/nonexistent/checkout"]}},
           {"command": "grep -n 'git add -A' tools/guard.py"}],
)
def named_staging(event, ctx):
    cmd = _command(event)
    if not sstack_shell.runs(cmd, sstack_shell.GIT_STAGES):
        return None
    return sstack_shell.stage_problem(cmd, event.get("cwd"), ctx.settings.get("shared_checkouts"))
