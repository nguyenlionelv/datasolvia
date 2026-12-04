import asyncio
from dataclasses import replace
import json
from pathlib import Path
from uuid import uuid4

from langchain_core.messages import AIMessage
import pytest
from sqlalchemy import select

from ai_service.agent.llm.base import ModelAttempt, ModelError, ModelResponse, TokenUsage, ToolCall
from ai_service.agent.llm.orchestrator import ModelUnavailable
from ai_service.agent.results import bounded_json
from ai_service.config import Settings
from ai_service.execution.tool_runtime import ToolRuntime
from ai_service.persistence.models import ConversationTurnRecord, DatasetRecord, JobRecord, RunEventRecord, RunRecord, SessionRecord, VersionRecord
from ai_service.persistence.repositories import Repository
from ai_service.schemas.runs import CreateMessageRequest, SubmitInputRequest
from ai_service.service.runs import RunService
from ai_service.service.errors import ServiceError
from ai_service.worker import Worker
from test_tools import setup


class Models:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    async def generate(self, request):
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        message = item(request) if callable(item) else item
        calls = tuple(ToolCall(call["id"], call["name"], call["args"]) for call in message.tool_calls)
        return ModelResponse("gemini", "fixture", message, calls, None, TokenUsage(1, 1, 2))


def calls(*items):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": str(uuid4())} for name, args in items])


class FixtureSandbox:
    def __init__(self, executor):
        self.executor = executor
        self.calls = executor.calls

    def execute_tool(self, task, limits, cancel):
        return asyncio.run(self.executor.execute_tool(task, limits))


async def environment(tmp_path, responses, **settings):
    _, context, store, executor, data, engine = await setup(tmp_path)
    async with store.sessions() as session:
        original = await session.get(RunRecord, context.run_id)
        original.status = "succeeded"
        session_id = original.session_id
        await session.commit()
    runner = Worker(Settings(tmp_path, worker_poll_seconds=0.01, **settings), store.sessions, sandbox=FixtureSandbox(executor))
    runner.models = Models(responses)
    service = RunService(store.sessions)
    body = CreateMessageRequest(text="Phân tích x", dataset_id=context.dataset_id, input_version_id=context.input_version_id,
                                expected_revision=1, mode="analysis")
    return runner, service, body, session_id, context, store, engine


async def status(store, run_id):
    async with store.sessions() as session:
        return await Repository(session).get_run(run_id)


