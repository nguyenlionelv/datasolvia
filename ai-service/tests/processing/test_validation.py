import numpy as np
import pandas as pd
import pytest

from ai_service.processing.validation import compare_data, validate_data


def test_quality_failures_are_results_and_ids_are_composite():
    data = pd.DataFrame({"id": [1, 1, 2], "part": [1, 2, 1], "x": [1, np.nan, np.inf], "target": [0, 1, None]}, index=[2, 2, 9])
    result = validate_data(data, target="target", id_columns=["id", "part"], rules={})
    table = result.data.set_index("rule")
    assert table.loc["id_unique", "passed"]
    for rule in ("row_identity", "target_missing", "feature_missing", "finite_features"):
        assert not table.loc[rule, "passed"]
    assert result.metrics["check_status"] == "needs_attention"


def test_schema_rules_and_missing_duplicate_thresholds():
    data = pd.DataFrame({"x": [1., 1., None, 2.], "cat": ["a", "a", "b", "c"], "target": [0, 0, 1, 1]})
    result = validate_data(data, target="target", id_columns=[], rules={"max_missing_ratio": 0.25,
                           "allow_duplicates": True, "expected_columns": ["x", "cat", "target"],
                           "expected_dtypes": {"x": "float64"}, "require_numeric_features": True})
    table = result.data.set_index("rule")
    assert table.loc["feature_missing", "passed"]
    assert table.loc["duplicate_rows", "passed"]
    assert table.loc["expected_columns", "passed"]
    assert table.loc["expected_dtypes", "passed"]
    assert not table.loc["numeric_features", "passed"]
    result = validate_data(data, target="absent", id_columns=["absent_id"], rules={})
    assert not result.data.set_index("rule").loc["target_present", "passed"]


def test_quality_empty_duplicate_column_and_rule_type_validation():
    result = validate_data(pd.DataFrame(columns=["target", "target"]), target="target", id_columns=[], rules={})
    assert not result.data.set_index("rule").loc["column_names", "passed"]
    with pytest.raises(ValueError, match="unknown"):
        validate_data(pd.DataFrame(), target="target", id_columns=[], rules={"imaginary": True})
    with pytest.raises(ValueError):
        validate_data(pd.DataFrame(), target="target", id_columns=[], rules={"max_missing_ratio": 2})


def test_comparison_tracks_real_shape_missing_distribution_and_information_loss():
    before = pd.DataFrame({"x": [1., 2., np.nan], "cat": ["a", "a", "b"], "target": [0, 1, 0]}, index=[5, 13, 29])
    after = before.loc[[5, 29]].drop(columns="cat").copy()
    after.loc[29, "x"] = 7
    after.loc[5, "target"] = 1
    result = compare_data(before, after, target="target")
    assert result.metrics["removed_rows"] == 1
    assert result.metrics["removed_columns"] == 1
    assert result.metrics["target_changed_cells"] == 1
    x = result.data.loc[(result.data.scope == "distribution") & (result.data.column == "x")].iloc[0]
    assert x.before["mean"] == 1.5
    assert x.after["mean"] == 4
    missing = result.data.loc[(result.data.scope == "missing") & (result.data.column == "x")].iloc[0]
    assert missing.before == 1 and missing.after == 0
    assert {w.code for w in result.warnings} == {"INFORMATION_REMOVED", "TARGET_CHANGED"}
    assert result.data.loc[result.data.scope == "removed_rows"].iloc[0].before == [13]


def test_comparison_reports_infinity_instead_of_losing_it():
    frame = pd.DataFrame({"x": [1, np.inf, np.nan]})
    result = compare_data(frame, frame.copy())
    row = result.data.loc[result.data.scope == "distribution"].iloc[0]
    assert row.before["count"] == 1
    assert row.before["nonfinite_count"] == 1
    assert row.before["missing_count"] == 1
