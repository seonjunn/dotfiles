"""Core checks at the `reply` point: the form of a reply to the owner.

A layer gives what a check needs through settings; a check whose setting is absent finds nothing,
so a layer without a label registry does not run the label check.

  label_registry   file that maps the label of each open decision to its title
  repos            repositories whose commits a reply may not name by hash

Which finding stops a reply is the manifest's choice (`"defer": true`). The core defers the two
about form: a reply sent twice costs the owner more than a TL;DR line without a section.
"""
import json

import sstack_reply
from sstack_run import check


@check(
    rule="Explicit TL;DR first; every TL;DR line summarizes the body",
    refuse=[{"text": "**TL;DR**\n- **PR #9 게시**: x\n\n## 다른 것\n내용\n"}],
    allow=[{"text": "**TL;DR**\n- **보드 수정**: x\n\n## 보드\n보드 수정 내용\n"},
           {"text": "짧은 답. TL;DR 없음.\n"}],
)
def tldr_summarizes_body(event, ctx):
    gaps = sstack_reply.tldr_gaps(event.get("text", ""))
    if not gaps:
        return None
    return ("these TL;DR lines have no section in the body: " + "; ".join(gaps)
            + ". Every TL;DR line summarizes a part of the body; add that part or drop the line")


_REGISTRY = {"_settings": {"label_registry": "labels.json"},
             "_files": {"labels.json": "{\"c\": \"배포 파일의 자리\", \"d\": \"PR #12 review 게시\"}"}}


@check(
    rule="Decision list last; one label per open decision, lowest free letter",
    refuse=[dict(_REGISTRY, text="## 결정할 것\n\nc. 임시 link를 commit할지: 추천은 안 함\n"),
            dict(_REGISTRY, text="## 결정할 것\n\nd. PR #13 review 게시: 추천은 게시\n")],
    allow=[dict(_REGISTRY, text="## 결정할 것\n\nc. 배포 파일을 둘 자리와 이름: 추천은 x\n"),
           dict(_REGISTRY, text="## 결정할 것\n\nd. #12 review 올리기: 추천은 게시\ne. 새 결정: y\n"),
           {"text": "## 결정할 것\n\nc. 등록부가 없는 층: 검사하지 않음\n"}],
)
def label_keeps_decision(event, ctx):
    """An open label keeps its decision. The check keys on the decision, not on the title's
    letters: a reworded title of the registered decision passes."""
    registry = ctx.settings.get("label_registry")
    if not registry:
        return None
    try:
        open_labels = json.loads(ctx.read(registry) or "{}")
    except ValueError:
        return None
    bad, _ = sstack_reply.label_problems(event.get("text", ""), open_labels)
    if not bad:
        return None
    return ("a decision label is used for a different decision: " + "; ".join(bad[:4])
            + ". The owner answers by label, so an open label must keep its decision: give the new "
            "decision a free label")


@check(
    rule="No commit hashes in replies",
    refuse=[{"text": "고친 곳은 commit 0123abcd4567 임", "_settings": {"repos": []}}],
    allow=[{"text": "PR #12, 8,376,320 B, identity 0123abcd4567, decade10", "_settings": {"repos": []}},
           {"text": "```\ngit show 0123abcd4567\n```", "_settings": {"repos": []}}],
)
def no_commit_hash(event, ctx):
    repos = [ctx.path(r) for r in ctx.settings.get("repos", [])]
    found = sstack_reply.hash_hits(event.get("text", ""), lambda words: sstack_reply.names_commit(words, repos))
    if not found:
        return None
    return ("the reply names commits by hash: " + ", ".join(found[:5])
            + ". Say the branch, the PR or what the commit does instead")
