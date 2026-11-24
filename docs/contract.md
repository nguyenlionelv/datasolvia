# Contract

Tài liệu quy định giao diện hàm Data Science, hợp đồng tool, cấu trúc kết quả
và API của phiên bản đầu tiên. Các chữ ký và ví dụ mô tả yêu cầu triển khai;
việc đáp ứng hợp đồng phải được xác nhận bằng kiểm thử.

- Các bước/version trung gian không bắt buộc xuất CSV; `csv_artifact` có thể
  là `null`. Chỉ cung cấp download khi file thực tế đã tồn tại.
- Train/test là hai tập con và các artifact gắn với cùng một dataset version
  và một kết quả split; không tạo hai version hiện hành độc lập.
- Giao diện session/dataset/import run của SYS-03 được mô tả trong
  [nguồn OpenAPI SYS-03](../packages/contracts/sys-03.openapi.json).
  Nguồn này được quản lý riêng, không phải bản xuất từ FastAPI.
- Tham chiếu dữ liệu và input/output của 11 tool được quy định tại mục
  2.6–2.7; response danh sách version được quy định tại mục 4.8.

## 1. Cách gọi hàm DS

Các chữ ký dưới đây xác định giao diện bàn giao của SYS-01/DS-01.
Cơ sở: [quy ước bàn giao](handoff-contract.md) và [thiết kế hệ thống](system-design.md).

Hàm thuộc `ai-service/src/ai_service/processing/`. Tool và hạ tầng cung cấp dữ liệu,
gọi hàm trong môi trường Python được cấp, rồi đóng gói kết quả thành `ToolResult`.
Hàm DS không nhận đường dẫn file, `run_id`, HTTP request hoặc đối tượng Agent.

### 1.1. Kiểu dùng chung

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Literal, Protocol, TypeVar

from pandas import DataFrame
from plotly.graph_objects import Figure


Scalar = str | int | float | bool | None
T = TypeVar("T")


@dataclass(frozen=True)
class DSWarning:
    code: str
    message: str
    columns: list[str]


@dataclass(frozen=True)
class DSResult(Generic[T]):
    data: T
    metrics: dict[str, Scalar]
    warnings: list[DSWarning]


@dataclass(frozen=True)
class ProcessingStep:
    kind: Literal["cleaning", "feature"]
    operation: str
    columns: list[str]
    parameters: dict[str, object]


class FittedTransformer(Protocol):
    def transform(self, data: DataFrame) -> DataFrame:
        ...


@dataclass(frozen=True)
class ProfileData:
    columns: DataFrame
    distributions: dict[str, DataFrame]
    class_distribution: DataFrame | None


@dataclass(frozen=True)
class FigureData:
    figure: Figure
    summary: str
    source_rows: int
    used_rows: int
    sampling: dict[str, object]
    aggregation: dict[str, object]


@dataclass(frozen=True)
class SplitData:
    train: DataFrame
    test: DataFrame
    strategy: str
    seed: int | None


@dataclass(frozen=True)
class TransformData:
    frame: DataFrame
    transformer: FittedTransformer | None
    steps: list[ProcessingStep]
    learned_parameters: dict[str, object]
    changes: DataFrame
```

`DSResult` dùng nội bộ Python; tool chuyển bảng, figure và transformer thành JSON
hoặc mã tham chiếu sau khi lưu. `metrics` chứa số liệu do hàm tính, `warnings`
chứa cảnh báo có mã. `parameters` nhận tham số của từng operation; method,
operation và các giá trị hợp lệ phải tuân theo danh mục tại mục 2.7.

### 1.2. Profiling và gợi ý schema

```python
# processing/profiling.py
def profile_data(
    data: DataFrame,
    *,
    target: str | None = None,
) -> DSResult[ProfileData]:
    ...


# processing/schema.py
def recommend_schema(data: DataFrame) -> DSResult[DataFrame]:
    ...
```

- `ProfileData.columns`: tên cột, dtype, số/tỷ lệ missing và số giá trị phân biệt.
  `metrics`: `row_count`, `column_count`, `duplicate_rows`.
  `distributions` chứa bảng phân phối theo cột; `class_distribution` có khi chỉ định target.
- `recommend_schema` trả bảng `column`, `current_dtype`, `suggested_dtype`, `reason`.
  Chỉ trả gợi ý, không đổi kiểu dữ liệu.

### 1.3. Thống kê, outlier và biểu đồ

```python
# processing/statistics.py
def test_statistics(
    data: DataFrame,
    *,
    method: str,
    columns: list[str],
    parameters: dict[str, object],
) -> DSResult[DataFrame]:
    ...


# processing/outliers.py
def detect_outliers(
    data: DataFrame,
    *,
    method: str,
    columns: list[str],
    parameters: dict[str, object],
) -> DSResult[DataFrame]:
    ...


# processing/visualization.py
def create_figure(
    data: DataFrame,
    *,
    chart_type: str,
    columns: list[str],
    group_by: list[str],
    parameters: dict[str, object],
) -> DSResult[FigureData]:
    ...
```

- `test_statistics` trả bảng kết quả theo method: thống kê/tương quan, p-value
  khi có và số mẫu sử dụng. Điều kiện áp dụng chưa đạt phải được báo rõ.
- `detect_outliers` trả mã dòng, cột liên quan, cờ outlier và score/ngưỡng khi có;
  không tự xóa dòng. Tham số ngẫu nhiên phải ghi seed.
- `create_figure` trả figure Plotly, diễn giải, số dòng nguồn/đã dùng và cách
  lấy mẫu/tổng hợp. Tool phụ trách lưu figure JSON và ảnh.

### 1.4. Chia tập

```python
# processing/splitting.py
def split_data(
    data: DataFrame,
    *,
    target: str,
    strategy: Literal["random", "stratified", "group", "time"],
    test_size: float,
    seed: int,
    group_column: str | None = None,
    time_column: str | None = None,
) -> DSResult[SplitData]:
    ...
```

Train/test giữ target và mã dòng để truy ngược về dữ liệu đầu vào. Hai tập không
trùng mã dòng. Strategy theo nhóm/thời gian phải có cột tương ứng; trường hợp
không đủ mẫu phải báo lỗi. Không fit preprocessing tại bước này. Kết quả ghi
`seed=None` nếu strategy không dùng ngẫu nhiên.

### 1.5. Cleaning và feature engineering

```python
# processing/cleaning.py
def clean_data(
    data: DataFrame,
    step: ProcessingStep,
    *,
    target: str,
    id_columns: list[str],
    fit: bool = False,
    transformer: FittedTransformer | None = None,
) -> DSResult[TransformData]:
    ...


# processing/features.py
def engineer_features(
    data: DataFrame,
    step: ProcessingStep,
    *,
    target: str,
    id_columns: list[str],
    fit: bool = False,
    transformer: FittedTransformer | None = None,
) -> DSResult[TransformData]:
    ...
```

Mỗi lần gọi áp dụng một operation; `step.kind` phải khớp hàm. `fit=True` chỉ dùng
trên train và không nhận transformer đã fit. Với operation cần học tham số,
`fit=False` bắt buộc truyền transformer đã fit, không tự học lại. Operation
không cần fit có thể trả `transformer=None`.

`TransformData.frame` là dữ liệu mới, giữ đúng mã dòng và target. `changes` ghi
thay đổi trước/sau; `steps` và `learned_parameters` phục vụ giải thích/tái lập.
Không tự điền target, biến đổi ID thành feature hoặc loại mẫu test để tăng điểm.
Thao tác loại dòng phải nêu rõ trong recipe và báo mã dòng bị loại.

### 1.6. Pipeline fit/transform

```python
# processing/pipeline.py
def fit_pipeline(
    train: DataFrame,
    steps: list[ProcessingStep],
    *,
    target: str,
    id_columns: list[str],
    seed: int,
) -> DSResult[FittedTransformer]:
    ...


def transform_data(
    data: DataFrame,
    transformer: FittedTransformer,
) -> DSResult[TransformData]:
    ...
```

Pipeline lưu thứ tự bước, target/ID, schema, seed và tham số đã học. Transform
dùng lại đúng bộ xử lý, giữ tên/thứ tự feature và không fit lại. Chính sách với
category chưa gặp phải được khai báo trong bước encoding. Khi transform test
hoặc dữ liệu mới, không tự loại dòng; trường hợp không áp dụng được phải báo rõ.

### 1.7. Kiểm tra chất lượng và so sánh

```python
# processing/validation.py
def validate_data(
    data: DataFrame,
    *,
    target: str,
    id_columns: list[str],
    rules: dict[str, object],
) -> DSResult[DataFrame]:
    ...


def compare_data(
    before: DataFrame,
    after: DataFrame,
    *,
    target: str | None = None,
) -> DSResult[DataFrame]:
    ...
