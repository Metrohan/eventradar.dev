"""``/llms.txt`` and ``/llms-full.txt``: Markdown for LLMs and AI assistants.

Follows the llms.txt convention (https://llmstxt.org): an H1 title, a short
blockquote summary, then sections of links. ``llms-full.txt`` adds the upcoming
events inline.

Only facts are published (title, date, place, attendance, source name and our
own page URL). Source descriptions and images are left out on purpose, in line
with docs/adr/0007-generated-event-cards.md.
"""

from datetime import datetime

from ..models.event import Event
from ..utils.event_urls import event_path

SITE_URL = "https://eventradar.dev"
FULL_EVENT_LIMIT = 200

_ATTENDANCE = {"online": "online", "in_person": "in person", "hybrid": "hybrid"}

LLMS_TXT = f"""\
# TechEventRadar

> TechEventRadar ({SITE_URL}) lists upcoming tech events in Turkey (hackathons, \
bootcamps, workshops, meetups, conferences) collected from public sources into \
one searchable site. Content is mostly Turkish.

## Browse

- [All upcoming events]({SITE_URL}/): the full list with filters
- [Calendar]({SITE_URL}/takvim): events by date
- [Hackathons]({SITE_URL}/hackathonlar)
- [Bootcamps]({SITE_URL}/bootcamplar)
- [Online events]({SITE_URL}/online-etkinlikler)
- [This week]({SITE_URL}/bu-haftaki-etkinlikler)
- [Application deadlines]({SITE_URL}/son-basvurular)
- [Cities]({SITE_URL}/sehirler)
- [Categories]({SITE_URL}/kategoriler)

## Machine-readable

- [Sitemap]({SITE_URL}/sitemap.xml)
- [RSS feed]({SITE_URL}/api/events/rss): newest events
- [Upcoming events as Markdown]({SITE_URL}/llms-full.txt)

## Notes

- Each event page links to the organiser's original page; treat that page as \
the authority for dates, prices and registration.
- Dates are in Turkey time (UTC+3).
"""


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split())


def _link_text(text: str) -> str:
    return _one_line(text).replace("[", "(").replace("]", ")")


def _event_line(event: Event) -> str:
    parts = []
    if event.date:
        parts.append(event.date.strftime("%Y-%m-%d %H:%M"))
    attendance = _ATTENDANCE.get(str(event.attendance or ""))
    if attendance:
        parts.append(attendance)
    location = _one_line(str(event.location or ""))
    if location:
        parts.append(location)
    parts.append(f"source: {_one_line(str(event.source))}")
    url = f"{SITE_URL}{event_path(event)}"
    return f"- [{_link_text(str(event.title))}]({url}): " + " · ".join(parts)


def build_llms_full(events: list[Event], now: datetime | None = None) -> str:
    """``llms.txt`` plus the upcoming events, soonest first (undated last)."""
    ordered = sorted(events, key=lambda e: (e.date is None, e.date or datetime.max))[
        :FULL_EVENT_LIMIT
    ]
    lines = [LLMS_TXT.rstrip("\n"), "", "## Upcoming events", ""]
    if now is not None:
        lines.insert(-2, f"_Generated {now.strftime('%Y-%m-%d %H:%M')} UTC._")
        lines.insert(-2, "")
    if ordered:
        lines.extend(_event_line(e) for e in ordered)
    else:
        lines.append("No upcoming events right now.")
    return "\n".join(lines) + "\n"
