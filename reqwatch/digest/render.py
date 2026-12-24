"""The digest as plain text and as HTML, following the design system in CLAUDE.md."""

from dataclasses import dataclass
from html import escape

REASON = "You get this because you signed up for Reqwatch."

PAPER, INK, GRAPHITE, RULE = "#f6f3ea", "#161616", "#6b675d", "#d8d1c0"
ACCENT, STALE = "#0b5d3b", "#8a6d1f"
SERIF = "Georgia, 'Times New Roman', serif"
MONO = "'Courier New', Courier, monospace"
LABEL = f"font-family:{MONO};font-size:12px;line-height:16px;letter-spacing:0.08em"


@dataclass(frozen=True, slots=True)
class Row:
    label: str
    title: str
    url: str
    location: str
    first_seen: str
    stale: bool
    published: str  # empty unless the job was already old when first seen
    source: str


@dataclass(frozen=True, slots=True)
class Group:
    company: str
    rows: list[Row]


@dataclass(frozen=True, slots=True)
class Page:
    dateline: str
    count: str
    groups: list[Group]
    unsubscribe_url: str


def text(page: Page) -> str:
    lines = [f"REQWATCH · {page.dateline}", page.count]
    for group in page.groups:
        lines += ["", group.company]
        for number, row in enumerate(group.rows):
            facts = [row.location, row.first_seen, row.published, row.source]
            if number:
                lines.append("")
            lines += [row.label, row.title, " · ".join(filter(None, facts)), row.url]
    return "\n".join([*lines, "", REASON, f"Unsubscribe: {page.unsubscribe_url}", ""])


def html(page: Page) -> str:
    groups = "\n".join(_group(group) for group in page.groups)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(page.count)}</title>
</head>
<body style="margin:0;padding:0;background:{PAPER};color:{INK}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAPER}">
<tr><td style="padding:24px 16px 32px">
<div style="max-width:560px;margin:0 auto">
<p style="margin:0 0 4px;font-family:{SERIF};font-size:28px;line-height:32px">REQWATCH</p>
<p style="margin:0;{LABEL};color:{GRAPHITE}">{escape(page.dateline)}</p>
<p style="margin:12px 0 0;padding:8px 0;border-top:3px double {INK};\
border-bottom:1px solid {INK};{LABEL}">{escape(page.count)}</p>
{groups}
<p style="margin:32px 0 0;padding:12px 0 0;border-top:1px solid {INK};font-family:{SERIF};\
font-size:14px;line-height:20px;color:{GRAPHITE}">{escape(REASON)}<br>
<a href="{escape(page.unsubscribe_url)}" style="color:{ACCENT}">Unsubscribe</a></p>
</div>
</td></tr>
</table>
</body>
</html>
"""


def _group(group: Group) -> str:
    rows = "\n".join(_row(row, first=number == 0) for number, row in enumerate(group.rows))
    return f"""<h2 style="margin:16px 0 0;font-family:{SERIF};font-size:16px;line-height:24px;\
font-weight:bold;letter-spacing:0.08em">{escape(group.company)}</h2>
{rows}"""


def _row(row: Row, *, first: bool) -> str:
    border = "" if first else f"border-top:1px solid {RULE};"
    seen = f'<span style="color:{STALE if row.stale else ACCENT}">{escape(row.first_seen)}</span>'
    # Only the location may wrap; the dot stays with the fact before it.
    facts = [escape(row.location), *map(_unbroken, (seen, escape(row.published), row.source))]
    return f"""<div style="{border}padding:8px 0">
<p style="margin:0;{LABEL};color:{GRAPHITE}">{escape(row.label)}</p>
<p style="margin:0;font-family:{SERIF};font-size:20px;line-height:26px">\
<a href="{escape(row.url)}" style="color:{ACCENT};text-decoration:underline">\
{escape(row.title)}</a></p>
<p style="margin:0;font-family:{MONO};font-size:12px;line-height:18px;color:{GRAPHITE}">\
{"&nbsp;· ".join(filter(None, facts))}</p>
</div>"""


def _unbroken(fact: str) -> str:
    return f'<span style="white-space:nowrap">{fact}</span>' if fact else ""
