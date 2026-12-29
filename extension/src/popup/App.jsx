import React, { useCallback, useEffect, useRef, useState } from 'react';
import { extractPageSnapshot } from '../extractors/domExtractor.js';
import { mergeRefinedFields } from '../engine/smartParser.js';
import {
  getSmartAutofillEnabled,
  setSmartAutofillEnabled,
} from '../engine/preferences.js';

const API_BASE = import.meta.env.VITE_API_BASE || 'https://eventradar.dev';

export default function App() {
  const [form, setForm] = useState({
    event_link: '',
    event_title: '',
    event_date: '',
    event_description: '',
    contact_email: '',
  });
  const [smartAutofill, setSmartAutofill] = useState(false);
  const [refining, setRefining] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [status, setStatus] = useState(null);
  const dirtyFieldsRef = useRef(new Set());
  const snapshotRef = useRef(null);
  const refineRequestIdRef = useRef(0);
  const mountedRef = useRef(true);

  const runSmartAutofill = useCallback((snapshot) => {
    if (!snapshot || !chrome?.runtime?.sendMessage) return;
    if (snapshot.event_date && snapshot.event_description) return;

    const requestId = ++refineRequestIdRef.current;
    setRefining(true);
    chrome.runtime.sendMessage({ type: 'REFINE_EVENT', snapshot }, (res) => {
      if (!mountedRef.current || refineRequestIdRef.current !== requestId) return;
      setRefining(false);
      if (res?.refined) {
        setForm((prev) =>
          mergeRefinedFields(prev, res.refined, dirtyFieldsRef.current)
        );
      }
    });
  }, []);

  useEffect(() => {
    mountedRef.current = true;

    async function initFromActiveTab() {
      const enabled = await getSmartAutofillEnabled();
      if (!mountedRef.current) return;
      setSmartAutofill(enabled);

      if (!chrome?.tabs?.query || !chrome?.scripting?.executeScript) return;

      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (!tab?.id) return;

      try {
        const [{ result: snapshot }] = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: extractPageSnapshot,
        });

        if (!mountedRef.current || !snapshot) return;
        snapshotRef.current = snapshot;

        setForm((prev) => ({
          ...prev,
          event_link: snapshot.event_link || '',
          event_title: snapshot.event_title || '',
          event_date: snapshot.event_date || '',
          event_description: snapshot.event_description || '',
        }));

        // Only run background Smart Autofill when the user has explicitly opted in
        if (enabled && (!snapshot.event_date || !snapshot.event_description)) {
          runSmartAutofill(snapshot);
        }
      } catch {
        // Restricted pages (chrome://, etc.) fall back to empty manual form
      }
    }

    initFromActiveTab();
    return () => {
      mountedRef.current = false;
    };
  }, [runSmartAutofill]);

  const handleToggleSmartAutofill = async (e) => {
    const nextEnabled = e.target.checked;
    setSmartAutofill(nextEnabled);
    await setSmartAutofillEnabled(nextEnabled);

    if (nextEnabled) {
      const snapshot = snapshotRef.current;
      if (snapshot && (!form.event_date || !form.event_description)) {
        runSmartAutofill({
          ...snapshot,
          event_date: form.event_date || snapshot.event_date,
          event_description: form.event_description || snapshot.event_description,
        });
      }
    } else {
      refineRequestIdRef.current += 1;
      setRefining(false);
      chrome?.runtime?.sendMessage?.({ type: 'DISABLE_SMART_AUTOFILL' });
    }
  };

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

      <section className="autofill-card" aria-label="Smart Autofill">
        <div className="autofill-row">
          <span className="autofill-title">Smart Autofill</span>
          <label className="toggle-switch">
            <input
              type="checkbox"
              role="switch"
              aria-label="Enable Smart Autofill"
              checked={smartAutofill}
              onChange={handleToggleSmartAutofill}
            />
            <span className="toggle-slider" />
          </label>
        </div>
        <p className="autofill-hint">
          {smartAutofill
            ? refining
              ? 'Filling missing date or description on your device…'
              : 'On-device autofill enabled for pages with missing details.'
            : 'Automatically fills missing dates & descriptions on your device. Enabling requires a one-time background download (~350 MB).'}
        </p>
      </section>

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
