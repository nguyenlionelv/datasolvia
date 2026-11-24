from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BeforeValidator, Field, StrictBool, StrictInt, model_validator

from ai_service.schemas.common import NonBlankText, NonNegativeInt, Scalar, WireModel

"""
File này định nghĩa các schema cho các tham số của các tool, 
bao gồm các tool về thống kê, trực quan hóa, xử lý dữ liệu và 
kỹ thuật đặc trưng. Các schema này được sử dụng để xác thực và 
mô tả các tham số đầu vào cho các tool trong hệ thống AI Service.

Các schema này bao gồm các tham số cho các tool như:
- Thống kê: DescribeParameters, StatisticalParameters, CorrelationParameters, ChiSquareParameters, WelchParameters, IQRParameters, ZScoreParameters, IsolationForestParameters
- Trực quan hóa: HistogramParameters, BoxParameters, ScatterParameters, BarParameters, LineParameters, CorrelationHeatmapParameters, MissingHeatmapParameters, ScatterMatrixParameters
- Xử lý dữ liệu: DropDuplicatesParameters, FillMissingParameters, ConvertDtypeParameters, HandleOutliersParameters
- Kỹ thuật đặc trưng: OneHotParameters, OrdinalParameters, ScaleParameters, LogTransformParameters, BinningParameters, NumericFeatureParameters, DatetimeFeatureParameters

Lý do là vì các tool này có nhiều tham số khác nhau và cần được xác thực một cách chặt chẽ,
nên việc định nghĩa các schema riêng biệt giúp đảm bảo tính nhất quán và dễ bảo trì. Các schema 
này cũng giúp người dùng hiểu rõ các tham số cần thiết và các giá trị
"""

Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Probability = Annotated[Number, Field(gt=0, lt=1)]
PositiveNumber = Annotated[Number, Field(gt=0)]


def validate_unique_columns(columns: list[str]) -> list[str]:
    if len(columns) != len(set(columns)):
        raise ValueError("Danh sách cột không được trùng nhau.")
    return columns


Columns = Annotated[
    list[NonBlankText],
    Field(min_length=1),
    AfterValidator(validate_unique_columns),
]
PairColumns = Annotated[Columns, Field(min_length=2, max_length=2)]


class DescribeParameters(WireModel):
    percentiles: list[Probability] = Field(default_factory=lambda: [0.25, 0.5, 0.75])

    @model_validator(mode="after")
    def validate_percentiles(self) -> Self:
        if self.percentiles != sorted(set(self.percentiles)):
            raise ValueError("Percentiles phải tăng dần và không trùng.")
        return self


class StatisticalParameters(WireModel):
    nan_policy: Literal["omit", "raise"] = "omit"
    alpha: Probability = 0.05


class CorrelationParameters(StatisticalParameters):
    alternative: Literal["two-sided", "less", "greater"] = "two-sided"


class ChiSquareParameters(StatisticalParameters):
    correction: StrictBool = True


class WelchParameters(CorrelationParameters):
    groups: Annotated[list[Scalar], Field(min_length=2, max_length=2)]

    @model_validator(mode="after")
    def validate_groups(self) -> Self:
        if None in self.groups or self.groups[0] == self.groups[1]:
            raise ValueError("Welch cần hai nhãn khác nhau và không null.")
        return self


class IQRParameters(WireModel):
    factor: PositiveNumber = 1.5


class ZScoreParameters(WireModel):
    threshold: PositiveNumber = 3.0
    ddof: Annotated[int, Field(strict=True, ge=0, le=1)] = 0


class IsolationForestParameters(WireModel):
    contamination: Literal["auto"] | Annotated[Number, Field(gt=0, le=0.5)] = "auto"
    n_estimators: Annotated[int, Field(strict=True, ge=1, le=500)] = 100
    seed: NonNegativeInt = 42


class HistogramParameters(WireModel):
    bins: Annotated[int, Field(strict=True, ge=1, le=200)] = 30
    normalization: Literal["count", "percent"] = "count"


class BoxParameters(WireModel):
    points: Literal["none", "outliers"] = "outliers"


class ScatterParameters(WireModel):
    max_points: Annotated[int, Field(strict=True, ge=1, le=5000)] = 5000
    seed: NonNegativeInt = 42


class BarParameters(WireModel):
    aggregation: Literal["count", "sum", "mean"] = "count"
    top_k: Annotated[int, Field(strict=True, ge=1, le=100)] = 20
    include_other: StrictBool = True


class LineParameters(WireModel):
    aggregation: Literal["none", "sum", "mean"] = "none"
    time_unit: Literal["day", "week", "month"] | None = None

    @model_validator(mode="after")
    def validate_time_unit(self) -> Self:
        if self.time_unit is not None and self.aggregation == "none":
            raise ValueError("time_unit cần phép tổng hợp theo thời gian.")
        return self


class CorrelationHeatmapParameters(WireModel):
    kind: Literal["correlation"]
    method: Literal["pearson", "spearman"] = "pearson"


class MissingHeatmapParameters(WireModel):
    kind: Literal["missing"]
    max_rows: Annotated[int, Field(strict=True, ge=1, le=1000)] = 1000
    seed: NonNegativeInt = 42


