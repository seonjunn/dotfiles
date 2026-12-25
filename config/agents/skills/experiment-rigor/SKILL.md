---
name: experiment-rigor
description: Rules for a measured number or comparison that someone will act on. Use when you design, run, record or report a measurement, benchmark, profile, A/B test or comparison (speed, latency, memory, accuracy, error, counts, sizes or scores across variants, seeds or settings), including "is it faster", "did it regress" and "same or different"; when you choose what to optimize; and when you check numerical accuracy or correctness against a reference (an oracle, golden outputs, tolerances, an acceptance rule, a change of precision, rounding or data format, finding the first stage where outputs diverge). Trigger even for one quick comparison or a one-line "it got faster", because the failures this skill prevents (one run read as a difference, a control that never took effect, a tolerance loosened to pass) look like success when they happen. Not for fixing ordinary unit or snapshot tests, or for reading a timing that nobody will compare or act on.
---

# Experiment rigor

A number is a claim about a distribution, measured in one environment, answering one question.
The rules below protect those three parts: the spread, the environment and the question. Numerical
correctness comes first, because a number computed from a wrong output measures nothing.

Scope: the comparison and recording rules are for claims that will be reported or acted on. One
diagnostic run may pick the next experiment without them; say which kind a run is when you report
it. Where the repository has its own measuring guide, follow its commands and counts, even where
section 2 asks for more, but never fewer than three separate runs per side (a deterministic
quantity excepted, section 2); repeats inside one run are not runs. Section 7 adds what only a
speed number needs.

## 1. Numerical correctness against a reference

- **Use an independent oracle** with matched precision, inputs and output scope. Your own
  artifacts (hand-written implementations, earlier captures, golden files you produced) are
  regression references, not authorities.
- **Results are pass, fail or unverified.** A missing or incompatible reference is "unverified",
  with what must be obtained to verify it. A partial capture cannot qualify the whole output.
- **One acceptance rule for every case.** Do not negotiate a weaker rule per input. Pin bounds
  independently of the candidate; never fit a tolerance to captured outputs.
- **Never loosen a tolerance to make a check pass.** A change to rounding or approximation
  semantics is an explicit numerical-policy change, recorded and tested separately.
- **Different precisions or formats are a trade-off, not a comparison.** Match every field both
  sides store before putting their numbers side by side.
- **A speed number counts only if accuracy is at least the baseline's**, measured against a
  reference of the same precision. A faster but less accurate variant is a separate version,
  never presented as the comparison.
- **Validate numeric changes on worst-case inputs**, not only on typical ones.
- **A fix names the mechanism.** A constant tuned until one case passes is not a fix.

Divergence protocol, when outputs differ from the oracle:

1. Fix the identity of the inputs and reference, and the arithmetic contract.
2. Find the first stage whose output diverges.
3. Replay that stage with the same captured input.
4. Prove the observer harmless: the instrumented build must reproduce the uninstrumented outputs
   before its trace attributes a cause. Its effect on time is a separate question: keep it off in
   a timed run until it is shown to cost nothing.
5. Keep a minimal regression that discriminates the cause.
6. Revalidate the complete path after integration; a patched intermediate alone is not an
   end-to-end correctness result.

## 2. Same and different are claims about a distribution

- **At least three runs per arm, five for a speed number**, on the same machine, with the arm
  order alternated (A B A, or A B B A). Quote the spread across runs, not only within one run.
- **A within-run interval says nothing about run-to-run variance.** A bootstrap over blocks of one
  run answers how much a quantity varies inside that run. State fixed within a run and free
  between runs (thermal state, buffer placement) is a separate variance component.
- **An effect smaller than the run-to-run spread is not an effect yet.** If that spread is not
  known for the quantity, measure it first. When the evidence does not settle it, write
  "not established".
- **A single run is reported as "one run"**, in the sentence that reports it, and never described
  with "same", "no difference", "unchanged" or "X is larger than Y". Repeat a one-run finding
  before it becomes a premise for further work.
- **When the effect is smaller than drift across a session**, compare within a round and paired,
  with alternating order. An unpaired A-then-B comparison measures the drift.
- **Name the statistic and use the same one on both sides.** Never substitute one statistic for a
  missing other, and never sum gains from separate experiments into one total.
- **A causal claim needs a comparison where only that factor moves.** Attribute a combined gain by
  leave-one-out on the same code, not by the chronological chain of changes. Do not assign a gap to
  one cause when other policies also differ.
- **A deterministic quantity needs one run** (a binary size, an op count), once you have checked that
  the same input gives the same value. Record the build and input identity with it.
- **Choose a metric that can fail.** A percentage that is high with one data point cannot test a
  shape; use enough points to test the claim.

## 3. Compare like with like, and read the environment back

- **Never compare numbers from different environments or execution modes**: machine, clocks,
  thermal state, cache state, order, precision, data format, input data. A cross-environment
  difference is real, reproducible and about nothing, which makes it look stable under repetition.
- **Against a reference implementation, align inputs, outputs, precision and measurement scope
  first.** Then compare at common coarse boundaries and refine only the large differences. Give
  the baseline its best realistic configuration.
- **A control counts only if it also holds in the real workload.** Removing something in a small
  harness that a long production run cannot avoid makes the harness describe a regime the workload
  never runs in. Either measure in the real regime or apply a control the real run also enforces,
  and scope results from the easier regime as such.
