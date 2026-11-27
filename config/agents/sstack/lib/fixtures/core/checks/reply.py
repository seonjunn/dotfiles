"""Fixture checks at the `reply` point: one deferred, one that reads a registry from settings."""
import json

import sstack_reply
from sstack_run import check


@check(
    rule="Explicit TL;DR first; every TL;DR line summarizes the body",
    refuse=[{"text": "**TL;DR**\n- **PR #9 게시**: x\n\n## 다른 것\n내용\n"}],
    allow=[{"text": "**TL;DR**\n- **보드 수정**: x\n\n## 보드\n보드 수정 내용\n"}],
)
def tldr_summarizes_body(event, ctx):
    gaps = sstack_reply.tldr_gaps(event.get("text", ""))
    return ("these TL;DR lines have no section in the body: " + "; ".join(gaps)) if gaps else None


@check(
    rule="One label per open decision",
    refuse=[{"text": "## 결정할 것\n\na. 다른 결정: x\n", "_settings": {"label_registry": "labels.json"},
             "_files": {"labels.json": "{\"a\": \"배포 파일의 자리\"}"}}],
    allow=[{"text": "## 결정할 것\n\na. 배포 파일을 둘 자리와 이름: x\n", "_settings": {"label_registry": "labels.json"},
            "_files": {"labels.json": "{\"a\": \"배포 파일의 자리\"}"}}],
)
def label_keeps_decision(event, ctx):
    registry = ctx.settings.get("label_registry", "labels.json")
    bad, _ = sstack_reply.label_problems(event.get("text", ""), json.loads(ctx.read(registry) or "{}"))
    return ("a decision label is used for a different decision: " + "; ".join(bad)) if bad else None