```

- `validate_data` trả bảng `rule`, `passed`, `severity`, `observed`, `expected`.
  Vi phạm chất lượng là kết quả kiểm tra, không mặc nhiên là lỗi thực thi.
  Chống leakage còn cần test fit/transform riêng; không suy ra chỉ từ một bảng.
- `compare_data` trả bảng khác biệt về schema, shape, missing và phân phối,
  kèm thông tin mất đi. Tool cung cấp hai bản dữ liệu cần so sánh.

### 1.8. Quy tắc chung và lỗi

- Không sửa DataFrame đầu vào hoặc giữ state mutable dùng chung giữa các lần gọi.
- Index là mã dòng nội bộ duy nhất do hệ thống cấp; bảo toàn qua xử lý, không reset
  tùy ý và không đưa vào feature. Target/ID không được dùng như feature.
- Dữ liệu test không được dùng để chọn phương pháp hoặc học tham số preprocessing.
- Sai cột, kiểu tham số hoặc điều kiện đầu vào: `ValueError`. Method/operation
  chưa hỗ trợ: `NotImplementedError`. Tool chuyển lỗi sang định dạng chung.
- Các class kết quả trong phần này là kiểu Python nội bộ. Hợp đồng tool nằm
  ở phần 2, API ở phần 4. Method/operation tuân theo mục 2.7; mỗi biến thể
  phải có fixture với đáp án để kiểm thử.

## 2. Hợp đồng gọi tool

Mỗi tool là một class, có `execute()` làm điểm gọi chính. Tool nhận tham số đã
được kiểm tra bằng schema và context do hệ thống cấp, gọi hàm DS qua executor,
rồi trả kết quả theo schema. Logic tính toán vẫn nằm trong `processing/`.

Phần này quy định cấu trúc chung. Schema tham số/kết quả chi tiết của từng
tool nằm tại mục 2.6–2.7. Ký hiệu `...` trong ví dụ biểu thị thân hàm được
lược bỏ, không phải phần triển khai chức năng.

### 2.1. Tham số Agent được truyền

```python
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileDataInput(ToolInput):
    version_ref: str
    split_ref: str | None = None
    partition: Literal["all", "train", "test"] = "all"
    target: str | None = None
```

Mỗi tool có schema đầu vào riêng, chỉ nhận các trường đã khai báo. Agent không
truyền DataFrame hoặc đường dẫn file. `version_ref` tham chiếu version đã công bố
hoặc candidate được tạo trong cùng run. Executor kiểm tra tham chiếu thuộc đúng
dataset và phạm vi được phép truy cập trước khi nạp dữ liệu.

Method, operation, cột và tham số phải khớp chức năng của tool và hợp đồng hàm DS.
Các giá trị được hỗ trợ phải được khai báo trong schema cụ thể, không nhận tên
hàm tùy ý để thực thi.

### 2.2. Context do hệ thống cấp

```python
Capability = Literal[
    "read_data",
    "create_artifact",
    "transform_data",
]


@dataclass(frozen=True)
class ToolContext:
    run_id: str
    tool_call_id: str
    operation_id: str
    dataset_id: str
    input_version_id: str
    expected_revision: int
    mode: Literal["analysis", "preparation"]
    capabilities: frozenset[Capability]
```

Context là dữ liệu nội bộ, không nằm trong schema tham số công bố cho Agent.
Các import và kiểu dùng chung như `dataclass`, `Literal`, `Generic`, `T`,
`Scalar` và `DSWarning` dùng lại từ phần 1.

- `input_version_id` cố định theo run, không bị thay bằng candidate trung gian.
- `tool_call_id` liên kết lần gọi với kết quả trả cho Agent. `operation_id` do
  hệ thống cấp và lưu trước thực thi; retry cùng thao tác dùng lại ID này.
  Cùng ID nhưng khác tham số bị từ chối, không thực hiện lại thao tác đã commit.
- `expected_revision` được đối chiếu trước khi công bố biến đổi; dữ liệu hiện
  hành đã đổi thì trả conflict, không ghi kết quả lên phiên bản mới.
- `analysis` tương ứng UN-01; `preparation` tương ứng UN-02. Agent không tự cấp
  capability hoặc đổi mode qua tham số tool.

### 2.3. Schema kết quả chung

```python
class ToolError(BaseModel):
    code: str
    message: str
    retryable: bool


class ToolResultBase(BaseModel):
    tool_name: str
    tool_call_id: str
    operation_id: str


class ToolSuccess(ToolResultBase, Generic[T]):
    status: Literal["success"]
    data: T
    metrics: dict[str, Scalar]
    warnings: list[DSWarning]
    artifact_refs: list[str]
    candidate_version_ref: str | None


class ToolFailure(ToolResultBase):
    status: Literal["error"]
    error: ToolError
```

`ToolResult` là tên gọi chung cho hai biến thể `ToolSuccess` và `ToolFailure`.
Tool trả đối tượng Pydantic; khi gửi cho Agent hoặc qua API, kết quả được
serialize thành JSON và phân biệt bằng `status`.

- `data` có model cụ thể theo từng tool, không trả dictionary tùy ý thay schema.
- `metrics` và `warnings` lấy từ kết quả DS đã được kiểm tra, không do LLM đoán.
- `artifact_refs` chứa mã tham chiếu file/bảng/biểu đồ đã được hệ thống xác thực.
- `candidate_version_ref` có giá trị khi tạo candidate dữ liệu; tool chỉ đọc
  trả `None`. Tạo candidate chưa đồng nghĩa đã commit hoặc sẵn sàng để train.
- Lỗi trả mã, nội dung đã loại bỏ secret/đường dẫn host và khả năng retry.
  Vi phạm chất lượng dữ liệu có thể là cảnh báo trong kết quả thành công,
  không mặc nhiên là lỗi thực thi.

DataFrame, figure và transformer chỉ tồn tại trong môi trường Python được cấp.
Tool chuyển chúng thành dữ liệu JSON phù hợp hoặc mã tham chiếu; không gửi
đối tượng Python hay joblib trực tiếp cho Agent. Bảng/figure lớn dùng tham chiếu
thay vì đưa toàn bộ vào ngữ cảnh LLM.

### 2.4. Class tool và hàm execute

Ví dụ `DataProfiler` trả tham chiếu đến các bảng từ `ProfileData` ở phần 1;
`metrics` chứa `row_count`, `column_count` và `duplicate_rows`.

```python
class ProfileOutput(BaseModel):
    columns_ref: str
    distribution_refs: dict[str, str]
    class_distribution_ref: str | None


class DataProfiler:
    name: str = "profile_data"
    required_capabilities: frozenset[Capability] = frozenset({"read_data"})

    def execute(
        self,
        arguments: ProfileDataInput,
        *,
        context: ToolContext,
    ) -> ToolSuccess[ProfileOutput] | ToolFailure:
        ...
