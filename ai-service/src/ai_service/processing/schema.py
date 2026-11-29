import re

import pandas as pd
from pandas import DataFrame
from pandas.api.types import is_numeric_dtype, is_object_dtype, is_string_dtype

from . import _validation as v
from .types import DSResult, DSWarning


def recommend_schema(data: DataFrame) -> DSResult[DataFrame]:
    v.frame(data)
    rows = []
    warnings = []
    for column in data:
        series = data[column].dropna()
        current = str(data[column].dtype)
        suggested = current
        reason = "Giữ kiểu hiện tại"
        if series.empty:
            reason = "Không đủ giá trị để suy luận"
            warnings.append(DSWarning("ALL_MISSING", reason, [column]))
        elif is_object_dtype(series) or is_string_dtype(series):
            text = series.astype(str)
            numeric = pd.to_numeric(series, errors="coerce")
            if text.str.lower().isin(["true", "false"]).all():
                suggested, reason = "boolean", "Mọi giá trị là true/false"
            elif numeric.notna().all():
                if text.str.match(r"^[+-]?0\d").any():
                    warnings.append(DSWarning("LEADING_ZERO", "Chuyển số có thể làm mất số 0 đầu", [column]))
                else:
                    suggested = "integer" if (numeric % 1 == 0).all() else "number"
                    reason = "Mọi giá trị chuyển được thành số"
            elif text.map(lambda x: bool(re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}", x))).all():
                if pd.to_datetime(text, errors="coerce", format="mixed").notna().all():
                    suggested, reason = "datetime", "Mọi giá trị có định dạng ngày ISO hợp lệ"
            elif series.nunique() <= 20 and series.nunique() / len(series) <= 0.5:
                suggested, reason = "category", "Ít giá trị phân biệt và lặp lại"
        elif is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            if pd.api.types.is_float_dtype(series) and (series % 1 == 0).all():
                suggested, reason = "integer", "Mọi giá trị hữu hạn có phần thập phân bằng 0"
        rows.append({"column": column, "current_dtype": current,
                     "suggested_dtype": suggested, "reason": reason})
    return DSResult(DataFrame(rows, columns=["column", "current_dtype", "suggested_dtype", "reason"]),
                    {"column_count": len(data.columns),
                     "recommendation_count": sum(r["current_dtype"] != r["suggested_dtype"] for r in rows)}, warnings)
