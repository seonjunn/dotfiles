"""Reading a shell command: what it runs, as opposed to what it only mentions.

The command checks of every layer share this. A hook sees one string; a rule is about what the
shell would run. `_mask` separates the two (quoted text, comments and heredoc bodies are carried,
not run), `_levels` follows the places where carried text does run (`bash -c`, `ssh`, `xargs`,
`find -exec`, substitutions, heredocs given to an interpreter), and the detection functions answer
one question each:

  runs(cmd, pattern)        does `cmd` run a command that matches, not merely name one
  edit_problem(cmd)         does it change a file through the shell (in-place edit, heredoc to a
                            file, an inline script that writes)
  stage_problem(cmd, cwd)   does it stage or commit files it does not name one by one
  outward_problem(cmd)      does it take an outward action (a push, a GitHub write)

Detection only: nothing here refuses. Whether an outward action may run depends on an approval
channel, which a project has and the core does not; a layer registers the refusing check.
"""
import os
import re

# Each refusal names its rule, so a refused command is told what to do instead, not a generic line.
FILE_RULE = "files change through the Edit and Write tools, not through the shell"
# Checked on each simple command (the text between ; | && and the like), quoted strings masked.
CMD_RULES = [
    (re.compile(r"\bsed\b[^|;&\n]*\s(-[A-Za-z]*i|--in-place)\b"), FILE_RULE, "sed -i edits a file in place: use the Edit tool"),
    (re.compile(r"\bperl\b[^|;&\n]*\s-p?i\b"), FILE_RULE, "perl -i edits a file in place: use the Edit tool"),
]
# Checked on the whole command, quoted strings masked and heredoc bodies taken out.
# Files under /tmp and /dev are scratch, not project files; they are not refused.
DOC_RULES = [
    (re.compile(r"\b(cat|tee)\b[^|;&\n]*((?<![0-9&])>>?|\btee\s+(-a\s+)?)\s*" + r"(?!/tmp/|/dev/)[\w./~$-]+[^\n]*<<"),
     FILE_RULE, "a heredoc written to a file: use the Write tool"),
    (re.compile(r"<<-?\s*['\"]?\w+['\"]?[^\n]*(?<![0-9&])>>?\s*(?!/tmp/|/dev/)[\w./~$-]+"),
     FILE_RULE, "a heredoc written to a file: use the Write tool"),
]
# sys.stdout.write and sys.stderr.write print; they do not write a file.
PYWRITE = re.compile(r"(?<!stdout)(?<!stderr)\.write\(|write_text\(|write_bytes\(|open\([^)]*['\"][wa]b?\+?['\"]")
PYSHELL = re.compile(r"\b(?:os\.system|os\.popen|subprocess\.\w+)\s*\(")
PYTHON = re.compile(r"(?:[\w.~$-]*/)*python3?(?:\.\d+)?")  # python as a command word, not a part of a path
REDIRECT = re.compile(r"\d*>>?\s*&?\S+")
SHELL_DOC = re.compile(r"(?:^|[;&|(]\s*)(?:\w+=\S*\s+)*(?:bash|sh|zsh|dash|ssh|sudo)\b[^|;&]*<<")
SAVED_DOC = re.compile(r"(?:(?<![0-9&])>>?|\btee\s+(?:-a\s+)?)\s*([\w./~$-]+)")
HEREDOC = re.compile(r"<<(-?)\s*(?:'(\w+)'|\"(\w+)\"|\\?(\w+))")
SEPARATOR = re.compile(r"\|\||&&|[;|\n()`]|\$\((?!\()|(?<![<>&\d])&(?![>&])")
SUBSTITUTION = re.compile(r"\$\(((?:[^()]|\([^()]*\))*)\)|`([^`]*)`")
ASSIGNMENT = re.compile(r"\w+=\S*")
KEYWORDS = {"if", "then", "else", "elif", "while", "until", "do", "!", "{", "time"}
# Commands whose arguments are text to print or to search for.
MENTIONS = {"echo", "printf", "grep", "egrep", "fgrep", "rg"}
# Words after which a quoted argument can be a command line that runs.
RUNS_ARGUMENT = {"bash", "sh", "zsh", "dash", "ksh", "eval", "ssh", "xargs", "watch", "parallel", "sudo", "su",
                 "timeout", "nohup", "setsid", "env", "exec", "find", "docker", "tmux", "screen", "script",
                 "flock", "nice", "strace", "make", "rebase", "bisect", "filter-branch", "foreach"}


