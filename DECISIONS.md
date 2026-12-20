# AnnaSetu — Decisions Log

Every decision per feature. Final system architecture is decided at the end, from this log.
Status: **Decided** = agreed · **Provisional** = agreed, needs verification · **Open** = not decided.
Tier (D58): **Built** = works in demo · **Stubbed** = real interface, simplified inside · **Designed** = docs + tickets only · **n/a** = not a feature (policy, process, exclusion). Mixed decisions name the tier per part.

---

## Product

### D1 · Project choice — Decided · Tier: n/a
AnnaSetu (working name was FeastShare, see D69): rescue surplus food from wedding/festive-season functions and deliver it to shelters/NGOs. Winter hook: wedding season, Christmas/New Year, hot meals on cold days.
- Built for WeMakeDevs × AWS Winter Hacks (Dec 17–20, 2026).
- Must be designed to go to production later, not just a demo.

### D2 · Donor role — Decided · Tier: Built
Donor = **Caterer / Venue / Function Organizer** (one role, same listing flow).

### D3 · Operating hours — Decided · Tier: Built
Works **all day**, not only late-night surplus.

### D4 · Stack — Decided · Tier: n/a
All-AWS: Amplify, Cognito, API Gateway + Lambda (Python), DynamoDB, S3, Transcribe, Bedrock, Location Service, EventBridge Scheduler, SNS.
Cut for hackathon: admin panel, image recognition, demand analytics.

---

## Food safety

### D5 · Food safety is a core module, not a side feature — Decided · Tier: Built
- Separate **Food Safety Engine**: pure function. Input: items, cooked time, holding state (hot / chilled / room temp). Output: safe-until, risk level, reasons, handling advice.
- **Rules are data, not code**: versioned rules table, editable without code change.
- Riskiest item decides the whole batch. Unknown info → assume worst case, and show the reason (e.g. "Cooked time missing: assumed worst case").
- AI only extracts details; **AI never decides safety**. Donor confirms AI-filled fields.
- Strict state machine: `LISTED → MATCHED → PICKED_UP → DELIVERED`, plus `EXPIRED` / `REJECTED`.
- Full audit trail: who, when, photo, checklist answers, rules version.

### D6 · Notify and let the person decide (not auto-block) — Decided · Tier: Built
The engine does **not** silently reject or block. It gives a verdict + reasons, and the **right persona is notified and decides**:

| Step | Engine output | Who decides |
|---|---|---|
| Listing | Verdict + warnings | Donor (fix, confirm or withdraw) |
| Matching | "May not arrive before safe-until" warning | Shelter / NGO (accept or decline) |
| Pickup | Checklist result | Volunteer (pick up or reject) |
| Delivery | "Serve by" time + verdict | Shelter (serve, or discard) |
| Safe-until reached | Alert: "time limit passed" | Current holder of the food |

