import React, { useState, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { useAccessibility } from '../contexts/AccessibilityContext';

const TEXT_SIZES = ['100', '110', '125', '150'];
const LINE_HEIGHTS = ['normal', '1.5', '1.75', '2'];
const TEXT_SPACINGS = ['normal', 'medium', 'wide'];
const CONTRAST_MODES = ['normal', 'invert', 'dark', 'light', 'high-contrast'];
const SATURATION_MODES = ['normal', 'low', 'grayscale'];
const PRESET_KEYS = ['low-vision', 'dyslexia', 'focus', 'motion'];

const AccessibilityWidget = () => {
  const { t } = useTranslation();
  const { settings, updateSetting, applyPreset, resetAll, hasActiveSettings } = useAccessibility();
  const [isOpen, setIsOpen] = useState(false);
  const [magnifier, setMagnifier] = useState({ visible: false, text: '', x: 0, y: 0 });

  const triggerRef = useRef(null);
  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        setIsOpen(false);
        triggerRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen]);

  useEffect(() => {
    if (!settings.textMagnifier) {
      setMagnifier((prev) => (prev.visible ? { ...prev, visible: false } : prev));
      return;
    }

    const handleMouseOver = (e) => {
      const target = e.target;
      if (!target || !target.closest?.('.App')) {
        setMagnifier((prev) => (prev.visible ? { ...prev, visible: false } : prev));
        return;
      }
      const text = target.innerText?.trim();
      if (!text || text.length > 280) return;

      setMagnifier({
        visible: true,
        text,
        x: Math.max(8, Math.min(e.clientX + 16, window.innerWidth - 440)),
        y: Math.max(8, Math.min(e.clientY + 16, window.innerHeight - 140)),
      });
    };

    const handleMouseOut = () => {
      setMagnifier((prev) => (prev.visible ? { ...prev, visible: false } : prev));
    };

    document.addEventListener('mouseover', handleMouseOver);
    document.addEventListener('mouseout', handleMouseOut);
    return () => {
      document.removeEventListener('mouseover', handleMouseOver);
      document.removeEventListener('mouseout', handleMouseOut);
    };
  }, [settings.textMagnifier]);

  const handleClose = () => {
    setIsOpen(false);
    triggerRef.current?.focus();
  };

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        className="a11y-trigger-btn"
        aria-label={t('a11y.openPanel')}
        aria-expanded={isOpen}
        aria-controls="a11y-dialog"
        onClick={() => setIsOpen((prev) => !prev)}
        title={t('a11y.title')}
      >
        {hasActiveSettings && <span className="a11y-trigger-dot" aria-hidden="true" />}
        <svg
          width="22"
          height="22"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="4.5" r="2" />
          <path d="M5 8.5h14" />
          <path d="M12 8.5v5.5" />
          <path d="M9 21l3-7 3 7" />
        </svg>
      </button>

      {isOpen && (
        <>
          <div className="a11y-backdrop" onClick={handleClose} aria-hidden="true" />
          <div
            id="a11y-dialog"
            className="a11y-panel"
            role="dialog"
            aria-modal="true"
            aria-labelledby="a11y-panel-title"
          >
            <div className="a11y-panel-header">
              <h2 id="a11y-panel-title" className="a11y-panel-title">
                {t('a11y.title')}
              </h2>
              <button
                ref={closeBtnRef}
                type="button"
                className="a11y-close-btn"
                onClick={handleClose}
                aria-label={t('a11y.closePanel')}
              >
                ×
              </button>
            </div>

            <div className="a11y-panel-body">
              {/* 1. Preset Profiles */}
              <section aria-labelledby="a11y-presets-heading">
                <h3 id="a11y-presets-heading" className="a11y-section-title">
                  {t('a11y.sections.presets')}
                </h3>
                <div className="a11y-grid-2">
                  {PRESET_KEYS.map((key) => (
                    <button
                      key={key}
                      type="button"
                      className={`a11y-option-btn ${settings.activePreset === key ? 'active' : ''}`}
                      aria-pressed={settings.activePreset === key}
                      onClick={() => applyPreset(key)}
                    >
                      {t(`a11y.presets.${key}`)}
                    </button>
                  ))}
                </div>
              </section>

              {/* 2. Typography & Reading Controls */}
              <section aria-labelledby="a11y-typography-heading">
                <h3 id="a11y-typography-heading" className="a11y-section-title">
                  {t('a11y.sections.typography')}
                </h3>

                <div className="a11y-control-group">
                  <span className="a11y-control-label">{t('a11y.textSize')}</span>
                  <div className="a11y-grid-4">
                    {TEXT_SIZES.map((size) => (
                      <button
                        key={size}
                        type="button"
                        className={`a11y-option-btn ${settings.textSize === size ? 'active' : ''}`}
                        aria-pressed={settings.textSize === size}
                        onClick={() => updateSetting('textSize', size)}
                      >
                        {size}%
                      </button>
                    ))}
                  </div>
                </div>

                <div className="a11y-control-group">
                  <span className="a11y-control-label">{t('a11y.lineHeight')}</span>
                  <div className="a11y-grid-4">
                    {LINE_HEIGHTS.map((lh) => (
                      <button
                        key={lh}
                        type="button"
                        className={`a11y-option-btn ${settings.lineHeight === lh ? 'active' : ''}`}
                        aria-pressed={settings.lineHeight === lh}
                        onClick={() => updateSetting('lineHeight', lh)}
                      >
                        {lh === 'normal' ? t('a11y.normal') : lh}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="a11y-control-group">
                  <span className="a11y-control-label">{t('a11y.textSpacing')}</span>
                  <div className="a11y-grid-3">
                    {TEXT_SPACINGS.map((sp) => (
                      <button
                        key={sp}
                        type="button"
                        className={`a11y-option-btn ${settings.textSpacing === sp ? 'active' : ''}`}
                        aria-pressed={settings.textSpacing === sp}
                        onClick={() => updateSetting('textSpacing', sp)}
                      >
                        {t(`a11y.spacing.${sp}`)}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="a11y-grid-2">
                  <button
                    type="button"
                    className={`a11y-option-btn ${settings.readableFont ? 'active' : ''}`}
                    aria-pressed={settings.readableFont}
                    onClick={() => updateSetting('readableFont', !settings.readableFont)}
                  >
                    {t('a11y.readableFont')}
                  </button>
                  <button
                    type="button"
                    className={`a11y-option-btn ${settings.textMagnifier ? 'active' : ''}`}
                    aria-pressed={settings.textMagnifier}
                    onClick={() => updateSetting('textMagnifier', !settings.textMagnifier)}
                  >
                    {t('a11y.textMagnifier')}
                  </button>
                </div>
              </section>

              {/* 3. Color & Contrast Controls */}
              <section aria-labelledby="a11y-color-heading">
                <h3 id="a11y-color-heading" className="a11y-section-title">
                  {t('a11y.sections.colorContrast')}
                </h3>

                <div className="a11y-control-group">
                  <span className="a11y-control-label">{t('a11y.contrastLabel')}</span>
                  <div className="a11y-grid-2">
                    {CONTRAST_MODES.map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={`a11y-option-btn ${settings.contrast === mode ? 'active' : ''}`}
                        aria-pressed={settings.contrast === mode}
                        onClick={() => updateSetting('contrast', mode)}
                      >
                        {t(`a11y.contrast.${mode}`)}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="a11y-control-group">
                  <span className="a11y-control-label">{t('a11y.saturationLabel')}</span>
                  <div className="a11y-grid-3">
                    {SATURATION_MODES.map((sat) => (
                      <button
                        key={sat}
                        type="button"
                        className={`a11y-option-btn ${settings.saturation === sat ? 'active' : ''}`}
                        aria-pressed={settings.saturation === sat}
                        onClick={() => updateSetting('saturation', sat)}
                      >
                        {t(`a11y.saturation.${sat}`)}
                      </button>
                    ))}
                  </div>
                </div>
              </section>

              {/* 4. Visual Highlights & Motion */}
              <section aria-labelledby="a11y-highlights-heading">
                <h3 id="a11y-highlights-heading" className="a11y-section-title">
                  {t('a11y.sections.highlights')}
                </h3>
                <div className="a11y-grid-2">
                  <button
                    type="button"
                    className={`a11y-option-btn ${settings.highlightHeadings ? 'active' : ''}`}
                    aria-pressed={settings.highlightHeadings}
                    onClick={() => updateSetting('highlightHeadings', !settings.highlightHeadings)}
                  >
                    {t('a11y.highlightHeadings')}
                  </button>
                  <button
                    type="button"
                    className={`a11y-option-btn ${settings.highlightLinks ? 'active' : ''}`}
                    aria-pressed={settings.highlightLinks}
                    onClick={() => updateSetting('highlightLinks', !settings.highlightLinks)}
                  >
                    {t('a11y.highlightLinks')}
                  </button>
                </div>
              </section>
            </div>

            <div className="a11y-panel-footer">
              <button
                type="button"
                className="a11y-reset-btn"
                onClick={resetAll}
              >
                {t('a11y.resetAll')}
              </button>
            </div>
          </div>
        </>
      )}

      {magnifier.visible && (
        <div
          className="a11y-magnifier-tooltip"
          style={{ left: `${magnifier.x}px`, top: `${magnifier.y}px` }}
          aria-hidden="true"
        >
          {magnifier.text}
        </div>
      )}
    </>
  );
};

export default AccessibilityWidget;
