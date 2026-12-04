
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


# Một job gắn với một run, thông tin điều phối tách khỏi trạng thái trả về cho client
class JobRecord(Base):
    __tablename__ = "jobs"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    kind: Mapped[str]
    thread_id: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSON)
    checkpoint: Mapped[dict] = mapped_column(JSON, default=dict)
    pending_input: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    answers: Mapped[list] = mapped_column(JSON, default=list)
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[float]
    claimed_by: Mapped[str | None]


# Lưu event bền vững để SSE có thể phát tiếp sau Last-Event-ID khi kết nối lại.
class RunEventRecord(Base):
    __tablename__ = "run_events"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    sequence: Mapped[int] = mapped_column(primary_key=True)
    envelope: Mapped[dict] = mapped_column(JSON)


# Bản ghi id=1 cấp quyền xử lý toàn cục, có hạn để nhận diện worker bị gián đoạn.
class WorkerLeaseRecord(Base):
    __tablename__ = "worker_lease"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str]
    expires_at: Mapped[float]



class ToolResourceRecord(Base):
    __tablename__ = "tool_resources"

    id: Mapped[str] = mapped_column(primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"))
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"))
    version_ref: Mapped[str]
    kind: Mapped[str]
    storage_key: Mapped[str]
    sha256: Mapped[str]
    details: Mapped[dict] = mapped_column(JSON)

# 1 run có thể gọi nhiều tool
# -> một lần gọi được nhận diện bằng cặp (run_id, operation_id)
class ToolOperationRecord(Base):
    __tablename__ = "tool_operations"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    operation_id: Mapped[str] = mapped_column(primary_key=True)
    request_hash: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)


# lưu lại nhật ký gọi model LLM
class ModelAttemptRecord(Base):
    __tablename__ = "model_attempts"

    id: Mapped[str] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"))
    invocation_id: Mapped[str]
    request_id: Mapped[str]
    prompt_version: Mapped[str]
    attempt_number: Mapped[int]
    provider: Mapped[str]
    model: Mapped[str]
    status: Mapped[str]
    duration_ms: Mapped[float]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    total_tokens: Mapped[int | None]
    error_code: Mapped[str | None]

# lưu lại các lượt hỏi đáp trong một phiên làm việc, phục vụ cho việc tóm tắt bộ nhớ
class ConversationTurnRecord(Base):
    __tablename__ = "conversation_turns"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    version_id: Mapped[str] = mapped_column(ForeignKey("versions.id"))
    sequence: Mapped[int]
    question: Mapped[str]
    answer: Mapped[str]
    status: Mapped[str]

# lưu tóm tắt cuộc hội thoại
# khi lịch sử dài thì sẽ tóm tắt lại để cung cấp ngữ cảnh cho các lượt hỏi đáp tiếp theo 
# tránh vượt quá giới hạn token của model
class MemorySummaryRecord(Base):
    __tablename__ = "memory_summaries"

    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), primary_key=True)
    entries: Mapped[list] = mapped_column(JSON, default=list)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    last_summarized_seq: Mapped[int] = mapped_column(default=0)
    revision: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
