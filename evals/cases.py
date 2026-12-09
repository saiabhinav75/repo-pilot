"""Eval cases: labeled fake PRs, loaded from evals/cases/*.json.

A case describes a PR by the files it adds or changes. The unified diff is generated from
`base_files` (before) and `files` (after), so line numbers in the diff are always real.
"""

import difflib
import json
from pathlib import Path

from pydantic import BaseModel, Field

CASES_DIR = Path(__file__).parent / "cases"


class Expected(BaseModel):
    """A problem a good reviewer should report."""

    file: str
    keywords: list[str] = Field(min_length=1, description="Any one in the message counts")
    description: str


class Case(BaseModel):
    id: str
    title: str
    body: str = ""
    base_files: dict[str, str] = Field(default_factory=dict)  # file contents before the PR
    files: dict[str, str]  # file contents after the PR
    expected: list[Expected] = Field(default_factory=list)  # empty means a clean PR
    acceptable: list[Expected] = Field(
        default_factory=list, description="Valid extra findings: not required, not penalized"
    )

    @property
    def is_clean(self) -> bool:
        return not self.expected

    @property
    def diff(self) -> str:
        return build_diff(self.base_files, self.files)


def _lines(text: str) -> list[str]:
    if text and not text.endswith("\n"):
        text += "\n"
    return text.splitlines(keepends=True)


def build_diff(base: dict[str, str], new: dict[str, str]) -> str:
    """Build a git-style unified diff between two sets of files."""
    out: list[str] = []
    for path in sorted(set(base) | set(new)):
        old, cur = base.get(path), new.get(path, "")
        if old == cur:
            continue
        out.append(f"diff --git a/{path} b/{path}\n")
        if old is None:
            out.append("new file mode 100644\n")
        out += difflib.unified_diff(
            _lines(old or ""),
            _lines(cur),
            fromfile="/dev/null" if old is None else f"a/{path}",
            tofile=f"b/{path}",
        )
    return "".join(out)


def load_cases(directory: Path = CASES_DIR) -> list[Case]:
    return [
        Case.model_validate(json.loads(p.read_text())) for p in sorted(directory.glob("*.json"))
    ]