- Every decision is logged with who decided and why (needed for traceability and learning).
- Verdict levels (from Maharashtra FDA's 3-outcome model, see D8): **Safe / Caution / Unsafe**.

### D7 · Rules engine backed by FSSAI — Decided (values verified in primary text) · Tier: Built
Current law: **FSS (Recovery and Distribution of Surplus Food) Regulations, 2019** (no later version found; compliance from 1 Jan 2021). The surplus regs have no time/temp numbers; those come from **Licensing Regs 2011, Schedule 4 Part V (catering)**, which SFDOs must follow.

**Time & temperature (Sch 4 Part V)**
| Rule | Value |
|---|---|
| Hot holding / transport | ≥ 60°C |
| Cold holding / transport | < 5°C |
| Danger zone | 5°C – 60°C |
| Cooling | to 21°C within 2 h, or to 5°C within 4 h |
| Reheating | ≥ 74°C internal; consume within 4 h of reheating |
| Gravy foods at room temp | max 2 h |
| Frozen | ≤ -18°C; thawed food used within 12 h |
| Must discard | cut fruits, scrambled eggs, hollandaise, refried beans; banquet food that was on display; never mix leftover with fresh; "If in doubt, throw out" |
| High-risk categories | cut fruit/salads/juices, confectionery, meat/poultry/fish, water-based chutneys/sauces, gravy foods |

**Surplus Food Regs 2019**
| Reg | Rule → app feature |
|---|---|
| 2(1)(d) | Surplus = safe food **not served to customers** → ask "was it served/on display?" |
| 4(3), 5(3) | No unsafe or expired food → verdict + "I accept" (D6, D10) |
| 4(4), Sch-I 1(5) | Hand over in reasonable time, donor gives advance notice → listing + Spoilage Clock |
| 5(1) | Food only from licensed/registered sources → D15 |
| 5(2) | SFDO needs transport, storage, reheating facilities → org profile field |
| 6(3) | Label: food name, source, date of preparation, last date of consumption, veg/non-veg → auto-generated label |
| Sch-I 1(1) | Segregate perishable / non-perishable |
| Sch-I 2(1) | Containers clean, covered, marked with pick-up date + use-by date |
| Sch-I 2(2) | Clean vehicle; insulated containers / ice packs if needed → pickup checklist |
| Sch-I 2(4) | Unfit food → "Food for Disposal" → discard option |
| Sch-I 2(6) | SFDO fridge < 7°C (we use stricter 5°C) |
| Sch-I 2(11) | Volunteers need hygiene training → volunteer profile (FoSTaC training) |
| Sch-II | 12 record fields incl. **temperature of food**, batch, qty donated/distributed, area → audit log schema |

**Gaps (our own rules, need expert sign-off):**
- No official max hours from cooking to serving for donated food. Closest: 2 h (gravy, room temp), 4 h after reheating.
- Allergens are not legally required on labels; we capture them as an extra.

Source: see Sources (Gazette 2019, Licensing Compendium v3 04.12.2026, FAQ 2021).

### D8 · Inspection model from Maharashtra FDA (Tukaram Mundhe) — Decided · Tier: Built (checklist, 3 outcomes, traceability) / Designed (complaints, festive alert mode)
Ideas taken from how Maharashtra FDA now inspects:
- **Inspect first**: quick checklist at every handoff (look, smell, packaging, still hot, veg/non-veg kept apart).
- **3 outcomes** → Safe / Caution / Unsafe (FDA uses compliant / partly / not compliant).
- **Strict classification**: when unsure, classify as higher risk (FDA: milk product with non-milk ingredient = "unsafe", not "substandard").
- **Traceability**: every kg must have a full trail from donor to plate (FDA acted when companies couldn't show a trail).
- **Complaints with auto-escalation**: voice/text complaints; must be opened in 48 h, else escalate (FDA portal model).
- **Festive-season alert mode**: risk is higher around festivals (FDA runs drives 21 days before to 30 days after a festival).

### D9 · Ratings and trust — Decided · Tier: Stubbed (fixed reliability scores) / Designed (learning from feedback)
Do it, as **structured feedback**, not just stars:
- Checklist results, rejections with reasons, complaints, illness reports → per-donor / per-food-type trends.
- Feeds a trust score and helps learn food-safety trends over time.
- Star rating is optional extra; it alone is too vague to learn safety trends.

### D10 · No hard floor: always notify — Decided · Tier: Built
Nothing is auto-blocked, even food past safe-until or marked Unsafe. The system always notifies and the person decides.
- To keep this safe: Unsafe/expired food needs an explicit, logged "I accept" (with reason) from the person deciding.
- Risk noted: legal liability rests on the decision log being complete.

---

## Personas & trust

### D11 · Receiving side = Organizations — Decided · Tier: Built
Shelters are places, not people. The receiving party is a verified **Organization** (NGO, shelter operator, food bank, community kitchen, govt night shelter).
```
Organization
 ├── Org Admin        → registers org, manages members
 ├── Sites            → shelters/kitchens (one org, many sites)
 │    └── Site In-charge → headcount, accept/decline food, confirm receipt
 └── Volunteers       → pickup + delivery for that org
```
Donor side: Caterer / Venue / Function Organizer (D2). Plus a **Platform Admin** (verifies orgs, see D14).

### D12 · Volunteers belong to an organization — Decided · Tier: Built
Org-only volunteers for now (traceable, trusted). Independent volunteers later, once trust scores (D9) exist.

### D13 · Organization verification requirements — Provisional · Tier: Stubbed
Based on real-world Indian requirements:

| Document | Required? | Why |
|---|---|---|
| FSSAI registration or licence (via FoSCoS) | **Required** | Surplus Regs 5(1) + FSSAI FAQ Q76. 14 digits; licence starts "1", registration starts "2". No SFDO fee waiver |
| Legal registration certificate (Trust / Society / Section 8 company) | **Required** | Proves it's a real legal entity |
| NGO Darpan Unique ID (NITI Aayog) | **Required for NGOs** | Govt NGO registry; needed for 80G/FCRA anyway |
| Organization PAN | **Required** | Standard identity of the entity |
| 12A / 80G certificates | Optional | Tax status, adds trust |
| Govt night shelters | Official authorization letter from the dept (instead of Darpan) | Govt bodies aren't NGOs |

- Org status: `PENDING → VERIFIED → SUSPENDED`. Track FSSAI licence expiry; remind before renewal.
- Privacy: don't store Aadhaar of members (DPDP Act); only what's needed.
- Verified: 2019 regs are current (the "2021" mention was a typo on a law-firm page).

### D14 · Platform Admin verifies orgs — Decided · Tier: Stubbed
An AnnaSetu admin reviews documents and marks orgs Verified. Hackathon: minimal admin screen. Later: auto-check licence numbers.
(Revises D4: a minimal admin screen is back in scope, only for verification.)

### D15 · Function Organizer must name a licensed caterer — Decided · Tier: Stubbed
FSSAI expects donated food to come from licensed sources. A function organizer can list food, but must enter their caterer's FSSAI licence number. Every donation traces back to a licensed kitchen.

### D16 · AI-assisted org verification, admin decides — Decided · Tier: Designed
Extends D14.
1. Org uploads documents (S3).
2. **Textract** reads them; **Bedrock** checks: format (FSSAI 14 digits, PAN 10 chars, Darpan like AB/2010/0001234), name/address match across docs, licence valid + right type, signs of tampering.
3. AI report: **Looks good / Needs review / Problems found**, with reasons.
4. Admin reads report, approves or rejects (logged).
- AI cannot confirm authenticity against govt records (no known official public API for FSSAI/Darpan lookups — unverified) or catch skilled forgeries, so the human keeps the final say (same as D6).
- Hackathon: ~half a day.

---

### D17 · Buffet leftovers allowed — Decided · Tier: Built
Ignore the "not served / displayed banquet food must be discarded" rule (Surplus Regs 2(1)(d), Sch 4 Part V VI.8). Buffet leftovers can be listed.
- Risk noted: goes against FSSAI text; covered by D18 terms + legal check.

### D18 · Demo terms & conditions + legal check — Decided · Tier: Built
Ship demo T&C (donor declares food is safe; platform is a connector; each party decides per D6). Before production: legal review, since Indian law gives donors no liability protection.

### D19 · Safe-until numbers: keep existing — Decided · Tier: Built
Use the D7 numbers (2 h gravy at room temp, 4 h after reheat, ≥60°C / <5°C holding). No extra expert sign-off for now; rules stay versioned so they can change later.

### D20 · Volunteer hygiene training in app — Decided · Tier: Stubbed
Short in-app training (Sch-I 2(11)) before a volunteer's first pickup; completion logged on their profile.

---

## Listing

### D26 · Food images required when listing — Decided · Tier: Built
- Donor must attach **at least 1 photo** per listing (stored in S3).
- **Bedrock (multimodal)** suggests dish names + categories (veg/non-veg, gravy, dairy, rice, sweets, etc.) from the photo, combined with voice/text input. Better than Rekognition for Indian dishes.
- Donor confirms or edits the AI suggestions. AI never decides safety (D5); categories feed the Food Safety Engine.
- Photo also kept as evidence in the audit trail.
- Revises D4: image recognition back in scope, as category suggestion only.

### D28 · Speak-to-List pipeline — Decided · Tier: Built
Voice note or text + photos → S3 → **Transcribe** (voice only) → **Bedrock** fills structured form (dishes, categories, quantity, cooked time, holding state, veg/non-veg, allergens, pickup place/window) with per-field confidence → donor confirms → Food Safety Engine → Matching.
- FSSAI label fields captured automatically (D7); caterer licence from profile (D15); missing info = worst case + reason (D5).

### D29 · Languages: Hindi, English, Hinglish only — Decided · Tier: Built
Test Hinglish (mixed) accuracy in Transcribe on day 1. More languages later.

### D30 · Quantity in portions (plates) — Decided · Tier: Built
kg/litres converted by simple rules. Vague units ("1 handi") → AI asks the donor to clarify, in their preferred language.

### D31 · Food temperature by volunteer judgement — Decided · Tier: Built
No thermometer. Donor states hot / warm / cold; volunteer confirms by judgement at pickup. Recorded as a category, not °C.
- Note: FSSAI Sch-II asks for "temperature of food"; we record a category. Revisit for production (D18 legal check).

### D32 · AI asks follow-up questions for missing details — Decided · Tier: Built
Instead of only highlighting fields, AI asks the donor for missing/unclear details, by voice or text, in their preferred language (Bedrock for the question, **Polly** to speak it, Transcribe for the answer). Donor still confirms the final form.

### D33 · Voice recordings deleted after 30 days — Decided · Tier: Built
S3 lifecycle rule deletes audio after 30 days; transcript kept in the audit log.

---

## Maps & privacy

### D27 · Role-based map visibility — Decided · Tier: Built
Locations are sensitive (vulnerable people at shelters, volunteer privacy). Need-to-know only:

| Role | Sees |
|---|---|
| Donor | Own pickup point; volunteer live location only during their pickup |
| Site in-charge | Own site; incoming volunteer during delivery |
| Volunteer | Pickup + drop points of accepted job only |
| Org admin | Own org's sites, volunteers, active deliveries |
| Platform admin | All (support) |
| Public / impact dashboard | City-level totals, no exact addresses |

- Volunteer live location shared only while on a job.
- Sensitive shelters (women/children) can hide exact address until a volunteer accepts.
- Enforced server-side (Cognito groups + API checks), not just hidden in UI.

---

## Smart Matching Engine

### D21 · Matching pipeline — Decided · Tier: Built
1. **Filter:** verified + active sites, within radius, accepts food type (veg/non-veg/Jain), has reheating if needed. Sites where food would arrive after safe-until stay in, marked **Caution**, ranked lower (D6).
2. **Score** (weights in config): need (headcount − meals received today), time margin (safe-until − arrival), road travel time (Location Service), volunteers ready, fairness, reliability (D9).
3. ~~**Offer** to top 3 sites at once~~ → revised by D74/D87: one Site per Share. First accept wins (DynamoDB conditional write) still guards late or double accepts.
- No LLM in ranking: deterministic, testable formula. Later: learn weights from feedback.
- Every match shows a **"why this match"** explanation (e.g. "3.2 km, 80 waiting, 2 h to spare").
- AWS: EventBridge → Step Functions (offer/wait/escalate) → Lambda; DynamoDB; Location Service; SNS.

### D22 · Defaults (configurable) — Decided · Tier: Built
Start radius 10 km; reply window 10 min.

### D23 · Escalation respects the Spoilage Clock — Decided · Tier: Built
- Each escalation step recalculates the time margin.
- Max radius = how far food can travel and still arrive before safe-until (minus serve buffer).
- Reply window shrinks as time runs low (e.g. 10 min, or less when little time is left).
- No reachable site left → notify donor with options (keep trying with Caution, or discard). Never auto-block (D10).

### D24 · Split big donations — Decided · Tier: Built
Split by **site need (headcount − already received)** and **surplus available**, plus:
- Minimum useful portion per site (no trip for a handful of plates).
- Volunteer carrying capacity (two-wheeler vs car).
- Balanced meals: split by dish so each site gets a full meal (rice + dal + sabzi together).
- Site dietary type, storage/reheating capacity.
- Each leg checked against the Spoilage Clock.
- Max splits (default 3) to limit trips.

### D25 · Volunteer data — Decided · Tier: Built
NGOs don't publish volunteer lists in any official registry (assumption, not verified). Volunteers join through their org in our app (D12) and toggle "available" + share location while on duty. Hackathon demo uses **seeded sample data**.

---

## Auto-Escalation Alerts

### D34 · Escalation ladders — Decided · Tier: Built (site no reply, clock low) / Designed (other ladders)
| Situation | Step 1 | Step 2 | Step 3 |
|---|---|---|---|
| Site no reply | Remind | Next sites (D23) | Donor decides (D10) |
| No volunteer accepts | More org volunteers | Org admin | Re-match to another org (D36) |
| Volunteer late/not moving | Ping volunteer | Org admin | Reassign |
| Receipt not confirmed | Remind site in-charge | Org admin | Platform admin |
| Clock running low | 50% time left | 15 min left | "Serve or discard?" |
| Complaint unopened 48 h | Org admin | Platform admin | — |
- Wait times = min(config default, share of time left). No duplicate alerts; alerts auto-close when acted on. Only "available" volunteers alerted. Everything logged.
- AWS: Step Functions (one flow per job), EventBridge Scheduler, SNS, Polly, DynamoDB.

### D35 · Channels: in-app + email — Decided · Tier: Built
SMS (needs DLT) and WhatsApp (needs Business API) later. Web Push added by D90.

### D36 · Cross-org re-match — Decided · Tier: Designed
Allowed, but must pass the same constraints as matching: Spoilage Clock, radius limit (D23), filters (D21).

### D37 · Late volunteer — Decided · Tier: Designed
Ping at expected time + 10 min if not moving / not at pickup; reassign 5 min later.

### D38 · Complaint chain — Decided · Tier: Designed
Org admin → platform admin.

### D39 · Live movement in demo: simulator — Decided · Tier: Built
- Volunteer app sends GPS from the phone browser to a location API (Amazon Location **Tracker**).
- Demo: a **simulator** (Lambda) moves sample volunteers along real routes from Location Service, sending positions **through the same API** a real phone uses. No demo-only code in the app.
- Optional: one team member uses a real phone for one live leg.
- Demo video says clearly which movement is simulated.

---

## Shaadi Pre-Pledge

### D40 · Pre-pledge flow — Decided · Tier: Designed
Pledge (date/time, venue, guests, menu, expected surplus plates, ready time) → tentative match, sites soft-reserved → reminders (T-1 day, T-2 h) → event day: speak-to-list (D28), normal flow; pre-reserved site + volunteer get first offer → "Nothing left" releases reservations.
- AWS: DynamoDB, EventBridge Scheduler, matching Lambda in "future" mode, same Step Functions flow (D34).

### D41 · Expected surplus entered by donor — Decided · Tier: Designed
Later: system suggests a range from that donor's history (pledged vs actual). No "X% of guests" rule.

### D42 · Soft-reserve sites at pledge; volunteers assigned on the day — Decided · Tier: Designed

### D43 · Cancelled pledge / no-show lightly lowers donor reliability score — Decided · Tier: Designed

### D44 · All donor roles can pledge; up to 10 days ahead — Decided · Tier: Designed
Pledge window: up to 10 days before the event (configurable).

### D45 · More donor types — Decided · Tier: Built
Extends D2. Donor types:
1. Caterer
2. Venue
3. Function Organizer (must name licensed caterer, D15)
4. **Religious place** (gurudwara langar, temple bhandara, church Christmas meals)
5. **Party organizer** (Christmas/New Year, corporate year-end events)
6. **Restaurant / hotel** (end-of-day buffet surplus)
- Donor type is a **configurable list**; adding a type = config, not code.
- Every type needs an FSSAI licence/registration, or must name a licensed caterer (D15). Households excluded.
- Religious places without their own FSSAI number must name a licensed caterer (D70).

---

## Impact Dashboard

### D46 · Count only confirmed deliveries — Decided · Tier: Built
A meal counts only after the site in-charge confirms receipt.
- Audiences (per D27): Public (city totals, heatmap, no addresses) · Donor (own impact) · Org admin (own sites) · Platform admin (all + safety metrics).
- AWS: DynamoDB Streams → Lambda → stats table; Amplify UI. Later: S3 + Athena. No QuickSight (cost).

### D47 · No CO₂ metric — Decided · Tier: n/a

### D48 · Plates → kg via configurable grams-per-plate, labelled "estimate" — Decided · Tier: Built

### D49 · Donor shareable impact card — Decided · Tier: Designed

### D50 · Public dashboard without login, totals only — Decided · Tier: Built

### D51 · Safety metrics internal; public sees only "% served within safe time" — Decided · Tier: Built

### D52 · Visual + interactive, for non-technical users — Decided · Tier: Built
Must be understandable by anyone: plain words (no jargon), big number tiles with icons, tap/hover for one-line explanations, filter chips (Today / This week / This winter, city), Hindi/English toggle, colour-blind-safe, one-line "what this means" under each chart.

### D53 · Impact views (top 5) — Decided · Tier: Built
1. **Hunger gap closed** — % of each shelter's headcount fed; bars per area.
2. **Journey of a meal** — timeline of one delivery, cooked → served, with photos (no personal data).
3. **Food saved vs lost** — funnel: listed → delivered → served → discarded.
4. **Live city map** — animated deliveries, city-level only (D27).
5. **Festive calendar** — calendar heatmap of meals per day across winter.
Later: time-to-plate trend, volunteer effort, opt-in donor leaderboard.

### D54 · Dashboard UI design uses user-provided skills & references — Decided · Tier: n/a
When designing the impact dashboard UI, wait for and follow the skills and references the user provides (instead of only default choices).

---

## UI & platform

### D55 · PWA for iOS + Android + desktop — Decided · Tier: Built (PWA) / Designed (Capacitor)
One React app, installable from the browser. Later: Capacitor wrap for app stores / background GPS.

### D56 · UI kits — Decided (replaces earlier BoardUI/Hairline suggestion) · Tier: Built
| | Mobile view | Desktop view |
|---|---|---|
| UI components & style | **Material 3** (https://m3.material.io) | **Untitled UI** (https://www.untitledui.com) |
| Charts / data visuals | **Material 3** | **Untitled UI** |
- BoardUI, Hairline and Carbon dropped. One design system per view (2 total, not 3).
- Note: M3 likely has no official chart library (unverified); mobile charts = a chart library styled with M3 colours/type.
- Risk noted: two design languages in one responsive app → shared design tokens (brand colours, winter palette, spacing) so it still feels like one product.
- To verify before install: React packages + licences (Material Web / M3 React option, Untitled UI React free vs PRO, Carbon Charts React).
- **Revised by D112 / ADR 0006:** Carbon data-vis rules return for mobile charts (UI components unchanged).

### D57 · Winter effect on initial (hero) screens only — Decided · Tier: Built
Reference: Winter Hacks hero section. Only the first/landing section of screens; inner working screens stay plain for clarity.
- Icy-blue sky gradient; pixel-style snowfall (low-res canvas); a few large floating snowflakes.
- Snow caps on big headline letters and on top edges of hero cards.
- Pixel snow drifts / hills along the bottom of the hero.
- A small **original** pixel mascot (our own, e.g. a steaming thali / food box in a woolly cap), not their art.
- Our flavour for realism: 2–3 depth layers (near flakes bigger/faster, far ones small/slow), gentle wind sway, occasional gust, soft frost on card edges.
- Respect `prefers-reduced-motion`, pause when tab hidden, keep text contrast, never behind safety verdicts or critical info.
- Build our own version; no copying their assets or code.
- **Updated by D112:** realistic soft flakes, frost and mist (spec in `docs/design/design.md` §8), pending the user's reference.

---

## Scope & delivery (from 2026-12-18 grilling session)

### D58 · Scope tiers — Decided · Tier: n/a
Every feature is **Built**, **Stubbed** or **Designed** (definitions at top).
- Docs, specs, tickets, architecture, data model and API cover the **whole system now**.
- Code covers Built first, then Stubbed, then stretch items (D60) only if time permits.
- Every doc and spec marks each part with its tier. Tracker labels: `tier:built`, `tier:stubbed`, `tier:designed`.

### D59 · Demo storyline = the Built path — Decided · Tier: n/a
Caterer at a winter wedding speaks a Hinglish listing + photo → AI fills form, one voice follow-up → Spoilage Clock verdict → matching shows top sites + "why this match" + split across 2 sites → site in-charge accepts → one escalation moment (a site doesn't reply, offer moves on) → simulated volunteer accepts, pickup checklist, moves live on map → delivery confirmed → impact dashboard updates.

### D60 · Tier assignment and stretch order — Decided · Tier: n/a
- **Built:** speak-to-list (D26, D28–D30, D32) · Food Safety Engine + Spoilage Clock + state machine + audit log + auto FSSAI label (D5–D7, D10, D19) · matching (D21, D22, D24) · escalation: site-no-reply + clock alerts (D23, D34 part) · in-app + email alerts (D35) · live tracking via Tracker + simulator + one real phone (D39) · role-based maps (D27) · roles: donor, site in-charge, volunteer, minimal org admin (D11, D12) · impact dashboard, top 5 views, Hindi/English toggle (D46, D48, D50–D53) · demo T&C (D18) · audio deleted after 30 days (D33) · donor types config list (D45) · volunteer availability toggle (D25).
- **Stubbed:** org verification = seeded Verified (D13, D14) · reliability scores fixed (D9) · caterer licence = format check only (D15) · volunteer training = one screen + completion flag (D20).
- **Designed only, stretch in this order:** 1) shaadi pre-pledge (D40–D44) → 2) AI org verification (D16) → 3) impact card (D49) → 4) late volunteer reassign + cross-org re-match (D36, D37) → rest: complaints (D8, D38), festive alert mode (D8), learning from feedback (D9).

