# sstack

sstack is the owner's rule system for coding agents. It is one frame that every repository
uses, so that a rule's kind decides which file holds it, in every layer the same way. It is
modelled on pstack (`poteto-mode`, `principle-*` leaves, the rule table of `correct`) and runs
on top of it: sstack holds only what the owner does differently or in addition.

## Parts (the same in every layer)

| Part | Holds | Form | Read when |
|---|---|---|---|
| always-loaded file | what must apply before the first reply or tool call, plus pointers | under the size cap in `layer.json` | every session |
| principles | short named rules the owner steers by name | one leaf per principle: when it applies, the rule, a general why | when applied |
| mode | routing: condition → skill, playbook or role document; autonomy; delegation; reply | one file | at the start of work |
| playbooks | how one kind of work is done | "You own ..." line, numbered steps, `**Reply:**` or `**Report:**` | when the mode routes there |
| enforcers | a table: rule → what enforces it, or "doc only" | one row per rule | when a rule changes; by the checker |
| history | superseded rules with dates, owner quotes in full, incidents, one-off decisions | append-only | only when needed |

A principle that pstack already has is used by its pstack name and is not restated.

## Layers

| Layer | Applies to | Lives in | Public |
|---|---|---|---|
| core | every repository | this plugin (`skills/seonjun-mode`, the owner's `principle-*` leaves beside it, this README, `enforcers.md`, `layer.json`), the owner's other skills in the dotfiles skills directory, the global rule file, the pstack model rule file | plugin and skills yes; global file, host rules and core history no |
| project, team | everyone working in one repository | that repository: its agent guide (`AGENTS.md`), its skills, documents and tests | as the repository |
| project, personal | the owner in one repository | that repository's personal rule file (`CLAUDE.local.md`) and the `rules` directory beside it | no |

A lower layer adds its facts and may narrow a rule above it; it does not restate one. Host-specific
rules (machine names, shared servers, backup locations) are a private file loaded only on those hosts.
Public files hold principles and workflow, with at most a generalized one-line example of the
failure a rule prevents: no incidents, quotes, names, word lists or unpublished research content.

Each layer has a `layer.json` naming its parts. This directory's `layer.json` is the core's.

## The bundle

This directory is one plugin, laid out like pstack: `.claude-plugin/plugin.json` (name, version),
`skills/` (the mode with its playbooks, and the principle leaves), and the core layer's own parts
at the top (`README.md`, `enforcers.md`, `layer.json`). `lib/` is the check framework and the
functions checks share, `checks/` the core's checks, `components/` what sstack takes from other
plugins. `.claude-plugin/marketplace.json` lets Claude Code add this directory as a local
marketplace by path; nothing is published.

- **Claude Code** loads the skills as `/sstack:<name>` once the plugin is installed and enabled.
- **Any agent, installed or not,** reads the files by path from the dotfiles checkout:
  `~/.dotfiles/config/agents/sstack/skills/seonjun-mode/SKILL.md` is the path the global rule
  file and every brief give. The checkout is the source; an installed copy is a snapshot of it,
  refreshed by raising `version` and updating the plugin.
- The owner's other skills (`experiment-rigor`, `unattended-work`, `research-framing`,
  `meeting-deck`, `paper-review`, `session-export`) stay in the dotfiles skills directory,
  because they load by their own names and descriptions.

## Where a rule goes

1. Does it need judgment, and is it true in every repository? → a principle leaf (or a line in
   `seonjun-mode` when it is routing, autonomy, delegation or reply form).
2. Is it a procedure for one kind of work? → a playbook (core) or a role document (project).
3. Is it a fact about one repository (paths, branches, tools, state files)? → that project's layer.
4. Must it apply before anything is read? → the always-loaded file, in one or two lines, within the cap.
5. Is it no longer current, a quote, an incident, or a decision about one case? → history.

## How a rule is added

- **An owner decision or instruction** is written the same turn to the project's log (and to the
  living document it changes). That is a record, not a new always-loaded rule.
- **A class of agent mistake** becomes a rule only from its second occurrence, and the enforcer
  comes first. Pick the highest level that works and say why a higher one does not:
  1. one path (the wrong action has no route: a launcher, an approval door);
  2. a check in a hook or launcher whose refusal says what to do instead;
  3. a self-test proving that check fails on the real past mistake;
  4. text, only for judgment calls, in a principle or playbook.
- Every rule gets a row in its layer's enforcers table. A rule that exists, has no enforcer and is
  broken again moves up a level in the same change. A rule whose mistake can no longer happen is
  removed from the text and stays only in the table.
- A rule text never carries its own past: no "replaces", "until <date>" or "(이전)" notes outside
  history. The old sentence moves to history with its date; the new one stands alone.
- Changing a principle, the mode or the always-loaded file needs the owner's agreement first
  (`seonjun-mode` playbook `rule-change`).

## pstack as a component

sstack runs on top of pstack and does not restate it. `components/pstack.json` pins the pstack
version sstack was compared with and lists the parts sstack adopts (the mode it falls back to,
playbooks, principles, skills) and the parts it overrides, each with the reason and the place in
sstack that says so. Before a new pstack version is used it is compared with those lists (the
file's `on_a_new_version` steps), then the pin moves. The layer checker warns when an installed
version differs from the pin and fails when the pinned version lacks a listed part.

## Checks

A rule that code can judge is a check: one function `fn(event, ctx)` that returns nothing or the
refusal text, marked with the rule it enforces and with events it must refuse and must let
through (`lib/sstack_run.py`, `@check`). The framework is the same for every layer:

- **Where a check lives.** The core's checks are in `checks/` here; a project's are in the
  directory its `layer.json` names (`check_dir`). A check belongs to the core when it can judge
  without knowing any project (its names, files, conventions or approval channel); otherwise to
  the project. What a core check needs from a project comes through `settings` in the project's
  manifest (a label registry, the repositories, the checkouts a rule covers).
- **Registration.** A layer's `layer.json` lists its checks per hook point (`command`, `reply`,
  `launch`, `post`, `commit`, `manual`). The active layers are a layer and every layer it
  `extends`, so a project's manifest runs the core's checks too. An entry may limit a check to a
  session kind, or mark it `"defer": true`: its finding is then a note for the next turn and
  never stops the action (the core defers findings about a reply's form).
- **Running.** `python3 lib/sstack_run.py run <point> --layer <layer.json>` reads the event on
  stdin and exits 2 when a check refuses. A project's hooks either call it or keep their own
  entry points around the same functions; the manifest's `wiring` names the hook files and the
  call each must hold.
- **Reconciliation.** `examples` runs every check on its own examples; `reconcile` compares the
  checks with the enforcers tables both ways (a check without a row, a row naming a function
  that is gone, a check no hook point lists, a hook file without its call). The layer checker
  runs both, so they fail a commit.
- **Shared functions** (`lib/sstack_shell.py`, `lib/sstack_reply.py`) read a shell command and a
  reply. They only detect. In particular an outward action (a push, a GitHub write) is detected
  here and refused nowhere in the core: refusing needs an approval channel, which a project has
  and the core does not, so only a layer with such a channel registers the refusing check.

## Checker

`python3 lib/sstack_check.py --layer <layer.json>` validates any layer the same way: the size cap
of the always-loaded file and of each document, no past-markers outside history, every named path
exists, every row of the enforcers table has an enforcer that exists or says "doc only", every
part named in `layer.json` is present, the layer's checks hold their examples and agree with the
tables, and the components it builds on have the parts it lists. `--selftest` proves each check
fails on a broken layer. A repository runs it from its pre-commit hook for its own layer; the
core layer is checked by hand.
