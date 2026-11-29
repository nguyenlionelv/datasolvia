import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ai_service.processing.cleaning import clean_data
from ai_service.processing.splitting import split_data
from ai_service.processing.types import ProcessingStep


def sample():
    return pd.DataFrame({"id": range(12), "x": range(12), "target": [0, 1] * 6,
                         "group": np.repeat(["a", "b", "c", "d"], 3),
                         "time": pd.date_range("2024-01-01", periods=12)}, index=np.arange(12) * 7 + 3)


@pytest.mark.parametrize("strategy", ["random", "stratified", "group", "time"])
def test_split_disjoint_reproducible_protected(strategy):
    data = sample()
    kwargs = {"group_column": "group"} if strategy == "group" else {"time_column": "time"} if strategy == "time" else {}
    result = split_data(data, target="target", strategy=strategy, test_size=0.25, seed=4, **kwargs)
    again = split_data(data, target="target", strategy=strategy, test_size=0.25, seed=4, **kwargs)
    train, test = result.data.train, result.data.test
    assert_frame_equal(train, again.data.train)
    assert set(train.index).isdisjoint(test.index)
    assert set(train.index) | set(test.index) == set(data.index)
    assert_frame_equal(pd.concat([train, test]).sort_index(), data.sort_index())
    if strategy == "stratified":
        assert train.target.nunique() == test.target.nunique() == 2
    if strategy == "group":
        assert set(train.group).isdisjoint(test.group)
        assert result.metrics["test_groups"] == 1
    if strategy == "time":
        assert train.time.max() < test.time.min()
        assert result.data.seed is None


def test_time_boundary_ties_and_invalid_split_no_fallback():
    data = sample()
    data["time"] = pd.to_datetime(["2024-01-01"] * 3 + ["2024-01-02"] * 9)
    result = split_data(data, target="target", strategy="time", test_size=0.2, seed=0, time_column="time")
    assert len(result.data.test) == 9
    assert result.warnings[0].code == "TIME_BOUNDARY_TIES"
    data["time"] = pd.Timestamp("2024-01-01")
    with pytest.raises(ValueError):
        split_data(data, target="target", strategy="time", test_size=0.2, seed=0, time_column="time")
    data["target"] = [1] + [0] * 11
    with pytest.raises(ValueError):
        split_data(data, target="target", strategy="stratified", test_size=0.2, seed=0)
    with pytest.raises(ValueError):
        split_data(data, target="target", strategy="group", test_size=0.2, seed=0)


@pytest.mark.parametrize("strategy,expected", [("mean", 4), ("median", 3), ("most_frequent", 1), ("constant", 17)])
def test_fill_missing_train_state_and_no_mutation(strategy, expected):
    data = pd.DataFrame({"id": [2, 3, 4, 5, 6], "x": [1, 1, 5, 9, None], "target": [0, 1, 0, 1, 1]}, index=[2, 8, 17, 31, 44])
    original = data.copy()
    p = {"strategy": strategy} | ({"value": 17} if strategy == "constant" else {})
    step = ProcessingStep("cleaning", "fill_missing", ["x"], p)
    fitted = clean_data(data, step, target="target", id_columns=["id"], fit=True)
    assert fitted.data.frame.loc[44, "x"] == expected
    assert fitted.metrics["filled_cells"] == 1
    test = data.iloc[[0, 4]].copy()
    test.loc[2, "x"] = 1e9
    transformed = clean_data(test, step, target="target", id_columns=["id"], transformer=fitted.data.transformer)
    assert transformed.data.frame.loc[44, "x"] == expected
    assert_frame_equal(data, original)
    if strategy != "constant":
        with pytest.raises(ValueError, match="requires fit"):
            clean_data(test, step, target="target", id_columns=["id"])


@pytest.mark.parametrize("dtype,values,expected", [
    ("integer", ["1", None], "Int64"), ("number", ["1.5", None], "Float64"),
    ("string", [1, None], "string"), ("boolean", ["true", None], "boolean"),
    ("datetime", ["2024-01-01", None], "datetime64[ns]")])
