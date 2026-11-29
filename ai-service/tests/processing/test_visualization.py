import numpy as np
import pandas as pd
import pytest

from ai_service.processing.visualization import create_figure


def figure(data, kind, columns, parameters=None, groups=None):
    return create_figure(data, chart_type=kind, columns=columns, group_by=groups or [], parameters=parameters or {}).data


@pytest.mark.parametrize("normalization,expected", [("count", [2, 2]), ("percent", [50, 50])])
def test_histogram_aggregated_values(normalization, expected):
    result = figure(pd.DataFrame({"x": [0, 1, 2, 3]}), "histogram", ["x"], {"bins": 2, "normalization": normalization})
    assert list(result.figure.data[0].y) == expected
    assert result.aggregation["bin_edges"] == [0, 1.5, 3]
    assert result.sampling["method"] == "none"


def test_histogram_percent_normalized_per_group():
    result = figure(pd.DataFrame({"x": [0, 1, 2, 3], "g": ["a", "a", "b", "b"]}), "histogram", ["x"], {"bins": 2, "normalization": "percent"}, ["g"])
    assert list(result.figure.data[0].y) == [100, 0]
    assert list(result.figure.data[1].y) == [0, 100]
    assert result.aggregation["normalization_scope"] == "per_group"
    assert result.figure.layout.legend.title.text == "g"


@pytest.mark.parametrize("kind", ["box", "violin"])
@pytest.mark.parametrize("points", ["none", "outliers"])
def test_distribution_plots_keep_values(kind, points):
    result = figure(pd.DataFrame({"x": [1, 2, 3, None]}), kind, ["x"], {"points": points})
    assert list(result.figure.data[0].y) == [1, 2, 3]
    assert result.used_rows == 3


@pytest.mark.parametrize("kind", ["scatter", "scatter_matrix"])
def test_point_sampling_is_reproducible(kind):
    data = pd.DataFrame({"x": range(10), "y": range(10, 20)}, index=range(20, 30))
    first = figure(data, kind, ["x", "y"], {"max_points": 3, "seed": 9})
    second = figure(data, kind, ["x", "y"], {"max_points": 3, "seed": 9})
    assert first.figure.to_json() == second.figure.to_json()
    assert first.used_rows == 3
    assert first.sampling["seed"] == 9
    if kind == "scatter":
        assert all(y - x == 10 for x, y in zip(first.figure.data[0].x, first.figure.data[0].y))


@pytest.mark.parametrize("aggregation,other", [("mean", 40 / 3), ("sum", 40), ("count", 3)])
def test_bar_other_uses_raw_rows(aggregation, other):
    data = pd.DataFrame({"c": ["a", "a", "b", "c", "c", "c"], "v": [0, 10, 30, 100, 100, 100]})
    result = figure(data, "bar", ["c"] if aggregation == "count" else ["c", "v"], {"aggregation": aggregation, "top_k": 1})
    values = dict(zip(result.figure.data[0].x, result.figure.data[0].y))
    assert values["Other"] == pytest.approx(other)
    assert result.aggregation["other_source_rows"] == 3
    assert result.sampling["method"] == "none"
    excluded = figure(data, "bar", ["c"], {"include_other": False, "top_k": 1})
    assert excluded.used_rows == 3


@pytest.mark.parametrize("aggregation,expected", [("none", [2, 4, 6]), ("sum", [6, 6]), ("mean", [3, 6])])
def test_line_sort_and_aggregate(aggregation, expected):
    data = pd.DataFrame({"x": [2, 1, 1], "y": [6, 2, 4]})
    result = figure(data, "line", ["x", "y"], {"aggregation": aggregation})
    assert list(result.figure.data[0].y) == expected


@pytest.mark.parametrize("unit", ["day", "week", "month"])
def test_line_time_units(unit):
    data = pd.DataFrame({"date": pd.to_datetime(["2024-01-01 01:00", "2024-01-01 02:00"]), "y": [2, 4]})
    result = figure(data, "line", ["date", "y"], {"aggregation": "mean", "time_unit": unit})
    assert list(result.figure.data[0].y) == [3]


@pytest.mark.parametrize("method", ["pearson", "spearman"])
def test_heatmap_correlation_and_missing(method):
    data = pd.DataFrame({"x": [1, 2, 3], "y": [2, 4, 6]}, index=[3, 6, 9])
    result = figure(data, "heatmap", ["x", "y"], {"kind": "correlation", "method": method})
    np.testing.assert_allclose(result.figure.data[0].z, [[1, 1], [1, 1]])
    data.loc[6, "x"] = np.nan
    result = figure(data, "heatmap", ["x", "y"], {"kind": "missing", "max_rows": 2, "seed": 0})
    assert result.used_rows == 2
    for row_id, values in zip(result.figure.data[0].y, result.figure.data[0].z):
        assert list(values) == [int(pd.isna(data.loc[row_id, "x"])), 0]


def test_visualization_rejects_wrong_branch_parameters():
    with pytest.raises(ValueError):
        figure(pd.DataFrame({"x": [1, 2]}), "heatmap", ["x"], {"kind": "missing", "method": "pearson"})


def test_missing_label_collision_and_group_overlaps_numeric_column():
    result = figure(pd.DataFrame({"c": ["<missing>", None, "a"]}), "bar", ["c"])
    assert sorted(result.figure.data[0].y) == [1, 1, 1]
    result = figure(pd.DataFrame({"x": [1, 2, 2]}), "histogram", ["x"], {"bins": 2}, ["x"])
    assert [sum(trace.y) for trace in result.figure.data] == [1, 2]
    result = figure(pd.DataFrame({"x": [2, 1, 1], "y": [3, 4, 5]}), "line", ["x", "y"], {"aggregation": "sum"}, ["x"])
    assert sorted(y for trace in result.figure.data for y in trace.y) == [3, 9]


@pytest.mark.parametrize("aggregation,expected", [("count", {"a": 2, "b": 1}),
                                                  ("sum", {"a": 11, "b": 4}),
                                                  ("mean", {"a": 5.5, "b": 4})])
def test_bar_category_named_value_does_not_collide_with_aggregate(aggregation, expected):
    data = pd.DataFrame({"value": ["a", "b", "a"], "amount": [2, 4, 9]})
    columns = ["value"] if aggregation == "count" else ["value", "amount"]
    result = figure(data, "bar", columns, {"aggregation": aggregation})
    assert dict(zip(result.figure.data[0].x, result.figure.data[0].y)) == expected
    grouped = figure(data, "bar", columns, {"aggregation": aggregation}, ["value"])
    assert {trace.name: sum(trace.y) for trace in grouped.figure.data} == expected
    assert grouped.figure.layout.legend.title.text == "value"
    assert all("__group" not in trace.hovertemplate for trace in grouped.figure.data)


def test_scatter_legend_uses_original_group_column_name():
    data = pd.DataFrame({"x": [1, 2], "y": [3, 4], "group": ["a", "b"]})
    result = figure(data, "scatter", ["x", "y"], groups=["group"])
    assert result.figure.layout.legend.title.text == "group"
    assert all("__group" not in trace.hovertemplate for trace in result.figure.data)
