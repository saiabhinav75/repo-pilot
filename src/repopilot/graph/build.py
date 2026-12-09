"""LangGraph workflow (prepare -> review). Phase 4 fans out from here."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from repopilot.agents.reviewer import review
from repopilot.config import Settings
from repopilot.context.diff import guard_diff
from repopilot.models import ReviewResult


class ReviewState(TypedDict, total=False):
    title: str
    body: str
    diff: str
    truncated: bool
    result: ReviewResult


def build_graph(settings: Settings, llm_client=None):
    """Phase 1 graph: prepare -> review. Later phases fan out from here."""

    def prepare(state: ReviewState) -> ReviewState:
        diff, truncated = guard_diff(state["diff"], settings.repopilot_max_diff_chars)
        return {"diff": diff, "truncated": truncated}

    def review_node(state: ReviewState) -> ReviewState:
        result = review(settings, state["title"], state.get("body", ""), state["diff"], llm_client)
        return {"result": result}

    g = StateGraph(ReviewState)
    g.add_node("prepare", prepare)
    g.add_node("review", review_node)
    g.add_edge(START, "prepare")
    g.add_edge("prepare", "review")
    g.add_edge("review", END)
    return g.compile()
