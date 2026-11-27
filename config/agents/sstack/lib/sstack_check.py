#!/usr/bin/env python3
"""Validate one sstack layer from its layer.json, the same way for every layer.

sstack is the owner's rule system (`../README.md`). A layer has the same parts
everywhere: always-loaded file(s), principles, a mode, playbooks, an enforcers table and a
history. This checker reads the layer's manifest and reports:

  size      an always-loaded file over its max_bytes, or a document over doc_max_bytes
  marker    a past-marker ("replaces", "until <date>", "(이전)", ...) outside history
  path      a named path that does not exist, or a `file:name` whose file lacks that name
  enforcer  a row of the enforcers table with no enforcer and no "doc only"
  part      a part named in the manifest that is missing
  example   a registered check whose refuse or allow example no longer holds (sstack_run.py)
  reconcile the checks and the enforcers tables out of step: a check with no row, a row naming a
            function that is gone, a check no hook point lists, a hook file without its call
  commit    a finding of the checks registered at the `commit` point
  component a part the layer adopts from another plugin that its pinned version does not have

It also prints, without failing: `[note]` a deferred commit finding, and `[warn]` an installed
version of a component that differs from the pinned one (compare it before using it).

Text inside backticks is a name, not prose: markers are not looked for there, and paths are
looked for only there. History files are exempt from the marker and path checks.

usage:
  sstack_check.py --layer <layer.json> [--layer <layer.json> ...]
  sstack_check.py --layer <layer.json> --always <file>   check a draft of the always-loaded file
  sstack_check.py --selftest

Exit status 1 when any problem is found. Why it exists: a rule file doubled within days of being
compressed, because each correction added a paragraph and replaced sentences stayed, and named
paths had gone stale unnoticed.
"""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

MARKER = re.compile(
    r"\breplaces\b|\breplaced by\b|\bsupersed\w*|\(until\b|\buntil \d{4}-\d\d-\d\d|"
    r"\(이전\)|이전 규칙|대체된|대체됨",
    re.I,
)
FENCE = re.compile(r"^```.*?^```[ \t]*$", re.M | re.S)
SPAN = re.compile(r"`([^`\n]+)`")
EXTENSIONS = (".md", ".py", ".sh", ".json", ".jsonl", ".toml", ".txt", ".tex", ".html", ".yml", ".yaml", ".mjs")
NOT_A_PATH = re.compile(r"[<>*${}|=()\[\]…]|\.\.\.|://|YYYY|^-|^\.$")
NAMED = re.compile(r"^(\S+\.(?:py|sh|json|md|toml)):(.+)$")
EMPTY_CELLS = {"", "-", "?", "tbd", "todo", "none", "n/a"}
PARTS = ("principles", "mode", "playbooks", "enforcers", "history")


def spans(text):
    """Backticked names outside fenced blocks."""
    return SPAN.findall(FENCE.sub("", text))


def prose(text):
    """The text with fenced blocks and backticked names removed."""
    return SPAN.sub("", FENCE.sub("", text))


def candidates(token, here, roots):
    p = Path(token).expanduser()
    if p.is_absolute():
        return [p]
    return [here / p] + [r / p for r in roots]


def path_problem(token, here, roots, generic, anchored_only=False):
    """Why the backticked token names something missing, or None when it is fine or not a path.

    A token with a file extension must exist. One without must exist only when it is anchored:
    absolute, or its first component exists beside the document or under a root. With
    anchored_only (manifest "check_paths": "anchored") the extension alone does not force the
    check: for layers whose documents also name files of other places (records in a data root)."""
    token = token.strip().rstrip(".,;:")
    name = None
    m = NAMED.match(token)
    if m:
        token, name = m.group(1), m.group(2).strip()
    if not token or re.search(r"\s", token) or NOT_A_PATH.search(token):
        return None
    if token in generic or Path(token).name in generic and "/" not in token:
        return None
    has_ext = token.lower().endswith(EXTENSIONS)
    if not has_ext and "/" not in token:
        return None
    cands = candidates(token, here, roots)
    found = next((c for c in cands if c.exists()), None)
    if found is None:
        if not has_ext and re.fullmatch(r"/[\w-]+", token):
            return None  # a slash command such as /init, not a path
        absolute = token.startswith(("/", "~"))
        first = Path(token).parts[0] if Path(token).parts else ""
        anchored = absolute or first in (".", "..") or any((b / first).exists() for b in [here] + roots)
        if anchored or (has_ext and not anchored_only):
            return f"`{token}` does not exist"
        return None  # e.g. a git ref such as origin/<branch>: not under any root
    if name and not re.fullmatch(r"\d+(?:-\d+)?", name):
        if found.is_file() and name not in found.read_text(errors="replace"):
            return f"`{token}` has no `{name}`"
    return None


