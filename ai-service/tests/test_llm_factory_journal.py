import asyncio
from dataclasses import replace

import pytest
from sqlalchemy import select

from ai_service.agent.llm import factory
from ai_service.agent.llm.base import ModelAttempt, TokenUsage
from ai_service.config import ModelSettings
from ai_service.persistence.model_journal import ModelJournal
from ai_service.persistence.models import ModelAttemptRecord
from ai_service.worker import Worker
from test_tools import setup


def test_factory_configures_two_providers_and_checks_secrets_without_printing_them(monkeypatch):
    calls = []

    class Adapter:
        def __init__(self, provider, model, key, timeout, tokens):
            self.provider = provider
            self.model = model
            calls.append((provider, model, key, timeout, tokens))

    monkeypatch.setattr(factory, "GeminiAdapter", lambda *args: Adapter("gemini", *args))
    monkeypatch.setattr(factory, "OpenAIAdapter", lambda *args: Adapter("openai", *args))
    config = ModelSettings(model="primary", fallback_model="fallback")
    configured = factory.create_orchestrator(config, environ={"GOOGLE_API_KEY": "fake-google", "OPENAI_API_KEY": "fake-openai"})
    assert [(adapter.provider, adapter.model) for adapter in configured.adapters] == [("gemini", "primary"), ("openai", "fallback")]
    assert [item[3] for item in calls] == [20, 20]
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        factory.create_orchestrator(config, environ={})
    with pytest.raises(ValueError, match="LLM_FALLBACK_MODEL"):
        factory.create_orchestrator(replace(config, fallback_model=""), environ={})


def test_worker_reuses_orchestrator_across_calls(tmp_path, monkeypatch):
    from ai_service.config import Settings

    configured = object()
    calls = []

    def build(**kwargs):
        calls.append(kwargs)
        return configured

    monkeypatch.setattr(factory, "create_orchestrator", build)
    worker = Worker(Settings(tmp_path), None)
    assert worker.get_models() is worker.get_models() is configured
    assert len(calls) == 1 and isinstance(calls[0]["journal"], ModelJournal)


def test_journal_persists_unknown_usage_as_null_and_model_per_run(tmp_path):
    async def run():
        _, context, store, _, _, engine = await setup(tmp_path)
        journal = ModelJournal(store.sessions)
        try:
            failed = ModelAttempt("invocation", "request", context.run_id, "prompt-v2", 1,
                                  "gemini", "configured-model", "failed", 20, TokenUsage(), "MODEL_TIMEOUT")
            succeeded = replace(failed, number=2, provider="openai", model="fallback-model", status="succeeded",
                                usage=TokenUsage(7, 3, 10), error_code=None)
            await journal.record(failed)
            await journal.record(succeeded)
            async with store.sessions() as session:
                records = (await session.scalars(select(ModelAttemptRecord).order_by(ModelAttemptRecord.attempt_number))).all()
                assert len(records) == 2
                assert records[0].input_tokens is None
                assert records[1].total_tokens == 10 and records[1].run_id == context.run_id
                assert records[0].prompt_version == "prompt-v2"
        finally:
            await engine.dispose()
    asyncio.run(run())
