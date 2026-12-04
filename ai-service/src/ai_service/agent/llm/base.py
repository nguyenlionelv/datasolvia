from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing
from copy import deepcopy
from dataclasses import dataclass, field
import json
from typing import Literal, Protocol
from uuid import uuid4

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, message_chunk_to_message
from pydantic import BaseModel, ValidationError


class ModelError(Exception):
    def __init__(self, code: str, *, retryable=False, trip_breaker=False, retry_after=None):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.trip_breaker = trip_breaker
        self.retry_after = retry_after

# Request tới LLM
@dataclass(frozen=True)
class ModelRequest:
    run_id: str
    messages: Sequence[BaseMessage]
    tools: Sequence[dict] = ()
    response_schema: type[BaseModel] | None = None
    prompt_version: str = "v1"
    request_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if (not self.run_id.strip() or not self.messages or not self.prompt_version.strip()
                or any(not isinstance(message, BaseMessage) for message in self.messages)):
            raise ValueError("ModelRequest cần run, messages và prompt version hợp lệ")
        if self.tools and self.response_schema is not None:
            raise ValueError("Tách lượt tool calling và lượt structured response")
        if self.response_schema is not None and not (
            isinstance(self.response_schema, type) and issubclass(self.response_schema, BaseModel)
        ):
            raise ValueError("response_schema phải là lớp Pydantic")


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True)
class ModelAttempt:
    invocation_id: str
    request_id: str
    run_id: str
    prompt_version: str
    number: int
    provider: str
    model: str
    status: Literal["succeeded", "failed", "cancelled", "skipped"]
    duration_ms: float
    usage: TokenUsage
    error_code: str | None = None


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass(frozen=True)
class ModelResponse:
    provider: str
    model: str
    message: AIMessage
    tool_calls: tuple[ToolCall, ...]
    structured: dict | None
    usage: TokenUsage
    attempts: tuple[ModelAttempt, ...] = ()

    @property
    def text(self):
        return self.message.text


@dataclass(frozen=True)
class AdapterChunk:
    message: AIMessageChunk | None = None
    structured: BaseModel | None = None


@dataclass(frozen=True)
class ModelEvent:
    kind: Literal["start", "text", "reset", "fallback", "complete"]
    provider: str
    model: str
    attempt: int
    text: str = ""
    response: ModelResponse | None = None


class ModelAdapter(Protocol):
    provider: str
    model: str

    def stream(self, request: ModelRequest) -> AsyncIterator[AdapterChunk]:
        ...


def usage_of(message) -> TokenUsage:
    reported = getattr(message, "usage_metadata", None) or {}
    return TokenUsage(*(reported.get(name) for name in ("input_tokens", "output_tokens", "total_tokens")))


def provider_error(error: Exception) -> ModelError:
    if isinstance(error, ModelError):
        return error
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    response = getattr(error, "response", None)
    status = status or getattr(response, "status_code", None)
    headers = getattr(response, "headers", {}) or {}
    retry_after = None
    try:
        value = float(headers.get("retry-after", ""))
        if 0 < value <= 3600:
            retry_after = value
    except (TypeError, ValueError):
        pass
    transient = status in {408, 429} or isinstance(status, int) and 500 <= status < 600
    connection_error = isinstance(error, (ConnectionError, TimeoutError)) or type(error).__name__ in {
        "APIConnectionError", "APITimeoutError", "ConnectError", "ConnectTimeout", "ReadTimeout",
        "WriteTimeout", "PoolTimeout", "ReadError", "WriteError", "RemoteProtocolError", "TimeoutException",
        "OpenAIResponsesServerError",
    }
    return ModelError("PROVIDER_UNAVAILABLE" if transient or connection_error else "MODEL_REQUEST_ERROR",
                      retryable=transient or connection_error, trip_breaker=transient or connection_error,
                      retry_after=retry_after if status == 429 else None)


def prepare_messages(messages, provider):
    prepared = []
    for message in messages:
        if isinstance(message, AIMessage) and message.response_metadata.get("adapter_provider") != provider:
            message = AIMessage(content=message.text, tool_calls=message.tool_calls, id=message.id)
        prepared.append(message.model_copy(deep=True))
    return prepared