- **A control that was written but not read back did not happen.** Set every relevant knob from
  config, confirm it is in effect, and restore it afterwards, failure paths included. Some writes
  fail silently (a missing privilege, a value the system clamps).
- **Record the settings the run actually used**, resolved once, with any override and its source.
  No silent fallback or call-site default. A setting whose only record is an ambient environment
  variable is not reproducible.
- **A key recorded as applied that changes nothing is worse than no key.** Parsing is not applying;
  find the line that consumes the value.
- **No silent substitution of inputs.** Zeros, random data, a different model or a cached stand-in
  are used only when declared, and the declaration lands in the record. A run on substituted
  inputs does not measure the deployed workload.
- **Identify a run or an entity by who made it**, never by name, index or arrival order.
- **Every reported number carries its environment** (machine identity, build identity, resolved
  settings, date). A number that cannot be re-run from its record is a note, not a result.

## 4. Keep the evidence

- **Keep raw per-sample data and derive labels later.** No threshold discards its own input; an
  exclusion rule tags what it excludes. Relabelling is free; re-measuring is not.
- **Measure assumed constants in the same run.** Plan on the assumption, record the measured value,
  use it where it exists, and flag when the two diverge.
- **Evidence is never overwritten.** Each new run or comparison gets a fresh destination, archived
  results are never written into, and failed runs are kept.
- **Tag each claim with its evidence class**: measured (with machine, run count and date),
  computed, estimated, read from a source, or from memory.
- **Audit a document's numbers by recomputing them from raw data**, and search the original records
  before writing "no record".
- **A report whose numbers decide something hard to undo, or are published, is checked before it
  goes out** by a session or job that did not write it. The checker recomputes the main numbers
  from the raw records and marks each claim as holds, wrong or not checked. When nobody could
  check it, the report says "not independently checked".

## 5. Fix the decision rule before seeing the result

For claims that will be reported (keep it to a short note; this is not a ritual for diagnostics):

- **Before measuring, write down** what changes, the expected result, the correctness bar and the
  decision rule, somewhere later edits are visible. For an analysis of existing records, fix the
  scoring before reading them.
- **Before a large experiment, run the smallest one that could reject the hypothesis**, with the
  rejecting result written down first. If the tool cannot express the condition the hypothesis is
  about, the outcome is "undecided (tool limit)", not a rejection.
- **Never edit the rule after seeing results.** A change is a separate, dated amendment. Editing
  the rule means rerunning.
- **Label anything chosen after seeing the data as post hoc**, and report the alternative reading
  beside it. A test on already-known results shows consistency, not prediction.
- **Thresholds come from a stated procedure applied mechanically**, with sensitivity shown at
  several settings. Never choose the reference population by the distribution being measured, and
  never score an indicator that appears in its own definition.

## 6. Run so that a failure cannot look like a result

- **Check executable and build identity, argument schema and input pins** before the run, and look
  at the count of what a selecting or materializing step will pick.
- **Smoke the full path, analysis included, then read the analysis output, not the exit code.** A
  plan that proposes hours of machine time is not finished until it contains this step.
- **Fail loudly.** A run that measured nothing must not report success: assert on preconditions
  that would give a plausible but empty result, count incomplete items explicitly, never print a
  verdict computed from nan or from no data, and do not let a component's failure become a silent
  exit. Flush partial outputs to disk if a long run crashes.
- **Freeze the code and config a running measurement reads.** Do not edit or commit in that
  checkout until it ends; work in a separate worktree.

## 7. Speed: what to optimize, and speed numbers

Before optimizing:

- **Ask whether the work must exist.** Removing work beats making it faster. Trace its callers and
  consumers first.
- **Locate the cost by measurement.** A visible code difference, high utilization or fewer
  operations does not show an opportunity. Size the end-to-end gain ("N times faster than what").
- **Write the hypothesis and the cheapest experiment that separates it from the alternatives.**
- **When a candidate fails or costs more than expected, rank the remaining ones again** before
  going on with the next.

For the number, on top of sections 1 to 6:

- **Alternate the sides (A B A B)** on an otherwise idle machine, each side built and configured as
  production runs it. Exclude warm-up by a rule stated beforehand.
- **Report latency as the median with the range.** Use the mean for totals and throughput.
- **Name what limits the number** ("why not twice as fast?") from a profile or system counters
  taken in a run you do not report, not from reading the code. Attribute time only along the path
  that limits completion.
- **Rule out what else the number could be measuring**: errors, cached or skipped work, work
  outside the timed region, an untuned side, or a bound it would break (removing a piece that
  takes 10% of the run makes it at most about 11% faster).
- **Report a micro result as a share of the end-to-end time** a user waits on.

Where the pstack plugin is installed, its `benchmark-checklist` asks the same questions in more
detail. It may not be invocable by name; open the file:
`~/.claude/plugins/cache/cursor-plugins/pstack/*/skills/benchmark-checklist/SKILL.md`, or the same
path under `~/.codex/`.

## Failures these rules come from

- A single run per condition produced two findings that a replicate would have overturned: one was
  an ordering confound, the other an environmental difference between the runs.
- A control write failed silently for lack of privilege; only reading it back showed it never applied.
- A run wrote its results and exited zero while one of its components had recorded nothing.
