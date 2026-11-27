---
name: principle-approval-is-per-target
description: "Apply before any action that is outward-facing or hard to reverse: push, opening or posting a PR, issue, comment or review, merge, assigning a reviewer, deletion, a shared-contract change."
disable-model-invocation: true
---

# Approval Is Per Target

An outward or irreversible action happens only on the owner's approval of that one target. The
approval is read narrowly and never carries forward. The complete list of actions that pause is
the Always-pause list of `seonjun-mode` (it includes any commit or push in the owner's dotfiles
or infra repositories).

- **A question is not approval.** "Shall we X?" gets a recommendation, then stop. Deletion happens
  only on "delete it" or a yes to a concrete plan.
- **A direction is not approval.** "Let's go toward X" shapes the draft; posting the draft needs a
  go for that post, after the owner has read the actual text.
- **An answer to a label approves that labelled item only**, never another item, least of all an
  outward action listed elsewhere.
- **The scope comes from the owner's original words.** When proposing a push, post or deletion,
  quote the owner's decision for it and keep to that target. Another branch, another repository or
  more files is a separate question.
- **Approval does not generalize.** A go for one push is not a go for the next; a decision made
  for one case is not a rule for others.
- **An approved draft goes out as written.** Change only what a check forces, and report what
  changed.
- **Exact scope of instructions.** "Fix that defect too" means the one just named. "Just record
  it" means record and do not fix. "Do as recommended" means all of the recommendation as written.
- A large change of approach, or a decision still open, is prepared (state, cost,
  recommendation) and left to the owner.
- Where the project has an approval door (a queue the owner clicks), use only that door; do not
  re-ask in chat what waits there.

**Why:** these actions reach other people under the owner's name or destroy what cannot be
rebuilt, and each past failure came from reading a question, a direction or a neighbouring
approval as permission. Asking costs one turn; a wrong post or deletion cannot be taken back.

**Different from pstack's Never Block on the Human**, which lets external actions proceed and
pauses only for a short list of irreversible ones. Here every outward action pauses.
