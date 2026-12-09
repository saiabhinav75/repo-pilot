"""Replay every eval case through the review graph (no GitHub posting) and report metrics.

Usage: python -m evals.run [--cases DIR] [--out-dir DIR]
This calls the real Claude API, so it costs money (cents for the starter set).
"""

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import anthropic

from evals.cases import CASES_DIR, Case, load_cases
from evals.metrics import aggregate, cost_usd, score_case
from repopilot.config import Settings, get_settings
from repopilot.graph.build import build_graph

RESULTS_DIR = Path(__file__).parent / "results"


class RecordingClient:
    """Wraps an Anthropic client and records token usage and latency of each parse() call."""

    def __init__(self, inner):
        self.inner = inner
        self.records: list[dict] = []
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        start = time.perf_counter()
        resp = self.inner.messages.parse(**kwargs)
        usage = getattr(resp, "usage", None)
        self.records.append(
            {
                "input_tokens": getattr(usage, "input_tokens", 0) or 0,
                "output_tokens": getattr(usage, "output_tokens", 0) or 0,
                "seconds": time.perf_counter() - start,
            }
        )
        return resp


def run_case(case: Case, settings: Settings, inner_client) -> dict:
    client = RecordingClient(inner_client)
    state = build_graph(settings, client).invoke(
        {"title": case.title, "body": case.body, "diff": case.diff}
    )
    result = state["result"]
    in_tok = sum(r["input_tokens"] for r in client.records)
    out_tok = sum(r["output_tokens"] for r in client.records)
    return {
        "id": case.id,
        "clean": case.is_clean,
        "score": score_case(case, result.findings),
        "findings": [f.model_dump() for f in result.findings],
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": cost_usd(settings.repopilot_model, in_tok, out_tok),
        "seconds": sum(r["seconds"] for r in client.records),
    }


def evaluate(cases: list[Case], settings: Settings, inner_client) -> dict:
    results, errors = [], []
    for case in cases:
        try:
            results.append(run_case(case, settings, inner_client))
        except Exception as e:  # one broken case must not hide the rest
            errors.append({"id": case.id, "error": f"{type(e).__name__}: {e}"})
            print(f"  ERROR {case.id}: {e}", file=sys.stderr)
    return {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": settings.repopilot_model,
        "max_tokens": settings.repopilot_max_tokens,
        "max_diff_chars": settings.repopilot_max_diff_chars,
        "metrics": aggregate(results),
        "errors": errors,
        "cases": results,
    }


def _fmt(value, spec: str) -> str:
    return "n/a" if value is None else format(value, spec)


def print_report(report: dict) -> None:
    m = report["metrics"]
    cost, total = _fmt(m["cost_usd_per_pr"], ".4f"), _fmt(m["cost_usd_total"], ".4f")
    print(f"\nModel: {report['model']}   cases: {m['cases']}   errors: {len(report['errors'])}")
    print(f"  precision        {_fmt(m['precision'], '.0%')}   (comments posted that were right)")
    print(f"  recall           {_fmt(m['recall'], '.0%')}   (planted problems that were found)")
    print(f"  comments / PR    {_fmt(m['comments_per_pr'], '.1f')}")
    print(
        f"  false alarms on clean PRs  {m['clean_cases_with_false_positives']}/{m['clean_cases']}"
    )
    print(f"  cost / PR        ${cost}   total ${total}")
    print(f"  latency / PR     {_fmt(m['seconds_per_pr'], '.1f')}s")
    for c in report["cases"]:
        s = c["score"]
        print(f"\n[{c['id']}] findings={s['findings']}", end=" ")
        print(f"found={s['expected_found']}/{s['expected_total']}")
        for msg in s["missed"]:
            print(f"    MISSED: {msg}")
        for msg in s["false_positives"]:
            print(f"    FALSE POSITIVE: {msg}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=CASES_DIR)
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    settings = get_settings()
    if not settings.anthropic_api_key:
        sys.exit("Set ANTHROPIC_API_KEY (env or .env) to run evals.")
    cases = load_cases(args.cases)
    print(f"Running {len(cases)} cases with {settings.repopilot_model} (real API calls)...")
    report = evaluate(cases, settings, anthropic.Anthropic(api_key=settings.anthropic_api_key))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = args.out_dir / f"{stamp}-{settings.repopilot_model}.json"
    path.write_text(json.dumps(report, indent=2))
    print_report(report)
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
