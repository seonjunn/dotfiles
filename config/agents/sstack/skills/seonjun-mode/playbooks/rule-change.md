### Rule change

**You own the rule system's size and truth.** A rule is added only when something would break
without it, and it lands with its enforcer row. Layers and parts: `../../../README.md`.

1. Classify the input. An owner decision or instruction: write it to the project's log and the
   living document it changes, the same turn; stop here unless it also changes a rule's text. A
   class of agent mistake: continue only from its second occurrence.
2. Find the rule's existing home: search every layer (always-loaded files, principles, mode,
   playbooks, role documents, enforcers table) and pstack. If pstack or a higher layer already
   says it, use that name; do not restate it.
3. Pick the layer and the part with "Where a rule goes" in the sstack README. Rules for the owner
   alone go to the core or to a project's personal layer; rules for everyone in a repository go to
   that repository, through its normal review.
4. Pick the enforcement level, highest first: one path, a hook or launcher check whose refusal
   names the fix, a self-test that fails on the real past mistake, text last. Build the enforcer
   before the text.
5. Write the rule where step 3 says, as one current sentence with a one-line why. Quotes,
   incidents and the sentence it takes the place of go to that layer's history with the date. No
   past-markers in the rule text.
6. Add or update the row in the layer's enforcers table: rule, where the text lives, level,
   enforcer or "doc only", what it misses. If the enforcer makes the mistake impossible, remove
   the text and keep the row.
7. Run the sstack checker on the layer. Fix what it reports; never raise a size cap to pass.
8. A change to a principle, the mode or an always-loaded file is shown to the owner before it
   takes effect. A new agent guide gets both forms: when `CLAUDE.md` is created, `AGENTS.md` is
   symlinked to it. Commits in the owner's dotfiles or infra repositories wait for the owner's
   request.

**Reply:** the rule in one sentence, its layer and part, the level picked and why not higher, the
checker's result, and what moved to history.
