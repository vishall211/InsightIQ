"""Evidence-bounded local highlights and cleaning recommendation priorities."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from insightiq.questions.engine import QueryAnswer

from .ollama import AIAdapterError, OllamaLocalModel

HighlightClaim = Literal["highest", "lowest", "representative"]


@dataclass(frozen=True)
class AIAnswerHighlight:
    """A model-selected result row rendered from exact deterministic evidence."""

    row_index: int
    claim: HighlightClaim
    text: str


@dataclass(frozen=True)
class AICleaningPriority:
    """An ordering of existing deterministic cleaning suggestions and review notes."""

    item_ids: tuple[str, ...]


_ANSWER_SYSTEM_PROMPT = """Choose one useful row from a deterministic analysis result.
The rows and summary are already calculated. Never change values, invent rows, or claim
causation. Return only a JSON object with row_index and claim. Use highest or lowest only
when that row has the actual extreme value among the supplied results. Otherwise use
representative. This selection is an advisory highlight and is not a new calculation.
"""

_CLEANING_SYSTEM_PROMPT = """Prioritize the supplied deterministic cleaning suggestions and
manual-review notes.
Use only the supplied item IDs and return every ID exactly once. Do not add, remove, rename,
or change any operation. Priority is advisory. No data will be modified by this response.
Return only JSON with a review_order array.
"""


def _parse_response(content: str) -> dict[str, Any]:
    try:
        payload = json.loads(content)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise AIAdapterError("Local model returned an invalid advisory response.") from exc
    if not isinstance(payload, dict):
        raise AIAdapterError("Local model returned an invalid advisory response.")
    return payload


def _render_highlight(answer: QueryAnswer, row: dict[str, Any], claim: HighlightClaim) -> str:
    if "group" in row:
        label = f"{row['group']}"
    elif "month" in row:
        label = f"{row['month']}"
    elif "column_1" in row and "column_2" in row:
        label = f"{row['column_1']} and {row['column_2']}"
    else:
        raise AIAdapterError("The computed result cannot be rendered as a grounded highlight.")

    if "value" in row:
        value = row["value"]
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise AIAdapterError("The computed result contains an invalid numeric value.")
        if claim == "highest":
            return f"Highest shown result for {answer.method}: {label}, at {value:,.4g}."
        if claim == "lowest":
            return f"Lowest shown result for {answer.method}: {label}, at {value:,.4g}."
        return f"A computed result for {answer.method}: {label}, at {value:,.4g}."

    coefficient = row.get("pearson_r")
    if isinstance(coefficient, (int, float)) and not isinstance(coefficient, bool):
        return (
            f"Computed Pearson correlation for {label}: {coefficient:.3f}. "
            "This describes association and does not establish cause."
        )
    raise AIAdapterError("The computed result cannot be rendered as a grounded highlight.")


class OllamaEvidenceAdvisor:
    """Ask a local model to select among verified evidence without generating operations."""

    def __init__(self, client: OllamaLocalModel) -> None:
        self.client = client

    def highlight_answer(self, answer: QueryAnswer) -> AIAnswerHighlight | None:
        """Select and verify a result row for a deterministic, evidence-grounded highlight."""
        rows = answer.result_rows
        if not rows:
            return None
        if any(row.get("pearson_r") is None for row in rows if "pearson_r" in row):
            return None
        claims = ["representative"]
        if all(
            isinstance(row.get("value"), (int, float)) and not isinstance(row.get("value"), bool)
            for row in rows
        ):
            claims.extend(["highest", "lowest"])
        schema = {
            "type": "object",
            "properties": {
                "row_index": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": len(rows) - 1,
                },
                "claim": {"type": "string", "enum": claims},
            },
            "required": ["row_index", "claim"],
            "additionalProperties": False,
        }
        content, _metadata = self.client.request_structured(
            _ANSWER_SYSTEM_PROMPT,
            {
                "summary": answer.summary,
                "method": answer.method,
                "result_rows": rows,
                "valid_rows": answer.valid_rows,
                "excluded_rows": answer.excluded_rows,
                "limitations": answer.limitations,
            },
            schema,
            max_output_tokens=96,
        )
        payload = _parse_response(content)
        if set(payload) != {"row_index", "claim"}:
            raise AIAdapterError("Local model returned an invalid highlight shape.")
        row_index = payload["row_index"]
        claim = payload["claim"]
        if (
            not isinstance(row_index, int)
            or isinstance(row_index, bool)
            or not 0 <= row_index < len(rows)
            or claim not in claims
        ):
            raise AIAdapterError("Local model selected an unsupported result highlight.")
        values = [row["value"] for row in rows if "value" in row]
        if claim == "highest" and rows[row_index]["value"] != max(values):
            raise AIAdapterError("Local model selected a result that is not the highest shown.")
        if claim == "lowest" and rows[row_index]["value"] != min(values):
            raise AIAdapterError("Local model selected a result that is not the lowest shown.")
        typed_claim: HighlightClaim = claim
        return AIAnswerHighlight(
            row_index=row_index,
            claim=typed_claim,
            text=_render_highlight(answer, rows[row_index], typed_claim),
        )

    def prioritize_cleaning(self, recommendations: dict[str, Any]) -> AICleaningPriority:
        """Order existing deterministic items and reject any invented or omitted item IDs."""
        items: list[dict[str, Any]] = []
        suggestions = recommendations.get("suggestions", [])
        review_notes = recommendations.get("review_notes", [])
        for index, suggestion in enumerate(suggestions):
            step = suggestion["step"]
            items.append(
                {
                    "id": f"suggestion:{index}",
                    "kind": "suggestion",
                    "operation": step["action"],
                    "affected_rows": int(suggestion["affected_rows"]),
                    "reason": str(suggestion["reason"])[:300],
                }
            )
        for index, note in enumerate(review_notes):
            items.append(
                {
                    "id": f"review_note:{index}",
                    "kind": "manual_review",
                    "reason": str(note["reason"])[:300],
                }
            )
        item_ids = tuple(item["id"] for item in items)
        if not item_ids:
            return AICleaningPriority(())
        if len(item_ids) > 32:
            raise AIAdapterError(
                "Local AI prioritization is limited to 32 existing guidance items."
            )
        schema = {
            "type": "object",
            "properties": {
                "review_order": {
                    "type": "array",
                    "items": {"type": "string", "enum": list(item_ids)},
                    "minItems": len(item_ids),
                    "maxItems": len(item_ids),
                    "uniqueItems": True,
                }
            },
            "required": ["review_order"],
            "additionalProperties": False,
        }
        content, _metadata = self.client.request_structured(
            _CLEANING_SYSTEM_PROMPT,
            {"items": items},
            schema,
            max_output_tokens=min(512, 32 + 16 * len(item_ids)),
        )
        payload = _parse_response(content)
        order = payload.get("review_order")
        if (
            set(payload) != {"review_order"}
            or not isinstance(order, list)
            or len(order) != len(item_ids)
            or any(not isinstance(item_id, str) for item_id in order)
            or len(set(order)) != len(item_ids)
            or set(order) != set(item_ids)
        ):
            raise AIAdapterError("Local model changed the available cleaning guidance items.")
        return AICleaningPriority(tuple(order))
