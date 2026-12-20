# 0006 · Carbon data-vis rules for mobile charts

Status: Accepted · 2026-12-20 · Revises D56 ("Carbon dropped"; mobile charts in Material 3 style). See D112.

## Context
D56 chose two design systems: Material 3 on mobile and Untitled UI on desktop, for both components and charts, and dropped Carbon. Material 3 has no chart guidance of its own, so mobile charts were "a chart library styled with M3 colours". For the redesign (phone-first demo video), the user asked for Carbon Design System on mobile for diagrams and charts (impact dashboard, funnel, hunger gap), with Untitled UI on desktop.

## Decision
- Mobile (< 1024 px) charts and diagrams follow **Carbon's data-visualization guidelines**: palette (categorical + sequential), chart anatomy, axes, legends, tooltips, accessibility. Applied to our existing hand-made SVG charts (`features/impact-dashboard/charts.tsx`).
- Desktop charts follow Untitled UI chart style. Same data, order and text alternatives on both.
- Carbon is used **only for charts**, not for UI components on mobile (those stay Material 3).
- No new package now. `@carbon/charts-react` is optional later; its licence and bundle size are checked and the user is asked before any install.
- Chart palettes stay separate from brand and Verdict colours (Verdict green/amber/red never used as series colours).

## Consequences
- Three design systems in the app (M3, Untitled UI, Carbon charts), held together by the shared tokens in `frontend/src/design/`. Small visual mismatch risk on mobile where Carbon charts sit inside M3 cards; mitigated by using our type and card shell around the chart.
- Chart tests (text tables, labels) stay valid; only styling changes.