```

Executor kiểm tra schema, capability và version trước khi gọi `execute()`.
Trong `execute()`, tool điều phối việc gọi `processing.profiling.profile_data`
qua executor, nhận kết quả DS và đóng gói thành `ToolSuccess[ProfileOutput]`.
Hệ thống kiểm tra schema đầu ra trước khi chuyển kết quả cho Agent.

Các tham chiếu bảng trong ví dụ là artifact của đúng run/version và được liệt kê
trong `artifact_refs`. Schema nội dung bảng dùng hợp đồng TableData ở mục 3.1.

### 2.5. Registry và quy tắc thực thi

- Registry đăng ký riêng từng tool bằng mã nguồn: tên duy nhất, class, schema
  vào/ra, capability cần thiết, timeout và giới hạn output. Agent không tự đăng ký tool.
- Tên tool công bố cho Agent dùng tên trong thiết kế hệ thống, ví dụ
  `profile_data`, `clean_data`, `compare_versions`; tên class dùng `DataProfiler`,
  `DataCleaner`, `DataComparator`.
- `read_data`/`create_artifact` không cấp quyền biến đổi dataset.
  `transform_data` chỉ được cấp trong UN-02. `PythonExecutor` cũng chịu kiểm tra
  quyền theo mode và luôn thực thi code sinh trong sandbox.
- Tool biến đổi trả candidate version và thông tin thay đổi. Bước finalize của
  hệ thống mới commit sau khi validator kiểm tra; tool không tự cập nhật con trỏ
  dữ liệu hiện hành.
- Tool không giữ DataFrame hoặc state mutable dùng chung giữa các lần gọi.
  Dependency như executor/storage được cung cấp khi triển khai, không đặt trong
  tham số Agent được truyền.
- Lỗi đầu vào, quyền, tham chiếu, thực thi hoặc output không hợp lệ được lớp có
  trách nhiệm chuyển thành `ToolFailure`. Không trả success mặc định khi chưa có
  xử lý thật; chỉ retry lỗi có thể khắc phục trong ngân sách của run.

### 2.6. Tham chiếu dữ liệu, split và kết quả biến đổi

Train/test dùng chung version. Các trường dưới đây xác định snapshot,
kết quả split và phạm vi dữ liệu mà tool sử dụng.

**DataSelection — dùng cho tool đọc dữ liệu:**

| Trường | Kiểu / mặc định | Quy tắc |
| --- | --- | --- |
| `version_ref` | ID bắt buộc | Chọn snapshot dữ liệu: version đã công bố hoặc candidate của cùng run. |
| `split_ref` | ID artifact hoặc `null`, mặc định `null` | Chọn bản ghi chia train/test (split manifest). |
| `partition` | `all\|train\|test`, mặc định `all` | `all` dùng toàn bộ version và không truyền `split_ref`; `train/test` bắt buộc có `split_ref`. |

Ví dụ: cùng `version_ref="v1"` và `split_ref="split-01"`, dùng
`partition="train"` để đọc tập train, `partition="test"` để đọc tập test.

Các trường này nằm trực tiếp trong input, không bọc thêm `data`.
`ProfileDataInput` ở mục 2.1 áp dụng các quy tắc của `DataSelection`.

**Bản ghi chia tập (split manifest):**

Là bản ghi do DataSplitter tạo, ghi **dòng nào thuộc train, dòng nào thuộc
test**, kèm dataset/version nguồn và các tham số chia thực tế: target,
strategy, tỷ lệ test, seed và cột nhóm/thời gian nếu có. Mã dòng là ID nội bộ,
không trở thành feature. Bản ghi bất biến được lưu thành JSON artifact;
tool trả `split_ref`, không gửi toàn bộ danh sách mã dòng cho LLM.

Hai tập phải rời nhau, bao phủ đầu vào hợp lệ và tuân thủ cách chia đã chọn
(nhóm/thời gian khi có). Không đủ điều kiện thì báo lỗi, không tự đổi strategy.
Tạo split không tạo version mới và chưa bắt buộc xuất `train.csv/test.csv`.
Schema lưu trữ nội bộ nằm ngoài phạm vi của hợp đồng tool.

**Quy tắc dùng chung:**

- Executor kiểm tra tham chiếu đúng dataset, lineage và quyền sử dụng;
  candidate chỉ dùng trong run tạo ra nó. `target`, ID và cột được bảo vệ
  lấy từ ngữ cảnh đã xác nhận; thiếu thông tin thì hỏi bổ sung.
- Với UN-02 chuẩn bị train: split trước khi chọn preprocessing hoặc fit.
  Chỉ dùng train để chọn/fit; test dùng cùng transformer, không fit lại hay
  dùng để điều chỉnh phương pháp. Agent không có cờ ghi đè quy tắc này.
  Transformer dùng lại phải được kiểm tra nguồn/schema; joblib chỉ nạp trong sandbox.
- Operation không cần fit dùng cùng quy tắc trên hai tập. Chỉ được loại dòng
  train và phải ghi lại mã dòng bị loại; giữ nguyên tập test.
- Mỗi call chỉ thực hiện operation được yêu cầu, tạo một candidate chung
  sau khi kiểm tra cả hai tập và schema/metadata. Một tập lỗi thì không trả
  thành công một phần. Khi đọc train, dùng các mã dòng còn tồn tại trong snapshot.
- Công bố candidate theo mục 5.2 của system design; current pointer ở version
  cuối. Không tạo hai current version cho train/test, không bắt buộc CSV trung gian.

**TransformOutput — dùng chung cho DataCleaner và FeatureGenerator:**

| Trường | Kiểu | Nội dung |
| --- | --- | --- |
| `changes_ref` | ID artifact | Bảng thay đổi trước/sau, gồm mã dòng bị loại khi có. |
| `recipe_ref` | ID artifact | Operation, tham số, phạm vi fit và thông tin tái lập thực tế. |
| `transformer_ref` | ID artifact hoặc `null` | Bộ xử lý đã fit; `null` nếu operation không cần. |

Candidate trả ở `ToolSuccess.candidate_version_ref`, không lặp trong `data`.
Tool biến đổi phải trả candidate hợp lệ kể cả khi số giá trị thay đổi bằng 0;
tool chỉ đọc, DataSplitter và DataExporter trả `candidate_version_ref=null`.
Các artifact trả về phải có thật, đúng phạm vi và nằm trong `artifact_refs`.
Không truyền DataFrame/Figure/transformer Python qua ToolResult; bảng lớn dùng
`TableData` hoặc artifact.

### 2.7. Danh mục input/output của 11 tool

Danh mục dưới đây quy định tên trường, biến thể method/operation và giá trị
mặc định. Chỉ đăng ký biến thể có hàm DS, test và giới hạn thực thi phù hợp.
Biến thể chưa được hiện thực phải báo lỗi chưa hỗ trợ, không trả success mặc định.

Quy ước chung:

- Trường ghi `?` được phép bỏ qua; mặc định được ghi cụ thể. Chỉ các trường
  khai báo nullable mới nhận `null`. Các trường khác là bắt buộc.
- ID là chuỗi không rỗng/toàn khoảng trắng, tối đa 128 ký tự. Tên cột giữ nguyên
  giá trị nguồn, phải tồn tại và không trùng trong danh sách yêu cầu.
- Input và các model `parameters` từ chối trường ngoài khai báo.
  `method/operation/chart_type` là discriminator chọn model cụ thể; không
  nhận một `dict[str, object]` tự do ở biên Agent.
- Bên trong Python, tool có thể chuyển model đã kiểm tra thành
  `ProcessingStep.parameters` để gọi chữ ký hàm DS hiện có. Cách dùng dict
  nội bộ đó không thay thế validation của tool input.
- `metrics/warnings/artifact_refs/candidate_version_ref` vẫn ở envelope
  `ToolSuccess`; bảng dưới mô tả riêng `data`. Lỗi dùng `ToolFailure`.
- Tham số chỉ đúng kiểu chưa đủ chứng minh dữ liệu đáp ứng giả định thống kê,
  chống leakage hoặc mục tiêu nghiệp vụ. Hàm DS/validator phải kiểm tra tiếp.

| Tool | Input | Model `data` trả về |
| --- | --- | --- |
| `profile_data` | `DataSelection`; `target?: string\|null=null`. | `ProfileOutput`: `columns_ref`, `distribution_refs`, `class_distribution_ref`. |
| `recommend_schema` | `DataSelection`. | `SchemaRecommendationOutput { recommendations_ref: ID }`. |
| `test_statistics` | `DataSelection`; `method`, `columns`, `parameters` theo mục 2.7.1. | `StatisticsOutput { results_ref: ID }`. |
| `detect_outliers` | `DataSelection`; `method`, `columns`, `parameters` theo mục 2.7.2. | `OutlierOutput { outliers_ref: ID }`. |
| `visualize_data` | `DataSelection`; `chart_type`, `columns`, `group_by?: list[string]=[]`, `parameters` theo mục 2.7.3. | `VisualizationOutput { chart: ChartData }`; một call tạo một chart. |
| `split_data` | `version_ref`; `strategy?: random\|stratified\|group\|time=stratified`; `test_size?: number=0.2`; `seed?: integer=42`; `group_column?: string\|null=null`; `time_column?: string\|null=null`. | `SplitOutput { split_ref: ID, strategy, seed: integer\|null, train_rows: integer, test_rows: integer }`. |
| `clean_data` | `version_ref`; `split_ref?: ID\|null=null`; `operation`, `columns`, `parameters`; `transformer_ref?: ID\|null=null`. | `TransformOutput` ở mục 2.6. |
| `engineer_features` | Cùng các trường với cleaning, discriminator/parameters theo mục 2.7.5. | `TransformOutput` ở mục 2.6. |
| `compare_versions` | `before_ref: ID`, `after_ref: ID`. | `ComparisonOutput { differences_ref: ID }`. |
| `execute_python` | `code: string`, `inputs: dict[alias, PythonInputRef]`, `output_kind: analysis\|transformation`. | `PythonAnalysisOutput\|PythonTransformOutput` theo mục 2.7.6. |
| `export_results` | `version_ref: ID`; `handoff: cleaned\|train_test`; `split_ref?: ID\|null=null`; `artifact_refs?: list[ID]=[]`; `report_text?: string=""`. | `ExportOutput { artifacts: list[Artifact] }`. |

`target` tùy chọn của profiling chỉ chọn cột để phân tích tỷ lệ lớp; không tự
xác nhận/ghi đè target nghiệp vụ. DataSplitter lấy target đã xác nhận từ ngữ
cảnh; với `group/time` phải có cột tương ứng đã xác nhận và không truyền cột
của strategy khác. `0 < test_size < 1`, seed không âm. Splitter không fit
preprocessing. Random/stratified dùng seed; group chọn ngẫu nhiên theo
nhóm với seed và không chia lẻ nhóm để đạt tỷ lệ dòng. Với group, test_size là
tỷ lệ nhóm dự kiến, còn tỷ lệ dòng thực phải ghi trong metrics. Time giữ thứ tự
thời gian đã xác nhận và không dùng ngẫu nhiên, nên ghi `seed=null` trong output.

`recommend_schema` trả bảng gồm `column/current_dtype/suggested_dtype/reason`;
bằng chứng hoặc rủi ro bổ sung nằm trong bảng/warnings, không áp dụng chuyển kiểu.
`outliers_ref` trỏ bảng mã dòng, cột, cờ và score/ngưỡng khi có; không xóa dòng.
`differences_ref` mô tả schema, shape, missing, phân phối và thông tin mất đi của
hai snapshot cùng dataset. Target dùng để so sánh được lấy từ metadata phù hợp.

#### 2.7.1. StatisticalTester

`parameters` là model ứng với `method`, kể cả khi chỉ chứa mặc định.
Mọi tỷ lệ `alpha` thỏa `0 < alpha < 1`; mặc định 0.05.
`nan_policy=omit` chỉ loại dòng thiếu khỏi phép tính đang xét, không sửa dataset;
phải báo số dòng nguồn/được dùng và cảnh báo khi ảnh hưởng đến kết luận.

| `method` | `columns` | Trường trong `parameters` |
| --- | --- | --- |
| `describe` | Ít nhất một cột. | `percentiles?: list[number]=[0.25,0.5,0.75]`; mỗi giá trị trong (0,1), tăng dần và không trùng. |
| `pearson` | Đúng hai cột số. | `alternative?: two-sided\|less\|greater=two-sided`; `nan_policy?: omit\|raise=omit`; `alpha?: number=0.05`. |
| `spearman` | Đúng hai cột số/thứ bậc phù hợp. | Cùng cấu trúc tham số với Pearson. |
| `chi_square` | Đúng hai cột phân loại; tạo bảng tần suất chéo. | `correction?: boolean=true`; `nan_policy?: omit\|raise=omit`; `alpha?: number=0.05`. |
| `welch_t` | `[value_column, group_column]`; cột giá trị là số, chọn đúng hai nhóm. | `groups: list[Scalar]` gồm hai nhãn khác nhau, không null; `alternative?: two-sided\|less\|greater=two-sided`; `nan_policy?: omit\|raise=omit`; `alpha?: number=0.05`. |

Bảng kết quả có tên method, cột/nhóm được so sánh, số mẫu được dùng, statistic/
coefficient và p-value khi áp dụng. Giả định, thiếu mẫu, hằng số, kiểu cột sai
hoặc bảng tần suất không hợp lệ phải được DS kiểm tra và báo rõ. Không suy ra
quan hệ nhân quả từ tương quan; không báo p-value cho method không có p-value.

#### 2.7.2. OutlierDetector

`columns` là danh sách cột số không rỗng. Không tự áp dụng kết quả phát hiện để
loại dữ liệu; các hành động biến đổi phải là call DataCleaner riêng.

| `method` | Model `parameters` |
| --- | --- |
| `iqr` | `factor?: number=1.5`, phải > 0. |
| `zscore` | `threshold?: number=3.0`, phải > 0; `ddof?: 0\|1=0`. |
| `isolation_forest` | `contamination?: auto\|number=auto`, số thuộc (0,0.5]; `n_estimators?: integer=100`, từ 1 đến 500; `seed?: integer=42`, không âm. |

Output giữ mã dòng nội bộ; với Isolation Forest dùng nhiều cột, cờ/score là
theo vector dòng, không giả thành một ngưỡng IQR của từng cột. Số outlier,
tỷ lệ và tham số thực dùng được ghi trong metrics/recipe phù hợp. Việc thực thi
phải tuân thủ các mặc định, giới hạn estimator và ngân sách sandbox;
khả năng đáp ứng phải được kiểm chứng bằng kiểm thử tài nguyên.

#### 2.7.3. Visualization

`columns` không trùng; `group_by` tối đa một cột cho V1. Không có
`chart_type` tùy ý hoặc code vẽ trong trường parameters. Các trường sampling
chỉ xuất hiện ở model chart tương ứng, không tự lấy mẫu mà thiếu metadata.

| `chart_type` | Cột / tham số riêng |
| --- | --- |
| `histogram` | Một cột số; `bins?: integer=30` (1..200); `normalization?: count\|percent=count`. |
| `box`, `violin` | Một cột số; `points?: none\|outliers=outliers`. |
| `scatter` | Đúng hai cột `[x,y]`; `max_points?: integer=5000` (1..5000); `seed?: integer=42`. |
| `bar` | `aggregation?: count\|sum\|mean=count`; count nhận một cột nhóm, sum/mean nhận `[category,value]`; `top_k?: integer=20` (1..100); `include_other?: boolean=true`. |
| `line` | Đúng hai cột `[x,y]`; `aggregation?: none\|sum\|mean=none`; `time_unit?: day\|week\|month\|null=null`. X được sắp tăng dần; time_unit chỉ dùng với cột thời gian và aggregation phù hợp. |
| `heatmap` | `kind: correlation\|missing`; correlation nhận 2..30 cột số, `method?: pearson\|spearman=pearson`; missing nhận 1..30 cột và `max_rows?: integer=1000` (1..1000), `seed?: integer=42`. Không truyền tham số của nhánh kia. |
| `scatter_matrix` | 2..10 cột số; `max_points?: integer=2000` (1..2000); `seed?: integer=42`. |

Nếu lấy mẫu vì vượt số điểm/dòng thì dùng seed đã ghi nhận, lưu rõ số dòng
nguồn/được dùng trong `sampling`. Tổng hợp histogram/bar/line và gộp nhóm
Other phải ghi trong `aggregation`; không gọi tổng hợp là sampling.
Tool lưu figure JSON và PNG/SVG thực đã kiểm tra, rồi trả `ChartData` có
tham chiếu. Nhiều biểu đồ cần nhiều call, tập hợp vào `RunResult.charts`.
Giới hạn chart/điểm trên áp dụng cho V1; không biểu thị kết quả benchmark hiệu năng.

#### 2.7.4. DataCleaner

`columns` là danh sách không rỗng. Target/ID không được sửa như feature.
Mỗi call có một `operation` và một model parameters tương ứng:

| `operation` | Model `parameters` |
| --- | --- |
| `drop_duplicates` | So trùng theo `columns`; `keep?: first\|last=first`. Không tự gộp các dòng có nhãn mâu thuẫn. |
| `fill_missing` | `strategy: mean\|median\|most_frequent\|constant`; chỉ constant có trường `value: Scalar` khác null. Mean/median yêu cầu cột số. |
| `convert_dtype` | `dtype: integer\|number\|string\|boolean\|datetime`; `datetime_format?: string\|null=null` chỉ dùng cho datetime. Giá trị không chuyển được báo lỗi, không âm thầm đổi thành missing. |
| `handle_outliers` | `action: clip\|drop_rows`; `method: iqr\|zscore`; IQR có `factor?: number=1.5` > 0, Z-score có `threshold?: number=3.0` > 0. |

Mean/median/most_frequent và ngưỡng outlier cần học tham số: phải có split hợp
lệ hoặc transformer đã fit được phép reuse, tuân theo mục 2.6. Constant và
chuyển kiểu không tự học thống kê. Cột dùng để nhận diện trùng có thể được đọc
theo ngữ cảnh, nhưng không sửa ID/target hoặc tự quyết định bỏ nhãn mâu thuẫn.
Sau split, operation loại dòng không được loại test. Mã dòng bị loại, số ô/
dòng/cột thay đổi và điều kiện không đạt được lưu trong changes/metrics/warnings.

#### 2.7.5. FeatureGenerator

Dùng cùng tham chiếu/split/transformer như DataCleaner. Không nhận chuỗi biểu
thức Python tùy ý; nhu cầu ngoài các biến thể đã đăng ký đi qua PythonExecutor
với quyền và sandbox tương ứng.

| `operation` | Model `parameters` |
| --- | --- |
| `one_hot` | `handle_unknown?: ignore\|error=ignore`; `drop?: none\|first\|if_binary=none`. Danh mục và tên feature học từ train. |
| `ordinal` | `categories: dict[column,list[Scalar]]` khai báo đủ các cột và thứ tự đã xác nhận; `handle_unknown?: error\|use_encoded_value=error`; chỉ nhánh use_encoded_value có `unknown_value: integer` không trùng mã category. |
| `scale` | `method: standard\|min_max\|robust`. Standard: `with_mean?: boolean=true`, `with_std?: boolean=true`. Min-max: `feature_range?: [number,number]=[0,1]`, min < max. Robust: `quantile_range?: [number,number]=[25,75]`, 0 < low < high < 100; `with_centering?: boolean=true`, `with_scaling?: boolean=true`. |
| `log_transform` | `base?: e\|10=e`; `offset?: number=0`. Mọi giá trị sau cộng offset phải > 0; không tự tìm offset từ test. |
| `binning` | `strategy: uniform\|quantile`; `n_bins?: integer=5` (2..20). Trả mã bin; biên bin được fit trên train và lưu trong transformer. |
| `numeric_feature` | Đúng hai cột; `formula: sum\|difference\|product\|ratio`; `output_column: string`; chỉ ratio có `zero_policy?: error\|missing=error`. |
| `datetime_features` | Cột datetime; `components: list[year\|month\|day\|day_of_week\|is_weekend]` không rỗng/trùng; `drop_original?: boolean=false`. |

Tên feature sinh ra phải xác định được từ recipe, không ghi đè cột đã có và
không dùng target/ID làm feature. Encoding/scaling/binning phải giữ tên/thứ tự
feature giữa train và test; chính sách category mới được ghi rõ. Một-hot nhiều
category có thể vượt số cột đầu vào: phải kiểm tra tài nguyên/output thực tế,
không tự coi giới hạn 100 cột CSV đầu vào là giới hạn feature sau biến đổi.

#### 2.7.6. PythonExecutor

`inputs` ánh xạ alias Python hợp lệ sang một trong hai model:
`DatasetBinding { kind: dataset, version_ref, split_ref?, partition? }`
(dùng quy tắc DataSelection), hoặc
`ArtifactBinding { kind: artifact, artifact_ref }`.
Alias khớp `[A-Za-z_][A-Za-z0-9_]{0,63}`, không là keyword Python, không bắt đầu
bằng `__` và không ghi đè tên do runner dành riêng. Alias không phải đường dẫn.
Artifact phải thuộc phạm vi được phép và chỉ được nạp trong sandbox theo loại
đã kiểm tra.

`output_kind` không cấp thêm quyền. Nhánh transformation chỉ được dùng khi
context có mode preparation và capability transform_data. Không có trường
request cho phép tắt validator, sửa database, chọn thư mục host hoặc nâng quyền.

| Output phân biệt bằng `kind` | Trường trong `data` |
| --- | --- |
| `PythonAnalysisOutput`, kind=`analysis` | `text: string`; `tables: list[TableData]`; `charts: list[ChartData]`; `artifacts: list[Artifact]`. Không có phần tử thì dùng `[]`; candidate chung bằng null. |
| `PythonTransformOutput`, kind=`transformation` | `changes_ref: ID`; `recipe_ref: ID`; `transformer_ref: ID\|null`. Candidate chung bắt buộc có và qua kiểm tra tương đương tool biến đổi. |

Sandbox có thể tạo DataFrame/Figure/file, nhưng runner/validator chuyển chúng
thành các schema/reference này trước khi trả ToolSuccess. Code không tự cấp
artifact/version ID hoặc commit version. Output kind thực phải khớp yêu cầu.
AST, thư viện, CPU/RAM, timeout, stdout/output và số lần retry giữ theo giới
hạn system-design; stderr/secret/đường dẫn host không được trả thô.

#### 2.7.7. DataExporter và quy tắc bàn giao

- `handoff=cleaned`: xuất CSV đã xử lý; không tự gắn nhãn ready cho mọi mô hình.
- `handoff=train_test`: bắt buộc có split tương thích; xuất đúng train/test từ
  version được chọn và manifest, không chia lại hoặc fit lại khi export.
- Bộ bàn giao theo mục đích gồm CSV, `report.md`, `recipe.json`, `pipeline.py`,
  schema/nhãn (`schema.json`) và `preprocessor.joblib` khi có bộ xử lý
  đã fit. Report kèm ảnh chart khi có. Không tạo transformer giả cho operation
  không cần fit; ghi rõ thành phần không áp dụng.
- `report_text` là phần giải thích bổ sung; các số liệu, thao tác, tham số và
  điều kiện bàn giao phải đối chiếu metadata/metrics đã xác thực.
- Output `artifacts` chỉ chứa file thật đã kiểm tra. Common `artifact_refs`
  chứa ID của các artifact output. Các file train/test có cùng
  `dataset_version_id`; khác `artifact_id/filename`.
- DataExporter chỉ đóng gói và tạo artifact; không tự cleaning/feature engineering,
  commit version hoặc tự quyết định readiness. Finalizer/validator chịu trách
  nhiệm công bố dữ liệu và trạng thái cuối.
- Version trung gian có thể chỉ có dữ liệu làm việc và recipe/metadata cần thiết.
  Không bắt buộc chạy DataExporter hoặc tạo CSV ở từng bước.

#### 2.7.8. Ví dụ lời gọi và kết quả

Các ID và số liệu dưới đây là dữ liệu minh họa, không phải kết quả thực nghiệm.
Trước khi nghiệm thu, bên DS phải cung cấp fixture có đáp án và kiểm chứng
các biến thể trong danh mục.

Lời gọi OutlierDetector; context được hệ thống truyền riêng:

```json
{
  "version_ref": "version-001",
  "split_ref": null,
  "partition": "all",
  "method": "iqr",
  "columns": ["income"],
  "parameters": {"factor": 1.5}
}
```

Kết quả DataSplitter minh họa với 10 dòng, train 8/test 2:

```json
{
  "tool_name": "split_data",
  "tool_call_id": "call-001",
  "operation_id": "operation-001",
  "status": "success",
  "data": {
    "split_ref": "artifact-split-001",
    "strategy": "stratified",
    "seed": 42,
    "train_rows": 8,
    "test_rows": 2
  },
  "metrics": {"overlap_rows": 0},
  "warnings": [],
  "artifact_refs": ["artifact-split-001"],
  "candidate_version_ref": null
}
```

Lời gọi FeatureGenerator fit/reuse nội bộ theo split; Agent không truyền fit
hoặc target để thay đổi các ràng buộc:

```json
{
  "version_ref": "version-001",
  "split_ref": "artifact-split-001",
  "operation": "scale",
  "columns": ["income"],
  "parameters": {
    "method": "standard",
    "with_mean": true,
    "with_std": true
  },
  "transformer_ref": null
}
```

Ví dụ lỗi dùng cùng envelope cho mọi tool; không đính kèm output thành công:

```json
{
  "tool_name": "engineer_features",
  "tool_call_id": "call-002",
  "operation_id": "operation-002",
  "status": "error",
  "error": {
    "code": "INVALID_REFERENCE",
    "message": "Tham chiếu dữ liệu không thuộc phạm vi được phép.",
    "retryable": false
  }
}
```

## 3. Định dạng kết quả

`ToolResult` là kết quả của một lần gọi tool. Agent tổng hợp các kết quả đã được
kiểm tra thành `RunResult`; hệ thống gắn trạng thái và định danh để tạo
`RunResponse` trả qua backend cho frontend.

Các model dưới đây dùng lại `BaseModel`, `Literal`, `Scalar`, `DSWarning` và
`ToolError` từ các phần trước. Đây là hợp đồng định dạng, chưa phải code API đã
triển khai. Nội dung bảng/biểu đồ/file phải khớp run và version được tham chiếu.

### 3.1. Bảng dữ liệu

```python
class TableColumn(BaseModel):
    name: str  # Tên cột, cũng là khóa trong từng phần tử của rows.
    dtype: str  # Kiểu dữ liệu để frontend định dạng và hiển thị ô.


