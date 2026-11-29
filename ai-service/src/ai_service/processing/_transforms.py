from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pandas import DataFrame

from . import _validation as v
from .types import DSResult, DSWarning, ProcessingStep, TransformData


def changes(before: DataFrame, after: DataFrame) -> DataFrame:
    records = []
    common = before.index.intersection(after.index, sort=False)
    for c in before.columns.union(after.columns, sort=False):
        records.append({"column": c, "before_dtype": str(before[c].dtype) if c in before else None,
                        "after_dtype": str(after[c].dtype) if c in after else None,
                        "before_missing": int(before[c].isna().sum()) if c in before else None,
                        "after_missing": int(after[c].isna().sum()) if c in after else None,
                        "changed_cells": changed_cells(before.loc[common, c], after.loc[common, c])
                        if c in before and c in after else None})
    for row_id in before.index.difference(after.index, sort=False):
        records.append({"column": None, "row_id": row_id, "action": "removed_row"})
    return DataFrame(records)


def changed_cells(before: pd.Series, after: pd.Series) -> int:
    both_present = before.notna() & after.notna()
    same = before.loc[both_present].astype(object).eq(after.loc[both_present].astype(object))
    missing_changed = before.isna().ne(after.isna())
    return int((~same).sum() + missing_changed.sum())


@dataclass(frozen=True)
class StepTransformer:
    step: ProcessingStep
    target: str
    id_columns: list[str]
    learned: dict[str, object]
    estimator: object = None
    output_names: tuple[str, ...] = ()

    def transform(self, data: DataFrame) -> DataFrame:
        from .cleaning import clean_data
        from .features import engineer_features

        function = clean_data if self.step.kind == "cleaning" else engineer_features
        return function(data, self.step, target=self.target, id_columns=self.id_columns,
                        transformer=self).data.frame


def check_step(data: DataFrame, step: ProcessingStep, target: str, ids: list[str],
               kind: str, fit: bool, transformer: object) -> None:
    if not isinstance(step, ProcessingStep) or step.kind != kind:
        raise ValueError("step.kind does not match function")
    if not isinstance(step.parameters, dict):
        raise ValueError("step.parameters must be a dict")
    if kind == "cleaning" and step.operation == "drop_duplicates":
        v.protected(data, target, ids)
        v.columns(data, step.columns)
    else:
        v.feature_columns(data, step.columns, target, ids)
    v.boolean(fit, "fit")
    if fit and transformer is not None:
        raise ValueError("fit cannot receive a fitted transformer")
    if transformer is not None:
        if (not isinstance(transformer, StepTransformer) or transformer.step != step
                or transformer.target != target or transformer.id_columns != ids):
            raise ValueError("transformer does not match step/target/IDs")


def require_fitted(fit: bool, transformer: StepTransformer | None) -> None:
    if not fit and transformer is None:
        raise ValueError("operation requires fit=True on train or a fitted transformer")


def result(before: DataFrame, after: DataFrame, step: ProcessingStep,
           transformer: StepTransformer | None, learned: dict[str, object],
           warnings: list[DSWarning] | None = None) -> DSResult[TransformData]:
    table = changes(before, after)
    common = before.columns.intersection(after.columns)
    common_rows = before.index.intersection(after.index, sort=False)
    changed = sum(changed_cells(before.loc[common_rows, c], after.loc[common_rows, c]) for c in common)
    filled = sum(int((before.loc[common_rows, c].isna() & after.loc[common_rows, c].notna()).sum()) for c in common)
    metrics = {"input_rows": len(before), "output_rows": len(after),
               "removed_rows": len(before.index.difference(after.index)),
               "changed_cells": changed, "filled_cells": filled,
               "added_columns": len(after.columns.difference(before.columns)),
               "removed_columns": len(before.columns.difference(after.columns))}
    return DSResult(TransformData(after, transformer, [deepcopy(step)], deepcopy(learned), table),
                    metrics, warnings or [])


def replace_columns(data: DataFrame, replacements: dict[str, DataFrame]) -> DataFrame:
    output = []
    all_names = []
    for c in data:
        part = replacements.get(c, data[[c]])
        all_names.extend(part.columns)
        output.append(part)
    if len(set(all_names)) != len(all_names):
        raise ValueError("generated feature name collides with an existing column")
    return pd.concat(output, axis=1).copy()


def scalar(value: object) -> bool:
    return isinstance(value, (str, int, float, bool)) and not pd.isna(value) and (
        not isinstance(value, float) or np.isfinite(value))
