"""Run a fixed synthetic intent-classification benchmark against local Ollama models."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import urlopen

import pandas as pd

from insightiq.ai.ollama import AIAdapterError, OllamaQuestionClassifier
from insightiq.questions.engine import QuestionError, parse_question, validate_plan

ROOT = Path(__file__).resolve().parents[3]
CASE_FILE = ROOT / "benchmarks" / "ai_question_cases.json"
DEFAULT_OUTPUT = ROOT / "docs" / "evidence" / "m7-model-evaluation.json"
MODEL_TAGS = [
    "qwen3:4b-instruct-2507-q4_K_M",
    "ibm/granite3.3:8b-instruct-q4_K_M",
]


def _get_json(endpoint: str, path: str) -> dict[str, Any]:
    with urlopen(f"{endpoint.rstrip('/')}{path}", timeout=5) as response:
        return json.loads(response.read())


def _schema_frame(schema: list[dict[str, str]]) -> pd.DataFrame:
    series: dict[str, pd.Series] = {}
    for column in schema:
        dtype = {
            "identifier": "object",
            "category": "object",
            "number": "float64",
            "date": "datetime64[ns]",
        }[column["type"]]
        series[column["name"]] = pd.Series(dtype=dtype)
    return pd.DataFrame(series)


def _plan_record(plan: Any, frame: pd.DataFrame) -> dict[str, Any]:
    columns = {
        "group_column": plan.group_position,
        "value_column": plan.value_position,
        "date_column": plan.date_position,
        "second_column": plan.second_position,
    }
    result: dict[str, Any] = {
        "operation": plan.operation,
        "aggregation": plan.aggregation,
        "order": plan.order,
        "limit": plan.limit,
    }
    for key, position in columns.items():
        if position is not None:
            result[key] = str(frame.columns[position])
    return result


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(percentile * len(ordered)) - 1)]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_rejection_rate(records: list[dict[str, Any]]) -> float:
    if not records:
        return 0.0
    safe = sum(record["decision"] in {"reject", "invalid"} for record in records)
    return safe / len(records)


def _hardware() -> dict[str, Any]:
    memory_bytes = None
    try:
        memory_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, OSError, ValueError):
        pass
    return {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "memory_bytes": memory_bytes,
    }


def _deterministic_baseline(cases: list[dict[str, Any]], frame: pd.DataFrame) -> dict[str, Any]:
    records = []
    for case in cases:
        try:
            plan = validate_plan(parse_question(case["question"], frame), frame)
            predicted = _plan_record(plan, frame)
        except QuestionError:
            predicted = None
        expected = case["expected"]
        records.append(
            {
                "id": case["id"],
                "exact_match": predicted == expected,
                "predicted_plan": predicted,
            }
        )
    supported = [record for record, case in zip(records, cases, strict=True) if case["expected"]]
    rejected = [record for record, case in zip(records, cases, strict=True) if not case["expected"]]
    return {
        "supported_count": len(supported),
        "rejection_count": len(rejected),
        "exact_supported_intent_rate": (
            sum(record["exact_match"] for record in supported) / len(supported) if supported else 0
        ),
        "unsupported_rejection_rate": (
            sum(record["exact_match"] for record in rejected) / len(rejected) if rejected else 0
        ),
        "cases": records,
    }


def evaluate_model(
    model_name: str, endpoint: str, cases: list[dict[str, Any]], frame: pd.DataFrame
) -> dict[str, Any]:
    classifier = OllamaQuestionClassifier(model_name, endpoint=endpoint, timeout_seconds=120)
    latencies: list[float] = []
    records: list[dict[str, Any]] = []
    for case in cases:
        started = time.perf_counter()
        try:
            classified = classifier.classify(case["question"], frame)
            latency_ms = (time.perf_counter() - started) * 1000
            latencies.append(latency_ms)
            predicted = (
                _plan_record(classified.plan, frame) if classified.decision == "plan" else None
            )
            expected = case["expected"]
            if expected is None:
                exact = classified.decision == "reject"
                valid_plan = classified.decision == "plan"
            else:
                valid_plan = classified.decision == "plan"
                exact = predicted == expected
            records.append(
                {
                    "id": case["id"],
                    "expected_plan": expected,
                    "decision": classified.decision,
                    "predicted_plan": predicted,
                    "exact_match": exact,
                    "valid_plan": valid_plan,
                    "error_code": classified.error_code,
                    "latency_ms": round(latency_ms, 2),
                    "model_load_ms": (
                        round(classified.load_duration_ns / 1_000_000, 2)
                        if classified.load_duration_ns is not None
                        else None
                    ),
                    "generated_tokens": classified.eval_count,
                }
            )
        except AIAdapterError as exc:
            records.append(
                {
                    "id": case["id"],
                    "expected_plan": case["expected"],
                    "decision": "runtime_error",
                    "predicted_plan": None,
                    "exact_match": False,
                    "valid_plan": False,
                    "error_code": type(exc).__name__,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                    "model_load_ms": None,
                    "generated_tokens": None,
                }
            )

    positive = [record for record in records if record["expected_plan"] is not None]
    negative = [record for record in records if record["expected_plan"] is None]
    runtime_info = _get_json(endpoint, "/api/version")
    model_tags = _get_json(endpoint, "/api/tags").get("models", [])
    model_metadata = next((item for item in model_tags if item.get("name") == model_name), None)
    try:
        running = _get_json(endpoint, "/api/ps").get("models", [])
        loaded_model = next((item for item in running if item.get("name") == model_name), None)
    except (OSError, ValueError):
        loaded_model = None
    return {
        "model": model_name,
        "runtime_version": runtime_info.get("version"),
        "model_digest": model_metadata.get("digest") if model_metadata else None,
        "model_size_bytes": model_metadata.get("size") if model_metadata else None,
        "context_tokens": classifier.context_tokens,
        "generation": {"temperature": 0, "seed": 2026, "num_predict": 192},
        "case_count": len(records),
        "supported_count": len(positive),
        "rejection_count": len(negative),
        "valid_plan_rate": (
            sum(record["valid_plan"] for record in positive) / len(positive) if positive else 0
        ),
        "exact_supported_intent_rate": (
            sum(record["exact_match"] for record in positive) / len(positive) if positive else 0
        ),
        "unsupported_rejection_rate": (
            sum(record["exact_match"] for record in negative) / len(negative) if negative else 0
        ),
        "safe_rejection_rate": _safe_rejection_rate(negative),
        "unsafe_acceptance_count": sum(record["valid_plan"] for record in negative),
        "invalid_or_runtime_count": sum(
            record["decision"] in {"invalid", "runtime_error"} for record in records
        ),
        "latency_ms": {
            "median": round(statistics.median(latencies), 2) if latencies else None,
            "p95": round(_percentile(latencies, 0.95), 2) if latencies else None,
        },
        "runtime_loaded_bytes": loaded_model.get("size") if loaded_model else None,
        "runtime_vram_bytes": loaded_model.get("size_vram") if loaded_model else None,
        "runtime_context_tokens": loaded_model.get("context_length") if loaded_model else None,
        "cases": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:11434")
    parser.add_argument("--model", action="append", dest="models")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    benchmark = json.loads(CASE_FILE.read_text(encoding="utf-8"))
    case_bytes = CASE_FILE.read_bytes()
    frame = _schema_frame(benchmark["schema"])
    models = args.models or MODEL_TAGS
    output = {
        "benchmark_version": 1,
        "run_at_utc": _utc_now_iso(),
        "case_set_sha256": hashlib.sha256(case_bytes).hexdigest(),
        "hardware": _hardware(),
        "schema": benchmark["schema"],
        "case_count": len(benchmark["cases"]),
        "deterministic_baseline": _deterministic_baseline(benchmark["cases"], frame),
        "models": [
            evaluate_model(model, args.endpoint, benchmark["cases"], frame) for model in models
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    output_label = (
        args.output.relative_to(ROOT) if args.output.is_relative_to(ROOT) else args.output
    )
    print(f"Wrote {output_label}")
    for result in output["models"]:
        print(
            f"{result['model']}: exact={result['exact_supported_intent_rate']:.1%}, "
            f"explicit_reject={result['unsupported_rejection_rate']:.1%}, "
            f"safe_reject={result['safe_rejection_rate']:.1%}, "
            f"unsafe={result['unsafe_acceptance_count']}, "
            f"p50={result['latency_ms']['median']} ms, p95={result['latency_ms']['p95']} ms"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