def test_strict_dtype_conversions(dtype, values, expected):
    data = pd.DataFrame({"x": pd.Series(values, dtype=object), "target": [0, 1]})
    step = ProcessingStep("cleaning", "convert_dtype", ["x"], {"dtype": dtype})
    result = clean_data(data, step, target="target", id_columns=[])
    assert str(result.data.frame.x.dtype) == expected
    assert pd.isna(result.data.frame.x.iloc[1])
    assert result.data.frame.x.iloc[0] == ({"integer": 1, "number": 1.5, "string": "1", "boolean": True,
                                            "datetime": pd.Timestamp("2024-01-01")}[dtype])


@pytest.mark.parametrize("dtype,value", [("integer", "1.5"), ("boolean", "yes"), ("number", "x"),
                                         ("datetime", "x"), ("datetime", "NaT"), ("number", "")])
def test_dtype_conversion_does_not_coerce_bad_values(dtype, value):
    with pytest.raises(ValueError):
        clean_data(pd.DataFrame({"x": [value], "target": [0]}),
                   ProcessingStep("cleaning", "convert_dtype", ["x"], {"dtype": dtype}), target="target", id_columns=[])


@pytest.mark.parametrize("keep,indices", [("first", [4, 15]), ("last", [9, 15])])
def test_duplicates_preserve_identity_and_reject_conflicting_labels(keep, indices):
    data = pd.DataFrame({"id": [1, 2, 3], "x": [4, 4, 5], "target": [0, 0, 1]}, index=[4, 9, 15])
    step = ProcessingStep("cleaning", "drop_duplicates", ["x"], {"keep": keep})
    result = clean_data(data, step, target="target", id_columns=["id"])
    assert list(result.data.frame.index) == indices
    assert result.metrics["removed_rows"] == 1
    assert result.data.changes.query("action == 'removed_row'").row_id.iloc[0] in {4, 9}
    data.loc[9, "target"] = 1
    with pytest.raises(ValueError, match="conflicting"):
        clean_data(data, step, target="target", id_columns=["id"])


@pytest.mark.parametrize("method", ["iqr", "zscore"])
@pytest.mark.parametrize("action", ["clip", "drop_rows"])
def test_learned_outlier_actions_and_no_test_drop(method, action):
    data = pd.DataFrame({"x": [0., 0, 0, 0, 10], "target": [0, 1, 0, 1, 1]}, index=[2, 5, 9, 17, 31])
    p = {"method": method, "action": action} | ({"threshold": 1} if method == "zscore" else {})
    step = ProcessingStep("cleaning", "handle_outliers", ["x"], p)
    fit = clean_data(data, step, target="target", id_columns=[], fit=True)
    bound = 0 if method == "iqr" else 6
    if action == "clip":
        assert fit.data.frame.loc[31, "x"] == bound
        test = pd.DataFrame({"x": [1000.], "target": [0]}, index=[99])
        result = clean_data(test, step, target="target", id_columns=[], transformer=fit.data.transformer)
        assert result.data.frame.loc[99, "x"] == bound
    else:
        assert list(fit.data.frame.index) == [2, 5, 9, 17]
        with pytest.raises(ValueError, match="training"):
            clean_data(data, step, target="target", id_columns=[], transformer=fit.data.transformer)


def test_target_id_protection_all_missing_and_bad_parameters():
    data = pd.DataFrame({"id": [1, 2], "x": [None, None], "target": [0, 1]})
    for c in ("id", "target"):
        with pytest.raises(ValueError, match="protected"):
            clean_data(data, ProcessingStep("cleaning", "fill_missing", [c], {"strategy": "constant", "value": 2}), target="target", id_columns=["id"])
    with pytest.raises(ValueError, match="all-missing"):
        clean_data(data, ProcessingStep("cleaning", "fill_missing", ["x"], {"strategy": "most_frequent"}), target="target", id_columns=["id"], fit=True)
    with pytest.raises(ValueError, match="dict"):
        clean_data(data, ProcessingStep("cleaning", "fill_missing", ["x"], None), target="target", id_columns=["id"])
