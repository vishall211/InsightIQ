import json
from datetime import datetime, timedelta

from insightiq.ai.benchmark import (
    CASE_FILE,
    _deterministic_baseline,
    _percentile,
    _safe_rejection_rate,
    _schema_frame,
    _utc_now_iso,
)


def test_fixed_question_benchmark_has_supported_and_rejection_cases():
    benchmark = json.loads(CASE_FILE.read_text(encoding="utf-8"))
    cases = benchmark["cases"]

    assert len(cases) == 24
    assert len({case["id"] for case in cases}) == 24
    assert sum(case["expected"] is not None for case in cases) == 14
    assert sum(case["expected"] is None for case in cases) == 10


def test_deterministic_baseline_is_measured_against_the_frozen_cases():
    benchmark = json.loads(CASE_FILE.read_text(encoding="utf-8"))
    baseline = _deterministic_baseline(benchmark["cases"], _schema_frame(benchmark["schema"]))

    # Current deterministic parser includes the post-M6 wording aliases; the
    # M7 evidence file retains the historical 10/14 snapshot from its run date.
    assert baseline["exact_supported_intent_rate"] == 11 / 14
    assert baseline["unsupported_rejection_rate"] == 1.0


def test_percentile_uses_nearest_rank_and_handles_no_samples():
    assert _percentile([], 0.95) is None
    assert _percentile([8.0, 1.0, 4.0, 2.0], 0.50) == 2.0
    assert _percentile([8.0, 1.0, 4.0, 2.0], 0.95) == 8.0


def test_safe_rejection_rate_counts_invalid_as_no_plan_but_not_runtime_errors():
    records = [
        {"decision": "reject"},
        {"decision": "invalid"},
        {"decision": "runtime_error"},
        {"decision": "plan"},
    ]

    assert _safe_rejection_rate(records) == 0.5


def test_benchmark_utc_timestamp_uses_python_310_compatible_timezone() -> None:
    timestamp = datetime.fromisoformat(_utc_now_iso())

    assert timestamp.utcoffset() == timedelta(0)
