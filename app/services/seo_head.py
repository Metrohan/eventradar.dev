"""Per-URL <head> tags for the SPA shell (docs/adr/0008-ssi-seo-head.md).

nginx includes the fragment built here into index.html (SSI), so crawlers that
do not run JavaScript still get the right title, canonical, Open Graph tags and
Event JSON-LD, and unknown URLs get `noindex`. The values mirror what the React
pages set after load (setPageSEO / EventDetailPage); keep the two in sync.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from ..models.blog_post import BlogPost
from ..models.event import Event
from ..utils.event_urls import event_path, resolve_event_slug
from ..utils.location import HYBRID, IN_PERSON, ONLINE
from .event_service import EventService
from .event_lifecycle import visible_event_filter
from .image_pipeline import MONTHS_TR

SITE_URL = "https://eventradar.dev"
BANNER_URL = f"{SITE_URL}/banner.png"
DEFAULT_TITLE = "TechEventRadar | Bootcamp, Hackathon & Kariyer Etkinlikleri"
DEFAULT_DESCRIPTION = (
    "Türkiye'deki bootcamp, hackathon ve kariyer etkinliklerini tek yerden "
    "ücretsiz takip et. 10 kaynaktan günlük güncellenen etkinlik platformu."
)

# path -> (title, description); mirrors frontend/src/pages/** SEO calls.
STATIC_PAGES: dict[str, tuple[str, str]] = {
    "/": (DEFAULT_TITLE, DEFAULT_DESCRIPTION),
    "/takvim": (
        "Etkinlik Takvimi | TechEventRadar",
        "Türkiye'deki teknoloji etkinliklerini aylık takvim görünümünde keşfet.",
    ),
    "/hackathonlar": (
        "Hackathon Etkinlikleri | TechEventRadar",
        "Türkiye'deki güncel hackathon etkinliklerini tek listede keşfet. "
        "TechCareer, Kodluyoruz, Youthall ve daha fazla kaynaktan otomatik "
        "güncellenen hackathon takvimi.",
    ),
    "/bootcamplar": (
        "Bootcamp Etkinlikleri | TechEventRadar",
        "Türkiye'deki ücretsiz ve ücretli bootcamp programlarını tek listede "
        "keşfet. Yazılım, veri bilimi ve daha fazlası için güncel bootcamp takvimi.",
    ),
    "/online-etkinlikler": (
        "Online Teknoloji Etkinlikleri | TechEventRadar",
        "Evden katılabileceğin online hackathon, webinar ve bootcamp "
        "etkinliklerini tek listede keşfet.",
    ),
    "/bu-haftaki-etkinlikler": (
        "Bu Hafta Başvurabileceğin Etkinlikler | TechEventRadar",
        "Önümüzdeki 7 gün içinde gerçekleşecek hackathon, bootcamp ve webinar "
        "etkinliklerini tek listede keşfet.",
    ),
    "/son-basvurular": (
        "Son Başvuru Tarihi Yaklaşan Etkinlikler | TechEventRadar",
        "Başvuru son tarihi bu hafta dolacak hackathon, bootcamp ve webinar "
        "etkinliklerini kaçırma.",
    ),
    "/bootcamp-rehberi": (
        "Türkiye Ücretsiz Bootcamp Rehberi 2026 | TechEventRadar",
        "Türkiye'deki ücretsiz bootcamp, hackathon ve kariyer etkinliklerinin "
        "tam listesi. 2026 güncel.",
    ),
    "/egitim-kaynaklari": (
        "Ücretsiz Eğitim Kaynakları | TechEventRadar",
        "Google, AWS, Microsoft ve diğer teknoloji şirketlerinin sunduğu "
        "ücretsiz eğitim, sertifika ve öğrenme kaynaklarını tek listede keşfet.",
    ),
    "/blog": (
        "Haftalık Teknoloji Etkinlikleri | TechEventRadar",
        "Her hafta öne çıkan hackathon, bootcamp, seminer ve teknoloji "
        "etkinliklerini keşfet.",
    ),
    "/etkinlik-talep": (
        "Etkinlik Ekleme Talebi | TechEventRadar",
        "Kaçırdığımız bir hackathon, bootcamp veya kariyer etkinliği mi var? "
        "TechEventRadar'a ekleyelim.",
    ),
    "/oneri-sikayet": (
        "Öneri ve Şikayet Bildir | TechEventRadar",
        "TechEventRadar hakkında öneri, hata bildirimi veya şikayetinizi bize iletin.",
    ),
}

_EVENT_RE = re.compile(r"^/etkinlik/(\d{1,9})$")
_BLOG_RE = re.compile(r"^/blog/([A-Za-z0-9_-]{1,255})$")
SITE_NAME = "TechEventRadar"
TITLE_MAX = 70  # Bing flags longer <title> values

_ONLINE_RE = re.compile(r"online|çevrim\s?içi", re.IGNORECASE)


def _event_location(event: Event, location_text: str) -> tuple[str, dict | list]:
    """Event attendance-mode URL and schema.org location for an event.

    Uses the structured fields when a scrape has filled them; until then it
    falls back to the old online-keyword check, so the markup is unchanged for
    rows that have not been refreshed yet.
    """
    attendance = event.attendance or (
        ONLINE if _ONLINE_RE.search(location_text) else IN_PERSON
    )
    city = str(event.city) if event.city else None
    venue = str(event.venue or location_text)
    virtual = {"@type": "VirtualLocation", "url": str(event.url or "")}
    place = {
        "@type": "Place",
        "name": venue,
        # Turkish provinces only, so the country is known when a city is.
        "address": (
            {"@type": "PostalAddress", "addressLocality": city, "addressCountry": "TR"}
            if city
            else venue
        ),
    }
    if attendance == ONLINE:
        return "https://schema.org/OnlineEventAttendanceMode", virtual
    if attendance == HYBRID:
        return "https://schema.org/MixedEventAttendanceMode", [place, virtual]
    return "https://schema.org/OfflineEventAttendanceMode", place


@dataclass
class _Meta:
    title: str
    description: str
    path: str | None  # canonical path; None means noindex and no canonical
    image: str = BANNER_URL
    json_ld: list[tuple[str, dict]] = field(default_factory=list)  # (script id, data)


def page_title(title: str) -> str:
    """`title | TechEventRadar`, shortened to TITLE_MAX: drop the suffix, then truncate."""
    full = f"{title} | {SITE_NAME}"
    if len(full) <= TITLE_MAX:
        return full
    if len(title) <= TITLE_MAX:
        return title
    return title[: TITLE_MAX - 1].rstrip() + "…"


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _ld_json(data: dict) -> str:
    """Same escaping as the client's JSON-LD injection (no </script> breakout)."""
    return (
        json.dumps(data, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace(" ", "\\u2028")
        .replace(" ", "\\u2029")
    )


def _render(meta: _Meta) -> str:
    title, desc = _esc(meta.title), _esc(meta.description)
    robots = "index, follow" if meta.path is not None else "noindex, follow"
    lines = [
        f"<title>{title}</title>",
        f'<meta name="description" content="{desc}" />',
        f'<meta name="robots" content="{robots}" />',
    ]
    if meta.path is not None:
        url = _esc(SITE_URL + ("" if meta.path == "/" else meta.path))
        lines.append(f'<link rel="canonical" href="{url}" />')
        lines.append(f'<meta property="og:url" content="{url}" />')
    lines += [
        f'<meta property="og:title" content="{title}" />',
        f'<meta property="og:description" content="{desc}" />',
        '<meta property="og:type" content="website" />',
        f'<meta property="og:image" content="{_esc(meta.image)}" />',
    ]
    if meta.image == BANNER_URL:
        lines += [
            '<meta property="og:image:width" content="1200" />',
            '<meta property="og:image:height" content="630" />',
        ]
    lines += [
        '<meta name="twitter:card" content="summary_large_image" />',
        f'<meta name="twitter:title" content="{title}" />',
        f'<meta name="twitter:description" content="{desc}" />',
        f'<meta name="twitter:image" content="{_esc(meta.image)}" />',
    ]
    for script_id, data in meta.json_ld:
        lines.append(
            f'<script id="{script_id}" type="application/ld+json">'
            f"{_ld_json(data)}</script>"
        )
    return "\n".join(lines) + "\n"


def _http_origin(url: str | None) -> str | None:
    parsed = urlparse(url or "")
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return None


def _event_meta(event: Event) -> _Meta:
    date: datetime | None = event.date  # type: ignore[assignment]
    title = str(event.title)
    path = event_path(event)
    parts = [title]
    if date:
        parts.append(f"{date.day:02d} {MONTHS_TR[date.month - 1]} {date.year}")
    if event.location:
        parts.append(str(event.location))
    description = " — ".join(parts) + ". Teknoloji ve kariyer etkinliği."

    card = str(event.thumbnail_url or "")
    image = SITE_URL + card if card.startswith("/") else BANNER_URL

    json_ld: list[tuple[str, dict]] = []
    location_text = str(event.location or "")
    # Google's Event rich result requires startDate and location; with either
    # unknown there is no Event markup rather than an invented value.
    if date and location_text:
        attendance_mode, location = _event_location(event, location_text)
        schema: dict = {
            "@context": "https://schema.org",
            "@type": "Event",
            "name": title,
            # Naive ISO on purpose: Google reads a date without offset as local
            # to the event, which is what the scrapers store.
            "startDate": date.isoformat(),
            "url": SITE_URL + path,
            "eventStatus": "https://schema.org/EventScheduled",
            "eventAttendanceMode": attendance_mode,
            "location": location,
        }
        if event.description:
            schema["description"] = str(event.description)
        if image != BANNER_URL:
            schema["image"] = image
        json_ld.append(("event-jsonld", schema))

    json_ld.append(
        (
            "breadcrumb-jsonld",
            {
                "@context": "https://schema.org",
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Ana Sayfa",
                        "item": SITE_URL,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": title,
                        "item": SITE_URL + path,
                    },
                ],
            },
        )
    )
    return _Meta(page_title(title), description, path, image, json_ld)