class TableData(BaseModel):
    table_id: str  # Định danh bảng để giao diện tham chiếu riêng từng bảng.
    dataset_version_id: str  # Phiên bản dữ liệu được dùng để tạo bảng.
    title: str  # Tiêu đề hiển thị phía trên bảng.
    columns: list[TableColumn]  # Danh sách cột theo đúng thứ tự hiển thị.
    rows: list[dict[str, Scalar]]  # Các dòng xem trước đã giới hạn số lượng.
    total_rows: int  # Tổng số dòng của bảng kết quả, gồm cả phần chưa tải.
    artifact_ref: str | None  # Mã artifact chứa bảng đầy đủ, nếu đã lưu.
    sampling: dict[str, Scalar]  # Cách lấy mẫu và số dòng nguồn/đã dùng; {} nếu không lấy mẫu.
    offset: int | None  # Vị trí bắt đầu trang, tính từ 0; None nếu không phân trang.
    limit: int | None  # Số dòng tối đa mỗi trang; None nếu không phân trang.
```

`rows` chỉ chứa preview có giới hạn hoặc trang hiện tại; có thể là `[]` nếu chỉ
trả tham chiếu. Bảng có nội dung phải có preview hoặc `artifact_ref` để đọc dữ
liệu. Mỗi dòng có khóa khớp `columns`; giá trị thiếu dùng `None`. Ngày/giờ được
chuyển thành chuỗi thống nhất trước khi trả JSON, không gửi NaN/Infinity.

`total_rows` là kích thước bảng kết quả, không mặc nhiên bằng số dòng dataset
gốc. `sampling` mô tả việc lấy mẫu dữ liệu nguồn; `offset`/`limit` mô tả phân
trang bảng kết quả. Hai trường phân trang cùng có giá trị hoặc cùng là `None`.

### 3.2. Biểu đồ

```python
class ChartData(BaseModel):
    chart_id: str  # Định danh riêng để mở hoặc cập nhật đúng biểu đồ.
    dataset_version_id: str  # Phiên bản dữ liệu nguồn của biểu đồ.
    title: str  # Tiêu đề biểu đồ trên giao diện và báo cáo.
    summary: str  # Diễn giải ngắn dựa trên số liệu đã được kiểm tra.
    columns: list[str]  # Các cột dữ liệu được dùng để vẽ.
    group_by: list[str]  # Các cột phân nhóm; [] nếu không chia nhóm.
    figure_json_ref: str  # Mã artifact chứa figure JSON để frontend tải và dựng Plotly.
    image_artifact_ids: list[str]  # Mã các ảnh PNG/SVG của cùng biểu đồ.
    sampling: dict[str, Scalar]  # Cách lấy mẫu và số dòng nguồn/đã dùng; {} nếu không lấy mẫu.
    aggregation: dict[str, Scalar]  # Cách tổng hợp số liệu trước khi vẽ; {} nếu không tổng hợp.
