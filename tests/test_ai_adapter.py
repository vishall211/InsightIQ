import json

import pandas as pd
import pytest

from insightiq.ai.ollama import AIAdapterError, OllamaQuestionClassifier


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return self.payload


class FakeOpener:
    def __init__(self, payload=None, error=None):
        self.payload = payload
        self.error = error
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error:
            raise self.error
        return FakeResponse(self.payload)


def plan_response(**overrides):
    payload = {
        "decision": "plan",
        "operation": "group_aggregate",
        "group_column": "region",
        "value_column": "revenue",
        "date_column": None,
        "second_column": None,
        "aggregation": "mean",
        "order": "top",
        "limit": 20,
    }
    payload.update(overrides)
    return {
        "message": {"content": json.dumps(payload)},
        "total_duration": 125_000_000,
        "load_duration": 25_000_000,
        "eval_count": 19,
    }


@pytest.fixture
def frame():
    return pd.DataFrame(
        {
            "region": ["East", "West"],
            "revenue": [10.0, 20.0],
            "product": ["A", "B"],
            "order_date": pd.to_datetime(["2025-01-01", "2025-02-01"]),
        }
    )


def test_local_classifier_returns_only_validated_plan(frame):
    classifier = OllamaQuestionClassifier("test-model")
    fake = FakeOpener(plan_response())
    classifier._opener = fake

    result = classifier.classify("average revenue by region", frame)

    assert result.decision == "plan"
    assert result.plan is not None
    assert (result.plan.operation, result.plan.group_position, result.plan.value_position) == (
        "group_aggregate",
        0,
        1,
    )
    assert result.total_duration_ns == 125_000_000
    assert fake.timeout == 30


@pytest.mark.parametrize(
    ("question", "overrides"),
    [
        ("average revenue by area", {"group_column": "region"}),
        (
            "top 3 by revenue",
            {
                "operation": "top_categories",
                "group_column": "product",
                "value_column": "revenue",
                "aggregation": "sum",
                "limit": 3,
            },
        ),
        (
            "Which region is doing well?",
            {
                "operation": "group_aggregate",
                "group_column": "region",
                "value_column": "revenue",
                "aggregation": "mean",
            },
        ),
        (
            "total revenue by region",
            {
                "operation": "group_aggregate",
                "group_column": "region",
                "value_column": "revenue",
                "aggregation": "mean",
            },
        ),
    ],
)
def test_model_plan_must_be_grounded_in_question(question, overrides, frame):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(plan_response(**overrides))

    result = classifier.classify(question, frame)

    assert result.decision == "invalid"
    assert result.plan is None


@pytest.mark.parametrize(
    ("question", "overrides"),
    [
        (
            "How many records are in each region?",
            {"aggregation": "count", "value_column": None},
        ),
        (
            "total revenue per month using order_date",
            {
                "operation": "monthly_trend",
                "group_column": None,
                "date_column": "order_date",
                "value_column": "revenue",
                "aggregation": "sum",
            },
        ),
    ],
)
def test_grounded_paraphrases_are_allowed(question, overrides, frame):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(plan_response(**overrides))

    result = classifier.classify(question, frame)

    assert result.decision == "plan"


def test_ranking_order_and_limit_must_match_question(frame):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(
        plan_response(
            operation="top_categories",
            group_column="product",
            value_column="revenue",
            aggregation="sum",
            limit=4,
        )
    )

    result = classifier.classify("top 3 product by sum revenue", frame)

    assert result.decision == "invalid"
    assert result.plan is None


def test_matching_ranking_order_and_limit_are_allowed(frame):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(
        plan_response(
            operation="top_categories",
            group_column="product",
            value_column="revenue",
            aggregation="sum",
            limit=3,
        )
    )

    result = classifier.classify("top 3 product by sum revenue", frame)

    assert result.decision == "plan"


def test_classifier_sends_schema_and_question_but_never_row_values():
    frame = pd.DataFrame({"region": ["RAW_PRIVATE_REGION_924"], "revenue": [1_234_567.0]})
    classifier = OllamaQuestionClassifier("test-model")
    fake = FakeOpener(
        {
            "message": {
                "content": json.dumps(
                    {
                        "decision": "reject",
                        "operation": None,
                        "group_column": None,
                        "value_column": None,
                        "date_column": None,
                        "second_column": None,
                        "aggregation": "count",
                        "order": "top",
                        "limit": 20,
                    }
                )
            }
        }
    )
    classifier._opener = fake

    result = classifier.classify("summarize the records", frame)
    request_body = json.loads(fake.request.data)
    prompt_content = json.loads(request_body["messages"][1]["content"])
    request_text = json.dumps(prompt_content)

    assert result.decision == "reject"
    assert "RAW_PRIVATE_REGION_924" not in request_text
    assert "1234567" not in request_text
    assert prompt_content["columns"][0] == {"name": "region", "dtype": "object"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"operation": "execute_code"},
        {"group_column": "missing"},
        {"group_column": "revenue"},
        {"aggregation": "unsupported"},
        {"limit": 99},
    ],
)
def test_invalid_or_unvalidated_model_plans_are_rejected(frame, overrides):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(plan_response(**overrides))

    result = classifier.classify("average revenue by region", frame)

    assert result.decision == "invalid"
    assert result.plan is None
    assert result.error_code == "invalid_or_rejected_plan"


def test_duplicate_column_name_from_model_is_rejected():
    frame = pd.DataFrame([["East", "West", 1.0]], columns=["region", "region", "revenue"])
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(plan_response())

    result = classifier.classify("average revenue by region", frame)

    assert result.decision == "invalid"


def test_malformed_response_is_invalid_not_executable(frame):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener({"message": {"content": "not json"}})

    result = classifier.classify("average revenue by region", frame)

    assert result.decision == "invalid"
    assert result.plan is None


@pytest.mark.parametrize("payload", [[], None, {"unexpected": "shape"}])
def test_malformed_top_level_response_is_invalid_not_an_exception(frame, payload):
    classifier = OllamaQuestionClassifier("test-model")
    classifier._opener = FakeOpener(payload)

    result = classifier.classify("average revenue by region", frame)

    assert result.decision == "invalid"
    assert result.plan is None


def test_local_service_timeout_is_a_typed_failure(frame):
    classifier = OllamaQuestionClassifier("test-model", timeout_seconds=2)
    classifier._opener = FakeOpener(error=TimeoutError("timed out"))

    with pytest.raises(AIAdapterError, match="timed out"):
        classifier.classify("average revenue by region", frame)


@pytest.mark.parametrize(
    "endpoint",
    ["https://127.0.0.1:11434", "http://model-host:11434", "http://10.0.0.1:11434"],
)
def test_classifier_rejects_nonlocal_endpoints(endpoint):
    with pytest.raises(ValueError, match="local HTTP endpoint"):
        OllamaQuestionClassifier("test-model", endpoint=endpoint)


def test_classifier_rejects_invalid_timeout_and_context():
    with pytest.raises(ValueError):
        OllamaQuestionClassifier("test-model", timeout_seconds=0)
    with pytest.raises(ValueError):
        OllamaQuestionClassifier("test-model", context_tokens=131072)
