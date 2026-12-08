---
trigger: always_on
---
# Mobile-First PWA UI Design System (Fringe Radar 2027)

Whenever creating or modifying `index.html`, CSS, or any frontend UI component in this workspace, strictly enforce these standards:

1. **Mobile-First & One-Handed Ergonomics:**
   - Design primarily for `390x844` (standard mobile portrait) and scale gracefully up to desktop.
   - Enforce a strict minimum touch target of `48px x 48px` (with at least `8px` spacing between adjacent interactive buttons/pills) for all buttons, tabs, and inputs.
   - Place primary navigation and frequent actions within thumb reach (bottom navigation bar or slide-up bottom sheets rather than top-corner menus or full-page forms).
   - Respect device safe areas using `env(safe-area-inset-top)` and `env(safe-area-inset-bottom)` so content never collides with Android status bars or gesture handles.

2. **Visual Hierarchy, Color & Contrast:**
   - Maintain a high-contrast dark slate/charcoal palette (`#09090b` background, `#18181b` elevated cards, `#27272a` borders) with festival crimson (`#e11d48`) for primary actions and amber (`#f59e0b`) for release highlights.
   - Ensure all body text meets WCAG AA contrast (`>= 4.5:1`) and never set base body font size below `16px` on inputs (to prevent mobile browsers from auto-zooming on focus).
   - Use consistent, color-coded hub pills for Edinburgh venues (Pleasance, Monkey Barrel, Underbelly, Assembly, Summerhall, Traverse).

3. **PWA Resilience & Verification:**
   - Never introduce horizontal page overflow (`overflow-x: hidden` on root; use explicit horizontal scroll containers with `-webkit-overflow-scrolling: touch` for date strips or quick-launch bars).
   - Keep `sw.js` cache versioning updated whenever `index.html` changes so installed Android PWAs pull fresh UI updates cleanly.
   - Before finishing any UI edit, inspect the rendered layout at a `390x844` mobile viewport in the browser tool to verify zero text truncation, overlapping cards, or clipped buttons.
