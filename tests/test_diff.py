from repopilot.context.diff import TRUNCATION_NOTE, guard_diff


def test_small_diff_untouched():
    assert guard_diff("a\nb", 100) == ("a\nb", False)


def test_large_diff_cut_on_line_boundary():
    diff = "line1\nline2\nline3\n"
    out, truncated = guard_diff(diff, 9)
    assert truncated
    assert out == "line1" + TRUNCATION_NOTE
