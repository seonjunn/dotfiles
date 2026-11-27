"""Fixture project check at the `launch` point."""
import re

from sstack_run import check


@check(
    rule="A brief has a Korean summary",
    refuse=[{"name": "12-report.md", "text": "# 12-report\n## Done when\nx\n"}],
    allow=[{"name": "12-report.md", "text": "## 한국어 요약\n보고서를 만듦\n"},
           {"name": "12-report-resume.md", "text": "Continue.\n"}],
)
def korean_summary(event, ctx):
    if event.get("name", "").endswith("-resume.md"):
        return None
    if not re.search(r"^## 한국어 요약\s*\n\s*\S", event.get("text", ""), re.M):
        return "a brief needs a '## 한국어 요약' section: one Korean line on what the job does"
    return None
