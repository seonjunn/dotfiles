#!/usr/bin/env python3
"""sstack check runner: one way to write, register, run and audit the checks of every layer.

A check is one function `fn(event, ctx) -> None | text` marked with `@check(rule, refuse, allow)`:
the rule it enforces (the Rule cell of its enforcers row, word for word) and events it must refuse
and must let through. A layer's `layer.json` lists its checks per hook point; the active layers are
a layer and every layer it extends, so one call with a project's manifest runs the core's checks
too. `examples` runs every check on its own examples and `reconcile` compares the checks with the
enforcers tables in both directions; the layer checker (`sstack_check.py`) runs both, so a check
without a row, a row naming code that is gone, a check no hook point lists, a hook file that no
longer calls its checks and an example that no longer holds all fail a commit.

Manifest fields this runner reads (the rest belong to sstack_check.py):

  extends       manifests of the layers above this one
  check_dir     directory of this layer's check files (default "checks")
  import_paths  directories put on the import path for this layer's check files
  checks        hook point -> list of "<file>.py:<function>" or
                {"fn": ..., "sessions": ["coordinator"|"job"], "defer": true}
  settings      values the checks read through ctx.settings; a lower layer overrides a higher one
  wiring        hook point -> files that must call the checks there:
                "<file>" (must hold "sstack_run.py run <point>") or {"file": ..., "calls": "<text>"}

Hook points and their events:

  command  before a tool call   {"tool": "Bash", "command", "cwd"} or {"tool": "Edit", "path"}
  reply    before a reply ends  {"text"}
  launch   before a job starts  {"name", "path", "text"} of its brief
  post     before a post        {"command", "cwd", "body"}
  commit   before a commit      {"paths"}
  manual   no hook              whatever the tool that calls it gives

At `command` and `post` the first refusal ends the run; at `reply`, `launch` and `commit` every
finding is reported at once, because a rewrite is not checked again. A check listed with
"defer": true never stops the action: its finding is a note for the next turn (a reply that only
breaks a rule of form is not worth sending twice). A check that cannot be loaded or that raises
lets the action through with a line on stderr: a broken check must not lock every command,
the edit that would repair it included. `examples` reports such a check, and that runs at commit.

usage:
  sstack_run.py run <point> --layer <layer.json> [--session coordinator|job]   event JSON on stdin
  sstack_run.py examples --layer <layer.json>
  sstack_run.py reconcile --layer <layer.json>
  sstack_run.py list --layer <layer.json>
  sstack_run.py audit-table <enforcers.md> --root <dir>     what an existing table's cells name
  sstack_run.py selftest

Exit status: `run` 2 when a check refuses (the status a Claude Code hook needs), the others 1 on
any problem.
"""
import argparse
import ast
import importlib.util
import json
import re
import sys
import tempfile
from collections import namedtuple
from pathlib import Path

POINTS = ("command", "reply", "launch", "post", "commit", "manual")
COLLECT_ALL = {"reply", "launch", "commit"}
CELL_REF = re.compile(r"`([^`\s]+\.py):([A-Za-z_]\w*)`")
Finding = namedtuple("Finding", "layer name rule text defer")


def check(rule, refuse, allow):
    """Mark a function as a check. `rule` is the Rule cell of its enforcers row, word for word.
    `refuse` and `allow` are events the check must refuse and must let through; an event's
    `_files` gives the state files the example reads through ctx.read, `_settings` its settings."""
    def wrap(fn):
        fn.sstack = {"rule": rule, "refuse": list(refuse), "allow": list(allow)}
        return fn
    return wrap


class Ctx:
    """What a check may read besides its event: the layer's directory, the session kind, the
    settings of the active layers, and state files (paths relative to the layer's directory)."""

    def __init__(self, layer_dir, session="coordinator", settings=None, files=None):
        self.layer_dir, self.session, self.settings, self._files = Path(layer_dir), session, settings or {}, files

    def path(self, rel):
        p = Path(rel).expanduser()
        return p if p.is_absolute() else self.layer_dir / p

    def read(self, rel):
        if self._files is not None:
            return self._files.get(rel, "")
        p = self.path(rel)
        return p.read_text(errors="replace") if p.is_file() else ""


