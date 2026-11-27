### Verify report

**You own the gap between "the job says done" and "the evidence says done".** An author checks
what it meant to produce, so a report that becomes evidence (a measurement, an analysis, a survey
someone will act on or cite) is checked by an agent that did not write it.

1. At launch, the work's brief already names the evidence that proves it done: a command and its
   expected output, or an artifact and what it must contain. Without it, scope the unit again.
2. When the report arrives, start a verifier: a fresh agent on a different model family where one
   is available (a different account or tool when the session's own cannot spawn it), sized as a
   short job. Give it the brief, the report file and the records; do not give it your reading of
   the result.
3. The verifier's brief asks for: each headline number traced to its record; run counts and
   spread present for every comparison; the claimed command rerun where that is cheap; what the
   report states that the records do not show; and a verdict of `PASS`, `ISSUES` or
   `INCONCLUSIVE` per claim, written to a named file.
4. Read the verifier's file. `ISSUES`: send the specific points back to a fresh worker, or
   correct the report and mark the correction. `INCONCLUSIVE` is reported as such, not as a pass.
5. Only then update the project's evidence and claim records, citing both files.

**Skip** for mechanical work whose check is a passing test, and for code that goes to a human
reviewer through a PR: that review is the independent check.

**Reply:** the claim, the verifier's verdict per claim with its file, what was corrected, and
what remains unverified.