def _mask(cmd):
    """Separate what the shell runs from the text it only carries.

    Returns (text, strings, docs), or None when a quote never closes. `text` is `cmd` with every
    quoted string replaced by "Q<n>" (a quoted single word such as a path stays, without its
    quotes), comments dropped and heredoc bodies taken out. `strings[n]` is (quote, content);
    `docs` holds (the line that opens a heredoc, its body)."""
    out, strings, docs, pending = [], [], [], []
    line, i, n = 0, 0, len(cmd)
    while i < n:
        c = cmd[i]
        if c == "\\" and i + 1 < n:
            out.append(" " if cmd[i + 1] == "\n" else "__" if cmd[i + 1] in "'\"`#" else cmd[i:i + 2])
            i += 2
        elif c in "'\"":
            j = i + 1
            while j < n and cmd[j] != c:
                j += 2 if c == '"' and cmd[j] == "\\" else 1
            if j >= n:
                return None
            s = cmd[i + 1:j]
            if re.fullmatch(r"[\w./~$:@%+=,-]*", s):
                out.append(s)
            else:
                strings.append((c, s))
                out.append(f'"Q{len(strings) - 1}"')
            i = j + 1
        elif c == "#" and (i == 0 or cmd[i - 1] in " \t\n;"):
            while i < n and cmd[i] != "\n":
                i += 1
        elif cmd.startswith("<<<", i):
            out.append("<<<")
            i += 3
        elif cmd.startswith("<<", i) and (m := HEREDOC.match(cmd, i)):
            pending.append((m.group(2) or m.group(3) or m.group(4), bool(m.group(1))))
            out.append("<<" + pending[-1][0])
            i = m.end()
        elif c == "\n":
            opener = "".join(out[line:])
            i += 1
            for delimiter, tabs in pending:
                body = []
                while i < n:
                    k = cmd.find("\n", i)
                    k = n if k < 0 else k
                    row, i = cmd[i:k], k + 1
                    if (row.lstrip("\t") if tabs else row) == delimiter:
                        break
                    body.append(row)
                docs.append((opener, "\n".join(body)))
            pending = []
            out.append("\n")
            line = len(out)
        else:
            out.append(c)
            i += 1
    return "".join(out), strings, docs


def _python_code(part, strings):
    """What `python3 -c <code>` in one simple command runs: its code, or None."""
    words = part.split()
    at = next((k for k, w in enumerate(words) if PYTHON.fullmatch(w)), None)
    for k in range(at + 1, len(words)) if at is not None else ():
        if re.fullmatch(r"-\w*c", words[k]):
            quoted = re.fullmatch(r'"Q(\d+)"', words[k + 1]) if k + 1 < len(words) else None
            return strings[int(quoted.group(1))][1] if quoted else " ".join(words[k + 1:])
        if not words[k].startswith("-"):
            break  # a script or module name: what follows are its arguments
    return None


def _python_reads(opener):
    """Whether the line that opens a heredoc gives it to python as the program to run
    (`python3 - <<`, `python3 - "$f" <<`, `python3 <<`), not as a script's input."""
    for part in SEPARATOR.split(opener):
        if "<<" not in part:
            continue
        words = REDIRECT.sub(" ", part.replace("<<", " <<")).split()
        at = next((k for k, w in enumerate(words) if PYTHON.fullmatch(w)), None)
        if at is not None:
            args = words[at + 1:next(k for k, w in enumerate(words) if w.startswith("<<"))]
            return "-" in args or all(a.startswith("-") for a in args)
    return False


def _python_problem(code, rules=None):
    if PYWRITE.search(code):
        return FILE_RULE, "shell python that writes a file: use the Edit or Write tool (read-only python is fine)"
    if PYSHELL.search(code):
        return next(((rule, why) for rx, rule, why in (CMD_RULES if rules is None else rules) if rx.search(code)), None)
    return None


def _commands(text):
    """The simple commands of a masked text that run something: (text, words), without those whose
    arguments are only printed or searched for (echo, grep) and without bare assignments."""
    for part in SEPARATOR.split(text):
        words = part.split()
        while words and (ASSIGNMENT.fullmatch(words[0]) or words[0] in KEYWORDS):
            words.pop(0)
        if words and words[0].rsplit("/", 1)[-1] not in MENTIONS:
            yield part, words


