# Spec: Food safety

Status: ready-for-agent
Labels: tier:built, food-safety
Decisions: D5, D6, D7, D10, D17, D19, D31, D61, D71, D84, D85
Related docs: `docs/flow.md` §3.2, §5 · `docs/api.md` §4 · `docs/data-model.md` §2.2, §2.4 · `GLOSSARY.md` (Food safety)

## Problem Statement

A Donor at a winter wedding has food left over and wants it eaten, not thrown away. Nobody on the chain (Donor, Site In-charge, Volunteer) knows how long that food stays safe, and nobody has a thermometer. Today they guess. If they guess wrong, people at a night shelter get sick; if they are too careful, good food is wasted. FSSAI rules exist but are spread across two regulations and give no simple "serve by" time for donated food. There is also no record of who decided the food was fine, which matters if something goes wrong.

## Solution

Every Listing gets a **Verdict** (Safe, Caution or Unsafe) with plain-language **Reasons** and a **Safe-until** time, worked out by versioned **Safety Rules** based on FSSAI. The riskiest Dish decides. When information is missing, the rules assume the worst case and say so.

Nothing is ever blocked. The person at each step sees the Verdict and makes a **Decision** ("I accept" or "I reject", with a Reason). Unsafe or Expired food needs an explicit "I accept" with a Reason. Every Decision goes to the Audit Log with the Rules Version, and everyone on the Listing is notified.

A **Spoilage Clock** counts down to Safe-until on every screen that shows the food, and alerts the current holder at 50 % left, 15 min left and when time has passed. At pickup the Volunteer judges the Holding State again; this **Reassessment** can only make Safe-until earlier. Each Listing also gets an **FSSAI Label** that can be shown or printed.

## Tier

| Part | Tier |
|---|---|
| Safety Rules v1 + Verdict, Reasons, Safe-until | Built |
| Preview Verdict on draft, Verdict on confirm | Built |
| Decision + Audit Log (shared by later specs) | Built |
| Spoilage Clock UI + 3 alerts + Expired flag | Built |
| Reassessment at pickup (rules + API hook) | Built (pickup screen itself: `jobs-tracking` spec) |
| FSSAI Label view + print | Built |
| Reheat extends Safe-until, learning from feedback (D9), rules editor UI | Designed |

## Personas

- **Donor** (Rajesh, caterer): sees the Verdict before confirming; fixes details, confirms or withdraws.
- **Site In-charge** (Sunita): sees Verdict + Spoilage Clock on the Offer and at delivery; decides.
- **Volunteer** (Arjun): judges Holding State at pickup; sees the clock while carrying.
- **Org Admin**: notified of Decisions on their Sites.
- **Platform Admin**: notified when Unsafe or Expired food is accepted (D61); reads the Audit Log.

## User Stories

### Verdict and Safe-until
1. As a Donor, I want to see a Verdict while I fill in my Listing, so that I know how safe my food looks before I confirm.
2. As a Donor, I want each Reason in plain Hindi or English, so that I understand why the food got that Verdict.
3. As a Donor, I want a Safe-until time, so that I know how long the food can still be served.
4. As a Donor, I want the riskiest Dish to decide the Verdict, so that one risky Dish isn't hidden by safe ones.
5. As a Donor, I want to see which Dish set the Safe-until, so that I can decide to leave that Dish out.
6. As a Donor, I want to set one Holding State for the whole Listing and change it for a single Dish, so that mixed food (hot dal, chilled kheer) is judged correctly without extra work.
7. As a Donor, I want the AI to suggest each Dish's Food Category and let me change it, so that listing is fast but I stay in control.
8. As a Donor who doesn't know when the food was cooked, I want to say "not sure", so that I can still list it with an honest worst-case Reason.
9. As a Donor, I want to say whether the food was on display at a buffet, so that the Verdict reflects it (D17).
10. As a Donor, I want the Verdict to update when I edit a draft, so that I can see the effect of fixing a detail.
11. As a Donor, I want a Caution Verdict when less than an hour is left, so that I know it must move fast.
12. As a Donor, I want an Unsafe Verdict when a Dish is on the Discard List, so that I know FSSAI says not to donate it.

