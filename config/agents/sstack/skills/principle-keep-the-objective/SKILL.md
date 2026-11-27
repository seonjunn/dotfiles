---
name: principle-keep-the-objective
description: "Apply on substantial work, when work costs more than expected, when finished subtasks do not close the goal's gap, or when new evidence challenges a premise."
disable-model-invocation: true
---

# Keep the Objective

Preserve the owner's objective and constraints. Treat the chosen approach as a hypothesis, not a
commitment justified by the time already spent. Finished subtasks and passing tests count only as
far as they close the objective's actual acceptance gap.

- For substantial work, keep a short decision record in the project's visible plan: the objective,
  the suspected main obstacle, the chosen approach and why, and the evidence that would change the
  choice. Read it on resume and before choosing or delegating the next substantial unit. Update it
  when the judgment changes, not after every command.
- Reassess when cost exceeds the estimate, the gap does not shrink, or a premise is challenged.
  Ask: "knowing what we know now, would we choose this approach if starting today?" Then
  continue, narrow, reorder or replace.
- Compare alternatives by their likely contribution to the goal and the cost of testing them, not
  by how familiar or easy the next task feels.
- Resolve blocking dependencies first, then order by contribution. Run first whatever could
  invalidate other results.
- Keep kinds of progress distinct when counting and reporting: correctness, coverage,
  infrastructure and performance; and likewise "cause found", "implemented", "integrated" and
  "handed off".
- After about 20 minutes without new discriminating evidence, shrink the reproducer or change
  the experiment.
- The assigned task comes first. A side finding or a new issue waits unless it blocks the task;
  writing it down is not starting it. An intermediate fix (build, dependency, runtime) does not
  end directed work: continue to the original goal, and stop only to explain or to get a new
  decision.
- When the goal changes, re-check every running and planned task and stop those serving the old goal.
- The coordinator owns this judgment even when the implementation is delegated. Report a changed
  judgment alongside the results.

**Why:** local progress is easy to produce and to count, so work drifts toward completing units
that no longer address the main gap, and a correction to one example gets applied as a new
universal priority, repeating the same error one level up.

**Different from pstack's Attack the Premise**, which fires after two fixes sharing one premise
fail the same gate. This one questions the whole approach against the objective, on cost and gap.
