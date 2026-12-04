import asyncio
from dataclasses import replace
import json
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
import pytest
from sqlalchemy import select

from ai_service.agent.llm.base import ModelResponse, TokenUsage
from ai_service.agent.memory import AgentMemory, fit_context
from ai_service.persistence.memory import MemoryStore
from ai_service.persistence.models import ConversationTurnRecord, JobRecord, MemorySummaryRecord, SessionRecord
from ai_service.service.errors import ServiceError
from test_agent import Models, environment


class SummaryModels(Models):
    def __init__(self):
        super().__init__([AIMessage(content=f"Kết quả {i}") for i in range(12)])
        self.batches = []
        self.fail_summary = False

    async def generate(self, request):
        if request.response_schema is None:
            return await super().generate(request)
        self.requests.append(request)
        self.batches.append(json.loads(request.messages[-1].content))
        if self.fail_summary:
            raise ConnectionError("fixture")
        versions = {item["version_id"] for item in self.batches[-1]["new"]}
        structured = {"entries": [{"version_id": version, "text": f"Summary batch {len(self.batches)}"} for version in versions]}
        return ModelResponse("gemini", "fixture", AIMessage(content=json.dumps(structured)), (), structured, TokenUsage())


def test_summary_batches_4_5_6_10_and_cross_session_version_isolation(tmp_path):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [])
        runner.models = SummaryModels()
        try:
            for i in range(10):
                accepted = await service.create_message(session_id, replace_request(body, f"Câu hỏi {i}"), str(i))
                assert await runner.run_once()
                async with store.sessions() as session:
                    summary = await session.get(MemorySummaryRecord, context.dataset_id)
                    if i < 4:
                        assert summary is None
                    else:
                        assert summary.last_summarized_seq == (5 if i < 9 else 10)
            assert len(runner.models.batches) == 2
            assert runner.models.batches[1]["previous"][0]["text"] == "Summary batch 1"
            async with store.sessions() as session:
                job_record = await session.get(JobRecord, accepted.run_id)
                from ai_service.persistence.jobs import Job
                job = Job(job_record.run_id, job_record.kind, job_record.thread_id, job_record.payload, job_record.checkpoint, job_record.answers)
            assert not await runner.agent.memory.update(job)
            other_session = str(uuid4())
            async with store.sessions() as session:
                session.add(SessionRecord(id=other_session, dataset_id=context.dataset_id))
                await session.commit()
            entries, history = await runner.agent.memory.load(context.dataset_id, context.input_version_id, other_session)
            assert entries[0]["text"] == "Summary batch 2" and history == []
            assert await runner.agent.memory.load(context.dataset_id, str(uuid4()), other_session) == ([], [])
            assert await runner.agent.memory.load(str(uuid4()), context.input_version_id, other_session) == ([], [])
            # Đối tượng mới đọc lại từ SQLite, không phụ thuộc cache của worker cũ
            restarted = AgentMemory(store.sessions, runner.models, runner.settings)
            assert (await restarted.load(context.dataset_id, context.input_version_id, other_session))[0] == entries
            async with store.sessions() as session:
                summary = await session.get(MemorySummaryRecord, context.dataset_id)
                assert summary.revision == 2 and len(summary.sources) == 10
        finally:
            await engine.dispose()
    asyncio.run(run())


def replace_request(body, text):
    return body.model_copy(update={"text": text})


def test_summary_failure_keeps_cursor_history_and_successful_run(tmp_path):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [])
        runner.models = SummaryModels()
        runner.models.fail_summary = True
        try:
            for i in range(11):
                accepted = await service.create_message(session_id, replace_request(body, f"Câu hỏi {i}"), str(i))
                assert await runner.run_once()
            async with store.sessions() as session:
                from ai_service.persistence.models import RunRecord
                assert (await session.get(RunRecord, accepted.run_id)).status == "succeeded"
                assert await session.get(MemorySummaryRecord, context.dataset_id) is None
                assert len((await session.scalars(select(ConversationTurnRecord))).all()) == 11
                other_session = str(uuid4())
                session.add(SessionRecord(id=other_session, dataset_id=context.dataset_id))
                await session.commit()
            previous, turns = await MemoryStore(store.sessions).batch(context.dataset_id)
            assert previous["cursor"] == 0 and len(turns) == 5
            entries, history = await runner.agent.memory.load(context.dataset_id, context.input_version_id, other_session)
            assert entries == []
            assert [message.content for message in history[::2]] == [f"Câu hỏi {i}" for i in range(11)]
            current = [HumanMessage(content="Hỏi tiếp")]
            messages = fit_context("Quy tắc", history, current, [], {}, runner.settings.agent_context_tokens)
            assert messages[1:-1] == history
            trimmed = fit_context("Quy tắc", history, current, [], {}, 2000)
            assert len(trimmed) < len(messages) and trimmed[-1].content == "Hỏi tiếp"
            assert trimmed[-3].content == "Câu hỏi 10"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_context_trimming_keeps_tool_pairs_and_rejects_oversized_current_input():
    current = [HumanMessage(content="question"),
               AIMessage(content="", tool_calls=[{"id": "old", "name": "profile_data", "args": {}}]),
               ToolMessage(content="x" * 5000, tool_call_id="old"),
               AIMessage(content="", tool_calls=[{"id": "new", "name": "profile_data", "args": {}}]),
               ToolMessage(content="small result", tool_call_id="new")]
    selected = fit_context("rules", [], current, [], {}, 2000)
    assert selected[1].content == "question"
    assert [message.tool_call_id for message in selected if message.type == "tool"] == ["new"]
    with pytest.raises(ServiceError, match="ngữ cảnh"):
        fit_context("rules", [], [HumanMessage(content="x" * 5000)], [], {}, 1000)