def _doc_kind(opener, body):
    """What a heredoc is to the line that opens it: "python" or "shell" when it is a program that
    runs (given to an interpreter, or saved as a script: to /tmp, since DOC_RULES refuse other
    places), None when it is text."""
    saved = SAVED_DOC.search(opener)
    target, shebang = saved.group(1) if saved else "", body.split("\n", 1)[0] if body.startswith("#!") else ""
    if _python_reads(opener) or target.endswith(".py") or "python" in shebang:
        return "python"
    if SHELL_DOC.search(opener) or target.endswith((".sh", ".bash")) or shebang.endswith("sh"):
        return "shell"
    return None


def _levels(cmd, depth=0, searches=True):
    """Everything in `cmd` that a shell runs, outermost first, each as _mask gives it: the command
    itself, then quoted strings that are command lines (after bash -c, ssh, xargs, find -exec and
    the like), substitutions inside double quotes, and heredocs that are shell scripts. With
    `searches` false, a runner whose command is a search or a print (`xargs grep '...'`,
    `find -exec grep`, `timeout 30 grep`) does not make its quoted pattern a command line."""
    text, strings, docs = _mask(cmd) or (cmd, [], [])  # a quote that never closes: the text as it is
    yield text, strings, docs
    if depth >= 3:
        return
    inner = []
    for part, words in _commands(text):
        names = {w.rsplit("/", 1)[-1] for w in words}
        if names & RUNS_ARGUMENT and (searches or not names & MENTIONS):
            inner += [strings[int(k)][1] for k in re.findall(r'"Q(\d+)"', part)]
    for quote, s in strings:
        if quote == '"':
            inner += [a or b for a, b in SUBSTITUTION.findall(s)]
    inner += [body for opener, body in docs if _doc_kind(opener, body) == "shell"]
    for code in inner:
        yield from _levels(code, depth + 1, searches)


def runs(cmd, pattern):
    """Whether `cmd` runs a command that matches `pattern`, as opposed to only mentioning one in a
    quoted string, a comment, an echo or a grep pattern."""
    return any(pattern.search(part) for text, _, _ in _levels(cmd) for part, _ in _commands(text))


def edit_problem(cmd, rules=None):
    """(rule, why) when `cmd` changes a file through the shell, else None. `rules` replaces
    CMD_RULES: a layer adds its own per-command rules (rx, rule, why) to the core's."""
    rules = CMD_RULES if rules is None else rules
    for text, strings, docs in _levels(cmd):
        for rx, rule, why in DOC_RULES:
            if rx.search(text):
                return rule, why
        for part, _ in _commands(text):
            for rx, rule, why in rules:
                if rx.search(part):
                    return rule, why
            if (code := _python_code(part, strings)) and (found := _python_problem(code, rules)):
                return found
        for opener, body in docs:
            if _doc_kind(opener, body) == "python" and (found := _python_problem(body, rules)):
                return found
    return None


def _restore(text, strings):
    """A masked text with its quoted strings put back (without their quotes)."""
    return re.sub(r'"Q(\d+)"', lambda m: strings[int(m.group(1))][1], text)


# A commit takes only the files it names: a directory `git add` and a commit pathspec that is a
# directory each take along whatever else changed there, another agent's edit included.
STAGE_RULE = "a commit in a shared checkout takes only the files you name"
STAGE_HOW = ("name your files: `git add <file> <file>` or `git add --pathspec-from-file=<list>`, check "
             "`git diff --cached --stat`, then `git commit -- <file> <file>`")
GIT_STAGES = re.compile(r"\bgit\b.*\b(?:add|commit)\b")
GIT_GLOBAL_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
COMMIT_VALUE = {"-m", "--message", "-F", "--file", "-C", "--reuse-message", "-c", "--reedit-message", "-t",
                "--template", "--author", "--date", "--cleanup", "--fixup", "--squash", "--trailer"}


def _covers_unnamed(spec, where):
    """Why the pathspec `spec` takes files not named one by one, or None for a file."""
    if spec in (".", "./", "*") or spec.startswith(":") or re.search(r"[*?\[]", spec):
        return f"`{spec}` matches every changed file it covers"
    if spec.endswith("/") or (where and os.path.isdir(os.path.join(where, os.path.expanduser(spec)))):
        return f"`{spec}` is a directory"
    return None


