# Screen: Donor sign-up (steps)

| | |
|---|---|
| Route | `/welcome/donor` |
| Who | Donor (Rajesh) |
| Tier | Built (licence = format check only, Stubbed D15) |
| Spec / decisions | [accounts-roles §Donor sign-up](../../specs/accounts-roles.md) · D45, D15, D70, D97, D18 |

## Purpose
Four short steps to listing food: Donor Type → Business → Address → Terms.

## Mobile layout
```
┌──────────────────────────────┐
│ ←  Become a Donor     2 of 4 │  linear progress under bar
│ ━━━━━━━━━━━━━━━━░░░░░░░░░░░░ │
│ Your business                │  title-lg
│ Business name                │
│ [ Sharma Caterers          ] │
│ FSSAI licence                │
│ ( ) I have my own number     │  radio cards
│     [ 2xxxxxxxxxxxxx ]       │  14 digits, numeric
│ ( ) I use a Licensed Caterer │
│                              │
├──────────────────────────────┤
│ Back              [  Next  ] │  sticky CTA bar
└──────────────────────────────┘
 Step 1: Donor Type = list of choice chips/cards from config.
 Step 3: Address = search field + map pin (MapLibre, 240 px) +
         "Use my location".
 Step 4: Terms = short scrollable text + checkbox "I agree".
 Done:   check illustration, "You can list food now", [List food].
```

## Desktop
Untitled UI progress steps on the left (vertical), form on the right in a card.

## Components
Linear progress, radio cards, outlined text fields, address search with suggestion list, map with draggable pin, checkbox, sticky CTA bar.

## States
| State | Shows |
|---|---|
| Donor Type | Cards from config list |
| Business | Name + licence choice; "I use a Licensed Caterer" forced for Function Organizer (radio locked + note why), offered to Religious Place |
| Licence invalid | Inline error "14 digits, starts with 1 or 2" |
| Address | Search + pin + "Use my location" |
| Location denied | Note "Location is off. Search your address instead."; search only |
| Search limit hit (D110) | "No suggestions now. Type the full address." |
| Terms | Short terms + "I agree" |
| Saving | Next shows spinner |
| Done | Success + "List food" |
| Error | Banner + Retry; entered data kept |

## Copy
| EN | HI note |
|---|---|
| Become a Donor · {n} of 4 | "डोनर बनें · 4 में से {n}" |
| Your business · Business name | "आपका व्यवसाय · व्यवसाय का नाम" |
| I have my own number · I use a Licensed Caterer | "मेरा अपना नंबर है · मेरे साथ लाइसेंस वाला कैटरर है" (gender-neutral) |
| You can list food now | "अब आप खाना लिस्ट कर सकते हैं" |
