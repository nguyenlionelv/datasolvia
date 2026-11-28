import csv
import hashlib
import io
import json
import time

from sqlalchemy import select
from uuid import uuid4

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from ai_service.config import MAX_CSV_COLUMNS, MAX_CSV_ROWS, MAX_UPLOAD_BYTES
from ai_service.persistence.models import DatasetRecord, RunRecord, SessionRecord, VersionRecord
from ai_service.persistence.repositories import Repository
from ai_service.persistence.storage import Storage
from ai_service.schemas.charts import TableColumn, TableData
from ai_service.schemas.datasets import UploadAccepted
from ai_service.schemas.runs import RunResult
from ai_service.schemas.sessions import CreateSessionRequest, SessionResponse
from ai_service.service.errors import ServiceError


def fingerprint(value: dict) -> str:
    content = json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def parse_csv(content: bytes) -> pd.DataFrame:
    try:
        text = content.decode("utf-8-sig")
        if "\x00" in text:
            raise ServiceError(422, "INVALID_CSV", "CSV chứa ký tự không hợp lệ.")
        csv.field_size_limit(MAX_UPLOAD_BYTES)
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        header = next(reader, [])
        if not header or any(not name.strip() for name in header) or len(set(header)) != len(header):
            raise ServiceError(422, "INVALID_CSV", "CSV cần tên cột không rỗng và không trùng.")
        if len(header) > MAX_CSV_COLUMNS:
            raise ServiceError(422, "CSV_COLUMN_LIMIT", "CSV vượt giới hạn 100 cột.")
        row_count = 0
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ServiceError(422, "INVALID_CSV", "Số trường trên dòng không khớp header.")
            row_count += 1
            if row_count > MAX_CSV_ROWS:
                raise ServiceError(422, "CSV_ROW_LIMIT", "CSV vượt giới hạn 50.000 dòng.")

        frame = pd.read_csv(io.StringIO(text), skip_blank_lines=True)
        if len(frame) != row_count:
            raise ServiceError(422, "INVALID_CSV", "CSV chứa dòng không thể đọc nhất quán.")
    except (UnicodeDecodeError, csv.Error, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise ServiceError(422, "INVALID_CSV", "CSV phải dùng UTF-8 và có cấu trúc hợp lệ.") from error

    row_id = "__row_id__"
    while row_id in frame.columns:
        row_id += "_"
    frame.index = pd.RangeIndex(len(frame), name=row_id)
    return frame


def make_preview(frame: pd.DataFrame, version_id: str) -> TableData:
    columns = [TableColumn(name=name, dtype=str(dtype)) for name, dtype in frame.dtypes.items()]
    rows = json.loads(frame.head(20).to_json(orient="records", date_format="iso"))
    shortened = False
    for row in rows:
        for name, value in row.items():
            if isinstance(value, str) and len(value) > 256:
                row[name] = value[:256] + "…"
                shortened = True
    return TableData(
        table_id=str(uuid4()),
        dataset_version_id=version_id,
        title="Preview CSV (ô văn bản dài được rút gọn)" if shortened else "Preview CSV",
        columns=columns,
        rows=rows,
        total_rows=len(frame),
        artifact_ref=None,
        sampling={},
        offset=0,
        limit=20,
    )


class IngestionService:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], storage: Storage):
        self.sessions = sessions
        self.storage = storage

    async def create_session(self, body: CreateSessionRequest, key: str) -> SessionResponse:
        request_hash = fingerprint(body)
        async with self.sessions() as session:
            repository = Repository(session)
            await repository.begin_write()
            replay = await repository.replay("create_session", key, request_hash)
            if replay is not None:
                return SessionResponse.model_validate(replay)

            dataset_id = body.get("dataset_id")
            if dataset_id is not None:
                dataset = await repository.require(DatasetRecord, dataset_id)
                if dataset.status != "ready":
                    raise ServiceError(409, "DATASET_NOT_READY", "Dataset chưa sẵn sàng.")

            record = SessionRecord(id=str(uuid4()), dataset_id=dataset_id)
            session.add(record)
            response = SessionResponse(session_id=record.id, dataset_id=dataset_id)
            repository.remember("create_session", key, request_hash, response.model_dump(mode="json"))
            await session.commit()
            return response

    async def import_csv(self, session_id: str, filename: str, content: bytes, key: str) -> UploadAccepted:
        from ai_service.persistence.jobs import TERMINAL, append_event
        from ai_service.persistence.models import JobRecord

        original_hash = hashlib.sha256(content).hexdigest()
        request_hash = fingerprint({"session_id": session_id, "filename": filename, "sha256": original_hash})
        dataset_id = str(uuid4())

        async with self.sessions() as session:
            repository = Repository(session)
            await repository.begin_write()
            replay = await repository.replay("upload_dataset", key, request_hash)
            if replay is not None:
                return UploadAccepted.model_validate(replay)

            owner = await repository.require(SessionRecord, session_id)
            active = await session.scalar(select(RunRecord.id).where(
                RunRecord.session_id == session_id, RunRecord.status.not_in(TERMINAL),
            ).limit(1))
            if owner.dataset_id is not None or active is not None:
                raise ServiceError(409, "SESSION_HAS_DATASET", "Session đã có dataset hoặc đang nhập CSV.")

            run_id = str(uuid4())
            original_key = await run_in_threadpool(self.storage.save_original, dataset_id, content)
            try:
                dataset = DatasetRecord(
                    id=dataset_id, import_run_id=run_id, filename=filename,
                    size_bytes=len(content), original_key=original_key, original_sha256=original_hash,
                )
                session.add(dataset)
                await session.flush()
                session.add(RunRecord(id=run_id, session_id=session_id, dataset_id=dataset_id, status="queued"))
                await session.flush()
                session.add(JobRecord(
                    run_id=run_id, kind="ingestion", thread_id=run_id, created_at=time.time(),
                    payload={"dataset_id": dataset_id, "version_id": str(uuid4()), "original_key": original_key},
                ))
                response = UploadAccepted(session_id=session_id, dataset_id=dataset_id, run_id=run_id)
                repository.remember("upload_dataset", key, request_hash, response.model_dump(mode="json"))
                await append_event(session, run_id, "status", "queued")
                await session.commit()
            except Exception:
                self.storage.discard_original(dataset_id)
                raise
            return response

    async def publish(self, session, job, outcome):
        imported = outcome.imported
        preview = TableData.model_validate(imported["preview"])
        payload = job.payload
        dataset = await session.get(DatasetRecord, payload["dataset_id"])
        run = await session.get(RunRecord, job.run_id)
        owner = await session.get(SessionRecord, run.session_id)
        snapshot_key, snapshot_hash = self.storage.publish_snapshot(
            imported["snapshot_key"], dataset.id, payload["version_id"],
        )
        columns = [column.model_dump(mode="json") for column in preview.columns]
        session.add(VersionRecord(
            id=payload["version_id"], dataset_id=dataset.id, created_by_run_id=run.id,
            snapshot_key=snapshot_key, sha256=snapshot_hash,
            row_id_column=imported["row_id_column"], row_count=preview.total_rows,
            column_count=len(columns), columns=columns,
        ))
        dataset.status = "ready"
        dataset.current_version_id = payload["version_id"]
        dataset.revision = 1
        dataset.row_count = preview.total_rows
        dataset.column_count = len(columns)
        dataset.columns = columns
        dataset.preview = preview.model_dump(mode="json")
        owner.dataset_id = dataset.id
        run.output_version_id = payload["version_id"]
