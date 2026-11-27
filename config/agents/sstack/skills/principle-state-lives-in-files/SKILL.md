---
name: principle-state-lives-in-files
description: "Apply whenever a decision, correction, result, plan, queue, delegated report or open question exists only in the conversation or in an agent's memory."
disable-model-invocation: true
---

# State Lives in Files

The state of the work lives in files in the repository the work belongs to, where the owner can
see, review and version it. The conversation and the agent's own memory store are temporary.

- **One home per kind of state.** The project names the file for each kind (plan, job status,
  queue, decisions, results, terms, candidates). Write to that file; never open a second place
  for the same fact.
- **The same turn.** An owner instruction, a correction and a result are written in the turn they
  arrive, not reconstructed later.
- **Three kinds of document.** Living documents hold the current state, one place per fact,
  overwritten, with an `Updated:` line. Records are dated and never rewritten; corrections are
  appended. Logs are append-only, one file per day. Retract explicitly, never by rewriting.
- **Delegated reports are files.** The brief gives the path; a report that arrives only as a
  message is written to the file before it is acted on. Several reports get one index file that
  lists each finding with its status.
- **Memory is an inbox.** The agent's own memory stays on, so a correction is written down even
  when nobody says "remember this"; when you can, write straight to the repository file instead.
  Whatever lands in memory is temporary. When it holds more than a pointer, do not break off the
  current work: at a natural point tell the owner once, propose where each item goes, then move
  it and leave a one-line pointer. If no repository fits, ask where it goes.
- **Durable rules and dated decisions are different files.** Rules go in the rule system (sstack);
  dated priorities and decisions go in the plan and the log. A fast-moving external source is
  linked, never restated.
- **A rule carries its why** in one line and changes on new evidence, not on preference. The
  evidence itself (quotes, incidents) lives in history.
- Do not add a tracking framework or ritual that costs more than it helps: use the existing plan.

**Why:** hidden state cannot be reviewed, and state held in a conversation is dropped at the next
summary or session. Findings, a stage's remaining step and running jobs have each been lost that way.

**Different from pstack's show-me-your-work**, which keeps one decision trail for a long run.
This covers every kind of state, all the time.
