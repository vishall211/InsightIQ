"""Run synthetic smoke checks for local AI answer highlights and cleaning guidance."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import urlopen

from insightiq.ai.advisory import OllamaEvidenceAdvisor
from insightiq.ai.ollama import OllamaLocalModel
from insightiq.questions.engine import QueryAnswer

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "evidence" / "m7-ai-advisory-smoke.json"


def _get_json(endpoint: str, path: str) -> dict[str, object]:
    with urlopen(f"{endpoint.rstrip('/')}{path}", timeout=5) as response:
        return json.loads(response.read())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default="qwen3:4b-instruct-2507-q4_K_M")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    client = OllamaLocalModel(args.model, endpoint=args.endpoint)
    advisor = OllamaEvidenceAdvisor(client)
    answer = QueryAnswer(
        summary="Showing two group averages. Three rows were used; none were excluded.",
        source_version="Current version",
        method="mean of revenue by region",
        result_rows=[{"group": "East", "value": 20.0}, {"group": "West", "value": 10.0}],
        valid_rows=3,
        excluded_rows=0,
        limitations="Blank group labels and invalid measures are excluded.",
        chart_kind="bar",
    )
    recommendations = {
        "suggestions": [
            {
                "id": "remove_duplicates",
                "reason": "Exact duplicate records were detected.",
                "affected_rows": 3,
                "step": {"action": "remove_duplicates"},
            },
            {
                "id": "fill_missing:2",
                "reason": "Fill missing cells with the observed median.",
                "affected_rows": 2,
                "step": {"action": "fill_missing", "column_position": 2},
            },
        ],
        "review_notes": [
            {"column": "quantity", "reason": "Outlier candidates need manual review."}
        ],
    }

    answer_started = time.perf_counter()
    highlight = advisor.highlight_answer(answer)
    answer_latency_ms = round((time.perf_counter() - answer_started) * 1000, 2)
    cleaning_started = time.perf_counter()
    priority = advisor.prioritize_cleaning(recommendations)
    cleaning_latency_ms = round((time.perf_counter() - cleaning_started) * 1000, 2)

    model_tags = _get_json(args.endpoint, "/api/tags").get("models", [])
    model_metadata = next((item for item in model_tags if item.get("name") == args.model), None)
    runtime = _get_json(args.endpoint, "/api/version").get("version")
    expected_ids = {"suggestion:0", "suggestion:1", "review_note:0"}
    if highlight is None or set(priority.item_ids) != expected_ids:
        raise RuntimeError("A synthetic advisory check did not produce a valid grounded result.")

    report = {
        "benchmark_version": 1,
        "run_at_utc": datetime.now(UTC).isoformat(),
        "model": args.model,
        "model_digest": model_metadata.get("digest") if model_metadata else None,
        "runtime_version": runtime,
        "fixture": "two grouped averages and three pre-existing cleaning guidance items",
        "answer_highlight": {
            "row_index": highlight.row_index,
            "claim": highlight.claim,
            "text": highlight.text,
            "latency_ms": answer_latency_ms,
        },
        "cleaning_priority": {
            "item_ids": list(priority.item_ids),
            "item_count": len(priority.item_ids),
            "latency_ms": cleaning_latency_ms,
            "contains_only_existing_items": set(priority.item_ids) == expected_ids,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    label = args.output.relative_to(ROOT) if args.output.is_relative_to(ROOT) else args.output
    print(f"Wrote {label}")
    print(f"Answer highlight: {highlight.claim} at row {highlight.row_index}")
    print(f"Cleaning priority: {len(priority.item_ids)} existing items, no operation changes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