def normalize_tool_schema(schema):
    definitions = schema.get("$defs", {})

    def expand(value):
        if isinstance(value, list):
            return [expand(item) for item in value]
        if not isinstance(value, dict):
            return value
        if "$ref" in value:
            prefix = "#/$defs/"
            reference = value["$ref"]
            if not reference.startswith(prefix):
                raise ValueError("Tool schema chỉ dùng tham chiếu nội bộ")
            return expand(definitions[reference[len(prefix):]])
        # Giữ tên trường trùng metadata, ví dụ tham số title trong properties
        result = {key: {name: expand(schema) for name, schema in item.items()}
                  if key == "properties" else expand(item) for key, item in value.items()
                  if key not in {"$defs", "title", "discriminator", "default"}}
        if "const" in result:
            result["enum"] = [result.pop("const")]
        return result

    expanded = expand(deepcopy(schema))
    variants = expanded.get("oneOf", expanded.get("anyOf"))
    if variants is None:
        return expanded
    # Provider cần object ở gốc, ToolInput vẫn kiểm tra ràng buộc riêng của từng operation
    properties = {}
    required = set(variants[0].get("required", []))
    for variant in variants:
        required &= set(variant.get("required", []))
        for name, value in variant.get("properties", {}).items():
            choices = properties.setdefault(name, {})
            choices[json.dumps(value, sort_keys=True)] = value
    return {
        "type": "object", "additionalProperties": False,
        "properties": {name: next(iter(choices.values())) if len(choices) == 1 else {"anyOf": list(choices.values())}
                       for name, choices in properties.items()},
        "required": sorted(required),
    }


def prepare_tools(definitions):
    return [{"name": item["name"], "description": item["description"],
             "parameters": normalize_tool_schema(item["parameters"])} for item in definitions]


async def stream_model(model, request, provider):
    try:
        async with aclosing(model.astream(prepare_messages(request.messages, provider))) as source:
            async for chunk in source:
                for normalized in normalize_chunk(chunk, request):
                    yield normalized
    except ValidationError:
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True) from None
    except Exception as error:
        raise provider_error(error) from None


def normalize_chunk(chunk, request):
    if isinstance(chunk, AIMessageChunk):
        return [AdapterChunk(message=chunk)]
    if not isinstance(chunk, dict):
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
    chunks = []
    raw = chunk.get("raw")
    if isinstance(raw, AIMessageChunk):
        chunks.append(AdapterChunk(message=raw))
    elif isinstance(raw, AIMessage):
        chunks.append(AdapterChunk(message=AIMessageChunk(**raw.model_dump(exclude={"type"}))))
    if chunk.get("parsing_error") is not None:
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
    if chunk.get("parsed") is not None:
        chunks.append(AdapterChunk(structured=request.response_schema.model_validate(chunk["parsed"])))
    return chunks


def finish_response(provider, model, aggregate, structured, request):
    if aggregate is None or aggregate.invalid_tool_calls:
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
    refusal = isinstance(aggregate.content, list) and any(
        isinstance(block, dict) and block.get("type") == "refusal" for block in aggregate.content
    )
    if refusal or aggregate.additional_kwargs.get("refusal") or aggregate.response_metadata.get("finish_reason") in {
        "SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT",
    }:
        raise ModelError("MODEL_REFUSAL")
    block = aggregate.response_metadata.get("prompt_feedback", {}).get("block_reason")
    if block not in (None, 0, "BLOCK_REASON_UNSPECIFIED"):
        raise ModelError("MODEL_REFUSAL")
    if (aggregate.response_metadata.get("finish_reason") in {"MAX_TOKENS", "length", "max_output_tokens"}
            or aggregate.response_metadata.get("status") == "incomplete"):
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
    calls = []
    for part in aggregate.tool_call_chunks:
        try:
            arguments = json.loads(part["args"])
        except (TypeError, ValueError):
            raise ModelError("INVALID_MODEL_OUTPUT", retryable=True) from None
        if not isinstance(arguments, dict) or not part.get("name"):
            raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
        calls.append(ToolCall(part.get("id") or str(uuid4()), part["name"], arguments))
    message = message_chunk_to_message(aggregate)
    message.tool_calls = [{"id": call.id, "name": call.name, "args": call.arguments, "type": "tool_call"} for call in calls]
    message.response_metadata = {**message.response_metadata, "adapter_provider": provider}
    if request.response_schema is not None and structured is None:
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
    if not message.text and not calls and structured is None:
        raise ModelError("INVALID_MODEL_OUTPUT", retryable=True)
    return ModelResponse(provider, model, message, tuple(calls),
                         structured.model_dump(mode="json") if structured is not None else None, usage_of(message))
