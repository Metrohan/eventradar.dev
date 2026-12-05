import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { getStored, setStored } from '../utils/storage';

const STORAGE_KEY = 'a11y_settings';

export const DEFAULT_A11Y_SETTINGS = {
  textSize: '100',
  lineHeight: 'normal',
  textSpacing: 'normal',
  readableFont: false,
  textMagnifier: false,
  contrast: 'normal',
  saturation: 'normal',
  highlightHeadings: false,
  highlightLinks: false,
  reduceMotion: false,
  activePreset: null,
};

export const A11Y_PRESETS = {
  'low-vision': {
    textSize: '125',
    lineHeight: '1.75',
    contrast: 'high-contrast',
  },
  dyslexia: {
    readableFont: true,
    textSpacing: 'wide',
    lineHeight: '1.75',
  },
  focus: {
    highlightHeadings: true,
    highlightLinks: true,
    saturation: 'low',
  },
  motion: {
    reduceMotion: true,
  },
};

const AccessibilityContext = createContext(null);

export const useAccessibility = () => {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) {
    throw new Error('useAccessibility must be used within AccessibilityProvider');
  }
  return ctx;
};

const loadInitialSettings = () => {
  try {
    const raw = getStored(STORAGE_KEY);
    if (!raw) return DEFAULT_A11Y_SETTINGS;
    const parsed = JSON.parse(raw);
    return { ...DEFAULT_A11Y_SETTINGS, ...parsed };
  } catch {
    return DEFAULT_A11Y_SETTINGS;
  }
};

export const AccessibilityProvider = ({ children }) => {
  const [settings, setSettings] = useState(loadInitialSettings);

  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute('data-a11y-text-size', settings.textSize);
    root.setAttribute('data-a11y-line-height', settings.lineHeight);
    root.setAttribute('data-a11y-text-spacing', settings.textSpacing);
    root.setAttribute('data-a11y-readable-font', String(settings.readableFont));
    root.setAttribute('data-a11y-contrast', settings.contrast);
    root.setAttribute('data-a11y-saturation', settings.saturation);
    root.setAttribute('data-a11y-highlight-headings', String(settings.highlightHeadings));
    root.setAttribute('data-a11y-highlight-links', String(settings.highlightLinks));
    root.setAttribute('data-a11y-reduce-motion', String(settings.reduceMotion));

    setStored(STORAGE_KEY, JSON.stringify(settings));
  }, [settings]);

  const updateSetting = useCallback((key, value) => {
    setSettings((prev) => ({
      ...prev,
      [key]: value,
      activePreset: null,
    }));
  }, []);

  const applyPreset = useCallback((presetKey) => {
    setSettings((prev) => {
      if (prev.activePreset === presetKey) {
        return DEFAULT_A11Y_SETTINGS;
      }
      const presetValues = A11Y_PRESETS[presetKey];
      if (!presetValues) return prev;
      return {
        ...DEFAULT_A11Y_SETTINGS,
        ...presetValues,
        activePreset: presetKey,
      };
    });
  }, []);

  const resetAll = useCallback(() => {
    setSettings(DEFAULT_A11Y_SETTINGS);
  }, []);

  const hasActiveSettings =
    settings.textSize !== '100' ||
    settings.lineHeight !== 'normal' ||
    settings.textSpacing !== 'normal' ||
    settings.readableFont ||
    settings.textMagnifier ||
    settings.contrast !== 'normal' ||
    settings.saturation !== 'normal' ||
    settings.highlightHeadings ||
    settings.highlightLinks ||
    settings.reduceMotion;

  return (
    <AccessibilityContext.Provider
      value={{
        settings,
        updateSetting,
        applyPreset,
        resetAll,
        hasActiveSettings,
      }}
    >
      {children}
    </AccessibilityContext.Provider>
  );
};
