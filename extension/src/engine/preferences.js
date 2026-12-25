export const SMART_AUTOFILL_STORAGE_KEY = 'smartAutofillEnabled';

/**
 * Reads the persisted opt-in state for Smart Autofill (defaults to false).
 */
export async function getSmartAutofillEnabled(storage = globalThis.chrome?.storage?.local) {
  if (!storage?.get) return false;
  try {
    const result = await storage.get(SMART_AUTOFILL_STORAGE_KEY);
    return result?.[SMART_AUTOFILL_STORAGE_KEY] === true;
  } catch {
    return false;
  }
}

/**
 * Persists the user's explicit opt-in state for Smart Autofill.
 */
export async function setSmartAutofillEnabled(
  enabled,
  storage = globalThis.chrome?.storage?.local
) {
  const value = Boolean(enabled);
  if (!storage?.set) return value;
  try {
    await storage.set({ [SMART_AUTOFILL_STORAGE_KEY]: value });
  } catch {
    // Ignore storage write errors in restricted contexts
  }
  return value;
}