### Decision
13. As a Donor, I want to confirm an Unsafe or Expired Listing only by tapping "I accept" and giving a Reason, so that I make that choice on purpose.
14. As a Donor, I want to withdraw a draft instead of confirming, so that I'm never forced to list risky food.
15. As a Site In-charge, I want to see the Verdict, Reasons and Spoilage Clock on an Offer, so that I can decide with full information.
16. As a Site In-charge, I want to reject with a Reason picked from a short list (or my own words), so that rejecting is quick and still explained.
17. As any person deciding, I want my Decision recorded with the time, my role and the Rules Version, so that there is a fair record of what I knew.
18. As everyone on a Listing, I want to be notified when someone accepts or rejects, so that nobody is surprised.
19. As a Platform Admin, I want to be notified when Unsafe or Expired food is accepted, so that I can follow up.
20. As a Platform Admin, I want to read every Verdict and Decision for a Listing in order, so that I can trace what happened.

### Spoilage Clock
21. As anyone on a Listing, I want a Spoilage Clock on every screen showing the food, so that I always know the time left.
22. As the current holder, I want an alert at 50 % time left, so that I can hurry.
23. As the current holder, I want an alert at 15 minutes left, so that I can decide to serve or discard.
24. As the current holder, I want an alert when Safe-until has passed, so that I don't serve Expired food without knowing.
25. As anyone on a Listing, I want the clock colour to change as time runs out, so that urgency is clear at a glance.
26. As anyone on a Listing, I want each alert once only, and alerts to stop when the Listing is closed, so that I'm not spammed.
27. As a user with a slow connection, I want the clock to keep counting on my phone even when offline, so that the time shown is still right.

### Reassessment
28. As a Volunteer, I want to say how the food is kept when I pick it up, so that the Safe-until reflects what I actually see.
29. As a Volunteer, I want the Safe-until to only get earlier, never later, so that my judgement can't make food look safer than it is.
30. As everyone on a Listing, I want to be told when Reassessment shortens the Safe-until, so that I can plan.
31. As the current holder, I want clock alerts to move to the new Safe-until, so that alerts stay correct.

### FSSAI Label
32. As a Donor, I want an FSSAI Label generated for my Listing, so that I meet Surplus Food Regs 6(3) without extra work.
33. As a Volunteer or Site In-charge, I want to open and print the label, so that containers can be marked (Sch-I 2(1)).
34. As anyone, I want the label to update after Reassessment, so that the last date of consumption is right.
35. As a reader of the label, I want it in Hindi or English, so that I can read it.

### Rules as data
36. As the team, I want all limits, categories, the Discard List and Reason codes in one versioned rules file, so that changing a number is a data edit, not a code change.
37. As the team, I want every Verdict to store the Rules Version, so that old judgements stay explainable after rules change.

## Implementation Decisions

### Modules
- **Safety domain module** (pure, no AWS). One deep function, `assess`:
  - **In:** Dishes (name, Food Categories, Holding State or null), Listing default Holding State, Cooked Time or unknown, on-display flag, `now`, Safety Rules.
  - **Out:** an Assessment = Verdict, Reasons (code + params, each naming the Dish when relevant), Safe-until, the Dish that set Safe-until, Expired flag, Rules Version, FSSAI Label fields.
  - `reassess(previous Assessment, new Holding State, now, rules)` → new Assessment where Safe-until = earlier of old and new.
- **Decision recorder** (domain + thin adapter): validates a Decision (Reason required for reject; for accept when Unsafe or Expired), builds the Audit Log entry with a snapshot of Verdict, Safe-until and Rules Version, and emits `DecisionMade` (D84). Used by every later spec.
- **Clock alert scheduler** (adapter over EventBridge Scheduler): `schedule(listingId, confirmedAt, safeUntil)` creates up to 3 one-time schedules (50 %, 15 min, passed); `reschedule` deletes and recreates them; skips any already in the past. On "passed" it sets the Expired flag and emits `ClockAlert`. The Notifier checks the Listing is still active before sending.
- **Safety Rules v1 config**: versioned data file holding limits, categories with risk level, Discard List (category + name keywords in English and Hindi), worst-case defaults, Caution threshold, Reason codes.

### Rules v1 (D85)
| Holding State | Low-risk | High-risk |
|---|---|---|
| Hot | 4 h | 4 h |
| Room temperature | 4 h | 2 h |
| Chilled | 12 h | 12 h |

