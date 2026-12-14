from app.limiter import TokenBucketLimiter
from app.usage import estimate_cost
from simulation.harness import FakeClock


def test_bucket_capacity_5_refill_1_per_10s_per_user():
    clock = FakeClock()
    lim = TokenBucketLimiter(5, 10.0, clock)
    assert all(lim.acquire("a").allowed for _ in range(5))
    d = lim.acquire("a")
    assert not d.allowed and d.retry_after_s == 10.0
    assert lim.acquire("b").allowed                    # bucket pengguna lain terpisah
    clock.advance(10)
    assert lim.acquire("a").allowed and not lim.acquire("a").allowed


def test_cost_example():
    assert estimate_cost(1500, 500) == 0.00175
    assert estimate_cost(None, 500) is None