def table_rows(text, column):
    """Rows (as dicts) of every markdown table that has a header cell containing `column`."""
    rows, head = [], None
    for line in text.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            head = None
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if head is None:
            head = cells if any(column.lower() in c.lower() for c in cells) else []
            continue
        if not head or all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        rows.append(dict(zip(head, cells)))
    return rows


def enforcer_problems(text):
    out = []
    rows = table_rows(text, "Enforcer")
    if not rows:
        return ["no table with an 'Enforcer' column"]
    for row in rows:
        key = next(k for k in row if "enforcer" in k.lower())
        rule = next(iter(row.values()), "")
        cell = row.get(key, "")
        if cell.strip().lower() in EMPTY_CELLS:
            out.append(f"rule '{rule[:60]}' has no enforcer and no 'doc only'")
        elif "doc only" not in cell.lower() and not SPAN.search(cell):
            out.append(f"rule '{rule[:60]}': enforcer '{cell[:40]}' names nothing in backticks")
    return out


def check_layer(manifest, always=None):
    """Problems of one layer as (kind, file, message) tuples."""
    manifest = Path(manifest).resolve()
    here = manifest.parent
    try:
        spec = json.loads(manifest.read_text())
    except (OSError, ValueError) as e:
        return [("part", str(manifest), f"cannot read the manifest: {e}")]
    roots = [(here / r).resolve() for r in spec.get("roots", [])]
    generic = set(spec.get("generic_names", []))
    anchored_only = spec.get("check_paths") == "anchored"
    doc_cap = spec.get("doc_max_bytes")
    out = []

    def listed(key):
        v = spec.get(key)
        if v is None:
            out.append(("part", str(manifest), f"the manifest names no '{key}'"))
            return []
        if isinstance(v, str) and v.startswith("external:"):
            return []
        return [v] if isinstance(v, str) else list(v)

    def read(rel):
        p = Path(rel).expanduser()
        p = p if p.is_absolute() else (here / p)
        if not p.is_file():
            out.append(("part", str(p), "missing"))
            return p, None
        return p, p.read_text(errors="replace")

    def text_checks(p, text):
        for m in MARKER.finditer(prose(text)):
            line = prose(text)[: m.start()].count("\n") + 1
            out.append(("marker", str(p), f"past-marker '{m.group(0)}' near line {line}: move the old rule to history"))
        seen = set()
        for tok in spans(text):
            why = path_problem(tok, p.parent, roots, generic, anchored_only)
            if why and why not in seen:
                seen.add(why)
                out.append(("path", str(p), why))

    loaded = spec.get("always_loaded", [])
    if not loaded:
        out.append(("part", str(manifest), "the manifest names no 'always_loaded' file"))
    for i, item in enumerate(loaded):
        rel = always if (always and i == 0) else item["path"]
        p, text = read(rel)
        if text is None:
            continue
        size = len(text.encode())
        if size > item["max_bytes"]:
            out.append(("size", str(p), f"{size} bytes, cap {item['max_bytes']}: merge or move rules, never raise the cap to pass"))
        text_checks(p, text)

    for key in ("principles", "mode", "playbooks"):
        for rel in listed(key):
            p, text = read(rel)
            if text is None:
                continue
            size = len(text.encode())
            if doc_cap and size > doc_cap:
                out.append(("size", str(p), f"{size} bytes, cap {doc_cap}"))
            text_checks(p, text)

    for rel in listed("enforcers"):
        p, text = read(rel)
        if text is None:
            continue
        text_checks(p, text)
        out.extend(("enforcer", str(p), why) for why in enforcer_problems(text))

    for rel in listed("history"):
        read(rel)
    return out


def sizes(manifest, always=None):
    manifest = Path(manifest).resolve()
    spec = json.loads(manifest.read_text())
    rows = []
    for i, item in enumerate(spec.get("always_loaded", [])):
        p = Path(always if (always and i == 0) else item["path"]).expanduser()
        p = p if p.is_absolute() else manifest.parent / p
        rows.append((str(p), p.stat().st_size if p.exists() else -1, item["max_bytes"]))
    for key in ("principles", "mode", "playbooks", "enforcers"):
        v = spec.get(key) or []
        for rel in [v] if isinstance(v, str) else v:
            if rel.startswith("external:"):
                continue
            p = manifest.parent / rel
            rows.append((str(p.resolve()), p.stat().st_size if p.exists() else -1, spec.get("doc_max_bytes") if key != "enforcers" else None))
    return rows


def staged(repo):
    """Paths staged in the repository that holds `repo`; empty when git cannot be asked."""
    import subprocess
    try:
        r = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--name-only"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return []
    return r.stdout.split() if r.returncode == 0 else []


