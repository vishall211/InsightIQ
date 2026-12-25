import json

import pytest

from insightiq.ai.advisory import OllamaEvidenceAdvisor
from insightiq.ai.ollama import AIAdapterError
from insightiq.questions.engine import QueryAnswer


class FakeLocalModel:
    def __init__(self, content):
        self.content = content
        self.payload = None

    def request_structured(self, _system_prompt, payload, _schema, *, max_output_tokens=192):
        self.payload = payload
        return json.dumps(self.content), {"eval_count": 10}


def answer(rows):
    return QueryAnswer(
        summary="Showing computed grouped values.",
        source_version="Current version",
        method="mean of revenue by region",
        result_rows=rows,
        valid_rows=3,
        excluded_rows=0,
        limitations="Blank groups are excluded.",
        chart_kind="bar",
    )


def test_answer_highlight_is_rendered_from_verified_computed_evidence():
    model = FakeLocalModel({"row_index": 0, "claim": "highest"})
    advisor = OllamaEvidenceAdvisor(model)

    highlight = advisor.highlight_answer(
        answer([{"group": "East", "value": 20.0}, {"group": "West", "value": 10.0}])
    )

    assert highlight is not None
    assert highlight.text == "Highest shown result for mean of revenue by region: East, at 20."
    assert model.payload["result_rows"][0] == {"group": "East", "value": 20.0}


def test_answer_highlight_rejects_a_false_extreme_claim():
    model = FakeLocalModel({"row_index": 1, "claim": "highest"})
    advisor = OllamaEvidenceAdvisor(model)

    with pytest.raises(AIAdapterError, match="not the highest"):
        advisor.highlight_answer(
            answer([{"group": "East", "value": 20.0}, {"group": "West", "value": 10.0}])
        )


def test_answer_highlight_rejects_out_of_range_row_index():
    advisor = OllamaEvidenceAdvisor(FakeLocalModel({"row_index": 2, "claim": "representative"}))

    with pytest.raises(AIAdapterError, match="unsupported result highlight"):
        advisor.highlight_answer(answer([{"group": "East", "value": 20.0}]))


def test_answer_highlight_skips_correlation_without_numeric_result():
    model = FakeLocalModel({"row_index": 0, "claim": "representative"})
    advisor = OllamaEvidenceAdvisor(model)
    correlation = answer([{"column_1": "a", "column_2": "b", "pearson_r": None}])

    assert advisor.highlight_answer(correlation) is None
    assert model.payload is None


def test_cleaning_priorities_can_only_reorder_existing_minimized_items():
    model = FakeLocalModel({"review_order": ["review_note:0", "suggestion:0"]})
    advisor = OllamaEvidenceAdvisor(model)
    recommendations = {
        "suggestions": [
            {
                "id": "map_category:0:PRIVATE_RAW_VALUE",
                "label": "Map private value to canonical",
                "reason": "These values differ only by case.",
                "affected_rows": 2,
                "step": {
                    "action": "map_category",
                    "column_position": 0,
                    "source_value": "PRIVATE_RAW_VALUE",
                    "target_value": "Other",
                },
            }
        ],
        "review_notes": [{"column": "amount", "reason": "Review candidates manually."}],
    }

    priority = advisor.prioritize_cleaning(recommendations)

    assert priority.item_ids == ("review_note:0", "suggestion:0")
    assert "PRIVATE_RAW_VALUE" not in json.dumps(model.payload)
    assert set(model.payload["items"][0]) == {
        "id",
        "kind",
        "operation",
        "affected_rows",
        "reason",
    }


@pytest.mark.parametrize(
    "order",
    [
        ["suggestion:0"],
        ["suggestion:0", "suggestion:0"],
        ["suggestion:0", "invented:step"],
        ["suggestion:0", {}],
    ],
)
def test_cleaning_priority_rejects_added_omitted_duplicate_or_nontext_ids(order):
    advisor = OllamaEvidenceAdvisor(FakeLocalModel({"review_order": order}))
    recommendations = {
        "suggestions": [
            {
                "id": "remove_duplicates",
                "reason": "Duplicates exist.",
                "affected_rows": 2,
                "step": {"action": "remove_duplicates"},
            },
            {
                "id": "fill_missing:1",
                "reason": "Values are missing.",
                "affected_rows": 1,
                "step": {"action": "fill_missing", "column_position": 1, "strategy": "median"},
            },
        ]
    }

    with pytest.raises(AIAdapterError, match="changed the available"):
        advisor.prioritize_cleaning(recommendations)


def test_cleaning_prioritization_rejects_more_than_thirty_two_items():
    advisor = OllamaEvidenceAdvisor(FakeLocalModel({"review_order": []}))
    recommendations = {
        "suggestions": [
            {
                "id": str(index),
                "reason": "Review.",
                "affected_rows": 1,
                "step": {"action": "remove_duplicates"},
            }
            for index in range(33)
        ]
    }

    with pytest.raises(AIAdapterError, match="limited to 32"):
        advisor.prioritize_cleaning(recommendations)
