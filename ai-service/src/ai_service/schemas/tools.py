"""Pydantic: Tham số, ToolContext và ToolResult

(SYS-01)
"""

from dataclasses import dataclass
import keyword
import re
from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import Field, RootModel, StrictBool, StrictStr, model_validator

from ai_service.schemas import tool_parameters as parameters
from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.charts import ChartData, TableData
from ai_service.schemas.common import (
    AgentMode,
    DSWarning,
    NonBlankText,
    NonNegativeInt,
    PositiveInt,
    ResourceId,
    Scalar,
    ToolError,
    WireModel,
)


Capability = Literal["read_data", "create_artifact", "transform_data"]
DataT = TypeVar("DataT", bound=WireModel)


class ToolInput(WireModel):
    title: Annotated[NonBlankText, Field(max_length=120)] | None = Field(
        default=None,
        description="Tiêu đề ngắn, dễ hiểu cho kết quả chính, theo ngôn ngữ người dùng; "
                    "nêu nội dung/cột/phương pháp, không dùng tên tool hoặc kết luận chưa được tính",
    )


class DataSelection(ToolInput):
    version_ref: ResourceId
    split_ref: ResourceId | None = None
    partition: Literal["all", "train", "test"] = "all"

    @model_validator(mode="after")
    def validate_partition(self) -> Self:
        if (self.partition == "all") != (self.split_ref is None):
            raise ValueError("all không dùng split_refref, train/test bắt buộc có split_ref.")
        return self

# Tool Profile
class ProfileDataInput(DataSelection):
    target: NonBlankText | None = None
    columns: parameters.Columns | None = Field(
        default=None, description="Các cột cần profiling; null để lấy toàn bộ cột",
    )
    include_distributions: StrictBool = Field(
        default=False, description="Chỉ tạo bảng phân phối khi người dùng yêu cầu",
    )

# Tool Recommend Schema
class RecommendSchemaInput(DataSelection):
    pass

"""Tool Statistics: Describe, Correlation, Chi-Square, Welch"""
class DescribeInput(DataSelection):
    method: Literal["describe"]
    columns: parameters.Columns
    parameters: parameters.DescribeParameters


class CorrelationInput(DataSelection):
    method: Literal["pearson", "spearman"]
    columns: parameters.PairColumns
    parameters: parameters.CorrelationParameters


class ChiSquareInput(DataSelection):
    method: Literal["chi_square"]
    columns: parameters.PairColumns
    parameters: parameters.ChiSquareParameters


class WelchInput(DataSelection):
    method: Literal["welch_t"]
    columns: parameters.PairColumns
    parameters: parameters.WelchParameters


class StatisticsInput(
    RootModel[
        Annotated[
            DescribeInput | CorrelationInput | ChiSquareInput | WelchInput,
            Field(discriminator="method"),
        ]
    ]
):
    pass


"""Tool Detect Outliers: IQR, Z-Score, Isolation Forest"""
class IQRInput(DataSelection):
    method: Literal["iqr"]
    columns: parameters.Columns
    parameters: parameters.IQRParameters


class ZScoreInput(DataSelection):
    method: Literal["zscore"]
    columns: parameters.Columns
    parameters: parameters.ZScoreParameters


class IsolationForestInput(DataSelection):
    method: Literal["isolation_forest"]
    columns: parameters.Columns
    parameters: parameters.IsolationForestParameters


class OutlierInput(
    RootModel[
        Annotated[
            IQRInput | ZScoreInput | IsolationForestInput,
            Field(discriminator="method"),
        ]
    ]
):
    pass


"""Tool Visualize Data: Histogram, Box, Scatter, Bar, Line, Heatmap, Scatter Matrix"""
class ChartInput(DataSelection):
    columns: parameters.Columns
    group_by: Annotated[
        list[NonBlankText], Field(max_length=1)
    ] = Field(default_factory=list)


class HistogramInput(ChartInput):
    chart_type: Literal["histogram"]
    columns: Annotated[parameters.Columns, Field(max_length=1)]
    parameters: parameters.HistogramParameters


class BoxInput(ChartInput):
    chart_type: Literal["box", "violin"]
    columns: Annotated[parameters.Columns, Field(max_length=1)]
    parameters: parameters.BoxParameters


