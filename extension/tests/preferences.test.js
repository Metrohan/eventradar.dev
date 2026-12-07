import test from 'node:test';
import assert from 'node:assert/strict';
import {
  SMART_AUTOFILL_STORAGE_KEY,
  getSmartAutofillEnabled,
  setSmartAutofillEnabled,
} from '../src/engine/preferences.js';

function createMemoryStorage(initial = {}) {
  const store = { ...initial };
  return {
    async get(key) {
      return { [key]: store[key] };
    },
    async set(values) {
      Object.assign(store, values);
    },
  };
}

test('getSmartAutofillEnabled defaults to false when unset or unavailable', async () => {
  assert.equal(await getSmartAutofillEnabled(null), false);
  const storage = createMemoryStorage();
  assert.equal(await getSmartAutofillEnabled(storage), false);
});

test('setSmartAutofillEnabled persists explicit opt-in and opt-out', async () => {
  const storage = createMemoryStorage();

  assert.equal(await setSmartAutofillEnabled(true, storage), true);
  assert.equal(await getSmartAutofillEnabled(storage), true);

  assert.equal(await setSmartAutofillEnabled(false, storage), false);
  assert.equal(await getSmartAutofillEnabled(storage), false);
});

test('getSmartAutofillEnabled requires strict boolean true', async () => {
  const storage = createMemoryStorage({ [SMART_AUTOFILL_STORAGE_KEY]: 'yes' });
  assert.equal(await getSmartAutofillEnabled(storage), false);
});
