"""Pydantic: Thông tin dữ liệu/phiên bản

(SYS-01)
"""
from datetime import timedelta
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, StrictStr, field_validator, model_validator

from ai_service.config import (MAX_CSV_COLUMNS, MAX_CSV_ROWS, MAX_UPLOAD_BYTES)
from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.charts import TableColumn, TableData
from ai_service.schemas.common import (
    NonBlankText,
    NonNegativeInt,
    PositiveInt,
    ResourceId,
    ToolError,
    WireModel,
)
from ai_service.schemas.runs import RunAccepted


# Phản hồi success khi tiếp nhận upload, kế thừa từ RunAccepted nên có session_id và run_id
"""VD:
{
    "session_id": "session_123",
    "run_id": "run_456",
    "dataset_id": "dataset_789"
}
"""
class UploadAccepted(RunAccepted):
    dataset_id: ResourceId


# Mô tả trạng thái thông tin của dataset
class DatasetResponse(WireModel):
    dataset_id: ResourceId
    import_run_id: ResourceId
    status: Literal["importing", "ready", "failed"]
    # importing: đang import, chưa có version
    # ready: đã import xong, có version, metadata, schema và preview
    # failed: import lỗi
    filename: NonBlankText
    size_bytes: Annotated[int, Field(strict=True, ge=0, le=MAX_UPLOAD_BYTES)]
    current_version_id: ResourceId | None
    revision: NonNegativeInt # lần cập nhật thông tin
    row_count: Annotated[int, Field(strict=True, ge=0, le=MAX_CSV_ROWS)] | None # metadata
    column_count: Annotated[int,Field(strict=True, ge=0, le=MAX_CSV_COLUMNS)] | None # metadata
    columns: Annotated[list[TableColumn], Field(max_length=MAX_CSV_COLUMNS)] # tên và dtype các cột
    preview: TableData | None # Preview, có thể 5 rows
    error: ToolError | None


    # Kiểm tra tính hợp lệ của trạng thái import dataset
    @model_validator(mode="after")
    def validate_import_state(self) -> Self:
        # Ready status
        if self.status == "ready":
            if (self.current_version_id is None or self.row_count is None or self.column_count is None):
                raise ValueError("Dataset ready cần version, row_count và column_count.")

            if not self.columns or self.column_count != len(self.columns):
                raise ValueError("column_count phải khớp danh sách columns.")

            if self.preview is None or self.error is not None:
                raise ValueError("Dataset ready cần preview và không có error.")

            if self.preview.dataset_version_id != self.current_version_id:
                raise ValueError("Preview phải thuộc version hiện hành.")

            if self.preview.total_rows != self.row_count:
                raise ValueError("Preview total_rows phải khớp row_count.")

            if self.preview.columns != self.columns:
                raise ValueError("Schema preview phải khớp schema dataset.")

            return self

        published_values = (
            self.current_version_id,
            self.row_count,
            self.column_count,
            self.preview,
        )

        if any(value is not None for value in published_values) or self.columns:
            raise ValueError("Dataset chưa ready không được công bố version/schema/preview.")

        # Failed status
        if self.status == "failed" and self.error is None:
            raise ValueError("Dataset failed cần error.")

        # Importing status
        if self.status == "importing" and self.error is not None:
            raise ValueError("Dataset importing chưa có error cuối.")

        return self

# Yêu cầu restore version, cần version_id và expected_revision để tránh xung đột
class RestoreVersionRequest(WireModel):
    version_id: ResourceId
    expected_revision: NonNegativeInt


class RestoreVersionResponse(WireModel):
    dataset_id: ResourceId
    current_version_id: ResourceId
    revision: NonNegativeInt

""""""
class VersionListQuery(WireModel):
    offset: NonNegativeInt = 0
    limit: Annotated[int, Field(strict=True, ge=1, le=100)] = 20

    @field_validator("offset", "limit", mode="before")
    @classmethod
    def parse_query_integer(cls, value: object) -> object:
        # Tham số HTTP query đến dưới dạng chuỗi, JSON response vẫn dùng số.
        if isinstance(value, str) and value.isascii() and value.isdecimal():
            return int(value)
        return value


class VersionSummary(WireModel):
    version_id: ResourceId
    parent_version_id: ResourceId | None
    version_number: PositiveInt
    created_at: AwareDatetime
    created_by_run_id: ResourceId
    summary: StrictStr
    row_count: NonNegativeInt
    column_count: NonNegativeInt
    csv_artifact: Artifact | None

    @field_validator("created_at", mode="before")
    @classmethod
    def validate_datetime_input(cls, value: object) -> object:
        if isinstance(value, (int, float, bool)):
            raise ValueError("created_at phải là datetime UTC hoặc chuỗi ISO 8601.")
        return value

    @model_validator(mode="after")
    def validate_metadata(self) -> Self:
        if self.created_at.utcoffset() != timedelta(0):
            raise ValueError("created_at phải dùng múi giờ UTC.")

        if (self.version_number == 1) != (self.parent_version_id is None):
            raise ValueError("Chỉ version nhập đầu tiên không có version cha.")

        if self.parent_version_id == self.version_id:
            raise ValueError("Version không thể là cha của chính nó.")

        if self.csv_artifact is not None:
            if self.csv_artifact.dataset_version_id != self.version_id:
                raise ValueError("CSV phải thuộc đúng version.")
            if self.csv_artifact.kind in {"dataset_train", "dataset_test", "dataset_original"}:
                raise ValueError("csv_artifact phải là CSV toàn bộ snapshot.")

        return self


class VersionListResponse(WireModel):
    dataset_id: ResourceId
    current_version_id: ResourceId
    revision: NonNegativeInt
    original_artifact: Artifact
    items: list[VersionSummary]
    total: PositiveInt
    offset: NonNegativeInt
    limit: Annotated[int, Field(strict=True, ge=1, le=100)]

    @model_validator(mode="after")
    def validate_page(self) -> Self:
        remaining = max(0, self.total - self.offset)
        if len(self.items) > min(self.limit, remaining):
            raise ValueError("Số version trả về vượt giới hạn trang hoặc total.")

        identifiers = [item.version_id for item in self.items]
        numbers = [item.version_number for item in self.items]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Trang không được chứa version trùng nhau.")
        if numbers != sorted(set(numbers), reverse=True):
            raise ValueError("version_number phải giảm dần và không trùng.")
        if self.original_artifact.kind != "dataset_original":
            raise ValueError("original_artifact phải là CSV gốc.")

        return self
