from ..utils.event_urls import event_path
from datetime import datetime, timezone
from typing import List

from ..models.event import Event
from ..models.blog_post import BlogPost

SITE_URL = "https://eventradar.dev"
FULL_EVENT_LIMIT = 100


def _format_date(dt) -> str:
    """Format datetime/date to human-readable string."""
    if dt is None:
        return ""
    # Handle both date and datetime objects
    if hasattr(dt, 'tzinfo') and dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime("%d %B %Y")


def build_llms_txt(events: List[Event], posts: List[BlogPost]) -> str:
    """
    Build llms.txt - concise structured overview of the platform for LLMs.

    Follows the llmstxt.org standard with H1 title, blockquote summary,
    and categorized H2 sections with Markdown links.
    """
    lines = []

    # H1 title and summary
    lines.append("# TechEventRadar")
    lines.append("")
    lines.append(
        "> Türkiye'deki güncel teknoloji etkinliklerini (hackathon, bootcamp, "
        "seminer, webinar) tek bir platformda toplayan etkinlik takip sistemi."
    )
    lines.append("")

    # Core Pages section
    lines.append("## Ana Sayfalar")
    lines.append("")
    lines.append(f"- [Ana Sayfa]({SITE_URL}): Güncel teknoloji etkinlikleri listesi")
    lines.append(f"- [Etkinlikler]({SITE_URL}/etkinlikler): Tüm aktif etkinlikler")
    lines.append(f"- [Hackathonlar]({SITE_URL}/hackathonlar): Hackathon etkinlikleri")
    lines.append(f"- [Bootcamplar]({SITE_URL}/bootcamplar): Bootcamp ve eğitim programları")
    lines.append(f"- [Seminerler]({SITE_URL}/seminerler): Seminer ve konferanslar")
    lines.append(f"- [Online Etkinlikler]({SITE_URL}/online-etkinlikler): Sanal etkinlikler")
    lines.append(f"- [Takvim]({SITE_URL}/takvim): Etkinlik takvimi görünümü")
    lines.append(f"- [Blog]({SITE_URL}/blog): Teknoloji ve etkinlik makaleleri")
    lines.append(f"- [Kategoriler]({SITE_URL}/kategoriler): Konuya göre etkinlikler")
    lines.append(f"- [Şehirler]({SITE_URL}/sehirler): Şehre göre etkinlikler")
    lines.append(f"- [Hakkında]({SITE_URL}/hakkinda): Platform hakkında bilgi")
    lines.append(f"- [SSS]({SITE_URL}/sss): Sık sorulan sorular")
    lines.append(f"- [Etkinlik Talep]({SITE_URL}/etkinlik-talep): Yeni etkinlik ekleme talebi")
    lines.append("")

    # Upcoming Events section (top 10)
    upcoming = sorted(
        [e for e in events if e.start_date and e.start_date >= datetime.now(timezone.utc).date()],
        key=lambda e: e.start_date
    )[:10]

    if upcoming:
        lines.append("## Yaklaşan Etkinlikler")
        lines.append("")
        for event in upcoming:
            title = str(event.title or "Başlıksız Etkinlik")
            link = f"{SITE_URL}{event_path(event)}"
            date_str = _format_date(event.start_date)
            city = str(event.city or "Online")
            desc = str(event.description or "").strip()[:100]
            if desc:
                desc = f" - {desc}"
            lines.append(f"- [{title}]({link}): {date_str}, {city}{desc}")
        lines.append("")

    # Recent Blog Posts section
    recent_posts = sorted(
        posts,
        key=lambda p: p.created_at or datetime.min,
        reverse=True
    )[:5]

    if recent_posts:
        lines.append("## Son Blog Yazıları")
        lines.append("")
        for post in recent_posts:
            title = str(post.title or "Başlıksız Yazı")
            link = f"{SITE_URL}/blog/{post.slug}"
            date_str = _format_date(post.created_at)
            lines.append(f"- [{title}]({link}): {date_str}")
        lines.append("")

    # Additional Resources
    lines.append("## Kaynaklar")
    lines.append("")
    lines.append(f"- [RSS Feed]({SITE_URL}/api/events/rss): Etkinlik RSS akışı")
    lines.append(f"- [Sitemap]({SITE_URL}/sitemap.xml): XML site haritası")
    lines.append(f"- [Tam İçerik]({SITE_URL}/llms-full.txt): Detaylı etkinlik bilgileri (LLM'ler için)")
    lines.append("")

    return "\n".join(lines)


