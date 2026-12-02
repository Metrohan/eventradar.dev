import React, { createContext, useContext, useState, useEffect } from 'react'

const AccessibilityContext = createContext()

const STORAGE_KEY = 'accessibility-settings'

const DEFAULT_STATE = {
  activePreset: null,
  textScale: 100,
  lineHeight: 1.6,
  textSpacing: 1.0,
  dyslexiaFont: false,
  magnifierEnabled: false,
  contrastMode: 'normal',
  saturation: 'normal',
  highlightHeadings: false,
  highlightLinks: false,
  highlightButtons: false,
  motionSensitive: false
}

export const PRESETS = {
  'low-vision': {
    textScale: 130,
    lineHeight: 1.8,
    contrastMode: 'high-contrast',
    highlightHeadings: true,
    highlightLinks: true
  },
  'dyslexia': {
    dyslexiaFont: true,
    textSpacing: 1.3,
    lineHeight: 1.8
  },
  'focus': {
    highlightHeadings: true,
    highlightLinks: true,
    highlightButtons: true,
    saturation: 'low'
  },
  'motion-sensitive': {
    motionSensitive: true
  }
}

export function AccessibilityProvider({ children }) {
  const [state, setState] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      return saved ? JSON.parse(saved) : DEFAULT_STATE
    } catch {
      return DEFAULT_STATE
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state))
    } catch {
      // localStorage unavailable
    }
  }, [state])

  useEffect(() => {
    const html = document.documentElement
    html.setAttribute('data-a11y-text-scale', state.textScale)
    html.setAttribute('data-a11y-line-height', state.lineHeight)
    html.setAttribute('data-a11y-text-spacing', state.textSpacing)
    html.setAttribute('data-a11y-dyslexia-font', state.dyslexiaFont)
    html.setAttribute('data-a11y-contrast', state.contrastMode)
    html.setAttribute('data-a11y-saturation', state.saturation)
    html.setAttribute('data-a11y-highlight-headings', state.highlightHeadings)
    html.setAttribute('data-a11y-highlight-links', state.highlightLinks)
    html.setAttribute('data-a11y-highlight-buttons', state.highlightButtons)
    html.setAttribute('data-a11y-motion-sensitive', state.motionSensitive)
  }, [state])

  const updateState = (updates) => {
    setState(prev => ({ ...prev, ...updates, activePreset: null }))
  }

  const applyPreset = (presetName) => {
    if (presetName === null) {
      setState(DEFAULT_STATE)
    } else {
      const presetValues = PRESETS[presetName]
      setState(prev => ({ ...prev, ...presetValues, activePreset: presetName }))
    }
  }

  const resetAll = () => {
    setState(DEFAULT_STATE)
  }

  return (
    <AccessibilityContext.Provider value={{ state, updateState, applyPreset, resetAll }}>
      {children}
    </AccessibilityContext.Provider>
  )
}

export function useAccessibility() {
  const context = useContext(AccessibilityContext)
  if (!context) {
    throw new Error('useAccessibility must be used within AccessibilityProvider')
  }
  return context
}
