"""Scoring: compare the reviewer's findings with a case's labels."""

from evals.cases import Case, Expected
from repopilot.models import Finding

# USD per million tokens (input, output). Unknown models report cost as None.
PRICES = {
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    if model not in PRICES:
        return None
    p_in, p_out = PRICES[model]
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000


def _norm(path: str) -> str:
    path = path.removeprefix("./")
    return path[2:] if path.startswith(("a/", "b/")) else path


def matches(finding: Finding, label: Expected) -> bool:
    """Same file, and the message mentions any of the label's keywords."""
    if _norm(finding.file) != label.file:
        return False
    msg = finding.message.lower()
    return any(k.lower() in msg for k in label.keywords)


def score_case(case: Case, findings: list[Finding]) -> dict:
    found: set[int] = set()
    true_pos = 0
    false_pos: list[str] = []
    for f in findings:
        hit = next((i for i, e in enumerate(case.expected) if matches(f, e)), None)
        if hit is not None:
            found.add(hit)
            true_pos += 1
        elif any(matches(f, a) for a in case.acceptable):
            true_pos += 1
        else:
            false_pos.append(f"{f.file}:{f.line} {f.message}")
    return {
        "findings": len(findings),
        "true_positives": true_pos,
        "false_positives": false_pos,
        "expected_total": len(case.expected),
        "expected_found": len(found),
        "missed": [e.description for i, e in enumerate(case.expected) if i not in found],
    }


def aggregate(results: list[dict]) -> dict:
    """Combine per-case scores. precision/recall are None when undefined (nothing to divide)."""
    n = len(results)
    findings = sum(r["score"]["findings"] for r in results)
    tp = sum(r["score"]["true_positives"] for r in results)
    expected = sum(r["score"]["expected_total"] for r in results)
    found = sum(r["score"]["expected_found"] for r in results)
    clean = [r for r in results if r["score"]["expected_total"] == 0]
    costs = [r["cost_usd"] for r in results if r["cost_usd"] is not None]
    return {
        "cases": n,
        "precision": tp / findings if findings else None,
        "recall": found / expected if expected else None,
        "comments_per_pr": findings / n if n else None,
        "clean_cases": len(clean),
        "clean_cases_with_false_positives": sum(1 for r in clean if r["score"]["false_positives"]),
        "cost_usd_total": sum(costs) if costs else None,
        "cost_usd_per_pr": sum(costs) / len(costs) if costs else None,
        "seconds_per_pr": sum(r["seconds"] for r in results) / n if n else None,
        "input_tokens": sum(r["input_tokens"] for r in results),
        "output_tokens": sum(r["output_tokens"] for r in results),
    }
