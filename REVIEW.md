# Review: Accessibility Widget (7139867..d5c7e24)

**Branch:** feat/accessibility
**Reviewer:** Senior Lazy Dev (Ponytail Mode)
**Date:** 2026-12-02
**Spec:** docs/superpowers/specs/2026-12-02-accessibility-widget-design.md
**Plan:** docs/superpowers/plans/2026-12-02-accessibility-widget.md

---

## Summary

The implementation follows the plan's structure closely but has **critical functional bugs** that break core features. The widget renders and the UI is keyboard-navigable, but several controls are non-functional due to missing CSS rules, and two planned failure modes from the Review Focus section fail.

**Verdict:** BLOCKER — must fix before merge.

---

## Findings

### Critical (Must Fix)

#### 1. Line-height and text-spacing sliders do nothing
**Location:** `frontend/src/index.css` (missing rules)
**Evidence:** The context sets `data-a11y-line-height` and `data-a11y-text-spacing` attributes on `<html>`, but there are NO CSS rules matching these attributes. The spec explicitly listed these rules (lines 128-129), but they were omitted from the implementation.
**Consequence:** Two of the three typography sliders (line height, text spacing) are decorative — they change state and persist to localStorage, but have zero visual effect. Users adjusting these settings get no feedback.
**Recommendation:** Add the missing CSS rules:
```css
[data-a11y-line-height="1.4"] { line-height: 1.4; }
[data-a11y-line-height="1.5"] { line-height: 1.5; }
/* ... etc through 2.0 ... */
[data-a11y-line-height="2.0"] { line-height: 2.0; }

[data-a11y-text-spacing="1.0"] { letter-spacing: normal; word-spacing: normal; }
[data-a11y-text-spacing="1.1"] { letter-spacing: 0.01em; word-spacing: 0.1em; }
/* ... etc through 1.5 ... */
[data-a11y-text-spacing="1.5"] { letter-spacing: 0.05em; word-spacing: 0.5em; }
```

#### 2. Invert + saturation filters cannot combine
**Location:** `frontend/src/index.css` lines 1933-1970
**Evidence:** Both `[data-a11y-contrast="invert"]` and `[data-a11y-saturation="..."]` set `filter` on `<html>`. When both are active, the later rule wins due to equal specificity. User cannot have inverted grayscale, inverted low-saturation, etc.
**Consequence:** Two independent user controls silently override each other. If a user sets invert then grayscale, the invert disappears.
**Recommendation:** Combine filters dynamically. Either:
- Use a single `filter` rule on `<html>` that combines both: `[data-a11y-contrast="invert"][data-a11y-saturation="grayscale"] { filter: invert(1) saturate(0); }` (and all combinations), OR
- Generate the filter value in JS and set it as an inline style on `<html>`.

#### 3. Invert filter makes widget unreadable
**Location:** `frontend/src/styles/AccessibilityWidget.css` lines 217-220
**Evidence:** The comment says "Ensure widget remains readable with filters" and uses `filter: none !important`. But `filter` is not inherited — when `filter: invert(1)` is applied to `<html>`, the browser renders the entire `<html>` element (including all descendants) and then inverts the result. The widget, as a descendant of `<html>`, is inverted along with everything else. `filter: none !important` on the widget does nothing.
**Consequence:** When user enables invert contrast mode, the widget itself becomes inverted (and potentially unreadable depending on the color scheme). This is **failure mode #2** from the plan's Review Focus.
**Recommendation:** Double-invert the widget to cancel the parent's invert:
```css
[data-a11y-contrast="invert"] .accessibility-drawer,
[data-a11y-contrast="invert"] .accessibility-button {
  filter: invert(1) !important;
}
```
Or render the widget in a portal outside `<html>` (not possible for HTML elements).

#### 4. Magnifier lens does not magnify
**Location:** `frontend/src/components/AccessibilityWidget.jsx` lines 149-155, `frontend/src/styles/AccessibilityWidget.css` lines 226-236
**Evidence:** The magnifier is a `div` with `transform: scale(1.5)` and `backdrop-filter: blur(0.5px)`. The `transform` scales the circle itself, not the content underneath. `backdrop-filter: blur()` blurs but does not magnify. There is no CSS mechanism to magnify content behind an element.
**Consequence:** The magnifier toggle produces a blurred circle that follows the cursor. It does not magnify text. This is a significant functional gap — the feature is non-functional.
**Recommendation:** Either:
- Remove the magnifier feature and the toggle from the UI (honest omission), OR
- Implement using a canvas overlay or a different technique (e.g., `clip-path` with scaled background image, or a JS-based approach that clones and scales DOM content).

---

### Important (Should Fix)

#### 5. Focus trap fires on non-Tab keys
**Location:** `frontend/src/components/AccessibilityWidget.jsx` lines 41-53
**Evidence:** The `handleTabKey` function checks `e.shiftKey` and `document.activeElement` but does NOT check `e.key === 'Tab'`. It fires on every keydown inside the drawer.
**Consequence:** Pressing Shift+Arrow on the first focusable element, or any non-Shift key on the last focusable element, calls `e.preventDefault()` and moves focus. This breaks arrow-key navigation inside sliders and text input.
**Recommendation:** Add `if (e.key !== 'Tab') return` at the top of the function.

