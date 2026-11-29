from copy import deepcopy

import pandas as pd
from pandas import DataFrame

from . import _validation as v
from ._transforms import StepTransformer, check_step, require_fitted, result, scalar
from .outliers import outlier_bounds
from .types import DSResult, DSWarning, FittedTransformer, ProcessingStep, TransformData


def clean_data(data: DataFrame, step: ProcessingStep, *, target: str,
               id_columns: list[str], fit: bool = False,
               transformer: FittedTransformer | None = None) -> DSResult[TransformData]:
    check_step(data, step, target, id_columns, "cleaning", fit, transformer)
    operation = step.operation
    selected = step.columns
    learned = deepcopy(transformer.learned) if transformer else {}
    warnings = []
    if operation == "drop_duplicates":
        p = v.parameters(step.parameters, {"keep": "first"})
        v.choice(p["keep"], ("first", "last"), "keep")
        groups = data.groupby(selected, dropna=False, observed=True)[target].nunique(dropna=False)
        if (groups > 1).any():
            raise ValueError("duplicate keys have conflicting target labels")
        output = data.loc[~data.duplicated(subset=selected, keep=p["keep"])].copy()
    elif operation == "fill_missing":
        strategy = step.parameters.get("strategy")
        v.choice(strategy, ("mean", "median", "most_frequent", "constant"), "strategy")
        p = v.parameters(step.parameters, {}, ("strategy", "value") if strategy == "constant" else ("strategy",))
        if strategy == "constant":
            if not scalar(p["value"]):
                raise ValueError("constant value must be a nonmissing finite Scalar")
            values = {c: p["value"] for c in selected}
        else:
            require_fitted(fit, transformer)
            if strategy in ("mean", "median"):
                v.columns(data, selected, numeric=True)
            if fit:
                values = {}
                for c in selected:
                    nonmissing = data[c].dropna()
                    if nonmissing.empty:
                        raise ValueError(f"cannot fit {strategy} on all-missing column {c}")
                    values[c] = (nonmissing.value_counts(sort=True).index[0] if strategy == "most_frequent"
                                 else float(getattr(nonmissing, strategy)()))
                learned = {"fill_values": values}
            else:
                values = learned["fill_values"]
        output = data.copy()
        for c, value in values.items():
            if isinstance(output[c].dtype, pd.CategoricalDtype) and value not in output[c].cat.categories:
                output[c] = output[c].cat.add_categories([value])
            if pd.api.types.is_integer_dtype(output[c]) and isinstance(value, float) and not value.is_integer():
                output[c] = output[c].astype("Float64")
            try:
                output[c] = output[c].fillna(value)
            except (TypeError, ValueError) as error:
                raise ValueError(f"fill value incompatible with {c}") from error
    elif operation == "convert_dtype":
        dtype = step.parameters.get("dtype")
        v.choice(dtype, ("integer", "number", "string", "boolean", "datetime"), "dtype")
        p = v.parameters(step.parameters, {"datetime_format": None} if dtype == "datetime" else {}, ("dtype",))
        if dtype == "datetime" and p["datetime_format"] is not None and not isinstance(p["datetime_format"], str):
            raise ValueError("datetime_format must be a string or None")
        output = data.copy()
        for c in selected:
            try:
                if dtype in ("integer", "number"):
                    converted = pd.to_numeric(data[c], errors="raise")
                    if dtype == "integer" and (converted.dropna() % 1 != 0).any():
                        raise ValueError("fractional values cannot be converted to integer")
                    output[c] = converted.astype("Int64" if dtype == "integer" else "Float64")
                    v.columns(output, [c], numeric=True)
                elif dtype == "datetime":
                    output[c] = pd.to_datetime(data[c], format=p["datetime_format"], errors="raise")
                elif dtype == "boolean":
                    mapping = {"true": True, "false": False, "1": True, "0": False}
                    text = data[c].astype("string").str.lower()
                    if not text.dropna().isin(mapping).all():
                        raise ValueError("boolean accepts only true/false/1/0")
                    output[c] = text.map(mapping).astype("boolean")
                else:
                    output[c] = data[c].astype("string")
            except (ValueError, TypeError, OverflowError) as error:
                raise ValueError(f"cannot convert {c} to {dtype}: {error}") from error
        introduced_missing = data[selected].notna() & output[selected].isna()
        if introduced_missing.any().any():
            invalid_columns = list(introduced_missing.columns[introduced_missing.any()])
            raise ValueError(f"conversion created missing values from nonmissing input: {invalid_columns}")
    elif operation == "handle_outliers":
        action = step.parameters.get("action")
        method = step.parameters.get("method")
        v.choice(action, ("clip", "drop_rows"), "action")
        v.choice(method, ("iqr", "zscore"), "method")
        parameter = "factor" if method == "iqr" else "threshold"
        p = v.parameters(step.parameters, {parameter: 1.5 if method == "iqr" else 3.0}, ("action", "method"))
        v.number(p[parameter], parameter, low=0)
        v.columns(data, selected, numeric=True)
        require_fitted(fit, transformer)
        if action == "drop_rows" and not fit:
            raise ValueError("drop_rows is only allowed during explicit training fit")
        if fit:
            learned = {"bounds": outlier_bounds(data, selected, method, p)}
        output = data.copy()
        remove = pd.Series(False, index=data.index)
        for c, bounds in learned["bounds"].items():
            if bounds["lower"] is None:
                warnings.append(DSWarning("UNDEFINED_OUTLIER_BOUNDS", "Không có ngưỡng do cột toàn missing", [c]))
                continue
            remove |= data[c].lt(bounds["lower"]) | data[c].gt(bounds["upper"])
            if action == "clip":
                output[c] = data[c].astype(float).clip(bounds["lower"], bounds["upper"])
        if action == "drop_rows":
            output = output.loc[~remove].copy()
    else:
        raise NotImplementedError(operation)
    if fit and learned:
        transformer = StepTransformer(deepcopy(step), target, list(id_columns), deepcopy(learned))
    return result(data, output, step, transformer, learned, warnings)
