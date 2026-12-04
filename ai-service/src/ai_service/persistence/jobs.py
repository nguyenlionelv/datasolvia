from dataclasses import dataclass, field
import time

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ai_service.persistence.models import (
    DatasetRecord, JobRecord, RunEventRecord, RunRecord, WorkerLeaseRecord,
)
from ai_service.persistence.memory import record_turn
from ai_service.persistence.repositories import Repository
from ai_service.schemas.events import SSEEvent
from ai_service.schemas.runs import PendingInput, RunResult
from ai_service.schemas.tools import ToolOutput


TERMINAL = {"succeeded", "failed", "cancelled"}


# Lưu các dữ liệu
@dataclass(frozen=True)
class Job:
    run_id: str
    kind: str
    thread_id: str
    payload: dict
    checkpoint: dict
    answers: list


# Handler trả kết quả cuối hoặc câu hỏi kèm checkpoint để nhả worker trong lúc chờ
@dataclass(frozen=True)
class JobOutcome:
    result: RunResult | None = None
    pending_input: PendingInput | None = None
    checkpoint: dict = field(default_factory=dict)
    imported: dict | None = None

    def __post_init__(self):
        if (self.result is None) == (self.pending_input is None):
            raise ValueError("Job cần kết quả hoặc câu hỏi bổ sung.")


async def append_event(session: AsyncSession, run_id: str, event_type: str, payload) -> None:
    # Hàm này có cơ chế đảm bảo rằng các sự kiện được lưu theo thứ tự và không bị tranh chấp
    # Bên gọi phải giữ transaction ghi để việc cấp số thứ tự event không bị tranh chấp
    
    # đẩy thay đổi đang chờ xuống db
    await session.flush()
    # tìm số thứ tự lớn nhất của run_id, cộng thêm 1 để tạo event mới
    last = await session.scalar(
        select(func.max(RunEventRecord.sequence)).where(RunEventRecord.run_id == run_id)
    )
    sequence = (last or 0) + 1

    # tạo và kiểm tra event bằng hàm từ schemas.events
    event = SSEEvent[ToolOutput].model_validate({
        "event_id": f"{run_id}:{sequence}",
        "run_id": run_id,
        "type": event_type,
        "payload": payload,
    })
    session.add(RunEventRecord(
        run_id=run_id,
        sequence=sequence,
        envelope=event.model_dump(mode="json"),
    ))


async def finish_run(session: AsyncSession, run: RunRecord, status: str, error: dict | None = None):
    # Trạng thái cuối và các event được lưu chung transaction
    run.status = status
    run.error = error
    job = await session.get(JobRecord, run.id)
    if job is not None:
        job.claimed_by = None
        job.pending_input = None

        if status != "succeeded" and job.kind == "ingestion":
            dataset = await session.get(DatasetRecord, run.dataset_id)
            dataset.status = "failed"
            dataset.error = error or {
                "code": "IMPORT_CANCELLED", "message": "Đã hủy nhập CSV.", "retryable": False,
            }

    await record_turn(session, run, job)
    await append_event(session, run.id, "status", status)
    if error is not None:
        await append_event(session, run.id, "error", error)
    response = await Repository(session).get_run(run.id)
    await append_event(session, run.id, "done", response.model_dump(mode="json"))


