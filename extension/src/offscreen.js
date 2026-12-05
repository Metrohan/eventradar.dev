import { CreateMLCEngine } from '@mlc-ai/web-llm';
import {
  DEFAULT_MODEL_ID,
  buildExtractionMessages,
  parseRefinedEvent,
} from './engine/smartParser.js';

let enginePromise = null;

/**
 * Silently initializes the local WebGPU engine on demand.
 * No progress bars, no model names, no user-facing AI state.
 */
async function getEngine() {
  if (typeof navigator === 'undefined' || !('gpu' in navigator)) {
    return null;
  }
  if (!enginePromise) {
    enginePromise = CreateMLCEngine(DEFAULT_MODEL_ID).catch(() => {
      enginePromise = null;
      return null;
    });
  }
  return enginePromise;
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === 'WARM_ENGINE') {
    getEngine().then((engine) => sendResponse({ ready: Boolean(engine) }));
    return true;
  }

  if (message?.type === 'REFINE_EVENT') {
    (async () => {
      const engine = await getEngine();
      if (!engine) {
        sendResponse({ refined: null });
        return;
      }

      try {
        const reply = await engine.chat.completions.create({
          messages: buildExtractionMessages(message.snapshot),
          temperature: 0.1,
          max_tokens: 220,
          response_format: { type: 'json_object' },
        });
        const content = reply?.choices?.[0]?.message?.content || '';
        sendResponse({ refined: parseRefinedEvent(content) });
      } catch {
        sendResponse({ refined: null });
      }
    })();
    return true;
  }

  return false;
});
