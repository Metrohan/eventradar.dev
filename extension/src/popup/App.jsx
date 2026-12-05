import React, { useEffect, useRef, useState } from 'react';
import { extractPageSnapshot } from '../extractors/domExtractor.js';
import { mergeRefinedFields } from '../engine/smartParser.js';

const API_BASE = import.meta.env.VITE_API_BASE || 'https://eventradar.dev';

export default function App() {
  const [form, setForm] = useState({
    event_link: '',
    event_title: '',
    event_date: '',
    event_description: '',
    contact_email: '',
  });
  const [refining, setRefining] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [status, setStatus] = useState(null);
  const dirtyFieldsRef = useRef(new Set());

  useEffect(() => {
    let active = true;

    async function initFromActiveTab() {
      if (!chrome?.tabs?.query || !chrome?.scripting?.executeScript) return;

      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (!tab?.id) return;

      try {
        const [{ result: snapshot }] = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: extractPageSnapshot,
        });

        if (!active || !snapshot) return;

        setForm((prev) => ({
          ...prev,
          event_link: snapshot.event_link || '',
          event_title: snapshot.event_title || '',
          event_date: snapshot.event_date || '',
          event_description: snapshot.event_description || '',
        }));

        // Silently refine any missing fields in the background
        if (!snapshot.event_date || !snapshot.event_description) {
          setRefining(true);
          chrome.runtime.sendMessage({ type: 'REFINE_EVENT', snapshot }, (res) => {
            if (!active) return;
            setRefining(false);
            if (res?.refined) {
              setForm((prev) =>
                mergeRefinedFields(prev, res.refined, dirtyFieldsRef.current)
              );
            }
          });
        }
      } catch {
        // Restricted pages (chrome://, etc.) fall back to empty manual form
      }
    }

    initFromActiveTab();
    return () => {
      active = false;
    };
  }, []);

  const handleChange = (field) => (e) => {
    dirtyFieldsRef.current.add(field);
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setStatus(null);

    try {
      const payload = {
        event_link: form.event_link.trim(),
        event_title: form.event_title.trim(),
        event_date: form.event_date || null,
        event_description: form.event_description.trim() || null,
        contact_email: form.contact_email.trim() || null,
      };

      const res = await fetch(`${API_BASE}/api/event-requests`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        throw new Error(`Request failed (${res.status})`);
      }

      setStatus({ type: 'success', text: 'Event submitted to EventRadar!' });
    } catch (err) {
      setStatus({
        type: 'error',
        text: err.message || 'Could not submit event. Please try again.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="popup-shell">
      <header className="popup-header">
        <span className="brand-dot" />
        <h1>Save to EventRadar</h1>
      </header>

      <form onSubmit={handleSubmit} className="popup-form">
        <label>
          <span>Event URL *</span>
          <input
            type="url"
            required
            value={form.event_link}
            onChange={handleChange('event_link')}
            placeholder="https://..."
          />
        </label>

        <label>
          <span>Title *</span>
          <input
            type="text"
            required
            value={form.event_title}
            onChange={handleChange('event_title')}
            placeholder="Event name"
          />
        </label>

        <label>
          <span>Date {refining && !form.event_date ? '• detecting…' : ''}</span>
          <input
            type="date"
            value={form.event_date}
            onChange={handleChange('event_date')}
          />
        </label>

        <label>
          <span>
            Description {refining && !form.event_description ? '• filling…' : ''}
          </span>
          <textarea
            rows={3}
            value={form.event_description}
            onChange={handleChange('event_description')}
            placeholder="Short summary of the event"
          />
        </label>

        <label>
          <span>Your Email (optional)</span>
          <input
            type="email"
            value={form.contact_email}
            onChange={handleChange('contact_email')}
            placeholder="you@example.com"
          />
        </label>

        {status && (
          <div className={`status-banner ${status.type}`}>{status.text}</div>
        )}

        <button type="submit" disabled={submitting} className="submit-btn">
          {submitting ? 'Saving…' : 'Submit Event'}
        </button>
      </form>
    </div>
  );
}