```

Frontend tải figure JSON qua backend theo tham chiếu, không nhận đối tượng
Python `Figure`. Biểu đồ phải ghi rõ nguồn dữ liệu, lấy mẫu và tổng hợp khi có.
Ảnh PNG dùng để preview; PNG/SVG dùng cho download hoặc báo cáo. SVG được tải
dưới dạng attachment với MIME cố định và `nosniff`.

### 3.3. File kết quả

```python
class Artifact(BaseModel):
    artifact_id: str  # Mã file để hệ thống tra cứu, không phải đường dẫn filesystem.
    run_id: str  # Tác vụ đã tạo ra file này.
    dataset_version_id: str  # Phiên bản dữ liệu mà file gắn với.
    kind: str  # Loại nội dung: dữ liệu, báo cáo, recipe, pipeline, transformer hoặc ảnh.
    filename: str  # Tên file hiển thị và dùng khi tải xuống.
    mime_type: str  # Kiểu nội dung để backend phục vụ file đúng định dạng.
    size_bytes: int  # Kích thước file để hiển thị và kiểm tra giới hạn.
    sha256: str  # Hash nội dung phục vụ đối chiếu tính toàn vẹn và tái lập.
    download_url: str  # URL do hệ thống tạo, tải file qua API của backend.
```

Artifact mô tả CSV, bảng, figure JSON, báo cáo, recipe, pipeline, transformer
hoặc ảnh đã lưu và được xác thực. Không trả đường dẫn host. Transformer/joblib
chỉ được nạp trong sandbox. `kind` là chuỗi mô tả loại artifact, không phải
enum đóng; ví dụ giá trị được trình bày tại mục 4.8.5.

### 3.4. Nội dung tổng hợp

```python
class RunResult(BaseModel):
    text: str  # Câu trả lời chính bằng ngôn ngữ tự nhiên, có thể dùng markdown.
    metrics: dict[str, Scalar]  # Các chỉ số tổng hợp có ý nghĩa ở cấp tác vụ.
    tables: list[TableData]  # Không, một hoặc nhiều bảng kết quả.
    charts: list[ChartData]  # Không, một hoặc nhiều biểu đồ trong cùng tác vụ.
    artifacts: list[Artifact]  # Danh sách file kết quả để frontend hiển thị/tải xuống.
    warnings: list[DSWarning]  # Cảnh báo và hạn chế cần thông báo cho người dùng.
    suggested_next_steps: list[str]  # Gợi ý tiếp theo, không tự động cho phép thực thi.
