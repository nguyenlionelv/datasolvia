from copy import deepcopy

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ai_service.processing.features import engineer_features
from ai_service.processing.pipeline import fit_pipeline, transform_data
from ai_service.processing.types import ProcessingStep


def apply(data, operation, columns, parameters, fit=False, transformer=None):
    return engineer_features(data, ProcessingStep("feature", operation, columns, parameters),
                             target="target", id_columns=["id"], fit=fit, transformer=transformer)


def base():
    return pd.DataFrame({"id": [9, 8, 7, 6], "x": [0., 2, 4, 6], "y": [1., 2, 3, 4],
                         "cat": ["a", "b", "a", "b"], "target": [0, 1, 0, 1]}, index=[7, 19, 31, 88])


@pytest.mark.parametrize("drop,columns,values", [
    ("none", ["cat_a", "cat_b"], [[1, 0], [0, 1], [1, 0], [0, 1]]),
    ("first", ["cat_b"], [[0], [1], [0], [1]]),
    ("if_binary", ["cat_b"], [[0], [1], [0], [1]])])
def test_one_hot_drop_modes_and_names(drop, columns, values):
    data = base()
    original = data.copy()
    result = apply(data, "one_hot", ["cat"], {"drop": drop}, fit=True)
    assert list(result.data.frame.columns) == ["id", "x", "y", *columns, "target"]
    np.testing.assert_array_equal(result.data.frame[columns], values)
    assert_frame_equal(data, original)
    assert result.data.frame.index.equals(data.index)
    assert result.data.frame.target.equals(data.target)


@pytest.mark.parametrize("policy", ["ignore", "error"])
def test_one_hot_unknown_policy_and_state_does_not_change(policy):
    data = base()
    params = {"handle_unknown": policy}
    fitted = apply(data, "one_hot", ["cat"], params, fit=True)
    state = deepcopy(fitted.data.learned_parameters)
    test = data.iloc[[0]].copy()
    test["cat"] = "new"
    if policy == "error":
        with pytest.raises(ValueError, match="categories"):
            apply(test, "one_hot", ["cat"], params, transformer=fitted.data.transformer)
    else:
        transformed = apply(test, "one_hot", ["cat"], params, transformer=fitted.data.transformer)
        assert list(transformed.data.frame[["cat_a", "cat_b"]].iloc[0]) == [0, 0]
        assert transformed.warnings[0].code == "UNKNOWN_CATEGORY"
    assert fitted.data.learned_parameters == state


@pytest.mark.parametrize("policy", ["error", "use_encoded_value"])
def test_ordinal_declared_order_and_unknown(policy):
    data = base()
    params = {"categories": {"cat": ["b", "a"]}, "handle_unknown": policy}
    if policy == "use_encoded_value":
        params["unknown_value"] = -3
    fitted = apply(data, "ordinal", ["cat"], params, fit=True)
    assert list(fitted.data.frame.cat) == [1, 0, 1, 0]
    data.loc[7, "cat"] = "new"
    if policy == "error":
        with pytest.raises(ValueError, match="unknown"):
            apply(data, "ordinal", ["cat"], params, transformer=fitted.data.transformer)
    else:
        assert apply(data, "ordinal", ["cat"], params, transformer=fitted.data.transformer).data.frame.loc[7, "cat"] == -3


@pytest.mark.parametrize("method,parameters,expected", [
    ("standard", {}, [-3 / np.sqrt(5), -1 / np.sqrt(5), 1 / np.sqrt(5), 3 / np.sqrt(5)]),
    ("standard", {"with_mean": False, "with_std": False}, [0, 2, 4, 6]),
    ("standard", {"with_mean": False}, [0, 2 / np.sqrt(5), 4 / np.sqrt(5), 6 / np.sqrt(5)]),
    ("standard", {"with_std": False}, [-3, -1, 1, 3]),
    ("min_max", {"feature_range": [-1, 1]}, [-1, -1 / 3, 1 / 3, 1]),
    ("robust", {}, [-1, -1 / 3, 1 / 3, 1]),
    ("robust", {"with_centering": False, "with_scaling": False}, [0, 2, 4, 6]),
    ("robust", {"quantile_range": [10, 90]}, [-0.625, -1 / 4.8, 1 / 4.8, 0.625])])
