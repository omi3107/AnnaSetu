# HANDOFF — AnnaSetu (FeastShare: Winter Edition)

Checkpoint for the next session. Written 2026-12-18. Read this first, then `DECISIONS.md`.

## 1. Context
- **Hackathon:** WeMakeDevs × AWS **Winter Hacks** (https://www.wemakedevs.org/aws/winter). Online, India. Theme: winter & festive season.
- **Deadline:** submit by **Sun 20 Dec 2026, midnight IST**. Submission = public repo + YouTube demo (<3 min, must show AWS in use) + short writeup (problem, build, where AWS fits, AI tools used).
- **Judging:** idea & impact · built on AWS (mandatory) · design & usability · execution (working > polished) · demo video.
- **Team:** 2 people. The user drives both frontend and backend and directs their teammate.
- **App name:** folder is `AnnaSetu` (= "food bridge"). `DECISIONS.md` still says "FeastShare: Winter Edition" — **confirm final name with user** (other candidates: Bacha Khana, Garam Thali).

## 2. Source of truth
- **`DECISIONS.md`** — D1–D57, every feature decision with status (Decided / Provisional). Read it fully before writing docs.
- This file — adds the **scope-boundary decisions** agreed in the grilling session (section 4), which are **NOT yet in DECISIONS.md**. First task: log them there (suggest D58+), and tag every D1–D57 with a tier.

## 3. Product in one paragraph
Donors (caterer, venue, function organizer, religious place, party organizer, restaurant/hotel) list surplus food by **voice (Hindi/English/Hinglish) + photos**. AI (Bedrock) fills a form and asks voice follow-ups. A **Food Safety Engine** (FSSAI-based rules, versioned data) gives a **safe-until** time + verdict (Safe/Caution/Unsafe) with reasons. **Never auto-blocks**: the right person is notified and accepts/rejects with a reason. **Smart matching** (deterministic scoring, no LLM) offers to top-3 verified org sites, splits big donations by headcount. Org volunteers pick up/deliver with live tracking. **Auto-escalation** within the spoilage clock. **Impact dashboard** counts only confirmed deliveries. Receiving side = verified **Organizations** (NGO/shelter/food bank) with sites, site in-charges, volunteers.

## 4. Scope-boundary decisions (grilling rounds — log these in DECISIONS.md)
**Tiers:** every feature is **Built** (works in demo) / **Stubbed** (real interface, simplified inside) / **Designed** (docs + tickets only). Docs/specs/tickets/architecture/data model/API are written for the **entire system now**; only the Built boundary is implemented; build beyond it only if time permits.

**Demo storyline (Built path):** caterer at a winter wedding speaks a Hinglish listing + photo → AI fills form, one voice follow-up → Spoilage Clock verdict → matching shows top sites + "why this match" + split across 2 sites → site in-charge accepts → (one escalation moment: a site doesn't reply, offer moves on) → simulated volunteer accepts, pickup checklist, moves live on map → delivery confirmed → impact dashboard updates.

**Built:** speak-to-list (D26, D28–D30, D32) · Food Safety Engine + Spoilage Clock + state machine + audit log + auto FSSAI label (D5–D7, D10, D19) with **"I accept" AND "I reject" + reason; all roles on the job notified** · matching (D21, D22, D24) · escalation: site-no-reply + clock alerts (D23, D34) · in-app + email alerts (D35) · live tracking via Location Tracker + simulator + one real phone (D39) · role-based maps (D27) · roles: donor, site in-charge, volunteer, minimal org admin (D11, D12) · impact dashboard, top 5 views, **with Hindi/English toggle** (D46, D48, D50–D53) · demo T&C (D18) · audio deleted after 30 days (D33) · donor types config list (D45) · volunteer availability toggle (D25).

**Stubbed:** org verification = seeded Verified (D13, D14) · reliability scores fixed (D9) · caterer licence format check only (D15) · volunteer training = one screen + flag (D20).

**Designed only (stretch, in this order):** 1) shaadi pre-pledge (D40–D44) → 2) AI org verification (D16) → 3) impact card (D49) → 4) late volunteer reassign + cross-org re-match (D36, D37) → rest: complaints (D8, D38), festive alert mode (D8), learning from feedback (D9).

**Notification rule (Q16):** accept/reject → notify donor, site in-charge, assigned volunteer, org admin. Platform admin also notified when Unsafe/expired food is **accepted**.