```

UN-01 có thể trả nhiều biểu đồ, ví dụ phân phối tuổi, tỷ lệ lớp và tương quan.
Agent có thể gọi visualization nhiều lần rồi tập hợp kết quả vào `charts` theo
thứ tự hiển thị. Mỗi biểu đồ có `chart_id`, tiêu đề và diễn giải riêng. Tương tự,
`tables` và `artifacts` hỗ trợ nhiều phần tử; không có nội dung thì dùng `[]`.

`text` giải thích dựa trên số liệu/artifact đã kiểm tra; không suy đoán số liệu
hoặc lợi ích chưa đo. `metrics` không tự động gộp mọi dictionary metrics từ tool:
hệ thống chọn chỉ số có ý nghĩa ở cấp tác vụ và giữ rõ cách tính. Frontend xử lý
markdown an toàn, không render HTML/JavaScript tùy ý từ LLM.

### 3.5. Gói phản hồi của tác vụ

```python
class PendingInput(BaseModel):
    question_id: str  # Nhận diện đúng câu hỏi hiện tại đang chờ trả lời.
    question: str  # Nội dung cần người dùng bổ sung để tiếp tục tác vụ.


class RunResponse(BaseModel):
    session_id: str  # Phiên hội thoại sở hữu tác vụ.
    run_id: str  # Định danh để theo dõi, lấy kết quả hoặc hủy tác vụ.
    # Trạng thái thực thi; phản ánh dữ liệu đã lưu của hệ thống, không do LLM tự khai báo.
    status: Literal[
        "queued",
        "running",
        "waiting_input",
        "succeeded",
        "failed",
        "cancelled",
    ]
    input_version_id: str | None  # Phiên bản đầu vào; None nếu nhập dữ liệu chưa tạo version.
    output_version_id: str | None  # Version đã công bố sau finalize; None nếu không tạo version.
    # Mức sẵn sàng của dữ liệu để train, tách biệt với trạng thái thực thi.
    readiness: Literal[
        "ready",
        "needs_attention",
        "not_applicable",
    ]
    result: RunResult | None  # Kết quả cuối đã finalize; None khi chưa thành công.
    error: ToolError | None  # Lỗi cấp tác vụ với code/message/retryable; None nếu không lỗi.
    pending_input: PendingInput | None  # Câu hỏi đang chờ; chỉ có khi waiting_input.
```

- `queued`, `running`, `waiting_input`: `result=None`, `error=None`,
  `output_version_id=None` và `readiness="not_applicable"`.
- `waiting_input` có `pending_input`; tất cả trạng thái khác dùng
  `pending_input=None`. GET trạng thái phải trả được câu hỏi đang chờ ngay cả
  khi frontend tải lại trang hoặc bỏ lỡ sự kiện SSE.
- `succeeded`: có `result`, không có `error`. Chỉ công bố sau khi finalize hoàn
  tất; UN-02 có biến đổi phải commit thành công trước khi trả version đầu ra.
- `failed`: có `error`, `result=None`, `output_version_id=None` và
  `readiness="not_applicable"`. Không công bố candidate chưa hoàn tất như dữ liệu
  đã commit; lỗi/hủy trước hoàn tất không thay đổi bản dữ liệu hiện hành.
- `cancelled`: `result=None`, `error=None`, `output_version_id=None` và
  `readiness="not_applicable"`. Hủy sau khi đã finalize không đổi trạng thái cuối
  hoặc hủy bỏ kết quả đã commit.
- UN-01 dùng `readiness="not_applicable"`, `output_version_id=None`; phân tích và
  tạo chart/report không tạo phiên bản dữ liệu đã biến đổi.
- UN-02 có thể `succeeded` với `readiness="needs_attention"` khi xử lý hợp lệ
  nhưng dữ liệu còn hạn chế. Chỉ báo `ready` khi mọi tiêu chí bàn giao áp dụng đều đạt.
- Run nhập CSV thành công công bố version đầu tiên trong `output_version_id`,
  `input_version_id=None` và `readiness="not_applicable"`.

Các schema này quy định hình dạng kết quả. Endpoint, HTTP status và sự kiện SSE
cập nhật tiến độ nằm trong phần 4.

## 4. API Contract

API nhận yêu cầu người dùng và quản lý vòng đời tác vụ. Chỉ một endpoint
`POST /sessions/{session_id}/messages` khởi chạy Agent; các tool được Agent gọi
bên trong loop qua `execute()`, không có endpoint HTTP riêng cho từng tool.
Upload, theo dõi, bổ sung thông tin, hủy, version và download là các API hỗ trợ.

Phần này quy định endpoint, request/response và hành vi API. Metadata
session/dataset/import run của SYS-03 tuân theo nguồn OpenAPI được dẫn ở đầu
tài liệu. Danh sách version và quy tắc phân trang được quy định tại mục 4.8.
Việc triển khai endpoint phải được kiểm chứng độc lập với đặc tả.

### 4.1. Quy ước giao tiếp

```text
Frontend → Node.js: /api/v1/...
Node.js → FastAPI:  /internal/v1/...
```

- Hai phía dùng cùng resource contract. Node.js kiểm tra request và chuyển tiếp;
  AI Service sở hữu session, dataset, run, version và artifact.
- Request/response thông thường dùng JSON. Upload dùng `multipart/form-data`;
  SSE dùng `text/event-stream`; download trả nội dung file theo MIME đã lưu.
- `X-Request-ID` được truyền xuyên suốt hai dịch vụ và trả về để đối chiếu log.
- Các POST tạo/thay đổi tài nguyên dùng `Idempotency-Key`, được Node.js giữ
  nguyên khi chuyển tiếp. Gửi lại cùng key và nội dung nhận lại kết quả tiếp nhận
  đã lưu, không tạo thao tác mới. Cùng key nhưng khác nội dung trả `409`.
- `Idempotency-Key` bảo vệ request HTTP; `operation_id` ở phần 2 nhận diện thao
  tác tool bên trong run. Hai định danh phục vụ hai cấp thực thi khác nhau.
- Schema request từ bên ngoài từ chối trường không khai báo và kiểm tra chuỗi
  không rỗng, ID, cột và các giới hạn tại điểm tiếp nhận. Kiểm tra quan hệ giữa
  session/dataset/version/run/artifact trước khi truy cập dữ liệu.

### 4.2. Danh sách endpoint

Các đường dẫn dưới đây đặt sau `/api/v1` hoặc `/internal/v1` tương ứng.

| Method | Endpoint | Đầu vào | Phản hồi thành công |
| --- | --- | --- | --- |
| POST | `/sessions` | `dataset_id` tùy chọn để mở phiên trên dataset có sẵn | `201`: thông tin session |
| GET | `/sessions/{session_id}` | ID trên path | `200`: thông tin session |
| DELETE | `/sessions/{session_id}` | ID trên path | `204`: đã xóa; `409` nếu còn run chưa kết thúc |
| POST | `/datasets` | Multipart: `file` CSV và `session_id` | `202`: `UploadAccepted` |
| GET | `/datasets/{dataset_id}` | ID và tham số preview/phân trang | `200`: trạng thái nhập, metadata, schema/preview khi sẵn sàng |
| POST | `/sessions/{session_id}/messages` | `CreateMessageRequest` | `202`: `RunAccepted` |
| GET | `/runs/{run_id}` | ID trên path | `200`: `RunResponse` |
| GET | `/runs/{run_id}/events` | ID; `Last-Event-ID` khi kết nối lại | `200`: luồng SSE |
| POST | `/runs/{run_id}/input` | `SubmitInputRequest` | `202`: `RunAccepted` của cùng run |
| POST | `/runs/{run_id}/cancel` | ID trên path, không cần body | `200/202`: `RunResponse` hiện tại |
| GET | `/datasets/{dataset_id}/versions` | ID và tham số phân trang | `200`: danh sách version đã công bố |
| POST | `/datasets/{dataset_id}/restore` | `RestoreVersionRequest` | `200`: dataset ID, version hiện hành và revision mới |
| GET | `/artifacts/{artifact_id}` | ID trên path | `200`: nội dung file theo MIME |

Upload kiểm tra giới hạn bytes trước khi tiếp nhận; tác vụ nhập kiểm tra CSV,
số dòng/cột trong môi trường có giới hạn tài nguyên. Giới hạn phiên bản đầu:
10 MB, 50.000 dòng, 100 cột. `202` chỉ xác nhận đã tạo run nhập dữ liệu; dataset
chỉ sẵn sàng sau khi kiểm tra hợp lệ và công bố version đầu tiên.

Restore chỉ đổi `current_version_id` và tăng revision, không sửa nội dung version
cũ. `version_id` phải là version đã công bố của đúng dataset; revision không
khớp trả `409`. Trước khi xóa session có run chưa kết thúc, phải hủy và chờ run
kết thúc; không xóa dữ liệu đang được worker sử dụng.

### 4.3. Tạo tác vụ và phản hồi tiếp nhận

```python
class CreateMessageRequest(BaseModel):
    text: str  # Câu hỏi hoặc yêu cầu của người dùng, không được rỗng.
    dataset_id: str  # Dataset đã nhập hợp lệ cần làm việc.
    input_version_id: str  # Version người dùng đang xem và muốn dùng làm đầu vào.
    expected_revision: int  # Revision frontend đang biết để phát hiện xung đột.
    mode: Literal["analysis", "preparation"]  # UN-01 hoặc UN-02 theo yêu cầu người dùng.


class RunAccepted(BaseModel):
    session_id: str  # Phiên sở hữu tác vụ.
    run_id: str  # Dùng để GET trạng thái hoặc mở SSE ngay sau khi tiếp nhận.


class UploadAccepted(RunAccepted):
    dataset_id: str  # Dataset đã được cấp ID nhưng có thể chưa nhập xong.


class RestoreVersionRequest(BaseModel):
    version_id: str  # Version đã công bố cần chọn làm bản hiện hành.
    expected_revision: int  # Revision cần khớp trước khi đổi con trỏ version.