def chain(manifest):
    """The active layers: this one first, then every layer it extends."""
    out, seen, todo = [], set(), [Path(manifest).expanduser().resolve()]
    while todo:
        m = todo.pop(0)
        if m in seen:
            continue
        seen.add(m)
        spec = json.loads(m.read_text())
        out.append((m, spec))
        todo += [(m.parent / Path(e).expanduser()).resolve() for e in spec.get("extends", [])]
    return out


def settings(manifest):
    """The settings of the active layers, a lower layer's value over a higher one's. A relative
    path in a setting is the layer's business: ctx.path resolves against the lowest layer."""
    merged = {}
    for _, spec in reversed(chain(manifest)):
        merged.update(spec.get("settings") or {})
    return merged


_modules = {}


def load(layer_dir, ref, import_paths=()):
    """The function a manifest entry `<file>.py:<name>` names, or (None, why)."""
    rel, _, name = ref.rpartition(":")
    path = (Path(layer_dir) / rel).resolve()
    if not path.is_file():
        return None, f"{ref}: no file {path}"
    if path not in _modules:
        for d in [Path(__file__).resolve().parent] + [(Path(layer_dir) / p).resolve() for p in import_paths]:
            if str(d) not in sys.path:
                sys.path.insert(0, str(d))
        spec = importlib.util.spec_from_file_location(f"sstack_checks_{len(_modules)}", path)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception as e:  # a check file that does not import is a problem, not a crash
            return None, f"{ref}: {path} does not load ({type(e).__name__}: {e})"
        _modules[path] = mod
    fn = getattr(_modules[path], name, None)
    if not callable(fn):
        return None, f"{ref}: no function `{name}` in {path}"
    if not hasattr(fn, "sstack"):
        return None, f"{ref}: `{name}` is not marked with @check (rule, refuse, allow)"
    return fn, None


Entry = namedtuple("Entry", "layer here point ref sessions defer import_paths")


def registered(manifest, point=None):
    """Every check the active layers list, the highest layer's first (the core before a project,
    so a project's check that uses something up, such as an approval, runs after the core's)."""
    for m, spec in reversed(chain(manifest)):
        for p, entries in (spec.get("checks") or {}).items():
            if point and p != point:
                continue
            for e in entries:
                e = {"fn": e} if isinstance(e, str) else e
                yield Entry(spec.get("layer", m.parent.name), m.parent, p, e["fn"], e.get("sessions"),
                            bool(e.get("defer")), tuple(spec.get("import_paths", [])))


def findings(point, event, manifest, session="coordinator"):
    """What the checks registered at `point` find in `event`, as Finding rows. At a point that
    stops on the first refusal, nothing runs after a finding that is not deferred."""
    out, values = [], settings(manifest)
    lowest = Path(manifest).expanduser().resolve().parent
    for e in registered(manifest, point):
        if e.sessions and session not in e.sessions:
            continue
        fn, why = load(e.here, e.ref, e.import_paths)
        if fn is None:
            print(f"sstack: check skipped, it cannot be loaded ({why})", file=sys.stderr)
            continue
        try:
            found = fn(event, Ctx(lowest, session, values))
        except Exception as ex:
            print(f"sstack: check skipped, it raised ({e.layer}:{fn.__name__}: {type(ex).__name__}: {ex})", file=sys.stderr)
            continue
        if found:
            out.append(Finding(e.layer, fn.__name__, fn.sstack["rule"], found, e.defer))
            if point not in COLLECT_ALL and not e.defer:
                break
    return out


def say(f):
    return f"sstack refused ({f.layer}:{f.name}): {f.text} (Rule: {f.rule}.)"


def run(point, event, manifest, session="coordinator"):
    """The refusal texts for `event` at `point`: empty when the action may go on. Deferred
    findings alone never refuse; when something else does, a point that reports everything at
    once names them too, so one rewrite fixes all."""
    found = findings(point, event, manifest, session)
    if not any(not f.defer for f in found):
        return []
    return [say(f) for f in found if point in COLLECT_ALL or not f.defer]