**Data / seed:** Delhi NCR first; other winter/festive cities later if time. ~3 orgs, 6 sites, 15 volunteers, 3 donors. Sites = **~6 real DUSIB night shelters** hand-picked from https://www.delhishelterboard.in/occupancy-report/ — named by **sector/area** (e.g. "Shahdara Site 1"), real capacity + purpose, **approx. coordinates geocoded** via Amazon Location. Women/family/children sites flagged sensitive (address hidden until volunteer accepts). **No staff names/phones.** No bulk scraping (no reuse licence stated). Cite DUSIB in README.

**Tech stack:**
- Region **ap-south-1 (Mumbai)**; all data in India.
- **Bedrock:** main **Claude Haiku 5.5** via India geo profile (`in.` prefix); fallback **Claude Opus 5.5** (`in.` profile) when output fails schema validation or a field is low-confidence. Model IDs in config; log every fallback. Verify AWS credits cover Claude on Bedrock (else Nova as backup).
- IaC: **AWS CDK (Python)**; frontend on **Amplify Hosting**.
- Backend: API Gateway (REST + **WebSocket**, 5 s polling fallback) + Lambda (Python), DynamoDB (+ Streams), S3, Transcribe (**record-then-upload**, not streaming), Polly (Hindi voices), Location Service (Routes, Trackers; car/scooter routing — truck unsupported in India), Step Functions, EventBridge Scheduler, SNS (email), Textract (stretch), Cognito.
- Frontend: **React + TypeScript + Vite**, **PWA** (iOS + Android + desktop; Capacitor later), MapLibre, react-i18next, Amplify UI auth. Fully responsive, desktop- and mobile-first equally.
- **UI kits (D56):** mobile = **Material 3** (components + charts), desktop = **Untitled UI** (components + charts). Shared design tokens (brand colours, winter palette, spacing). Verify React packages + licences before installing; ask user before installing anything.
- **Winter effect (D57):** only on hero/landing sections; see DECISIONS D57.
- **Voice UI states:** clearly show idle / recording (with timer/level) / uploading / transcribing / done / error.

**Testing:** TDD (pytest) for Food Safety Engine, matching (scoring + splitting), job state machine — keep these pure, no AWS imports. Light integration tests elsewhere + scripted run of the demo storyline.

## 5. Docs & process (how to write them)
- Use Matt Pocock skills (on disk: `~/.claude/plugins/cache/claude-plugins-official/mattpocock-skills/1.3.1/skills/`): **setup-matt-pocock-skills** (local-markdown tracker), **domain-modeling**, **to-spec**, **to-tickets**, **tdd**. If a skill isn't invocable, read its `SKILL.md` and follow it.
- **Issue tracker:** local markdown under `.scratch/<feature>/` (user's choice). Labels/tags: `tier:built`, `tier:stubbed`, `tier:designed` + feature.
- **Glossary:** `GLOSSARY.md` (not CONTEXT.md). **ADRs:** `docs/adr/` — record changes made while developing.
- **Order (step by step, one at a time, user reviews each):**
  1. Log section 4 into DECISIONS.md + tier tags
  2. ~~`git init`~~ (done: repo, folder layout, CLAUDE.md, README, LICENSE MIT, .gitignore; no commit yet) + setup-matt-pocock-skills
  3. `GLOSSARY.md` (Listing, Site, Verdict, Offer, Job, Safe-until, …)
  4. User personas & roles doc
  5. App flow & story doc
  6. `docs/architecture.md` (with diagram)
  7. `docs/data-model.md`
  8. `docs/api.md`
  9. `docs/specs/<feature>.md` — one per feature, each with: personas, flow/story, UI screens & **all states** (not just happy path), acceptance criteria, test plan, tier tags. **UI visuals stay an outline until the user's design document arrives.**
  10. Tickets per spec (to-tickets), manageable size
- Every doc marks each part Built / Stubbed / Designed.
- Repo must be **public on GitHub before submission** — ask user before any push.

## 6. Open items
- Confirm app name (AnnaSetu?).
- User's **design document** pending → fills UI sections.
- Verify: UI kit React packages + licences; Bedrock credits coverage; Haiku 5.5 / Opus 5.5 Bedrock pricing in Mumbai (first-party: $0.10/$0.50 and $4/$20 per MTok).
- Religious places without own FSSAI number → name licensed caterer like D15? (D45 open).
- FSSAI ShareFood site (sharefood.fssai.gov.in) unread — optional.
- Legal check before production (D18; temperature-category vs °C, D31; buffet leftovers vs FSSAI text, D17).

## 7. User preferences (from CLAUDE.md + session)
- Very concise, simple words, Markdown. Short summaries: what changed, verification, what they need to know.
- Separate verified facts / assumptions / open questions; never invent.
- **Production-minded design** even when building for the demo (cut features, not design quality).
- Log every decision in DECISIONS.md. Ask before anything costly, destructive, outward-facing (installs, pushes).
