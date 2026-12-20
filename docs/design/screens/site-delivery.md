# Screen: Site deliveries (incoming tracking, Delivery decision, Site Outcome)

| | |
|---|---|
| Route | `/jobs` with Site In-charge active ("Deliveries" tab) |
| Who | Site In-charge |
| Tier | Built |
| Spec / decisions | [jobs-tracking §tracking view, §Site delivery](../../specs/jobs-tracking.md) · D27, D46, D89, D104 |

## Purpose
See who is coming, confirm the Hand-over, later record Served or Discarded. Only a confirmed Delivery counts as Meals Served (D46).

## Mobile layout
```
┌──────────────────────────────┐
│ ◉ Deliveries     [Site ▾] 🔔 │
│ ┌──────────────────────────┐ │  incoming Job card
│ │ 🛵 Arjun · 150 Plates     │ │
│ │ ●━━━━●━━━━○ On the way    │ │  timeline
│ │ Arrives ~6 min  [ Map ]  │ │
│ └──────────────────────────┘ │
│ Record outcome (1)           │  reminder section
│ Job #A3 · delivered 9:40 pm  │
│ [ Served ]  [ Discarded ]    │
└──────────────────────────────┘
 Map: full-bleed, own Site pin + incoming Volunteer (delivery
 leg only, D27), ETA pill, sheet peek "Arjun · 6 min · 1.8 km".
 Handed over (full screen):
┌──────────────────────────────┐
│ ←  Confirm Delivery          │
│ [ Hand-over photo          ] │
│ 150 Plates · ✓ Safe  ◔ 2:05  │  large clock
│ Verdict card                 │
├──────────────────────────────┤
│ [ I reject ]  [ I accept ]   │
└──────────────────────────────┘
 Delivered → thank-you card "150 Meals Served" + "Record outcome later".
```

## Desktop
List of incoming Jobs left; map card right; Delivery decision in a modal.

## Components
Job card with timeline, map + ETA pill + bottom sheet, photo, Verdict card, Decision sheet, Outcome buttons (+ Reason sheet for Discarded), reminder card.

## States
| State | Shows |
|---|---|
| None coming | "Nothing on the way" + link to Offers |
| Waiting for Volunteers | "Claimed x of y Plates" |
| Volunteer coming | Map + ETA, "Simulated" tag if simulator |
| Last seen | "Last seen {n} min ago" (dot greyed) |
| Arrival Caution | Amber notice "May arrive after the serve buffer" |
| Handed over | Photo, Plates, Verdict, clock; I accept / I reject |
| Expired | Decision needs "I accept" + Reason |
| Delivered | Thank-you + "Record outcome later" + Served / Discarded |
| Outcome pending | Reminder card at top |
| Outcome recorded | Summary row "Served · 150" or "Discarded · {Reason}" |
| Error / offline | Retry / "Connect to decide" |

## Copy
| EN | HI note |
|---|---|
| Deliveries · Coming to you | "डिलीवरी · आपके पास आ रहा है" |
| Confirm Delivery | "डिलीवरी पक्की करें" |
| Record outcome · Served · Discarded | "नतीजा दर्ज करें · परोसा · फेंका" |
| May arrive after the serve buffer | "परोसने के समय के बाद पहुँच सकता है" |