def _normalize(path: str) -> str:
    return "/" + path.strip("/")


def build_head(path: str, db: Session) -> str:
    """HTML fragment of <head> tags for `path`; unknown or missing -> noindex."""
    path = _normalize(path)
    meta: _Meta | None = None

    if path in STATIC_PAGES:
        title, description = STATIC_PAGES[path]
        meta = _Meta(title, description, path)
    elif match := _EVENT_RE.match(path):
        event = EventService(db).get_public_event_by_id(int(match.group(1)))
        meta = _event_meta(event) if event else None
    elif path.startswith("/events/"):
        event = resolve_event_slug(
            db, path.removeprefix("/events/"), include_past=False
        )
        meta = _event_meta(event) if event else None
    elif match := _BLOG_RE.match(path):
        post = (
            db.query(BlogPost)
            .filter(BlogPost.slug == match.group(1), BlogPost.is_published.is_(True))
            .first()
        )
        if post:
            blog_schema: dict = {
                "@context": "https://schema.org",
                "@type": "BlogPosting",
                "headline": str(post.title),
                "description": str(post.summary),
                "image": BANNER_URL,
                "author": {"@type": "Organization", "name": SITE_NAME},
                "publisher": {"@type": "Organization", "name": SITE_NAME},
                "mainEntityOfPage": SITE_URL + path,
            }
            published_at = getattr(post, "published_at", None) or getattr(
                post, "created_at", None
            )
            if published_at is not None:
                blog_schema["datePublished"] = published_at.isoformat()
            meta = _Meta(
                page_title(str(post.title)),
                str(post.summary),
                path,
                json_ld=[("blog-jsonld", blog_schema)],
            )

    return _render(meta or _Meta(DEFAULT_TITLE, DEFAULT_DESCRIPTION, None))


