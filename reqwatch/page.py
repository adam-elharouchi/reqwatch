"""Turns the numbers and the newest jobs into the public page. No database, no network."""

import hashlib
import shutil
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from string import Template

from reqwatch.digest.slots import EASTERN
from reqwatch.stats import Arrival, Board, Stats

WEB = Path(__file__).parent / "web"
REPO = "https://github.com/adam-elharouchi/reqwatch"
BOARD_ROWS = 8
USA = {"United States", "US", "USA"}


def duration(value: timedelta | None) -> str:
    """The two largest units: 47 min, 3 h 10 min, 2 d 4 h."""
    if value is None:
        return "None yet"
    minutes = round(value.total_seconds() / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    days, hours = divmod(hours, 24)
    return f"{days} d {hours} h" if hours else f"{days} d"


def _day(moment: datetime) -> str:
    local = moment.astimezone(EASTERN)
    return f"{local:%B} {local.day}, {local.year}"


def _last_run(stats: Stats) -> str:
    if stats.last_run_at is None:
        return "None yet"
    local = stats.last_run_at.astimezone(EASTERN)
    result = "" if stats.last_run_status == "ok" else f", {stats.last_run_status}"
    if stats.last_run_status == "partial":
        result = f", {stats.boards_failed} board{'' if stats.boards_failed == 1 else 's'} failed"
    return f"{local:%b} {local.day}, {local:%H:%M} ET{result}"


def _fits_the_board(arrival: Arrival) -> bool:
    """Flaps are one Latin letter wide, and a link from a job board must be a web link."""
    text = arrival.company + arrival.title + arrival.place
    latin = all(ord(char) < 0x250 or 0x2010 <= ord(char) <= 0x2026 for char in text)
    return latin and arrival.url.startswith("https://")


def _place(raw: str) -> str:
    """The first place listed, without repeats: "Remote, Remote, United States" is "Remote"."""
    parts = dict.fromkeys(part.strip() for part in raw.split("|")[0].split(";")[0].split(","))
    return ", ".join(part for part in parts if part not in USA) or raw


def _row(arrival: Arrival) -> str:
    seen = arrival.first_seen_at.astimezone(EASTERN)
    label = f"{arrival.title}, {arrival.company}, {arrival.place}, spotted {seen:%H:%M} Eastern"
    cells = [
        ("time", f"{seen:%H:%M}"),
        ("company", arrival.company),
        ("job", " ".join(arrival.title.split())),
        ("place", _place(arrival.place)),
    ]
    spans = "".join(f'<span class="flap {name}">{escape(text)}</span>' for name, text in cells)
    return f'<li><a href="{escape(arrival.url)}" aria-label="{escape(label)}">{spans}</a></li>'


def _version() -> str:
    """Changes whenever a style or script does, so browsers never mix old and new files."""
    files = sorted([*(WEB / "static").glob("*.css"), *(WEB / "static").glob("*.js")])
    return hashlib.sha256(b"".join(file.read_bytes() for file in files)).hexdigest()[:8]


def render(stats: Stats, board: Board, companies: list[str]) -> str:
    rows = [_row(arrival) for arrival in board.arrivals if _fits_the_board(arrival)][:BOARD_ROWS]
    names = [
        f'<li class="new">{escape(name)}</li>'
        if name in board.fresh
        else f"<li>{escape(name)}</li>"
        for name in sorted(companies, key=str.casefold)
    ]
    log = [
        ("Last check", _last_run(stats)),
        ("From spotted to emailed, median", duration(stats.alert_latency)),
        ("From published to spotted, median", duration(stats.discovery_delay)),
        ("Emails sent", f"{stats.digests:,}"),
        ("Confirmed readers", f"{stats.subscribers:,}"),
    ]
    postings = f"{stats.postings:,}"
    since = f" since {_day(stats.watching_since)}" if stats.watching_since else ""
    fresh_line = (
        "The orange ones added a job in the last 24 hours."
        if board.fresh
        else "A company turns orange when it adds a job."
    )
    return Template((WEB / "page.html").read_text(encoding="utf-8")).substitute(
        repo=REPO,
        version=_version(),
        companies=stats.companies,
        board="\n".join(rows)
        or '<li class="board__none"><span class="flap">Waiting for the first new job</span></li>',
        names="\n".join(names),
        fresh_line=fresh_line,
        postings=postings,
        digits=len(postings),
        since_line=f"jobs seen{since}",
        log="\n".join(
            f'<tr><th scope="row">{escape(name)}</th><td>{escape(value)}</td></tr>'
            for name, value in log
        ),
    )


def write_site(stats: Stats, board: Board, companies: list[str], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(WEB / "static", out, dirs_exist_ok=True)
    (out / "index.html").write_text(render(stats, board, companies), encoding="utf-8")
