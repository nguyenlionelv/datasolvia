from pandas import DataFrame

from . import _validation as v
from .types import DSResult, DSWarning, ProfileData


def profile_data(data: DataFrame, *, target: str | None = None) -> DSResult[ProfileData]:
    v.frame(data)
    if target is not None:
        v.columns(data, [target])
    rows = len(data)
    table = DataFrame([
        {"column": c, "dtype": str(data[c].dtype), "missing_count": int(data[c].isna().sum()),
         "missing_ratio": float(data[c].isna().mean()) if rows else None,
         "unique_count": int(data[c].nunique())}
        for c in data
    ], columns=["column", "dtype", "missing_count", "missing_ratio", "unique_count"])
    warnings = []
    if rows == 0:
        warnings.append(DSWarning("EMPTY_DATA", "Dữ liệu không có dòng", list(data.columns)))
    if target is not None and data[target].isna().any():
        warnings.append(DSWarning("MISSING_TARGET", "Target có nhãn thiếu", [target]))
    result = ProfileData(table, {c: v.distribution(data[c]) for c in data},
                         v.distribution(data[target]) if target is not None else None)
    return DSResult(result, {"row_count": rows, "column_count": len(data.columns),
                             "duplicate_rows": int(data.duplicated().sum())}, warnings)
