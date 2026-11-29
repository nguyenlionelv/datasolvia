import numpy as np
import pandas as pd
from pandas import DataFrame
from pandas.api.types import is_numeric_dtype

from . import _validation as v
from ._transforms import changed_cells
from .types import DSResult, DSWarning


def validate_data(data: DataFrame, *, target: str, id_columns: list[str],
                  rules: dict[str, object]) -> DSResult[DataFrame]:
    if not isinstance(data, DataFrame):
        raise ValueError("data must be a DataFrame")
    if not isinstance(target, str) or not target or not isinstance(id_columns, list):
        raise ValueError("target and id_columns must be column names")
    if any(not isinstance(c, str) for c in id_columns) or len(set(id_columns)) != len(id_columns):
        raise ValueError("id_columns must contain unique strings")
    p = v.parameters(rules, {"max_missing_ratio": 0.0, "allow_duplicates": False,
                             "require_numeric_features": False, "expected_columns": None,
                             "expected_dtypes": None})
    v.number(p["max_missing_ratio"], "max_missing_ratio", low=0, high=1, inclusive=True)
    v.boolean(p["allow_duplicates"], "allow_duplicates")
    v.boolean(p["require_numeric_features"], "require_numeric_features")
    expected_columns = p["expected_columns"]
    if expected_columns is not None and (not isinstance(expected_columns, list)
            or any(not isinstance(c, str) for c in expected_columns)
            or len(set(expected_columns)) != len(expected_columns)):
        raise ValueError("expected_columns must be unique column names")
    expected_dtypes = p["expected_dtypes"]
    if expected_dtypes is not None and (not isinstance(expected_dtypes, dict) or
            any(not isinstance(c, str) or not isinstance(dtype, str) for c, dtype in expected_dtypes.items())):
        raise ValueError("expected_dtypes must map columns to dtype strings")
    records = []

    def check(rule: str, passed: bool, severity: str, observed: object, expected: object) -> None:
        records.append({"rule": rule, "passed": bool(passed), "severity": severity,
                        "observed": observed, "expected": expected})

    check("nonempty", len(data) > 0 and len(data.columns) > 0, "error", list(data.shape), "rows/columns > 0")
    check("row_identity", data.index.is_unique and not data.index.hasnans,
          "error", {"unique": data.index.is_unique, "missing": bool(data.index.hasnans)}, "unique nonmissing index")
    valid_columns = data.columns.is_unique and all(isinstance(c, str) for c in data.columns)
    check("column_names", valid_columns, "error", list(data.columns), "unique string columns")
    if valid_columns:
        check("target_present", target in data, "error", target in data, True)
        if target in data:
            missing = int(data[target].isna().sum())
            check("target_missing", missing == 0, "error", missing, 0)
            classes = int(data[target].nunique())
            check("target_binary", classes == 2, "error", classes, 2)
        ids_present = all(c in data for c in id_columns) and target not in id_columns
        check("id_columns", ids_present, "error", list(id_columns), "existing IDs, excluding target")
        if ids_present and id_columns:
            missing = int(data[id_columns].isna().any(axis=1).sum())
            duplicates = int(data.duplicated(subset=id_columns).sum())
            check("id_missing", missing == 0, "error", missing, 0)
            check("id_unique", duplicates == 0, "error", duplicates, "unique composite ID")
        features = [c for c in data if c not in {target, *id_columns}]
        ratios = {c: float(data[c].isna().mean()) if len(data) else None for c in features}
        check("feature_missing", bool(len(data)) and all(r <= p["max_missing_ratio"] for r in ratios.values()),
              "warning", ratios, p["max_missing_ratio"])
        numeric = [c for c in features if is_numeric_dtype(data[c])]
        infinite = int(np.isinf(data[numeric].to_numpy(dtype=float, na_value=np.nan)).sum()) if numeric else 0
        check("finite_features", infinite == 0, "warning", infinite, 0)
        duplicates = int(data.duplicated().sum())
        check("duplicate_rows", p["allow_duplicates"] or duplicates == 0, "warning", duplicates,
              "allowed" if p["allow_duplicates"] else 0)
        if p["require_numeric_features"]:
            nonnumeric = [c for c in features if not is_numeric_dtype(data[c])]
            check("numeric_features", not nonnumeric, "warning", nonnumeric, [])
        if expected_columns is not None:
            check("expected_columns", list(data.columns) == expected_columns, "error", list(data.columns), expected_columns)
        if expected_dtypes is not None:
            observed = {c: str(data[c].dtype) if c in data else None for c in expected_dtypes}
            check("expected_dtypes", observed == expected_dtypes, "error", observed, expected_dtypes)
    table = DataFrame(records, columns=["rule", "passed", "severity", "observed", "expected"])
    failures = table.loc[~table["passed"]]
    warnings = [DSWarning("QUALITY_" + row["rule"].upper(), f"Chưa đạt quy tắc {row['rule']}", [])
                for row in failures.to_dict("records")]
    return DSResult(table, {"row_count": len(data), "column_count": len(data.columns),
                            "failed_rules": len(failures),
                            "failed_errors": int(failures["severity"].eq("error").sum()),
                            "check_status": "checks_passed" if failures.empty else "needs_attention"}, warnings)


