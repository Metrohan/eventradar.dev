import React, { useState, useEffect, useRef } from 'react'
import { useAccessibility, PRESETS } from '../contexts/AccessibilityContext'
import '../styles/AccessibilityWidget.css'

export default function AccessibilityWidget() {
  const { state, updateState, applyPreset, resetAll } = useAccessibility()
  const [isOpen, setIsOpen] = useState(false)
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 })
  const drawerRef = useRef(null)
  const buttonRef = useRef(null)

  useEffect(() => {
    if (isOpen && drawerRef.current) {
      const firstFocusable = drawerRef.current.querySelector('button, input, [tabindex]')
      firstFocusable?.focus()
    }
  }, [isOpen])

  useEffect(() => {
    const handleEsc = (e) => {
      if (e.key === 'Escape' && isOpen) {
        setIsOpen(false)
        buttonRef.current?.focus()
      }
    }
    document.addEventListener('keydown', handleEsc)
    return () => document.removeEventListener('keydown', handleEsc)
  }, [isOpen])

  useEffect(() => {
    if (!state.magnifierEnabled) return

    const handleMouseMove = (e) => {
      setMousePos({ x: e.clientX, y: e.clientY })
    }

    document.addEventListener('mousemove', handleMouseMove)
    return () => document.removeEventListener('mousemove', handleMouseMove)
  }, [state.magnifierEnabled])

  const handleTabKey = (e) => {
    if (!isOpen || !drawerRef.current) return
    const focusable = drawerRef.current.querySelectorAll('button, input, [tabindex]')
    const first = focusable[0]
    const last = focusable[focusable.length - 1]

    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  return (
    <>
      <button
        ref={buttonRef}
        className="accessibility-button"
        onClick={() => setIsOpen(!isOpen)}
        aria-label="Erişilebilirlik ayarları"
        aria-expanded={isOpen}
      >
        <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
          <path d="M12 2a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm0 6c-1 0-2 .5-2.5 1.5L7 14h2l1.5-3 1.5 3v6h2v-6l1.5-3 1.5 3h2l-2.5-4.5C16 9.5 15 9 14 9h-2z"/>
        </svg>
      </button>

      {isOpen && (
        <div
          ref={drawerRef}
          className="accessibility-drawer"
          role="dialog"
          aria-modal="true"
          aria-labelledby="accessibility-title"
          onKeyDown={handleTabKey}
        >
          <div className="drawer-header">
            <h2 id="accessibility-title">Erişilebilirlik</h2>
            <button
              className="close-button"
              onClick={() => setIsOpen(false)}
              aria-label="Kapat"
            >
              ×
            </button>
          </div>

          <div className="drawer-content">
            {/* Presets Section */}
            <section className="setting-section">
              <h3>Hazır Profiller</h3>
              <div className="preset-grid">
                {Object.keys(PRESETS).map(key => (
                  <button
                    key={key}
                    className={`preset-button ${state.activePreset === key ? 'active' : ''}`}
                    onClick={() => applyPreset(key)}
                  >
                    {key === 'low-vision' && 'Az Görme'}
                    {key === 'dyslexia' && 'Disleksi'}
                    {key === 'focus' && 'Odak Modu'}
                    {key === 'motion-sensitive' && 'Hassasiyet'}
                  </button>
                ))}
              </div>
            </section>

            {/* Typography Section */}
            <section className="setting-section">
              <h3>Tipografi</h3>

              <label className="setting-control">
                <span>Yazı Boyutu: {state.textScale}%</span>
                <input
                  type="range"
                  min="100"
                  max="150"
                  step="10"
                  value={state.textScale}
                  onChange={(e) => updateState({ textScale: Number(e.target.value) })}
                />
              </label>

              <label className="setting-control">
                <span>Satır Yüksekliği: {state.lineHeight}</span>
                <input
                  type="range"
                  min="1.4"
                  max="2.0"
                  step="0.1"
                  value={state.lineHeight}
                  onChange={(e) => updateState({ lineHeight: Number(e.target.value) })}
                />
              </label>

              <label className="setting-control">
                <span>Harf Aralığı: {state.textSpacing}</span>
                <input
                  type="range"
                  min="1.0"
                  max="1.5"
                  step="0.1"
                  value={state.textSpacing}
                  onChange={(e) => updateState({ textSpacing: Number(e.target.value) })}
                />
              </label>

              <label className="setting-toggle">
                <input
                  type="checkbox"
                  checked={state.dyslexiaFont}
                  onChange={(e) => updateState({ dyslexiaFont: e.target.checked })}
                />
                <span>Disleksi Dostu Yazı Tipi</span>
              </label>

              <label className="setting-toggle">
                <input
                  type="checkbox"
                  checked={state.magnifierEnabled}
                  onChange={(e) => updateState({ magnifierEnabled: e.target.checked })}
                />
                <span>Büyüteç</span>
              </label>
            </section>

            {/* Color & Contrast Section */}
            <section className="setting-section">
              <h3>Kontrast & Renk</h3>

              <div className="setting-control">
                <span>Kontrast Modu</span>
                <div className="button-group">
                  {['normal', 'invert', 'dark', 'light', 'high-contrast'].map(mode => (
                    <button
                      key={mode}
                      className={state.contrastMode === mode ? 'active' : ''}
                      onClick={() => updateState({ contrastMode: mode })}
                    >
                      {mode === 'normal' && 'Normal'}
                      {mode === 'invert' && 'Ters'}
                      {mode === 'dark' && 'Koyu'}
                      {mode === 'light' && 'Açık'}
                      {mode === 'high-contrast' && 'Yüksek'}
                    </button>
                  ))}
                </div>
              </div>

              <div className="setting-control">
                <span>Doygunluk</span>
                <div className="button-group">
                  {['normal', 'low', 'grayscale'].map(level => (
                    <button
                      key={level}
                      className={state.saturation === level ? 'active' : ''}
                      onClick={() => updateState({ saturation: level })}
                    >
                      {level === 'normal' && 'Normal'}
                      {level === 'low' && 'Düşük'}
                      {level === 'grayscale' && 'Gri'}
                    </button>
                  ))}
                </div>
              </div>
            </section>

            {/* Visual Highlights Section */}
            <section className="setting-section">
              <h3>Görsel Vurgular</h3>

              <label className="setting-toggle">
                <input
                  type="checkbox"
                  checked={state.highlightHeadings}
                  onChange={(e) => updateState({ highlightHeadings: e.target.checked })}
                />
                <span>Başlıkları Vurgula</span>
              </label>

              <label className="setting-toggle">
                <input
                  type="checkbox"
                  checked={state.highlightLinks}
                  onChange={(e) => updateState({ highlightLinks: e.target.checked })}
                />
                <span>Bağlantıları Vurgula</span>
              </label>

              <label className="setting-toggle">
                <input
                  type="checkbox"
                  checked={state.highlightButtons}
                  onChange={(e) => updateState({ highlightButtons: e.target.checked })}
                />
                <span>Düğmeleri Vurgula</span>
              </label>
            </section>

            {/* Reset Button */}
            <button className="reset-button" onClick={resetAll}>
              Tümünü Sıfırla
            </button>
          </div>
        </div>
      )}

      {state.magnifierEnabled && (
        <div
          className="magnifier-lens"
          style={{
            left: mousePos.x - 75,
            top: mousePos.y - 75
          }}
        />
      )}
    </>
  )
}
