# Screen: FSSAI Label

| | |
|---|---|
| Route | from Listing detail / success screen (label view; data `GET /listings/{id}/label`) |
| Who | Donor (prints/shows), Volunteer and Site In-charge (read) |
| Tier | Built |
| Spec / decisions | [food-safety §FSSAI Label](../../specs/food-safety.md) · D7, D19 |

## Purpose
The legal label for surplus food, readable on a phone and printable at receipt width.

## Mobile layout
```
┌──────────────────────────────┐
│ ←  FSSAI Label      [Print]  │
│ ┌──────────────────────────┐ │  white "paper" card, outline,
│ │ SURPLUS FOOD             │ │  monospace-free, high contrast
│ │ Food: Dal makhani (Veg), │ │
│ │ Jeera rice (Veg), …      │ │
│ │ Source: Sharma Caterers, │ │
│ │ Laxmi Nagar              │ │
│ │ Prepared: 20 Dec, 8:30 pm│ │
│ │ Use by: 21 Dec, 1:30 am  │ │  = Safe-until, bold
│ │ Allergens: milk, nuts    │ │
│ │ Ref: L-7F3K              │ │
│ └──────────────────────────┘ │
│ Updated after pickup         │  note when Reassessed
└──────────────────────────────┘
```

## Desktop
Label card centred (A6 proportions) + Print button.

## Components
Paper card, print button (opens print stylesheet: A6 / 80 mm receipt), info note.

## States
| State | Shows |
|---|---|
| Loading | Card skeleton |
| Ready | Fields; unknown prep time = "Not known, assumed {time}" |
| Updated | "Updated after pickup" note |
| Print | Print-only layout, no app chrome |
| Error | Retry |

## Copy
Label fields stay in English + Hindi side by side in Hindi mode (inspectors read either): "Food / खाना", "Use by / इस समय तक उपयोग करें", "Allergens / एलर्जी वाले तत्व".
