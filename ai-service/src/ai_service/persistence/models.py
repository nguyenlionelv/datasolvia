
"""Định nghĩa các model cho cơ sở dữ liệu SQLite"""
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from ai_service.persistence.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# Bảng Session lưu trữ thông tin về các phiên làm việc (sessions) của người dùng.
class SessionRecord(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(primary_key=True)
    dataset_id: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

# Bảng Dataset lưu trữ thông tin về các tập dữ liệu (datasets) được nhập vào hệ thống.
class DatasetRecord(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(primary_key=True)
    import_run_id: Mapped[str]
    filename: Mapped[str]
    size_bytes: Mapped[int]
    status: Mapped[str] = mapped_column(default="importing")
    current_version_id: Mapped[str | None]
    revision: Mapped[int] = mapped_column(default=0)
    row_count: Mapped[int | None]
    column_count: Mapped[int | None]
    columns: Mapped[list] = mapped_column(JSON, default=list)
    preview: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    original_key: Mapped[str | None]
    original_sha256: Mapped[str | None]

# Bảng Run lưu trữ thông tin về các lần chạy (runs) của các phiên làm việc.
class RunRecord(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"))
    status: Mapped[str] = mapped_column(default="running")
    output_version_id: Mapped[str | None]
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[dict | None] = mapped_column(JSON, nullable=True)

# Bảng Version lưu trữ thông tin về các phiên bản (versions) của các tập dữ liệu
class VersionRecord(Base):
    __tablename__ = "versions"

    id: Mapped[str] = mapped_column(primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"))
    created_by_run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"))
    parent_version_id: Mapped[str | None]
    version_number: Mapped[int] = mapped_column(default=1)
    snapshot_key: Mapped[str]
    sha256: Mapped[str]
    row_id_column: Mapped[str]
    row_count: Mapped[int]
    column_count: Mapped[int]
    columns: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

#
class IdempotencyRecord(Base):
    __tablename__ = "idempotency"

    scope: Mapped[str] = mapped_column(String(256), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_hash: Mapped[str]
    response: Mapped[dict] = mapped_column(JSON)
