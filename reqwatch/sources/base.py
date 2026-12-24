"""The interface every job-board adapter implements."""

from typing import Any, Protocol

from reqwatch.config import Company

RawJob = dict[str, Any]


class FetchError(Exception):
    """A board could not be read. The caller changes nothing for that company."""


class JsonClient(Protocol):
    def get_json(self, url: str) -> Any: ...


class Source:
    """Fetches one company's open jobs and returns them untouched."""

    ats: str

    def url(self, company: Company) -> str:
        raise NotImplementedError

    def jobs(self, payload: Any) -> list[RawJob]:
        """Pull the job list out of a response; FetchError if the shape is wrong."""
        listing = payload.get("jobs") if isinstance(payload, dict) else None
        return self._checked(listing)

    def fetch(self, client: JsonClient, company: Company) -> list[RawJob]:
        return self.jobs(client.get_json(self.url(company)))

    @staticmethod
    def _checked(listing: Any) -> list[RawJob]:
        if not isinstance(listing, list) or not all(isinstance(job, dict) for job in listing):
            raise FetchError("unexpected response shape")
        return listing