def _stage_part(words, where):
    """Why one git command (words after `git`) stages or commits unnamed files, or None."""
    it = iter(words)
    for w in it:
        if w in GIT_GLOBAL_VALUE:
            next(it, None)
        elif not w.startswith("-"):
            sub = w
            break
    else:
        return None
    if sub not in ("add", "commit"):
        return None
    specs, after_dashes = [], False
    for w in it:
        if after_dashes or not w.startswith("-") or w == "-":
            specs.append(w)
        elif w == "--":
            after_dashes = True
        elif sub == "add" and w in ("-A", "--all", "-u", "--update", "--no-ignore-removal"):
            return f"git add {w} stages every changed file"
        elif sub == "add" and w.startswith("-") and not w.startswith("--") and set(w[1:]) & {"A", "u"}:
            return f"git add {w} stages every changed file"
        elif sub == "commit" and w == "--all":
            return "git commit --all stages every changed tracked file"
        elif sub == "commit" and w in COMMIT_VALUE:
            next(it, None)
        elif sub == "commit" and not w.startswith("--"):
            for k, c in enumerate(w[1:]):
                if c == "a":
                    return f"git commit {w} stages every changed tracked file"
                if c in "mFCct":
                    if k == len(w) - 2:
                        next(it, None)
                    break
                if c in "Su":  # -S<key>, -u<mode>: the rest of the word is the value
                    break
    return next((f"git {sub}: {why}" for s in specs if (why := _covers_unnamed(s, where))), None)


def stage_problem(cmd, cwd=None, shared=None):
    """Why `cmd` stages or commits files it does not name (`git add <dir>|.|-A|-u|<glob>`,
    `git commit -a|<dir>`), else None. `shared` lists the checkouts the rule covers; None covers
    every place. Unknown `cwd` (a scanned log): the place is taken to be covered and only
    directories go unchecked."""
    where = cwd
    for text, strings, _ in _levels(cmd):
        for part, words in _commands(text):
            words = [_restore(w, strings) for w in words]
            if words[0] == "cd" and len(words) > 1:
                where = os.path.join(where or "", os.path.expanduser(words[1])) if where or words[1].startswith(("/", "~")) else None
                continue
            if words[0].rsplit("/", 1)[-1] != "git":
                continue
            here = where
            for k, w in enumerate(words[1:-1], 1):
                if w == "-C":
                    here = os.path.join(here or "", words[k + 1]) if here or words[k + 1].startswith("/") else None
            if here and shared is not None and not any(
                    os.path.realpath(here) == r or os.path.realpath(here).startswith(r + os.sep)
                    for r in map(os.path.realpath, shared)):
                continue
            if why := _stage_part(words[1:], here):
                return f"{why}, so another job's edit can go in with yours: {STAGE_HOW}"
    return None


# Outward actions: a push and every GitHub write.
# gh <family> <verb>: the verbs that only read (None: the whole family reads or is local). Every
# other verb counts as a write, and so does a family this table does not know, so a write nobody
# listed (lock, transfer, a label, a workflow run, a verb given as a variable) counts too.
# `gh api` is judged by its method (_api_problem). A layer that leaves a write open passes its own
# table as `reads`.
GH_READS = {"pr": {"view", "list", "diff", "checks", "status", "checkout"},
            "issue": {"view", "list", "status"},
            "release": {"view", "list", "download"},
            "project": {"view", "list", "item-list", "field-list"},
            "repo": {"view", "list", "clone"}, "run": {"view", "list", "watch", "download"},
            "workflow": {"view", "list"}, "label": {"list"}, "gist": {"view", "list"}, "cache": {"list"},
            "ruleset": {"view", "list", "check"}, "secret": {"list"}, "variable": {"list", "get"},
            "auth": {"status"}, "config": {"get", "list"}, "extension": {"list"}, "alias": {"list"},
            "org": {"list"}, "search": None, "status": None, "browse": None, "help": None, "version": None,
            "completion": None, "api": None}
GH_REPO = r"(?:(?:-R|--repo)(?:=|\s+)\S+\s+)*"
GH_VERB = re.compile(r"\bgh\s+" + GH_REPO + r"([a-z][\w-]*)(?:\s+" + GH_REPO + r"(\S+))?")
GH_API = re.compile(r"\bgh\s+api\b(.*?)(?=\bgh\s+api\b|\Z)", re.S)  # one match per call
GIT_PUSH = re.compile(r"\bgit\s+(?:(?:(?:-[Cc]|--git-dir|--work-tree|--namespace)(?:=|\s+)\S+|--?[\w-]+(?:=\S+)?)\s+)*"
                      r"(?:(?:subtree|lfs)\s+)?push(?![\w-])")
