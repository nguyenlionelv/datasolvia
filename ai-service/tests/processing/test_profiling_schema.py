import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ai_service.processing.profiling import profile_data
from ai_service.processing.schema import recommend_schema


def test_profile_counts_and_class_ratios():
    data = pd.DataFrame({"x": [1, 1, None, 1], "target": [0, 0, 1, 0]}, index=[8, 2, 15, 30])
    original = data.copy(deep=True)
    result = profile_data(data, target="target")
    assert result.metrics == {"row_count": 4, "column_count": 2, "duplicate_rows": 2}
    x = result.data.columns.set_index("column").loc["x"]
    assert x["missing_count"] == 1
    assert x["missing_ratio"] == 0.25
    assert x["unique_count"] == 1
    assert result.data.class_distribution.set_index("value").loc[0, "ratio"] == 0.75
    assert_frame_equal(data, original)


def test_schema_evidence_and_protection_of_leading_zero():
    data = pd.DataFrame({"numeric": ["1", "2"], "id": ["01", "02"],
                         "date": ["2024-01-01", "2024-02-01"], "missing": [None, None]})
    result = recommend_schema(data)
    table = result.data.set_index("column")
    assert table.loc["numeric", "suggested_dtype"] == "integer"
    assert table.loc["id", "suggested_dtype"] == "object"
    assert table.loc["date", "suggested_dtype"] == "datetime"
    assert {w.code for w in result.warnings} == {"LEADING_ZERO", "ALL_MISSING"}


def test_empty_and_invalid_identity():
    result = profile_data(pd.DataFrame({"x": pd.Series(dtype=float)}))
    assert result.metrics["row_count"] == 0
    assert result.data.columns.iloc[0]["missing_ratio"] is None
    with pytest.raises(ValueError, match="index"):
        profile_data(pd.DataFrame({"x": [1, 2]}, index=[1, 1]))
