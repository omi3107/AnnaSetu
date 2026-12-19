# 03: Hunger gap, funnel and festive calendar views

Status: done
Labels: tier:built, impact-dashboard
Spec: `docs/specs/impact-dashboard.md`
Decisions: D53, D57, D92
Blocked by: 02; jobs-tracking 09

**What to build:** The public dashboard shows where food is still short (hunger gap per area and Meal Service), what happened to listed food (listed → delivered → served, incl. not recorded), and a festive/winter calendar.

- [x] `GET /public/impact/views/{hunger-gap|funnel|festive-calendar}`
- [x] Charts use a colour-blind-safe palette and have text alternatives
- [x] Funnel shows "not recorded" separately (criterion 3)
- [x] Component tests for each view and its empty / loading / error states

## Comments
- Hunger gap uses Headcount records of the period (no Headcount → capacity × 0.7, D87); days without a record are not shown (D108). Festive calendar always shows the current winter.
