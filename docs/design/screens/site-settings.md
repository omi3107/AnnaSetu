# Screen: Site settings

| | |
|---|---|
| Route | `/site/settings`, `/site/:siteId/settings` |
| Who | Site In-charge (Storage Plates only) · Org Admin (all fields) |
| Tier | Built |
| Spec / decisions | [site-ops §Site settings](../../specs/site-ops.md) · D27, D92, D107 |

## Purpose
Set what the Site can take and when it serves.

## Mobile layout
```
┌──────────────────────────────┐
│ ←  Site settings             │
│ Storage                      │
│ Plates we can store [−] 60 [+]│
│ Meal Services                │  Org Admin edits; In-charge reads
│ Breakfast   7:00–8:00 am  ✎  │
│ Dinner      8:00–10:00 pm ✎  │
│ + Add Meal Service           │
│ Diets       [Veg ✓] [Non-veg]│  filter chips
│ Can reheat  [●──]            │
│ Sensitive Site [●──]         │  helper: "Exact address shown
│                              │   only after a Volunteer accepts"
│ Address  Shahdara, near …  ✎ │  search + pin sheet
├──────────────────────────────┤
│                   [  Save  ] │
└──────────────────────────────┘
```

## Desktop
Untitled UI settings form, sections in cards, Save in the page header.

## Components
Stepper, list rows with edit, time range picker (sheet), filter chips, switches with helper text, address search + map pin sheet, sticky Save.

## States
| State | Shows |
|---|---|
| Site In-charge | Storage Plates editable; others read-only (no edit icons, muted) |
| Org Admin | All editable |
| Invalid | Inline error "Meal Services overlap" / "End must be after start"; Save disabled |
| Saving / saved | Spinner / snackbar "Saved" |
| Error | Retry; edits kept |

## Copy
| EN | HI note |
|---|---|
| Plates we can store | "हम कितनी प्लेट रख सकते हैं" |
| Add Meal Service | "भोजन समय जोड़ें" |
| Sensitive Site · Exact address shown only after a Volunteer accepts | "संवेदनशील साइट · सही पता वॉलंटियर के स्वीकार करने के बाद ही दिखेगा" |