def test_scale_methods_and_flags(method, parameters, expected):
    data = base()
    p = {"method": method} | parameters
    result = apply(data, "scale", ["x"], p, fit=True)
    np.testing.assert_allclose(result.data.frame.x, expected, atol=1e-12)
    assert result.data.frame.id.equals(data.id)
    test = data.iloc[[0]].copy()
    test["x"] = 12
    learned = deepcopy(result.data.learned_parameters)
    apply(test, "scale", ["x"], p, transformer=result.data.transformer)
    assert result.data.learned_parameters == learned


@pytest.mark.parametrize("strategy,expected", [("uniform", [0, 0, 0, 1]), ("quantile", [0, 0, 1, 1])])
def test_binning_train_edges_and_outside_values(strategy, expected):
    data = base()
    data["x"] = [0., 1, 2, 100]
    p = {"strategy": strategy, "n_bins": 2}
    fitted = apply(data, "binning", ["x"], p, fit=True)
    assert list(fitted.data.frame.x) == expected
    test = data.iloc[:3].copy()
    test["x"] = [-100, 1000, None]
    transformed = apply(test, "binning", ["x"], p, transformer=fitted.data.transformer)
    assert list(transformed.data.frame.x.iloc[:2]) == [0, 1]
    assert pd.isna(transformed.data.frame.x.iloc[2])


@pytest.mark.parametrize("base_value,expected", [("e", np.log(11)), ("10", np.log10(11))])
def test_log_bases_and_invalid_values(base_value, expected):
    data = base()
    result = apply(data, "log_transform", ["x"], {"offset": 11, "base": base_value})
    assert result.data.frame.x.iloc[0] == pytest.approx(expected)
    with pytest.raises(ValueError, match="positive"):
        apply(data, "log_transform", ["x"], {})


@pytest.mark.parametrize("formula,expected", [("sum", [1, 4, 7, 10]), ("difference", [-1, 0, 1, 2]),
                                               ("product", [0, 4, 12, 24]), ("ratio", [0, 1, 4 / 3, 1.5])])
def test_numeric_formulas(formula, expected):
    result = apply(base(), "numeric_feature", ["x", "y"], {"formula": formula, "output_column": "derived"})
    np.testing.assert_allclose(result.data.frame.derived, expected)


def test_zero_policy_and_generated_name_collision():
    data = base()
    data.loc[7, "y"] = 0
    p = {"formula": "ratio", "output_column": "ratio"}
    with pytest.raises(ValueError, match="denominator"):
        apply(data, "numeric_feature", ["x", "y"], p)
    result = apply(data, "numeric_feature", ["x", "y"], p | {"zero_policy": "missing"})
    assert pd.isna(result.data.frame.loc[7, "ratio"])
    assert result.warnings[0].code == "ZERO_DENOMINATOR"
    with pytest.raises(ValueError, match="new"):
        apply(data, "numeric_feature", ["x", "y"], p | {"output_column": "id"})
    data["cat_a"] = 0
    with pytest.raises(ValueError, match="collides"):
        apply(data, "one_hot", ["cat"], {}, fit=True)


@pytest.mark.parametrize("drop", [False, True])
def test_datetime_components_missing_and_drop(drop):
    data = base()
    data["date"] = pd.to_datetime(["2024-02-03", None, "2024-02-05", "2024-01-01"])
    p = {"components": ["year", "month", "day", "day_of_week", "is_weekend"], "drop_original": drop}
    result = apply(data, "datetime_features", ["date"], p)
    assert list(result.data.frame.loc[7, ["date_year", "date_month", "date_day", "date_day_of_week", "date_is_weekend"]]) == [2024, 2, 3, 5, 1]
    assert result.data.frame.loc[19, ["date_year", "date_is_weekend"]].isna().all()
    assert ("date" in result.data.frame) != drop


