"""Fetch companies one by one; one bad board never stops the others."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from reqwatch.config import Company
from reqwatch.normalize import NormalizeError, Posting, normalize
from reqwatch.sources import SOURCES, FetchError
from reqwatch.sources.base import JsonClient


@dataclass(frozen=True)
class BoardResult:
    company: Company
    postings: list[Posting] = field(default_factory=list)
    error: str | None = None


def read_board(client: JsonClient, company: Company) -> BoardResult:
    """One unreadable job fails the whole board, so it can't later be mistaken for closed."""
    try:
        raw_jobs = SOURCES[company.ats].fetch(client, company)
        postings = [normalize(company.ats, company.token, raw) for raw in raw_jobs]
    except (FetchError, NormalizeError) as exc:
        return BoardResult(company, error=str(exc))
    return BoardResult(company, postings)


def read_boards(client: JsonClient, companies: Iterable[Company]) -> Iterator[BoardResult]:
    for company in companies:
        yield read_board(client, company)
