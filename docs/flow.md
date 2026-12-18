# App Flow & Story

How food moves through AnnaSetu, end to end, and what each person sees.
Terms: [GLOSSARY.md](../GLOSSARY.md). Roles: [personas.md](personas.md). Decisions: [DECISIONS.md](../DECISIONS.md).
Tiers: **Built** · **Stubbed** · **Designed** (D58). Times, Plates and Site names below are **illustrative examples**, not engine output.

---

## 1. The story (demo path, D59)

**Saturday, 11:00 pm, a winter wedding in East Delhi.** Dinner is over. Rajesh, the caterer, has about 300 Plates left: dal makhani, jeera rice, paneer, and one handi of kheer.

1. **List by voice.** He taps the mic and says in Hinglish: *"300 plate bacha hai — dal makhani, jeera rice, paneer, aur ek handi kheer."* He adds a photo.
2. **AI fills the form, asks one thing.** The form fills itself: Dishes, Food Categories, Diet (veg), 300 Plates. Cooked Time is missing, so the app asks aloud: *"Khana kab bana tha?"* He answers: *"Saade aath baje, abhi garam rakha hai."* → Cooked Time 8:30 pm, Holding State Hot. He marks the kheer as an Indivisible Dish and confirms.
3. **Verdict and Spoilage Clock.** The Safety Rules return a Verdict with Reasons and a Safe-until; the Spoilage Clock starts. The FSSAI Label is generated.
4. **Matching.** The app plans two Shares from Need: 150 Plates → Shahdara Site 1, 150 Plates → Seelampur Site 2. Each Offer shows a Match Reason (e.g. "3.2 km, 150 waiting, 2 h to spare").
5. **Site accepts.** Sunita (Site In-charge, Shahdara Site 1) sees the Offer, Verdict and clock, and taps **I accept**. Everyone on the Listing is notified.
6. **Escalation moment.** Seelampur Site 2 doesn't reply within the reply window. The Share times out and the 150 Plates are offered to the next Site, Mustafabad Site 3, which accepts.
7. **Volunteers.** Available Volunteers of each Organization get a Job alert. Arjun accepts the Job for Shahdara Site 1.
8. **Pickup.** At the venue, Arjun fills the Pickup Checklist (look, smell, packaging, still hot, Diets apart) and taps **I accept**. Being first to arrive, he divides the kheer by Plate ratio and uploads Split Proof.
9. **Live on the map.** Arjun's dot moves along the route; Rajesh and Sunita see it (D27). The second Job is moved by the simulator (D39); the demo says so.
10. **Hand-over and Delivery.** Arjun records Hand-over with a photo. Sunita confirms Delivery, then records Site Outcome: Served.
11. **Impact.** The public dashboard ticks up: Meals Served +150, estimated kg, Hunger gap closed for Shahdara (D53, D73).

---

## 2. Big picture

```mermaid
flowchart LR
  A[Donor: Speak-to-List] --> B[AI fills form + Follow-up Questions]
  B --> C[Donor confirms]
  C --> D[Safety Rules: Verdict, Reasons, Safe-until]
  D --> E{Donor decides}
  E -- withdraw --> W[Withdrawn]
  E -- confirm --> F[Matching: plan Shares]
  F --> G[Offer per Share to a Site]
  G --> H{Site In-charge}
  H -- reject / timeout --> F
  H -- accept, maybe fewer Plates --> I[Jobs: find Volunteers]
  I --> J[Pickup Checklist + Volunteer decides]
  J -- reject --> R[Rejected at Pickup]
  J -- accept --> K[Live Tracking]
  K --> L[Hand-over]
  L --> M[Site confirms Delivery]
  M --> N[Site Outcome: Served / Discarded]
  M --> O[Impact updates]
```

The Spoilage Clock runs from the Verdict until Delivery. Escalations (§5) can fire at any step.

---

## 3. Stage by stage

Each stage: who acts, what they see, what the system does, which decisions apply. "Everyone" = everyone on the Listing (D61).

