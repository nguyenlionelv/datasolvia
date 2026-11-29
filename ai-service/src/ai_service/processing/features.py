from copy import deepcopy

import numpy as np
import pandas as pd
from pandas import DataFrame
from pandas.api.types import is_datetime64_any_dtype
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, RobustScaler, StandardScaler

from . import _validation as v
from ._transforms import StepTransformer, check_step, replace_columns, require_fitted, result, scalar
from .types import DSResult, DSWarning, FittedTransformer, ProcessingStep, TransformData


def engineer_features(data: DataFrame, step: ProcessingStep, *, target: str,
                      id_columns: list[str], fit: bool = False,
                      transformer: FittedTransformer | None = None) -> DSResult[TransformData]:
    check_step(data, step, target, id_columns, "feature", fit, transformer)
    operation = step.operation
    selected = step.columns
    learned = deepcopy(transformer.learned) if transformer else {}
    estimator = transformer.estimator if transformer else None
    names = transformer.output_names if transformer else ()
    warnings = []
    output = data.copy()
    if operation in ("one_hot", "ordinal", "scale", "binning"):
        require_fitted(fit, transformer)
        if fit and data.empty:
            raise ValueError("cannot fit on empty training data")
    if operation == "one_hot":
        p = v.parameters(step.parameters, {"handle_unknown": "ignore", "drop": "none"})
        v.choice(p["handle_unknown"], ("ignore", "error"), "handle_unknown")
        v.choice(p["drop"], ("none", "first", "if_binary"), "drop")
        values = data[selected].astype(object).where(data[selected].notna(), np.nan)
        if fit:
            estimator = OneHotEncoder(handle_unknown=p["handle_unknown"],
                                      drop=None if p["drop"] == "none" else p["drop"], sparse_output=False)
            try:
                estimator.fit(values)
            except (TypeError, ValueError) as error:
                raise ValueError(f"invalid one-hot categories: {error}") from error
            names = tuple(estimator.get_feature_names_out(selected))
            learned = {"categories": {c: cats.tolist() for c, cats in zip(selected, estimator.categories_)},
                       "feature_names": list(names), "handle_unknown": p["handle_unknown"], "drop": p["drop"]}
        unknown = []
        for c, cats in zip(selected, estimator.categories_):
            known = data[c].isin(cats)
            if pd.isna(cats).any():
                known |= data[c].isna()
            if not known.all():
                unknown.append(c)
        if unknown and p["handle_unknown"] == "ignore":
            warnings.append(DSWarning("UNKNOWN_CATEGORY", "Category mới được biểu diễn bằng vector 0", unknown))
        try:
            encoded = estimator.transform(values) if len(data) else np.empty((0, len(names)))
        except (TypeError, ValueError) as error:
            raise ValueError(f"cannot encode categories: {error}") from error
        replacements = {}
        offset = 0
        for c, cats, drop_index in zip(selected, estimator.categories_,
                                       estimator.drop_idx_ if estimator.drop_idx_ is not None else [None] * len(selected)):
            count = len(cats) - int(drop_index is not None)
            replacements[c] = DataFrame(encoded[:, offset:offset + count], index=data.index,
                                         columns=names[offset:offset + count])
            offset += count
        output = replace_columns(data, replacements)
    elif operation == "ordinal":
        policy = step.parameters.get("handle_unknown", "error")
        v.choice(policy, ("error", "use_encoded_value"), "handle_unknown")
        required = ("categories", "unknown_value") if policy == "use_encoded_value" else ("categories",)
        p = v.parameters(step.parameters, {"handle_unknown": "error"}, required)
        categories = p["categories"]
        if not isinstance(categories, dict) or set(categories) != set(selected):
            raise ValueError("categories must declare every selected column")
        for c, labels in categories.items():
            if (not isinstance(labels, list) or not labels or
                    any(label is not None and not scalar(label) for label in labels)
                    or len(set(labels)) != len(labels)):
                raise ValueError(f"invalid ordinal categories for {c}")
            if policy == "use_encoded_value":
                if type(p["unknown_value"]) is not int or p["unknown_value"] in range(len(labels)):
                    raise ValueError("unknown_value must be an integer outside category codes")
        if fit:
            learned = {"categories": deepcopy(categories), "handle_unknown": policy,
                       "unknown_value": p.get("unknown_value")}
        for c, labels in learned["categories"].items():
            encoded = pd.Series(np.nan, index=data.index)
            for code, label in enumerate(labels):
                matches = data[c].isna() if label is None else data[c].eq(label).fillna(False)
                encoded.loc[matches] = code
            unknown = encoded.isna()
            if unknown.any():
                if policy == "error":
                    raise ValueError(f"unknown category in {c}")
                encoded.loc[unknown] = learned["unknown_value"]
                warnings.append(DSWarning("UNKNOWN_CATEGORY", "Category mới dùng unknown_value đã khai báo", [c]))
            output[c] = encoded.astype("int64")
    elif operation == "scale":
        v.columns(data, selected, numeric=True)
        method = step.parameters.get("method")
        v.choice(method, ("standard", "min_max", "robust"), "method")
        if method == "standard":
            p = v.parameters(step.parameters, {"with_mean": True, "with_std": True}, ("method",))
            for key in ("with_mean", "with_std"):
                v.boolean(p[key], key)
            if fit:
                estimator = StandardScaler(with_mean=p["with_mean"], with_std=p["with_std"])
        elif method == "min_max":
            p = v.parameters(step.parameters, {"feature_range": [0, 1]}, ("method",))
            _range(p["feature_range"], "feature_range")
            if fit:
                estimator = MinMaxScaler(feature_range=tuple(p["feature_range"]))
        else:
            p = v.parameters(step.parameters, {"quantile_range": [25, 75], "with_centering": True,
                                               "with_scaling": True}, ("method",))
            _range(p["quantile_range"], "quantile_range", 0, 100)
            for key in ("with_centering", "with_scaling"):
                v.boolean(p[key], key)
            if fit:
                estimator = RobustScaler(quantile_range=tuple(p["quantile_range"]),
                                         with_centering=p["with_centering"], with_scaling=p["with_scaling"])
        if fit:
            estimator.fit(data[selected])
            learned = {key.rstrip("_"): np.asarray(getattr(estimator, key)).tolist()
                       for key in ("mean_", "scale_", "center_", "var_", "data_min_", "data_max_", "min_")
                       if getattr(estimator, key, None) is not None}
            learned["method"] = method
        output[selected] = estimator.transform(data[selected]) if len(data) else np.empty((0, len(selected)))
        if data[selected].isna().all().any():
            warnings.append(DSWarning("ALL_MISSING", "Cột toàn missing vẫn giữ missing sau scaling", list(data[selected].columns[data[selected].isna().all()])))
    elif operation == "binning":
        v.columns(data, selected, numeric=True)
        p = v.parameters(step.parameters, {"n_bins": 5}, ("strategy",))
        v.choice(p["strategy"], ("uniform", "quantile"), "strategy")
        v.integer(p["n_bins"], "n_bins", 2, 20)
        if fit:
            edges = {}
            for c in selected:
                values = data[c].dropna().to_numpy(dtype=float)
                if not len(values):
                    raise ValueError(f"cannot fit bins on all-missing column {c}")
                raw = (np.linspace(values.min(), values.max(), p["n_bins"] + 1)
                       if p["strategy"] == "uniform" else np.quantile(values, np.linspace(0, 1, p["n_bins"] + 1)))
                edges[c] = np.unique(raw).tolist()
            learned = {"bin_edges": edges, "strategy": p["strategy"], "n_bins": p["n_bins"]}
        for c, edges in learned["bin_edges"].items():
            values = data[c].to_numpy(dtype=float, na_value=np.nan)
            codes = np.searchsorted(edges[1:-1], values, side="right").astype(float)
            codes[np.isnan(values)] = np.nan
            output[c] = pd.Series(codes, index=data.index).astype("Int64")
            if len(edges) < p["n_bins"] + 1:
                warnings.append(DSWarning("REDUCED_BINS", "Biên trùng hoặc cột hằng làm giảm số bin", [c]))
    elif operation == "log_transform":
        v.columns(data, selected, numeric=True)
        p = v.parameters(step.parameters, {"base": "e", "offset": 0})
        v.choice(p["base"], ("e", "10"), "base")
        v.number(p["offset"], "offset")
        shifted = data[selected] + p["offset"]
        if (shifted <= 0).any().any():
            raise ValueError("log input plus offset must be positive")
        output[selected] = np.log(shifted) if p["base"] == "e" else np.log10(shifted)
    elif operation == "numeric_feature":
        v.columns(data, selected, minimum=2, maximum=2, numeric=True)
        formula = step.parameters.get("formula")
        v.choice(formula, ("sum", "difference", "product", "ratio"), "formula")
        p = v.parameters(step.parameters, {"zero_policy": "error"} if formula == "ratio" else {},
                         ("formula", "output_column"))
        name = p["output_column"]
        if not isinstance(name, str) or not name.strip() or name in data:
            raise ValueError("output_column must be a new nonblank name")
        first, second = (data[c] for c in selected)
        if formula == "ratio":
            v.choice(p["zero_policy"], ("error", "missing"), "zero_policy")
            zero = second.eq(0)
            if zero.any() and p["zero_policy"] == "error":
                raise ValueError("ratio denominator is zero")
            output[name] = first / second.mask(zero)
            if zero.any():
                warnings.append(DSWarning("ZERO_DENOMINATOR", "Mẫu số bằng 0 được biểu diễn bằng missing", selected))
        elif formula == "sum":
            output[name] = first + second
        elif formula == "difference":
            output[name] = first - second
        else:
            output[name] = first * second
    elif operation == "datetime_features":
        p = v.parameters(step.parameters, {"drop_original": False}, ("components",))
        components = p["components"]
        allowed = ("year", "month", "day", "day_of_week", "is_weekend")
        if not isinstance(components, list) or not components or len(set(components)) != len(components):
            raise ValueError("components must be a nonempty unique list")
        for component in components:
            v.choice(component, allowed, "component")
        v.boolean(p["drop_original"], "drop_original")
        for c in selected:
            if not is_datetime64_any_dtype(data[c]):
                raise ValueError("datetime_features requires datetime columns")
            for component in components:
                name = f"{c}_{component}"
                if name in output:
                    raise ValueError(f"generated feature already exists: {name}")
                if component == "is_weekend":
                    values = data[c].dt.dayofweek.ge(5).astype("Int64").mask(data[c].isna())
                else:
                    attr = "dayofweek" if component == "day_of_week" else component
                    values = getattr(data[c].dt, attr).astype("Int64")
                output[name] = values
        if p["drop_original"]:
            output = output.drop(columns=selected)
    else:
        raise NotImplementedError(operation)
    if fit and operation in ("one_hot", "ordinal", "scale", "binning"):
        transformer = StepTransformer(deepcopy(step), target, list(id_columns), deepcopy(learned), estimator, tuple(names))
    return result(data, output, step, transformer, learned, warnings)


def _range(values: object, name: str, low: float = -np.inf, high: float = np.inf) -> None:
    if not isinstance(values, (list, tuple)) or len(values) != 2:
        raise ValueError(f"{name} must contain two numbers")
    first, second = (v.number(value, name, low=low, high=high) for value in values)
    if first >= second:
        raise ValueError(f"{name} must be increasing")
