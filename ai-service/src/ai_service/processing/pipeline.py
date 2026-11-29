from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from pandas import DataFrame

from . import _validation as v
from ._transforms import changes
from .cleaning import clean_data
from .features import engineer_features
from .types import DSResult, DSWarning, FittedTransformer, ProcessingStep, TransformData


def _removes_rows(step: ProcessingStep) -> bool:
    return step.kind == "cleaning" and (step.operation == "drop_duplicates" or
                                        step.operation == "handle_outliers" and step.parameters.get("action") == "drop_rows")


@dataclass(frozen=True)
class PipelineTransformer:
    steps: tuple[ProcessingStep, ...]
    transformers: tuple[FittedTransformer | None, ...]
    target: str
    id_columns: tuple[str, ...]
    input_columns: tuple[str, ...]
    output_columns: tuple[str, ...]
    input_dtypes: dict[str, str]
    output_dtypes: dict[str, str]
    learned_parameters: dict[str, object]
    seed: int

    def transform(self, data: DataFrame) -> DataFrame:
        return self.apply(data)[0]

    def apply(self, data: DataFrame) -> tuple[DataFrame, list[DSWarning]]:
        v.frame(data)
        if any(_removes_rows(step) for step in self.steps):
            raise ValueError("pipeline contains row-removing steps; transform cannot remove test/new rows")
        if tuple(data.columns) != self.input_columns:
            raise ValueError("input columns/order do not match fitted pipeline")
        v.protected(data, self.target, list(self.id_columns))
        output = data.copy()
        warnings = []
        for step, fitted in zip(self.steps, self.transformers):
            function = clean_data if step.kind == "cleaning" else engineer_features
            computed = function(output, step, target=self.target, id_columns=list(self.id_columns),
                                transformer=fitted)
            output = computed.data.frame
            warnings.extend(computed.warnings)
        if tuple(output.columns) != self.output_columns or not output.index.equals(data.index):
            raise ValueError("pipeline output schema/row identity changed")
        for c in (self.target, *self.id_columns):
            if not output[c].equals(data[c]):
                raise ValueError("pipeline changed protected columns")
        return output, warnings


def fit_pipeline(train: DataFrame, steps: list[ProcessingStep], *, target: str,
                 id_columns: list[str], seed: int) -> DSResult[FittedTransformer]:
    v.protected(train, target, id_columns)
    v.integer(seed, "seed", 0)
    if not isinstance(steps, list) or any(not isinstance(s, ProcessingStep) for s in steps):
        raise ValueError("steps must be a list of ProcessingStep")
    if train.empty:
        raise ValueError("cannot fit on empty training data")
    output = train.copy()
    transformers = []
    learned = {}
    warnings = []
    for index, step in enumerate(deepcopy(steps)):
        if step.kind not in ("cleaning", "feature"):
            raise ValueError("invalid step kind")
        function = clean_data if step.kind == "cleaning" else engineer_features
        computed = function(output, step, target=target, id_columns=id_columns, fit=True)
        output = computed.data.frame
        transformers.append(computed.data.transformer)
        learned[str(index)] = computed.data.learned_parameters
        warnings.extend(computed.warnings)
    transformer = PipelineTransformer(tuple(deepcopy(steps)), tuple(transformers), target, tuple(id_columns),
                                      tuple(train.columns), tuple(output.columns),
                                      {c: str(train[c].dtype) for c in train},
                                      {c: str(output[c].dtype) for c in output}, deepcopy(learned), seed)
    if any(_removes_rows(step) for step in steps):
        warnings.append(DSWarning("ROW_REMOVAL_PIPELINE", "Recipe có bước loại dòng, không thể transform test/dữ liệu mới; làm sạch train riêng trước pipeline", []))
    return DSResult(transformer, {"train_rows": len(train), "fitted_rows": len(output),
                                  "input_columns": len(train.columns), "output_columns": len(output.columns),
                                  "step_count": len(steps), "seed": seed}, warnings)


def transform_data(data: DataFrame, transformer: FittedTransformer) -> DSResult[TransformData]:
    v.frame(data)
    if not callable(getattr(transformer, "transform", None)):
        raise ValueError("transformer must expose transform(data)")
    if isinstance(transformer, PipelineTransformer):
        output, warnings = transformer.apply(data)
        steps = list(deepcopy(transformer.steps))
        learned = deepcopy(transformer.learned_parameters)
    else:
        output = transformer.transform(data.copy())
        warnings = []
        step = getattr(transformer, "step", None)
        steps = [deepcopy(step)] if isinstance(step, ProcessingStep) else []
        learned = deepcopy(getattr(transformer, "learned", {}))
    v.frame(output)
    if not output.index.equals(data.index):
        raise ValueError("transform must preserve every input row and its order")
    target = getattr(transformer, "target", None)
    ids = getattr(transformer, "id_columns", [])
    for c in ([target] if target is not None else []) + list(ids):
        if c not in output or not data[c].equals(output[c]):
            raise ValueError("transform changed protected columns")
    return DSResult(TransformData(output, transformer, steps, learned, changes(data, output)),
                    {"input_rows": len(data), "output_rows": len(output), "removed_rows": 0,
                     "input_columns": len(data.columns), "output_columns": len(output.columns)}, warnings)
