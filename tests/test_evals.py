from types import SimpleNamespace

from evals.cases import Case, build_diff, load_cases
from evals.metrics import aggregate, matches, score_case
from evals.run import evaluate

from repopilot.config import Settings
from repopilot.models import Finding


def f(file="a.py", msg="x", line=1):
    return Finding(file=file, line=line, severity="low", category="quality", message=msg)


CASE = Case.model_validate(
    {
        "id": "c",
        "title": "t",
        "files": {"a.py": "x = 1\n"},
        "expected": [{"file": "a.py", "keywords": ["sql injection"], "description": "sqli"}],
        "acceptable": [{"file": "a.py", "keywords": ["tests"], "description": "tests"}],
    }
)


def test_build_diff_new_file_and_modification():
    new = build_diff({}, {"a.py": "x = 1\n"})
    assert "new file mode" in new and "--- /dev/null" in new and "+x = 1" in new
    mod = build_diff({"a.py": "x = 1\n"}, {"a.py": "x = 2\n"})
    assert "--- a/a.py" in mod and "-x = 1" in mod and "+x = 2" in mod
    assert build_diff({"a.py": "same\n"}, {"a.py": "same\n"}) == ""


def test_matches_requires_same_file_and_keyword():
    label = CASE.expected[0]
    assert matches(f(msg="Possible SQL Injection here"), label)
    assert matches(f(file="b/a.py", msg="sql injection"), label)  # diff path prefix is ignored
    assert not matches(f(file="other.py", msg="sql injection"), label)
    assert not matches(f(msg="unrelated"), label)


def test_score_case_counts_hits_extras_and_false_alarms():
    s = score_case(CASE, [f(msg="sql injection"), f(msg="add tests"), f(msg="bogus")])
    assert (s["findings"], s["true_positives"], s["expected_found"]) == (3, 2, 1)
    assert len(s["false_positives"]) == 1 and s["missed"] == []
    assert score_case(CASE, [])["missed"] == ["sqli"]


def test_aggregate_handles_empty_denominators():
    clean = Case.model_validate({"id": "c2", "title": "t", "files": {"a": "1\n"}})
    r = {
        "score": score_case(clean, []),
        "cost_usd": None,
        "seconds": 1.0,
        "input_tokens": 0,
        "output_tokens": 0,
    }
    m = aggregate([r])
    assert m["precision"] is None and m["recall"] is None and m["cost_usd_total"] is None
    assert m["clean_cases"] == 1


class FakeInner:
    def __init__(self, payload):
        self.payload = payload
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kw):
        parsed = kw["output_format"].model_validate(self.payload)
        usage = SimpleNamespace(input_tokens=1000, output_tokens=500)
        return SimpleNamespace(parsed_output=parsed, stop_reason="end_turn", usage=usage)


def test_evaluate_end_to_end_with_fake_llm():
    payload = {
        "summary": "s",
        "findings": [
            {
                "file": "a.py",
                "line": 1,
                "severity": "high",
                "category": "security",
                "message": "SQL injection",
            }
        ],
    }
    report = evaluate([CASE], Settings(), FakeInner(payload))
    assert report["errors"] == []
    m = report["metrics"]
    assert m["precision"] == 1.0 and m["recall"] == 1.0
    # sonnet-5-5: 1000 in * $2/M + 500 out * $10/M
    assert abs(m["cost_usd_per_pr"] - 0.007) < 1e-9


def test_starter_cases_are_valid_and_labeled():
    cases = load_cases()
    assert len(cases) >= 8
    assert any(c.is_clean for c in cases) and any(not c.is_clean for c in cases)
    assert all(c.diff.startswith("diff --git") for c in cases)