### D61 · Accept AND reject, everyone on the job notified — Decided · Tier: Built
Extends D6, D10.
- The deciding person can **"I accept"** or **"I reject"**, each with a reason; logged with rules version.
- On accept/reject, notify: donor, site in-charge, assigned volunteer, org admin.
- Platform admin is also notified when Unsafe or expired food is **accepted**.

### D62 · Seed data: Delhi NCR, real DUSIB night shelters — Decided · Tier: Built
- Delhi NCR first; other winter/festive cities later if time.
- Seed size: ~3 orgs, 6 sites, 15 volunteers, 3 donors.
- Sites = ~6 real DUSIB night shelters, hand-picked from https://www.delhishelterboard.in/occupancy-report/. Named by sector/area (e.g. "Shahdara Site 1"), real capacity + purpose, approx. coordinates geocoded via Amazon Location.
- Women/family/children sites flagged sensitive (address hidden until a volunteer accepts, D27).
- No staff names/phones. No bulk scraping (no reuse licence stated). Cite DUSIB in README.

### D63 · Region and AI models — Provisional · Tier: n/a
Revises D4.
- Region **ap-south-1 (Mumbai)**; all data stays in India.
- **Bedrock:** main **Claude Haiku 5.5** via India geo inference profile (`in.` prefix); fallback **Claude Opus 5.5** (`in.` profile) when output fails schema validation or a field is low-confidence. Model IDs in config; every fallback logged.
- To verify: AWS credits cover Claude on Bedrock (else Amazon Nova as backup); Mumbai pricing for both models.

### D64 · Backend and infra stack — Decided · Tier: n/a
Revises D4.
- IaC: **AWS CDK (Python)**. Frontend hosting: **Amplify Hosting**.
- API Gateway (REST + **WebSocket**, 5 s polling fallback) + Lambda (Python), DynamoDB (+ Streams), S3, Transcribe (**record-then-upload**, not streaming), Polly (Hindi voices), Location Service (Routes, Trackers; car/scooter routing, truck unsupported in India), Step Functions, EventBridge Scheduler, SNS (email), Cognito. Textract = stretch (D16).

### D65 · Frontend stack — Decided · Tier: n/a
- **React + TypeScript + Vite**, **PWA** (D55), MapLibre, react-i18next, Amplify UI auth.
- Fully responsive; desktop-first and mobile-first equally.
- UI kits per D56, shared design tokens. Verify React packages + licences; ask user before installing anything.

### D66 · Voice UI shows every state — Decided · Tier: Built
Idle / recording (timer + level) / uploading / transcribing / done / error, each clearly visible.

### D67 · Testing strategy — Decided · Tier: n/a
- TDD (pytest) for Food Safety Engine, matching (scoring + splitting), job state machine. These stay pure: no AWS imports.
- Light integration tests elsewhere + a scripted run of the demo storyline (D59).

### D68 · Docs and process — Decided · Tier: n/a
- Issue tracker: local markdown under `.scratch/<feature>/`, tier + feature labels.
- Glossary in `GLOSSARY.md`. ADRs in `docs/adr/` for changes made during development.
- Doc order (one at a time, user reviews each): glossary → personas & roles → app flow & story → architecture → data model → API → one spec per feature (personas, flow, UI screens with **all states**, acceptance criteria, test plan, tiers) → tickets.
- UI visuals stay an outline until the user's design document arrives.
- Repo must be public on GitHub before submission; ask user before any push.

### D69 · App name: AnnaSetu — Decided (for now) · Tier: n/a
"AnnaSetu" = "food bridge". Replaces working name "FeastShare: Winter Edition". Can change before submission; other candidates: Bacha Khana, Garam Thali.

### D70 · Religious places must name a licensed caterer — Decided · Tier: Stubbed
Same as D15. A religious place (D45) without its own FSSAI number must enter a licensed caterer's FSSAI number to list food. Every donation traces back to a licensed kitchen (Surplus Regs 5(1)).
- Stubbed = format check only, same as D15.

### D71 · Holding State values: Hot / Room temperature / Chilled — Decided · Tier: Built
Revises D31 wording (hot / warm / cold). Matches the FSSAI bands in D7 (≥60°C, danger zone, <5°C). Still judged by people, not measured in °C.

### D72 · A split part is called a Share — Decided · Tier: Built
One Listing has one or more Shares (Dishes + Plates going to one Site). Replaces "split" / "leg" in D24. Splitting rules: under discussion.

### D73 · Impact units: Meals Served + estimated kg — Decided · Tier: Built
Extends D46, D48.
- Headline: **Meals Served** = Plates in confirmed Deliveries.
- Also show **estimated kg delivered**: from the quantity the Donor gave at listing (kg/litres) when available, else Plates × grams-per-plate (D48). Always labelled "estimate".

### D74 · Splitting rules — Decided · Tier: Built
Extends D24 (its constraints still apply: minimum useful Share, max 3 Shares, Diet, storage, Spoilage Clock per Share).
1. **Plan first, then offer.** Matching plans the Shares up front from Need, then sends each Share as an Offer to its Site. A rejected Share is offered to the next Site.
2. **Partial accept.** A Site In-charge may accept fewer Plates than offered; the rest becomes a new Share and goes back to matching (Spoilage Clock rechecked).
3. **Dishes.** Each divisible Dish is split across Shares by Plate ratio, so every Site gets a full meal. The Donor marks a Dish indivisible when listing (default: divisible).
4. **Indivisible Dish goes to every Site.** Divided by Plate ratio (e.g. Shares of 150 + 50 → 75% / 25%). The **first Volunteer to arrive** divides it, takes their part, leaves the rest with the Donor in a covered, labelled container, and uploads a photo as **Split Proof** (Audit Log). Later Volunteers confirm their part in the Pickup Checklist. Everyone on the Listing is notified.
5. **Volunteers per Share.** ~~Number of Volunteers = Share size ÷ one Volunteer's carrying capacity (by vehicle), rounded up.~~ Revised by D88: Volunteers Claim parts of the Share until it is covered. Each Volunteer has their own Job; same Site, same Offer. Delivery confirmed per Job.
6. No multi-drop: one Volunteer never carries food to two Sites.

### D75 · Lifecycle: Listing, Share and Job states — Decided · Tier: Built
Revises the D5 state list (`LISTED → MATCHED → PICKED_UP → DELIVERED`, `EXPIRED` / `REJECTED`). Each level has its own states; screens show summaries ("1 of 2 delivered").