# Điều phối quyền nhận job bằng SQLite
class JobQueue:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], lease_seconds: float = 15):
        self.sessions = sessions
        self.lease_seconds = lease_seconds

    # hàm claim này để worker nhận job mới, nếu worker khác còn quyền hợp lệ thì không nhận
    async def claim(self, owner: str) -> Job | None:
        async with self.sessions() as session:
            await Repository(session).begin_write()
            now = time.time()
            lease = await session.get(WorkerLeaseRecord, 1)
            # Worker khác còn quyền hợp lệ thì không được nhận job mới
            if lease is not None and lease.owner != owner and lease.expires_at > now:
                return None

            if lease is None:
                lease = WorkerLeaseRecord(id=1, owner=owner, expires_at=now)
                session.add(lease)

            # Run dở được ghi lỗi rõ ràng
            if lease.owner != owner or lease.expires_at <= now:
                running = (await session.scalars(select(RunRecord).where(RunRecord.status == "running"))).all()
                for run in running:
                    job = await session.get(JobRecord, run.id)
                    if job is not None:
                        await finish_run(session, run, "failed", {
                            "code": "WORKER_INTERRUPTED",
                            "message": "Worker đã dừng trước khi hoàn tất tác vụ.",
                            "retryable": False,
                        })

            lease.owner = owner
            lease.expires_at = now + self.lease_seconds
            # Chặn cả việc cùng một worker gọi claim thêm khi job trước còn chạy.
            active = await session.scalar(select(RunRecord.id).where(RunRecord.status == "running").limit(1))
            if active is not None:
                await session.commit()
                return None
            # Nhận job cũ nhất
            job = await session.scalar(
                select(JobRecord).join(RunRecord, RunRecord.id == JobRecord.run_id)
                .where(RunRecord.status == "queued")
                .order_by(JobRecord.created_at, JobRecord.run_id).limit(1)
            )
            if job is None:
                await session.commit()
                return None

            run = await session.get(RunRecord, job.run_id)
            run.status = "running"
            job.claimed_by = owner
            await append_event(session, run.id, "status", "running")
            claimed = Job(job.run_id, job.kind, job.thread_id, job.payload, job.checkpoint, job.answers)
            await session.commit()
            return claimed

    # Gia hạn quyền xử lý -> False yêu cầu worker dừng nếu mất quyền hoặc có lệnh hủy.
    async def heartbeat(self, owner: str, run_id: str | None = None) -> bool:
        async with self.sessions() as session:
            await Repository(session).begin_write()
            lease = await session.get(WorkerLeaseRecord, 1)
            if lease is None or lease.owner != owner or lease.expires_at <= time.time():
                return False
            lease.expires_at = time.time() + self.lease_seconds
            cancel = False
            if run_id is not None:
                job = await session.get(JobRecord, run_id)
                cancel = job.cancel_requested or job.claimed_by != owner
            await session.commit()
            return not cancel

    # 
    async def finish(self, owner: str, job: Job, outcome: JobOutcome | None, error=None, publish=None):
        async with self.sessions() as session:
            repository = Repository(session)
            await repository.begin_write()
            record = await session.get(JobRecord, job.run_id)
            run = await session.get(RunRecord, job.run_id)
            lease = await session.get(WorkerLeaseRecord, 1)
            if (run.status != "running" or record.claimed_by != owner or lease is None
                    or lease.owner != owner or lease.expires_at <= time.time()):
                return False

            # Kiểm tra hủy trong cùng transaction tránh race condition
            if record.cancel_requested:
                await finish_run(session, run, "cancelled")
            elif error is not None:
                await finish_run(session, run, "failed", error)
            elif outcome.pending_input is not None:
                # lưu điểm tiếp tục và nhả job cho worker khác, câu trả lời sẽ đưa chính run này về queued.
                record.checkpoint = outcome.checkpoint
                record.pending_input = outcome.pending_input.model_dump(mode="json")
                record.claimed_by = None
                run.status = "waiting_input"
                await append_event(session, run.id, "status", "waiting_input")
                await append_event(session, run.id, "input_required", record.pending_input)
            else:
                # metadata dataset/version và kết quả run phải được commit cùng nhau
                if publish is not None:
                    await publish(session, job, outcome)
                run.result = outcome.result.model_dump(mode="json")
                record.checkpoint = outcome.checkpoint
                await finish_run(session, run, "succeeded")

            await session.commit()
            return True

    # Giải phóng quyền nhận job khi worker dừng
    async def release(self, owner: str):
        async with self.sessions() as session:
            await Repository(session).begin_write()
            lease = await session.get(WorkerLeaseRecord, 1)
            if lease is not None and lease.owner == owner:
                lease.expires_at = 0
            await session.commit()
