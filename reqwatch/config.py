"""Settings from the environment, and the company list."""

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
COMPANIES_FILE = ROOT / "config" / "companies.yaml"
ATS_NAMES = ("greenhouse", "lever", "ashby")
REGIONS = ("us", "eu")

load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Company:
    name: str
    ats: str
    token: str
    region: str = "us"


def user_agent() -> str:
    contact = os.environ.get("CONTACT_EMAIL", "").strip()
    return f"Reqwatch/1.0 ({contact})" if contact else "Reqwatch/1.0"


def eval_threshold() -> float:
    return float(os.environ.get("EVAL_THRESHOLD") or 85)


def load_companies(path: Path = COMPANIES_FILE) -> list[Company]:
    """Read companies.yaml, refusing unknown job boards and duplicates."""
    entries = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("companies") or []
    companies: list[Company] = []
    seen: set[tuple[str, str]] = set()
    for entry in entries:
        company = Company(**{key: str(value) for key, value in entry.items()})
        if company.ats not in ATS_NAMES:
            raise ValueError(f"{company.name}: unknown job board {company.ats!r}")
        if company.region not in REGIONS:
            raise ValueError(f"{company.name}: unknown region {company.region!r}")
        if (company.ats, company.token) in seen:
            raise ValueError(f"{company.name}: {company.ats}/{company.token} is listed twice")
        seen.add((company.ats, company.token))
        companies.append(company)
    return companies
