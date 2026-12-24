from typing import Any

from reqwatch.config import Company
from reqwatch.sources.base import RawJob, Source


class Lever(Source):
    ats = "lever"

    def url(self, company: Company) -> str:
        host = "api.eu.lever.co" if company.region == "eu" else "api.lever.co"
        return f"https://{host}/v0/postings/{company.token}?mode=json"

    def jobs(self, payload: Any) -> list[RawJob]:
        return self._checked(payload)  # Lever returns a bare list
