"""Opt-in local intent fallback for the deterministic Ask Your Data workflow."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

import pandas as pd

from insightiq.questions.engine import QueryPlan, QuestionError, parse_question, validate_plan

from .ollama import AIAdapterError, AIClassification


class QuestionClassifier(Protocol):
    """Minimal interface used by the optional question fallback."""

    def classify(self, question: str, frame: pd.DataFrame) -> AIClassification: ...


@dataclass(frozen=True)
class QuestionResolution:
    """Validated plan and the path used to interpret the question."""

    plan: QueryPlan
    source: Literal["deterministic", "local_ai"]


def resolve_question(
    question: str,
    frame: pd.DataFrame,
    *,
    local_classifier: QuestionClassifier | None = None,
) -> QuestionResolution:
    """Try M6 parsing first; use local AI only for an explicitly enabled fallback."""
    try:
        return QuestionResolution(parse_question(question, frame), "deterministic")
    except QuestionError as deterministic_error:
        if local_classifier is None:
            raise
        try:
            classified = local_classifier.classify(question, frame)
        except AIAdapterError:
            raise deterministic_error from None
        if classified.decision == "plan" and classified.plan is not None:
            try:
                plan = validate_plan(classified.plan, frame)
            except QuestionError:
                raise deterministic_error from None
            return QuestionResolution(plan, "local_ai")
        raise deterministic_error from None
