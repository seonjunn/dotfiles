"""Reading a reply: the functions the reply checks of every layer share.

Nothing here knows a project: word lists, registries and repositories are arguments. A check in
a layer's `checks` directory calls these and decides what to refuse.

  strip_code      the reply without code blocks and backticked names
  term_matches    banned patterns found in a text
  tldr_gaps       TL;DR lines whose bold lead never comes back in the body
  decision_lines  (label, title) of each line under the decision heading
  same_decision   whether two titles name one decision (a reworded title still does)
  label_problems  labels of open decisions used for a different decision
  hash_hits       commit hashes named in a reply
"""
import math
import re
import subprocess


def strip_code(s):
    s = re.sub(r"```.*?```", " ", s, flags=re.S)
    return re.sub(r"`[^`\n]*`", " ", s)


def term_matches(body, pats, own_case=False):
    """The patterns of `pats` found in `body`, as the matched text. By default case is ignored.
    With `own_case` a pattern keeps the case it is written in, so an upper-case pattern does not
    match the ordinary lower-case word; a capital that only starts a word still matches the
    lower-case pattern."""
    found = []
    for p in pats:
        if own_case:
            m = re.search(p, body) or re.search(p, re.sub(r"\b[A-Z](?=[a-z])", lambda c: c.group(0).lower(), body))
        else:
            m = re.search(p, body, re.I)
        if m:
            found.append(m.group(0))
    return found


def tldr_gaps(text):
    """TL;DR lines whose bold lead never comes back in the body. Lenient: a line passes if any
    word of two or more characters from its bold lead appears in the body after the TL;DR."""
    m = re.search(r"\*\*TL;DR\*\*\s*\n((?:\s*-.*\n?)+)", text)
    if not m:
        return []
    body = strip_code(text[m.end():])
    gaps = []
    for line in m.group(1).splitlines():
        b = re.search(r"\*\*(.+?)\*\*", line)
        if not b:
            continue
        # Latin/number runs and Hangul runs separately, so "#142의" yields "#142": a particle
        # attached to a term must not hide the term.
        words = [w for w in re.findall(r"[A-Za-z0-9#._/-]{2,}|[가-힣]{2,}", b.group(1)) if not re.fullmatch(r"\d+", w)]
        if words and any(w in body for w in words):
            continue
        # A short or label-like lead: judge by the rest of the line instead; it passes when at
        # least two of its words come back in the body.
        rest = [w for w in re.findall(r"[A-Za-z0-9#._/-]{3,}|[가-힣]{2,}", line[b.end():])]
        if sum(1 for w in set(rest) if w in body) >= 2:
            continue
        if words or rest:
            gaps.append(b.group(1))
    return gaps


DECISIONS = re.compile(r"^##\s*결정할 것\s*$", re.M)
DECISION_LINE = re.compile(r"\s*([a-z]{1,2}|[ㄱ-ㅎ])\.\s+([^:：]{1,60})")


def decision_lines(text, heading=DECISIONS):
    """(label, title) for each labelled line of the reply's last decision section; the title is
    the text before the first colon."""
    sec = heading.split(text)
    if len(sec) < 2:
        return []
    return [(m.group(1), m.group(2).strip()) for l in sec[-1].splitlines() if (m := DECISION_LINE.match(l))]


PARTICLE = re.compile(r"(으로|에서|에게|까지|부터|을|를|이|가|은|는|의|에|와|과|로|도|만)$")
REF = re.compile(r"#\d+|\b\d{2,}\b")


def _title_words(title):
    out = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9_.+-]*|[가-힣]+", title):
        if re.match(r"[가-힣]", w):
            short = PARTICLE.sub("", w)
            w = short if len(short) >= 2 else w
        if len(w) >= 2:
            out.add(w.lower())
    return out


def same_decision(old, new):
    """Whether the titles `old` and `new` name one decision. A title may be reworded between
    replies: it still names the decision when it shares more than half of the shorter title's
    words (Korean particles removed), or a number (an issue, a PR) and at least one word. Two
    titles that both carry numbers and share none of them are different decisions whatever
    words they share."""
    if re.sub(r"\W+", "", old).lower() == re.sub(r"\W+", "", new).lower():
        return True
    refs_old, refs_new = set(REF.findall(old)), set(REF.findall(new))
    if refs_old and refs_new and not refs_old & refs_new:
        return False
    a, b = _title_words(old), _title_words(new)
    if not a or not b:
        return bool(refs_old & refs_new)
    if refs_old & refs_new:
        return bool(a & b)
    return len(a & b) >= min(len(a), len(b)) // 2 + 1


