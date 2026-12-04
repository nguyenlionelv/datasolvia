import asyncio
from functools import partial
import json
import logging
import os
from pathlib import Path
import signal
import sys
from uuid import uuid4

import docker

from ai_service.config import Settings, load_settings
from ai_service.execution.code_validator import validate_code
from ai_service.execution.output_sanitizer import sanitize_output
from ai_service.execution.sandbox_manager import (
    SandboxLimits, SandboxManager, SandboxResult, SandboxTask,
)
from ai_service.persistence.database import create_database_engine, create_session_factory, initialize_database
from ai_service.persistence.jobs import Job, JobOutcome, JobQueue
from ai_service.persistence.models import DatasetRecord
from ai_service.persistence.storage import Storage
from ai_service.schemas.runs import RunResult
from ai_service.service.errors import ServiceError
from ai_service.service.ingestion import IngestionService
from ai_service.tools.python_executor import PythonExecutor

# Khóa WorkerLock được sử dụng trong hàm serve() của lớp Worker
# để đảm bảo rằng chỉ có một tiến trình đang chạy tại một thời điểm.
class WorkerLock:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.stream = path.open("a+b")
        self.stream.write(b"0")
        self.stream.flush()

    def acquire(self) -> bool:
        self.stream.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def close(self):
        self.stream.close()

"""
Lớp Worker chịu trách nhiệm thực hiện các tác vụ từ hàng đợi queue và quản lý vòng
đời. Nó sử dụng lock để đảm bảo rằng chỉ có một tiến trình Worker đang chạy tại một
thời điểm, và nó có thể xử lý các loại tác vụ khác nhau.


"""
class Worker:
    def __init__(
        self, settings: Settings, sessions, handlers=None,
        sandbox: SandboxManager | None = None,
    ):
        self.sandbox = sandbox
        self.models = None
        self.agent = None
        self.settings = settings # Cấu hình
        self.sessions = sessions # List Session
        self.storage = Storage(settings)
        self.ingestion = IngestionService(sessions, self.storage) # Logic xử lý Ingestion
        self.queue = JobQueue(sessions, settings.worker_lease_seconds)
        self.owner = str(uuid4()) # Mỗi Worker sẽ có một ID duy nhất để xác định các tác vụ mà nó đang xử lý
        self.stopping = asyncio.Event() # Sự kiện asyncio cho phép dừng Worker một cách an toàn, giúp dễ quản lý hơn
        # handles là dict ánh xạ kind tác vụ với hàm xử lý tương ứng
        self.handlers = handlers or {"ingestion": self.import_csv, "agent": self.run_agent}

    def get_models(self):
        if self.models is None:
            from ai_service.agent.llm.factory import create_orchestrator
            from ai_service.persistence.model_journal import ModelJournal

            self.models = create_orchestrator(journal=ModelJournal(self.sessions))
        return self.models

    async def execute_python(
        self,
        task: SandboxTask,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        if self.sandbox is None:
            raise ServiceError(503, "SANDBOX_NOT_CONFIGURED", "Sandbox chưa được cấu hình.")

        return await PythonExecutor(self.sandbox).execute(task, limits)

    # Hàm run_agent thực hiện việc chạy tác vụ agent, nếu agent chưa được khởi tạo thì sẽ tạo mới
    # và sau đó gọi phương thức run của agent để thực hiện tác vụ.
    async def run_agent(self, job: Job) -> JobOutcome:
        from ai_service.agent.runner import AgentRunner

        if self.agent is None:
            try:
                models = self.get_models()
            except ValueError:
                raise ServiceError(503, "MODEL_NOT_CONFIGURED", "Cần cấu hình API key và model chính/dự phòng trong AI worker.") from None
            executor = PythonExecutor(self.sandbox) if self.sandbox is not None else None
            self.agent = AgentRunner(self.settings, self.sessions, self.storage, models, executor, self.owner)
        return await self.agent.run(job)

    # Hàm import_csv thực hiện việc nhập dữ liệu từ tệp CSV vào hệ thống
    async def import_csv(self, job: Job) -> JobOutcome:
        payload = job.payload
        attempt_key = f"runs/{job.run_id}/{self.owner}"
        attempt = self.storage.path(attempt_key)
        attempt.mkdir(parents=True, exist_ok=True)
        snapshot = attempt / "snapshot.parquet"
        manifest = attempt / "result.json"
        original = self.storage.path(payload["original_key"])
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        environment["OPENBLAS_NUM_THREADS"] = "1"
        environment["OMP_NUM_THREADS"] = "1"
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-B", "-m", "ai_service.service.import_job",
            str(original), str(snapshot), str(manifest), payload["version_id"], str(os.getpid()),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            env=environment,
        )
        try:
            await asyncio.wait_for(process.wait(), timeout=120)
            if process.returncode != 0 or not manifest.is_file() or manifest.stat().st_size > 4_000_000:
                raise ServiceError(500, "IMPORT_FAILED", "Không thể đọc CSV trong tiến trình nhập dữ liệu.")
            imported = json.loads(manifest.read_text(encoding="utf-8"))
            if "error" in imported:
                error = imported["error"]
                raise ServiceError(422, error["code"], error["message"], error["retryable"])

            imported["snapshot_key"] = f"{attempt_key}/snapshot.parquet"
            preview = imported["preview"]
            return JobOutcome(
                result=RunResult(
                    text="Đã nhập CSV và tạo phiên bản dữ liệu ban đầu.",
                    metrics={"row_count": preview["total_rows"], "column_count": len(preview["columns"])},
                    tables=[preview], charts=[], artifacts=[], warnings=[], suggested_next_steps=[],
                ),
                imported=imported,
            )
        except TimeoutError as error:
            raise ServiceError(504, "IMPORT_TIMEOUT", "Nhập CSV vượt thời gian cho phép.") from error
        finally:
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=3)
                except TimeoutError:
                    process.kill()
                    await process.wait()

    def cleanup_attempt(self, run_id: str):
        attempt = self.storage.path(f"runs/{run_id}/{self.owner}")
        for name in ("snapshot.parquet", "result.json"):
            (attempt / name).unlink(missing_ok=True)
        if attempt.exists() and not any(attempt.iterdir()):
            attempt.rmdir()

    async def execute(self, job: Job) -> JobOutcome:
        if job.kind == "agent":
            async with self.sessions() as session:
                dataset = await session.get(DatasetRecord, job.payload["dataset_id"])
                if (dataset.current_version_id != job.payload["input_version_id"]
                        or dataset.revision != job.payload["expected_revision"]):
                    raise ServiceError(409, "VERSION_CONFLICT", "Phiên bản dữ liệu đã thay đổi trước khi thực thi.")

        handler = self.handlers.get(job.kind)
        if handler is None:
            raise ServiceError(500, "UNKNOWN_JOB", "Loại tác vụ chưa được hỗ trợ.")
        return await handler(job)

    async def run_once(self) -> bool:
        job = await self.queue.claim(self.owner)
        if job is None:
            return False

        task = asyncio.create_task(self.execute(job))
        outcome = None
        error = None
        try:
            while not task.done():
                await asyncio.wait({task}, timeout=self.settings.worker_poll_seconds)
                if self.stopping.is_set() or not await self.queue.heartbeat(self.owner, job.run_id):
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                    if self.stopping.is_set():
                        error = {
                            "code": "WORKER_INTERRUPTED", "message": "Worker đã dừng trước khi hoàn tất tác vụ.",
                            "retryable": False,
                        }
                    break

            if not task.cancelled():
                outcome = task.result()
        except ServiceError as failure:
            error = {"code": failure.code, "message": failure.message, "retryable": failure.retryable}
        except asyncio.CancelledError:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            raise
        except Exception as failure:
            logging.getLogger(__name__).error("Job failed: %s (%s)", job.run_id, type(failure).__name__)
            error = {"code": "JOB_FAILED", "message": "Không thể hoàn tất tác vụ.", "retryable": False}

        try:
            finished = await self.queue.finish(
                self.owner, job, outcome, error,
                publish=self.ingestion.publish if job.kind == "ingestion" else None,
            )
            if finished and job.kind == "agent" and self.agent is not None:
                try:
                    await self.agent.summarize(job)
                except Exception as failure:
                    # Lỗi tóm tắt giữ nguyên lịch sử và không đổi trạng thái run đã kết thúc
                    logging.getLogger(__name__).warning("Memory update failed: %s", type(failure).__name__)
            return finished
        finally:
            self.cleanup_attempt(job.run_id)

    async def serve(self):
        lock = WorkerLock(self.settings.db_dir / "worker.lock")
        try:
            while not self.stopping.is_set():
                if lock.acquire():
                    if self.sandbox is not None:
                        await asyncio.to_thread(self.sandbox.cleanup_run)
                    break
                await asyncio.sleep(self.settings.worker_poll_seconds)

            while not self.stopping.is_set():
                worked = await self.run_once()
                if not worked:
                    await asyncio.sleep(self.settings.worker_poll_seconds)
        finally:
            await self.queue.release(self.owner)
            lock.close()

