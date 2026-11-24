"""Pydantic: Bảng/biểu đồ và sampling

(SYS-01)
"""
from typing import Self

from pydantic import StrictStr, model_validator

from ai_service.schemas.common import (
    NonBlankText,
    NonNegativeInt,
    PositiveInt,
    ResourceId,
    Scalar,
    WireModel,
)

# Mô tả cột trong bảng gồm name + dtype
"""VD: {"name": "age", "dtype": "integer"} """
class TableColumn(WireModel):
    name: NonBlankText
    dtype: NonBlankText

# Mô tả dữ liệu bảng gồm columns + rows + total_rows + artifact_ref
"""VD dữ liệu của bảng (columns + rows)
{
  "columns": [
    {"name": "age", "dtype": "integer"},
    {"name": "churn", "dtype": "integer"}
  ],
  "rows": [
    {"age": 32, "churn": 0},
    {"age": 48, "churn": 1}
  ]
}

Các trường còn lại có vai trò bổ sung thông tin
"""
class TableData(WireModel):
    table_id: ResourceId
    dataset_version_id: ResourceId
    title: StrictStr
    columns: list[TableColumn]
    rows: list[dict[StrictStr, Scalar]]
    total_rows: NonNegativeInt
    artifact_ref: ResourceId | None
    sampling: dict[StrictStr, Scalar]
    offset: NonNegativeInt | None
    limit: PositiveInt | None

    # Kiểm tra tính hợp lệ của dữ liệu bảng
    @model_validator(mode="after")
    def validate_table(self) -> Self:
        names = [column.name for column in self.columns]

        if len(names) != len(set(names)):
            raise ValueError("Tên cột không được trùng nhau.")

        if any(set(row) != set(names) for row in self.rows):
            raise ValueError("Các khóa của mỗi dòng phải khớp columns.")

        if len(self.rows) > self.total_rows:
            raise ValueError("Số dòng preview vượt total_rows.")

        if (self.total_rows > 0 and not self.rows and self.artifact_ref is None):
            raise ValueError("Bảng có dữ liệu cần preview hoặc artifact_ref.")

        if (self.offset is None) != (self.limit is None):
            raise ValueError("offset và limit phải cùng có giá trị hoặc cùng null.")

        if self.limit is not None and len(self.rows) > self.limit:
            raise ValueError("Số dòng preview vượt limit.")

        return self

# Mô tả dữ liệu biểu đồ gồm title + summary + columns + group_by + figure_json_ref + image_artifact_ids
class ChartData(WireModel):
    chart_id: ResourceId
    dataset_version_id: ResourceId
    title: StrictStr
    summary: StrictStr
    columns: list[StrictStr] # cột được dùng
    group_by: list[StrictStr] # cột được dùng để group, có thể rỗng
    figure_json_ref: ResourceId
    image_artifact_ids: list[ResourceId] # danh sách ID của các artifact hình ảnh
    sampling: dict[StrictStr, Scalar] # thông tin về việc lấy mẫu
    aggregation: dict[StrictStr, Scalar] # thông tin về việc tổng hợp dữ liệu


"""
-> RUnResult 

tables: list[TableData]
charts: list[ChartData]
artifacts: list[Artifact]

"""