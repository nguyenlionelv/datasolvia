import json
import os
from pathlib import Path
import time
from uuid import UUID, uuid4, uuid5

from langchain_core.messages import HumanMessage, ToolMessage
from pydantic import BaseModel, Field, ValidationError

from ai_service.agent.llm.base import ModelRequest
from ai_service.agent.memory import fit_context
from ai_service.agent.policy import ANALYSIS_TOOLS, analysis_context, check_tool
from ai_service.agent.results import bounded_json, collect_result
from ai_service.execution.output_sanitizer import sanitize_output
from ai_service.service.errors import ServiceError


class InputQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AgentNodes:
    def __init__(self, job, models, registry, store, memory, checkpoints, settings, dataset, session_id):
        self.job = job
        self.models = models
        self.registry = registry
        self.store = store
        self.memory = memory
        self.checkpoints = checkpoints
        self.settings = settings
        self.dataset = dataset
        self.session_id = session_id
        self.started = time.monotonic()
        self.previous_elapsed = job.checkpoint.get("elapsed_seconds", 0)
        self.history = []
        self.system = ""

    # Hàm tính toán thời gian trôi qua và lưu checkpoint
    async def save(self, state, events=()):
        state["elapsed_seconds"] = self.previous_elapsed + time.monotonic() - self.started
        await self.checkpoints.save(state, events)

    # Hàm nạp ngữ cảnh
    async def resolve(self, state):

        # nạp memory
        entries, self.history = await self.memory.load(self.job.payload["dataset_id"],
                                                      self.job.payload["input_version_id"], 
                                                      self.session_id
                                                      )

        # lấy các system prompt và nối với ngữ cảnh dataset, summary và metadata
        prompts = Path(__file__).with_name("prompts")
        self.system = "\n".join((prompts / name).read_text(encoding="utf-8") for name in ("system.md", "analysis.md"))
        self.system += "\nContext do server cấp:\n" + json.dumps(self.dataset, ensure_ascii=False)
        self.system += "\nSummary cùng version, không thay thế metadata:\n" + json.dumps(entries, ensure_ascii=False)

        # nếu chưa có message nào thì tạo message đầu tiên từ payload text
        if not state["messages"]:
            state["messages"] = [HumanMessage(content=self.job.payload["text"])]

        # ngược lại nếu đang chờ pending_input thì lấy câu trả lời từ job.answers và thêm vào messages
        elif state["pending_input"] is not None:
            answers = self.job.answers[state["answers_seen"]:]

            if not answers or answers[0]["question_id"] != state["pending_input"]["question_id"]:
                raise ServiceError(409, "QUESTION_CONFLICT", "Thiếu câu trả lời cho checkpoint hiện tại.")
            
            state["messages"].append(ToolMessage(content=answers[0]["answer"], tool_call_id=state["question_call_id"]))
            state["answers_seen"] += 1
            state["pending_input"] = None
            state["question_call_id"] = None
        await self.save(state)
        return state

    """Hàm gọi model để lập kế hoạch bước tiếp theo
    
    Model trả về - tool call
    - nếu có tool call thì route = tools
    - nếu không có tool call thì route = answer
    - nếu tool call là request_input thì route = ask
    """
    async def plan(self, state):
        # kiểm tra giới hạn số bước lập luận
        if state["model_count"] >= 40:
            raise ServiceError(422, "AGENT_STEP_LIMIT", "Agent đã chạm giới hạn số bước lập luận.")

        # lấy danh sách tools được phép dùng
        context = analysis_context(self.job, "definition", "definition")
        tools = [tool for tool in self.registry.definitions(context) if tool["name"] in ANALYSIS_TOOLS]
        
        # request_input là hành động điều phối graph, không được gửi tới ToolRegistry
        tools.append({"name": "request_input", "description": "Hỏi người dùng khi thiếu thông tin nghiệp vụ cần thiết",
                      "parameters": InputQuestion.model_json_schema()})
        evidence = {"metrics": state["metrics"], "warnings": state["warnings"],
                    "artifact_refs": [item["artifact_id"] for item in state["artifacts"]]}
        messages = fit_context(self.system, self.history, state["messages"], tools, evidence,
                               self.settings.agent_context_tokens)
        state["model_count"] += 1

        # gọi LLM và lưu câu trả về 
        response = await self.models.generate(ModelRequest(self.job.run_id, messages, tools=tools, prompt_version="analysis-v1"))
        state["messages"].append(response.message)
        state["calls"] = [{"id": call.id, "name": call.name, "arguments": call.arguments} for call in response.tool_calls]
        questions = [call for call in state["calls"] if call["name"] == "request_input"]

        # cập nhật state dựa trên tool call trả về từ model
        if questions:
            if len(state["calls"]) != 1:
                raise ServiceError(422, "INVALID_AGENT_ACTION", "Câu hỏi bổ sung phải tách khỏi lượt thực thi tool.")
            try:
                question = InputQuestion.model_validate(questions[0]["arguments"]).question.strip()
            except ValidationError:
                raise ServiceError(422, "INVALID_AGENT_ACTION", "Câu hỏi bổ sung không hợp lệ.") from None
            if not question:
                raise ServiceError(422, "INVALID_AGENT_ACTION", "Câu hỏi bổ sung không được để trống.")
            state["pending_input"] = {"question_id": str(uuid4()), "question": question}
            state["question_call_id"] = questions[0]["id"]
            state["calls"] = []
            state["route"] = "ask"

        elif state["calls"]:
            state["route"] = "tools"
        
        else:
            state["text"] = response.text
            state["route"] = "answer"
        await self.save(state)
        return state

    # Hàm thực thi tool call mà model đã lập kế hoạch
    async def execute(self, state):
        # kiểm tra sandbox đã được cấu hình chưa
        if self.registry.runtime.executor is None:
            raise ServiceError(503, "SANDBOX_NOT_CONFIGURED", "Cần cấu hình sandbox để chạy tool phân tích.")
        
        calls = list(state["calls"])
        for call in calls:
            # nếu đã chạm giới hạn số lượt gọi tool thì dừng
            if state["tool_count"] >= self.settings.agent_max_tools:
                raise ServiceError(422, "TOOL_LIMIT", "Run đã chạm giới hạn số lượt gọi tool.")
            
            check_tool(call["name"], call["arguments"]) # check tool call có hợp lệ không
            if state["failures"].get(call["name"], 0) >= 4: # nếu tool call đã thất bại 4 lần thì dừng
                raise ServiceError(422, "REPAIR_LIMIT", "Đã hết số lần sửa lỗi cho thao tác này.")

            # tạo tool context để gọi registry, tool context có thread_id và tool_call_id để theo dõi log và event
            context = analysis_context(self.job, call["id"], str(uuid5(UUID(self.job.run_id), call["id"])))
            state["tool_count"] += 1
            await self.save(state)

            # gọi registry để thực thi tool, collect_result sẽ lưu kết quả vào ToolStore và trả về payload và event
            result = await self.registry.execute(call["name"], call["arguments"], context=context)
            payload, events = await collect_result(state, result, self.store, context)
            
            # thêm message và lưu checkpoint
            state["messages"].append(ToolMessage(content=bounded_json(payload), tool_call_id=call["id"]))
            
            if result.status == "error": # tăng số lần gọi tool thất bại nếu tool call trả về lỗi
                state["failures"][call["name"]] = state["failures"].get(call["name"], 0) + 1
            else:
                # Tool thành công kết thúc chuỗi lỗi liên tiếp của chính tool đó
                state["failures"].pop(call["name"], None)
            
            state["calls"] = state["calls"][1:]
            await self.save(state, [("tool_result", result.model_dump(mode="json")), *events])
        return state

    # hiện tại hàm này chưa thực hiện kiểm định DS
    async def validate(self, state):
        # Kết quả đã qua schema ToolResult và ToolStore, model nhận bằng chứng để chọn bước tiếp theo
        state["route"] = "plan"
        return state

    async def finalize(self, state):
        if not state["text"].strip():
            raise ServiceError(422, "EMPTY_ANSWER", "Agent chưa tạo được câu trả lời.")
        links = {f"ARTIFACT_{uuid4().hex}": artifact["download_url"] for artifact in state["artifacts"]}
        text = state["text"]
        for placeholder, url in links.items():
            text = text.replace(url, placeholder)
        text = sanitize_output(text, secrets=[os.getenv("GOOGLE_API_KEY", ""), os.getenv("OPENAI_API_KEY", "")],
                               host_paths=[self.store.storage.root], max_bytes=self.settings.agent_context_tokens)
        for placeholder, url in links.items():
            text = text.replace(placeholder, url)
        state["text"] = text
        events = [("text_delta", {"text": state["text"][start:start + 512]}) for start in range(0, len(state["text"]), 512)]
        # Chỉ phát văn bản sau khi lượt model hoàn tất để fallback không trộn hai câu trả lời
        await self.save(state, events)
        return state
