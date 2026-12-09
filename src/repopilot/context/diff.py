"""Diff handling: size guard that truncates oversized diffs on a line boundary."""

TRUNCATION_NOTE = "\n\n[... diff truncated by RepoPilot: too large to review in full ...]"


def guard_diff(diff: str, max_chars: int) -> tuple[str, bool]:
    """Return (diff, truncated). Cuts on a line boundary so we never send half a line."""
    if len(diff) <= max_chars:
        return diff, False
    cut = diff[:max_chars]
    cut = cut[: cut.rfind("\n")] if "\n" in cut else cut
    return cut + TRUNCATION_NOTE, True
