# Tracker

Build progress per ticket. Source of truth for each ticket: `.scratch/<feature>/issues/`. Updated 2026-12-19 (site-ops session).

## Summary

| Feature | Done | Total |
|---|---|---|
| foundation | 5 | 5 |
| food-safety | 6 | 6 |
| speak-to-list | 6 | 7 |
| accounts-roles | 6 | 7 |
| matching-offers | 7 | 7 |
| jobs-tracking | 9 | 10 |
| notifications | 5 | 6 |
| site-ops | 6 | 6 |
| impact-dashboard | 7 | 7 |
| **All Built** | **57** | **61** |

## Progress so far

- Docs complete: DECISIONS (D1–D103), GLOSSARY, personas, flow, architecture, data model, API, ADR 0001–0005, 8 Built specs.
- Foundation 01–05 merged on `main`: backend skeleton + config loader, frontend PWA shell (hi/en, tokens, API client), CDK base (Data, Events, Api stacks), Audit Log + domain events, WebSocket + polling fallback.
- food-safety 01–06 merged on `main` (adds `services/` layer, ADR 0003, D94).
- 2026-12-18 on `main` (not pushed): accounts-roles 01–02 (permissions table, email-code sign-in with Cognito Essentials, `/me`, active role, D95), speak-to-list 01–02 (intake rules, draft API + uploads, "Fill in myself" review form, D96), food-safety 02/03/06 route parts (preview on `PATCH`, confirm with `422` problems, label route).
- 2026-12-18: accounts-roles 03 Donor sign-up, terms gate, address search (D97), map pin (MapLibre).
- 2026-12-18: accounts-roles 04–06 done (role switcher, invited-role setup, Volunteer settings + training, Platform Admin status lists, D98); 07 seed loader built (6 real DUSIB Sites); `maplibre-gl` added.
- 2026-12-18: speak-to-list 03–06 done with fakes (typed + voice Turns, Bedrock extraction with fallback, Follow-ups with Polly, Transcribe worker, transcripts in Audit Log, D99).
- 2026-12-18: D100 (5 AI-written Follow-up rounds, unsure fields asked once), capture-screen photos, sound meter, upload Cancel; code-review gaps fixed; README credits DUSIB; `main` pushed to GitHub.
- 2026-12-18: site-ops 01 (Meal Service + Need rules, D101); matching-offers 01–07 (candidates + Match Score, Share planning, Routes v2 travel adapter, Offer inbox + accept, reject/timeout/replan/top-up, Donor keep trying/discard, Donor progress/withdraw/lower Plates, D102, ADR 0004: Offer timers on EventBridge Scheduler); food-safety 04 closed (clock alerts cancelled on withdraw/close).
- 2026-12-19: code review of site-ops 01 + matching-offers: Need factor, serve buffer, travel cache TTL now required from config; default city moved into Match Rules; tickets 04/05/07 and matching spec reworded for ADR 0004 and 5 s polling; `main` pushed to GitHub.
- 2026-12-19: review follow-ups: intake API tests pin the clock (flake fixed); matching ports typed (`TravelTimes`, `ClockScheduler`), `ShareTally` + Listing state constants; lost Offer TIMEOUT recovered when the Site inbox loads (`lostTimerGraceSeconds`, ADR 0004 note).
- 2026-12-19: jobs-tracking 01–04, 06, 07 done; 05 partly (simulator built, Lambda + sign-in open). Claim/drop-out, alert loop on EventBridge Scheduler (ADR 0005), Start trip + Live Tracking (Amazon Location Tracker adapter, role-filtered views, Expected Arrival + Caution), Pickup Checklist + Reassessment + Listing close (`cancel_clock`), Split Proof, D103.
- 2026-12-19: jobs-tracking 08–10 done. Hand-over (photo or Reason, tracking stops, 10-min reminder), Delivery Decision (actual Plates, Meal Service), discard by holder, Site Outcome + reminders (Safe-until, 09:00 IST), Org Admin active Jobs map (polled), D104.
- 2026-12-20: D111 demo AI providers: browser speech-to-text (Web Speech) sends text Turns; Gemini Flash replaces Bedrock for extraction + Follow-ups (provider switch in `intake_ai.json`, key in Secrets Manager, `gemini` cap 500/day); Transcribe/Bedrock grants only for provider `bedrock`.
- Tests on `main`: backend 1363, infra 82, frontend 290 pass; ruff clean; `cdk synth` (Api 430/500 resources) and `npm run build` pass.
- 2026-12-19: notifications 01–03, 05, 06 done; 04 built, waits for `pywebpush` + VAPID keys. Recipients table + current holder, Notifier (dedupe, close-on-act, inbox + WebSocket), GSI8 role holders, email (SQS outbox → SNS, DLQ alarm), Web Push (VAPID adapter, subscriptions, service worker, prompt), prefs API + settings, deep links with role switch, D105. Live screen updates (ids-only `listing.changed` / `job.changed`, positions included), matching + jobs screens on `useLiveResource`, D106.
- 2026-12-19: site-ops 02–06 done. Site home + settings API/screens (Headcount stepper, "Same as yesterday", Pause Offers, field rules per role), Delivery counter on `JobDelivered`, Headcount reminders (daily Scheduler cron → one-time timers → `HeadcountMissing` → in-app), Org Admin overview (`/org`, embeds the jobs map), seed Meal Services + demo Headcounts (`--demo-date`), D107. Summary total fixed (was 40; rows add to 50 now).
- 2026-12-19: impact-dashboard 01–07 done. Impact rules (`domain/impact.py`, `impact_rules_v1.json`), exactly-once aggregator → Stats, public tiles + 5 views (hunger gap, funnel, festive calendar, 3D hotspot map, Journey replay) with 60 s cache, Platform Admin hide, `/impact/me` per role (+ summary on Org overview and Site home), safety metrics, D108. Api stack trimmed to 431/500 resources.
- Nothing deployed to AWS yet (deploy later, to save credits).
- Review follow-up (deferred): split `services/matching.py` (~1,360 lines) into offers / Listing lifecycle modules once jobs-tracking stops editing around it (avoids breaking that session's imports).
- Designed specs (7) not written yet: Pre-Pledge, AI Org verification, impact card, late-volunteer reassign + cross-org re-match, complaints, festive alert mode, learning from feedback.

## Next

- Next: jobs-tracking 05 needs a sign-in decision for the simulator Lambda. Notifications 04 needs `pywebpush` installed and VAPID keys (user). speak-to-list 07 and accounts-roles 07 wait for the real-AWS pass.
- Built left: jobs-tracking 05, notifications 04, speak-to-list 07, accounts-roles 07. New infra should go in a new stack (Api stack near the 500 cap).

## foundation

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Backend skeleton | done | None (can start immediately) |
| 02: Frontend skeleton | done | None (can start immediately) |
| 03: AWS base infrastructure (CDK) | done | 01 |
| 04: Audit Log and domain events | done | 01, 03 |
| 05: WebSocket base with polling fallback | done | 01, 03 |

## food-safety

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Safety Rules v1 and assess | done | foundation 01 |
| 02: Preview Verdict on a draft | done | 01; foundation 02, 03, 04; speak-to-list 02; accounts-roles 02 |
| 03: Confirm Listing with Decision | done | 02 |
| 04: Spoilage Clock and alerts | done | 03 |
| 05: Reassessment at pickup | done | 01, 04 |
| 06: FSSAI Label view and print | done | 03 |

## speak-to-list

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Intake rules | done | foundation 01 |
| 02: Typed-form draft (Fill in myself) | done | 01; foundation 02, 03, 04; accounts-roles 02 |
| 03: Typed Turn: AI fills the form | done | 02; foundation 05 |
| 04: Follow-up Questions with voice | done | 03 |
| 05: Voice capture and transcription | done | 03 |
| 06: Audio expiry and transcript in Audit Log | done | 05; food-safety 03 |
| 07: Hinglish extraction quality check | ready-for-human | 05 |

## accounts-roles

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Role access and onboarding rules | done | foundation 01 |
| 02: Email-code sign-in and active role | done | 01; foundation 02, 03 |
| 03: Donor sign-up | done | 02 |
| 04: Role switcher and first-time role details | done | 02 |
| 05: Volunteer setup and training stub | done | 04 |
| 06: Suspension and Platform Admin lists | done | 03 |
| 07: Demo seed loader | ready-for-agent (all but real sign-in check) | 02 |

## matching-offers

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Candidate Sites and Match Score | done | foundation 01; site-ops 01 |
| 02: Share planning, Reply Window and lifecycle | done | 01 |
| 03: Travel time adapter | done | foundation 01, 03 |
| 04: Offer a Share and accept it | done | 02, 03; food-safety 03; foundation 04, 05; accounts-roles 02 |
| 05: Reject, timeout, reminder and replan | done | 04 |
| 06: No Site left: Donor chooses | done | 05 |
| 07: Donor progress, withdraw and reduce Plates | done | 04 |

## jobs-tracking

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Job lifecycle and Claim rules | done | foundation 01; matching-offers 02 |
| 02: Open Shares, Claim and release | done | 01; matching-offers 04; accounts-roles 05 |
| 03: Volunteer alert loop | done | 02 |
| 04: Start trip and Live Tracking | done | 02; foundation 05; matching-offers 03 |
| 05: Volunteer simulator | partly (Lambda + sign-in open) | 04; accounts-roles 07 |
| 06: Pickup Checklist and pickup Decision | done | 02; food-safety 05 |
| 07: Split duty and Split Proof | done | 06 |
| 08: Hand-over and Delivery | done | 06; 04 |
| 09: Site Outcome and reminders | done | 08 |
| 10: Org Admin active Jobs map | done | 04 |

## notifications

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Recipients table and current holder | done | foundation 01 |
| 02: Notifier and in-app inbox | done | 01; foundation 04, 05; accounts-roles 02 |
| 03: Email for action-needed alerts | done | 02 |
| 04: Web Push | ready-for-human (built; needs `pywebpush` + VAPID keys) | 02 |
| 05: Notification preferences | done | 03, 04 |
| 06: Deep links with role switch | done | 02; accounts-roles 04 |

## site-ops

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Meal Service and Need rules | done | foundation 01 |
| 02: Headcount, pause and Site settings | done | 01; foundation 04; accounts-roles 02 |
| 03: Delivery counter | done | 01; foundation 04; jobs-tracking 08 |
| 04: Headcount reminders | done | 02; notifications 02 |
| 05: Org Admin overview | done | 02; jobs-tracking 10 |
| 06: Seed Meal Services and Headcounts | done | accounts-roles 07 |

## impact-dashboard

| Ticket | Status | Blocked by |
|---|---|---|
| 01: Impact rules | done | foundation 01 |
| 02: Stats aggregator and public tiles | done | 01; foundation 03; jobs-tracking 08 |
| 03: Hunger gap, funnel and festive calendar views | done | 02; jobs-tracking 09 |
| 04: 3D live city map | done | 02 |
| 05: Journey of a meal replay | done | 04; matching-offers 03 |
| 06: Role impact views | done | 02; accounts-roles 02 |
| 07: Platform Admin safety metrics | done | 02 |
