from ai_service.agent.llm.circuit_breaker import CircuitBreaker


def test_open_cooldown_single_probe_and_recovery():
    now = [0.0]
    breaker = CircuitBreaker(2, 10, clock=lambda: now[0])
    breaker.fail(breaker.acquire())
    breaker.fail(breaker.acquire())
    assert breaker.state == "open" and breaker.acquire() is None
    now[0] = 10
    probe = breaker.acquire()
    assert probe.probe and breaker.acquire() is None
    breaker.succeed(probe)
    assert breaker.state == "closed" and breaker.failures == 0


def test_stale_success_does_not_close_open_circuit_and_failed_probe_reopens():
    now = [0.0]
    breaker = CircuitBreaker(1, 5, clock=lambda: now[0])
    old = breaker.acquire()
    breaker.fail(breaker.acquire())
    breaker.succeed(old)
    assert breaker.state == "open"
    now[0] = 5
    breaker.fail(breaker.acquire())
    assert breaker.state == "open" and breaker.open_until == 10


def test_retry_after_and_cancelled_probe():
    now = [0.0]
    breaker = CircuitBreaker(3, 5, clock=lambda: now[0])
    breaker.fail(breaker.acquire(), retry_after=20)
    assert breaker.open_until == 20
    now[0] = 20
    probe = breaker.acquire()
    breaker.release(probe)
    assert breaker.acquire().probe