```

Server kiểm tra dataset/version/revision, lưu run bền vững rồi trả `202`, không
chờ Agent chạy xong trong HTTP request. Run giữ nguyên input version/revision
đã nhận. Hệ thống cấp capability tương ứng với mode; LLM không tự nâng quyền.

Frontend lấy trạng thái/kết quả bằng `GET /runs/{run_id}` và theo dõi tiến độ
bằng SSE. Mất kết nối hoặc gửi lại request cùng idempotency key không tạo thêm
run. Key mới được coi là yêu cầu mới, không phải cách retry một yêu cầu cũ.

### 4.4. Bổ sung thông tin và hủy

```python
class SubmitInputRequest(BaseModel):
    question_id: str  # Phải khớp PendingInput.question_id hiện tại của run.
    answer: str  # Nội dung người dùng bổ sung, không được rỗng.
```

- Khi thiếu thông tin, run chuyển `waiting_input`, lưu `PendingInput` của phần 3
  và nhả worker. Đây là làm rõ đầu vào, không phải phê duyệt từng bước xử lý.
- POST input hợp lệ lưu câu trả lời và chuyển cùng run về `queued`, tiếp tục
  cùng thread/checkpoint. Kiểm tra lại version/revision trước khi tiếp tục;
  không âm thầm chuyển sang dữ liệu mới nếu dữ liệu đã thay đổi.
- Question ID không khớp hoặc run không ở trạng thái phù hợp trả `409`.
  Gửi lại cùng request/idempotency key không thêm câu trả lời hoặc enqueue hai lần.
- Cancel run đang chạy có thể trả `202` với trạng thái còn `running`, vì worker
  cần thời gian dừng. Frontend tiếp tục theo dõi và chỉ báo đã hủy khi nhận
  `cancelled`; không suy ra từ việc HTTP request cancel thành công.
- Nếu đã hủy xong hoặc run đã finalize, trả `200` với trạng thái cuối hiện có.
  Cancel không đổi run đã hoàn tất thành `cancelled` và không rollback kết quả
  đã commit. Trong trường hợp cancel và finalize xảy ra đồng thời, trạng thái
  cuối được quyết định theo dữ liệu hệ thống đã lưu.

### 4.5. Sự kiện SSE

```python
class SSEEvent(BaseModel, Generic[T]):
    event_id: str  # ID có thứ tự do server cấp, dùng nhận tiếp khi kết nối lại.
    run_id: str  # Run phát sinh sự kiện.
    # Loại sự kiện quyết định schema cụ thể của payload theo bảng bên dưới.
    type: Literal[
        "status",
        "text_delta",
        "tool_result",
        "chart_ready",
        "artifact_ready",
        "input_required",
        "error",
        "done",
    ]
    payload: T  # Dữ liệu đã kiểm tra theo schema của loại sự kiện.
```

| Type | Payload |
| --- | --- |
| `status` | Trạng thái run hiện tại, cùng tập giá trị như `RunResponse.status` |
| `text_delta` | `text`: đoạn văn bản mới được sinh |
| `tool_result` | Kết quả tool công khai theo schema phần 2, đã giới hạn dung lượng |
| `chart_ready` | `ChartData` với tham chiếu đã xác thực và có thể tải |
| `artifact_ready` | `Artifact` của file đã xác thực và có thể tải |
| `input_required` | `PendingInput` |
| `error` | `ToolError` đã loại bỏ thông tin nhạy cảm |
| `done` | `RunResponse` cuối với status `succeeded`, `failed` hoặc `cancelled` |

Mỗi loại phải được gắn với payload model cụ thể khi triển khai; generic `T`
không cho phép bỏ qua việc kiểm tra cặp type/payload. Trên đường truyền SSE,
trường `id` dùng `event_id`, trường `event` dùng `type`, trường `data` chứa JSON
của envelope. Thứ tự và ID sự kiện được lưu để phục vụ reconnect.

- `text_delta` là nội dung tạm thời; câu trả lời cuối lấy từ
  `RunResponse.result.text`, không coi stream tạm là bằng chứng đã hoàn tất.
- Frontend nhận tiếp bằng `Last-Event-ID`; server phát lại các sự kiện sau ID
  đó. Frontend đối chiếu `event_id` để không hiển thị trùng khi reconnect.
- Reconnect không tạo job mới; mất kết nối không tự hủy run. Node.js relay SSE
  có backpressure và không thay đổi event ID hoặc payload.
- `error` không tự thay thế trạng thái cuối; frontend xác nhận kết thúc qua
  `done` hoặc GET run. `done` không đồng nghĩa thành công.
- Chart/file xuất hiện khi run đang chạy là kết quả trung gian. Chúng không
  chứng minh dataset đã commit hoặc sẵn sàng train; kết quả cuối theo phần 3.

### 4.6. Lỗi API và HTTP status

```python
class APIErrorResponse(BaseModel):
    request_id: str  # Định danh để người dùng/hệ thống đối chiếu log.
    error: ToolError  # code, message và retryable theo cùng cấu trúc lỗi phần 2.
