/**
 * Builds a compact, deterministic prompt for silent structured event extraction
 * and safely merges the result with the instant DOM baseline.
 */

export const DEFAULT_MODEL_ID = 'Qwen2.5-0.5B-Instruct-q4f16_1-MLC';

export function buildExtractionMessages(snapshot) {
  const systemPrompt =
    'You extract event metadata from webpage text. Return ONLY valid JSON with keys: ' +
    'event_title (string), event_date (YYYY-MM-DD or ""), event_description (concise 1-2 sentence summary, max 240 chars). ' +
    'If a field is unknown, use "". Do not include markdown fences.';

  const userPrompt = [
    `URL: ${snapshot.event_link || ''}`,
    `Current Title: ${snapshot.event_title || ''}`,
    `Current Date: ${snapshot.event_date || ''}`,
    `Page Text:\n${(snapshot.page_text || '').slice(0, 2000)}`,
  ].join('\n');

  return [
    { role: 'system', content: systemPrompt },
    { role: 'user', content: userPrompt },
  ];
}

export function parseRefinedEvent(rawText) {
  if (!rawText || typeof rawText !== 'string') return null;

  const cleaned = rawText
    .replace(/^```json\s*/i, '')
    .replace(/^```\s*/i, '')
    .replace(/```\s*$/i, '')
    .trim();

  try {
    const parsed = JSON.parse(cleaned);
    const result = {};

    if (typeof parsed.event_title === 'string' && parsed.event_title.trim()) {
      result.event_title = parsed.event_title.trim();
    }
    if (
      typeof parsed.event_date === 'string' &&
      /^\d{4}-\d{2}-\d{2}$/.test(parsed.event_date.trim())
    ) {
      result.event_date = parsed.event_date.trim();
    }
    if (typeof parsed.event_description === 'string' && parsed.event_description.trim()) {
      result.event_description = parsed.event_description.trim().slice(0, 300);
    }

    return Object.keys(result).length > 0 ? result : null;
  } catch {
    return null;
  }
}

/**
 * Merges refined fields into current form state without overwriting
 * any field the user has already manually edited.
 */
export function mergeRefinedFields(current, refined, dirtyFields = new Set()) {
  if (!refined) return current;
  const next = { ...current };

  for (const key of ['event_title', 'event_date', 'event_description']) {
    if (!dirtyFields.has(key) && refined[key] && !next[key]) {
      next[key] = refined[key];
    }
  }
  return next;
}
