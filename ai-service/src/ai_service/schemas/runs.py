"""Pydantic: Trạng thái, kết quả, readiness và lỗi

(SYS-01)
"""
from typing import Literal, Self

from pydantic import StrictStr, model_validator

from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.charts import ChartData, TableData
from ai_service.schemas.common import (
    AgentMode,
    DSWarning,
    NonBlankText,
    NonNegativeInt,
    ResourceId,
    Scalar,
    ToolError,
    WireModel,
)

# Các trạng thái của khi khởi tạo agent
RunStatus = Literal[
    "queued",
    "running",
    "waiting_input",
    "succeeded",
    "failed",
    "cancelled",
]

Readiness = Literal[
    "ready",
    "needs_attention",
    "not_applicable",
]

# Yêu cầu khởi tạo agent
class CreateMessageRequest(WireModel):
    text: NonBlankText # câu hỏi, yêu cầu người dùng
    dataset_id: ResourceId # dataset
    input_version_id: ResourceId # version
    expected_revision: NonNegativeInt # revision đang được dùng để khởi tạo run, nếu revision của dataset đã thay đổi thì từ chối khởi tạo run
    mode: AgentMode # chế độ agent, phân tích hay chuẩn bị dữ liệu


# Xác nhận tiếp nhận yêu cầu khởi tạo agent
class RunAccepted(WireModel):
    session_id: ResourceId
    run_id: ResourceId

# Câu trả lời cho câu hỏi thêm từ agent
"""VD:
{
  "question_id": "question-001",
  "answer": "Cột mục tiêu là churn"
}
"""
class SubmitInputRequest(WireModel):
    question_id: ResourceId
    answer: NonBlankText

# Câu hỏi thêm từ agent
"""VD:
{
  "question_id": "question-001",
  "question": "Cột mục tiêu là gì?"
}
"""
class PendingInput(WireModel):
    question_id: ResourceId
    question: NonBlankText

# Model này chứa nội dung kết quả
class RunResult(WireModel):
    text: StrictStr
    metrics: dict[StrictStr, Scalar]
    tables: list[TableData]
    charts: list[ChartData]
    artifacts: list[Artifact]
    warnings: list[DSWarning]
    suggested_next_steps: list[StrictStr]

# Phản hồi kết quả bao gồm nội dung và các thông tin trạng thái, readiness, lỗi và input
class RunResponse(WireModel):
    session_id: ResourceId
    run_id: ResourceId
    status: RunStatus
    input_version_id: ResourceId | None
    output_version_id: ResourceId | None
    readiness: Readiness
    result: RunResult | None
    error: ToolError | None
    pending_input: PendingInput | None

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        if self.status == "succeeded":
            if (self.result is None or self.error is not None or self.pending_input is not None):
                raise ValueError("Run thành công cần result")
            return self

        if self.result is not None or self.output_version_id is not None:
            raise ValueError("Run chưa thành công không được công bố result/version.")

        if self.readiness != "not_applicable":
            raise ValueError("Run chưa thành công phải dùng readiness=not_applicable")

        if self.status == "failed":
            if self.error is None or self.pending_input is not None:
                raise ValueError("Run thất bại cần error và không có pending_input.")
            return self

        if self.error is not None:
            raise ValueError("Chỉ run thất bại mới có error.")

        if self.status == "waiting_input":
            if self.pending_input is None:
                raise ValueError("Run waiting_input cần pending_input.")
        elif self.pending_input is not None:
            raise ValueError("pending_input chỉ xuất hiện khi waiting_input.")

        return self