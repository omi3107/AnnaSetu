# 04: 3D live city map

Status: done
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D27, D93
Blocked by: 02

**What to build:** A tilted 3D MapLibre map of Delhi shows tight hotspots of Meals Served near each area, never exact places and never Volunteer positions.

- [x] `GET /public/impact/views/live-map` returns area centroids + counts only (criterion 4)
- [x] MapLibre with the Amazon Location map style; pitched camera; extruded hotspots with ~300 m jitter (config)
- [x] Falls back to flat 2D without WebGL; no animation with `prefers-reduced-motion` (criterion 11)
- [x] Component tests; API privacy test

## Comments
- Map style comes from `VITE_MAP_STYLE_URL` (Amazon Location style URL set at deploy, like LiveMap); demo tiles until then. Max zoom 13 keeps hotspots area-level.