class ScatterInput(ChartInput):
    chart_type: Literal["scatter"]
    columns: parameters.PairColumns
    parameters: parameters.ScatterParameters


class BarInput(ChartInput):
    chart_type: Literal["bar"]
    parameters: parameters.BarParameters

    @model_validator(mode="after")
    def validate_columns(self) -> Self:
        count = 1 if self.parameters.aggregation == "count" else 2
        if len(self.columns) != count:
            raise ValueError("Bar count cần một cột; sum/mean cần hai cột.")
        return self


class LineInput(ChartInput):
    chart_type: Literal["line"]
    columns: parameters.PairColumns
    parameters: parameters.LineParameters


class HeatmapInput(ChartInput):
    chart_type: Literal["heatmap"]
    columns: Annotated[parameters.Columns, Field(max_length=30)]
    parameters: parameters.HeatmapParameters

    @model_validator(mode="after")
    def validate_columns(self) -> Self:
        if self.parameters.kind == "correlation" and len(self.columns) < 2:
            raise ValueError("Correlation heatmap cần ít nhất hai cột.")
        return self


class ScatterMatrixInput(ChartInput):
    chart_type: Literal["scatter_matrix"]
    columns: Annotated[parameters.Columns, Field(min_length=2, max_length=10)]
    parameters: parameters.ScatterMatrixParameters


class VisualizationInput(
    RootModel[
        Annotated[
            HistogramInput | BoxInput | ScatterInput | BarInput | LineInput
            | HeatmapInput | ScatterMatrixInput,
            Field(discriminator="chart_type"),
        ]
    ]
):
    pass

"""Tool Split Data: Random, Stratified, Group, Time"""
SplitStrategy = Literal["random", "stratified", "group", "time"]


class SplitDataInput(ToolInput):
    version_ref: ResourceId
    strategy: SplitStrategy = "stratified"
    test_size: parameters.Probability = 0.2
    seed: NonNegativeInt = 42
    group_column: NonBlankText | None = None
    time_column: NonBlankText | None = None

    @model_validator(mode="after")
    def validate_strategy_columns(self) -> Self:
        if (self.strategy == "group") != (self.group_column is not None):
            raise ValueError("Chỉ strategy=group dùng và bắt buộc có group_column.")
        if (self.strategy == "time") != (self.time_column is not None):
            raise ValueError("Chỉ strategy=time dùng và bắt buộc có time_column.")
        return self

"""Tool Transform Data: Drop Duplicates, Fill Missing, Convert Dtype, Handle Outliers, One-Hot, Ordinal, Scale, Log Transform, Binning, Numeric Feature, Datetime Features"""
class TransformInput(ToolInput):
    version_ref: ResourceId
    split_ref: ResourceId | None = None
    columns: parameters.Columns
    transformer_ref: ResourceId | None = None


class FittedTransformInput(TransformInput):
    @model_validator(mode="after")
    def validate_fit_source(self) -> Self:
        if self.split_ref is None and self.transformer_ref is None:
            raise ValueError("Operation học tham số cần split hoặc transformer đã fit.")
        return self


class DropDuplicatesInput(TransformInput):
    operation: Literal["drop_duplicates"]
    parameters: parameters.DropDuplicatesParameters


class FillMissingInput(TransformInput):
    operation: Literal["fill_missing"]
    parameters: parameters.FillMissingParameters

    @model_validator(mode="after")
    def validate_fit_source(self) -> Self:
        if (
            self.parameters.strategy != "constant"
            and self.split_ref is None
            and self.transformer_ref is None
        ):
            raise ValueError("Điền missing bằng thống kê cần split hoặc transformer đã fit.")
        return self


class ConvertDtypeInput(TransformInput):
    operation: Literal["convert_dtype"]
    parameters: parameters.ConvertDtypeParameters


class HandleOutliersInput(FittedTransformInput):
    operation: Literal["handle_outliers"]
    parameters: parameters.HandleOutliersParameters


class CleanDataInput(
    RootModel[
        Annotated[
            DropDuplicatesInput | FillMissingInput | ConvertDtypeInput | HandleOutliersInput,
            Field(discriminator="operation"),
        ]
    ]
):
    pass

