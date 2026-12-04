from typing import TypedDict

from langchain_core.messages import BaseMessage


class AgentState(TypedDict, total=False):
    messages: list[BaseMessage] # cuộc hội thoại hiện tại
    calls: list[dict] # tools mà model đang gọi

    # Theo dõi số lần gọi và lỗi
    tool_count: int # 
    model_count: int
    failures: dict[str, int]

    elapsed_seconds: float # thời gian xử lý đã trôi qua

    # # quản lý câu hỏi bổ sung
    answers_seen: int
    pending_input: dict | None
    question_call_id: str | None

    # kết quả cuối cùng
    text: str
    tables: list[dict]
    charts: list[dict]
    artifacts: list[dict]
    metrics: dict
    warnings: list[dict]


    route: str # node tiếp theo mà agent sẽ đi, ví dụ "plan", "tool", "model", "finalize"


def initial_state() -> AgentState:
    return AgentState(messages=[], calls=[], tool_count=0, model_count=0, failures={},
                      elapsed_seconds=0, answers_seen=0, pending_input=None,
                      question_call_id=None, text="", tables=[], charts=[], artifacts=[],
                      metrics={}, warnings=[], route="plan")