def examples(manifest):
    """Problems found by running every registered check on its own examples."""
    out, seen = [], set()
    for e in registered(manifest):
        if (e.here, e.ref) in seen:
            continue
        seen.add((e.here, e.ref))
        fn, why = load(e.here, e.ref, e.import_paths)
        if fn is None:
            out.append(why)
            continue
        meta = fn.sstack
        if not meta["refuse"] or not meta["allow"]:
            out.append(f"{e.layer}:{fn.__name__}: needs at least one refuse and one allow example")
        for kind, events in (("refuse", meta["refuse"]), ("allow", meta["allow"])):
            for ev in events:
                ev = dict(ev)
                ctx = Ctx(e.here, "coordinator", ev.pop("_settings", {}), ev.pop("_files", {}))
                try:
                    got = fn(ev, ctx)
                except Exception as ex:
                    out.append(f"{e.layer}:{fn.__name__}: example raised {type(ex).__name__}: {ex}")
                    continue
                if bool(got) != (kind == "refuse"):
                    out.append(f"{e.layer}:{fn.__name__}: example should be {'refused' if kind == 'refuse' else 'allowed'} but was "
                               f"{'refused' if got else 'allowed'}: {json.dumps(ev, ensure_ascii=False)[:120]}")
    return out


def table_rows(text):
    """(rule cell, enforcer cell) of every markdown table row under a header with an Enforcer column."""
    rows, head = [], None
    for line in text.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            head = None
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if head is None:
            head = cells if any("enforcer" in c.lower() for c in cells) else []
            continue
        if not head or all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        row = dict(zip(head, cells))
        rows.append((cells[0], next(v for k, v in row.items() if "enforcer" in k.lower())))
    return rows


def definitions(path):
    """(functions, other names) a Python file defines at any depth: functions, and classes and
    assigned names (a constant a row may name)."""
    funcs, names = set(), set()
    for n in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.add(n.name)
        elif isinstance(n, ast.ClassDef):
            names.add(n.name)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                names |= {x.id for x in ast.walk(t) if isinstance(x, ast.Name)}
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in n.names}
    return funcs, names


def reconcile(manifest):
    """Problems between the checks and the enforcers tables of the active layers, both ways."""
    out = []
    layers = chain(manifest)
    tables = {}  # layer dir -> rows
    for m, spec in layers:
        enf = spec.get("enforcers")
        if isinstance(enf, str) and not enf.startswith("external:") and (m.parent / enf).is_file():
            tables[m.parent] = table_rows((m.parent / enf).read_text())
    norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()
    listed = {}  # (layer dir, ref) -> points
    paths = {}   # (layer dir, ref) -> import paths
    for e in registered(manifest):
        listed.setdefault((e.here, e.ref), []).append(e.point)
        paths[(e.here, e.ref)] = e.import_paths
        if e.point not in POINTS:
            out.append(f"{e.layer}: `{e.ref}` is listed at an unknown hook point '{e.point}'")

    # 1. code -> table: a registered check has a row with its rule, whose Enforcer names it.
    for (here, ref), points in listed.items():
        fn, why = load(here, ref, paths[(here, ref)])
        if fn is None:
            out.append(why)
            continue
        rows = [(d, r, c) for d, rs in tables.items() for r, c in rs if norm(r) == norm(fn.sstack["rule"])]
        if not rows:
            out.append(f"`{ref}` enforces '{fn.sstack['rule']}' but no enforcers row has that rule")
        elif not any(re.search(r"\b" + re.escape(fn.__name__) + r"\b", c) for _, _, c in rows):
            out.append(f"`{ref}`: the row '{fn.sstack['rule']}' does not name `{fn.__name__}` as its enforcer")

    for m, spec in layers:
        here = m.parent
        check_dir = (here / spec.get("check_dir", "checks")).resolve()
        roots = [here] + [(here / r).resolve() for r in spec.get("roots", [])]
        # 2. table -> code: a `file.py:name` an Enforcer cell names is defined in that file (a text
        #    match is not enough: a deleted function whose name stays in a comment is gone), and a
        #    function of this layer's check files is listed at a hook point.
        for rule, cell in tables.get(here, []):
            for rel, name in CELL_REF.findall(cell):
                path = next((r / rel for r in roots if (r / rel).is_file()), None)
                if path is None:
                    continue  # a missing file is the layer checker's finding (kind "path")
                funcs, names = definitions(path)
                if name not in funcs | names:
                    out.append(f"row '{rule[:50]}': `{rel}` defines no `{name}`")
                elif path.resolve().is_relative_to(check_dir) and not any(
                        h == here and r.endswith(f":{name}") for h, r in listed):
                    out.append(f"row '{rule[:50]}': `{rel}:{name}` is a check file's function but no hook point lists it")
        # 3. a function marked @check that no hook point lists runs nowhere.
        for path in sorted(check_dir.glob("*.py")) if check_dir.is_dir() else []:
            for name in sorted(definitions(path)[0]):
                ref = f"{path.relative_to(here.resolve()) if path.is_relative_to(here.resolve()) else Path(spec.get('check_dir', 'checks')) / path.name}:{name}"
                fn, _ = load(here, ref, tuple(spec.get("import_paths", [])))
                if fn is not None and (here, ref) not in listed:
                    out.append(f"`{ref}` is marked as a check but no hook point lists it")
    # 4. wiring: the lowest layer's manifest names, for every point that has checks anywhere in
    #    the chain, the files that call them there; each must hold its call.
    top, spec = layers[0]
    wiring = spec.get("wiring")
    if wiring is not None:
        for point in sorted({p for ps in listed.values() for p in ps} - {"manual"}):
            files = wiring.get(point, [])
            if not files:
                out.append(f"{spec.get('layer')}: checks are listed at '{point}' but the manifest names no file that calls them there")
            for f in files:
                f = {"file": f} if isinstance(f, str) else f
                calls = f.get("calls", f"sstack_run.py run {point}")
                p = Path(f["file"]).expanduser()
                p = p if p.is_absolute() else top.parent / p
                if not p.is_file():
                    out.append(f"{spec.get('layer')}: wiring file `{f['file']}` ('{point}') does not exist")
                elif calls not in p.read_text(errors="replace"):
                    out.append(f"{spec.get('layer')}: `{f['file']}` does not call `{calls}` ('{point}')")
    return out


