"""One adapter per job board."""

from reqwatch.sources.ashby import Ashby
from reqwatch.sources.base import FetchError, RawJob, Source
from reqwatch.sources.greenhouse import Greenhouse
from reqwatch.sources.lever import Lever

SOURCES: dict[str, Source] = {s.ats: s for s in (Greenhouse(), Lever(), Ashby())}

__all__ = ["SOURCES", "FetchError", "RawJob", "Source"]
