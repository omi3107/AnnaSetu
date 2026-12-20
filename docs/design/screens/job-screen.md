# Screen: Job screen (map + bottom sheet)

| | |
|---|---|
| Route | `/jobs` with an active Job (Job view) |
| Who | Volunteer |
| Tier | Built (second Job moved by the simulator in the demo, D39) |
| Spec / decisions | [jobs-tracking §Job screen](../../specs/jobs-tracking.md) · [food-safety](../../specs/food-safety.md) · D27, D31, D74, D79, D89, D103, D104 |

## Purpose
Zomato-rider-style: full map, ETA pill, a bottom sheet that always shows **what to do next**. Hero beat of the demo (kheer Split Proof).

## Mobile layout
```
┌──────────────────────────────┐
│ ←                 [ ⌖ ]      │  floating back + recenter
│      ╭── 6 min ──╮           │  ETA pill
│   map full-bleed             │
│   ● you  ─ ─ route ─ ─ 📍    │  own dot (pulse), pickup pin
│                              │
│                              │
├──────── ─── ─────────────────┤  sheet (peek 30 % / half / full)
│ Going to pickup              │  title-lg = current step
│ Shagun Banquet, Laxmi Nagar  │  exact address (after Claim)
│ 40 Plates · ✓ Safe · ◔ 2:40  │
│ ●━━○━━○━━○━━○                │  Assigned · Pickup · Site ·
│                              │  Hand-over · Delivered
│ [Navigate] [Tracking on ●]   │  quick actions
├──────────────────────────────┤
│ [       Start trip         ] │  sticky primary for this step
└──────────────────────────────┘
 At pickup (sheet full): Pickup Checklist
│ Pickup Checklist             │
│ Looks fine        [Yes][No]  │  5 Yes/No rows, 48 px segmented
│ Smells fine       [Yes][No]  │
│ Packed & covered  [Yes][No]  │
│ Still hot         [Yes][No]  │
│ Veg/non-veg apart [Yes][No]  │
│ Holding State  [Hot][Warm][Cold]
│ Plates taken   [−] 40 [+]    │
│ [ I reject ]   [ I accept ]  │
 Split duty card (kheer):
│ Divide kheer: take 75 %,     │
│ leave 25 % covered + labelled│
│ [ 📷 Take Split Proof ]      │
│ Can't take photo             │
 Arrived at Site: [ 📷 Hand over ] → "Waiting for Site to confirm"
 Delivered: thank-you card "40 Meals Served. Thank you, Arjun!"
```
Bottom nav hidden during an active Job.

## Desktop
Map left (fills), right panel 400 px with the same sheet content. (Volunteers rarely use desktop.)

## Components
MapLibre full-bleed, ETA pill, recenter FAB, own-position dot (pulse; static with reduced motion), draggable bottom sheet (3 snap points; handle is also a button), step timeline, segmented Yes/No, chips, stepper, camera button, [Verdict card + Decision sheet](safety-components.md), sticky CTA, dialog (Drop out).

## States
| State | Shows |
|---|---|
| Assigned | Pickup + Site address (exact), Plates, clock, Navigate, Start trip, Drop out (⋮) |
| On the way to pickup | Map with own position, "Tracking on", Expected Arrival |
| At pickup | Checklist (5 Yes/No, Holding State, Plates); split instructions if split duty |
| Split duty | Divide card + camera; "Can't take photo" (asks for a Reason) |
| Checklist "No" | Verdict card turns Caution with Reasons; Decision sheet |
| Rejected at pickup | Summary card; Job ends |
| On the way to Site | Map, Expected Arrival, clock |
| Arrived | "Hand over" + camera |
| Handed over | "Waiting for Site to confirm" (spinner-free, timeline step current) |
| Delivered | Thank-you + Meals Served by this Job |
| Tracking paused | Amber banner "Tracking paused — keep the app open" |
| GPS denied | Banner "Location is off. Turn it on so the Site can see you." |
| Error | Retry; nothing lost (photos kept) |

## Copy
| EN | HI note |
|---|---|
| Going to pickup · Going to {Site} | "पिकअप पर जा रहे हैं · {Site} जा रहे हैं" |
| Start trip · Navigate · Tracking on | "यात्रा शुरू करें · रास्ता देखें · ट्रैकिंग चालू" |
| Pickup Checklist · Looks fine · Smells fine | "पिकअप जाँच · ठीक दिखता है · ठीक महकता है" |
| Divide {Dish}: take {x} %, leave {y} % covered and labelled | "{Dish} बाँटें: {x}% लें, {y}% ढककर और लेबल लगाकर छोड़ें" |
| Hand over · Waiting for Site to confirm | "सौंपें · साइट की पुष्टि का इंतज़ार" |
| {n} Meals Served. Thank you! | "{n} भोजन परोसे गए। धन्यवाद!" |
