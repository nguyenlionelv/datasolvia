import asyncio
from threading import Event

from ai_service.execution.sandbox_manager import SandboxLimits, SandboxManager, SandboxResult, SandboxTask
from ai_service.tools.base_tool import BaseTool


class PythonExecutor:
    def __init__(self, sandbox: SandboxManager):
        self.sandbox = sandbox

    async def execute(self, task: SandboxTask, limits: SandboxLimits | None = None) -> SandboxResult:
        return await self._execute(self.sandbox.execute, task, limits)

    async def execute_tool(self, task: SandboxTask, limits: SandboxLimits | None = None) -> SandboxResult:
        return await self._execute(self.sandbox.execute_tool, task, limits)

    async def _execute(self, function, task, limits):
        cancel = Event()
        execution = asyncio.create_task(asyncio.to_thread(function, task, limits, cancel))
        try:
            return await asyncio.shield(execution)
        except asyncio.CancelledError:
            cancel.set()
            await asyncio.gather(execution, return_exceptions=True)
            raise


class PythonExecutorTool(BaseTool):
    name = "execute_python"
    description = (
        "Chạy Python trong sandbox. Mỗi alias trong inputs là biến Python trực tiếp: "
        "alias df thì dùng df, không dùng inputs['df'] và không tự đọc đường dẫn dataset. "
        "Với output_kind='analysis', phải gán result thành dict: text là str; "
        "tables là dict tên bảng tới pandas.DataFrame; figures là dict tên biểu đồ tới Plotly Figure; "
        "artifacts là list tên file đã tạo trong /output, không phải dict. "
        "Khi không có bảng/biểu đồ dùng {}, không có file dùng []. Chỉ print() không tạo kết quả. "
        "Ví dụ với alias df thống kê null, chưa bao gồm placeholder như unknown:\n"
        "```python\n"
        "summary = df.isna().sum().rename('missing_count').to_frame()\n"
        "summary = summary.rename_axis('column').reset_index()\n"
        "result = {'text': 'Số giá trị null theo cột', 'tables': {'missing_values': summary}, "
        "'figures': {}, 'artifacts': []}\n"
        "```\n"
        "Transformation gán result chứa frame và transformer; "
        "với train_test chỉ có train được cấp cho code, transformer trả DataFrame cho test."
    )
    required_capabilities = frozenset({"read_data", "create_artifact"})
