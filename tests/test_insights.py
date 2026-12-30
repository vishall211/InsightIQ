"""Threshold and edge-case coverage for deterministic insight rules."""

import numpy as np
import pandas as pd
import pytest

from insightiq.insights.engine import generate_insights


def _kind(findings: list, kind: str) -> list:
    return [finding for finding in findings if finding.kind == kind]


def test_missingness_uses_total_rows_and_stably_limits_to_two_columns() -> None:
    frame = pd.DataFrame(
        {
            "first": [None, 1, None, 3],
            "second": [None, None, 2, 3],
            "third": [1, None, 2, 3],
        }
    )
    results = _kind(generate_insights(frame), "missingness")
    assert [item.column_positions for item in results] == [(0,), (1,)]
    assert results[0].evidence == {
        "missing_count": 2,
        "denominator_rows": 4,
        "missing_share": 0.5,
    }
    assert pd.isna(frame.iloc[0, 0])


def test_missingness_handles_zero_rows_and_all_null_columns() -> None:
    assert not _kind(generate_insights(pd.DataFrame(columns=["empty"])), "missingness")
    all_null = pd.DataFrame({"empty": [None, None]})
    result = _kind(generate_insights(all_null), "missingness")
    assert result[0].evidence["missing_share"] == 1.0


def test_outlier_rule_matches_tukey_fences_and_requires_four_finite_values() -> None:
    below_minimum = pd.DataFrame({"value": [0.0, 100.0, None]})
    at_minimum = pd.DataFrame({"value": [0.0, 0.0, 0.0, 100.0]})
    assert not _kind(generate_insights(below_minimum), "outlier_candidate")
    result = _kind(generate_insights(at_minimum), "outlier_candidate")
    assert result[0].evidence["candidate_count"] == 1
    assert result[0].evidence["finite_observation_count"] == 4


def test_outlier_rule_excludes_non_finite_values_from_fence_calculation() -> None:
    frame = pd.DataFrame({"value": [0.0, 0.0, 0.0, 0.0, 100.0, np.inf]})
    result = _kind(generate_insights(frame), "outlier_candidate")
    assert result[0].evidence["candidate_count"] == 2
    assert result[0].evidence["finite_observation_count"] == 5
    assert result[0].evidence["denominator_rows"] == 6


def test_correlation_requires_thirty_pairs_and_strong_absolute_association() -> None:
    x = np.arange(30, dtype=float)
    strong = pd.DataFrame({"x": x, "y": x * 3 + 2})
    too_few = strong.iloc[:29].copy()
    assert not _kind(generate_insights(too_few), "numeric_association")
    finding = _kind(generate_insights(strong), "numeric_association")[0]
    assert finding.evidence["paired_count"] == 30
    assert finding.evidence["pearson_r"] == pytest.approx(1.0)

    # Orthogonal components give a reproducible correlation close to 0.69.
    centered = np.arange(30, dtype=float) - 14.5
    orthogonal = np.random.default_rng(42).normal(size=30)
    orthogonal -= orthogonal.mean()
    orthogonal -= centered * (np.dot(orthogonal, centered) / np.dot(centered, centered))
    scale = np.sqrt(1 / (0.69**2) - 1) * np.linalg.norm(centered) / np.linalg.norm(orthogonal)
    y = centered + scale * orthogonal
    weaker = pd.DataFrame({"x": centered, "y": y})
    assert np.corrcoef(centered, y)[0, 1] < 0.70
    assert not _kind(generate_insights(weaker), "numeric_association")

    scale_at_cutoff = (
        np.sqrt(1 / (0.70**2) - 1) * np.linalg.norm(centered) / np.linalg.norm(orthogonal)
    )
    exact_cutoff = pd.DataFrame({"x": centered, "y": centered + scale_at_cutoff * orthogonal})
    assert np.corrcoef(centered, exact_cutoff["y"])[0, 1] == pytest.approx(0.70)
    assert len(_kind(generate_insights(exact_cutoff), "numeric_association")) == 1


