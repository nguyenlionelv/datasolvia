import asyncio
import json
import time
from uuid import uuid4

from sqlalchemy import func, select

from ai_service.persistence.jobs import TERMINAL, append_event, finish_run
from ai_service.persistence.models import DatasetRecord, JobRecord, RunEventRecord, RunRecord, SessionRecord
from ai_service.persistence.repositories import Repository
from ai_service.schemas.runs import CreateMessageRequest, RunAccepted, SubmitInputRequest
from ai_service.service.errors import ServiceError
from ai_service.service.ingestion import fingerprint


class RunService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def create_message(self, session_id: str, body: CreateMessageRequest, key: str) -> RunAccepted:
        request_hash = fingerprint(body.model_dump(mode="json"))
        scope = f"message:{session_id}"
        async with self.sessions() as session:
            repository = Repository(session)
            await repository.begin_write()
            replay = await repository.replay(scope, key, request_hash)
            if replay is not None:
                return RunAccepted.model_validate(replay)

            owner = await repository.require(SessionRecord, session_id)
            dataset = await repository.require(DatasetRecord, body.dataset_id)
            if owner.dataset_id != dataset.id or dataset.status != "ready":
                raise ServiceError(409, "DATASET_NOT_READY", "Dataset không thuộc session hoặc chưa sẵn sàng.")
            if dataset.current_version_id != body.input_version_id or dataset.revision != body.expected_revision:
                raise ServiceError(409, "VERSION_CONFLICT", "Phiên bản dữ liệu đã thay đổi.")
            active = await session.scalar(select(RunRecord.id).where(
                RunRecord.session_id == session_id,
                RunRecord.status.not_in(TERMINAL),
            ).limit(1))
            if active is not None:
                raise ServiceError(409, "SESSION_BUSY", "Session còn tác vụ chưa kết thúc.")

            run_id = str(uuid4())
            session.add(RunRecord(id=run_id, session_id=session_id, dataset_id=dataset.id, status="queued"))
            await session.flush()
            session.add(JobRecord(
                run_id=run_id, kind="agent", thread_id=run_id,
                payload=body.model_dump(mode="json"), created_at=time.time(),
            ))
            accepted = RunAccepted(session_id=session_id, run_id=run_id)
            repository.remember(scope, key, request_hash, accepted.model_dump(mode="json"))
            await append_event(session, run_id, "status", "queued")
            await session.commit()
            return accepted

    async def cancel(self, run_id: str, key: str):
        async with self.sessions() as session:
            repository = Repository(session)
            await repository.begin_write()
            run = await repository.require(RunRecord, run_id)
            replay = await repository.replay(f"cancel:{run_id}", key, "cancel")
            job = await session.get(JobRecord, run_id)
            if run.status not in TERMINAL:
                if job is None:
                    raise ServiceError(409, "RUN_NOT_MANAGED", "Run không có tác vụ trong hàng đợi.")
                job.cancel_requested = True
                if run.status in {"queued", "waiting_input"}:
                    await finish_run(session, run, "cancelled")

            if replay is None:
                repository.remember(f"cancel:{run_id}", key, "cancel", {})
            response = await repository.get_run(run_id)
            await session.commit()
            return response, 200 if response.status in TERMINAL else 202

    async def submit_input(self, run_id: str, body: SubmitInputRequest, key: str) -> RunAccepted:
        scope = f"input:{run_id}"
        request_hash = fingerprint(body.model_dump(mode="json"))
        async with self.sessions() as session:
            repository = Repository(session)
            await repository.begin_write()
            replay = await repository.replay(scope, key, request_hash)
            if replay is not None:
                return RunAccepted.model_validate(replay)

            run = await repository.require(RunRecord, run_id)
            job = await session.get(JobRecord, run_id)
            if run.status != "waiting_input" or job is None or job.pending_input is None:
                raise ServiceError(409, "RUN_NOT_WAITING", "Run không chờ câu trả lời.")
            if job.pending_input["question_id"] != body.question_id:
                raise ServiceError(409, "QUESTION_CONFLICT", "Câu hỏi không còn phù hợp với run.")

            dataset = await repository.require(DatasetRecord, run.dataset_id)
            if (dataset.current_version_id != job.payload.get("input_version_id")
                    or dataset.revision != job.payload.get("expected_revision")):
                raise ServiceError(409, "VERSION_CONFLICT", "Phiên bản dữ liệu đã thay đổi.")

            job.answers = [*job.answers, body.model_dump(mode="json")]
            job.pending_input = None
            run.status = "queued"
            accepted = RunAccepted(session_id=run.session_id, run_id=run.id)
            repository.remember(scope, key, request_hash, accepted.model_dump(mode="json"))
            await append_event(session, run.id, "status", "queued")
            await session.commit()
            return accepted

    async def event_cursor(self, run_id: str, event_id: str | None) -> int:
        async with self.sessions() as session:
            await Repository(session).require(RunRecord, run_id)
            if event_id is None:
                return 0
            prefix = f"{run_id}:"
            suffix = event_id.removeprefix(prefix)
            if not event_id.startswith(prefix) or not suffix.isascii() or not suffix.isdecimal():
                raise ServiceError(409, "INVALID_EVENT_CURSOR", "Event ID không thuộc run.")
            sequence = int(suffix)
            event = await session.get(RunEventRecord, (run_id, sequence))
            if event is None or event.envelope["event_id"] != event_id:
                raise ServiceError(409, "INVALID_EVENT_CURSOR", "Không tìm thấy event đã nhận.")
            return sequence

    async def events(self, run_id: str, after: int, request):
        last_heartbeat = time.monotonic()
        while not await request.is_disconnected():
            async with self.sessions() as session:
                events = (await session.scalars(
                    select(RunEventRecord).where(
                        RunEventRecord.run_id == run_id, RunEventRecord.sequence > after,
                    ).order_by(RunEventRecord.sequence).limit(100)
                )).all()
                run = await session.get(RunRecord, run_id)
                terminal = run.status in TERMINAL

            for event in events:
                data = event.envelope
                yield f"id: {data['event_id']}\nevent: {data['type']}\ndata: {json.dumps(data, ensure_ascii=False, allow_nan=False)}\n\n"
                after = event.sequence
                last_heartbeat = time.monotonic()

            if terminal and len(events) < 100:
                # Finalization can commit between reading the event batch and run state.
                async with self.sessions() as session:
                    latest = await session.scalar(select(func.max(RunEventRecord.sequence)).where(
                        RunEventRecord.run_id == run_id,
                    ))
                if after >= (latest or 0):
                    return
            if time.monotonic() - last_heartbeat >= 10:
                yield ": heartbeat\n\n"
                last_heartbeat = time.monotonic()
            await asyncio.sleep(0.25)
