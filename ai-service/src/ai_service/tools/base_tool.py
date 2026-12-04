import asyncio

from pydantic import ValidationError

from ai_service.execution.output_sanitizer import sanitize_output
from ai_service.execution.sandbox_manager import SandboxLimits
from ai_service.schemas.common import ToolError
from ai_service.schemas.tools import (
    TOOL_INPUT_MODELS, TOOL_OUTPUT_MODELS, ToolContext, ToolFailure, ToolSuccess,
)
from ai_service.service.errors import ServiceError


# hàm này đóng gói các lỗi thành ToolFailur để trả về cho agent
def failure(name: str, context: ToolContext, code: str, message: str,
            retryable: bool = False) -> ToolFailure:
    return ToolFailure(
        tool_name=name, tool_call_id=context.tool_call_id, # tool bị lỗi
        operation_id=context.operation_id, status="error", # lần gọi/operation nào bị lỗi
        error=ToolError(code=code, message=sanitize_output(message), retryable=retryable),
    )


class BaseTool:
    name: str
    description: str
    required_capabilities = frozenset({"read_data"})
    timeout_seconds = 60.0
    max_output_bytes = 50_000_000

    def __init__(self, runtime):
        self.runtime = runtime # runtime là đối tượng thực thi công việc phía sau tool -> ToolRuntime giúp chuẩn bị input, sandbox và lưu kết quả

    def definition(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": TOOL_INPUT_MODELS[self.name].model_json_schema(),
            "required_capabilities": sorted(self.required_capabilities),
            "timeout_seconds": self.timeout_seconds,
            "max_output_bytes": self.max_output_bytes,
        }

    # 
    async def execute(self, arguments, *, context: ToolContext):

        # kiểm tra và chuẩn hóa tham số đầu vào
        try:
            parsed = TOOL_INPUT_MODELS[self.name].model_validate(arguments)
            arguments = parsed.model_dump(mode="json", exclude_none=True)
        except ValidationError:
            return failure(self.name, context, "INVALID_ARGUMENTS", "Tham số không đúng schema của tool.")

        # kiểm tra quyền của run
        # với tool execute_python, nếu output_kind=transformation thì cần thêm capability transform_data
        capabilities = self.required_capabilities
        if self.name == "execute_python" and arguments["output_kind"] == "transformation":
            capabilities = capabilities | {"transform_data"}
        
        if (not capabilities <= context.capabilities
                or "transform_data" in capabilities and context.mode != "preparation"):
            return failure(self.name, context, "CAPABILITY_DENIED", "Run không có quyền thực hiện thao tác này.")

        # tạo giới hạn sandbox và gọi runtime thực thi tool
        limits = SandboxLimits(timeout_seconds=self.timeout_seconds, max_output_bytes=self.max_output_bytes)
        try:
            # ở đây ToolRuntime gọi hàm call với name là tên tool
            # các tool sẽ phân biệt nhau qua name
            payload = await asyncio.wait_for(
                self.runtime.call(self.name, arguments, context, limits), self.timeout_seconds,
            )
            # kiểm tra đầu ra và lưu kết quả
            output_model = TOOL_OUTPUT_MODELS[self.name]
            output = output_model.model_validate(payload["data"])
            return ToolSuccess[output_model](
                tool_name=self.name, tool_call_id=context.tool_call_id,
                operation_id=context.operation_id, status="success", data=output,
                metrics=payload["metrics"], warnings=payload["warnings"],
                artifact_refs=payload["artifact_refs"],
                candidate_version_ref=payload.get("candidate_version_ref"),
            )
        except ServiceError as error:
            return failure(self.name, context, error.code, error.message, error.retryable)
        except TimeoutError:
            return failure(self.name, context, "TOOL_TIMEOUT", "Tool vượt thời gian thực thi.")
        except Exception:
            return failure(self.name, context, "TOOL_FAILED", "Không thể hoàn tất tool hoặc kết quả không hợp lệ.")
