"""Turns a ReviewResult into the Markdown comment shown on the PR."""

from repopilot.models import ReviewResult

ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}


def render_comment(result: ReviewResult, truncated: bool) -> str:
    lines = ["## RepoPilot review", "", result.summary, ""]
    if truncated:
        lines += ["> ⚠️ The diff was too large and was truncated; the review is partial.", ""]
    if not result.findings:
        lines.append("No issues found.")
    else:
        lines.append(f"**{len(result.findings)} finding(s)**")
        lines.append("")
        for f in result.findings:
            loc = f"`{f.file}:{f.line}`" if f.line else f"`{f.file}`"
            lines.append(f"- {ICON[f.severity]} **{f.category}** {loc}: {f.message}")
    lines += ["", "<sub>Automated review. Advisory only; verify before acting.</sub>"]
    return "\n".join(lines)
