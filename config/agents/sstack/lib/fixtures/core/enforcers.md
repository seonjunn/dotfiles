# Core enforcers (fixture)

A small table for the runner's self-test (`lib/sstack_run.py selftest`). The real core table is
the plugin's `enforcers.md`.

| Rule | Text lives in | Level | Enforcer | Misses |
|---|---|---|---|---|
| Files change through the edit tools, not the shell | global rule file | 3 | `checks/shell.py:shell_edit` (command) | a script file that writes |
| Explicit TL;DR first; every TL;DR line summarizes the body | global rule file | 3 | `checks/reply.py:tldr_summarizes_body` (reply, deferred) | a reply with no TL;DR at all |
| One label per open decision | global rule file | 3 | `checks/reply.py:label_keeps_decision` (reply, coordinator) | closing a decision is done by hand |
