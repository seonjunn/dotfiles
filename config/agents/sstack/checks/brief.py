"""Core check at the `launch` point: what every brief of a delegated job holds."""
import re

from sstack_run import check


@check(
    rule="A brief names the evidence that proves the work done",
    refuse=[{"name": "12-report.md", "text": "# 12-report\n## Work\nWrite the report.\n"},
            {"name": "12-report.md", "text": "# 12-report\n## Done when\n\n## Work\nx\n"}],
    allow=[{"name": "12-report.md", "text": "# 12-report\n## Done when\nThe table has one row per item.\n"},
           {"name": "12-report-resume.md", "text": "Continue from the Progress section.\n"}],
)
def done_when(event, ctx):
    """A resumed run reuses the first brief's evidence, so a `-resume` brief is exempt."""
    if event.get("name", "").endswith("-resume.md"):
        return None
    if re.search(r"^## Done when[ \t]*\n\s*(?!#)\S", event.get("text", ""), re.M):  # text, not the next heading
        return None
    return ("a brief needs '## Done when': the evidence that proves the work done (a command and its "
            "expected output, a file, a table with named rows); the report must show it")