"""Tool Engineer Features: One-Hot, Ordinal, Scale, Log Transform, Binning, Numeric Feature, Datetime Features"""
class OneHotInput(FittedTransformInput):
    operation: Literal["one_hot"]
    parameters: parameters.OneHotParameters


class OrdinalInput(FittedTransformInput):
    operation: Literal["ordinal"]
    parameters: parameters.OrdinalParameters

    @model_validator(mode="after")
    def validate_columns(self) -> Self:
        if set(self.parameters.categories) != set(self.columns):
            raise ValueError("categories phải khai báo đủ và đúng các cột ordinal.")
        return self


class ScaleInput(FittedTransformInput):
    operation: Literal["scale"]
    parameters: parameters.ScaleParameters


class LogTransformInput(TransformInput):
    operation: Literal["log_transform"]
    parameters: parameters.LogTransformParameters


class BinningInput(FittedTransformInput):
    operation: Literal["binning"]
    parameters: parameters.BinningParameters


class NumericFeatureInput(TransformInput):
    operation: Literal["numeric_feature"]
    columns: parameters.PairColumns
    parameters: parameters.NumericFeatureParameters

    @model_validator(mode="after")
    def validate_output_column(self) -> Self:
        if self.parameters.output_column in self.columns:
            raise ValueError("output_column không được ghi đè cột đầu vào.")
        return self


class DatetimeFeaturesInput(TransformInput):
    operation: Literal["datetime_features"]
    parameters: parameters.DatetimeFeatureParameters


class FeatureInput(
    RootModel[
        Annotated[
            OneHotInput | OrdinalInput | ScaleInput | LogTransformInput | BinningInput
            | NumericFeatureInput | DatetimeFeaturesInput,
            Field(discriminator="operation"),
        ]
    ]
):
    pass

# Tool Compare Versions
class CompareVersionsInput(ToolInput):
    before_ref: ResourceId
    after_ref: ResourceId

"""Tool Execute Python: code, inputs, output_kind"""
class DatasetBinding(DataSelection):
    kind: Literal["dataset"]


class ArtifactBinding(WireModel):
    kind: Literal["artifact"]
    artifact_ref: ResourceId


PythonInputRef = Annotated[DatasetBinding | ArtifactBinding, Field(discriminator="kind")]


class ExecutePythonInput(ToolInput):
    code: NonBlankText
    inputs: dict[NonBlankText, PythonInputRef]
    output_kind: Literal["analysis", "transformation"]

    @model_validator(mode="after")
    def validate_aliases(self) -> Self:
        for alias in self.inputs:
            if (
                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", alias) is None
                or keyword.iskeyword(alias)
                or alias.startswith("__")
            ):
                raise ValueError("Alias phải là tên Python hợp lệ và không dành riêng.")
        # Runner kiểm tra thêm tên dành riêng và quyền nạp từng tham chiếu.
        return self

"""Tool Export Results: version_ref, handoff, split_ref, artifact_refs, report_text"""
class ExportResultsInput(ToolInput):
    version_ref: ResourceId
    handoff: Literal["cleaned", "train_test"]
    split_ref: ResourceId | None = None
    artifact_refs: list[ResourceId] = Field(default_factory=list)
    report_text: StrictStr = ""

    @model_validator(mode="after")
    def validate_split(self) -> Self:
        if self.handoff == "train_test" and self.split_ref is None:
            raise ValueError("Bàn giao train/test bắt buộc có split_ref.")
        return self

# Model ToolContext và ToolResult dùng chung cho tất cả tool, bao gồm các thông tin về run, tool_call, operation, dataset, input_version, expected_revision, mode và capabilities. ToolResult có thể là ToolSuccess hoặc ToolFailure, với dữ liệu cụ thể và thông tin lỗi tương ứng.
@dataclass(frozen=True)
class ToolContext:
    run_id: str
    tool_call_id: str
    operation_id: str
    dataset_id: str
    input_version_id: str
    expected_revision: int
    mode: AgentMode
    capabilities: frozenset[Capability]


class ToolResultBase(WireModel):
    tool_name: NonBlankText
    tool_call_id: ResourceId
    operation_id: ResourceId