- Food Categories: high-risk = gravy, dal, rice, milk-based sweet, dairy, meat/fish/egg, chutney/raita, cut fruit/salad, other · low-risk = roti/bread, dry snack, dry sweet, packaged.
- Order of checks: Discard List or Expired → Unsafe; else any Caution trigger → Caution; else Safe.
- Caution triggers: high-risk Dish at room temperature · any worst-case assumption · on display · category other/unknown · < 60 min left.
- Worst-case defaults: Cooked Time unknown → listing time (draft `createdAt`, D94) − 2 h · Holding State unknown → Room temperature · category unknown → other.
- Reasons are codes with params, e.g. `HIGH_RISK_ROOM_TEMP {dish}`, `COOKED_TIME_ASSUMED {hours: 2}`, `ON_DISPLAY`, `DISCARD_LIST {dish}`, `EXPIRED`, `LOW_TIME_LEFT {minutes}`, `SET_BY {dish}`. UI text comes from i18n.

### API (extends `docs/api.md` §4)
- `PATCH /listings/{id}` (draft) returns a **preview** Assessment; nothing is logged.
- `POST /listings/{id}/confirm` with the Decision body: stores the Assessment, writes Audit `VERDICT_SET` + the Decision, schedules clock alerts, emits `ListingConfirmed`. `422 ACCEPT_REQUIRED` if Unsafe or Expired without `decision: ACCEPT` + Reason.
- Cooked Time in the future → `400 VALIDATION_FAILED`.
- The pickup endpoint (`jobs-tracking` spec) calls `reassess`; if Safe-until moves earlier: Audit `SAFE_UNTIL_SHORTENED`, reschedule alerts, notify everyone on the Listing, regenerate the label.
- `GET /listings/{id}/label` returns label fields in the caller's language.
- Decision Reasons: preset codes per step (e.g. `TOO_LITTLE_TIME`, `CANNOT_REHEAT`, `LOOKS_SPOILED`, `DIET_MISMATCH`) plus `OTHER` with free text (max 200 chars).

### Schema (already in `docs/data-model.md`)
- Listing: `cookedAtUnknown`, `assessedAt`; Safe-until may only move earlier.
- Dish: own `holdingState` (null = Listing default).
- Audit Log entry: snapshot of Verdict, Safe-until, Rules Version on every entry.

### Interactions
- Spoilage Clock counts on the device from server `safeUntil` (no polling per second); resyncs on each WebSocket update or poll.
- Clock colours: normal > 50 % left · amber ≤ 50 % · red ≤ 15 min · Expired banner after Safe-until. The clock stops at Delivery.
- If a Listing is confirmed with < 15 min left, only the remaining alerts are scheduled. If confirmed already Expired, the Expired flag is set at once and no schedule is created.

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline.

### Verdict card (draft review, Offer, Job, delivery)
| State | Shows |
|---|---|
| Loading | Skeleton while preview runs |
| Safe | Green badge, Safe-until, "Set by {dish}" |
| Caution | Amber badge, Reasons list, Safe-until |
| Unsafe | Red badge, Reasons list (Discard List / Expired first) |
| Expired | Red banner "Time limit passed" above the Verdict |
| Preview failed | "Couldn't check safety" + Retry; confirm disabled until a Verdict exists |
| Shortened | Notice "Safe-until moved earlier at pickup: {old} → {new}" |

### Decision sheet
| State | Shows |
|---|---|
| Safe / Caution | "I accept" · "I reject" (Reason required for reject) |
| Unsafe / Expired | Warning text; "I accept" needs a Reason; "I reject" |
| Submitting | Buttons disabled, spinner |
| Conflict (409) | "Someone already acted" + refresh |
| Error | Message + Retry; nothing lost |
| Offline | "Connect to decide": Decisions need the server, nothing is queued |

### Spoilage Clock
| State | Shows |
|---|---|
| Normal | h:mm left |
| ≤ 50 % | Amber |
| ≤ 15 min | Red + "Serve or discard soon" |
| Expired | "Expired {n} min ago" |
| Stopped | "Delivered at {time}" |
| Stale | Small "last synced {time}" when offline |

### FSSAI Label view
| State | Shows |
|---|---|
| Ready | Food names, source (Donor name + area), date of preparation (or "Not known, assumed {time}"), last date of consumption (Safe-until), Diet per Dish, allergens, Listing ref |
| Updated | "Updated after pickup" note |
| Print | Print-friendly layout (A6/receipt width) |
| Error | Retry |

## Acceptance Criteria

