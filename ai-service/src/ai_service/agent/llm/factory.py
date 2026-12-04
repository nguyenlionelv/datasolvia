import os

from ai_service.agent.llm.gemini import GeminiAdapter
from ai_service.agent.llm.openai import OpenAIAdapter
from ai_service.agent.llm.orchestrator import ModelOrchestrator
from ai_service.config import load_model_settings


def create_orchestrator(settings=None, *, journal=None, environ=None):
    values = os.environ if environ is None else environ
    settings = settings or load_model_settings(values)
    if not settings.model.strip() or not settings.fallback_model.strip():
        raise ValueError("Cần LLM_MODEL và LLM_FALLBACK_MODEL để bật hai provider")
    keys = {"gemini": values.get("GOOGLE_API_KEY", "").strip(),
            "openai": values.get("OPENAI_API_KEY", "").strip()}
    if not all(keys.values()):
        raise ValueError("Cần cấu hình GOOGLE_API_KEY và OPENAI_API_KEY trong AI worker")
    classes = {"gemini": GeminiAdapter, "openai": OpenAIAdapter}
    adapters = [classes[provider](model, keys[provider], settings.attempt_timeout_seconds, settings.max_output_tokens)
                for provider, model in ((settings.provider, settings.model),
                                        (settings.fallback_provider, settings.fallback_model))]
    return ModelOrchestrator(adapters, settings, journal=journal)
