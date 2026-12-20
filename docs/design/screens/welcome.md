# Screen: Welcome (no role yet)

| | |
|---|---|
| Route | `/welcome` |
| Who | New account with no role |
| Tier | Built (Register Organization = Designed, "coming soon") |
| Spec / decisions | [accounts-roles §No role yet](../../specs/accounts-roles.md) · D11, D12, D91 |

## Purpose
Pick how to start. Plain surface (no snow: it is a task screen).

## Mobile layout
```
┌──────────────────────────────┐
│ AnnaSetu                     │
│ How will you use AnnaSetu?   │  headline
│ ┌──────────────────────────┐ │
│ │ 🍲 Become a Donor      › │ │  primary choice card (tinted)
│ │ List leftover food       │ │
│ └──────────────────────────┘ │
│ ┌──────────────────────────┐ │
│ │ 🏠 Register an Organization│ │  disabled look + "Coming soon"
│ └──────────────────────────┘ │
│ I was invited                │  section
│ • Site In-charge · Shahdara 1│  → finish setup ›
│   (or "No invitations yet")  │
└──────────────────────────────┘
```
No bottom nav until a role exists.

## Desktop
Centred card (max 560) with the three choices stacked.

## Components
Choice cards (M3 outlined card with leading icon, trailing chevron), list items, "Coming soon" assist chip.

## States
| State | Shows |
|---|---|
| Choose | As above |
| Invited roles | Each invite as a list item → role setup |
| No invites | Muted "No invitations yet" |
| Loading | Card skeletons |

## Copy
| EN | HI note |
|---|---|
| How will you use AnnaSetu? | "आप अन्नसेतु का इस्तेमाल कैसे करेंगे?" |
| Become a Donor · List leftover food | "डोनर बनें · बचा खाना लिस्ट करें" |
| Register an Organization · Coming soon | "संगठन रजिस्टर करें · जल्द आ रहा है" |
| I was invited | "मुझे बुलाया गया है" |
