import numpy as np
import pandas as pd
from pandas import DataFrame
from scipy import stats

from . import _validation as v
from ._transforms import scalar
from .types import DSResult, DSWarning


def test_statistics(data: DataFrame, *, method: str, columns: list[str],
                    parameters: dict[str, object]) -> DSResult[DataFrame]:
    v.frame(data)
    if method not in ("describe", "pearson", "spearman", "chi_square", "welch_t"):
        raise NotImplementedError(method)
    v.columns(data, columns, minimum=1 if method == "describe" else 2,
              maximum=None if method == "describe" else 2,
              numeric=method == "pearson")
    if method == "spearman":
        data = data.copy()
        for c in columns:
            if isinstance(data[c].dtype, pd.CategoricalDtype) and data[c].cat.ordered:
                data[c] = data[c].cat.codes.astype(float).where(data[c].notna())
        v.columns(data, columns, numeric=True)
    if method == "describe":
        p = v.parameters(parameters, {"percentiles": [0.25, 0.5, 0.75]})
        quantiles = p["percentiles"]
        if not isinstance(quantiles, list):
            raise ValueError("percentiles must be a list")
        for q in quantiles:
            v.number(q, "percentile", low=0, high=1)
        if sorted(set(quantiles)) != quantiles:
            raise ValueError("percentiles must be increasing and unique")
        output = data[columns].describe(include="all", percentiles=quantiles).T
        output.index.name = "column"
        output = output.reset_index()
        output.insert(0, "method", method)
        return DSResult(output, {"source_rows": len(data)}, [])

    defaults = {"nan_policy": "omit", "alpha": 0.05}
    if method == "chi_square":
        defaults["correction"] = True
    else:
        defaults["alternative"] = "two-sided"
    p = v.parameters(parameters, defaults, ("groups",) if method == "welch_t" else ())
    v.choice(p["nan_policy"], ("omit", "raise"), "nan_policy")
    v.number(p["alpha"], "alpha", low=0, high=1)
    if method == "chi_square":
        v.boolean(p["correction"], "correction")
    else:
        v.choice(p["alternative"], ("two-sided", "less", "greater"), "alternative")
    source = data[columns]
    if method == "welch_t":
        v.columns(data, [columns[0]], numeric=True)
        groups = p["groups"]
        if (not isinstance(groups, list) or len(groups) != 2
                or any(not scalar(g) for g in groups)
                or groups[0] == groups[1]):
            raise ValueError("groups must contain two distinct nonmissing labels")
        source = source[source[columns[1]].isin(groups) | source[columns[1]].isna()]
    missing = source.isna().any(axis=1)
    if missing.any() and p["nan_policy"] == "raise":
        raise ValueError("missing values in statistical inputs")
    used = source.loc[~missing]
    warnings = []
    if missing.any():
        warnings.append(DSWarning("OMITTED_MISSING", f"Bỏ {int(missing.sum())} dòng thiếu khỏi phép tính", columns))
    row = {"method": method, "columns": list(columns), "source_rows": len(data),
           "used_rows": len(used), "statistic": None, "p_value": None,
           "alpha": p["alpha"], "assumptions": ""}
    valid = True
    if method in ("pearson", "spearman"):
        row["assumptions"] = "Quan sát độc lập; quan hệ tuyến tính" if method == "pearson" else "Quan sát độc lập; quan hệ đơn điệu"
        valid = len(used) >= 3 and all(used[c].nunique() > 1 for c in columns)
        if valid:
            function = stats.pearsonr if method == "pearson" else stats.spearmanr
            statistic, probability = function(used[columns[0]], used[columns[1]], alternative=p["alternative"])
            warnings.append(DSWarning("NO_CAUSAL_INFERENCE", "Tương quan không chứng minh quan hệ nhân quả", columns))
    elif method == "welch_t":
        first = used.loc[used[columns[1]] == p["groups"][0], columns[0]].to_numpy(dtype=float)
        second = used.loc[used[columns[1]] == p["groups"][1], columns[0]].to_numpy(dtype=float)
        row.update({"groups": list(p["groups"]), "group_1_rows": len(first), "group_2_rows": len(second),
                    "assumptions": "Hai nhóm độc lập; phân phối gần chuẩn hoặc cỡ mẫu đủ lớn"})
        valid = len(first) >= 2 and len(second) >= 2
        valid = valid and (np.var(first) > 0 or np.var(second) > 0)
        if valid:
            statistic, probability = stats.ttest_ind(first, second, equal_var=False, alternative=p["alternative"])
    else:
        contingency = pd.crosstab(used[columns[0]], used[columns[1]])
        row["assumptions"] = "Quan sát độc lập; tần suất kỳ vọng đủ lớn"
        valid = all(n >= 2 for n in contingency.shape)
        if valid:
            statistic, probability, dof, expected = stats.chi2_contingency(contingency, correction=p["correction"])
            row["degrees_of_freedom"] = int(dof)
            row["minimum_expected"] = float(expected.min())
            if (expected < 5).any():
                warnings.append(DSWarning("LOW_EXPECTED_FREQUENCY", "Có ô kỳ vọng dưới 5; xấp xỉ chi-square có thể không đáng tin", columns))
    if valid:
        row["statistic"] = float(statistic) if np.isfinite(statistic) else None
        row["p_value"] = float(probability) if np.isfinite(probability) else None
    else:
        warnings.append(DSWarning("UNDEFINED_STATISTIC", "Thiếu mẫu hoặc dữ liệu hằng/không đủ nhóm cho kiểm định", columns))
    return DSResult(DataFrame([row]), {"source_rows": len(data), "used_rows": len(used),
                                       "omitted_rows": int(missing.sum())}, warnings)
