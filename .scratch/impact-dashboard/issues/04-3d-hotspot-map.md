# 04: 3D live city map

Status: ready-for-agent
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D27, D93
Blocked by: 02

**What to build:** A tilted 3D MapLibre map of Delhi shows tight hotspots of Meals Served near each area, never exact places and never Volunteer positions.

- [ ] `GET /public/impact/views/live-map` returns area centroids + counts only (criterion 4)
- [ ] MapLibre with the Amazon Location map style; pitched camera; extruded hotspots with ~300 m jitter (config)
- [ ] Falls back to flat 2D without WebGL; no animation with `prefers-reduced-motion` (criterion 11)
- [ ] Component tests; API privacy test

## Comments
