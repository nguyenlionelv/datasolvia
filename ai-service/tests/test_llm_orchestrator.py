import asyncio
from contextlib import aclosing
from dataclasses import replace
import time

from langchain_core.messages import AIMessageChunk, HumanMessage
import pytest

from ai_service.agent.llm.base import AdapterChunk, ModelError, ModelRequest
from ai_service.agent.llm.orchestrator import ModelOrchestrator, ModelUnavailable
from ai_service.config import ModelSettings


class ScriptAdapter:
    def __init__(self, provider, script):
        self.provider = provider
        self.model = provider + "-unit"
        self.script = script
        self.calls = 0
        self.closed = 0

    async def stream(self, request):
        self.calls += 1
        try:
            for item in self.script:
                if isinstance(item, float):
                    await asyncio.sleep(item)
                elif isinstance(item, Exception):
                    raise item
                else:
                    yield item
        finally:
            self.closed += 1


class MemoryJournal:
    def __init__(self):
        self.attempts = []

    async def record(self, attempt):
        self.attempts.append(attempt)


def chunk(text="", **kwargs):
    return AdapterChunk(AIMessageChunk(content=text, **kwargs))


def request():
    return ModelRequest("run-unit", [HumanMessage(content="Analyze")])


def setup(primary, fallback, **settings):
    journal = MemoryJournal()
    config = replace(ModelSettings(), **settings)
    adapters = [ScriptAdapter("gemini", primary), ScriptAdapter("openai", fallback)]
    return ModelOrchestrator(adapters, config, journal=journal), adapters, journal


def test_primary_success_usage_and_no_fallback():
    async def run():
        router, adapters, journal = setup([chunk("OK", usage_metadata={"input_tokens": 4, "output_tokens": 2, "total_tokens": 6})], [chunk("unused")])
        response = await router.generate(request())
        assert response.text == "OK" and response.provider == "gemini"
        assert response.usage.total_tokens == 6
        assert adapters[1].calls == 0 and len(journal.attempts) == 1
        assert journal.attempts[0].prompt_version == "v1"
    asyncio.run(run())


def test_timeout_fallback_and_open_circuit_skips_next_call():
    async def run():
        router, adapters, journal = setup([1.0], [chunk("fallback")], failure_threshold=1,
                                          total_timeout_seconds=0.2, attempt_timeout_seconds=0.08,
                                          first_token_timeout_seconds=0.02, fallback_reserve_seconds=0.05)
        response = await router.generate(request())
        assert response.provider == "openai"
        assert response.attempts[0].error_code == "MODEL_TIMEOUT"
        assert response.attempts[0].usage.input_tokens is None
        await router.generate(request())
        assert adapters[0].calls == 1 and adapters[0].closed == 1
        assert journal.attempts[2].status == "skipped"
    asyncio.run(run())


def test_stream_reset_discards_partial_tool_arguments():
    async def run():
        incomplete = chunk(tool_call_chunks=[{"name": "clean_data", "args": '{"x":', "id": "partial", "index": 0}])
        complete = chunk(tool_call_chunks=[{"name": "profile_data", "args": '{"version_ref":"v1"}', "id": "final", "index": 0}])
        router, _, _ = setup([chunk("draft"), incomplete, ConnectionError()], [chunk("answer"), complete])
        events = [event async for event in router.stream(request())]
        assert [event.kind for event in events] == ["start", "text", "reset", "fallback", "start", "text", "complete"]
        response = events[-1].response
        assert response.text == "answer"
        assert [(call.id, call.name, call.arguments) for call in response.tool_calls] == [("final", "profile_data", {"version_ref": "v1"})]
    asyncio.run(run())


def test_invalid_json_falls_back_without_tripping_health_breaker():
    async def run():
        partial = chunk(tool_call_chunks=[{"name": "profile_data", "args": '{"x":', "id": "x", "index": 0}])
        router, _, _ = setup([partial], [chunk("valid")], failure_threshold=1)
        response = await router.generate(request())
        assert response.provider == "openai"
        assert router.breakers[("gemini", "gemini-unit")].state == "closed"
    asyncio.run(run())


