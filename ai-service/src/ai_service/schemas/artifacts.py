"""Pydantic: Tên, MIME, kích thước và mã file

(SYS-01)
"""
from pydantic import StrictStr

from ai_service.schemas.common import (
    NonBlankText,
    NonNegativeInt,
    ResourceId,
    WireModel,
)

# Lưu thông tin các file artifact được tạo ra trong quá trình chạy, ví dụ: preview, chart, table, model, report
"""VD:
{
    "artifact_id": "artifact-report-001",
    "run_id": "run-001",
    "dataset_version_id": "version-001",
    "filename": "report.md",
    "mime_type": "text/markdown",
    "size_bytes": 12345,
    "sha256": "abc123...",
    "download_url": "https://example.com/download/artifact-report-001"
}
"""
class Artifact(WireModel):
    artifact_id: ResourceId
    run_id: ResourceId
    dataset_version_id: ResourceId
    kind: StrictStr
    filename: NonBlankText
    mime_type: NonBlankText
    size_bytes: NonNegativeInt
    sha256: StrictStr
    download_url: NonBlankText
