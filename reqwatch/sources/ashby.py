from reqwatch.config import Company
from reqwatch.sources.base import Source


class Ashby(Source):
    ats = "ashby"

    def url(self, company: Company) -> str:
        return f"https://api.ashbyhq.com/posting-api/job-board/{company.token}"