**Listing** (the Donor's food)
| State | Means | Next |
|---|---|---|
| Draft | Speak-to-List filling the form; Donor hasn't confirmed | Open, (deleted) |
| Open | Confirmed; Verdict set; matching running; no Plates accepted yet | Partly Matched, Matched, Withdrawn, Closed |
| Partly Matched | Some Plates in accepted Shares, the rest still offered or unplaced | Matched, Withdrawn, Closed |
| Matched | Every Plate is in an accepted Share or Discarded by the Donor | Closed |
| Closed | Every Share and Job has ended | — |
| Withdrawn | Donor withdrew before any pickup | — |

**Share** (one per Offer: Plates for one Site)
| State | Means | Next |
|---|---|---|
| Offered | Waiting for the Site In-charge within the reply window | Accepted, Rejected, Timed Out, Withdrawn |
| Accepted | Site said yes (maybe to fewer Plates, D74) | Completed, Cancelled |
| Rejected | Site said no, with Reason → Plates replanned | — |
| Timed Out | Reply window passed → Plates replanned | — |
| Withdrawn | Offer pulled before reply (Donor withdrew, or Listing changed) | — |
| Cancelled | Site or Donor cancelled after accept, before any pickup → Plates replanned | — |
| Completed | All its Jobs have ended | — |

**Job** (one Volunteer carrying part or all of one Share)
| State | Means | Next |
|---|---|---|
| ~~Finding Volunteer~~ | Revised by D88: waiting for Volunteers is tracked on the Share (unclaimed Plates); a Job is created at Claim, already Assigned | — |
| Assigned | Volunteer Claimed Plates; Sensitive Site address now shown | Picked Up, Rejected at Pickup, Cancelled (drop-out: Plates return to the Share, D88) |
| Picked Up | Pickup Checklist done + Volunteer "I accept"; Live Tracking on | Handed Over, Discarded |
| Handed Over | Volunteer marked hand-over with photo; waiting for Site confirmation | Delivered, Discarded |
| Delivered | Site In-charge confirmed. Counts in Impact (D46, D73) | — |
| Rejected at Pickup | Volunteer "I reject" with Reason; food stays with Donor | — |
| Discarded | Thrown away in transit or rejected by Site on arrival, with Reason | — |
| Cancelled | Share cancelled or Listing withdrawn before pickup | — |
After Delivered, the Site In-charge records the **Site outcome**: Served or Discarded (with Reason). Feeds the D53 funnel.

**Rules for every level**
- **Expired is a flag, not a state.** When Safe-until passes, alerts go out (D34) and the item stays in its state. Any later accept needs an explicit "I accept" with Reason; Platform Admin notified (D10, D61).
- Every state change writes to the Audit Log with who, when, Reason and Rules Version, and notifies everyone on the Listing (D61).
- A Delivered, Rejected at Pickup or Discarded Job never reopens. Correction = a new Audit Log entry, not an edit.

**Edge cases**
| Case | Handling |
|---|---|
| No reachable Site | Donor decides: keep trying (Caution) or Discard the remaining Plates (D23) |
| Remainder below minimum useful Share | Offered as a top-up to an already-accepting Site; if none accepts, Donor decides (keep or Discard) |
| Site accepts after reply window | Refused: "already offered elsewhere" |
| Donor edits after confirming | Only reduce Plates (Shares shrink, all notified) or withdraw. More food = new Listing |
| Donor withdraws after some pickups | Not allowed for picked-up Jobs; only the rest is withdrawn |
| No Volunteer accepts | D34 ladder → Org Admin → (Designed) cross-org re-match; else Share Cancelled and replanned |
| Volunteer drops out or is late | Job Cancelled, its Plates return to the Share's unclaimed Plates (D88; D37 reassign is Designed; Built = manual drop-out) |
| Fewer Plates at pickup than listed | Volunteer records actual Plates; Site notified; Share size updated |
| Volunteer rejects at pickup | Other Jobs on the same Listing get a "check carefully" alert; Donor notified |
| Site rejects on arrival | Job Discarded with Reason. (Designed: re-route to another Site if Spoilage Clock allows) |
| Site doesn't confirm hand-over | D34 ladder (remind → Org Admin → Platform Admin); Job stays Handed Over; not counted in Impact until confirmed |
| Several Jobs for one Share | Share Completed when all its Jobs end; Meals Served = Plates in its Delivered Jobs |

### D76 · One person, several roles; each role has its own sign-up — Decided · Tier: Built
- One account can hold several roles (e.g. Org Admin + Site In-charge at a small NGO). The app has a role switcher; permissions are checked per active role, server-side (D27).
- **Each role has its own sign-up / onboarding path and requirements.** Adding a second role = going through that role's path.

| Role | How they join | Must provide |
|---|---|---|
| Donor | Self sign-up | Donor Type, business name, FSSAI number or Licensed Caterer (D15, D70), pickup address, accept T&C (D18) |
| Org Admin | Self sign-up → registers Organization | Org details; documents (D13) Designed; seeded Verified for demo (Stubbed) |
| Site In-charge | Invited by Org Admin to a Site | Name, phone/email; Site details come from the Org |
| Volunteer | Invited by Org Admin (Organization only, D12) | Name, phone/email, vehicle + carrying capacity, hygiene training (D20) |
| Platform Admin | Created internally; no public sign-up | — |
| Public viewer | No account (D50) | — |
- Demo: accounts are seeded (D62); the sign-up screens for Donor are Built, the others are Designed.

### D77 · Donor staff members later — Decided · Tier: Designed
Demo: one login per Donor. Data model allows several staff per Donor later; the Audit Log records which person acted.

### D78 · Org Admin may accept an Offer on behalf of a Site — Decided · Tier: Designed
For a Site In-charge who doesn't reply. Logged as "accepted by Org Admin on behalf of Site". Not on the demo path.

### D79 · Demo shows the Indivisible Dish split — Decided · Tier: Built
Extends D59. At pickup, the first Volunteer divides the kheer handi by Plate ratio and uploads Split Proof (D74). Required beat in the demo video.

### D80 · Architecture shape — Decided · Tier: Built
Details in `docs/architecture.md`.
- Uploads: audio + photos go straight from the PWA to S3 via presigned URLs; S3 event starts Transcribe; EventBridge "job done" starts extraction.
- One **Step Functions Standard workflow per Share**: Offer → wait for Decision (callback token, reply-window timeout) → accept creates Jobs; reject/timeout replans the Plates as a new Share.
- First accept wins via a DynamoDB conditional write on the Share.
- Every state change + its Audit Log entry are written in **one DynamoDB transaction**; Audit Log is append-only.
- Spoilage Clock alerts = three one-time EventBridge Scheduler schedules per Listing; Notifier checks state first, so stale alerts do nothing.
- Active role sent per request and checked against the user's Cognito groups (D76).
- Impact from DynamoDB Streams → aggregator → Stats table.
- CDK split into stacks: Auth, Data, Api, Workflow, Ai, Geo, Messaging, Frontend, Observability. Environments `dev` + `demo`; `prod` Designed.

### D81 · Email: SNS for demo, SES for production — Decided · Tier: Built (SNS) / Designed (SES)
Refines D35, D64. SNS email needs each recipient to confirm a subscription, which is fine for seeded demo users. Production moves email to Amazon SES. The Notifier sends through an email adapter, so the switch is an adapter change.

### D82 · Data model shape — Decided · Tier: Built
Details in `docs/data-model.md`.
- Tables: `core` (single table, Streams), `audit` (append-only, put-only IAM), `stats`. ~~Connections + notifications live in `core`~~ → revised by ADR 0002: Notifications in `core`; WebSocket Connections in a separate `connections` table.
- One item collection per Listing (`LST#<id>`: Listing, Dishes, Voice turns, Shares, Jobs) → one query loads a Listing.
- ULID ids; UTC storage, IST display; `version` on every mutable item for conditional writes; `rulesVersion` on every Verdict and Decision.
- ~~Night Headcount stored per Site per IST date~~ → revised by D92: Headcount per Meal Service per day; Need = Headcount − Plates received for that Meal Service.
- Tracker device id = `JOB#<jobId>`: live positions are tied to the Job, not the person.
- Matching loads all Verified Sites in the city; geohash keys only at larger scale (Designed).
- Reasons and Match Reasons stored as codes + params, rendered in Hindi/English by i18n.

### D83 · API conventions — Decided · Tier: Built
Details in `docs/api.md`.
- REST `/v1`, JSON camelCase. Cognito ID token on everything except `/public/*`.
- Active role in `X-Active-Role: <ROLE>:<scopeId>` (WebSocket: `role` query param), checked against RoleMemberships (D76).
- `Idempotency-Key` on every state-changing POST (safe retries on weak networks).
- Action endpoints per transition (`/shares/{id}/accept`, `/jobs/{id}/pickup`, …), one shared Decision body (`decision` + `reason`). `422 ACCEPT_REQUIRED` when Unsafe/Expired food is accepted without an explicit accept + reason (D10).
- Late or double actions → `409` with a clear code (e.g. `SHARE_NOT_OFFERED`).
- Draft edits return a **preview Verdict**, so the Donor sees it before confirming.
- Fields a role may not see are left out of responses (D27).
- WebSocket for pushes only; commands always go through REST.
- Map tiles via a restricted Amazon Location API key (map resource only).

### D84 · EventBridge domain events bus — Decided · Tier: Built
Revises D80 (Notifier and stats were called directly). See ADR 0001.
- Handlers publish **domain events** after each committed state change to a custom EventBridge bus `annasetu-domain`: `ListingConfirmed`, `ShareOffered`, `ShareAccepted`, `ShareRejected`, `ShareTimedOut`, `JobAssigned`, `JobPickedUp`, `SplitProofUploaded`, `JobHandedOver`, `JobDelivered`, `DecisionMade`, `ClockAlert`, …
- Consumers subscribe with rules: Notifier (in-app, WebSocket, email), Share/Job workflows (replan, create Jobs), Impact aggregator (optional, Streams stays the source for Stats), future Designed features (Pre-Pledge, complaints, analytics).
- Event = `{ eventId, type, version, at, listingId, entityId, actor, data }`; consumers are idempotent on `eventId`. Failed deliveries go to a dead-letter queue (SQS) and an alarm.
- Commands stay REST; Step Functions still runs the Offer wait/timeout. Events tell others what happened.
- Publish after the DynamoDB transaction commits. Production: transactional outbox via Streams → EventBridge Pipes to avoid lost events (Designed).

### D85 · Safety Rules v1 — Decided · Tier: Built
Details in `docs/specs/food-safety.md`. Fills the D7 gaps; numbers stay data in the versioned rules file (D5, D19).
- **Limits from Cooked Time:** Hot 4 h · Room temperature: high-risk Food Category 2 h, low-risk 4 h · Chilled 12 h. Hot is capped at 4 h because nobody measures ≥60°C (D71); 4 h matches FSSAI's "within 4 h of reheating".
- **High-risk categories:** gravy, dal, rice, milk-based sweet, dairy, meat/fish/egg, chutney/raita, cut fruit/salad, other. **Low-risk:** roti/bread, dry snack, dry sweet, packaged. Rice counted high-risk by our choice (not in the FSSAI list).
- **Safe-until** = earliest (Cooked Time + limit) over all Dishes; a Dish with several categories uses its shortest limit.
- **Verdict tiers:** Unsafe = a Dish on the Discard List (cut fruit/salad category, or name matches scrambled egg, hollandaise, refried beans) or already Expired. Caution = high-risk Dish at room temperature, any worst-case assumption, food was on display (D17), Food Category other/unknown, or < 60 min left. Safe = everything else.
- **Worst case for missing data:** Cooked Time unknown → assumed 2 h before listing + Caution · Holding State unknown → Room temperature + Caution · Food Category unknown → Other (high-risk) + Caution. Each with its Reason.
- **Holding State per Dish:** Donor sets one for the Listing; can change it per Dish.
- **Food Category:** AI suggests, Donor confirms (D5).
- **Reassessment at pickup:** a Volunteer's Holding State re-runs the rules; Safe-until can only get earlier, never later. Applies to the whole Listing (same batch, conservative). Clock alerts reschedule; everyone on the Listing is notified. Reheating at the Site never extends it (Designed later).
- **Verdict is a snapshot** at confirm and at each reassessment; time passing is shown by the Spoilage Clock and the Expired flag, not by changing the Verdict.

### D86 · Speak-to-List rules — Decided · Tier: Built
Details in `docs/specs/speak-to-list.md`. Extends D26, D28, D30, D32.
- **Follow-up Questions** (now up to 5 rounds and unsure key fields asked once: see D100; original text follows): up to 3 rounds, only for missing or vague key fields (Dishes, quantity, Cooked Time, Holding State). One short question per round (may cover 2 fields). After 3 rounds or "Skip", the form opens with gaps marked and worst case assumed (D85). Fields under 70% confidence are highlighted in the form, not asked.
- **Plates:** 1 Plate ≈ 400 g; kg ÷ 0.4 and litres ÷ 0.4, rounded down (config). Vague units (handi, degh, tray) → Follow-up "about how many people can it feed?". Original quantity kept for estimated kg (D73). Donor can always edit Plates.
- **Reply language:** matches how the Donor spoke (Hindi/Hinglish → Hindi text + Hindi Polly voice; English → English). Falls back to the app language. Text is always shown with the audio.
- **Pickup window:** address prefilled from the Donor profile; window starts now, ends at +60 min or Safe-until if earlier. Editable; AI fills it if said.
- **Our defaults (low-risk, changeable):** recording max 2 min · 1–5 photos · typing is the same pipeline without Transcribe · "Fill in myself" form always available if AI fails · drafts auto-save, expire after 24 h · caterer licence (D15, D70) is per Listing, prefilled from profile, format check only · Polly audio autoplays once, with replay and mute.

### D87 · Matching and Offers rules — Decided · Tier: Built
Details in `docs/specs/matching-offers.md`. Revises D21 step 3; extends D22–D24, D74.
- **One Site per Share** (D74 wins over D21's "top 3 at once"). Reject or timeout → those Plates replanned to the next best Site.
- **Match Score weights** (config): Need 35% · time margin 25% · travel time 20% · Volunteers available 10% · fairness (fewer Plates received in last 7 days) 10% · reliability 0% while fixed (D9). Each factor scaled 0–1 across the candidate Sites.
- **No Headcount for the target Meal Service** (D92): Need = capacity × 0.7 − Plates received for it, Match Reason says "estimated need"; Site In-charge reminded 2 h before each Meal Service starts.
- **Diet:** a Share holds only the Dishes the Site's Diet allows; Plates count meals. If no Dish fits, the Site is filtered out.
- **Split size:** min 20 Plates per Share, max 3 Shares per planning round; Listings under 40 Plates are never split. Remainder < 20 → top-up offer (D75).
- **Reply window:** min(10 min, 15% of time left to Safe-until), floor 3 min; reminder at half the window; timeout → Timed Out → replanned.
- **Expected arrival:** before a Volunteer is assigned = now + pickup estimate (15 min, config) + route pickup→Site. After assignment = now + route from the Volunteer's live location to pickup + route pickup→Site, recomputed on assignment and on location updates (throttled).
- **Too far:** arrival after Safe-until − 30 min (serve buffer) → kept, marked Caution, ranked lower. Arrival after Safe-until → excluded. Radius starts at 10 km, grows only while arrival stays before Safe-until. After assignment, if the live expected arrival crosses Safe-until − 30 min, everyone on the Listing gets a Caution alert.
- **No reachable Site:** Donor chooses "Keep trying" (another round, radius up to the clock limit, Caution Sites in, Sites that rejected out) or "Discard remaining Plates" with Reason. Asked again each time a round ends empty (D10, D23).

### D88 · Volunteers Claim Plates; Jobs created at Claim — Decided · Tier: Built
Revises D74 point 5 and the D75 Job "Finding Volunteer" state.
- On Share accept, no Jobs are created. The Share's Plates are **unclaimed**; Available Volunteers of the Site's Organization are alerted.
- A Volunteer **Claims** a number of Plates, prefilled from their profile's usual carrying amount, editable. A Job is created for exactly that amount, state Assigned.
- **Min 10 Plates per Claim** (config), unless fewer than 10 are left, then the Claim takes all that is left. Max = Plates still unclaimed.
- Alerts continue (D34 ladder) until the Share is fully claimed.
- One conditional write on the Share's unclaimed Plates stops over-claiming by two Volunteers at once.
- Drop-out → Job Cancelled, its Plates return to unclaimed, alerts restart.
- Vehicle capacity in config is only the profile default.

### D89 · Jobs and Live Tracking rules — Decided · Tier: Built
Details in `docs/specs/jobs-tracking.md`. Extends D20, D25, D27, D39, D74, D75, D88.
- **Pickup Checklist:** Yes/No for looks OK · smells OK · containers clean and covered · veg / non-veg kept apart · FSSAI Label on containers. Plus Holding State (Reassessment, D85) and actual Plates. Any "No" adds a Reason and shows Caution; the Volunteer still decides "I accept" / "I reject" (D6). Never blocks.
- **Live Tracking:** starts when the Volunteer taps "Start trip" (not at Claim); sends about every 10 s while the app is open, screen kept awake; stops at Hand-over, drop-out or discard. Donor sees it on the pickup leg, Site In-charge on the delivery leg (D27).
- **Split Proof:** the first Volunteer at a Listing with an Indivisible Dish and 2+ Shares cannot mark Picked Up without the photo. A record step, not a safety block. Camera failure → "Can't take photo" + Reason, Org Admin notified.
- **Site Outcome:** recorded after Delivery, not on the same screen. Reminders at Safe-until and 09:00 IST next day. Never given → "not recorded" in the funnel (D53), never counted as Served.
- **Our defaults (low-risk, changeable):** Volunteer re-alert every 5 min (or 15% of time left if shorter) until the Share is fully claimed; Org Admin step stays Designed (D34) · Hand-over not confirmed → one reminder to the Site In-charge after 10 min (Built), rest of the ladder Designed · Delivery is the Site In-charge's Decision (Expired food needs "I accept" + Reason) · rejected-at-pickup Plates are not replanned (food stays with the Donor) · demo simulator moves seeded Volunteers along Amazon Location routes through the same positions API (D39).

### D90 · Notification channels and rules — Decided · Tier: Built
Details in `docs/specs/notifications.md`. Extends D34, D35, D61, D81.
- **In-app** (inbox + WebSocket) gets every notification.
- **Action-needed alerts** also go by **email** and **Web Push**: new Offer + reminder · Share needs Volunteers (first alert per Share) · Spoilage Clock 15 min and passed, to the current holder · Hand-over not confirmed · matching exhausted (Donor) · Unsafe/Expired food accepted (Platform Admin) · Split Proof camera failure (Org Admin). Status updates stay in-app.
- **Web Push** (VAPID, `pywebpush` library, no AWS service): Android Chrome; iPhone only when the PWA is installed. User approved installing `pywebpush`. VAPID private key in AWS Secrets Manager.
- **Preferences:** per user, email on/off and push on/off. Action-needed alerts always appear in-app. Language = the user's app language. Quiet hours, per-event settings: Designed.

### D91 · Accounts and role switching rules — Decided · Tier: Built
Details in `docs/specs/accounts-roles.md`. Extends D18, D20, D76.
- **Sign-in:** email one-time code (Cognito passwordless, 8 digits, as Cognito sends them). Session kept 30 days on the device. No passwords. Phone OTP needs DLT: Designed.
- **Donor gate:** a Donor can list right after sign-up once the FSSAI number (own or Licensed Caterer's) passes the 14-digit format check (Stubbed, D15, D70). Platform Admin can suspend a Donor later.
- **Default role:** the last used role on that device; first time = the role they joined with.
- **Role switch:** if the role's onboarding is done → switch at once. If it's the first time in that role → the app asks that role's details first (its D76 path), then switches. The switcher lists held and invited roles, plus "Become a Donor" / "Register an Organization" (self sign-up roles). Site In-charge and Volunteer stay invite-only.
- **Our defaults (low-risk, changeable):** pickup address via Amazon Location Places search + map pin · T&C versioned; a new version must be accepted before the next listing · hygiene training (Stubbed) = one screen of key rules + "I've read this", before a Volunteer's first Claim · Platform Admin screen (Stubbed, D14) = list Organizations and Donors, mark Verified / Suspended with Reason · account deletion and data export (DPDP Act): Designed.

### D92 · Need per Meal Service; Site operations — Decided · Tier: Built
Details in `docs/specs/site-ops.md`. Revises D82 (night Headcount) and D87 (18:00 reminder); keeps D3 (works all day).
- **Meal Services:** each Site lists the meals it serves, each with a time window (e.g. Lunch 12:00–15:00, Dinner 19:00–01:00; a window may cross midnight). Seed defaults (assumption): night shelters Dinner 19:00–01:00; community kitchens Lunch 12:00–15:00 + Dinner 19:00–22:00.
- **Headcount per Meal Service per day.** Need = that Meal Service's Headcount − Plates received for it. A Meal Service belongs to the date it starts (Dinner 19:00–01:00 on 18 Dec includes 00:30 on 19 Dec).
- **Which Meal Service food counts for:** the one in progress when the Delivery is confirmed, else the next one to start.
- **Matching target:** the Meal Service in progress at Expected Arrival, else the next that starts before Safe-until − 30 min. None reachable → Site kept, marked Caution "arrives outside meal times", ranked lower (notify, never block).
- **Missing Headcount:** capacity × 0.7 (estimated, D87); reminder 2 h before each Meal Service starts.
- **Site edits:** Site In-charge: Headcount, "Pause Offers" (auto-resumes at the next Meal Service day), storage Plates. Org Admin: also Meal Services, Diets, reheating, Sensitive flag, address. Every change in the Audit Log.
- **Minimal Org Admin (Built):** one overview of own Sites (Headcount, Need, paused, pending Offers per Meal Service), Volunteers (Available / on Job), active Jobs map (D27), escalations and Decisions feed, own Impact. Can enter Headcount and pause Offers for any own Site. Member and Site creation stay Designed (seeded, D62).

### D93 · Impact dashboard rules — Decided · Tier: Built
Details in `docs/specs/impact-dashboard.md`. Extends D46, D50–D53, D73.
- **Live city map:** 3D MapLibre (tilted, extruded) with **hotspots** of Meals Served near each area, kept tight (small radius per area), never exact addresses (D27). No Volunteer positions in public.
- **Volunteer live position** stays as D27: only the Donor (pickup leg), the Site In-charge (delivery leg) and the Volunteer's Org Admin (and Platform Admin for support).
- **Journey of a meal:** a recent confirmed Delivery replayed as an animation on the map, from the pickup area to the Site area, with a timeline below (Cooked Time → listed → accepted → picked up → delivered → served). Only the Donor's food photo is public; Hand-over and Split Proof photos never are. Donor shown as Donor Type + area, Site as area. The route is drawn between area centres, not real addresses. Platform Admin can hide a journey.
- **Seed Meal Service times** stay as D92 seed values (user's call after a web check; see site-ops spec notes).

### D94 · Safety Rules v1 build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building food-safety 01–06. Extends D10, D61, D83, D85.
- **On-display unknown** → assumed it was on display + Caution, Reason `ON_DISPLAY_ASSUMED` (worst case, as for other missing data).
- **Exactly at Safe-until** counts as Expired (0 min left). **Exactly 60 min left** is not "< 60 min" (no `LOW_TIME_LEFT`).
- **Cooked Time unknown** is assumed 2 h before the draft was created (`createdAt`), so preview and confirm agree; Reassessment keeps that same assumed time.
- **Unknown Holding State**: one Reason `HOLDING_STATE_ASSUMED {dishes: [...]}` naming every Dish without one. **Food Category** missing or not in the rules → `CATEGORY_ASSUMED {dish}`; explicitly Other → `CATEGORY_OTHER {dish}`.
- **Discard List names** match as words inside the Dish name (case/space-insensitive): scrambled egg(s), egg/anda bhurji, hollandaise, refried beans, plus Hindi forms. Plain "bhurji" (e.g. paneer bhurji) is not on the list.
- **Accepting Safe/Caution food without typing a Reason** records the Reason `ACCEPTED_AS_ASSESSED`, so every Decision in the Audit Log has one (D61) while the API only asks for one on reject and on Unsafe/Expired accept.
- **Decision errors** use the api.md codes: missing reject Reason → `400 REASON_REQUIRED`, bad body or Reason over 200 chars → `400 VALIDATION_FAILED`, Unsafe/Expired without accept + Reason → `422 ACCEPT_REQUIRED`. Time passing counts as Expired even before the Expired flag is set.
- **Clock alerts**: 50 % is measured from confirm time (also after a Reassessment); a 50 % alert that would come after the 15 min one is dropped. Thresholds live in the Safety Rules file (`clockAlerts`). Schedule names are `clock-<listingId>-<kind>`. Each alert is published once (`clockAlertsSent` on the Listing); alerts for an old Safe-until or a closed Listing are skipped.
- **Reassessment** always stores the new snapshot and writes Audit (`SAFE_UNTIL_SHORTENED` or `REASSESSED`) and one `ListingReassessed` event; alerts are rescheduled only when Safe-until moved earlier. The FSSAI Label's "Updated after pickup" shows once Safe-until was shortened.
- **FSSAI Label** Listing ref = last 6 characters of the Listing id; source (Donor name + area) is added when the label is read.

### D95 · Accounts and roles build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building accounts-roles 01–02. Extends D15, D70, D76, D91.
- **Deny codes:** a role that never does an action → `403 WRONG_ROLE` (new code); the right role but not its resource → `403 NOT_YOURS`; header names a role not held (or REMOVED) → `403 ROLE_NOT_HELD`.
- **Suspension** blocks only new actions (create/confirm Listing, answer an Offer, accept a Job, update Headcount) with `403 SUSPENDED`; an Organization not yet Verified gives `403 ORG_NOT_VERIFIED`. Viewing, withdrawing and finishing a running Job stay allowed.
- **Licence rules per Donor Type** (`donor_types.json`): `OWN` (Caterer, Venue, Party Organizer, Restaurant/Hotel), `CATERER` (Function Organizer, D15), `OWN_OR_CATERER` (Religious Place, D70). Field errors come back in `400 VALIDATION_FAILED` `details.fields`; a bad number is `FSSAI_FORMAT_INVALID`.
- **Volunteer training** counts as onboarding: an ACTIVE Volunteer without training is sent to the training screen before the first Claim.
- **Invited role used before setup** → `403 ONBOARDING_REQUIRED` (new code); the app sends the user to that role's setup.
- **Sign-in flow (PWA, no SDK):** the app calls Cognito `SignUp` without a password first; a new email gets the sign-up code, `ConfirmSignUp`'s session then signs in without a second code. A known email (`UsernameExistsException`) gets a `USER_AUTH` + `EMAIL_OTP` code. Trade-off: sign-up reveals whether an email is registered (user enumeration); accepted for the demo, revisit with a server-side start endpoint before production.
- **Code entry** is one 8-digit field with `autocomplete="one-time-code"` (phone autofill, screen readers) instead of 8 boxes. 3 wrong codes lock the field until a new code is sent.
- **User record** is created on the first `GET /me` (Audit `USER_CREATED`); no Cognito trigger. Profile Audit entries list changed field names only, no personal data. `PATCH /me` also takes `lastActiveRole` (must be a held role) so another device can open in the last role.
- **Tokens** live in the device's localStorage (ID token 1 h, refresh 30 days); sign-out revokes the refresh token. **REST CORS** allows any origin (Bearer tokens, no cookies); tighten to the Amplify domain at deploy.

### D96 · Draft Listing build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building speak-to-list 02. Extends D26, D27, D80, D86.
- **Draft edits are not audited.** A draft is the Donor's private working state; `PATCH /listings/{id}` saves without an Audit entry. The log gets `LISTING_CREATED`, then the Verdict and Decision at confirm (D80).
- **`PATCH` / `GET` of a draft** return `{ listing, preview, problems }`: the preview Verdict (null until a Dish exists), and the `validate_for_confirm` problems. A field set to `null` is cleared; unknown fields → `NOT_EDITABLE`. `dishes` replaces the whole list; a known `dishId` is kept.
- **Expired draft** → `404 DRAFT_EXPIRED` (new code), checked on read because DynamoDB TTL deletion can lag. Confirm removes `ttl` so an Open Listing never expires.
- **Confirm problems** → `422 VALIDATION_FAILED` with `details.fields` (same shape as 400), before any Decision is recorded.
- **Photos:** `POST /uploads` kind `PHOTO` only for now (JPEG/WebP/PNG), key `photos/<listingId>/<ulid>.<ext>`, presigned PUT 5 min. `PATCH` checks each key belongs to the Listing, exists and is ≤ 5 MB. The device compresses to ~1600 px JPEG first. The media bucket allows browser `PUT` from any origin (like the API, D95); tighten with it.
- **Idempotency (`POST /listings`, `POST /listings/{id}/confirm`):** an `IDEM#<userId>` item written in the same transaction as the change; a repeat key within 24 h returns the first result (confirm rebuilds it from the stored Listing). A new key on an already-confirmed Listing gets `409 INVALID_TRANSITION`.
- **Who sees the address:** `GET /listings/{id}` shows the full pickup address to the Donor and Platform Admin; others on the Listing see area/city until a Job reveals it (D27).

### D97 · Donor sign-up build details — Decided (our defaults, low-risk, changeable) · Tier: Built
- **One call:** `POST /me/roles/donor` creates the Donor profile and an ACTIVE `DONOR` RoleMembership in one transaction, sets `lastActiveRole`, writes `DONOR_SIGNED_UP`. A second sign-up gets `409 ALREADY_DONOR` (one Donor per account for now; Donor staff stay Designed, D77).
- **Caterer kept only when used:** a Licensed Caterer is stored when the Donor Type needs one, or a Religious Place gives no own number; otherwise dropped.
- **Terms gate:** confirm returns `403 TERMS_UPDATE_REQUIRED` when the Donor's `termsVersion` is not the current one; the review form shows the new terms and "I agree" (`POST /me/terms`), then the Donor confirms again.
- **Address search:** `GET /places/search?q=` and `GET /places/reverse?lat=&lng=` proxy Amazon Location (Esri, India only, `Storage` use since addresses are kept). Without `PLACE_INDEX` (local, tests) a fixed fake list of Delhi places answers, so no Location charges while building. `city` is lower-cased.
- **Map pin:** MapLibre (`maplibre-gl`, loaded only on that step) with a draggable pin; a drag keeps the exact point and refreshes area/city by reverse search. Style from `VITE_MAP_STYLE_URL` (Amazon Location map once deployed), else the free MapLibre demo style locally. The place index lives in the Api stack, not a separate `GeoStack`.

### D98 · Platform Admin status build details — Decided (our defaults, low-risk, changeable) · Tier: Stubbed
- **Statuses:** Donor `ACTIVE | SUSPENDED`; Organization `PENDING | VERIFIED | SUSPENDED`. A Reason is required to suspend (≤ 500 chars) and is shown to the suspended party; every change writes `DONOR_STATUS_CHANGED` / `ORG_STATUS_CHANGED` with from/to state and Reason.
- **Lists by scan:** `GET /admin/{donors|orgs}?status=` scans `PROFILE` items (tens in the demo). Production adds a sparse status index.
- **Where suspension shows:** `GET /me` marks a role `suspended: true` with `statusReason` when its Donor or Organization is suspended; the app shows a banner. New actions get `403 SUSPENDED`; running Jobs may finish (D91).

### D99 · Speak-to-List build details — Decided (our defaults, low-risk, changeable) · Tier: Built
- **Async Turns:** `POST /listings/{id}/voice-turns` saves the Turn and returns `202`. Typed text publishes `IntakeTurnSubmitted`; audio starts a Transcribe job (`hi-IN`/`en-IN`, output `transcribe/`), whose completion event runs the same worker. The worker is idempotent per Turn. A second Turn while one is processing gets `409 TURN_IN_PROGRESS` (unless older than 3 min).
- **Follow-up wording** (superseded by D100): AI writes the question; `config/intake_ai.json` templates per field and language are the fallback. Polly reads it aloud (`tts/`, 30-day expiry). If Polly fails, the text still shows.
- **Conversation context:** extraction gets every Turn so far plus the questions asked, so a short answer ("8 baje") fills only what was asked; `merge_turn` keeps Donor edits.
- **Clock times:** the model returns `HH:MM` as said; it becomes the latest such time in IST not after now.
- **Fakes by default:** Bedrock, Polly and Transcribe run only with `INTAKE_AI=aws` (set by infra); locally a keyword fixture stands in. Model ids in config are to be verified on first deploy.
- **Polling first on the client:** the capture screen polls `GET /listings/{id}` (`intake.status`) every 1.5 s; the worker also pushes `listing.*` to Listing subscribers.
- **Transcripts on confirm:** one `TRANSCRIPT_RECORDED` Audit entry with every Turn transcript, in the confirm transaction.

### D100 · Follow-up Questions: 5 rounds, AI-written, ask about unsure fields — Decided (user, 2026-12-18) · Tier: Built
Changes D86 and D99.
- **Up to 5 rounds** (was 3), `config/intake.json` `maxRounds`. Skip still opens the form at once.
- **Ask what is needed or unsure:** first missing or vague key fields, then key fields the AI heard with confidence under 70% (asked to confirm or correct what was heard). Unsure fields stay highlighted "Please check" on the form. Non-key fields are only highlighted.
- **AI writes the question** from the whole conversation (Bedrock main model, text only, `questionPrompt` in `config/intake_ai.json`), in Hindi (Devanagari, for Polly) or English, covering at most 2 fields. Bad or empty output, or a model error, falls back to the config wording. Each call is logged with the model id.
- **Capture screen** also gets photo slots (1–5), a sound-level meter while recording, and Cancel during upload.
- **Confirm once:** an unsure field is asked at most once; after that it stays flagged only. Extraction also reads per-Dish allergens and "pickup till 11" (window end, next such time in IST). A Skip during processing wins: late results fill fields but keep REVIEW.

### D101 · Meal Service rules build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building site-ops 01. Extends D92.
- **Times are India time (IST)**; a window's end is exclusive (Dinner 19:00–01:00 ends at 01:00 sharp).
- **"Next Meal Service day"** for the auto-resume of "Pause Offers" = the first Meal Service of the day after the current Meal Service day, where the current day is the date of the last Meal Service that has started (paused at 02:00 after Dinner of 18 Dec → resumes at Dinner of 19 Dec). A Site with no Meal Services resumes after 24 h.
- **Estimated Need** rounds down (capacity 55 → 38). Headcount 0 is a real value, not missing.
- **"Before Safe-until − 30 min"** is strict: a Meal Service starting exactly then is not a target.
- **Meal Service validation:** rejects overlaps (also across midnight), empty windows (start = end) and duplicate ids. Back-to-back windows (15:00 end, 15:00 start) are fine.

### D102 · Matching build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building matching-offers. Extends D21, D87, D92.
- **Match Rules** in `config/match_rules_v1.json` (weights, radius, buffers, split limits, reply window); every Share stores the version.
- **Diet filter:** a Dish fits a Site when the Dish's Diet is in the Site's accepted Diets list (a VEG-only Site lists `JAIN` too if it takes Jain food).
- **Needs reheating** = any Dish (or the Listing default) is Chilled; such food goes only to Sites that can reheat.
- **Radius** is checked on the route distance pickup → Site.
- **Arrival exactly at Safe-until** is excluded; exactly at Safe-until − 30 min is Caution.
- **Caution ranking:** all Caution Sites rank after all non-Caution Sites, then by Match Score, then Site id (ties stay deterministic).
- **Scaling:** a factor equal across all candidates scales to 1 for each. Scores rounded to 4 decimals.
- **Outside meal times:** Need is taken for the next Meal Service after arrival.

---

### D103 · Jobs build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Details in `docs/specs/jobs-tracking.md`. Extends D27, D74, D75, D88, D89; ADR 0005.
- **Job Rules** in `config/job_rules_v1.json`: min Claim 10 Plates, re-alert every 5 min / 15 % of time left / floor 1 min, Expected Arrival recompute every 2 min, position "last seen" after 60 s. Serve buffer comes from Match Rules.
- **Claim needs:** hygiene training (`403 TRAINING_REQUIRED`), Availability on (`403 NOT_AVAILABLE`), and no other active Job (`409 ACTIVE_JOB_EXISTS`; multi-drop is Designed, D74). Race: optimistic lock on the Share version + expected `platesUnclaimed`; the loser re-reads and gets `409 PLATES_ALREADY_CLAIMED`.
- **Addresses (D27):** exact pickup address and Site name + location go only to the Job's own Volunteer while the Job is active; everyone else sees areas.
- **Live Tracking:** positions accepted on the pickup leg (Assigned after Start trip) and the delivery leg (Picked Up); refused before Start trip and from Hand-over (`409 TRACKING_OFF`). Latest position kept on the Job without an Audit entry (not a state change); positions are not domain events (cost). Watchers poll `GET /listings/{id}/jobs`, `GET /sites/{siteId}/jobs`, `GET /jobs/{id}/position` every 5 s until the Notifier pushes `job.position`. `simulated: true` from the simulator shows "Simulated".
- **Alerts** are `ShareNeedsVolunteers` events (recipients = Available Volunteers of the Site's Org) + `VOLUNTEERS_ALERTED` Audit; the Notifier turns them into pushes.
- **Pickup:** all 5 checklist answers required (Yes/No); Reassessment runs before the Decision; a reject never needs Split Proof. The last Job ending → Share Completed → Listing Closed → `matching.cancel_clock`.
- **Split Proof:** any Job of the Listing may be first until proof (or a cannot-photograph Reason) exists; ratios are the Share's Indivisible Dish ratios. Photos upload via `POST /uploads {kind: SPLIT_PROOF|HANDOVER, jobId}`.
### D104 · Delivery and Site Outcome build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building jobs-tracking 08–10. Extends D46, D53, D75, D89, D92, D103.
- **Hand-over** needs a photo or, like Split Proof, "Can't take photo" + Reason, so a broken camera never strands the Volunteer at the Site. Live Tracking stops at Hand-over. One `HandoverNotConfirmed` reminder 10 min later if still not confirmed.
- **Delivery** is the Site In-charge's Decision (step `DELIVERY`; Expired needs "I accept" + Reason). Accept → Delivered with `platesDelivered` = actual Plates (else claimed) and the Meal Service it counts for (D92); reject → Discarded. Only `JobDelivered` counts as Meals Served.
- **Discard** (`JOB_DISCARD`): only the Volunteer while Picked Up. On arrival the Site In-charge rejects through the Delivery Decision, so a `DELIVERY` Decision is always recorded.
- **Site Outcome:** `SERVED`, `PARTLY_SERVED` (with `platesServed`) or `DISCARDED`; anything short of all served needs a Reason; recorded once. Reminders at Safe-until (if still ahead) and 09:00 IST the day after Delivery, as Job timers that re-check state. Until recorded the Job shows `NOT_RECORDED`; Impact counts Served only from `SiteOutcomeRecorded`.
- **Org Admin map:** `GET /orgs/{orgId}/active-jobs` (`ORG_JOBS_VIEW`: Org Admin own Org, Platform Admin) lists own Sites and active Jobs with leg, position and Expected Arrival; polled every 5 s until the Notifier pushes positions.
- Reminder timings live in `job_rules_v1` (`handoverReminderMinutes`, `outcomeReminderHourIst`).

### D105 · Notifications build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building notifications 01–06. Extends D6, D34, D61, D90.
- **Recipients** live only in `domain/notifications.py` (spec table v1). The person who caused an event is not notified of it. One notification per person per event; action-needed wins if a person is in two rows.
- **Action-needed ⇔ email + push.** Re-alerts, Site Outcome reminders and info rows are in-app only.
- **Dedupe key** `<type>#<entity>#<userId>`; entity is the event id for alerts that may repeat on the same entity (Matching exhausted after Keep trying, Safe-until shortened, Arrival Caution, Claim/release), the Audit Entry id for Decisions, `<shareId>#<round>` for Volunteer re-alerts and `<jobId>#<n>` for outcome reminders.
- **Close-on-act** by close key (`SHARE#`, `JOB#`, `LST#`): Share answered/cancelled closes Offer alerts; last Claim (`platesUnclaimed` 0) or Share cancel closes Volunteer alerts; new Offer, Remainder discard, withdraw or close closes "No Site left"; Delivery or discard closes "Hand-over not confirmed"; recorded outcome closes outcome reminders; Listing end closes 15-min / passed clock alerts.
- **Current holder** per Job: Donor while any portion is not picked up (Assigned Job, unclaimed Plates on a live Share, or nothing picked up yet), Volunteer while Picked Up, Site In-charge after Hand-over. Discarded → nobody.
- **`JobDiscarded`** (not in the spec table) is told to the Donor, Site In-charge, Volunteer and Org Admin, as a reject Decision (D61).
- Headcount reminder (D92) has no event yet (site-ops); no row until it exists.
- **Email** (D81): Notifier → SQS outbox (no email address in it) → sender Lambda → one SNS topic; each user's email subscription filters on `userId`. 3 failed receives → DLQ + alarm. SNS subjects must be ASCII, so non-ASCII (Hindi) titles use the subject "AnnaSetu: action needed" and lead the body instead. Templates for email and push: `notification_templates_v1` (versioned config). Deep links use `APP_URL` (CDK context `appUrl`).
- **Web Push** (D90): VAPID keys in the `VapidKeys` secret (`publicKey`, `privateKey`, `subject`); push stays off (logged) until `pywebpush` is installed and the secret is set. One subscription per browser endpoint (`sha256(endpoint)` id); sign-out deletes this device's. The prompt shows only on the Offer inbox and when Availability is on; "Not now" is remembered per device.
- **Prefs**: `PUT /me/notification-prefs` needs both `email` and `push` booleans; audited with the values only.
- **Deep links**: `?role=` is applied in `RequireAuth` (held ACTIVE/SUSPENDED role → switch, then strip the param; else a safe message, the screen is not opened). Sign-in returns to the in-app path the person was going to.

### D106 · Live screen updates: ids-only pushes — Decided (our defaults, low-risk, changeable) · Tier: Built
Extends D64, D27.
- A `LiveUpdates` Lambda on the same events as the Notifier pushes `listing.changed` to the Listing's subscribers and `job.changed` to the Job's (when the entity isn't the Listing). Each position post does the same from the Jobs API.
- Messages carry ids and the event type only; screens refetch over REST, which applies need-to-know (D27). Subscriptions are already authorized at subscribe time.
- Screens: Donor progress and tracking watch the Listing; Offer inbox and Volunteer home refetch on inbox notifications; Site tracking and the Org map also watch each listed Job. The 5 s poll stays while the socket is down; the Org map sweeps for new Jobs every 30 s while live.
- No idempotency store: a repeated push only causes one extra refetch.

### D107 · Site operations build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building site-ops 02–06. Extends D92, D101.
- **Site home "today"** = the Meal Service day of the Meal Service in progress, else the next one (00:30 after Dinner 19:00–01:00 still shows that Dinner). Each row carries yesterday's Headcount for "Same as yesterday".
- **Headcount** is a whole number 0–5000, settable from yesterday to 7 days ahead; changing it later in the evening just overwrites (audited each time).
- **Site settings fields:** Site In-charge only `storagePlates`; anything else → `403 FIELD_NOT_ALLOWED` with the fields. Org Admin also `mealServices` (new ones get an id from the server), `diets`, `canReheat`, `sensitive`, `exactAddress`, `location` (inside India). Unknown fields → `400`.
- **Audit:** an Org Admin acting for a Site is recorded with `evidence.onBehalfOfSite`. Settings changes record which fields changed with before/after values, except the exact address and location (only "changed"), so the Audit Log never copies where vulnerable people sleep (D27).
- **Delivery counter:** a `DeliveryCounter` consumer on `JobDelivered` adds the Job's actual Plates to the Meal Service jobs-tracking stamped on the Job. Besides the event-id check, the Headcount record keeps `countedJobs`, so a replayed Delivery under a new event id still counts once. A Site without Meal Services is skipped.
- **Headcount reminders:** a daily EventBridge Scheduler cron (00:05 IST) plans one-time timers `headcountReminderHoursBefore` (2 h, Match Rules) before each Meal Service starting that IST day; times already past are skipped. The timer re-checks Headcount (0 counts as set) and writes a `HCREMIND#<date>#<mealServiceId>` marker so a repeated timer sends nothing. `HeadcountMissing` → Notifier → `HEADCOUNT_REMINDER`, in-app only, to that Site's In-charges (D90). Timer names are `hc-<sha1>` (64-char limit). It doesn't close itself when Headcount is set later (small, stays in the inbox).
- **Org overview:** the "escalations and Decisions feed" is the Org Admin's own latest 20 notifications for that role (the recipients table already sends them Decisions, discards, Split Proof problems). Volunteers show `ON_JOB` (on an active Job of the Org), `AVAILABLE` or `OFF`, with name when set. The Organization part is cached 15 s per Lambda container; the feed isn't. Acting for a Site opens that Site's home (`/site/{siteId}`), labelled "on behalf of", reusing the Headcount and pause routes. Impact summary waits for impact-dashboard (D93).
- **Seed (site-ops 06):** Meal Services come from `mealServiceTemplates` in `data/seed/world.json` by each Site's `kind`. All six seeded DUSIB Sites are night shelters (Dinner 19:00–01:00); the community-kitchen template (Lunch 12:00–15:00, Dinner 19:00–22:00) is kept for real kitchens but no seeded Site uses it, since calling a DUSIB shelter a kitchen would be false. Demo Headcounts go on `--demo-date` (IST, default today); Dwarka Site 1 is left empty (estimated Need) with yesterday's number for "Same as yesterday". A re-run resets that day's Plates received to 0.
- **Resume** of an unpaused Site is a no-op; a pause can carry an optional Reason (≤ 500 chars). Auto-resume needs no job: matching compares `offersPausedUntil` with now.

### D108 · Impact dashboard build details — Decided (our defaults, low-risk, changeable) · Tier: Built
Made while building impact-dashboard 01–07. Extends D46, D51, D53, D73, D93.
- **Aggregator** subscribes to domain events on the bus (ADR 0001), not raw DynamoDB Streams: `ListingConfirmed`, `JobDelivered`, `SiteOutcomeRecorded`, `JobDiscarded`, `RemainderDiscarded`, `DecisionMade`. Each event's counters (atomic `ADD`) and an `EVT#<eventId>` marker go in one Stats transaction, so an event counts exactly once even after a half-failed write.
- **Counting:** Meals Served, Plates delivered and estimated kg on the Delivery day; a Site Outcome moves Plates from "not recorded" to served / discarded on the Delivery's day (so a day's funnel adds up). Meal Service scope uses the Meal Service date (D92). Rejections are counted from `DecisionMade` (`STEP:reason`), discards from `JobDiscarded`, `RemainderDiscarded` and partly-served outcomes; both count events, not Plates. Free-text Reasons are lower-cased and cut to 40 chars; codes stay as given.
- **Scopes:** city, area, Site, Meal Service, Donor, Org and a new `VOL#<userId>` (Volunteer summary). Areas come from `config/impact_rules_v1.json` (18 Delhi localities, approximate public centres, alias match on the free-text area); an unknown area still counts in the city total but gets no hotspot or hunger-gap row.
- **Estimated kg:** stated kg or litres (1 L ≈ 1 kg) shared by Plates, else Plates × grams per Plate from `intake.json` (one source, D48).
- **Hunger gap:** Headcount records of the period (entered, or created by the delivery counter); no Headcount → capacity × 0.7 (D87). Days without any record are not shown, so winter does not show weeks before launch as 0 % fed.
- **Hotspots:** area centre moved by a stable hash-based offset ≤ 300 m, 300 m radius, map max zoom 13. **Journey route**: see D109 (supersedes the straight line). Journeys come from a `JOURNEYS#delhi` index written in the aggregator's transaction; newest unhidden one within 7 days; the photo is a presigned GET of the Donor's first food photo only.
- **Caching:** `Cache-Control: public, max-age=60` plus a 60 s per-Lambda cache; no paid API Gateway cache. A journey hide shows within ~60 s.
- **Role views:** `/impact/me` returns tiles + funnel counts for the active role's scope, Donor Listing outcomes (latest 10), Org per-Site / Meal Service table and Headcount trend, Platform Admin fairness by area. Safety numbers only from `/admin/safety-metrics` (D51); per-accept "who and why" stays in the Audit Log.
- **Infra:** REST integrations use one invoke permission per Lambda for the whole API and none for console test-invoke, to stay under CloudFormation's 500-resource stack cap (Api stack now 431). New features should go in a new stack.



### D109 · Journey replay follows the real road, ends trimmed — Decided (user, 2026-12-19) · Tier: Built
- The public journey shows the real road route from the exact pickup to the exact Site (Amazon Location Routes v2 `CalculateRoutes`), with **300 m cut off each end** (`journeyRouteTrimMeters`), so neither the Donor's pickup spot nor the Site's address (D27, sensitive shelters) can be read from it.
- Computed once per Delivery in the Impact aggregator, stored trimmed in the `JOURNEYS` index; the raw ends are never stored. Routes shorter than ~600 m, missing points or a failed call fall back to the line between area centres (`routeKind: AREA`).
- Cost: one route call per Delivery (a rare duplicate event can make a second). It is a planned route, not the Volunteer's GPS path.
### D110 · Credit guard: daily caps on paid AWS calls + budget alerts — Decided (our defaults, user asked 2026-12-19) · Tier: Built
Stops the AWS bill from running away (credits must last; signup is public).
- **Hard stop in code:** every paid call is counted per IST day in the core table (`SPEND#<meter>#<date>`, atomic, TTL 3 days). Past a cap the call is not made and the existing fallback runs. Caps in `config/spend_limits_v1.json` (a data edit to change):

| Meter | Daily cap | Past the cap |
|---|---|---|
| Bedrock main (Haiku) | 300 calls | Donor fills the form (FILL_IN_MYSELF) |
| Bedrock fallback (Opus) | 40 calls | same |
| Transcribe | 60 jobs | 429 DAILY_LIMIT_REACHED, fill the form |
| Polly | 300 calls | question shown as text only |
| Routes matrix | 3000 elements | straight-line estimate (marked estimated) |
| Road routes (journey) | 500 | journey keeps the area line |
| Places search | 1000 | no suggestions, type the address |
| Voice Turns per user | 25 | 429 DAILY_LIMIT_REACHED |

- A paid meter with no cap is refused (cap 0), so a new paid call must get a cap first.
- **Worst case** ≈ USD 12/day if every cap is hit. Prices are estimates; check the AWS pricing page after deploy.
- **Alerts:** AWS Budget (Cost stack), monthly USD 50 by default, email at 50%, 80%, 100% actual and 100% forecast, counted before credits. Email given at deploy (`-c budgetEmail=…`), never committed. Budgets only alert; the caps are the stop.
- Already there: API Gateway throttling 50 req/s (burst 100), Bedrock maxTokens 800/120, at most 5 Follow-up rounds (D100).
- Not covered: DynamoDB, Lambda, S3, SNS, Cognito, Amplify (pay-per-use, small at demo volume; the budget alert watches them).
### D111 · Demo AI providers: browser speech + Gemini Flash — Decided (user, 2026-12-20) · Tier: Built
Why: the AWS account (Free plan) cannot use Bedrock (quota 0, NOT_AUTHORIZED; support refused) and Transcribe (blocked by a service control policy). Polly and Location work.
- **Voice → text in the browser** with the Web Speech API (`hi-IN` / `en-IN` from the app language, words shown as heard, auto-stop at 2:00). The page sends a **text** Turn. Recording + upload + Transcribe stays behind `VITE_VOICE_UPLOAD=on` (off). No Web Speech (e.g. Firefox) → "Type instead".
- **Form extraction and Follow-up Questions via Google Gemini** (free tier, AI Studio key): `gemini-3.8-flash` main and question model, `gemini-3.5-flash-lite` fallback. REST `generateContent` with stdlib `urllib` (no new package), JSON output, photos as inline data, 20 s timeout, key in the `x-goog-api-key` header.
- **Demo-only exception to D63:** Donor text and photos leave India, and the free tier may use them to improve Google's models. Production returns to Bedrock in `ap-south-1`.
- **Switch by config:** `config/intake_ai.json` `provider` = `gemini` | `bedrock` (model ids per provider). Bedrock and Transcribe code stay; their IAM grants and the Transcribe rule are created only when provider is `bedrock`. Polly stays for the spoken question.
- **Key:** Secrets Manager secret `GeminiApiKey` (placeholder at deploy; the user sets it), `GEMINI_SECRET_ARN` env, read once per Lambda container, never logged or committed.
- **On any Gemini error:** main → fallback model → keyword filler (rule-based) → "Fill in myself". A failed question uses the config wording.
- **Data outside India:** user confirmed on 2026-12-20 that sending Donor text and photos to Google is OK for the demo only.
- **Credit guard (D110):** `gemini` meter, 500 calls/day (protects the free quota). Per-user `voice_turns` (25/day) counts text Turns too.

### D112 · UI/UX redesign: kits, Zomato-style patterns, winter effect — Decided (kits, inspiration, winter scope: user 2026-12-20; tokens and details: our defaults, changeable) · Tier: Designed (docs; build next)
Details in `docs/design/design.md` and `docs/design/screens/`. Extends D52, D56, D57, D66, D68.
- **Target:** phone first (390×844) for the demo video; desktop second.
- **Kits:** Material 3 for mobile UI, Untitled UI for desktop UI (as D56). **Charts and diagrams:** Carbon data-vis rules on mobile, Untitled UI on desktop (changes D56, ADR 0006). One shared token set in `frontend/src/design/`. No kit package installed without asking.
- **Inspiration:** Zomato's skeletons and feel only (home feed of cards, role-aware bottom nav, status timelines, live map + bottom sheet, sticky action bar, quick actions). Never its brand, logo, colours, names or assets.
- **Brand tokens:** winter indigo `#1F4E8C` + saffron `#C2571A`, light theme only; Verdict colours unchanged in meaning, always icon + label.
- **Navigation:** 3–5 bottom tabs per active role (replaces the 10-item nav).
- **Winter effect:** only Splash, Landing, Sign-in (optional, off, on the public dashboard header). Canvas + CSS, no library, 3 depth layers, ≤ 140 flakes on phone, pauses when hidden, static under reduced motion, toggle saved locally. Realistic soft flakes replace D57's pixel style for now; **to match the user's reference image and site when shared**.
- **New screens in the redesign:** Splash, public Landing, Donor home (feed). The rest restyle existing screens.

### D113 · Warm sage palette and listing-form fixes — Decided (palette, skip BoardUI: user 2026-12-20; AA tweaks and copy: our defaults) · Tier: Built
Changes D112's brand tokens.
- **Palette:** Warm Alabaster `#F9F8F6` canvas, Soft Oatmeal `#F1EFEA` cards with hairline `#E5E2DC` borders instead of shadows, Deep Charcoal `#2C2E2D` text. Muted Sage `#6B8E78` is the one accent, deepened to `#557662` for buttons/links and Muted Slate to `#656966` so text passes WCAG AA. Charts and maps use a sage scale; "lost" stays plum.
- **BoardUI not adopted:** it needs Tailwind v4 and a rebuild of every screen; too risky on submission day. Its look (thin borders, soft cards, pills) is matched with our own tokens.
- **Listing form:** "Can't be split" checkbox becomes a labelled switch "Keep this dish together" with a one-line explanation. Confirm row sits at the end of the form, not floating.
- **Speech language:** the donor picks हिन्दी/Hinglish or English above the mic (default Hindi, saved on the device), separate from the app language. Hindi speech through the English recogniser was garbling text.

## Open questions
- ShareFood guidance pages (sharefood.fssai.gov.in) not read: site unreachable from here.

## Sources
- Gazette, Surplus Food Regulations 2019: https://www.fssai.gov.in/upload/uploadfiles/files/Gazette_Notification_Surplus_Food_06_08_2019.pdf
- Licensing & Registration Regs compendium v3 (04.12.2026), Sch 4 Part V: https://www.fssai.gov.in/docs/food-law/regulations/Comp_Licensing_Registration_Version_III_04_12_2026.pdf
- FSSAI Licensing FAQ 2021 (Q76, licence number format): https://fssai.gov.in/upload/uploadfiles/files/FAQs_Licensing_Registration_01_10_2021.pdf
- FoSCoS business eligibility list (01.04.2026): https://foscos.fssai.gov.in/assets/docs/Revised_2ndApril2026KindofBusinessEligibility.pdf
- FSSAI press release, Surplus Food Regulations 2019: https://www.fssai.gov.in/upload/uploadfiles/files/Press_Release_Gazette_Notification_Surplus_Food_06_08_2019.pdf
- FSSAI 2017 draft, Surplus Food: https://mail.fssai.gov.in/upload/uploadfiles/files/Draft_Notice_Comments_Surplus_Food_20_06_2017.pdf
- FSSAI ShareFood guidance (could not open): https://sharefood.fssai.gov.in/guidance-for-row-food.html
- FSSAI Basic Catering (FoSTaC): https://fostac.fssai.gov.in/doc/Basic%20Catering%20English.pdf
- FSSAI news, surplus food agencies must register (HT, 27 Aug 2019): https://www.fssai.gov.in/upload/media/FSSAI_News_Surplus_HT_27_08_2019.pdf
- FSSAI compliance extension: https://fssai.gov.in/upload/media/FSSAI_News_Compliance_FNB_06_07_2020.pdf
- S.S. Rana, FSSAI food donation regulations: https://ssrana.in/articles/fssai-food-donation-regulations/
- NGO Darpan: https://ngodarpan.gov.in
- ClearTax, NGO Darpan documents: https://cleartax.in/s/ngo-darpan-registration
- Moneylife, "The Method behind the Tukaram Mundhe Effect" (26 Oct 2026): https://www.moneylife.in/article/the-method-behind-the-tukaram-mundhe-effect/82026.html