```

| HTTP status | Ý nghĩa |
| --- | --- |
| `400/422` | Request sai định dạng hoặc tham số không hợp lệ |
| `403` | Thao tác bị chính sách/quyền thực thi từ chối khi tiếp nhận |
| `404` | Không tìm thấy tài nguyên trong phạm vi truy cập |
| `409` | Xung đột revision, trạng thái, question ID hoặc idempotency key |
| `413/415` | File quá lớn hoặc định dạng không được hỗ trợ |
| `500` | Lỗi nội bộ khi xử lý HTTP request |
| `502/503/504` | Dịch vụ phụ thuộc lỗi, không sẵn sàng hoặc quá thời gian chờ |

HTTP status phản ánh việc xử lý request HTTP. Sau khi đã trả `202`, lỗi Agent,
tool hoặc kiểm tra CSV được lưu vào run: GET run vẫn trả `200`, nhưng nội dung
có `status="failed"` và `error`. Không đổi lỗi của tác vụ nền thành lỗi HTTP của
một request GET trạng thái hợp lệ. `retryable` không cấp phép retry vô hạn hoặc
gửi lại POST bằng key mới.

### 4.7. Nguồn schema và sinh kiểu dùng chung

Pydantic/OpenAPI là nguồn chuẩn cho request/response và các payload SSE cụ thể.
Schema nghiệp vụ phải được đưa vào OpenAPI khi triển khai, không chỉ xuất route
health. Frontend/backend dùng JSON Schema và kiểu TypeScript được sinh vào
`packages/contracts`, không tự viết lại DTO cùng ý nghĩa.

`scripts/export_openapi.py` và `scripts/generate_contracts.mjs` thực hiện xuất
schema và sinh kiểu. Kết quả sinh phải được kiểm tra tính tương thích với hợp đồng.
Thay đổi hợp đồng phải cập nhật schema, ví dụ và kiểm tra liên quan trước khi
phần gọi tích hợp. Việc thêm một tool nội bộ không tự yêu cầu thêm endpoint HTTP.

### 4.8. Danh sách version, CSV và train/test artifact

Phần này quy định cách liệt kê version, tham chiếu CSV và quản lý artifact
train/test. CSV trung gian không bắt buộc; train/test dùng chung version.

#### 4.8.1. Request, thứ tự và phân trang

`GET /datasets/{dataset_id}/versions?offset=0&limit=20` trả HTTP 200 với
`VersionListResponse`. Query chỉ có:

| Trường | Kiểu | Mặc định / ràng buộc |
| --- | --- | --- |
| `offset` | integer | 0; không âm. |
| `limit` | integer | 20; từ 1 đến 100. |

- Trả mọi version **đã công bố**, kể cả version trung gian đã được commit khi
  finalize; không trả candidate/staging chưa công bố. Không bắt buộc có CSV.
- Thứ tự `version_number DESC`. Số này được server cấp tăng dần trong dataset,
  không tái sử dụng sau restore và không suy ra bằng cách phân tích chuỗi ID.
- `total` chỉ đếm version; CSV gốc không phải version 0 và không nằm trong items.
  Offset vượt tổng số version trả items rỗng, vẫn giữ metadata của response.
- Đọc current pointer, revision, tổng số và items trên một snapshot database
  nhất quán. Nếu revision khác giữa các lần phân trang, client tải lại từ đầu
  để tránh gộp các trang thuộc hai trạng thái. GET không thay đổi revision.
- Dataset không tồn tại/không thuộc phạm vi truy cập trả 404. Dataset chưa nhập
  hợp lệ/chưa có version đầu tiên trả 409 `DATASET_NOT_READY`. Query không hợp
  lệ trả 422 theo `APIErrorResponse`.

#### 4.8.2. Response và metadata version

**VersionListResponse:**

| Trường | Kiểu | Nội dung |
| --- | --- | --- |
| `dataset_id` | ID | Dataset được truy vấn. |
| `current_version_id` | ID | Version hiện hành, không null vì API này yêu cầu dataset đã sẵn sàng. |
| `revision` | integer >= 0 | Revision đọc cùng snapshot với danh sách. |
| `original_artifact` | `Artifact` | CSV upload nguyên bản; metadata liên kết với run nhập và version đầu tiên. |
| `items` | list[`VersionSummary`] | Các version của trang hiện tại. |
| `total` | integer >= 1 | Tổng số version đã công bố; có thể lớn hơn độ dài items. |
| `offset` | integer >= 0 | Offset đã áp dụng. |
| `limit` | integer 1..100 | Limit đã áp dụng. |

**VersionSummary:**

| Trường | Kiểu | Nội dung |
| --- | --- | --- |
| `version_id` | ID | Định danh version bất biến. |
| `parent_version_id` | ID hoặc `null` | Version cha; null cho version nhập đầu tiên. |
| `version_number` | integer >= 1 | Số hiển thị v1, v2... trong dataset. |
| `created_at` | datetime UTC ISO 8601 | Thời điểm công bố; ví dụ `2026-11-24T08:30:00Z`. |
| `created_by_run_id` | ID | Run tạo version; restore không thay giá trị này. |
| `summary` | string | Mô tả ngắn dựa trên operation/recipe đã thực hiện. |
| `row_count`, `column_count` | integer >= 0 | Shape của toàn bộ snapshot version, không phải số dòng của từng CSV split. |
| `csv_artifact` | `Artifact\|null` | CSV toàn bộ snapshot nếu đã xuất; null nếu chưa có file. |

Không trả `is_current` trùng lặp: client đối chiếu version_id với
current_version_id. Revision là bộ đếm kiểm soát cập nhật dataset, không phải
version_number. Một transaction có thể công bố nhiều version trung gian và
chỉ đổi current pointer đến version cuối.

#### 4.8.3. Quy tắc file và download

- `original_artifact` luôn là file CSV gốc nguyên trạng sau khi nhập hợp lệ.
  CSV xuất lại từ Parquet có thể khác bytes do định dạng/serialization, nên
  không thay original bằng file xuất lại.
- `csv_artifact=null` nghĩa là chưa có CSV toàn bộ snapshot; client không dựng
  URL từ version_id, không giả có file và hiển thị rõ chưa có bản CSV đã xuất.
- Manifest split có thể tồn tại khi chưa xuất CSV train/test. Không cần tạo
  CSV ở mỗi bước; manifest không phải data version hoặc CSV bàn giao.
- Train/test nằm trong `RunResult.artifacts` và `ExportOutput.artifacts` của
  lần bàn giao. VersionSummary không có hai version con hoặc một cặp file
  split duy nhất: cùng một version có thể được dùng trong nhiều run/split khác
  nhau. Run/split cụ thể phải được giữ rõ khi xem hoặc tải bộ train/test.
- Nếu chỉ bàn giao train/test thì csv_artifact toàn bộ có thể null dù hai file
  train/test đã tồn tại trong kết quả run. Không gán train.csv vào csv_artifact
  toàn bộ version vì số dòng/phạm vi dữ liệu khác nhau.
- Mọi CSV của cùng bộ train/test dùng cùng dataset_version_id bằng version
  được export, nhưng có artifact_id/filename riêng. CSV toàn bộ, nếu có, cũng
  phải gắn đúng version. Run tạo file export có thể khác run tạo version; không
  suy ra quyền sở hữu hoặc quan hệ chỉ bằng filename.
- Tên file, MIME, bytes, hash và download_url dùng model Artifact ở mục 3.3.
  Download qua `/artifacts/{artifact_id}` sau kiểm tra quyền/quan hệ. Không trả
  đường dẫn host và không trả link cho file chưa tồn tại.
- Report, recipe, pipeline, transformer và hình chart vẫn nằm trong artifact
  của run tương ứng. Danh sách version không lặp lại toàn bộ RunResult.
- Metadata/hash/operation/recipe đầy đủ để tái lập vẫn phải được lưu theo
  system-design. VersionSummary là projection để liệt kê, không thay thế metadata
  lưu trữ. API preview của version lịch sử nằm ngoài phạm vi mục này;
  không thay đổi ý nghĩa của DatasetResponse để phục vụ preview lịch sử.

#### 4.8.4. Restore và lineage

`POST /datasets/{dataset_id}/restore` vẫn nhận `RestoreVersionRequest` ở mục 4.3.
Response HTTP 200 dùng model `RestoreVersionResponse` với:

```json
{
  "dataset_id": "dataset-001",
  "current_version_id": "version-001",
  "revision": 3
}
```

Version phải đã công bố và thuộc đúng dataset. Revision không khớp trả 409.
Restore chỉ đổi current_version_id và tăng revision; không tạo version sao
chép, sửa file cũ, fit lại preprocessing hoặc xóa nhánh. Ví dụ sau khi có v3,
restore v1 rồi biến đổi tiếp tạo v4 có parent v1; v2/v3 vẫn được liệt kê.

#### 4.8.5. Ví dụ response

Ví dụ minh họa: v1 được nhập trước; một run công bố v2/v3 trong cùng transaction
và đặt current pointer ở v3, nên version_number=3 nhưng revision=2. Bảng có
3.600 dòng, split train 2.880/test 720. Các hash/số byte là giá trị mẫu để thể
hiện cấu trúc, không phải bằng chứng file thực. Trang này chỉ lấy version mới
nhất, không phải danh sách đầy đủ.

```json
{
  "dataset_id": "dataset-001",
  "current_version_id": "version-003",
  "revision": 2,
  "original_artifact": {
    "artifact_id": "artifact-original-001",
    "run_id": "run-import-001",
    "dataset_version_id": "version-001",
    "kind": "dataset_original",
    "filename": "customer_churn.csv",
    "mime_type": "text/csv",
    "size_bytes": 3200000,
    "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "download_url": "/api/v1/artifacts/artifact-original-001"
  },
  "items": [
    {
      "version_id": "version-003",
      "parent_version_id": "version-002",
      "version_number": 3,
      "created_at": "2026-11-24T08:30:00Z",
      "created_by_run_id": "run-prepare-001",
      "summary": "Hoàn tất encoding sau bước chuẩn hóa số",
      "row_count": 3600,
      "column_count": 20,
      "csv_artifact": null
    }
  ],
  "total": 3,
  "offset": 0,
  "limit": 1
}
```

Một VersionSummary trung gian đã công bố nhưng chưa xuất CSV:

```json
{
  "version_id": "version-002",
  "parent_version_id": "version-001",
  "version_number": 2,
  "created_at": "2026-11-24T08:30:00Z",
  "created_by_run_id": "run-prepare-001",
  "summary": "Chuẩn hóa cột income bằng tham số fit trên train",
  "row_count": 3600,
  "column_count": 12,
  "csv_artifact": null
}
```

Hai file thuộc `RunResult.artifacts` của run chuẩn bị ở ví dụ trên (trích riêng
mảng artifact, không phải một VersionListResponse khác):

```json
[
  {
    "artifact_id": "artifact-train-001",
    "run_id": "run-prepare-001",
    "dataset_version_id": "version-003",
    "kind": "dataset_train",
    "filename": "train.csv",
    "mime_type": "text/csv",
    "size_bytes": 2500000,
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "download_url": "/api/v1/artifacts/artifact-train-001"
  },
  {
    "artifact_id": "artifact-test-001",
    "run_id": "run-prepare-001",
    "dataset_version_id": "version-003",
    "kind": "dataset_test",
    "filename": "test.csv",
    "mime_type": "text/csv",
    "size_bytes": 650000,
    "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "download_url": "/api/v1/artifacts/artifact-test-001"
  }
]
```

Row_count của version là 3.600; train 2.880/test 720 được ghi từ kết quả thực
trong metrics/report của run. DataSplitter báo shape tại lúc split; nếu operation
sau đó được phép loại dòng train thì báo cáo/export phải dùng số dòng thực tế
sau biến đổi và giữ nguyên toàn bộ mã dòng test.

Các giá trị `kind` trong ví dụ gồm `dataset_original`, `dataset_train` và
`dataset_test`. Đây không phải danh sách đầy đủ; `Artifact.kind` vẫn có kiểu
string, không phải enum đóng.

### 4.9. Yêu cầu triển khai, tương thích và kiểm chứng

Các thành phần triển khai phải đáp ứng những yêu cầu sau:

1. Hàm DS và lớp tool phải tuân thủ method/operation, ràng buộc dữ liệu,
   tham số/mặc định và cấu trúc output trong hợp đồng. Mỗi biến thể phải có
   fixture với đáp án; biến thể chưa được hiện thực phải báo chưa hỗ trợ.
2. API danh sách version phải được kiểm thử theo VersionListResponse/
   VersionSummary, quy tắc offset/limit, lỗi dataset chưa sẵn sàng và trường
   hợp CSV chưa được xuất.
3. DataSelection, manifest và candidate chung phải bảo toàn mã dòng ngoài
   thao tác được phép, giữ nguyên test và target/ID; cùng transformer được
   áp dụng cho hai tập, không fit lại trên test.
4. Giới hạn số feature đầu ra sau encoding phải được xác định bằng phép đo
   tài nguyên; tài liệu này không quy định một con số cụ thể. Giới hạn 100 cột
   CSV chỉ áp dụng cho đầu vào. Nếu tái sử dụng DatasetResponse SYS-03 cho
   version có hơn 100 feature, phải cập nhật hợp đồng/schema output tương ứng;
   không nới giới hạn upload hoặc bỏ validation frontend/backend.
5. Pydantic/registry, OpenAPI và kiểu TypeScript phải đồng bộ với hợp đồng.
   Kiểm thử phải bao gồm shape hợp lệ/sai, discriminator, pending/candidate
   chưa công bố, snapshot phân trang, restore revision, train/test artifact
   và các bất biến fit/transform.
6. API preview của version lịch sử và metadata chi tiết nằm ngoài phạm vi
   tài liệu này. Request/response phải được đặc tả trước khi triển khai các API đó.
7. Khi đưa nội dung artifact vào ngữ cảnh Agent, phải giới hạn preview/bằng
   chứng, kiểm tra quyền truy cập và nguồn version, đồng thời tuân thủ ngân
   sách token. ID không thay thế nội dung: không suy đoán số liệu từ ID/tên
   file hoặc tự nạp toàn bộ CSV/bảng lớn vào prompt.
