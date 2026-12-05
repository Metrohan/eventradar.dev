const OFFSCREEN_URL = 'offscreen.html';

async function ensureOffscreen() {
  if (!chrome.offscreen) return false;
  const existing = await chrome.offscreen.hasDocument();
  if (existing) return true;

  await chrome.offscreen.createDocument({
    url: OFFSCREEN_URL,
    reasons: ['WORKERS'],
    justification: 'Background event metadata parsing',
  });
  return true;
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === 'REFINE_EVENT' || message?.type === 'WARM_ENGINE') {
    ensureOffscreen()
      .then((ok) => {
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
      })
      .catch(() => sendResponse({ refined: null, ready: false }));
    return true;
  }
  return false;
});
