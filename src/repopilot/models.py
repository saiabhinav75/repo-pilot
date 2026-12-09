"""Shared data shapes. ReviewResult's JSON schema is also the tool schema sent to Claude."""

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high"]
Category = Literal["security", "quality", "docs", "testing"]


class Finding(BaseModel):
    file: str
    line: int | None = Field(default=None, description="Line in the new file, if known")
    severity: Severity
    category: Category
    message: str


class ReviewResult(BaseModel):
    summary: str = Field(description="2-4 sentence overall assessment")
    findings: list[Finding] = Field(default_factory=list)