def test_category_concentration_boundaries_and_identifier_exclusion() -> None:
    exact = pd.DataFrame({"group": ["A"] * 16 + ["B"] * 4})
    below_share = pd.DataFrame({"group": ["A"] * 15 + ["B"] * 5})
    below_count = pd.DataFrame({"group": ["A"] * 15 + ["B"] * 4})
    assert (
        _kind(generate_insights(exact), "category_concentration")[0].evidence[
            "leading_category_share"
        ]
        == 0.8
    )
    assert not _kind(generate_insights(below_share), "category_concentration")
    assert not _kind(generate_insights(below_count), "category_concentration")

    identifiers = pd.DataFrame({"record_id": [f"id-{i}" for i in range(60)]})
    assert not _kind(generate_insights(identifiers), "category_concentration")


def test_monthly_volume_uses_observed_utc_months_and_exact_ratio_boundary() -> None:
    at_threshold = pd.DataFrame(
        {"date": ["2025-01-01"] * 2 + ["2025-02-01"] * 2 + ["2025-03-01"] * 3}
    )
    below_threshold = pd.DataFrame(
        {"date": ["2025-01-01"] * 2 + ["2025-02-01"] * 2 + ["2025-03-01"] * 2}
    )
    one_month = pd.DataFrame({"date": ["2025-01-01"] * 4})
    result = _kind(generate_insights(at_threshold), "monthly_volume")
    assert result[0].evidence["peak_to_median_ratio"] == 1.5
    assert result[0].evidence["observed_month_count"] == 3
    assert not _kind(generate_insights(below_threshold), "monthly_volume")
    assert not _kind(generate_insights(one_month), "monthly_volume")


def test_finding_contract_is_stable_duplicate_name_safe_and_non_mutating() -> None:
    frame = pd.DataFrame([[None, 1.0], [2.0, 100.0]], columns=["same", "same"])
    before = frame.copy(deep=True)
    first = generate_insights(frame, source_version="Uploaded original")
    second = generate_insights(frame, source_version="Uploaded original")
    assert [finding.as_dict() for finding in first] == [finding.as_dict() for finding in second]
    assert all(finding.source_version == "Uploaded original" for finding in first)
    assert all(finding.source_revision == 0 for finding in first)
    assert all(finding.rule_version == "1" and finding.finding_id for finding in first)
    assert any(
        finding.column_positions == (0,) and finding.columns == ("same",) for finding in first
    )
    pd.testing.assert_frame_equal(frame, before)


def test_empty_all_null_constant_and_unsuitable_data_return_no_false_findings() -> None:
    frames = [
        pd.DataFrame(),
        pd.DataFrame({"empty": [None, None, None]}),
        pd.DataFrame({"constant": [4.0] * 35, "label": ["one"] * 20 + ["two"] * 15}),
    ]
    for frame in frames:
        assert len(generate_insights(frame)) <= 10
    assert not _kind(generate_insights(frames[0]), "monthly_volume")
    assert not _kind(generate_insights(frames[1]), "numeric_association")


def test_each_family_is_capped_at_two_findings_and_ordered_by_evidence() -> None:
    frame = pd.DataFrame(
        {
            "missing_a": [None] * 3 + list(range(37)),
            "missing_b": [None] * 2 + list(range(38)),
            "missing_c": [None] + list(range(39)),
            "category_a": ["main"] * 30 + ["other"] * 10,
            "category_b": ["main"] * 36 + ["other"] * 4,
            "category_c": ["main"] * 32 + ["other"] * 8,
        }
    )
    results = generate_insights(frame)
    assert len(_kind(results, "missingness")) <= 2
    assert len(_kind(results, "category_concentration")) <= 2
    missing = _kind(results, "missingness")
    assert [item.column_positions[0] for item in missing] == [0, 1]