HeatmapParameters = Annotated[
    CorrelationHeatmapParameters | MissingHeatmapParameters,
    Field(discriminator="kind"),
]


class ScatterMatrixParameters(WireModel):
    max_points: Annotated[int, Field(strict=True, ge=1, le=2000)] = 2000
    seed: NonNegativeInt = 42


class DropDuplicatesParameters(WireModel):
    keep: Literal["first", "last"] = "first"


class LearnedFillParameters(WireModel):
    strategy: Literal["mean", "median", "most_frequent"]


class ConstantFillParameters(WireModel):
    strategy: Literal["constant"]
    value: Scalar

    @model_validator(mode="after")
    def validate_value(self) -> Self:
        if self.value is None:
            raise ValueError("Giá trị điền constant không được null.")
        return self


FillMissingParameters = Annotated[
    LearnedFillParameters | ConstantFillParameters,
    Field(discriminator="strategy"),
]


class ConvertDtypeParameters(WireModel):
    dtype: Literal["integer", "number", "string", "boolean", "datetime"]
    datetime_format: NonBlankText | None = None

    @model_validator(mode="after")
    def validate_format(self) -> Self:
        if self.dtype != "datetime" and self.datetime_format is not None:
            raise ValueError("datetime_format chỉ dùng với dtype=datetime.")
        return self


class ClipIQRParameters(IQRParameters):
    action: Literal["clip", "drop_rows"]
    method: Literal["iqr"]


class ClipZScoreParameters(WireModel):
    action: Literal["clip", "drop_rows"]
    method: Literal["zscore"]
    threshold: PositiveNumber = 3.0


HandleOutliersParameters = Annotated[
    ClipIQRParameters | ClipZScoreParameters,
    Field(discriminator="method"),
]


class OneHotParameters(WireModel):
    handle_unknown: Literal["ignore", "error"] = "ignore"
    drop: Literal["none", "first", "if_binary"] = "none"


class OrdinalCategories(WireModel):
    categories: dict[NonBlankText, list[Scalar]]

    @model_validator(mode="after")
    def validate_categories(self) -> Self:
        for values in self.categories.values():
            if not values or any(value in values[:index] for index, value in enumerate(values)):
                raise ValueError("Danh mục ordinal không được rỗng hoặc trùng.")
        return self


class OrdinalErrorParameters(OrdinalCategories):
    handle_unknown: Literal["error"] = "error"


class OrdinalUnknownParameters(OrdinalCategories):
    handle_unknown: Literal["use_encoded_value"]
    unknown_value: StrictInt

    @model_validator(mode="after")
    def validate_unknown_value(self) -> Self:
        if any(0 <= self.unknown_value < len(values) for values in self.categories.values()):
            raise ValueError("unknown_value không được trùng mã category.")
        return self


def default_ordinal_policy(value: object) -> object:
    if isinstance(value, dict) and "handle_unknown" not in value:
        return {**value, "handle_unknown": "error"}
    return value


OrdinalParameters = Annotated[
    OrdinalErrorParameters | OrdinalUnknownParameters,
    Field(discriminator="handle_unknown"),
    BeforeValidator(default_ordinal_policy),
]


class StandardScaleParameters(WireModel):
    method: Literal["standard"]
    with_mean: StrictBool = True
    with_std: StrictBool = True


class MinMaxScaleParameters(WireModel):
    method: Literal["min_max"]
    feature_range: tuple[Number, Number] = (0.0, 1.0)

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if self.feature_range[0] >= self.feature_range[1]:
            raise ValueError("feature_range cần min < max.")
        return self


class RobustScaleParameters(WireModel):
    method: Literal["robust"]
    quantile_range: tuple[Number, Number] = (25.0, 75.0)
    with_centering: StrictBool = True
    with_scaling: StrictBool = True

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        low, high = self.quantile_range
        if not 0 < low < high < 100:
            raise ValueError("quantile_range cần 0 < low < high < 100.")
        return self


ScaleParameters = Annotated[
    StandardScaleParameters | MinMaxScaleParameters | RobustScaleParameters,
    Field(discriminator="method"),
]


class LogTransformParameters(WireModel):
    base: Literal["e", 10] = "e"
    offset: Number = 0.0


class BinningParameters(WireModel):
    strategy: Literal["uniform", "quantile"]
    n_bins: Annotated[int, Field(strict=True, ge=2, le=20)] = 5


class ArithmeticParameters(WireModel):
    formula: Literal["sum", "difference", "product"]
    output_column: NonBlankText


class RatioParameters(WireModel):
    formula: Literal["ratio"]
    output_column: NonBlankText
    zero_policy: Literal["error", "missing"] = "error"


NumericFeatureParameters = Annotated[
    ArithmeticParameters | RatioParameters,
    Field(discriminator="formula"),
]


class DatetimeFeatureParameters(WireModel):
    components: Annotated[
        list[Literal["year", "month", "day", "day_of_week", "is_weekend"]],
        Field(min_length=1),
        AfterValidator(validate_unique_columns),
    ]
    drop_original: StrictBool = False
