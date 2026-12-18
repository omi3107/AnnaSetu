# Personas & Roles

Who uses AnnaSetu, what they need, and what each role may see and do.
Terms follow [GLOSSARY.md](../GLOSSARY.md). Decisions are cited as D-numbers from [DECISIONS.md](../DECISIONS.md).
Tiers: **Built** · **Stubbed** · **Designed** (D58).

> **Persona sketches are assumptions**, written to guide design, not taken from user research. Names are made up. Facts about rules and roles come from DECISIONS.md.

---

## 1. Role map

```
Donor side                         Receiving side
──────────                         ──────────────
Donor (one of 6 Donor Types)       Organization (Verified)
                                    ├── Org Admin
                                    ├── Site ── Site In-charge
                                    └── Volunteer
Platform side
─────────────
Platform Admin
Public viewer (no login)
```

| Role | Belongs to | Login | Tier |
|---|---|---|---|
| Donor | Itself (a licensed food business or institution) | Yes | Built |
| Site In-charge | One Site of one Organization | Yes | Built |
| Volunteer | One Organization (D12) | Yes | Built (training Stubbed, D20) |
| Org Admin | One Organization | Yes | Built: minimal (see §2.4) |
| Platform Admin | AnnaSetu | Yes | Stubbed (see §2.5) |
| Public viewer | — | No (D50) | Built |

One account can hold several roles, with a role switcher. Each role has its own sign-up path and requirements (D76):

| Role | How they join | Must provide |
|---|---|---|
| Donor | Self sign-up | Donor Type, business name, FSSAI number or Licensed Caterer, pickup address, accept T&C |
| Org Admin | Self sign-up → registers Organization | Org details; documents Designed (seeded Verified for demo) |
| Site In-charge | Invited by Org Admin to a Site | Name, phone/email |
| Volunteer | Invited by Org Admin | Name, phone/email, vehicle + carrying capacity, hygiene training |
| Platform Admin | Created internally | — |
| Public viewer | No account | — |

Demo: all accounts seeded (D62). Donor sign-up Built; other sign-up screens Designed. Donor staff members: Designed (D77).

---

## 2. Personas

### 2.1 Donor — primary persona
**Sketch (assumption):** *Rajesh, 45, runs a wedding catering business in East Delhi.* Peak wedding season: 3–4 functions a night. After dinner service, 100–400 plates are left. He is standing in a busy kitchen at 11 pm, hands full, on an Android phone. Most comfortable in Hinglish.

| | |
|---|---|
| **Goal** | Get rid of good surplus fast, safely, without legal trouble or extra staff time |
| **Pains** | No time to type forms; doesn't know which Site needs food; worried about blame if someone falls ill; food is often thrown away by default |
| **Donor Types (D45)** | Caterer · Venue · Function Organizer · Religious Place · Party Organizer · Restaurant/Hotel. Configurable list |
| **Licence rule** | Own FSSAI number, or name a Licensed Caterer: required for Function Organizer (D15) and Religious Place without own number (D70). Stubbed: format check only |
| **Does** | Speak-to-List with ≥1 photo (D26, D28) · answers Follow-up Questions (D32) · confirms the AI-filled form · reads the Verdict and decides: fix, confirm or withdraw (D6) · marks Indivisible Dishes (D74) · hands food to Volunteers · sees own Impact |
| **Decisions** | Confirm or withdraw a Listing; reduce Plates; keep trying or Discard when no Site is reachable (D23, D75) |
| **Sees on map (D27)** | Own pickup point; Volunteer live location only during their pickup |
| **Tier** | Built. Pre-Pledge (D40–D44) and impact card (D49) Designed |

**Needs from design:** voice-first, one-hand use, big buttons, works on a slow network, Hindi/English, few steps from "open app" to "listed". Voice states always visible (D66).

### 2.2 Site In-charge
**Sketch (assumption):** *Sunita, 38, runs a DUSIB night shelter in Shahdara for an NGO.* Headcount changes nightly with the cold. Shares one phone with the shelter team; checks it between tasks.

| | |
|---|---|
| **Goal** | Feed people at each Meal Service with safe food; know what's coming and when |
| **Pains** | Food arrives unannounced, or too much / wrong Diet; can't tell if it's still safe; no time for long calls |
| **Does** | Keeps Headcount updated · receives Offers with Match Reason, Verdict and Spoilage Clock · accepts (maybe fewer Plates, D74) or rejects with Reason · tracks the incoming Volunteer · confirms Delivery · records Site Outcome: Served or Discarded (D75) |
| **Decisions** | Accept / reject Offer; confirm Delivery; serve or Discard. Accepting Unsafe or Expired food needs explicit "I accept" + Reason (D10) |
| **Sees on map (D27)** | Own Site; incoming Volunteer during delivery |
| **Tier** | Built |

**Needs from design:** decide an Offer in one screen within the reply window (default 10 min, D22); clear Verdict + Reasons in plain words; works on a shared phone.

### 2.3 Volunteer
**Sketch (assumption):** *Arjun, 22, college student, volunteers evenings with a food NGO.* Rides a scooter. Uses Google Maps daily. Wants clear instructions, not paperwork.

