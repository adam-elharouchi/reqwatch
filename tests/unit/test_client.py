import httpx
import pytest

from reqwatch.sources import FetchError
from reqwatch.sources.client import TIMEOUT_S, PoliteClient


class FakeTime:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def client_for(handler, time: FakeTime | None = None) -> PoliteClient:
    time = time or FakeTime()
    transport = httpx.MockTransport(handler)
    return PoliteClient("Reqwatch/1.0", transport=transport, clock=time.clock, sleep=time.sleep)


def test_requests_start_at_least_one_second_apart_across_hosts():
    time, starts = FakeTime(), []

    def handler(request: httpx.Request) -> httpx.Response:
        starts.append(time.now)
        time.now += 0.3  # the response itself takes 0.3 s
        return httpx.Response(200, json={})

    client = client_for(handler, time)
    for host in ("a", "b", "c"):
        client.get_json(f"https://{host}.example/")
    gaps = [later - earlier for earlier, later in zip(starts, starts[1:], strict=False)]
    assert gaps == pytest.approx([1.0, 1.0])
    assert time.sleeps == pytest.approx([0.7, 0.7])


def test_no_wait_when_the_last_request_was_slow():
    time = FakeTime()

    def handler(request: httpx.Request) -> httpx.Response:
        time.now += 5
        return httpx.Response(200, json={})

    client = client_for(handler, time)
    client.get_json("https://a.example/")
    client.get_json("https://a.example/")
    assert time.sleeps == []


def test_failed_requests_count_towards_the_limit():
    time = FakeTime()
    client = client_for(lambda request: httpx.Response(500), time)
    for _ in range(2):
        with pytest.raises(FetchError):
            client.get_json("https://a.example/")
    assert time.sleeps == pytest.approx([1.0])


def test_sends_user_agent_and_timeout():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(agent=request.headers["user-agent"], **request.extensions["timeout"])
        return httpx.Response(200, json={})

    client_for(handler).get_json("https://a.example/")
    assert seen["agent"] == "Reqwatch/1.0"
    assert seen["read"] == seen["connect"] == TIMEOUT_S == 20


def raise_timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow")


def raise_refused(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused")


@pytest.mark.parametrize(
    ("handler", "message"),
    [
        (lambda request: httpx.Response(404), "HTTP 404"),
        (lambda request: httpx.Response(503), "HTTP 503"),
        (lambda request: httpx.Response(200, text="<html>"), "not JSON"),
        (raise_timeout, "timeout"),
        (raise_refused, "network error"),
    ],
)
def test_every_failure_becomes_a_fetch_error(handler, message):
    with pytest.raises(FetchError, match=message):
        client_for(handler).get_json("https://a.example/")
