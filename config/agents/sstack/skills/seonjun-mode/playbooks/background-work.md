### Background work

**You own every process you start, until you have seen it end.** For multi-hour or multi-agent
campaigns the `unattended-work` skill adds the plan, limits and record on top of this.

1. Anything that may exceed about 10 minutes runs in the background from the first call.
2. Never edit a shell script while it runs (the shell reads it lazily); run a copy.
3. Wait on something that ends: the pid (`while kill -0 <pid>`), a file the job writes last, or
   the background run's completion notice. Never wait with `pgrep -f '<pattern>'`: the waiting
   command's own line matches the pattern and the loop never ends. A checking `pgrep -f` counts
   itself too (use `pgrep -x` for a program name), and `pkill -f` kills the command that names
   its target.
4. After the wait, check that the job really ended and read its exit status and its last output.
   Check this session's child shells before saying "nothing is running".
5. A one-shot watcher is re-armed in the same turn that handles its firing, for as long as any
   job is alive or scheduled.
6. Stop only what you started, by saved pid or process group. No global `pkill`, no
   `kill-server`.
7. Never commit to a checkout that a running measurement reads; edit a snapshot instead.

**Report:** once, at the end, with results, failures and decisions. No progress-only notices.
