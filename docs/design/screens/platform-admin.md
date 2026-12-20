# Screen: Platform Admin

| | |
|---|---|
| Route | `/admin` (+ safety metrics in [My impact](my-impact.md)) |
| Who | Platform Admin (AnnaSetu staff) |
| Tier | Stubbed (D98: status lists + change; verification AI = Designed) |
| Spec / decisions | [accounts-roles §Platform Admin](../../specs/accounts-roles.md) · D13, D14, D51, D98 |

## Purpose
Keep the network trustworthy: see Organizations and Donors by status, suspend or verify with a Reason.

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Admin     [Platform ▾]  🔔 │
│ [ Organizations | Donors ]   │  tabs
│ [All][Verified][Pending][Susp.]│ filter chips
│ [ 🔍 Search                ] │
│ Helping Hands   ✓ Verified › │  list items with status badge
│ Asha Trust      ⏳ Pending  › │
│ Sharma Caterers ● Active    › │
└──────────────────────────────┘
 Detail: name, licence numbers (format result ✓/✕), facilities,
 history list, [Change status] → sheet:
│ Change status                │
│ (●) Verified ( ) Suspended   │
│ Reason (needed to suspend)   │
│ [                         ]  │
│ [ Cancel ]  [ Save ]         │
```

## Desktop (primary for this role)
Untitled UI table: Name, Type, Status badge, Licence check, Updated; row click → right slide-out detail; status change in a modal.

## Components
Tabs, filter chips, search field, list/table, status badges (not Verdict colours: Verified = primary, Pending = neutral, Suspended = error with icon), detail sheet, Decision-style sheet.

## States
| State | Shows |
|---|---|
| Loading | Row skeletons |
| Lists | By status, search |
| No results | "No matches" + clear filters |
| Detail | Licence numbers (format result), facilities, history |
| Change status | Verified / Suspended + Reason (required to suspend, ≤ 500 chars) |
| Saving / error | Spinner / message + Retry |

## Copy
| EN | HI note |
|---|---|
| Organizations · Donors · Verified · Pending · Suspended | "संगठन · डोनर · सत्यापित · लंबित · निलंबित" |
| Change status · Reason (needed to suspend) | "स्थिति बदलें · कारण (निलंबित करने के लिए ज़रूरी)" |
