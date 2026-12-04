import asyncio

from sqlalchemy import select

from ai_service.agent.graph import create_graph
from ai_service.agent.llm.base import ModelError
from ai_service.agent.memory import AgentMemory
from ai_service.agent.nodes import AgentNodes
from ai_service.agent.results import final_result
from ai_service.agent.state import initial_state
from ai_service.execution.tool_runtime import RunDataContext, ToolRuntime
from ai_service.persistence.checkpoints import Checkpoints, decode_state, encode_state
from ai_service.persistence.jobs import JobOutcome
from ai_service.persistence.models import DatasetRecord, RunRecord
from ai_service.persistence.tool_store import ToolStore
from ai_service.schemas.runs import PendingInput
from ai_service.service.errors import ServiceError
from ai_service.tools.registry import ToolRegistry


class AgentRunner:
    def __init__(self, settings, sessions, storage, models, executor, owner):
        self.settings = settings
        self.sessions = sessions
        self.storage = storage
        self.models = models
        self.executor = executor
        self.owner = owner
        self.memory = AgentMemory(sessions, models, settings)

    async def run(self, job):

        # Đang khóa preparation mode
        if job.payload["mode"] != "analysis":
            raise ServiceError(422, "MODE_NOT_SUPPORTED", "Chuẩn bị dữ liệu sẽ được hỗ trợ ở SYS-09.")

        #
        async with self.sessions() as session:
            run = await session.get(RunRecord, job.run_id)
            dataset = await session.get(DatasetRecord, job.payload["dataset_id"])
            session_id = run.session_id
            metadata = {"dataset_id": dataset.id, "input_version_id": job.payload["input_version_id"],
                        "revision": job.payload["expected_revision"], "row_count": dataset.row_count,
                        "columns": dataset.columns}

        # Khởi tạo và kết nối các thành phần agent
        store = ToolStore(self.sessions, self.storage)
        registry = ToolRegistry(ToolRuntime(store, self.executor, RunDataContext(job.payload["dataset_id"])))
        checkpoints = Checkpoints(self.sessions, job.run_id, self.owner)

        # tạo state ban đầu/ đọc state từ checkpoint nếu có
        state = decode_state(job.checkpoint) if job.checkpoint else initial_state()
        
        # tạo các node agent và chạy graph
        nodes = AgentNodes(job, self.models, registry, store, self.memory, checkpoints,
                           self.settings, metadata, session_id)
        remaining = self.settings.agent_timeout_seconds - state["elapsed_seconds"]
        try:
            async with asyncio.timeout(max(0, remaining)):
                state = await create_graph(nodes).ainvoke(state, {"recursion_limit": 130,
                                                                 "configurable": {"thread_id": job.thread_id}})
        except ModelError as error:
            cause = error.code
            if cause == "MODELS_UNAVAILABLE":
                # Bỏ lượt circuit đang mở, dùng nguyên nhân của lần gọi thực sự thất bại gần nhất
                cause = next((attempt.error_code for attempt in reversed(getattr(error, "attempts", ()))
                              if attempt.status == "failed"), cause)
            message = {
                "MODEL_TIMEOUT": "Model không phản hồi trong thời gian cho phép.",
                "DEADLINE_EXCEEDED": "Yêu cầu gọi model đã vượt tổng thời gian cho phép.",
                "INVALID_MODEL_OUTPUT": "Model trả phản hồi không đúng định dạng.",
                "MODEL_REFUSAL": "Model từ chối phản hồi yêu cầu này.",
                "MODEL_REQUEST_ERROR": "Yêu cầu gửi tới model bị từ chối.",
            }.get(cause, "Dịch vụ model hiện không khả dụng.")
            raise ServiceError(503, error.code, message, error.retryable) from None
        except TimeoutError:
            raise ServiceError(422, "AGENT_TIMEOUT", "Run đã vượt tổng thời gian xử lý cho phép.") from None
        checkpoint = encode_state(state)
        
        # nếu có pending_input thì trả về JobOutcome với pending_input, ngược lại trả về JobOutcome với result
        if state["pending_input"] is not None:
            return JobOutcome(pending_input=PendingInput.model_validate(state["pending_input"]), checkpoint=checkpoint)
        return JobOutcome(result=final_result(state), checkpoint=checkpoint)

    # cập nhật memory dài hạn
    async def summarize(self, job):
        async with self.sessions() as session:
            status = await session.scalar(select(RunRecord.status).where(RunRecord.id == job.run_id))
        if status in {"succeeded", "failed"}:
            async with asyncio.timeout(60):
                await self.memory.update(job)