### 3.1 Listing — Donor · Built
| | |
|---|---|
| **Trigger** | Donor taps "List food" |
| **Donor does** | Records voice (or types) · adds ≥1 photo (D26) · answers Follow-up Questions (D32) · edits/confirms fields · marks Indivisible Dishes (D74) |
| **System does** | Uploads audio + photos · transcribes (record-then-upload) · AI extracts fields with confidence · asks about missing/unclear fields by voice (D32) · converts units to Plates (D30) · checks licence format (D15, D70, Stubbed) |
| **Listing state** | Draft → Open on confirm (D75) |
| **Voice states** | Idle · Recording (timer + level) · Uploading · Transcribing · Done · Error (D66) |
| **Edge cases** | No mic permission / noisy audio → type instead · AI fails schema → fallback model (D63) · field still unclear → marked missing, worst case assumed (D5) |

### 3.2 Safety check — system + Donor · Built
| | |
|---|---|
| **System does** | Safety Rules compute Verdict (Safe / Caution / Unsafe), Reasons and Safe-until from the riskiest Dish (D5, D7); missing data = worst case with a Reason · generates FSSAI Label (D7) · writes Audit Log with Rules Version |
| **Donor sees** | Verdict, Reasons in plain words, Spoilage Clock |
| **Donor decides** | Fix details, confirm, or withdraw (D6). Unsafe is never blocked, but confirming needs "I accept" + Reason (D10) |

### 3.3 Matching and Offers — system + Site In-charge · Built
| | |
|---|---|
| **System does** | Filters Sites (Verified, in range, Diet, reheating, D21) · scores (Match Score) · plans Shares from Need (D74) · checks each Share against the Spoilage Clock · sends one Offer per Share, with Match Reason |
| **Site In-charge sees** | Dishes, Plates, Verdict + Reasons, Spoilage Clock, travel time, Match Reason, reply-window countdown |
| **Site In-charge decides** | Accept (all or fewer Plates) or reject with Reason (D6, D74) |
| **Share states** | Offered → Accepted / Rejected / Timed Out / Withdrawn (D75) |
| **Listing state** | Open → Partly Matched → Matched |
| **Edge cases** | Fewer Plates accepted → rest replanned · reject/timeout → next Site · no reachable Site → Donor decides keep trying (Caution) or Discard (D23) · small remainder → top-up offer, else Donor decides · late accept refused (D75) |

### 3.4 Volunteer assignment — Volunteers · Built
| | |
|---|---|
| **System does** | Alerts Available Volunteers of the Site's Organization (D25, D34) · each Volunteer Claims Plates (prefilled from profile, min 10) and gets a Job · alerts continue until all Plates are claimed (D88) |
| **Volunteer sees** | Pickup area, Site area, Plates, Spoilage Clock, distance. Exact Sensitive Site address only after accepting (D27) |
| **Job state** | Created at Claim as Assigned; Share tracks unclaimed Plates (D88) |
| **Edge cases** | Nobody accepts → more Volunteers → Org Admin → (Designed) cross-org re-match (D34, D36) · Volunteer drops out → Job Cancelled, Plates back to unclaimed · first pickup → hygiene training screen first (D20, Stubbed) |

### 3.5 Pickup — Volunteer + Donor · Built
| | |
|---|---|
| **Volunteer does** | Navigates · fills Pickup Checklist · confirms Holding State by judgement (D31, D71) · records actual Plates · decides pick up or reject (D6) · if first to arrive: divides Indivisible Dish by Plate ratio, uploads Split Proof (D74) |
| **Donor sees** | Volunteer approaching (live, D27) · checklist result |
| **Job state** | Assigned → Picked Up, or Rejected at Pickup |
| **Edge cases** | Fewer Plates than listed → Share updated, Site notified · reject → Donor + other Jobs on the Listing alerted to check carefully (D75) |

### 3.6 Delivery — Volunteer + Site In-charge · Built
| | |
|---|---|
| **Volunteer does** | Shares live location while on the Job (D39) · records Hand-over with photo |
| **Site In-charge does** | Watches incoming Volunteer · confirms Delivery · records Site Outcome: Served or Discarded with Reason |
| **Job state** | Picked Up → Handed Over → Delivered (or Discarded with Reason) |
| **Edge cases** | Site rejects on arrival → Discarded with Reason (Designed: re-route) · no confirmation → reminder → Org Admin → Platform Admin; not counted in Impact until confirmed (D34, D75) |

### 3.7 Impact — everyone · Built
| | |
|---|---|
| **System does** | On Delivery: adds Meals Served + estimated kg to stats (D46, D73) · updates the 5 views (D53) |
| **Who sees what** | Public: city totals, no addresses (D50) · Donor: own · Org Admin: own org · Platform Admin: all + safety metrics (D51) |
| **Listing state** | Matched → Closed when every Share and Job has ended |

