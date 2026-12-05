import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildExtractionMessages,
  mergeRefinedFields,
  parseRefinedEvent,
} from '../src/engine/smartParser.js';

test('buildExtractionMessages includes snapshot context', () => {
  const messages = buildExtractionMessages({
    event_link: 'https://example.com/conf',
    event_title: 'JS Conf',
    event_date: '',
    page_text: 'Join us on 2026-05-14 in Istanbul.',
  });

  assert.equal(messages.length, 2);
  assert.equal(messages[0].role, 'system');
  assert.match(messages[1].content, /https:\/\/example\.com\/conf/);
  assert.match(messages[1].content, /2026-05-14/);
});

test('parseRefinedEvent handles fenced JSON and validates date format', () => {
  const raw = '```json\n{"event_title":"React Day","event_date":"2026-06-01","event_description":"Annual meetup."}\n```';
  const parsed = parseRefinedEvent(raw);

  assert.deepEqual(parsed, {
    event_title: 'React Day',
    event_date: '2026-06-01',
    event_description: 'Annual meetup.',
  });
});

test('parseRefinedEvent ignores invalid dates and malformed JSON', () => {
  assert.equal(parseRefinedEvent('not json'), null);
  const parsed = parseRefinedEvent('{"event_date":"next friday","event_title":"Meetup"}');
  assert.deepEqual(parsed, { event_title: 'Meetup' });
});

test('mergeRefinedFields does not overwrite user-edited or existing fields', () => {
  const current = {
    event_title: 'User Title',
    event_date: '',
    event_description: '',
  };
  const refined = {
    event_title: 'AI Title',
    event_date: '2026-07-10',
    event_description: 'Refined summary',
  };
  const dirty = new Set(['event_title']);

  const merged = mergeRefinedFields(current, refined, dirty);
  assert.deepEqual(merged, {
    event_title: 'User Title',
    event_date: '2026-07-10',
    event_description: 'Refined summary',
  });
});
