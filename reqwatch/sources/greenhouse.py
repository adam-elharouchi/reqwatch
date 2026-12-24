from reqwatch.config import Company
from reqwatch.sources.base import Source


class Greenhouse(Source):
    ats = "greenhouse"

    def url(self, company: Company) -> str:
        return f"https://boards-api.greenhouse.io/v1/boards/{company.token}/jobs"
