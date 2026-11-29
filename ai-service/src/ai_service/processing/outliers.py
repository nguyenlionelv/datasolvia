import numpy as np
import pandas as pd
from pandas import DataFrame
from sklearn.ensemble import IsolationForest

from . import _validation as v
from .types import DSResult, DSWarning


def outlier_bounds(data: DataFrame, columns: list[str], method: str,
                   parameters: dict[str, object]) -> dict[str, dict[str, float | None]]:
    bounds = {}
    for c in columns:
        values = data[c].dropna()
        if values.empty:
            bounds[c] = {"lower": None, "upper": None, "center": None, "scale": None}
        elif method == "iqr":
            q1, q3 = values.quantile([0.25, 0.75])
            span = q3 - q1
            bounds[c] = {"lower": float(q1 - parameters["factor"] * span),
                         "upper": float(q3 + parameters["factor"] * span),
                         "center": float(values.median()), "scale": float(span)}
        else:
            center = float(values.mean())
            scale = float(values.std(ddof=parameters.get("ddof", 0)))
            if not np.isfinite(scale):
                scale = None
            width = parameters["threshold"] * scale if scale is not None else None
            bounds[c] = {"lower": center - width if width is not None else None,
                         "upper": center + width if width is not None else None,
                         "center": center, "scale": scale}
    return bounds


def detect_outliers(data: DataFrame, *, method: str, columns: list[str],
                    parameters: dict[str, object]) -> DSResult[DataFrame]:
    v.frame(data)
    v.columns(data, columns, numeric=True)
    if method == "iqr":
        p = v.parameters(parameters, {"factor": 1.5})
        v.number(p["factor"], "factor", low=0)
    elif method == "zscore":
        p = v.parameters(parameters, {"threshold": 3.0, "ddof": 0})
        v.number(p["threshold"], "threshold", low=0)
        v.integer(p["ddof"], "ddof", 0, 1)
    elif method == "isolation_forest":
        p = v.parameters(parameters, {"contamination": "auto", "n_estimators": 100, "seed": 42})
        if p["contamination"] != "auto":
            v.number(p["contamination"], "contamination", low=0)
            if p["contamination"] > 0.5:
                raise ValueError("contamination must be <= 0.5")
        v.integer(p["n_estimators"], "n_estimators", 1, 500)
        v.integer(p["seed"], "seed", 0)
    else:
        raise NotImplementedError(method)
    rows = []
    warnings = []
    if data[columns].isna().any().any():
        warnings.append(DSWarning("MISSING_OUTLIER_INPUT", "Giá trị thiếu không được chấm điểm", columns))
    if method == "isolation_forest":
        used = data[columns].dropna()
        scores = {}
        flags = {}
        if len(used) >= 2:
            model = IsolationForest(contamination=p["contamination"], n_estimators=p["n_estimators"],
                                    random_state=p["seed"], n_jobs=1).fit(used)
            scores = dict(zip(used.index, model.decision_function(used)))
            flags = dict(zip(used.index, model.predict(used) == -1))
        else:
            warnings.append(DSWarning("INSUFFICIENT_SAMPLES", "Isolation Forest cần ít nhất hai dòng đầy đủ", columns))
        for index in data.index:
            rows.append({"row_id": index, "column": None, "columns": list(columns),
                         "is_outlier": bool(flags[index]) if index in flags else None,
                         "score": float(scores[index]) if index in scores else None, "threshold": 0.0})
    else:
        bounds = outlier_bounds(data, columns, method, p)
        for c in columns:
            b = bounds[c]
            if b["scale"] is None or b["scale"] == 0:
                warnings.append(DSWarning("DEGENERATE_SCALE", "Cột hằng, thiếu mẫu hoặc toàn missing", [c]))
            for index, value in data[c].items():
                valid = pd.notna(value) and b["lower"] is not None
                score = (float((value - b["center"]) / b["scale"])
                         if valid and b["scale"] else None)
                rows.append({"row_id": index, "column": c, "is_outlier":
                             bool(value < b["lower"] or value > b["upper"]) if valid else None,
                             "score": score, "lower": b["lower"], "upper": b["upper"]})
    output = DataFrame(rows, columns=(list(rows[0]) if rows else ["row_id", "column", "is_outlier", "score"]))
    flagged = output.loc[output["is_outlier"].eq(True), "row_id"].nunique()
    return DSResult(output, {"source_rows": len(data), "outlier_rows": int(flagged),
                             "outlier_ratio": flagged / len(data) if len(data) else None,
                             "method": method, **p}, warnings)
