from repopilot.models import Finding, ReviewResult
from repopilot.render import render_comment


def test_no_findings():
    out = render_comment(ReviewResult(summary="Looks good."), truncated=False)
    assert "No issues found." in out


def test_findings_and_truncation_notice():
    r = ReviewResult(
        summary="s",
        findings=[
            Finding(file="a.py", line=3, severity="high", category="security", message="SQLi")
        ],
    )
    out = render_comment(r, truncated=True)
    assert "`a.py:3`" in out and "SQLi" in out and "truncated" in out
