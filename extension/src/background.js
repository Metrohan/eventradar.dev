import { getSmartAutofillEnabled } from './engine/preferences.js';

const OFFSCREEN_URL = 'offscreen.html';

async function ensureOffscreen() {
  if (!chrome.offscreen) return false;
  const existing = await chrome.offscreen.hasDocument();
  if (existing) return true;

  await chrome.offscreen.createDocument({
    url: OFFSCREEN_URL,
    reasons: ['WORKERS'],
    justification: 'Opt-in on-device event metadata parsing',
  });
  return true;
}

async function closeOffscreen() {
  if (!chrome.offscreen) return;
  const existing = await chrome.offscreen.hasDocument();
  if (existing) {
    await chrome.offscreen.closeDocument();
  }
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === 'DISABLE_SMART_AUTOFILL') {
    closeOffscreen()
      .then(() => sendResponse({ ok: true }))
      .catch(() => sendResponse({ ok: false }));
    return true;
  }

  if (message?.type === 'REFINE_EVENT' || message?.type === 'WARM_ENGINE') {
    getSmartAutofillEnabled()
      .then((enabled) => {
        if (!enabled) {
          sendResponse({ refined: null, ready: false, optedOut: true });
          return;
        }
        return ensureOffscreen().then((ok) => {
          if (!ok) {
            sendResponse({ refined: null, ready: false });
            return;
          }
          chrome.runtime.sendMessage(message, (res) => {
            if (chrome.runtime.lastError) {
              sendResponse({ refined: null, ready: false });
            } else {
              sendResponse(res);
            }
          });
        });
      })
      .catch(() => sendResponse({ refined: null, ready: false }));
    return true;
  }
  return false;
});
