import asyncio
from contextlib import aclosing
from dataclasses import replace
import time
from uuid import uuid4

from ai_service.agent.llm.base import (
    ModelAttempt, ModelError, ModelEvent, TokenUsage, finish_response, provider_error, usage_of,
)
from ai_service.agent.llm.circuit_breaker import CircuitBreaker


class ModelUnavailable(ModelError):
    def __init__(self, code, attempts):
        super().__init__(code, retryable=True)
        self.attempts = tuple(attempts)


class ModelOrchestrator:
    def __init__(self, adapters, settings, *, journal=None):
        self.adapters = tuple(adapters) # danh sách model
        self.settings = settings # 
        self.journal = journal
        self.breakers = {
            (adapter.provider, adapter.model): CircuitBreaker(settings.failure_threshold, settings.cooldown_seconds)
            for adapter in self.adapters
        }
        if len(self.adapters) != 2 or len(self.breakers) != 2:
            raise ValueError("Orchestrator cần hai adapter khác nhau")

    async def generate(self, request):
        # Gom stream thành một kết quả hoàn chỉnh để bên gọi nhận bằng await
        # async with dùng aclosing để gọi await events.aclose() khi rời khối
        # Đóng generator cả khi return sớm, có lỗi hoặc coroutine bị hủy
        async with aclosing(self.stream(request)) as events:
            # async for chờ từng sự kiện bất đồng bộ, nhường event loop khi phải chờ
            async for event in events:
                # Chỉ lấy kết quả đã ghép và kiểm tra xong
                # Bỏ qua các sự kiện trung gian start, text, reset và fallback
                if event.kind == "complete":
                    return event.response

        # Chỉ tới đây nếu stream kết thúc bình thường mà không phát complete
        # Exception từ stream được truyền thẳng về bên gọi
        raise ModelUnavailable("MODELS_UNAVAILABLE", ())

    async def record(self, attempt, attempts, deadline):
        attempts.append(attempt)
        if self.journal is not None:
            try:
                await asyncio.wait_for(self.journal.record(attempt), max(0, deadline - time.monotonic()))
            except TimeoutError:
                raise ModelUnavailable("DEADLINE_EXCEEDED", attempts) from None

    async def stream(self, request):

        # Có yield nên đây là async generator, bên gọi đọc sự kiện bằng async for
        # Các lần thử model chính và dự phòng cùng thuộc một invocation
        invocation_id = str(uuid4())
        deadline = time.monotonic() + self.settings.total_timeout_seconds 
        # mốc thời gian tối đa cho toàn bộ quá trình gọi model, bao gồm cả fallback
        attempts = []

        # thử các adapter từ adapter chính đến dự phòng
        for position, adapter in enumerate(self.adapters):
            
            # monotonic đo thời gian trôi qua, không bị ảnh hưởng khi đồng hồ hệ thống đổi
            remaining = deadline - time.monotonic()
            # position=0 là model chính, giữ lại thời gian để còn thử model dự phòng
            reserve = self.settings.fallback_reserve_seconds if position == 0 else 0
            # Lấy giới hạn nhỏ hơn giữa thời gian mỗi lần thử và phần ngân sách được phép dùng
            budget = min(self.settings.attempt_timeout_seconds, remaining - reserve)
            
            circuit = self.breakers[(adapter.provider, adapter.model)]
            # lease là quyền thử gọi do circuit breaker cấp, có thể bị từ chối khi circuit mở
            lease = circuit.acquire() if budget > 0 else None
            started = time.monotonic()

            common = dict(invocation_id=invocation_id, request_id=request.request_id,
                          run_id=request.run_id, prompt_version=request.prompt_version,
                          number=position + 1, provider=adapter.provider, model=adapter.model)
            # Không gọi provider nếu đang bị tạm chặn hoặc không còn ngân sách cho lần thử này
            if lease is None:
                code = "CIRCUIT_OPEN" if budget > 0 else "DEADLINE_EXCEEDED"
                await self.record(ModelAttempt(**common, status="skipped", duration_ms=0,
                                               usage=TokenUsage(0, 0, 0), error_code=code), attempts, deadline)
                continue
            
            # aggregate ghép các message chunk, structured giữ output theo schema nếu có
            aggregate = None
            structured = None
            error = None
            emitted_text = False
            try:
                # position=1 nghĩa là đang thử model dự phòng
                # yield gửi sự kiện cho bên đọc rồi tạm dừng đến khi bên đọc yêu cầu tiếp
                if position:
                    yield ModelEvent("fallback", adapter.provider, adapter.model, position + 1)
                yield ModelEvent("start", adapter.provider, adapter.model, position + 1)
                # Đóng stream của adapter khi đọc xong, gặp lỗi hoặc bị hủy
                async with aclosing(adapter.stream(request)) as chunks:
                    first = True
                    while True:
                        # Chờ chunk đầu theo first_token_timeout, các chunk sau theo idle_timeout
                        # Chunk đầu có thể chỉ chứa metadata, chưa có text
                        timeout = self.settings.first_token_timeout_seconds if first else self.settings.idle_timeout_seconds
                        # Mỗi lần chờ còn phải nằm trong ngân sách model và deadline toàn yêu cầu
                        timeout = min(timeout, started + budget - time.monotonic(), deadline - time.monotonic())
                        if timeout <= 0:
                            raise TimeoutError
                        try:
                            chunk = await asyncio.wait_for(anext(chunks), timeout)
                        except StopAsyncIteration:
                            break
                        first = False
                        if chunk.message is not None:
                            aggregate = chunk.message if aggregate is None else aggregate + chunk.message
                            if chunk.message.text:
                                emitted_text = True
                                yield ModelEvent("text", adapter.provider, adapter.model, position + 1, text=chunk.message.text)
                        if chunk.structured is not None:
                            structured = chunk.structured
                
                # Kiểm tra phản hồi đầy đủ trước khi cho agent nhận text, tool call hoặc structured output
                response = finish_response(adapter.provider, adapter.model, aggregate, structured, request)
                circuit.succeed(lease)
            
            # Coroutine bị hủy hoặc bên đọc đóng generator thì dừng, không chuyển sang model khác
            except (asyncio.CancelledError, GeneratorExit):
                circuit.release(lease)
                try:
                    # Chỉ dành tối đa một giây và không vượt deadline để cố ghi nhật ký hủy
                    await self.record(ModelAttempt(**common, status="cancelled",
                                                   duration_ms=(time.monotonic() - started) * 1000,
                                                   usage=usage_of(aggregate), error_code="CANCELLED"), attempts,
                                      min(deadline, time.monotonic() + 1))
                except Exception:
                    # Lỗi ghi log không được thay thế yêu cầu hủy
                    pass
                raise
            # Timeout cho phép thử model dự phòng và được tính vào lỗi của circuit breaker
            except TimeoutError:
                error = ModelError("MODEL_TIMEOUT", retryable=True, trip_breaker=True)
            # Chuẩn hóa lỗi provider để quyết định có fallback và có tính lỗi circuit hay không
            except Exception as failure:
                error = provider_error(failure)
            if error is not None:
                if error.trip_breaker:
                    circuit.fail(lease, error.retry_after)
                else:
                    # Lỗi không thuộc tình trạng mất khả dụng thì không làm circuit mở
                    circuit.succeed(lease)
                await self.record(ModelAttempt(**common, status="failed",
                                               duration_ms=(time.monotonic() - started) * 1000,
                                               usage=usage_of(aggregate), error_code=error.code), attempts, deadline)
                # Lỗi không được phép thử tiếp thì truyền ngay về bên gọi
                if not error.retryable:
                    raise error
                
                # Báo bên đọc bỏ text của lần thử lỗi để không trộn với câu trả lời từ model dự phòng
                if emitted_text:
                    yield ModelEvent("reset", adapter.provider, adapter.model, position + 1)
                continue
            await self.record(ModelAttempt(**common, status="succeeded",
                                           duration_ms=(time.monotonic() - started) * 1000,
                                           usage=response.usage), attempts, deadline)
            response = replace(response, attempts=tuple(attempts))

            yield ModelEvent("complete", adapter.provider, adapter.model, position + 1, response=response)
            return
        
        code = "DEADLINE_EXCEEDED" if time.monotonic() >= deadline else "MODELS_UNAVAILABLE"
        raise ModelUnavailable(code, attempts)