def test_nonretryable_errors_do_not_fallback_and_cancel_does_not_count_as_failure():
    async def run():
        router, adapters, _ = setup([ModelError("MODEL_REQUEST_ERROR")], [chunk("unused")])
        with pytest.raises(ModelError, match="MODEL_REQUEST_ERROR"):
            await router.generate(request())
        assert adapters[1].calls == 0
        router, adapters, journal = setup([10.0], [chunk("unused")])
        task = asyncio.create_task(router.generate(request()))
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert adapters[0].closed == 1 and adapters[1].calls == 0
        assert journal.attempts[0].status == "cancelled"
        assert router.breakers[("gemini", "gemini-unit")].failures == 0
    asyncio.run(run())


def test_total_budget_and_idle_timeout_are_bounded():
    async def run():
        router, adapters, _ = setup([chunk("a"), 1.0], [1.0], total_timeout_seconds=0.12,
                                    attempt_timeout_seconds=0.08, first_token_timeout_seconds=0.02,
                                    idle_timeout_seconds=0.02, fallback_reserve_seconds=0.04)
        start = time.monotonic()
        with pytest.raises(ModelUnavailable):
            await router.generate(request())
        assert time.monotonic() - start < 0.4
        assert [adapter.closed for adapter in adapters] == [1, 1]
    asyncio.run(run())


def test_early_stream_close_releases_probe_and_records_cancellation():
    async def run():
        router, adapters, journal = setup([chunk("draft"), 10.0], [chunk("unused")])
        breaker = router.breakers[("gemini", "gemini-unit")]
        breaker.state = "open"
        async with aclosing(router.stream(request())) as events:
            async for event in events:
                if event.kind == "text":
                    break
        assert not breaker.probing
        assert adapters[0].closed == 1 and journal.attempts[0].status == "cancelled"
    asyncio.run(run())


@pytest.mark.parametrize("metadata", [{"finish_reason": "MAX_TOKENS"}, {"status": "incomplete"}])
def test_truncated_response_uses_fallback(metadata):
    async def run():
        router, _, _ = setup([chunk("truncated", response_metadata=metadata)], [chunk("complete")])
        response = await router.generate(request())
        assert response.text == "complete"
        assert response.attempts[0].error_code == "INVALID_MODEL_OUTPUT"
    asyncio.run(run())


def test_refusal_does_not_trigger_another_provider():
    async def run():
        refusal = AdapterChunk(AIMessageChunk(content=[{"type": "refusal", "refusal": "declined"}]))
        router, adapters, _ = setup([refusal], [chunk("unused")])
        with pytest.raises(ModelError, match="MODEL_REFUSAL"):
            await router.generate(request())
        assert adapters[1].calls == 0
    asyncio.run(run())


def test_slow_journal_cannot_exceed_total_deadline():
    class SlowJournal:
        async def record(self, attempt):
            await asyncio.sleep(10)

    async def run():
        router, _, _ = setup([chunk("answer")], [chunk("unused")],
                             total_timeout_seconds=0.1, fallback_reserve_seconds=0.02)
        router.journal = SlowJournal()
        started = time.monotonic()
        with pytest.raises(ModelUnavailable, match="DEADLINE_EXCEEDED"):
            await router.generate(request())
        assert time.monotonic() - started < 0.4
    asyncio.run(run())


def test_both_open_circuits_skip_all_provider_calls():
    async def run():
        router, adapters, _ = setup([chunk("unused")], [chunk("unused")])
        for breaker in router.breakers.values():
            breaker.state = "open"
            breaker.open_until = time.monotonic() + 60
        with pytest.raises(ModelUnavailable) as error:
            await router.generate(request())
        assert [adapter.calls for adapter in adapters] == [0, 0]
        assert [attempt.error_code for attempt in error.value.attempts] == ["CIRCUIT_OPEN", "CIRCUIT_OPEN"]
    asyncio.run(run())
