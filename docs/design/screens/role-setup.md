# Screen: Role setup (first-time role, Volunteer setup)

| | |
|---|---|
| Route | `/roles/:role/:scopeId/setup` |
| Who | Invited Volunteer (Arjun), Site In-charge, Org Admin on first switch |
| Tier | Built (training = one screen + flag, Stubbed D20) |
| Spec / decisions | [accounts-roles §Volunteer setup, Role switcher](../../specs/accounts-roles.md) · D20, D24, D25, D91 |

## Purpose
Finish an invited role in one or two screens, then land on that role's home.

## Mobile layout (Volunteer)
```
┌──────────────────────────────┐
│ ←  Join as Volunteer         │
│    Helping Hands · Shahdara  │  scope name, body-md muted
│ Your vehicle                 │
│ [🛵 Scooter] [🚗 Car]         │  segmented button
│ Plates you usually carry     │
│     [ − ]   40   [ + ]       │  stepper, prefilled by vehicle
├──────────────────────────────┤
│                [ Continue ]  │
└──────────────────────────────┘
 Training step:
│ Before your first Job        │
│ ✓ Wash hands, wear a mask    │  5–6 rule rows with icons
│ ✓ Keep veg and non-veg apart │
│ ✓ Hot food stays covered     │
│ ...                          │
│ [x] I've read this           │
│ [      Done      ]           │
 Done: Availability switch card "Ready for Jobs? Turn on".
```
Other roles: confirmation card (role + scope) + "Start" (no form).

## Desktop
Centred card (max 560), same steps.

## Components
Segmented button, stepper, rule list with icons, checkbox, switch card, filled button.

## States
| State | Shows |
|---|---|
| Details | Vehicle + usual Plates |
| Training | Rules + "I've read this" (Done disabled until ticked) |
| Done | Availability toggle |
| Switching | Brief full-screen loader with role name |
| Error | Banner + Retry |

## Copy
| EN | HI note |
|---|---|
| Join as Volunteer | "वॉलंटियर के रूप में जुड़ें" |
| Your vehicle · Plates you usually carry | "आपकी गाड़ी · आप आमतौर पर कितनी प्लेट ले जाते हैं" |
| Before your first Job · I've read this | "पहले काम से पहले · मैंने पढ़ लिया है" |
