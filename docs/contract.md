# Contract

## 1. Cách gọi hàm DS

**Trạng thái:** bản đề xuất cho SYS-01/DS-01, chờ rà soát trước khi triển khai.
Các chữ ký dưới đây mô tả giao diện, chưa phải code xử lý đã chạy được.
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
chứa cảnh báo có mã. `parameters` nhận tham số của từng operation; tên method,
operation và các giá trị được hỗ trợ sẽ được chốt cùng từng hàm trước triển khai.

### 1.2. Profiling và đề xuất schema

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
  Chỉ đề xuất, không đổi kiểu dữ liệu.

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
- Các class kết quả ở đây là kiểu Python nội bộ. Hợp đồng tool nằm ở phần 2,
  API ở phần 4; danh sách method/operation cụ thể và ví dụ có đáp án sẽ được chốt tiếp.

## 2. Hợp đồng gọi tool

Mỗi tool là một class, có `execute()` làm điểm gọi chính. Tool nhận tham số đã
được kiểm tra bằng schema và context do hệ thống cấp, gọi hàm DS qua executor,
rồi trả kết quả theo schema. Logic tính toán vẫn nằm trong `processing/`.

Phần này thống nhất cấu trúc chung. Schema tham số/kết quả chi tiết của từng
tool sẽ được chốt lần lượt; các thân hàm `...` chưa phải triển khai thật.

### 2.1. Tham số Agent được truyền

```python
from pydantic import BaseModel, ConfigDict


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileDataInput(ToolInput):
    version_ref: str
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
trong `artifact_refs`. Schema nội dung bảng sẽ được chốt cùng hợp đồng bảng.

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
chỉ được nạp trong sandbox. Danh sách giá trị `kind` cụ thể sẽ được chốt cùng
schema artifact khi triển khai.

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
  nhưng dữ liệu còn hạn chế. Chỉ báo `ready` khi các tiêu chí đã chốt đều đạt.
- Run nhập CSV thành công công bố version đầu tiên trong `output_version_id`,
  `input_version_id=None` và `readiness="not_applicable"`.

Các schema này chốt hình dạng kết quả. Endpoint, HTTP status và sự kiện SSE
cập nhật tiến độ nằm trong phần 4.

## 4. API Contract

API nhận yêu cầu người dùng và quản lý vòng đời tác vụ. Chỉ một endpoint
`POST /sessions/{session_id}/messages` khởi chạy Agent; các tool được Agent gọi
bên trong loop qua `execute()`, không có endpoint HTTP riêng cho từng tool.
Upload, theo dõi, bổ sung thông tin, hủy, version và download là các API hỗ trợ.

Phần này ghi hợp đồng đã thống nhất để triển khai; chưa xác nhận các endpoint
nghiệp vụ đã tồn tại trong code. Schema chi tiết của metadata session/dataset,
danh sách version và tham số phân trang sẽ được chốt trước khi triển khai phần
tương ứng.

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

`scripts/export_openapi.py` và `scripts/generate_contracts.mjs` là điểm xuất
schema/sinh kiểu hiện có cần hoàn thiện hoặc kiểm tra khi triển khai SYS-01.
Thay đổi hợp đồng phải cập nhật schema, ví dụ và kiểm tra liên quan trước khi
phần gọi tích hợp. Việc thêm một tool nội bộ không tự yêu cầu thêm endpoint HTTP.
