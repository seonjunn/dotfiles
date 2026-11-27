# Project enforcers (fixture)

A small table for the runner's self-test. A project's real table is its own `enforcers.md`.

| Rule | Text lives in | Level | Enforcer | Misses |
|---|---|---|---|---|
| No reviewer is requested by an agent | the project's GitHub rules | 3 | `checks/github.py:no_reviewer` (command) | - |
| A brief has a Korean summary | the project's job contract | 3 | `checks/brief.py:korean_summary` (launch) | - |
