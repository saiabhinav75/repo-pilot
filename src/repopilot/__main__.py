"""Entry point: `python -m repopilot`. Fetches the PR, runs the review graph, posts the comment."""

import json
import os
import sys

from repopilot.config import get_settings
from repopilot.github.client import GitHubClient
from repopilot.graph.build import build_graph
from repopilot.render import render_comment


def _pr_number() -> int:
    """PR number from the Actions event payload, or REPOPILOT_PR for local runs."""
    if os.getenv("REPOPILOT_PR"):
        return int(os.environ["REPOPILOT_PR"])
    path = os.getenv("GITHUB_EVENT_PATH")
    if not path:
        sys.exit("Set GITHUB_EVENT_PATH (Actions) or REPOPILOT_PR (local).")
    with open(path) as f:
        return json.load(f)["pull_request"]["number"]


def main() -> None:
    s = get_settings()
    if not (s.anthropic_api_key and s.github_token and s.github_repository):
        sys.exit("Missing ANTHROPIC_API_KEY, GITHUB_TOKEN or GITHUB_REPOSITORY.")

    number = _pr_number()
    gh = GitHubClient(s.github_token, s.github_repository)
    pr = gh.get_pr(number)
    diff = gh.get_diff(number)

    state = build_graph(s).invoke(
        {"title": pr["title"], "body": pr.get("body") or "", "diff": diff}
    )
    gh.upsert_summary_comment(number, render_comment(state["result"], state["truncated"]))
    print(f"Posted review on {s.github_repository}#{number}")


if __name__ == "__main__":
    main()
