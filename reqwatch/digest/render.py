"""The digest as plain text and as HTML: the site's arrivals board, in what email apps support.

Email apps drop web fonts, grids and scripts, so this is tables, inline styles and common fonts.
"""

from dataclasses import dataclass
from html import escape

SITE = "https://adam-elharouchi.github.io/reqwatch/"
REASON = "You get this because you signed up for Reqwatch."

# The site's colours (web/static/tokens.css) as hex, which every email app understands.
ORANGE, INK, FLAP, PALE, MUTED, RULE = (
    "#ff7221",
    "#0c1526",
    "#1d273a",
    "#e6f1f8",
    "#b3c4d0",
    "#364155",
)
SANS = "Verdana,Geneva,sans-serif"
MONO = "Menlo,Consolas,'Courier New',monospace"

# Apple Mail folds the tiles down one by one. Apps without animation, like Gmail, just show them.
FOLD = (
    "@media (prefers-reduced-motion:no-preference){"
    ".tile{transform-origin:50% 0;animation:fold .45s cubic-bezier(.5,0,.8,.5) backwards}"
    + "".join(f".tile:nth-child({n}){{animation-delay:{n * 0.09:.2f}s}}" for n in range(1, 6))
    + "@keyframes fold{from{transform:perspective(160px) rotateX(-92deg)}}}"
)


@dataclass(frozen=True, slots=True)
class Row:
    title: str
    url: str
    place: str
    clock: str  # when it was first seen, "08:53"
    age: str  # "47 min ago"
    stale: bool
    repost: bool
    details: str  # "Data & analytics, new grad"
    published: str  # empty unless the job was already old when first seen
    source: str


@dataclass(frozen=True, slots=True)
class Group:
    company: str
    rows: list[Row]


@dataclass(frozen=True, slots=True)
class Page:
    date: str
    time: str
    headline: str
    groups: list[Group]
    unsubscribe_url: str


def text(page: Page) -> str:
    lines = [page.headline, f"Reqwatch, {page.date}, {page.time} ET"]
    for group in page.groups:
        lines += ["", "", group.company]
        for number, row in enumerate(group.rows):
            if number:
                lines.append("")
            lines += [
                f"{row.title} (repost)" if row.repost else row.title,
                row.place,
                f"Spotted {row.age}, at {row.clock} ET",
                _small_print(row),
                row.url,
            ]
    return "\n".join([*lines, "", "", REASON, f"Unsubscribe: {page.unsubscribe_url}", ""])


def _small_print(row: Row) -> str:
    published = f"Published {row.published}. " if row.published else ""
    return f"{row.details}. {published}Via {row.source}."


def html(page: Page) -> str:
    groups = "\n".join(_group(group, first=n == 0) for n, group in enumerate(page.groups))
    companies = ", ".join(group.company for group in page.groups)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only">
<meta name="supported-color-schemes" content="light only">
<title>{escape(page.headline)}</title>
<style>{FOLD}</style>
</head>
<body style="margin:0;padding:0;background-color:{ORANGE};color:{INK}">
<div style="display:none;max-height:0;overflow:hidden">{escape(companies)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" \
bgcolor="{ORANGE}" style="background-color:{ORANGE}">
<tr><td align="center" style="padding:24px 12px 32px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" \
style="max-width:600px;text-align:left">
<tr>
<td style="padding:0 4px;font-family:{SANS};font-size:18px;line-height:24px;font-weight:bold">\
<a href="{SITE}" style="color:{INK};text-decoration:none">Reqwatch</a></td>
<td align="right" style="padding:0 4px;font-family:{SANS};font-size:13px;line-height:24px;\
color:{INK}">{escape(page.date)}, {escape(page.time)}</td>
</tr>
<tr><td colspan="2" style="padding:28px 4px 24px">
<h1 style="margin:0;font-family:{SANS};font-size:36px;line-height:40px;font-weight:bold;\
letter-spacing:-1px;color:{INK}">{escape(page.headline)}</h1>
</td></tr>
<tr><td colspan="2" bgcolor="{INK}" style="background-color:{INK};padding:4px 20px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
{groups}
</table>
</td></tr>
<tr><td colspan="2" style="padding:24px 4px 0;font-family:{SANS};font-size:13px;\
line-height:20px;color:{INK}">{escape(REASON)}<br>
<a href="{escape(page.unsubscribe_url)}" style="color:{INK}">Unsubscribe</a></td></tr>
</table>
</td></tr>
</table>
</body>
</html>
"""


def _group(group: Group, *, first: bool) -> str:
    border = "" if first else f"border-top:1px solid {RULE};"
    rows = "\n".join(_row(row) for row in group.rows)
    return f"""<tr><td style="{border}padding:20px 0 0">
<h2 style="margin:0;font-family:{SANS};font-size:16px;line-height:22px;font-weight:bold;\
color:{ORANGE}">{escape(group.company)}</h2>
</td></tr>
{rows}"""


def _row(row: Row) -> str:
    age = MUTED if row.stale else PALE
    repost = (
        f'&nbsp; <span style="padding:2px 8px;background-color:{ORANGE};color:{INK};'
        f'font-weight:bold">Repost</span>'
        if row.repost
        else ""
    )
    return f"""<tr><td style="padding:12px 0 20px">
<p style="margin:0;font-family:{SANS};font-size:13px;line-height:28px;color:{age}">\
{_flaps(row.clock, MUTED if row.stale else ORANGE)}&nbsp; Spotted {escape(row.age)}{repost}</p>
<p style="margin:6px 0 0;font-family:{SANS};font-size:19px;line-height:26px;font-weight:bold">\
<a href="{escape(row.url)}" style="color:{PALE};text-decoration:underline">\
{escape(row.title)}</a></p>
<p style="margin:6px 0 0;font-family:{SANS};font-size:15px;line-height:22px;color:{PALE}">\
{escape(row.place)}</p>
<p style="margin:2px 0 0;font-family:{SANS};font-size:13px;line-height:20px;color:{MUTED}">\
{escape(_small_print(row))}</p>
</td></tr>"""


def _flaps(clock: str, color: str) -> str:
    """One dark cell per character, like the board on the site."""
    style = (
        f"display:inline-block;width:17px;margin-right:2px;background-color:{FLAP};color:{color};"
        f"font-family:{MONO};font-size:17px;line-height:26px;text-align:center"
    )
    cells = "".join(
        f'<span class="tile" aria-hidden="true" style="{style}">{c}</span>' for c in clock
    )
    return f'<span style="white-space:nowrap" aria-label="{clock}">{cells}</span>'