1. **Given** a Listing with dal (Hot) cooked at 18:00, **when** assessed at 19:00, **then** Verdict is Safe and Safe-until is 22:00.
2. **Given** dal at Room temperature cooked at 18:00, **then** Verdict is Caution with `HIGH_RISK_ROOM_TEMP {dal}` and Safe-until 20:00.
3. **Given** roti at Room temperature and dal Hot, both cooked at 18:00, **then** Safe-until is 22:00 and Verdict Safe.
4. **Given** a Dish in the cut fruit/salad category, **then** Verdict is Unsafe with `DISCARD_LIST`.
5. **Given** a Dish named "scrambled egg" (or its Hindi form), **then** Verdict is Unsafe.
6. **Given** Cooked Time "not sure" at listing time 21:00 with dal Hot, **then** Safe-until is 23:00, Verdict at least Caution, Reason `COOKED_TIME_ASSUMED`.
7. **Given** no Holding State, **then** Room temperature is used with a Reason.
8. **Given** on-display = true, **then** Verdict is at least Caution with `ON_DISPLAY`.
9. **Given** < 60 min left at assessment, **then** Verdict is at least Caution.
10. **Given** Safe-until already passed, **then** Verdict is Unsafe, Expired flag true.
11. **Given** an Unsafe draft, **when** the Donor confirms without `decision: ACCEPT` + Reason, **then** `422 ACCEPT_REQUIRED` and nothing changes.
12. **Given** an Unsafe draft confirmed with accept + Reason, **then** the Listing is Open, the Audit Log has `VERDICT_SET` and the Decision with Rules Version, and the Platform Admin is notified.
13. **Given** a draft edit, **then** a preview Verdict is returned and no Audit entry is written.
14. **Given** a confirmed Listing, **then** 3 clock alerts are scheduled; each fires once to the current holder and everyone on the Listing; none fires after the Listing is Closed or Withdrawn.
15. **Given** Reassessment to Room temperature with a high-risk Dish, **then** Safe-until moves earlier, alerts are rescheduled, everyone is notified, and the label shows the new date.
16. **Given** Reassessment that would give a later Safe-until, **then** Safe-until is unchanged.
17. **Given** any reject Decision without a Reason, **then** `400 REASON_REQUIRED` (api.md error codes, D94).
18. Every Verdict and Decision stores the Rules Version; changing the rules file changes new Assessments only.
19. All Reasons and labels render in Hindi and English.

## Testing Decisions

- Good tests check behaviour through the seam, not internals: given inputs, assert Verdict, Reasons, Safe-until.
- **Seam 1 — domain `assess` / `reassess` (TDD, pytest):** table-driven cases for every row of the rules table, each Caution trigger, each worst-case default, the Discard List, Expired, multi-category Dishes, per-Dish Holding State override, "only earlier" Reassessment, boundary times (exactly 60 min, exactly Safe-until). Uses a fixed `now` and a test copy of the rules file.
- **Seam 2 — API integration (pytest, local DynamoDB / moto, fake Scheduler and event bus):** preview vs confirm, `422 ACCEPT_REQUIRED`, Audit entries with snapshot, `DecisionMade` and `ListingConfirmed` emitted, 3 schedules created / rescheduled / skipped when past, Notifier skips closed Listings.
- **Decision recorder:** unit tests for Reason rules (reject, accept on Unsafe/Expired).
- **Frontend:** component tests for Verdict card, Decision sheet and Spoilage Clock states (fake timers for colour changes), plus label render in both languages.
- Prior art: none yet (first spec); these tests set the pattern for later domain modules.

## Out of Scope

- The voice listing form itself (`speak-to-list` spec); this spec only defines the safety fields it must collect.
- Pickup checklist and delivery screens (`jobs-tracking` spec); they call `reassess` and the Decision recorder.
- Matching's "may arrive after Safe-until" Caution on Offers (`matching-offers` spec).
- Reheating extending Safe-until, measured °C, learning from feedback (D9), complaints (D38), a rules editor UI — Designed.
- "Never mix leftover with fresh food" question — not asked in v1.
- Legal sign-off of the numbers (D18, D19).

## Further Notes

- **Risks:** buffet food (D17) and rice-as-high-risk are our choices, not FSSAI text. Category recorded instead of °C (D31). All go to the production legal check (D18).
- **Assumption:** AI-suggested Food Categories will be right often enough that Donors rarely change them; the confirm form must make changing one a single tap.
- **Suggested ticket slices** (for `to-tickets`): Safety Rules v1 file + `assess` · `reassess` · Decision recorder + Audit · preview/confirm API · clock alert scheduler + Expired flag · Verdict card + Decision sheet UI · Spoilage Clock UI · FSSAI Label view.
