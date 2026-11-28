import asyncio
from threading import Event

from ai_service.execution.sandbox_manager import (
    SandboxLimits, SandboxManager, SandboxResult, SandboxTask,
)


class PythonExecutor:
    def __init__(self, sandbox: SandboxManager):
        self.sandbox = sandbox

    async def execute(
        self,
        task: SandboxTask,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        cancel = Event()

        # Tạo task chạy trong thread pool để tránh chặn event loop

        execution = asyncio.create_task(asyncio.to_thread(
            self.sandbox.execute, task, limits, cancel,
        ))
        try:
            # Chờ manager dừng container và thu dọn xong khi tác vụ bị hủy
            return await asyncio.shield(execution)
        except asyncio.CancelledError:
            cancel.set()
            await asyncio.gather(execution, return_exceptions=True)
            raise
