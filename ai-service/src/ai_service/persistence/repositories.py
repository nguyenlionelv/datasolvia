from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ai_service.persistence.models import (
    DatasetRecord,
    JobRecord,
    IdempotencyRecord,
    RunRecord,
    SessionRecord,
)
from ai_service.schemas.datasets import DatasetResponse
from ai_service.schemas.runs import RunResponse
from ai_service.schemas.sessions import SessionResponse
from ai_service.service.errors import ServiceError


class Repository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def begin_write(self) -> None:
        # Serialize writers before checking idempotency and the active dataset.
        await self.session.execute(text("BEGIN IMMEDIATE"))

    async def require(self, model, resource_id: str):
        record = await self.session.get(model, resource_id)
        if record is None:
            raise ServiceError(404, "NOT_FOUND", "Không tìm thấy tài nguyên.")
        return record

    async def replay(self, scope: str, key: str, request_hash: str) -> dict | None:
        record = await self.session.get(IdempotencyRecord, (scope, key))
        if record is None:
            return None
        if record.request_hash != request_hash:
            raise ServiceError(409, "IDEMPOTENCY_CONFLICT", "Key đã được dùng với nội dung khác.")
        return record.response

    def remember(self, scope: str, key: str, request_hash: str, response: dict) -> None:
        self.session.add(IdempotencyRecord(
            scope=scope,
            key=key,
            request_hash=request_hash,
            response=response,
        ))

    async def get_session(self, session_id: str) -> SessionResponse:
        record = await self.require(SessionRecord, session_id)
        return SessionResponse(session_id=record.id, dataset_id=record.dataset_id)

    async def get_dataset(self, dataset_id: str) -> DatasetResponse:
        record = await self.require(DatasetRecord, dataset_id)
        return DatasetResponse(
            dataset_id=record.id,
            import_run_id=record.import_run_id,
            status=record.status,
            filename=record.filename,
            size_bytes=record.size_bytes,
            current_version_id=record.current_version_id,
            revision=record.revision,
            row_count=record.row_count,
            column_count=record.column_count,
            columns=record.columns,
            preview=record.preview,
            error=record.error,
        )

    async def get_run(self, run_id: str) -> RunResponse:
        record = await self.require(RunRecord, run_id)
        job = await self.session.get(JobRecord, run_id)
        return RunResponse(
            session_id=record.session_id,
            run_id=record.id,
            status=record.status,
            input_version_id=job.payload.get("input_version_id") if job is not None else None,
            output_version_id=record.output_version_id,
            readiness="not_applicable",
            result=record.result,
            error=record.error,
            pending_input=job.pending_input if job is not None else None,
        )