#### 6. Highlight-buttons CSS affects the widget's own buttons
**Location:** `frontend/src/index.css` lines 1988-1991
**Evidence:** `[data-a11y-highlight-buttons="true"] button` matches ALL `<button>` descendants of `<html>`, including the widget's toggle button, close button, preset buttons, contrast/saturation buttons, and reset button.
**Consequence:** When highlight-buttons is enabled, the accessibility widget's own buttons get double-outlined (3px outline + 2px border), creating visual clutter inside the widget. Ironic for an accessibility feature.
**Recommendation:** Exclude the widget from its own highlight rules:
```css
[data-a11y-highlight-buttons="true"] button:not(.accessibility-button):not(.close-button):not(.preset-button):not(.reset-button) {
  outline: 3px solid currentColor;
  border: 2px solid currentColor;
}
```
Or add a class like `.a11y-widget-control` to widget buttons and exclude it.

#### 7. Highlight-headings CSS affects the drawer's section headings
**Location:** `frontend/src/index.css` lines 1972-1981
**Evidence:** `[data-a11y-highlight-headings="true"] h1, ... h6` matches h2 and h3 inside the drawer.
**Consequence:** When highlight-headings is enabled, the drawer's own section headings ("Tipografi", "Kontrast & Renk", etc.) get highlighted, adding visual noise inside the widget.
**Recommendation:** Exclude the widget's headings: `[data-a11y-highlight-headings="true"] h1:not(.accessibility-drawer *), ...`

#### 8. No automated tests
**Location:** N/A
**Evidence:** No test files exist for this feature. The plan's Task 8 is manual testing only.
**Consequence:** Regressions won't be caught. The critical bugs above (missing CSS rules, filter stacking, focus trap) would have been caught by basic integration tests.
**Recommendation:** Add at least:
- Unit test for `AccessibilityContext` (state management, localStorage fallback, preset application)
- Integration test for the widget (renders, opens/closes, applies settings)

---

### Minor (Nice to Fix)

#### 9. Mobile drawer is not truly full-screen
**Location:** `frontend/src/styles/AccessibilityWidget.css` lines 209-215
**Evidence:** The mobile breakpoint uses `width: 100vw; max-width: 360px`. On a 375px screen, the drawer is 360px wide, leaving a 15px gap on the left.
**Consequence:** The drawer is not a true full-screen modal on mobile. Minor visual issue.
**Recommendation:** On mobile, use `width: 100vw` without max-width, or `width: 100%`.

#### 10. textScale="100" has no CSS rule
**Location:** `frontend/src/index.css` lines 1921-1926
**Evidence:** CSS rules exist for text-scale 110-150, but not 100 (the default).
**Consequence:** The attribute `data-a11y-text-scale="100"` is set on `<html>` but does nothing. Minor inconsistency.
**Recommendation:** Add `[data-a11y-text-scale="100"] { font-size: 100%; }` or stop setting the attribute when value is 100.

#### 11. applyPreset(null) is dead code
**Location:** `frontend/src/contexts/AccessibilityContext.jsx` lines 45-47
**Evidence:** The `applyPreset` function handles `presetName === null`, but the UI never calls it with null.
**Consequence:** Dead code. No functional impact.
**Recommendation:** Remove the null check, or add a UI control to clear the preset.

---

### Nit (Optional)

#### 12. Magnifier name is misleading
**Location:** `frontend/src/styles/AccessibilityWidget.css` line 226
**Evidence:** The `.magnifier-lens` class name suggests magnification, but it only blurs.
**Consequence:** Misleading to future maintainers.
**Recommendation:** If keeping the feature, rename to `.cursor-lens` or similar.

#### 13. Missing `aria-label` on sliders
**Location:** `frontend/src/components/AccessibilityWidget.jsx` lines 76-95
**Evidence:** The range inputs have labels but no explicit `aria-label` or `aria-labelledby`.
**Consequence:** Screen readers may not announce the slider's purpose clearly.
**Recommendation:** Add `aria-label="Yazı boyutu"` (and similar) to each range input.

#### 14. Contrast mode buttons lack `aria-pressed`
**Location:** `frontend/src/components/AccessibilityWidget.jsx` lines 105-118
**Evidence:** The contrast mode buttons use `className={... ? 'active' : ''}` but don't set `aria-pressed` or `role="radio"`.
**Consequence:** Screen readers don't announce which mode is active.
**Recommendation:** Add `aria-pressed={state.contrastMode === mode}` or use `role="radio"` with `aria-checked`.

---

## Plan Review Focus Checklist

| Failure Mode | Status | Notes |
|--------------|--------|-------|
| 1. localStorage unavailable | PASS | Try-catch on read/write, falls back to DEFAULT_STATE |
| 2. Contrast inversion + widget readability | FAIL | `filter: none !important` doesn't protect widget from parent's invert |
| 3. Preset + manual override | PASS | `updateState` clears `activePreset` on every manual change |
| 4. Mobile drawer layout | PARTIAL | Drawer is 360px max on 375px screen, not full-width |
| 5. Focus trap | PARTIAL | Focus trap works for Tab, but fires on non-Tab keys too (Important #5) |

---

## What I Did Not Check

- Browser compatibility (Safari, Firefox) — not tested
- Screen reader compatibility (VoiceOver, NVDA) — not tested
- Performance impact of setting 10 data attributes on every state change — likely negligible but not measured
- Whether the Lexend font loads correctly — assumed working
- Interaction with existing theme system (light/dark) — not tested
- Whether the magnifier lens has any use case if it doesn't magnify — feature is broken

---

## Risk

The user must know: **four critical bugs break core functionality**. The line-height and text-spacing sliders do nothing, the invert+saturation filters conflict, the widget becomes unreadable with invert, and the magnifier is non-functional. These are not edge cases — they are primary features. The PR should not merge until these are fixed.