def check_problems(manifest):
    """(problems, notes) of the checks the layer and the layers it extends register: examples that
    no longer hold, the checks and the enforcers tables out of step, and what the checks at the
    `commit` point find (a deferred one is a note). Nothing for a layer chain without checks."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import sstack_run
    manifest = Path(manifest).resolve()
    try:
        layers = sstack_run.chain(manifest)
    except (OSError, ValueError) as e:
        return [("part", str(manifest), f"cannot read a manifest this layer extends: {e}")], []
    if not any(spec.get("checks") for _, spec in layers):
        return [], []
    out = [("example", str(manifest), p) for p in sstack_run.examples(manifest)]
    out += [("reconcile", str(manifest), p) for p in sstack_run.reconcile(manifest)]
    notes = []
    for f in sstack_run.findings("commit", {"paths": staged(manifest.parent)}, manifest):
        (notes if f.defer else out).append(("commit", f"{f.layer}:{f.name}", f.text))
    return out, notes


def component_notes(manifest):
    """(problems, warnings) about the plugins a layer builds on. A component file (manifest
    "components") pins the version the layer was compared with and lists the parts it adopts and
    overrides, each with its path inside the plugin. A part the pinned version lacks is a problem.
    An installed version other than the pinned one is a warning: compare it with the lists before
    using it, then move the pin. A component that is not installed here is a warning too."""
    manifest = Path(manifest).resolve()
    try:
        spec = json.loads(manifest.read_text())
    except (OSError, ValueError):
        return [], []
    probs, warns = [], []
    for rel in spec.get("components", []):
        p = manifest.parent / rel
        try:
            comp = json.loads(p.read_text())
        except (OSError, ValueError) as e:
            probs.append(("component", str(p), f"cannot read the component file: {e}"))
            continue
        name, pinned = comp.get("component", p.stem), str(comp.get("pinned", ""))
        homes = [h for pat in comp.get("installed_in", [])
                 for h in sorted(Path("/").glob(str(Path(pat).expanduser()).lstrip("/"))) if h.is_dir()]
        versions = {v.name: v for h in homes for v in sorted(h.iterdir()) if v.is_dir()}
        if not versions:
            warns.append(("component", str(p), f"{name} is not installed here (looked in "
                          f"{', '.join(comp.get('installed_in', [])) or 'no place'}): its parts were not checked"))
            continue
        for v in sorted(set(versions) - {pinned}):
            warns.append(("component", str(p), f"{name} {v} is installed and this file pins {pinned}: compare {v} "
                          "with `adopted` and `overridden` before using it, then set `pinned` and `compared`"))
        if pinned not in versions:
            warns.append(("component", str(p), f"the pinned {name} {pinned} is not installed: its parts were not checked"))
            continue
        for part in comp.get("adopted", []) + comp.get("overridden", []):
            if part.get("path") and not (versions[pinned] / part["path"]).exists():
                probs.append(("component", str(p), f"{name} {pinned} has no `{part['path']}` ({part.get('part', '')})"))
    return probs, warns


def component_selftest():
    """The component check on a made-up plugin: returns the failures."""
    fails = []
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        for v in ("1.0", "1.1"):
            (root / "cache/m/tool" / v / "skills/a").mkdir(parents=True)
        comp = {"component": "tool", "pinned": "1.0", "installed_in": [str(root / "cache/*/tool")],
                "adopted": [{"part": "a", "path": "skills/a"}], "overridden": [{"part": "b", "path": "skills/b"}]}
        (root / "tool.json").write_text(json.dumps(comp))
        (root / "layer.json").write_text(json.dumps({"layer": "t", "components": ["tool.json"]}))
        probs, warns = component_notes(root / "layer.json")
        if len(probs) != 1 or "skills/b" not in probs[0][2]:
            fails.append(f"a part the pinned version lacks is a problem: {probs}")
        if len(warns) != 1 or "1.1 is installed" not in warns[0][2]:
            fails.append(f"another installed version is a warning: {warns}")
        (root / "tool.json").write_text(json.dumps(dict(comp, installed_in=[str(root / "none/*/tool")])))
        probs, warns = component_notes(root / "layer.json")
        if probs or len(warns) != 1 or "not installed here" not in warns[0][2]:
            fails.append(f"a component that is not installed is a warning only: {probs} {warns}")
    return fails


def selftest():
    good_enf =("| Rule | Text lives in | Level | Enforcer | Misses |\n|---|---|---|---|---|\n"
                "| pushes need approval | `mode.md` | 2 | `tools/guard.py:outward_problem` | - |\n"
                "| be kind | `mode.md` | 4 | doc only | - |\n")

    def build(root, **change):
        files = {
            "ALWAYS.md": "Read `rules/mode.md`. The base is `origin/trunk`. Run `/init`.\n",
            "rules/principles.md": "# P\nKeep it small.\n",
            "rules/mode.md": "# Mode\nRoute to `job.md`. The word `replaces` in backticks is a name.\n",
            "rules/job.md": "# Job\nSee `tools/guard.py`.\n",
            "rules/enforcers.md": good_enf,
            "rules/history.md": "The old rule (until 2026-11-20) replaces nothing. See `gone.md`.\n",
            "tools/guard.py": "def outward_problem(cmd):\n    return None\n",
        }
        extra = change.pop("__spec__", {})
        files.update(change)
        for rel, text in files.items():
            if text is None:
                continue
            f = root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        spec = {"layer": "t", "roots": [".."], "always_loaded": [{"path": "../ALWAYS.md", "max_bytes": 200}],
                "doc_max_bytes": 300, "principles": ["principles.md"], "mode": "mode.md", "playbooks": ["job.md"],
                "enforcers": "enforcers.md", "history": ["history.md"]}
        spec.update(extra)
        (root / "rules/layer.json").write_text(json.dumps(spec))
        return root / "rules/layer.json"

    cases = [
        ("clean layer", {}, None),
        ("always-loaded over its cap", {"ALWAYS.md": "x" * 300}, "size"),
        ("document over the cap", {"rules/job.md": "y" * 400}, "size"),
        ("past-marker in a rule", {"rules/mode.md": "# Mode\nThis replaces the 11-22 rule.\n"}, "marker"),
        ("dated until-marker", {"rules/job.md": "# Job\n(until 2026-11-26 the base was a trunk)\n"}, "marker"),
        ("Korean past-marker", {"rules/job.md": "# Job\n(이전) 규칙\n"}, "marker"),
        ("named path missing", {"rules/job.md": "# Job\nRun `tools/resume_at.sh`.\n"}, "path"),
        ("bare file name missing", {"ALWAYS.md": "Read `message-spec.md`.\n"}, "path"),
        ("enforcer function missing", {"rules/enforcers.md": good_enf.replace("outward_problem", "no_such_check")}, "path"),
        ("enforcer cell empty", {"rules/enforcers.md": good_enf.replace("doc only", "-")}, "enforcer"),
        ("enforcer names nothing", {"rules/enforcers.md": good_enf.replace("doc only", "the hook")}, "enforcer"),
        ("no enforcers table", {"rules/enforcers.md": "nothing here\n"}, "enforcer"),
        ("a part is missing", {"rules/principles.md": None}, "part"),
        ("anchored path missing in anchored mode", {"rules/job.md": "# Job\nRun `tools/resume_at.sh`; it writes `record.json`.\n",
                                                    "__spec__": {"check_paths": "anchored"}}, "path"),
        ("bare data file name passes in anchored mode", {"rules/job.md": "# Job\nIt writes `record.json`.\n",
                                                         "__spec__": {"check_paths": "anchored"}}, None),
    ]
    ok = True
    for name, change, want in cases:
        with tempfile.TemporaryDirectory() as d:
            got = check_layer(build(Path(d), **change))
        kinds = {k for k, _, _ in got}
        passed = (not got) if want is None else (kinds == {want})
        ok = ok and passed
        print(f"  {'ok  ' if passed else 'FAIL'} {name}: {sorted(kinds) or 'no problems'}")
        if not passed:
            for g in got:
                print("       ", g)
    fails = component_selftest()
    print(f"  {'ok  ' if not fails else 'FAIL'} component: a missing part is a problem, another version a warning")
    for f in fails:
        print("       ", f)
    ok = ok and not fails
    print("selftest", "ok" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--layer", action="append", default=[], help="a layer.json; may be given several times")
    ap.add_argument("--always", help="check this file in place of the layer's first always-loaded file (a draft)")
    ap.add_argument("--sizes", action="store_true", help="print each file's size and cap")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.layer:
        ap.error("give --layer <layer.json> or --selftest")
    if a.always:
        a.always = str(Path(a.always).resolve())  # relative to where the command runs, not to the manifest
    bad = 0
    for layer in a.layer:
        name = json.loads(Path(layer).read_text()).get("layer", layer) if Path(layer).is_file() else layer
        if a.sizes:
            for path, size, cap in sizes(layer, a.always):
                print(f"  {size:>7} / {cap if cap else '-':>6}  {path}")
        probs = check_layer(layer, a.always)
        notes = []
        if Path(layer).is_file():
            more, deferred = check_problems(layer)
            parts, warns = component_notes(layer)
            probs += more + parts
            notes = [("note", *n[1:]) for n in deferred] + [("warn", *w[1:]) for w in warns]
        bad += len(probs)
        print(f"sstack_check {name}: {'ok' if not probs else str(len(probs)) + ' problem(s)'}"
              + (f" ({len(notes)} note(s))" if notes else ""))
        for kind, path, why in notes:
            print(f"  [{kind}] {path}: {why}")
        for kind, path, why in probs:
            print(f"  [{kind}] {path}: {why}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
