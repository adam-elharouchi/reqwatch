"""The one HTTP client every job-board request goes through."""

import time
from collections.abc import Callable
from typing import Any

import httpx

from reqwatch.sources.base import FetchError

MIN_INTERVAL_S = 1.0
TIMEOUT_S = 20.0


class PoliteClient:
    """Sends at most one request per second, across all job boards."""

    def __init__(
        self,
        user_agent: str,
        *,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._http = httpx.Client(
            headers={"User-Agent": user_agent}, timeout=TIMEOUT_S, transport=transport
        )
        self._clock = clock
        self._sleep = sleep
        self._last_start: float | None = None

    def get_json(self, url: str) -> Any:
        """Fetch a URL once. Any failure becomes a FetchError; there are no retries."""
        self._wait_for_turn()
        try:
            response = self._http.get(url)
        except httpx.TimeoutException as exc:
            raise FetchError("timeout") from exc
        except httpx.HTTPError as exc:
            raise FetchError(f"network error: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise FetchError(f"HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise FetchError("response is not JSON") from exc

    def _wait_for_turn(self) -> None:
        if self._last_start is not None:
            wait = self._last_start + MIN_INTERVAL_S - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last_start = self._clock()

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "PoliteClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
