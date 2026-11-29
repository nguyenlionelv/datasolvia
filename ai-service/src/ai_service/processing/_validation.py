from __future__ import annotations

import math
from numbers import Real

import numpy as np
import pandas as pd
from pandas import DataFrame
from pandas.api.types import is_bool_dtype, is_numeric_dtype


def frame(data: DataFrame, *, identity: bool = True) -> None:
    if not isinstance(data, DataFrame):
        raise ValueError("data must be a DataFrame")
    if not data.columns.is_unique or not all(isinstance(c, str) for c in data.columns):
        raise ValueError("column names must be unique strings")
    if identity and (not data.index.is_unique or data.index.hasnans):
        raise ValueError("index must contain unique, nonmissing row IDs")


def columns(data: DataFrame, selected: list[str], *, minimum: int = 1,
            maximum: int | None = None, numeric: bool = False) -> None:
    if (not isinstance(selected, list) or not all(isinstance(c, str) for c in selected)
            or len(selected) < minimum or len(set(selected)) != len(selected)
            or (maximum is not None and len(selected) > maximum)
            or any(c not in data for c in selected)):
        raise ValueError("invalid, duplicate or missing columns")
    if numeric:
        if any(not is_numeric_dtype(data[c]) or is_bool_dtype(data[c]) for c in selected):
            raise ValueError("selected columns must be numeric")
        values = data[selected].to_numpy(dtype=float, na_value=np.nan)
        if np.isinf(values).any():
            raise ValueError("numeric values must be finite or missing")


def parameters(values: dict[str, object], defaults: dict[str, object],
               required: tuple[str, ...] = ()) -> dict[str, object]:
    if not isinstance(values, dict) or set(values) - set(defaults) - set(required):
        raise ValueError("unknown parameters")
    if set(required) - set(values):
        raise ValueError("missing required parameters")
    return defaults | values


def choice(value: object, allowed: tuple, name: str) -> None:
    if value not in allowed:
        raise ValueError(f"invalid {name}: {value}")


def number(value: object, name: str, *, low: float = -math.inf,
           high: float = math.inf, inclusive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if not (low <= value <= high if inclusive else low < value < high):
        raise ValueError(f"{name} out of range")
    return float(value)


def integer(value: object, name: str, low: int, high: int = 2**32 - 1) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"invalid {name}")
    return value


def boolean(value: object, name: str) -> None:
    if type(value) is not bool:
        raise ValueError(f"{name} must be boolean")


def protected(data: DataFrame, target: str, ids: list[str]) -> None:
    frame(data)
    columns(data, [target])
    columns(data, ids, minimum=0)
    if target in ids:
        raise ValueError("target cannot be an ID column")


def feature_columns(data: DataFrame, selected: list[str], target: str,
                    ids: list[str]) -> None:
    protected(data, target, ids)
    columns(data, selected)
    if set(selected) & {target, *ids}:
        raise ValueError("target and IDs are protected")


def distribution(series: pd.Series) -> DataFrame:
    counts = series.value_counts(dropna=False, sort=False)
    return DataFrame({"value": counts.index, "count": counts.to_numpy(),
                      "ratio": counts.to_numpy() / len(series) if len(series) else []})