def label_problems(text, registry):
    """A label keeps its decision while that decision is open. `registry` maps the label of each
    open decision to its title. Returns (bad, new): `bad` lists labels the reply uses for a
    different decision; `new` maps labels the registry does not hold to their titles. A reworded
    title of the registered decision is neither."""
    bad, new = [], {}
    for lab, title in decision_lines(text):
        old = registry.get(lab)
        if old and not same_decision(old, title):
            bad.append(f"{lab}. is open as '{old}', now used for '{title}'")
        elif not old:
            new[lab] = title
    return bad, new


HASH = re.compile(r"(?<![0-9A-Za-z_/.-])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,40}(?![0-9A-Za-z_])")
COMMIT_CUE = re.compile(r"(?i)(?:commit|커밋|hash|해시|\bsha|\brev|HEAD)\W{0,3}$")


def names_commit(words, repos):
    """Those of `words` that name a commit in one of `repos`. A prefix git calls ambiguous
    counts; when git cannot be asked, every word counts."""
    found = set()
    for repo in repos:
        try:
            r = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch-check"],
                               input="".join(f"{w}^{{commit}}\n" for w in words),
                               capture_output=True, text=True, timeout=4)
        except (OSError, subprocess.SubprocessError):
            return set(words)
        answers = r.stdout.splitlines()
        if r.returncode or len(answers) != len(words):
            return set(words)
        found |= {w for w, answer in zip(words, answers) if not answer.endswith(" missing")}
    return found


def hash_hits(text, names):
    """Commit hashes in a reply, inside backticks too; code blocks are exempt (commands). A
    hex-looking word is a commit hash when `names(words)` says it names a commit, or when the
    reply itself calls it one ("commit 0123abc"). An artifact identity or a word that only looks
    like hex is neither and passes."""
    body = re.sub(r"```.*?```", " ", text, flags=re.S)
    body = re.sub(r"https?://\S+", " ", body)
    words, called = set(), set()
    for m in HASH.finditer(body):
        words.add(m.group(0))
        if COMMIT_CUE.search(body[max(0, m.start() - 16):m.start()].rstrip("`")):
            called.add(m.group(0))
    return sorted(called | names(sorted(words))) if words else []


def selftest():
    ok = not tldr_gaps("**TL;DR**\n- **보드 수정**: x\n\n## 보드\n보드 수정 내용\n") \
        and tldr_gaps("**TL;DR**\n- **PR #9 게시**: x\n\n## 다른 것\n내용\n")
    ours = lambda words: {w for w in words if w == "ab12345"}
    ok = ok and hash_hits("base `ab12345` 위", ours) == ["ab12345"] \
        and not hash_hits("PR #12, 8,376,320 B, deadline", ours) \
        and not hash_hits("```\ngit show ab12345\n```", ours) \
        and not hash_hits("identity 0123abcd4567, decade10", ours) \
        and hash_hits("another project's commit `0123abcd4567`", ours) == ["0123abcd4567"]
    ok = ok and term_matches("the Alpha Stage build", [r"\balpha stage\b"]) \
        and not term_matches("today", [r"\bTODAY\b"], own_case=True)
    # A reworded title is the same decision; a different subject or another number is not.
    same = [("검사를 어느 층에 둘지", "검사를 둘 층"), ("배포 파일의 자리", "배포 파일을 둘 자리와 이름"),
            ("PR #12 review 게시", "#12 review 올리기"), ("\"묻지 않고 돌려 봄\" 규칙", "묻지 않고 돌려 보는 규칙")]
    different = [("배포 파일의 자리", "임시 link를 commit할지"), ("PR #12 review 게시", "PR #13 review 게시"),
                 ("검사 틀 이행", "밖으로 나가는 행동을 막는 검사의 위치"), ("#12 merge", "#12 reviewer 지정")]
    ok = ok and all(same_decision(a, b) for a, b in same) and not any(same_decision(a, b) for a, b in different)
    reply = "x\n\n## 결정할 것\n\nc. 검사를 둘 층: 추천은 x\nd. 새 결정: y\n"
    bad, new = label_problems(reply, {"c": "검사를 어느 층에 둘지"})
    ok = ok and not bad and new == {"d": "새 결정"}
    bad, _ = label_problems(reply, {"c": "배포 파일의 자리"})
    ok = ok and len(bad) == 1
    print("sstack_reply selftest", "ok" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    import sys
    sys.exit(selftest())
