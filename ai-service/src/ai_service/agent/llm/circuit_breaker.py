from dataclasses import dataclass
import time


@dataclass(frozen=True)
class CircuitLease:
    generation: int
    probe: bool


class CircuitBreaker:
    def __init__(self, failure_threshold: int, cooldown_seconds: float, *, clock=time.monotonic):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock
        self.state = "closed"
        self.failures = 0
        self.open_until = 0.0
        self.generation = 0
        self.probing = False

    # hàm xin quyền gọi model 
    def acquire(self) -> CircuitLease | None:
        if self.state == "open":
            if self.clock() < self.open_until:
                return None
            self.state = "half_open"
        if self.state == "half_open":
            if self.probing:
                return None
            self.probing = True
        return CircuitLease(self.generation, self.state == "half_open")

    # hàm xác nhận gọi model thành công, reset số lần lỗi về 0
    def succeed(self, lease: CircuitLease):
        if lease.generation != self.generation:
            return
        self.failures = 0
        if lease.probe:
            self.state = "closed"
            self.probing = False
            self.generation += 1

    # hàm xác nhận gọi model thất bại, tăng số lần lỗi lên 1, nếu vượt ngưỡng thì mở circuit breaker
    def fail(self, lease: CircuitLease, retry_after: float | None = None):
        if lease.generation != self.generation:
            return
        self.failures += 1
        if lease.probe or self.failures >= self.failure_threshold or retry_after is not None:
            self.state = "open"
            self.open_until = self.clock() + max(self.cooldown_seconds, retry_after or 0)
            self.probing = False
            self.generation += 1

    # hàm giải phóng lượt thăm dò
    def release(self, lease: CircuitLease):
        if lease.probe and lease.generation == self.generation and self.probing:
            self.state = "open"
            self.open_until = self.clock()
            self.probing = False
            self.generation += 1
