import numpy as np
import pandas as pd
from pandas import DataFrame
from pandas.api.types import is_datetime64_any_dtype

from . import _validation as v
from .types import DSResult, DSWarning, FigureData


def _labels(series: pd.Series) -> pd.Series:
    labels = series.astype("string")
    missing_label = "<missing>"
    while missing_label in set(labels.dropna()):
        missing_label += " (missing)"
    return labels.fillna(missing_label)


def create_figure(data: DataFrame, *, chart_type: str, columns: list[str],
                  group_by: list[str], parameters: dict[str, object]) -> DSResult[FigureData]:
    import plotly.express as px
    import plotly.graph_objects as go

    v.frame(data)
    if not isinstance(parameters, dict):
        raise ValueError("parameters must be a dict")
    v.columns(data, columns)
    v.columns(data, group_by, minimum=0, maximum=1)
    color = group_by[0] if group_by else None
    sampling = {"method": "none", "source_rows": len(data), "used_rows": len(data), "seed": None}
    aggregation = {"method": "none"}
    warnings = []
    selected = list(dict.fromkeys(columns + group_by))
    used = data[selected].copy()
    if chart_type in ("histogram", "box", "violin"):
        v.columns(data, columns, maximum=1, numeric=True)
        if chart_type == "histogram":
            p = v.parameters(parameters, {"bins": 30, "normalization": "count"})
            v.integer(p["bins"], "bins", 1, 200)
            v.choice(p["normalization"], ("count", "percent"), "normalization")
        else:
            p = v.parameters(parameters, {"points": "outliers"})
            v.choice(p["points"], ("none", "outliers"), "points")
        used = used.dropna(subset=columns)
    elif chart_type in ("scatter", "scatter_matrix"):
        maximum = 2 if chart_type == "scatter" else 10
        v.columns(data, columns, minimum=2, maximum=maximum, numeric=True)
        limit = 5000 if chart_type == "scatter" else 2000
        p = v.parameters(parameters, {"max_points": limit, "seed": 42})
        v.integer(p["max_points"], "max_points", 1, limit)
        v.integer(p["seed"], "seed", 0)
        used = used.dropna(subset=columns)
    elif chart_type == "bar":
        p = v.parameters(parameters, {"aggregation": "count", "top_k": 20, "include_other": True})
        v.choice(p["aggregation"], ("count", "sum", "mean"), "aggregation")
        expected = 1 if p["aggregation"] == "count" else 2
        v.columns(data, columns, minimum=expected, maximum=expected)
        if expected == 2:
            v.columns(data, [columns[1]], numeric=True)
            used = used.dropna(subset=[columns[1]])
        v.integer(p["top_k"], "top_k", 1, 100)
        v.boolean(p["include_other"], "include_other")
    elif chart_type == "line":
        p = v.parameters(parameters, {"aggregation": "none", "time_unit": None})
        v.columns(data, columns, minimum=2, maximum=2)
        v.columns(data, [columns[1]], numeric=True)
        v.choice(p["aggregation"], ("none", "sum", "mean"), "aggregation")
        v.choice(p["time_unit"], (None, "day", "week", "month"), "time_unit")
        if p["time_unit"] is not None:
            if not is_datetime64_any_dtype(data[columns[0]]) or p["aggregation"] == "none":
                raise ValueError("time_unit requires datetime x and sum/mean aggregation")
        used = used.dropna(subset=columns)
    elif chart_type == "heatmap":
        if group_by:
            raise ValueError("heatmap does not accept group_by")
        kind = parameters.get("kind")
        v.choice(kind, ("correlation", "missing"), "kind")
        if kind == "correlation":
            p = v.parameters(parameters, {"method": "pearson"}, ("kind",))
            v.choice(p["method"], ("pearson", "spearman"), "method")
            v.columns(data, columns, minimum=2, maximum=30, numeric=True)
        else:
            p = v.parameters(parameters, {"max_rows": 1000, "seed": 42}, ("kind",))
            v.columns(data, columns, maximum=30)
            v.integer(p["max_rows"], "max_rows", 1, 1000)
            v.integer(p["seed"], "seed", 0)
    else:
        raise NotImplementedError(chart_type)

    sampling["eligible_rows"] = len(used)
    sampling["omitted_missing_rows"] = len(data) - len(used)
    if chart_type in ("scatter", "scatter_matrix") or (chart_type == "heatmap" and p["kind"] == "missing"):
        limit = p.get("max_points", p.get("max_rows"))
        if len(used) > limit:
            used = used.sample(n=limit, random_state=p["seed"])
            sampling.update(method="random", seed=p["seed"])
    used_rows = len(used)
    omitted = sampling["omitted_missing_rows"]
    if omitted:
        warnings.append(DSWarning("OMITTED_MISSING", f"Không vẽ {omitted} dòng thiếu giá trị", columns))
    sampling["used_rows"] = used_rows
    if color:
        source_group = color
        color = "__group"
        while color in used:
            color += "_"
        used[color] = _labels(used[source_group])
    grouping = [color] if color else []
    labels = {color: group_by[0]} if color else {}
    if chart_type == "histogram":
        figure = go.Figure()
        values = used[columns[0]].to_numpy(dtype=float)
        edges = np.histogram_bin_edges(values, bins=p["bins"])
        groups = used.groupby(color, dropna=False, observed=True) if color else [(columns[0], used)]
        for name, group in groups:
            counts, _ = np.histogram(group[columns[0]], bins=edges)
            heights = counts * 100 / len(group) if p["normalization"] == "percent" and len(group) else counts
            figure.add_bar(x=(edges[1:] + edges[:-1]) / 2, y=heights, width=np.diff(edges), name=str(name))
        figure.update_layout(xaxis_title=columns[0], yaxis_title=p["normalization"])
        aggregation = {"method": "histogram", "bins": p["bins"], "bin_edges": edges.tolist(),
                       "normalization": p["normalization"], "normalization_scope": "per_group"}
    elif chart_type == "box":
        figure = px.box(used, y=columns[0], color=color, points=False if p["points"] == "none" else "outliers", labels=labels)
    elif chart_type == "violin":
        figure = px.violin(used, y=columns[0], color=color, points=False if p["points"] == "none" else "outliers", labels=labels)
    elif chart_type == "scatter":
        figure = px.scatter(used, x=columns[0], y=columns[1], color=color, labels=labels)
    elif chart_type == "scatter_matrix":
        figure = px.scatter_matrix(used, dimensions=columns, color=color, labels=labels)
    elif chart_type == "bar":
        category = columns[0]
        used[category] = _labels(used[category])
        method = p["aggregation"]
        ranking = used.groupby(category, observed=True).size() if method == "count" else used.groupby(category, observed=True)[columns[1]].agg(method)
        top = ranking.sort_values(ascending=False, kind="stable").head(p["top_k"]).index
        outside = ~used[category].isin(top)
        other_label = "Other"
        while other_label in set(used[category]):
            other_label += " (aggregated)"
        if p["include_other"]:
            used.loc[outside, category] = other_label
        else:
            used = used.loc[~outside]
        keys = [category] + grouping
        aggregate_column = "value"
        while aggregate_column in keys:
            aggregate_column += "_"
        if method == "count":
            table = used.groupby(keys, dropna=False, observed=True).size().reset_index(name=aggregate_column)
        else:
            table = used.groupby(keys, dropna=False, observed=True)[columns[1]].agg(method).reset_index(name=aggregate_column)
        figure = px.bar(table, x=category, y=aggregate_column, color=color,
                        labels=labels | {aggregate_column: method if method == "count" else f"{method}({columns[1]})"})
        aggregation = {"method": method, "top_k": p["top_k"], "include_other": p["include_other"],
                       "other_label": other_label, "other_source_rows": int(outside.sum()),
                       "excluded_rows": int(outside.sum()) if not p["include_other"] else 0,
                       "output_rows": len(table)}
        used_rows = len(used)
        sampling["used_rows"] = used_rows
    elif chart_type == "line":
        x, y = columns
        if p["time_unit"] is not None:
            period = {"day": "D", "week": "W", "month": "M"}[p["time_unit"]]
            used[x] = used[x].dt.to_period(period).dt.start_time
        if p["aggregation"] != "none":
            keys = [x] + grouping
            used = used.groupby(keys, dropna=False, observed=True)[y].agg(p["aggregation"]).reset_index()
        used = used.sort_values(x, kind="stable")
        figure = px.line(used, x=x, y=y, color=color, labels=labels)
        aggregation = {"method": p["aggregation"], "time_unit": p["time_unit"], "output_rows": len(used)}
    elif p["kind"] == "correlation":
        correlations = used[columns].corr(method=p["method"])
        figure = go.Figure(go.Heatmap(z=correlations.to_numpy(), x=columns, y=columns, zmin=-1, zmax=1))
        aggregation = {"method": "correlation", "correlation_method": p["method"],
                       "pairwise_counts": used[columns].notna().astype(int).T.dot(used[columns].notna().astype(int)).to_dict()}
        if correlations.isna().any().any():
            warnings.append(DSWarning("UNDEFINED_CORRELATION", "Có cột hằng hoặc thiếu mẫu để tính tương quan", columns))
    else:
        figure = go.Figure(go.Heatmap(z=used[columns].isna().astype(int).to_numpy(),
                                     x=columns, y=used.index.tolist(), zmin=0, zmax=1))
        figure.update_layout(xaxis_title="column", yaxis_title="row_id")
    figure.update_layout(title=f"{chart_type}: {', '.join(columns)}")
    if color:
        figure.update_layout(legend_title_text=group_by[0])
    summary = f"{chart_type}: sử dụng {used_rows}/{len(data)} dòng; tổng hợp {aggregation['method']}"
    return DSResult(FigureData(figure, summary, len(data), used_rows, sampling, aggregation),
                    {"source_rows": len(data), "used_rows": used_rows, "trace_count": len(figure.data)}, warnings)