def test_pipeline_fit_train_transform_test_and_state_isolation():
    data = base()
    data.loc[19, "x"] = np.nan
    steps = [ProcessingStep("cleaning", "fill_missing", ["x"], {"strategy": "median"}),
             ProcessingStep("feature", "scale", ["x"], {"method": "standard"}),
             ProcessingStep("feature", "one_hot", ["cat"], {"handle_unknown": "ignore"}),
             ProcessingStep("feature", "numeric_feature", ["x", "y"], {"formula": "sum", "output_column": "sum"})]
    original = data.copy()
    fitted = fit_pipeline(data, steps, target="target", id_columns=["id"], seed=8)
    learned = deepcopy(fitted.data.learned_parameters)
    test = data.iloc[[0, 1]].copy()
    test["x"] = [1000., np.nan]
    test["cat"] = ["new", "b"]
    result = transform_data(test, fitted.data)
    expected_train = [0, 4, 4, 6]
    mean = np.mean(expected_train)
    std = np.std(expected_train)
    assert result.data.frame.loc[19, "x"] == pytest.approx((4 - mean) / std)
    assert result.data.frame.loc[7, "x"] == pytest.approx((1000 - mean) / std)
    assert list(result.data.frame.loc[7, ["cat_a", "cat_b"]]) == [0, 0]
    assert result.data.frame.index.equals(test.index)
    assert result.data.frame.target.equals(test.target)
    assert result.data.frame.id.equals(test.id)
    assert fitted.data.learned_parameters == learned
    steps[0].parameters["strategy"] = "mean"
    assert fitted.data.steps[0].parameters["strategy"] == "median"
    assert_frame_equal(data, original)
    with pytest.raises(ValueError, match="columns/order"):
        transform_data(test[["x", "id", "y", "cat", "target"]], fitted.data)


@pytest.mark.parametrize("step", [
    ProcessingStep("cleaning", "drop_duplicates", ["cat", "target"], {}),
    ProcessingStep("cleaning", "handle_outliers", ["x"], {"action": "drop_rows", "method": "iqr"})])
def test_pipeline_rejects_row_removal_before_transform(step):
    fitted = fit_pipeline(base(), [step], target="target", id_columns=["id"], seed=1)
    assert any(w.code == "ROW_REMOVAL_PIPELINE" for w in fitted.warnings)
    with pytest.raises(ValueError, match="row-removing"):
        transform_data(base(), fitted.data)


def test_constant_all_missing_and_empty_transform():
    data = base()
    data["x"] = 3.
    scaled = apply(data, "scale", ["x"], {"method": "standard"}, fit=True)
    assert list(scaled.data.frame.x) == [0] * 4
    binned = apply(data, "binning", ["x"], {"strategy": "quantile"}, fit=True)
    assert list(binned.data.frame.x) == [0] * 4
    assert any(w.code == "REDUCED_BINS" for w in binned.warnings)
    empty = apply(data.iloc[:0], "scale", ["x"], {"method": "standard"}, transformer=scaled.data.transformer)
    assert empty.data.frame.empty
    data["x"] = np.nan
    with pytest.raises(ValueError, match="all-missing"):
        apply(data, "binning", ["x"], {"strategy": "quantile"}, fit=True)


@pytest.mark.parametrize("operation,p", [("one_hot", {}), ("scale", {"method": "standard"}), ("binning", {"strategy": "uniform"})])
def test_learned_operations_require_train_fit_and_protect_target(operation, p):
    with pytest.raises(ValueError, match="requires fit"):
        apply(base(), operation, ["x"], p)
    with pytest.raises(ValueError, match="protected"):
        apply(base(), operation, ["target"], p, fit=True)