# Hàm chạy Worker
async def run_worker():
    # B1. Load cấu hình từ biến môi trường hoặc mặc định
    settings = load_settings()
    # B2. Tạo engine kết nối cơ sở dữ liệu và khởi tạo các bảng
    engine = create_database_engine(settings)
    docker_client = None
    try:
        await initialize_database(engine)
        # B3. Tạo 1 đối tượng Worker và bắt đầu các tác vụ từ hàng đợi
        sandbox = None
        if settings.sandbox_image is not None:
            docker_client = docker.from_env(timeout=5)
            daemon_runtime = settings.sandbox_runtime_dir or str(settings.runtime_dir)
            if settings.sandbox_runtime_dir is None and Path("/.dockerenv").exists():
                container = docker_client.containers.get(os.environ["HOSTNAME"])
                daemon_runtime = next(
                    mount["Source"] for mount in container.attrs["Mounts"]
                    if mount["Destination"] == str(settings.runtime_dir)
                )

            sandbox = SandboxManager(
                docker_client, settings.sandbox_image, settings.runtime_dir, daemon_runtime,
                validate_code=validate_code,
                sanitize_output=partial(
                    sanitize_output,
                    secrets=[os.getenv("GOOGLE_API_KEY", ""), os.getenv("OPENAI_API_KEY", "")],
                    host_paths=[settings.runtime_dir, daemon_runtime],
                ),
            )
        worker = Worker(settings, create_session_factory(engine), sandbox=sandbox)
        loop = asyncio.get_running_loop()
        for signum in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(signum, worker.stopping.set)
            except NotImplementedError:
                signal.signal(signum, lambda number, frame: loop.call_soon_threadsafe(worker.stopping.set))
        await worker.serve()
    finally:
        if docker_client is not None:
            docker_client.close()
        await engine.dispose()


def main():
    logging.basicConfig(level=logging.INFO) # Ghi lại cấu hình
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