def _distribution(series: pd.Series) -> dict[str, object]:
    if is_numeric_dtype(series):
        values = pd.to_numeric(series, errors="raise").replace([np.inf, -np.inf], np.nan).dropna()
        return {"count": int(values.count()), "nonfinite_count": int(np.isinf(series.to_numpy(dtype=float, na_value=np.nan)).sum()),
                "missing_count": int(series.isna().sum()), "mean": float(values.mean()) if len(values) else None,
                "std": float(values.std()) if len(values) > 1 else None,
                "min": float(values.min()) if len(values) else None,
                "median": float(values.median()) if len(values) else None,
                "max": float(values.max()) if len(values) else None}
    return {"counts": v.distribution(series).to_dict("records")}


def compare_data(before: DataFrame, after: DataFrame, *, target: str | None = None) -> DSResult[DataFrame]:
    v.frame(before)
    v.frame(after)
    if target is not None and (not isinstance(target, str) or target not in before):
        raise ValueError("target must exist in before data")
    removed_rows = before.index.difference(after.index, sort=False)
    added_rows = after.index.difference(before.index, sort=False)
    removed_columns = before.columns.difference(after.columns, sort=False)
    added_columns = after.columns.difference(before.columns, sort=False)
    common_rows = before.index.intersection(after.index, sort=False)
    rows = [{"scope": "shape", "column": None, "before": tuple(before.shape), "after": tuple(after.shape)},
            {"scope": "removed_rows", "column": None, "before": removed_rows.tolist(), "after": []},
            {"scope": "added_rows", "column": None, "before": [], "after": added_rows.tolist()}]
    target_changes = None
    for c in before.columns.union(after.columns, sort=False):
        first = before[c] if c in before else None
        second = after[c] if c in after else None
        rows.extend([
            {"scope": "dtype", "column": c, "before": str(first.dtype) if first is not None else None,
             "after": str(second.dtype) if second is not None else None},
            {"scope": "missing", "column": c, "before": int(first.isna().sum()) if first is not None else None,
             "after": int(second.isna().sum()) if second is not None else None},
            {"scope": "distribution", "column": c, "before": _distribution(first) if first is not None else None,
             "after": _distribution(second) if second is not None else None},
        ])
        if first is not None and second is not None:
            count = changed_cells(first.loc[common_rows], second.loc[common_rows])
            rows.append({"scope": "changed_cells", "column": c, "before": 0, "after": count})
            if c == target:
                target_changes = count
    warnings = []
    if len(removed_rows) or len(removed_columns):
        warnings.append(DSWarning("INFORMATION_REMOVED", "Có dòng/cột đã bị loại; đối chiếu recipe", list(removed_columns)))
    if target is not None and (target not in after or target_changes):
        warnings.append(DSWarning("TARGET_CHANGED", "Target bị loại hoặc thay đổi trên cùng mã dòng", [target]))
    return DSResult(DataFrame(rows), {"before_rows": len(before), "after_rows": len(after),
                                      "removed_rows": len(removed_rows), "added_rows": len(added_rows),
                                      "removed_columns": len(removed_columns), "added_columns": len(added_columns),
                                      "target_changed_cells": target_changes}, warnings)