def test_agent_reads_real_tool_metrics_without_changing_dataset(tmp_path):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [
            calls(("profile_data", {"version_ref": "placeholder"})), AIMessage(content="Có 12 dòng và 5 cột."),
        ])
        runner.models.responses[0] = calls(("profile_data", {"version_ref": context.input_version_id}))
        try:
            accepted = await service.create_message(session_id, body, "one")
            assert await runner.run_once()
            response = await status(store, accepted.run_id)
            assert response.status == "succeeded" and response.output_version_id is None, response.error
            assert response.result.metrics["profile_data.row_count"] == 12
            assert response.result.tables and response.result.artifacts
            tool_messages = runner.models.requests[-1].messages
            assert any(message.type == "tool" and '"row_count": 12' in message.content for message in tool_messages)
            async with store.sessions() as session:
                dataset = await session.get(DatasetRecord, context.dataset_id)
                assert dataset.current_version_id == context.input_version_id and dataset.revision == 1
                assert len((await session.scalars(select(VersionRecord))).all()) == 1
                turns = (await session.scalars(select(ConversationTurnRecord))).all()
                assert len(turns) == 1 and turns[0].answer == response.result.text
                events = (await session.scalars(select(RunEventRecord).where(RunEventRecord.run_id == accepted.run_id))).all()
                assert any(event.envelope["type"] == "tool_result" for event in events)
                assert events[-1].envelope["type"] == "done"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_question_releases_worker_and_resumes_same_thread_after_restart(tmp_path):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [
            calls(("request_input", {"question": "Bạn muốn phân tích cột nào?"})),
        ])
        try:
            accepted = await service.create_message(session_id, body, "one")
            assert await runner.run_once()
            waiting = await status(store, accepted.run_id)
            assert waiting.status == "waiting_input" and waiting.pending_input.question
            async with store.sessions() as session:
                saved = await session.get(JobRecord, accepted.run_id)
                thread_id = saved.thread_id
                assert saved.claimed_by is None and saved.checkpoint["model_count"] == 1
                assert not (await session.scalars(select(ConversationTurnRecord))).all()
            other_session = str(uuid4())
            async with store.sessions() as session:
                session.add(SessionRecord(id=other_session, dataset_id=context.dataset_id))
                await session.commit()
            other = await service.create_message(other_session, body, "other")
            runner.models.responses.append(AIMessage(content="Một câu trả lời độc lập"))
            assert await runner.run_once()
            assert (await status(store, other.run_id)).status == "succeeded"
            await runner.queue.release(runner.owner)
            await service.submit_input(accepted.run_id, SubmitInputRequest(question_id=waiting.pending_input.question_id, answer="Cột x"), "input")
            restarted = Worker(runner.settings, store.sessions, sandbox=runner.sandbox)
            restarted.models = Models([AIMessage(content="Đã nhận cột x")])
            assert await restarted.run_once()
            assert (await status(store, accepted.run_id)).status == "succeeded"
            assert any(message.type == "tool" and message.content == "Cột x" for message in restarted.models.requests[0].messages)
            async with store.sessions() as session:
                saved = await session.get(JobRecord, accepted.run_id)
                assert saved.thread_id == thread_id and saved.checkpoint["model_count"] == 2
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_mutation_request_is_denied_and_tool_budget_is_enforced(tmp_path):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [])
        try:
            runner.models.responses = [calls(("clean_data", {"version_ref": context.input_version_id}))]
            denied = await service.create_message(session_id, body, "denied")
            assert await runner.run_once()
            assert (await status(store, denied.run_id)).error.code == "ANALYSIS_ONLY"
            assert not runner.sandbox.calls
            runner.settings = replace(runner.settings, agent_max_tools=1)
            runner.agent = None
            runner.models.responses = [calls(("profile_data", {"version_ref": context.input_version_id})),
                                       calls(("profile_data", {"version_ref": context.input_version_id}))]
            limited = await service.create_message(session_id, body, "limited")
            assert await runner.run_once()
            assert (await status(store, limited.run_id)).error.code == "TOOL_LIMIT"
            assert len(runner.sandbox.calls) == 1
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_multiple_chart_tools_are_collected_in_final_result(tmp_path, monkeypatch):
    from plotly.graph_objects import Figure

    def image(figure, path, format):
        Path(path).write_bytes(b"\x89PNG\r\n\x1a\nfixture" if format == "png" else b'<svg xmlns="http://www.w3.org/2000/svg"/>')

    monkeypatch.setattr(Figure, "write_image", image)

    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [])
        arguments = {"version_ref": context.input_version_id, "chart_type": "histogram", "columns": ["x"], "parameters": {"bins": 2}}
        runner.models.responses = [calls(("visualize_data", arguments), ("visualize_data", {**arguments, "columns": ["id"]})),
                                   AIMessage(content="Hai biểu đồ phân phối")]
        try:
            accepted = await service.create_message(session_id, body, "charts")
            assert await runner.run_once()
            response = await status(store, accepted.run_id)
            assert response.status == "succeeded", response.error
            assert len(response.result.charts) == 2
            assert len({chart.figure_json_ref for chart in response.result.charts}) == 2
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_agent_cancel_stops_active_model_call(tmp_path):
    class SlowModels:
        def __init__(self):
            self.started = asyncio.Event()
            self.cancelled = False

        async def generate(self, request):
            self.started.set()
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                self.cancelled = True
                raise

    async def run():
        runner, service, body, session_id, _, store, engine = await environment(tmp_path, [])
        runner.models = SlowModels()
        try:
            accepted = await service.create_message(session_id, body, "cancel")
            execution = asyncio.create_task(runner.run_once())
            await asyncio.wait_for(runner.models.started.wait(), 2)
            await service.cancel(accepted.run_id, "cancel")
            assert await asyncio.wait_for(execution, 2)
            assert runner.models.cancelled
            assert (await status(store, accepted.run_id)).status == "cancelled"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_agent_repairs_tool_arguments_within_budget(tmp_path):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [])
        runner.models.responses = [calls(("profile_data", {"bad": True})),
                                   calls(("profile_data", {"version_ref": context.input_version_id})),
                                   AIMessage(content="Đã phân tích sau khi sửa tham số")]
        try:
            accepted = await service.create_message(session_id, body, "repair")
            assert await runner.run_once()
            response = await status(store, accepted.run_id)
            assert response.status == "succeeded", response.error
            assert response.result.metrics["profile_data.row_count"] == 12
            assert any(warning.code == "INVALID_ARGUMENTS" for warning in response.result.warnings)
            async with store.sessions() as session:
                job = await session.get(JobRecord, accepted.run_id)
                assert job.checkpoint["tool_count"] == 2 and not job.checkpoint["failures"]
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_agent_keeps_long_error_reason_for_repair(tmp_path, monkeypatch):
    original = ToolRuntime.call
    attempts = []
    message = 'Cột "tuổi" không hợp lệ\\nHãy chọn cột x\n' * 400

    async def fail_once(runtime, name, arguments, context, limits):
        attempts.append(name)
        if len(attempts) == 1:
            raise ServiceError(422, "INVALID_DS_INPUT", message)
        return await original(runtime, name, arguments, context, limits)

    monkeypatch.setattr(ToolRuntime, "call", fail_once)

    async def run():
        runner, service, body, session_id, context, store, engine = await environment(
            tmp_path, [], agent_context_tokens=64000,
        )
        arguments = {"version_ref": context.input_version_id}

        def repair(request):
            tool_message = request.messages[-1]
            payload = json.loads(tool_message.content)
            assert payload["error"]["code"] == "INVALID_DS_INPUT"
            assert payload["error"]["retryable"] is False
            assert message.startswith(payload["error"]["message"])
            assert payload["error"]["message"].startswith('Cột "tuổi" không hợp lệ')
            assert len(tool_message.content.encode("utf-8")) <= 7000
            return calls(("profile_data", arguments))

        runner.models.responses = [calls(("profile_data", arguments)), repair, AIMessage(content="Có 12 dòng")]
        try:
            accepted = await service.create_message(session_id, body, "long-error")
            assert await runner.run_once()
            response = await status(store, accepted.run_id)
            assert response.status == "succeeded", response.error
            assert response.result.metrics["profile_data.row_count"] == 12
            assert len(attempts) == 2
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_bounded_json_keeps_small_results_and_bounds_large_metadata():
    value = {"tool_name": "profile_data", "status": "success", "metrics": {"row_count": 12},
             "warnings": [{"message": "đ" * 8000}], "artifact_refs": [str(uuid4()) for _ in range(200)]}
    original = json.dumps(value, ensure_ascii=False)
    reduced = bounded_json(value)
    assert len(reduced.encode("utf-8")) <= 7000
    assert json.loads(reduced)["metrics"] == {"row_count": 12}
    assert json.loads(reduced)["preview_omitted"] is True
    assert json.dumps(value, ensure_ascii=False) == original
    small = {"tool_name": "profile_data", "status": "error", "error": {
        "code": "INVALID_ARGUMENTS", "message": "Chọn cột x", "retryable": False,
    }}
    assert json.loads(bounded_json(small)) == small


