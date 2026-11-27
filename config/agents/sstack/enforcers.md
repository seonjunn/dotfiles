# Core enforcers

One row per core rule: what enforces it in every repository, or "doc only". Levels: 1 one path,
2 hook or launcher check, 3 self-test of that check, 4 text. A project layer may enforce a core
rule more strongly (for example a reply hook or an approval door); that enforcer is listed in the
project's own table, not here. When a "doc only" rule is broken a second time, it moves up a
level in the same change (`seonjun-mode` playbook `rule-change`).

| Rule | Text lives in | Level | Enforcer | Misses |
|---|---|---|---|---|
| Reply in Korean; technical terms stay in the original | global rule file | 4 | doc only | - |
| Explicit TL;DR first; every TL;DR line summarizes the body | global rule file, `seonjun-mode/SKILL.md` | 3 | `checks/reply.py:tldr_summarizes_body` (reply, deferred: noted for the next reply) | a reply with no TL;DR at all; runs only where a project's hook calls the checks |
| Decision list last; one label per open decision, lowest free letter | global rule file | 3 | `checks/reply.py:label_keeps_decision` (reply; a layer names its registry in `label_registry`) | a layer without a registry; whether the list is last and the letter the lowest free one |
| No commit hashes in replies | `seonjun-mode/SKILL.md` | 3 | `checks/reply.py:no_commit_hash` (reply, deferred; a layer names its `repos`) | a hash of a repository no layer names, unless the reply calls it a commit |
| Outward or irreversible actions only on approval of that target | `principle-approval-is-per-target/SKILL.md`, global rule file | 4 | doc only | a project's approval door makes it level 1 |
| Files change through the edit tools, not the shell | global rule file | 3 | `checks/shell.py:shell_edit` (command) | a script file that writes; runs only where a project's hook calls the checks |
| No agent attribution in commits, PRs, issues, comments | global rule file | 4 | doc only | - |
| The agent's memory store is an inbox; the repository file is the source of truth | `principle-state-lives-in-files/SKILL.md`, global rule file | 2 | `config/claude/hooks/memory-inbox.py` | only reports at session start; does not move anything |
| Each kind of state has one repository file, written the same turn | `principle-state-lives-in-files/SKILL.md` | 4 | doc only | - |
| Objective kept, approach reassessed on cost or gap | `principle-keep-the-objective/SKILL.md` | 4 | doc only | judgment |
| Scope said before touching shared or irreplaceable state | `principle-warn-before-shared-state/SKILL.md` | 4 | doc only | judgment |
| Ask the owner only what the owner alone can answer | `seonjun-mode/SKILL.md` | 4 | doc only | judgment |
| Correction: restate, generalize, prevention, agreement, then the candidate | `seonjun-mode/playbooks/correction.md` | 4 | doc only | judgment |
| A rule lands with its enforcer row; no past-markers; size caps; named paths exist | `sstack/README.md`, `seonjun-mode/playbooks/rule-change.md` | 3 | `lib/sstack_check.py:check_layer` (`--selftest`) | runs where a repository's pre-commit hook calls it; this layer is checked by hand |
| A check has refuse and allow examples that hold, a row in a table, a hook point and a wired hook file | `sstack/README.md` | 3 | `lib/sstack_run.py:examples`, `lib/sstack_run.py:reconcile` (`selftest`), both run by `lib/sstack_check.py:check_problems` | a cell that names text with spaces instead of a function; whether the hook file's call reaches the registered list |
| An outward action is detected the same way in every layer | `principle-approval-is-per-target/SKILL.md` | 3 | `lib/sstack_shell.py:outward_problem` (detection only; `lib/sstack_shell.py:selftest`) | the core refuses nothing: a refusing check needs an approval channel, so only a layer that has one registers it |
| A new pstack version is compared with what sstack adopts and overrides before it is used | `components/pstack.json`, `sstack/README.md` | 2 | `lib/sstack_check.py:component_notes` (a warning, never a failure) | printed only when the checker runs; the comparison itself is by hand |
| Model and effort chosen per delegated task | `seonjun-mode/SKILL.md` | 4 | doc only | a project's launcher can require both as arguments |
| A brief names the evidence that proves the work done | `seonjun-mode/SKILL.md` | 3 | `checks/brief.py:done_when` (launch) | whether the report shows that evidence; runs only where a project's launcher calls the checks |
| A report that becomes evidence gets a verifier that did not write it | `seonjun-mode/playbooks/verify-report.md` | 4 | doc only | - |
| Delegated reports are files; findings go to one index | `principle-state-lives-in-files/SKILL.md` | 4 | doc only | - |
| Commits take only named paths, after reading the staged diff | `seonjun-mode/SKILL.md` | 3 | `checks/shell.py:named_staging` (command; a layer may narrow it with `shared_checkouts`) | whether the staged diff was read; runs only where a project's hook calls the checks |
| Wait on a pid or an end marker, never on a pattern match | `seonjun-mode/playbooks/background-work.md` | 4 | doc only | - |
| A comparison has at least 3 comparable runs per arm and their spread | `experiment-rigor/SKILL.md` | 4 | doc only | - |
| Pilot before a comprehensive experiment, kill criterion first | `seonjun-mode/SKILL.md` | 4 | doc only | a project's brief check can require the sections |