API_FIELD_FLAGS = {"-f", "-F", "--field", "--raw-field", "--input"}
API_VALUE_FLAGS = {"-H", "--header", "-q", "--jq", "-t", "--template", "--cache", "--hostname", "-p", "--preview"}
API_FIELD = re.compile(r"-[fF].+|--(?:raw-)?field=.*|--input=.*", re.S)
PY_STARTS = re.compile(r"\bsubprocess\b|\bos\.(?:system|popen|exec|spawn)")  # python that can start a process


def _api_problem(args):
    """Why a `gh api` call with these arguments writes, or None for a read. Without a method gh sends
    POST as soon as a field or an input is given; graphql is always POST, so there the query decides."""
    methods, fields, words = [], [], iter(args)
    for w in words:
        if w in API_VALUE_FLAGS:
            next(words, None)
        elif w in ("-X", "--method"):
            methods.append(next(words, ""))
        elif m := re.fullmatch(r"(?:-X|--method=)(.+)", w, re.S):
            methods.append(m.group(1))
        elif w in API_FIELD_FLAGS:
            fields.append(next(words, ""))
        elif API_FIELD.fullmatch(w):
            fields.append(w)
    if "graphql" in args:
        query = " ".join(fields)
        if re.search(r"\bmutation\b", query):
            return "gh api graphql with a mutation"
        if not re.search(r"query=\s*(?:query\b|\{)", query):
            return "gh api graphql whose query cannot be read here (a file or a variable; write a read query inline)"
        return None
    if writes := [m for m in methods if m.upper() not in ("GET", "HEAD")]:
        return f"gh api with method {writes[0]}"
    if methods:
        return None
    return "gh api with fields and no method (gh then sends POST; a read says -X GET)" if fields else None


def _outward_part(part, strings, reads=None):
    """The outward action one simple command takes ("git push", "gh pr merge", ...), or None."""
    reads_of = GH_READS if reads is None else reads
    if GIT_PUSH.search(part):
        return "git push"
    for family, verb in GH_VERB.findall(part):
        if family not in reads_of:
            return f"gh {family}"
        reads = reads_of[family]
        if reads is not None and verb and verb not in reads and verb not in ("--help", "-h", "help"):
            return f"gh {family} {verb}"
    for call in GH_API.findall(part):
        if why := _api_problem([_restore(w, strings) for w in call.split()]):
            return why
    return None


def _outward_python(code, reads=None):
    """The same for python that starts a process: its argument lists read as one command line. The
    whole program is read, so a string in it that names a write is taken for one."""
    return _outward_part(re.sub(r"[\[\]'\",()+]+", " ", code), [], reads) if PY_STARTS.search(code) else None


def _python_sources(cmd):
    """Every python program `cmd` gives to an interpreter (-c code and heredocs)."""
    for text, strings, docs in _levels(cmd):
        for part, _ in _commands(text):
            if code := _python_code(part, strings):
                yield code
        for opener, body in docs:
            if _doc_kind(opener, body) == "python":
                yield body


def outward_problem(cmd, reads=None):
    """The outward action `cmd` takes (a push or a GitHub write), else None. `reads` replaces
    GH_READS."""
    for text, strings, _ in _levels(cmd, searches=False):
        for part, _ in _commands(text):
            if found := _outward_part(part, strings, reads):
                return found
    return next((found for code in _python_sources(cmd) if (found := _outward_python(code, reads))), None)


