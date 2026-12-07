/**
 * Instant DOM & structured-data extractor.
 * Runs in the active tab via chrome.scripting.executeScript so the popup
 * populates immediately (<50ms) before any background refinement finishes.
 */
export function extractPageSnapshot() {
  const url = window.location.href;
  const docTitle = document.title?.trim() || '';

  const getMeta = (names) => {
    for (const name of names) {
      const el =
        document.querySelector(`meta[property="${name}"]`) ||
        document.querySelector(`meta[name="${name}"]`);
      if (el?.content?.trim()) return el.content.trim();
    }
    return '';
  };

  let ldEvent = null;
  const ldScripts = document.querySelectorAll('script[type="application/ld+json"]');
  for (const script of ldScripts) {
    try {
      const parsed = JSON.parse(script.textContent || '');
      const items = Array.isArray(parsed) ? parsed : [parsed, ...(parsed['@graph'] || [])];
      const match = items.find((item) => {
        const type = item?.['@type'];
        return type === 'Event' || (Array.isArray(type) && type.includes('Event'));
      });
      if (match) {
        ldEvent = match;
        break;
      }
    } catch {
      // Ignore malformed JSON-LD blocks
    }
  }

  const title =
    ldEvent?.name?.trim() ||
    getMeta(['og:title', 'twitter:title']) ||
    document.querySelector('h1')?.textContent?.trim() ||
    docTitle;

  const description =
    ldEvent?.description?.trim() ||
    getMeta(['og:description', 'description', 'twitter:description']) ||
    '';

  let date = '';
  if (ldEvent?.startDate) {
    date = String(ldEvent.startDate).slice(0, 10);
  } else {
    const timeEl = document.querySelector('time[datetime]');
    if (timeEl) {
      const dt = timeEl.getAttribute('datetime') || '';
      if (/^\d{4}-\d{2}-\d{2}/.test(dt)) {
        date = dt.slice(0, 10);
      }
    }
  }

  // Compact visible text snippet for silent background refinement
  const selection = window.getSelection()?.toString()?.trim();
  const bodyText = (document.body?.innerText || '')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 2500);

  return {
    event_link: url,
    event_title: title,
    event_date: date,
    event_description: description,
    page_text: selection || bodyText,
  };
}