HOME_EVENT_LIMIT = 20
# Shown only until the SPA mounts; uses the site's theme variables so the swap is
# not a jarring flash. Removed together with the wrapper.
_HOME_BODY_STYLE = (
    "<style>[data-ssr-fallback]{max-width:850px;margin:0 auto;padding:24px 20px}"
    "[data-ssr-fallback] a{color:var(--action-primary)}"
    "[data-ssr-fallback] li{margin:8px 0}</style>"
)


def build_home_body(path: str, db: Session) -> str:
    """Crawler-readable content for SPA pages, placed inside #root by nginx SSI.

    Covers "/", "/blog" and "/blog/<slug>"; returns "" for every other path or
    when there is nothing to show, so the SSI include never injects fallback
    markup onto unrelated URLs. The wrapper carries `data-ssr-fallback`: the
    client discards it and renders the SPA normally (it is not a prerender
    snapshot, so it must not be hydrated).
    """
    norm = _normalize(path)
    if norm == "/blog":
        posts = (
            db.query(BlogPost)
            .filter(BlogPost.is_published.is_(True))
            .order_by(BlogPost.week_start.desc(), BlogPost.id.desc())
            .limit(HOME_EVENT_LIMIT)
            .all()
        )
        if not posts:
            return ""
        items = "".join(
            f'<li><a href="/blog/{_esc(str(post.slug))}">{_esc(str(post.title))}</a>'
            + (f" — {_esc(str(post.summary))}" if post.summary else "")
            + "</li>"
            for post in posts
        )
        return (
            "<div data-ssr-fallback>"
            + _HOME_BODY_STYLE
            + "<h1>Haftalık Teknoloji Etkinlikleri</h1>"
            + f"<ul>{items}</ul></div>"
        )
    if match := _BLOG_RE.match(norm):
        post = (
            db.query(BlogPost)
            .filter(BlogPost.slug == match.group(1), BlogPost.is_published.is_(True))
            .first()
        )
        if not post:
            return ""
        return (
            "<div data-ssr-fallback>"
            + _HOME_BODY_STYLE
            + f"<article><h1>{_esc(str(post.title))}</h1>"
            + f"<p>{_esc(str(post.summary))}</p>"
            + f'<div style="white-space:pre-line">{_esc(str(post.content))}</div>'
            + '<p><a href="/blog">Tüm yazılar</a></p></article></div>'
        )
    if norm != "/":
        return ""
    events = (
        db.query(Event)
        .filter(*visible_event_filter())
        .order_by(Event.date.is_(None), Event.date, Event.id)
        .limit(HOME_EVENT_LIMIT)
        .all()
    )
    if not events:
        return ""
    items = "".join(
        f'<li><a href="{_esc(event_path(event))}">{_esc(str(event.title))}</a>'
        + (
            f" · {_esc(event.date.strftime('%d.%m.%Y'))}"
            if event.date is not None
            else ""
        )
        + (f" · {_esc(str(event.location))}" if event.location else "")
        + "</li>"
        for event in events
    )
    return (
        "<div data-ssr-fallback>" + _HOME_BODY_STYLE + "<h1>TechEventRadar</h1>"
        f"<p>{_esc(DEFAULT_DESCRIPTION)}</p>"
        f"<h2>Yaklaşan etkinlikler</h2><ul>{items}</ul>"
        '<nav><a href="/kategoriler">Kategoriler</a> · '
        '<a href="/sehirler">Şehirler</a></nav>'
        "</div>"
    )