---

## 4. Decision points (D6, D10, D61)

| Step | Engine gives | Person decides | If they reject |
|---|---|---|---|
| Listing | Verdict + Reasons | Donor: confirm / fix / withdraw | Withdrawn |
| Offer | Verdict, clock, Match Reason | Site In-charge: accept (≤ offered Plates) / reject | Share replanned |
| Pickup | Checklist result | Volunteer: pick up / reject | Rejected at Pickup; Donor + others alerted |
| Delivery | Verdict, time left | Site In-charge: serve / discard | Site Outcome: Discarded |
| Safe-until passed | "Time limit passed" alert | Current holder | Discard with Reason |

Every Decision: "I accept" or "I reject" + Reason → Audit Log (who, when, Rules Version) → everyone notified. Accepting Unsafe or Expired food also notifies the Platform Admin.

---

## 5. Escalations along the way (D34)

| Situation | Built? | Ladder |
|---|---|---|
| Site doesn't reply | Built | Remind → next Sites → Donor decides |
| Spoilage Clock low | Built | 50% left → 15 min left → "Serve or discard?" |
| No Volunteer accepts | Designed (beyond more Volunteers) | More Volunteers → Org Admin → cross-org re-match |
| Volunteer late / not moving | Designed (D37) | Ping → Org Admin → reassign |
| Hand-over not confirmed | Designed | Remind Site In-charge → Org Admin → Platform Admin |
| Complaint unopened 48 h | Designed (D38) | Org Admin → Platform Admin |

Wait times shrink as Safe-until nears (D23). No duplicate alerts; alerts close when someone acts.

---

## 6. Timeline example (illustrative)

```
8:30 pm  Food cooked (Cooked Time)
11:00    Listing confirmed → Verdict, Safe-until, Spoilage Clock starts
11:02    Offers sent to Site 1 and Site 2
11:04    Site 1 accepts
11:12    Site 2 reply window ends → Timed Out → Offer to Site 3
11:15    Site 3 accepts
11:20    Volunteers assigned
11:40    Pickups done (checklists, Split Proof)
12:05 am Hand-overs → Deliveries confirmed → Impact updates
```

---

## 7. Other flows

| Flow | Tier | Summary |
|---|---|---|
| Donor sign-up | Built | Donor Type → business name → FSSAI number or Licensed Caterer → pickup address → T&C (D76) |
| Org / Site In-charge / Volunteer onboarding | Designed (seeded for demo) | Org Admin registers Org; invites Site In-charges and Volunteers (D76) |
| Role switch | Built | One account, several roles; switcher in the header (D76) |
| Volunteer Availability | Built | Toggle on/off duty; only Available Volunteers get Job alerts (D25) |
| Headcount update | Built | Site In-charge sets Headcount per Meal Service; feeds Need (D92) |
| Public dashboard | Built | No login; city totals and 5 views; Hindi/English (D50, D52) |
| Voice deletion | Built | Audio auto-deleted after 30 days; transcript kept (D33) |
| Shaadi Pre-Pledge | Designed | Pledge up to 10 days ahead → Soft Reserve → reminders → event-day listing gets first offer (D40–D44) |
| Org verification with AI | Designed | Upload docs → AI report → Platform Admin decides (D16) |
| Complaints | Designed | Voice/text complaint → Org Admin → Platform Admin (D38) |

---

## 8. Demo script map (for the < 3 min video)

| Beat | Shows | Tier | AWS to mention (details in architecture.md) |
|---|---|---|---|
| 1–2 | Hinglish voice listing + follow-up | Built | Transcribe, Bedrock, Polly, S3 |
| 3 | Verdict + Spoilage Clock + label | Built | Lambda (Safety Rules) |
| 4 | Shares + Match Reason | Built | Location Service routes |
| 5–6 | Accept + timeout escalation | Built | Step Functions, EventBridge Scheduler, SNS |
| 7–9 | Volunteer, checklist, kheer split + Split Proof, live map | Built (simulator stated) | S3 (proof photo), Location Trackers, WebSocket API |
| 10–11 | Delivery + Impact | Built | DynamoDB Streams |

Kheer split (beat 8) is a required beat: it shows how an Indivisible Dish is divided and proven (D74, D79).