@pytest.mark.parametrize("recover", [True, False])
def test_repair_budget_counts_consecutive_failures(tmp_path, recover):
    async def run():
        runner, service, body, session_id, context, store, engine = await environment(tmp_path, [])
        invalid = {"bad": True}
        valid = {"version_ref": context.input_version_id}
        arguments = [invalid] * 3 + [valid, invalid, valid] if recover else [invalid] * 5
        runner.models.responses = [calls(("profile_data", item)) for item in arguments]
        runner.models.responses.append(AIMessage(content="Đã hoàn thành phân tích"))
        try:
            accepted = await service.create_message(session_id, body, "repair-budget")
            assert await runner.run_once()
            response = await status(store, accepted.run_id)
            async with store.sessions() as session:
                job = await session.get(JobRecord, accepted.run_id)
                if recover:
                    assert response.status == "succeeded", response.error
                    assert job.checkpoint["tool_count"] == 6
                    assert not job.checkpoint["failures"]
                else:
                    assert response.error.code == "REPAIR_LIMIT"
                    assert job.checkpoint["tool_count"] == 4
                    assert job.checkpoint["failures"]["profile_data"] == 4
        finally:
            await engine.dispose()
    asyncio.run(run())


@pytest.mark.parametrize(("code", "cause", "expected"), [
    ("MODELS_UNAVAILABLE", "MODEL_TIMEOUT", "Model không phản hồi trong thời gian cho phép."),
    ("MODELS_UNAVAILABLE", "INVALID_MODEL_OUTPUT", "Model trả phản hồi không đúng định dạng."),
    ("MODELS_UNAVAILABLE", "PROVIDER_UNAVAILABLE", "Dịch vụ model hiện không khả dụng."),
    ("MODEL_TIMEOUT", None, "Model không phản hồi trong thời gian cho phép."),
    ("INVALID_MODEL_OUTPUT", None, "Model trả phản hồi không đúng định dạng."),
    ("DEADLINE_EXCEEDED", None, "Yêu cầu gọi model đã vượt tổng thời gian cho phép."),
    ("MODEL_REQUEST_ERROR", None, "Yêu cầu gửi tới model bị từ chối."),
    ("MODELS_UNAVAILABLE", None, "Dịch vụ model hiện không khả dụng."),
])
def test_agent_reports_model_failure_cause(tmp_path, code, cause, expected):
    async def run():
        error = ModelError(code, retryable=True)
        if code == "MODELS_UNAVAILABLE":
            attempts = ()
            if cause is not None:
                failed = ModelAttempt("invocation", "request", "run", "v1", 1, "openai", "fixture",
                                      "failed", 10, TokenUsage(), cause)
                skipped = replace(failed, number=2, provider="gemini", status="skipped", error_code="CIRCUIT_OPEN")
                attempts = (failed, skipped)
            error = ModelUnavailable(code, attempts)
        runner, service, body, session_id, _, store, engine = await environment(tmp_path, [error])
        try:
            accepted = await service.create_message(session_id, body, "model-error")
            assert await runner.run_once()
            response = await status(store, accepted.run_id)
            assert response.status == "failed"
            assert response.error.code == code
            assert response.error.message == expected
            assert response.error.retryable is True
        finally:
            await engine.dispose()
    asyncio.run(run())
