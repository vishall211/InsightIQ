import pandas as pd
import pytest

from insightiq.ai.ollama import AIAdapterError, AIClassification
from insightiq.ai.question_resolution import resolve_question
from insightiq.questions.engine import QueryPlan, QuestionError


class FakeClassifier:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def classify(self, question, frame):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def frame():
    return pd.DataFrame({"region": ["East", "West"], "revenue": [10.0, 20.0]})


def test_deterministic_parser_runs_first_and_never_calls_ai_for_supported_question(frame):
    classifier = FakeClassifier(AIClassification("invalid"))

    resolved = resolve_question("average revenue by region", frame, local_classifier=classifier)

    assert resolved.source == "deterministic"
    assert resolved.plan.operation == "group_aggregate"
    assert classifier.calls == 0


def test_opt_in_classifier_can_resolve_supported_paraphrase(frame):
    classifier = FakeClassifier(
        AIClassification(
            "plan",
            QueryPlan(
                "group_aggregate",
                group_position=0,
                value_position=1,
                aggregation="mean",
            ),
        )
    )

    resolved = resolve_question(
        "What is the average revenue for each region, please?",
        frame,
        local_classifier=classifier,
    )

    assert resolved.source == "local_ai"
    assert resolved.plan.group_position == 0
    assert classifier.calls == 1


@pytest.mark.parametrize(
    "classifier",
    [
        FakeClassifier(AIClassification("reject")),
        FakeClassifier(AIClassification("invalid", error_code="invalid")),
        FakeClassifier(error=AIAdapterError("offline")),
    ],
)
def test_rejection_invalid_or_offline_ai_preserves_deterministic_error(frame, classifier):
    with pytest.raises(QuestionError, match="can't answer"):
        resolve_question("Which region is doing well?", frame, local_classifier=classifier)


def test_ai_disabled_preserves_deterministic_error_and_does_not_call_model(frame):
    classifier = FakeClassifier(AIClassification("invalid"))

    with pytest.raises(QuestionError, match="can't answer"):
        resolve_question("Which region is doing well?", frame)

    assert classifier.calls == 0


def test_invalid_model_plan_is_revalidated_and_rejected(frame):
    classifier = FakeClassifier(
        AIClassification("plan", QueryPlan("group_aggregate", group_position=99))
    )

    with pytest.raises(QuestionError, match="can't answer"):
        resolve_question("Which region is doing well?", frame, local_classifier=classifier)
