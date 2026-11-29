import math
from typing import Literal

import pandas as pd
from pandas import DataFrame
from pandas.api.types import is_datetime64_any_dtype
from sklearn.model_selection import GroupShuffleSplit, train_test_split

from . import _validation as v
from .types import DSResult, DSWarning, SplitData


def split_data(data: DataFrame, *, target: str,
               strategy: Literal["random", "stratified", "group", "time"],
               test_size: float, seed: int, group_column: str | None = None,
               time_column: str | None = None) -> DSResult[SplitData]:
    v.frame(data)
    v.columns(data, [target])
    v.number(test_size, "test_size", low=0, high=1)
    v.integer(seed, "seed", 0)
    if strategy not in ("random", "stratified", "group", "time"):
        raise NotImplementedError(strategy)
    if len(data) < 2 or data[target].isna().any():
        raise ValueError("split requires at least two rows and nonmissing target")
    if (strategy != "group" and group_column is not None
            or strategy != "time" and time_column is not None):
        raise ValueError("strategy does not accept the supplied group/time column")
    if strategy == "group":
        v.columns(data, [group_column])
        groups = data[group_column]
        if groups.isna().any() or groups.nunique() < 2:
            raise ValueError("group split requires at least two nonmissing groups")
        train_indices, test_indices = next(GroupShuffleSplit(n_splits=1, test_size=test_size,
                                                             random_state=seed).split(data, groups=groups))
        train = data.iloc[train_indices].copy()
        test = data.iloc[test_indices].copy()
    elif strategy == "time":
        v.columns(data, [time_column])
        if not is_datetime64_any_dtype(data[time_column]) or data[time_column].isna().any():
            raise ValueError("time split requires nonmissing datetime values")
        ordered = data.sort_values(time_column, kind="stable")
        count = math.ceil(len(data) * test_size)
        if count >= len(data):
            raise ValueError("test_size leaves no training rows")
        boundary = ordered[time_column].iloc[-count]
        train = ordered.loc[ordered[time_column] < boundary].copy()
        test = ordered.loc[ordered[time_column] >= boundary].copy()
        if train.empty:
            raise ValueError("time split cannot separate equal timestamps")
    else:
        train, test = train_test_split(data, test_size=test_size, random_state=seed,
                                       stratify=data[target] if strategy == "stratified" else None)
        train = train.copy()
        test = test.copy()
    actual_ratio = len(test) / len(data)
    metrics = {"source_rows": len(data), "train_rows": len(train), "test_rows": len(test),
               "test_ratio": actual_ratio, "requested_test_ratio": float(test_size), "overlap_rows": 0}
    warnings = []
    if strategy == "time" and len(test) != math.ceil(len(data) * test_size):
        warnings.append(DSWarning("TIME_BOUNDARY_TIES", "Giữ các timestamp trùng biên cùng test làm thay đổi tỷ lệ dòng", [time_column]))
    if strategy == "group":
        metrics.update(train_groups=int(train[group_column].nunique()),
                       test_groups=int(test[group_column].nunique()))
    for label, partition in (("train", train), ("test", test)):
        metrics[f"{label}_target_classes"] = int(partition[target].nunique())
    return DSResult(SplitData(train, test, strategy, None if strategy == "time" else seed), metrics, warnings)