def build_llms_full_txt(events: List[Event], posts: List[BlogPost]) -> str:
    """
    Build llms-full.txt - comprehensive content with full event details.

    Provides complete event information for deep context ingestion by LLMs.
    Limited to FULL_EVENT_LIMIT most recent events.
    """
    lines = []

    # Header
    lines.append("# TechEventRadar - Tam Etkinlik Listesi")
    lines.append("")
    lines.append(
        "Bu dosya Türkiye'deki güncel teknoloji etkinliklerinin detaylı bilgilerini içerir. "
        "Her etkinlik için başlık, tarih, konum, açıklama ve kayıt bağlantısı sunulmaktadır."
    )
    lines.append("")

    # Sort events: upcoming first, then by date
    now = datetime.now(timezone.utc).date()
    upcoming = [e for e in events if e.start_date and e.start_date >= now]
    upcoming.sort(key=lambda e: e.start_date)

    past = [e for e in events if e.start_date and e.start_date < now]
    past.sort(key=lambda e: e.start_date, reverse=True)

    sorted_events = (upcoming + past)[:FULL_EVENT_LIMIT]

    if sorted_events:
        lines.append("## Etkinlikler")
        lines.append("")

        for event in sorted_events:
            title = str(event.title or "Başlıksız Etkinlik")
            link = f"{SITE_URL}{event_path(event)}"

            # Event header with metadata
            lines.append(f"### {title}")
            lines.append("")

            # Metadata line
            meta_parts = []
            if event.start_date:
                meta_parts.append(f"**Tarih:** {_format_date(event.start_date)}")
            if event.city:
                meta_parts.append(f"**Konum:** {event.city}")
            if event.source_name:
                meta_parts.append(f"**Kaynak:** {event.source_name}")

            if meta_parts:
                lines.append(" | ".join(meta_parts))
                lines.append("")

            # Description
            description = str(event.description or "").strip()
            if description:
                # Limit description length for full txt
                if len(description) > 1000:
                    description = description[:1000] + "..."
                lines.append(description)
                lines.append("")

            # Registration link if available
            if event.registration_url:
                lines.append(f"**Kayıt:** [{event.registration_url}]({event.registration_url})")
                lines.append("")

            # Event page link
            lines.append(f"[Etkinlik sayfası]({link})")
            lines.append("")
            lines.append("---")
            lines.append("")

    # Blog posts
    recent_posts = sorted(
        posts,
        key=lambda p: p.created_at or datetime.min,
        reverse=True
    )[:20]

    if recent_posts:
        lines.append("## Blog Yazıları")
        lines.append("")

        for post in recent_posts:
            title = str(post.title or "Başlıksız Yazı")
            link = f"{SITE_URL}/blog/{post.slug}"
            date_str = _format_date(post.created_at)

            lines.append(f"### {title}")
            lines.append("")
            lines.append(f"**Tarih:** {date_str}")
            lines.append("")

            # Post content
            content = str(post.content or "").strip()
            if content:
                # Limit content length
                if len(content) > 2000:
                    content = content[:2000] + "..."
                lines.append(content)
                lines.append("")

            lines.append(f"[Yazıyı oku]({link})")
            lines.append("")
            lines.append("---")
            lines.append("")

    return "\n".join(lines)