class ToolSuccess(ToolResultBase, Generic[DataT]):
    status: Literal["success"]
    data: DataT
    metrics: dict[StrictStr, Scalar]
    warnings: list[DSWarning]
    artifact_refs: list[ResourceId]
    candidate_version_ref: ResourceId | None

    @model_validator(mode="after")
    def validate_candidate(self) -> Self:
        output = self.data
        while isinstance(output, RootModel):
            output = output.root
        transforms = self.tool_name in {"clean_data", "engineer_features"} or (
            self.tool_name == "execute_python" and getattr(output, "kind", None) == "transformation"
        )
        if transforms != (self.candidate_version_ref is not None):
            raise ValueError("Tool biến đổi cần candidate; tool chỉ đọc, split và export không tạo candidate")
        return self


class ToolFailure(ToolResultBase):
    status: Literal["error"]
    error: ToolError


class ToolResult(
    RootModel[
        Annotated[ToolSuccess[DataT] | ToolFailure, Field(discriminator="status")]
    ],
    Generic[DataT],
):
    pass


class ProfileOutput(WireModel):
    columns_ref: ResourceId
    distribution_refs: dict[StrictStr, ResourceId]
    class_distribution_ref: ResourceId | None


class SchemaRecommendationOutput(WireModel):
    recommendations_ref: ResourceId


class StatisticsOutput(WireModel):
    results_ref: ResourceId


class OutlierOutput(WireModel):
    outliers_ref: ResourceId


class VisualizationOutput(WireModel):
    chart: ChartData


class SplitOutput(WireModel):
    split_ref: ResourceId
    strategy: SplitStrategy
    seed: NonNegativeInt | None
    train_rows: PositiveInt
    test_rows: PositiveInt

    @model_validator(mode="after")
    def validate_seed(self) -> Self:
        if (self.strategy == "time") != (self.seed is None):
            raise ValueError("Time dùng seed=null; các strategy ngẫu nhiên cần seed.")
        return self


class TransformOutput(WireModel):
    changes_ref: ResourceId
    recipe_ref: ResourceId
    transformer_ref: ResourceId | None


class ComparisonOutput(WireModel):
    differences_ref: ResourceId


class PythonAnalysisOutput(WireModel):
    kind: Literal["analysis"]
    text: StrictStr
    tables: list[TableData]
    charts: list[ChartData]
    artifacts: list[Artifact]


class PythonTransformOutput(TransformOutput):
    kind: Literal["transformation"]


class PythonOutput(
    RootModel[
        Annotated[
            PythonAnalysisOutput | PythonTransformOutput,
            Field(discriminator="kind"),
        ]
    ]
):
    pass


class ExportOutput(WireModel):
    artifacts: list[Artifact]


class ToolOutput(
    RootModel[
        ProfileOutput | SchemaRecommendationOutput | StatisticsOutput | OutlierOutput
        | VisualizationOutput | SplitOutput | TransformOutput | ComparisonOutput
        | PythonAnalysisOutput | PythonTransformOutput | ExportOutput
    ]
):
    pass


# Danh mục schema không đăng ký hoặc cấp quyền thực thi tool.
TOOL_INPUT_MODELS = {
    "profile_data": ProfileDataInput,
    "recommend_schema": RecommendSchemaInput,
    "test_statistics": StatisticsInput,
    "detect_outliers": OutlierInput,
    "visualize_data": VisualizationInput,
    "split_data": SplitDataInput,
    "clean_data": CleanDataInput,
    "engineer_features": FeatureInput,
    "compare_versions": CompareVersionsInput,
    "execute_python": ExecutePythonInput,
    "export_results": ExportResultsInput,
}

TOOL_OUTPUT_MODELS = {
    "profile_data": ProfileOutput,
    "recommend_schema": SchemaRecommendationOutput,
    "test_statistics": StatisticsOutput,
    "detect_outliers": OutlierOutput,
    "visualize_data": VisualizationOutput,
    "split_data": SplitOutput,
    "clean_data": TransformOutput,
    "engineer_features": TransformOutput,
    "compare_versions": ComparisonOutput,
    "execute_python": PythonOutput,
    "export_results": ExportOutput,
}
