import math

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ai_service.processing.outliers import detect_outliers
from ai_service.processing.statistics import test_statistics as statistics


@pytest.mark.parametrize("method", ["pearson", "spearman"])
@pytest.mark.parametrize("alternative", ["two-sided", "less", "greater"])
def test_perfect_correlation_and_missing(method, alternative):
    data = pd.DataFrame({"a": [1, 2, 3, None], "b": [2, 4, 6, 8]}, index=[2, 4, 8, 16])
    result = statistics(data, method=method, columns=["a", "b"], parameters={"alternative": alternative})
    row = result.data.iloc[0]
    assert row["statistic"] == pytest.approx(1)
    assert row["used_rows"] == 3
    assert result.metrics["omitted_rows"] == 1
    with pytest.raises(ValueError, match="missing"):
        statistics(data, method=method, columns=["a", "b"], parameters={"nan_policy": "raise"})


def test_describe_chi_square_welch_and_ordered_spearman():
    data = pd.DataFrame({"x": [1, 2, 3, 4], "g": ["a", "a", "b", "b"]})
    described = statistics(data, method="describe", columns=["x"], parameters={"percentiles": [0.1, 0.9]}).data.iloc[0]
    assert described["mean"] == 2.5
    assert described["10%"] == pytest.approx(1.3)
    welch = statistics(data, method="welch_t", columns=["x", "g"], parameters={"groups": ["a", "b"]}).data.iloc[0]
    assert welch["statistic"] == pytest.approx(-2 / math.sqrt(0.5))
    assert welch["p_value"] == pytest.approx(0.105572809, rel=1e-7)
    contingency = pd.DataFrame({"a": ["x"] * 20 + ["y"] * 20,
                                 "b": (["u"] * 10 + ["v"] * 10) * 2})
    for correction in (False, True):
        row = statistics(contingency, method="chi_square", columns=["a", "b"], parameters={"correction": correction}).data.iloc[0]
        assert row["statistic"] == 0
        assert row["p_value"] == 1
    ordered = pd.DataFrame({"a": pd.Categorical(["low", "medium", "high"], categories=["low", "medium", "high"], ordered=True), "b": [1, 2, 3]})
    assert statistics(ordered, method="spearman", columns=["a", "b"], parameters={}).data.iloc[0]["statistic"] == 1


@pytest.mark.parametrize("method", ["pearson", "spearman", "chi_square", "welch_t"])
def test_undefined_statistics_are_not_zero_success(method):
    data = pd.DataFrame({"x": [1, 1], "g": [1, 1]})
    result = statistics(data, method=method, columns=["x", "g"],
                        parameters={"groups": [1, 2]} if method == "welch_t" else {})
    assert result.data.iloc[0]["statistic"] is None
    assert any(w.code == "UNDEFINED_STATISTIC" for w in result.warnings)


@pytest.mark.parametrize("method,parameters", [("iqr", {}), ("zscore", {"threshold": 1, "ddof": 0}),
                                                ("zscore", {"threshold": 1, "ddof": 1})])
def test_outlier_thresholds_and_row_identity(method, parameters):
    data = pd.DataFrame({"x": [0.0, 0, 0, 0, 10, np.nan]}, index=[9, 3, 8, 20, 31, 77])
    original = data.copy(deep=True)
    result = detect_outliers(data, method=method, columns=["x"], parameters=parameters)
    table = result.data.set_index("row_id")
    assert table.loc[31, "is_outlier"]
    assert table.loc[77, "is_outlier"] is None
    assert result.metrics["outlier_rows"] == 1
    if method == "iqr":
        assert table.loc[31, "upper"] == 0
    else:
        assert table.loc[31, "upper"] == pytest.approx(6 if parameters["ddof"] == 0 else 2 + math.sqrt(20))
    assert_frame_equal(data, original)


def test_isolation_forest_reproducible_vector_scores():
    data = pd.DataFrame({"x": [0, 0, 1, 1, 100, None], "y": [0, 1, 0, 1, 100, 5]}, index=[1, 4, 7, 9, 33, 80])
    first = detect_outliers(data, method="isolation_forest", columns=["x", "y"], parameters={"seed": 5, "n_estimators": 30, "contamination": 0.2})
    second = detect_outliers(data, method="isolation_forest", columns=["x", "y"], parameters={"seed": 5, "n_estimators": 30, "contamination": 0.2})
    assert_frame_equal(first.data, second.data)
    assert first.data.set_index("row_id").loc[33, "is_outlier"]
    assert first.data["column"].isna().all()
    assert first.metrics["seed"] == 5


def test_constant_missing_and_invalid_methods():
    for method in ("iqr", "zscore", "isolation_forest"):
        result = detect_outliers(pd.DataFrame({"x": [None, None]}, dtype=float), method=method, columns=["x"], parameters={})
        assert result.data["is_outlier"].isna().all()
        assert result.warnings
    with pytest.raises(NotImplementedError):
        statistics(pd.DataFrame({"x": [1]}), method="made_up", columns=["x"], parameters={})
    with pytest.raises(ValueError):
        detect_outliers(pd.DataFrame({"x": [1]}), method="isolation_forest", columns=["x"], parameters={"n_estimators": 501})