def selftest():
    """Returns the failures: commands each detection must find, and commands it must let through
    (text that only mentions a command is not that command)."""
    edits = ["sed -i 's/a/b/' f.py", "sed -n 1p f && sed -i.bak x f", "perl -pi -e s/a/b/ f",
             "cat > out.md <<'EOF'\nx\nEOF", "cat >> log.md <<EOF\nx\nEOF",
             "python3 - <<'EOF'\nopen('f','w').write('x')\nEOF",
             "python3 -c \"import pathlib; pathlib.Path('f').write_text('x')\"",
             "find . -name '*.py' -exec sed -i 's/a/b/' {} +", "bash -c \"sed -i 's/a/b/' f.py\"",
             "ssh host 'sed -i s/a/b/ f'", "python3 -c \"import os; os.system('sed -i s/a/b/ f')\"",
             "cat > /tmp/fix.py <<'EOF'\nopen(p, \"w\").write(s)\nEOF\npython3 /tmp/fix.py && grep -c x f"]
    reads = ["sed -n 1,20p f.md", "python3 - <<'EOF'\nprint(open('f').read())\nEOF", "grep -n x f", "cat f.md",
             "echo \"use sed -i only on scratch files\"", "grep -n 'sed -i' tools/guard.py",
             "git commit -m \"guard: no sed -i in jobs\" -- tools/guard.py", "git stash",
             "python3 -c \"import sys; sys.stdout.write('x')\"",
             "cat > /tmp/notes.md <<'EOF'\nnever sed -i f; never open(p, \"w\").write(s)\nEOF",
             "cat <<'EOF'\nsed -i s/a/b/ f\ncat > f <<X\nEOF"]
    fails = [f"edit, not found: {c}" for c in edits if not edit_problem(c)]
    fails += [f"edit, found: {c}" for c in reads if edit_problem(c)]
    stages = ["git add .", "git add -A", "git add --all", "git add -u", "git add tools/", "git add 'paper/*.md'",
              "git commit -am 'x'", "git commit -a -m x", "git commit --all -m x", "bash -c 'git add -A && git commit -m x'"]
    named = ["git add tools/a.py tools/b.py", "git add --pathspec-from-file=/tmp/my-files.txt",
             "git commit -m x -- tools/a.py tools/b.py", "git commit -m 'git add -A takes every file' -- tools/a.py",
             "echo git add .", "grep -n 'git add -A' tools/guard.py", "git diff --cached --stat"]
    fails += [f"stage, not found: {c}" for c in stages if not stage_problem(c)]
    fails += [f"stage, found: {c}" for c in named if stage_problem(c)]
    if stage_problem("git add -A", "/tmp", shared=["/nonexistent/checkout"]):
        fails.append("stage: a place outside the covered checkouts is not covered")
    out = ["git push", "git push origin x", "git -C /x push origin x", "cd /x && git push", "bash -c 'git push origin x'",
           "ssh host 'cd r && git push'", "echo \"$(git push 2>&1)\"", "gh pr create --title x --body-file b.md",
           "gh pr merge 1 --squash", "gh pr \"$verb\" 12", "gh issue close 12", "gh release create v1",
           "gh -R o/r pr merge 1", "gh label create perf", "gh workflow run ci.yml", "gh project item-edit --id X",
           "gh api -X POST repos/o/r/issues/1/comments -f body=x", "gh api repos/o/r/issues -f title=x",
           "gh api graphql -f query='mutation{closeIssue(input:{issueId:\"I_1\"}){clientMutationId}}'",
           "gh api graphql -F query=@q.graphql",
           "python3 -c \"import subprocess; subprocess.run(['git', 'push', 'origin', 'x'])\"",
           "python3 - <<'EOF'\nimport subprocess\nsubprocess.run(['gh', 'pr', 'merge', '1'])\nEOF"]
    stay = ["git fetch --all --prune", "git pull --ff-only", "git log --grep push", "git config push.default simple",
            "git commit -m 'guard: git push is refused' -- tools/guard.py", "gh pr view 1 --json title", "gh pr diff 1",
            "gh pr --help", "gh issue list --label x", "gh api repos/o/r/pulls/1 -q .draft",
            "gh api -X GET search/issues -f q='repo:o/r is:pr'", "gh api graphql -f query='query{viewer{login}}'",
            "gh auth status", "echo git push", "grep -rn 'gh pr merge\\|git push' tools/",
            "cat <<'EOF'\ngit push\ngh pr merge 1\nEOF", "git ls-files | xargs grep -n 'git push'",
            "python3 -c \"print('git push is refused')\""]
    fails += [f"outward, not found: {c}" for c in out if not outward_problem(c)]
    fails += [f"outward, found: {c}" for c in stay if outward_problem(c)]
    if outward_problem("gh project item-edit --id X", reads=dict(GH_READS, project={"item-edit"})):
        fails.append("outward: a layer's own reads table is used")
    if not runs("git push", GIT_PUSH) or runs("echo git push", GIT_PUSH):
        fails.append("runs: a mention is not a run")
    return fails


if __name__ == "__main__":
    import sys
    problems = selftest()
    for p in problems:
        print("FAIL:", p)
    print("sstack_shell selftest", "ok" if not problems else f"{len(problems)} failures")
    sys.exit(1 if problems else 0)