def audit_table(table, root):
    """For an existing enforcers table: what each `file.py:name` cell names."""
    out = []
    for rule, cell in table_rows(Path(table).read_text()):
        for rel, name in CELL_REF.findall(cell):
            p = Path(root) / rel
            if not p.is_file():
                kind = "missing file"
            else:
                funcs, names = definitions(p)
                kind = "function" if name in funcs else "name" if name in names else "text only"
            out.append((kind, f"{rel}:{name}", rule))
    return out


def selftest():
    """The runner refuses what it must: a wrong example, a check with no row, a row naming a
    function that is gone, a marked check listed nowhere, and a point that is not wired."""
    here = Path(__file__).resolve().parent
    good = here / "fixtures" / "project" / "layer.json"
    ok = True

    def expect(name, probs, want):
        nonlocal ok
        passed = (not probs) if want is None else any(want in p for p in probs)
        ok = ok and passed
        print(f"  {'ok  ' if passed else 'FAIL'} {name}: {len(probs)} problem(s)")
        if not passed:
            for p in probs:
                print("       ", p)

    expect("fixture layers: examples", examples(good), None)
    expect("fixture layers: reconcile", reconcile(good), None)
    run_ = lambda point, ev, **kw: run(point, ev, good, **kw)
    expect("command point refuses a shell edit (core check, reached through the project layer)",
           run_("command", {"command": "sed -i 's/a/b/' f.py"}), "core-fixture:shell_edit")
    expect("command point refuses a reviewer (project check)",
           run_("command", {"command": "gh pr edit 12 --add-reviewer someone"}), "project-fixture:no_reviewer")
    expect("command point lets a read through", run_("command", {"command": "sed -n 1,20p f.md"}), None)
    gap = "**TL;DR**\n- **PR #9 게시**: x\n\n## 다른 것\n내용\n"
    expect("a deferred finding alone does not refuse a reply", run_("reply", {"text": gap}), None)
    found = findings("reply", {"text": gap}, good)
    expect("... and is still found, as a note", [f.name for f in found if f.defer], "tldr_summarizes_body")
    both = gap + "\n## 결정할 것\n\na. 다른 결정: x\n"
    expect("a refusal at the reply point names the deferred finding too", run_("reply", {"text": both}), "tldr_summarizes_body")
    expect("... beside the finding that refused", run_("reply", {"text": both}), "label_keeps_decision")
    expect("a coordinator-only check is skipped in a job", run_("reply", {"text": both}, session="job"), None)

    import shutil

    def broken(edit):
        d = Path(tempfile.mkdtemp(prefix="sstack-fixture-"))
        shutil.copytree(here / "fixtures", d / "fixtures")
        edit(d / "fixtures")
        probs = examples(d / "fixtures/project/layer.json") + reconcile(d / "fixtures/project/layer.json")
        shutil.rmtree(d)
        return probs

    def sub(rel, old, new):
        def edit(root):
            f = root / rel
            text = f.read_text()
            assert old in text, (rel, old)
            f.write_text(text.replace(old, new))
        return edit

    expect("an example that no longer holds", broken(sub("project/checks/github.py", '"gh pr view 12"', '"gh pr edit 12 --add-reviewer x"')), "should be allowed")
    expect("a check whose rule has no row", broken(sub("project/enforcers.md", "No reviewer is requested by an agent", "Reviewers")), "no enforcers row has that rule")
    expect("a row naming a function that is gone", broken(sub("core/enforcers.md", "shell.py:shell_edit", "shell.py:no_such_check")), "defines no `no_such_check`")
    expect("a marked check that no hook point lists", broken(sub("project/layer.json", '"checks/brief.py:korean_summary"', '"checks/github.py:no_reviewer"')), "no hook point lists it")
    expect("a hook point that is not wired", broken(sub("project/hook-settings.example.json", "sstack_run.py run command", "old_guard.py --hook")), "does not call `sstack_run.py run command`")
    expect("a check file that does not import", broken(sub("project/checks/github.py", "import re", "import no_such_module")), "does not load")

    core = here.parent / "layer.json"  # the real core layer, beside this library
    if core.is_file():
        expect("core layer: examples", examples(core), None)
        expect("core layer: reconcile", reconcile(core), None)
        expect("core layer alone refuses a shell edit", run("command", {"command": "sed -i 's/a/b/' f.py"}, core), "core:shell_edit")
        # Detecting an outward action is the core's; refusing one needs an approval channel,
        # so the core registers no check that does.
        expect("core layer alone refuses no outward action", run("command", {"command": "git push origin x"}, core)
               + run("command", {"command": "gh pr merge 1 --squash"}, core), None)
    print("selftest", "ok" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=["run", "examples", "reconcile", "list", "audit-table", "selftest"])
    ap.add_argument("target", nargs="?")
    ap.add_argument("--layer")
    ap.add_argument("--root")
    ap.add_argument("--session", default="coordinator")
    a = ap.parse_args()
    if a.action == "selftest":
        return selftest()
    if a.action == "audit-table":
        rows = audit_table(a.target, a.root)
        for kind in ("function", "name", "text only", "missing file"):
            print(f"{kind}: {sum(1 for k, _, _ in rows if k == kind)}")
        for kind, ref, rule in rows:
            if kind not in ("function", "name"):
                print(f"  [{kind}] {ref}  (row: {rule[:60]})")
        return 0
    if a.action == "list":
        for e in registered(a.layer):
            fn, why = load(e.here, e.ref, e.import_paths)
            print(f"{e.point:8} {e.layer}:{e.ref.rpartition(':')[2]}{' (deferred)' if e.defer else ''}"
                  f"{' ' + '/'.join(e.sessions) if e.sessions else ''}  {fn.sstack['rule'] if fn else why}")
        return 0
    if a.action == "run":
        found = findings(a.target, json.load(sys.stdin), a.layer, a.session)
        refusing = any(not f.defer for f in found)
        for f in found:
            if refusing and (a.target in COLLECT_ALL or not f.defer):
                print(say(f), file=sys.stderr)
            elif not refusing:
                print(f"sstack note ({f.layer}:{f.name}): {f.text} (Rule: {f.rule}.)")
        return 2 if refusing else 0
    probs = examples(a.layer) if a.action == "examples" else reconcile(a.layer)
    print(f"sstack {a.action}: {'ok' if not probs else str(len(probs)) + ' problem(s)'}")
    for p in probs:
        print("  " + p)
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