| | |
|---|---|
| **Goal** | Pick up and deliver quickly and safely; know exactly where to go |
| **Pains** | Unclear pickup spot; waiting at venues; carrying more than the scooter fits; cold nights |
| **Does** | Completes hygiene training once (D20, Stubbed) · toggles Availability (D25) · accepts a Job · follows route · fills Pickup Checklist and decides (D6) · divides an Indivisible Dish and uploads Split Proof if first to arrive (D74) · shares live location only while on a Job (D27, D39) · records Hand-over with photo (D75) |
| **Decisions** | Pick up or reject at pickup, with Reason |
| **Vehicle** | Scooter or car; sets carrying capacity (D24, D74). Truck routing unsupported in India (D64) |
| **Sees on map (D27)** | Pickup + Site of accepted Job only; Sensitive Site address shown only after accepting |
| **Tier** | Built. Demo: simulator + one real phone (D39). Late reassign Designed (D37) |

**Needs from design:** big map, one-tap navigation, checklist usable with gloves/one hand, clear "what next" at every step.

### 2.4 Org Admin
**Sketch (assumption):** *Farah, 34, programme manager at an NGO running 2 Sites (night shelters).* Desktop in office by day, phone at night.

| | |
|---|---|
| **Goal** | Keep the org's Sites fed and Volunteers organized; keep the org Verified |
| **Pains** | Chasing volunteers by phone; no view of what was delivered; paperwork for verification |
| **Built (minimal)** | Sees own Sites, Volunteers and active Jobs on a map (D27) · receives Escalations (no Volunteer accepts, receipt not confirmed, D34) · notified of every accept/reject on own Jobs (D61) · sees own Impact (D46) |
| **Designed** | Register Organization and upload documents (D13, D16) · invite/remove members · manage Sites and Volunteers in-app (seeded for demo, D62) · handle Complaints (D38) |
| **Sees on map (D27)** | Own org's Sites, Volunteers, active deliveries |
| **Tier** | Built (minimal) / Designed (rest) |

### 2.5 Platform Admin
AnnaSetu staff. Not a persona sketch: internal role.

| | |
|---|---|
| **Goal** | Keep the network trustworthy and safe |
| **Stubbed** | Seeded account. Orgs are seeded as Verified (D13, D14). Receives alerts: Unsafe/Expired food accepted (D61), receipt not confirmed at last step (D34) |
| **Designed** | Verification screen with AI report (D16) · safety metrics dashboard (D46, D51) · Complaint handling (D38) · support view of all data |
| **Sees on map (D27)** | All (support) |

### 2.6 Public viewer
Anyone, no login (D50). Journalists, donors-to-be, judges.

| | |
|---|---|
| **Sees** | City-level totals: Meals Served, estimated kg (D73), "% served within safe time" (D51), the 5 Impact views (D53). No addresses, no names |
| **Needs** | Plain words, big numbers, Hindi/English toggle, colour-blind safe (D52) |
| **Tier** | Built |

---

## 3. Permissions (enforced server-side, D27)

| Action | Donor | Site In-charge | Volunteer | Org Admin | Platform Admin | Public |
|---|---|---|---|---|---|---|
| Create / confirm / withdraw Listing | Own | — | — | — | — | — |
| See Listing details | Own | When offered / accepted | Own Job | Own org's Jobs | All | — |
| Accept / reject Offer | — | Own Site | — | Designed: on behalf of Site (D78) | — | — |
| Update Headcount | — | Own Site | — | Own Sites | — | — |
| Accept Job | — | — | Own org, when Available | — | — | — |
| Pickup Checklist + decide | — | — | Own Job | — | — | — |
| Hand-over | — | — | Own Job | — | — | — |
| Confirm Delivery + Site Outcome | — | Own Site | — | — | — | — |
| Toggle Availability | — | — | Self | — | — | — |
| Verify Organization | — | — | — | — | Designed | — |
| See Audit Log | Own Listings | Own Site's Jobs | Own Jobs | Own org | All | — |
| See Impact | Own | Own Site | — | Own org | All + safety | City totals |

---

## 4. Notifications (D35: in-app + email; D61; D34)

| Event | Donor | Site In-charge | Volunteer | Org Admin | Platform Admin |
|---|---|---|---|---|---|
| Any accept / reject Decision on the Listing | ✓ | ✓ | ✓ (assigned) | ✓ | — |
| Unsafe or Expired food accepted | ✓ | ✓ | ✓ | ✓ | ✓ |
| New Offer | — | ✓ | — | — | — |
| Offer not answered (D34) | step 3 | reminder | — | — | — |
| New Job to pick up | — | — | ✓ (Available, own org) | — | — |
| No Volunteer accepts (D34) | — | — | more Volunteers | step 2 | — |
| Spoilage Clock 50% / 15 min / passed (D34) | ✓ | ✓ | ✓ | — | — |
| Volunteer on the way / near | ✓ (pickup) | ✓ (delivery) | — | — | — |
| Hand-over not confirmed (D34) | — | reminder | — | step 2 | step 3 |
| Delivery confirmed | ✓ | — | ✓ | ✓ | — |

Who is current holder for clock alerts: Donor until pickup, Volunteer in transit, Site after Hand-over (D6).

---

## 5. Context assumptions (to confirm with real users later)
- Donors and Volunteers mostly on Android phones, sometimes slow mobile data at venues.
- Site In-charges may share one phone per Site.
- Org Admins use desktop by day.
- Hindi and English UI; Hinglish voice (D29).
- Night use is common (wedding dinners end late), but the app works all day (D3).

## 6. Open questions
- None right now. (Multi-role D76, Donor staff D77, on-behalf accept D78 resolved.)
