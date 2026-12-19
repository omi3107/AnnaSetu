# API

The REST and WebSocket contract between the PWA and the backend.
Terms: [GLOSSARY.md](../GLOSSARY.md). Data: [data-model.md](data-model.md). Architecture: [architecture.md](architecture.md). This doc's choices: D83.
Tiers: **B** = Built · **S** = Stubbed · **D** = Designed (D58).

---

## 1. Conventions

| Topic | Rule |
|---|---|
| Base URL | `https://<api-id>.execute-api.ap-south-1.amazonaws.com/v1` (custom domain later) |
| Format | JSON, `camelCase`; times ISO 8601 UTC; enums UPPER_SNAKE (data-model §1) |
| Auth | `Authorization: Bearer <Cognito ID token>` on everything except `/public/*` |
| Active role | `X-Active-Role: <ROLE>:<scopeId>` (e.g. `SITE_INCHARGE:01J…`). Server checks it against the user's RoleMemberships; mismatch → `403 ROLE_NOT_HELD` (D76) |
| Idempotency | Every `POST` that changes state takes `Idempotency-Key: <uuid>`; repeats within 24 h return the first result (safe retries on bad networks) |
| Pagination | `?limit=&cursor=`; response `{ items, nextCursor }` |
| Localised text | Reasons and Match Reasons come as `{ code, params }`; the PWA renders them in Hindi/English (D82) |
| Location fields | Returned only when the caller may see them (D27); otherwise the field is absent, not null |
| Versioning | Path `/v1`; additive changes only within a version |

### Errors
```json
{ "error": { "code": "SHARE_NOT_OFFERED", "message": "This offer was already answered or moved on.", "details": {} } }
```
| HTTP | When | Example codes |
|---|---|---|
| 400 | Bad input | `VALIDATION_FAILED` with `details.fields: [{field, code}]`; field codes include `FSSAI_FORMAT_INVALID`, `LICENSED_CATERER_REQUIRED`, `REASON_REQUIRED`, `TERMS_NOT_CURRENT`. `REASON_REQUIRED` stays top-level on Decision routes |
| 401 | No/expired token | `UNAUTHENTICATED` |
| 403 | Role or ownership | `ROLE_NOT_HELD`, `WRONG_ROLE`, `ONBOARDING_REQUIRED`, `NOT_YOURS`, `ORG_NOT_VERIFIED`, `SUSPENDED` (D91, D95), `TERMS_UPDATE_REQUIRED` (D97), `TRAINING_REQUIRED`, `NOT_AVAILABLE` (D103), `FIELD_NOT_ALLOWED` (Site settings field per role, D107) |
| 404 | Not found or not visible to caller | `NOT_FOUND`, `DRAFT_EXPIRED` (D96) |
| 409 | State changed meanwhile | `ACTIVE_JOB_EXISTS`, `TRACKING_OFF`, `SPLIT_NOT_NEEDED` (D103), `OUTCOME_ALREADY_RECORDED` (D104), `SHARE_NOT_OFFERED`, `PLATES_ALREADY_CLAIMED`, `INVALID_TRANSITION`, `VERSION_CONFLICT`, `ALREADY_DONOR` (D97), `ALREADY_ONBOARDED` |
| 422 | Allowed only with explicit Decision or missing record step | `ACCEPT_REQUIRED` (Unsafe/Expired food needs `decision: ACCEPT` + reason, D10) · `SPLIT_PROOF_REQUIRED` (D89) · `VALIDATION_FAILED` with `details.fields` when a draft can't be confirmed yet (D96) |
| 429 | Throttled | `RATE_LIMITED` |
| 5xx | Server | `INTERNAL` (with request id) |

### Decision body (reused)
Every endpoint where a person accepts or rejects food takes:
```json
{ "decision": "ACCEPT" | "REJECT", "reason": "string (required for REJECT, and for ACCEPT when Unsafe or Expired)" }
```
The server writes the Audit Log entry with `rulesVersion` and notifies everyone on the Listing (D61).

---

## 2. Account and roles

| Method | Path | Role | Does | Tier |
|---|---|---|---|---|
| GET | `/me` | any | Profile + RoleMemberships | B |
| PATCH | `/me` | any | Name, phone, `preferredLanguage` | B |
| POST | `/me/roles/donor` | any signed-in | Donor sign-up: Donor Type, business name, FSSAI number or Licensed Caterer, pickup address, `termsVersion` (D76). Can list at once after format check (D91) | B |
| POST | `/me/roles/{role}/{scopeId}/onboard` | invited user | Completes an invited role's details on first switch (D91). Volunteer `{vehicle, capacityPlates?, trainingCompleted?}` (training is part of first-time setup, criterion 7); Site In-charge `{name, phone?}`, saved on the User | B |
| GET | `/terms/current` | any | Current terms version + text | B |
| POST | `/me/terms` | DONOR | `{ version }` accept new terms (D91) | B |
| GET | `/places/search?q=` · `/places/reverse?lat=&lng=` | any signed-in | India address search for sign-up → `{ results: [{text, lat, lng, area, city}] }` (D97) | B |
| POST | `/orgs` | any signed-in | Register Organization → `PENDING` | D |
| POST | `/orgs/{orgId}/invites` | ORG_ADMIN | Invite Site In-charge / Volunteer | D |
| POST | `/invites/{token}/accept` | invited user | Join with that role | D |
| POST | `/donors/{donorId}/staff` | DONOR | Add staff member (D77) | D |

## 3. Uploads

| Method | Path | Role | Does | Tier |
|---|---|---|---|---|
| POST | `/uploads` | DONOR, VOLUNTEER, SITE_INCHARGE | Body `{ kind: AUDIO \| PHOTO \| SPLIT_PROOF \| HANDOVER, listingId?, jobId?, contentType }` → `{ key, url, expiresAt }` presigned PUT, 5 min, one key | B |

Server checks the caller owns the Listing / Job, and content type + max size per kind.

## 4. Listings (Donor)

| Method | Path | Does | Tier |
|---|---|---|---|
| POST | `/listings` | Create Draft (pickup address prefilled) → Listing | B |
| GET | `/listings?state=` | Own Listings | B |
| GET | `/listings/{id}` | Listing + Dishes + Shares + Jobs (fields filtered by role) | B |
| POST | `/listings/{id}/voice-turns` | `{ audioKey }` (from `POST /uploads` kind AUDIO, `audio/webm\|ogg\|mp4\|mpeg`) or `{ text }` (≤ 1000 chars) → `202 { listingId, intake }`; result over WebSocket (`listing.extracted`, `listing.followUp`, `listing.voiceError`) and in `GET /listings/{id}` `intake` (`status` CAPTURING\|PROCESSING\|ASKING\|REVIEW\|ERROR, `round`, `question`, `flagged`, `gaps`, `turns`). `409 TURN_IN_PROGRESS` (D99) | B |
| POST | `/listings/{id}/voice-turns/skip` | Stop Follow-up Questions; go to review (D86) → `200 { listingId, intake }` | B |
| PATCH | `/listings/{id}` | Draft: edit any field (Dishes, Plates, Cooked Time, Holding State, Indivisible flags, photos); `null` clears one. Returns `{ listing, preview, problems }`: **preview Verdict** + what still blocks confirm (D96). After confirm: only lower `plates` (D75) | B |
| POST | `/listings/{id}/confirm` | Decision body. Draft → Open; sets Verdict, Safe-until, FSSAI Label; starts matching + clock alerts. `422 ACCEPT_REQUIRED` if Unsafe without explicit accept | B |
| POST | `/listings/{id}/withdraw` | `{ reason }`. Only if no Job is Picked Up; else withdraws the rest (D75) | B |
| POST | `/listings/{id}/remainder` | `{ action: KEEP_TRYING \| DISCARD, reason }` when no Site is reachable or a small remainder is left (D23, D75) | B |
| GET | `/listings/{id}/label` | FSSAI Label data (PWA renders / prints) | B |
| GET | `/listings/{id}/audit` | Audit trail (role-filtered) | B |

**Listing response (shape)**
```json
{
  "listingId": "01J…", "state": "OPEN", "plates": 300,
  "dishes": [{ "dishId": "…", "name": "Kheer", "foodCategories": ["DAIRY","SWEETS"], "diet": "VEG", "indivisible": true }],
  "cookedAt": "2026-12-19T15:00:00Z", "holdingState": "HOT",
  "verdict": "SAFE", "reasons": [{ "code": "HOT_HELD", "params": {} }],
  "safeUntil": "2026-12-19T20:00:00Z", "expired": false, "rulesVersion": "safety_rules_v1",
  "fieldConfidence": { "cookedAt": 0.92 },
  "shares": [{ "shareId": "…", "siteName": "Shahdara Site 1", "state": "ACCEPTED", "platesAccepted": 150 }],
  "version": 4
}
```

## 5. Offers / Shares (Site In-charge)

| Method | Path | Does | Tier |
|---|---|---|---|
| GET | `/sites/{siteId}/offers?state=OFFERED` | Pending Offers: Dishes, Plates, Verdict + Reasons, Safe-until, Match Reason, `replyBy` | B |
| POST | `/shares/{id}/accept` | Decision body + optional `{ plates }` (≤ offered; partial accept, D74). `409 SHARE_NOT_OFFERED` if late or already decided | B |
| POST | `/shares/{id}/reject` | `{ reason }` → replanned | B |
| POST | `/shares/{id}/cancel` | `{ reason }` after accept, before any pickup → replanned (D75) | B |
| POST | `/shares/{id}/accept-on-behalf` | ORG_ADMIN, Decision body (D78) | D |

## 6. Sites

| Method | Path | Role | Does | Tier |
|---|---|---|---|---|
| GET | `/sites/{siteId}` | SITE_INCHARGE, ORG_ADMIN | Site profile (exact address per D27), `paused`, `offersPausedUntil`, `pendingOffers`, `today: [{mealServiceId, name, start, end, date, headcount, platesReceived, need, estimated, current, inProgress, yesterdayHeadcount}]` (D107) | B |
| PUT | `/sites/{siteId}/headcount/{date}/{mealServiceId}` | SITE_INCHARGE, ORG_ADMIN | `{ headcount }` for that Meal Service (D92) | B |
| POST | `/sites/{siteId}/pause` | SITE_INCHARGE, ORG_ADMIN | `{ paused: bool, reason? }` Pause Offers; auto-resumes (D92) | B |
| PATCH | `/sites/{siteId}` | SITE_INCHARGE (storagePlates), ORG_ADMIN (also mealServices, diets, canReheat, sensitive, address) | Site settings (D92) | B |
| GET | `/sites/{siteId}/jobs?state=` | SITE_INCHARGE | Incoming / delivered Jobs | B |

## 7. Jobs (Volunteer, Site In-charge)

| Method | Path | Role | Does | Tier |
|---|---|---|---|---|
| GET | `/orgs/{orgId}/open-shares` | VOLUNTEER (Available) | Accepted Shares with unclaimed Plates: areas, unclaimed Plates, distance, Spoilage Clock. No Sensitive Site address (D88) | B |
| GET | `/volunteers/me` | VOLUNTEER | Own VolunteerProfile `{vehicle, capacityPlates, available, trainingCompletedAt}` | B |
| GET | `/volunteers/me/jobs?state=` | VOLUNTEER | Own Jobs | B |
| GET | `/listings/{id}/jobs` | DONOR (own), ORG_ADMIN, PLATFORM_ADMIN | Jobs of a Listing; `position` only on the caller's leg (D27, D103) | B |
| GET | `/sites/{siteId}/jobs` | SITE_INCHARGE, ORG_ADMIN | Jobs coming to a Site; `position` only on the delivery leg | B |
| GET | `/jobs/{id}` | on the Job | Job detail; pickup + Site address once Assigned (D27) | B |
| POST | `/shares/{id}/claim` | VOLUNTEER | `{ plates }` (min 10 unless fewer left, ≤ unclaimed) → new Job, Assigned. `409 PLATES_ALREADY_CLAIMED` if not enough left. Blocked until training flag set (D20, D88) | B |
| POST | `/jobs/{id}/start-trip` | VOLUNTEER | Turns Live Tracking on for this Job (D89) | B |
| POST | `/jobs/{id}/release` | VOLUNTEER | `{ reason }` → Job Cancelled, Plates back to unclaimed (D88) | B |
| POST | `/jobs/{id}/pickup` | VOLUNTEER | `{ checklist, platesActual, holdingState }` + Decision body → Picked Up or Rejected at Pickup | B |
| POST | `/jobs/{id}/split-proof` | VOLUNTEER | `{ photoKey, dishId }` or `{ cannotPhotograph: reason }` (Org Admin notified). Pickup returns `422 SPLIT_PROOF_REQUIRED` without it (D89); first Volunteer only; later Jobs get `splitBy` (D74, D79) | B |
| POST | `/jobs/{id}/handover` | VOLUNTEER | `{ photoKey }` or `{ cannotPhotograph: reason }` → Handed Over; tracking stops; Site reminded once after 10 min (D104) | B |
| POST | `/jobs/{id}/confirm-delivery` | SITE_INCHARGE | Decision body: accept → Delivered (counts actual Plates in Impact); reject + Reason → Discarded | B |
| POST | `/jobs/{id}/site-outcome` | SITE_INCHARGE | `{ outcome: SERVED \| PARTLY_SERVED \| DISCARDED, platesServed?, reason? }`; once, after Delivery; Reason unless all served. `409 OUTCOME_ALREADY_RECORDED` | B |
| POST | `/jobs/{id}/discard` | VOLUNTEER (in transit, Picked Up) | `{ reason }` → Discarded. On arrival the Site rejects via `confirm-delivery` (D104) | B |
| GET | `/orgs/{orgId}/active-jobs` | ORG_ADMIN, PLATFORM_ADMIN | Own Sites + active Jobs with leg, position, Expected Arrival (D27, D104) | B |
| POST | `/jobs/{id}/reassign` | ORG_ADMIN / system | Late Volunteer (D37) | D |

## 8. Location

| Method | Path | Role | Does | Tier |
|---|---|---|---|---|
| POST | `/jobs/{id}/positions` | VOLUNTEER on that Job | `{ positions: [{ lat, lng, accuracyM, at }] }` batched (every ~5–10 s). Rejected unless Job is Assigned/Picked Up/Handed Over | B |
| GET | `/jobs/{id}/position` | Donor (pickup leg), Site In-charge (delivery leg), Org Admin, Platform Admin | Latest position + ETA | B |

The simulator signs in as seeded Volunteer users and calls the same `positions` endpoint (D39).
Map tiles: MapLibre loads Amazon Location map style with a restricted Location API key (map resource only, allowed referrers) — no data access through it.

## 9. Volunteer profile

| Method | Path | Does | Tier |
|---|---|---|---|
| PATCH | `/volunteers/me` | `{ available, vehicle, capacityPlates }` (D25) | B |
| POST | `/volunteers/me/training-complete` | Sets training flag (D20) | S |

## 10. Notifications

| Method | Path | Does | Tier |
|---|---|---|---|
| GET | `/notifications?unread=true` | In-app inbox for active role | B |
| POST | `/notifications/{id}/read` | Mark read | B |
| POST | `/notifications/read-all` | Mark all read for active role | B |
| PUT | `/me/notification-prefs` | `{ email, push }` (D90) | B |
| POST | `/me/push-subscriptions` | `{ endpoint, keys }` Web Push subscription (D90) | B |
| DELETE | `/me/push-subscriptions/{id}` | On sign-out | B |

## 11. Impact

| Method | Path | Auth | Does | Tier |
|---|---|---|---|---|
| GET | `/public/impact?city=delhi&period=TODAY\|WEEK\|WINTER` | none | Meals Served, estimated kg, % served within safe time (D50, D51, D73) | B |
| GET | `/public/impact/views/{view}` | none | `hunger-gap`, `meal-journey`, `funnel`, `live-map`, `festive-calendar` (D53). Area-level only, no addresses | B |
| GET | `/impact/me?period=` | any role | Own scope only (D27): `{role, period, from, to, totals, updatedAt}` + Donor `listings` outcomes, Org Admin `sites` + `trend`, Platform Admin `fairness`. Never safety fields (D51, D108) | B |

Views: `hunger-gap` `{rows: [{areaId, areaName, mealService, headcount, fed, pctFed}]}` · `funnel` `{funnel: {listed, delivered, served, notRecorded, discarded}}` · `festive-calendar` `{from, to, days: [{date, mealsServed}]}` (always this winter) · `live-map` `{hotspots: [{areaId, areaName, lat, lng, radiusMeters, mealsServed}]}` · `meal-journey` `{journey: {listingId, donorType, plates, photoKey, photoUrl, pickupArea, siteArea, steps, timeToPlateMinutes, route, routeKind} | null}` (`route`: road line with 300 m trimmed off each end, `routeKind: ROAD`, or area-centre line, `AREA`; D109`.

Public responses are cached ~60 s (`Cache-Control: public, max-age=60`, D108).

## 12. Org Admin and Platform Admin

| Method | Path | Role | Does | Tier |
|---|---|---|---|---|
| GET | `/orgs/{orgId}/overview` | ORG_ADMIN | `{orgId, sites: [{siteId, name, area, sensitive, paused, offersPausedUntil, today, next, pendingOffers, gaps: {missingHeadcount, unansweredOffers}}], volunteers: [{userId, name, vehicle, status: ON_JOB \| AVAILABLE \| OFF}], activeJobs, feed: [notification]}`; own Organization only; Org part cached 15 s (D107). Map: `/orgs/{orgId}/active-jobs` | B |
| GET | `/admin/orgs?status=` | PLATFORM_ADMIN | Organizations by Verification Status `{items: [{orgId, name, orgType, fssaiNumber?, status, statusReason}]}` (spec "Detail": licence numbers) | S |
| GET | `/admin/donors?status=` | PLATFORM_ADMIN | Donors by status (D91) | S |
| POST | `/admin/orgs/{orgId}/status` | PLATFORM_ADMIN | `{ status: VERIFIED \| SUSPENDED, reason }` (D14, D91) | S |
| POST | `/admin/donors/{donorId}/status` | PLATFORM_ADMIN | `{ status: ACTIVE \| SUSPENDED, reason }` (D91) | S |
| POST | `/admin/orgs/{orgId}/verify` | PLATFORM_ADMIN | Decision body → Verified / rejected (D14, D16) | D |
| GET | `/admin/alerts` | PLATFORM_ADMIN | Unsafe/Expired accepted, unconfirmed hand-overs | S |
| GET | `/admin/safety-metrics?period=` | PLATFORM_ADMIN | `{verdictCounts, unsafeAccepted, rejections: [{step, reason, count}], discards: [{reason, count}], outcomeNotRecorded}` (D51, D93); fairness by area is in `/impact/me` | B |
| POST | `/admin/journeys/{listingId}/hide` | PLATFORM_ADMIN | Hide a public Journey of a meal (D93) | B |

## 13. Designed-only groups
| Path | For |
|---|---|
| `/pledges`, `/pledges/{id}/nothing-left` | Shaadi Pre-Pledge (D40–D44) |
| `/complaints`, `/complaints/{id}/open` | Complaints (D8, D38) |
| `/orgs/{orgId}/documents` | Verification documents + AI report (D16) |

---

## 14. WebSocket

**Connect:** `wss://<ws-id>.execute-api.ap-south-1.amazonaws.com/v1?token=<ID token>&role=<ROLE>:<scopeId>`. Authorizer checks token + role. If the socket drops, the PWA polls the matching REST reads every 5 s until it reconnects (D64).

**Client → server**
| Action | Body | Does |
|---|---|---|
| `subscribe` | `{ listingId }` or `{ jobId }` | Get live events for that item; server checks access |
| `unsubscribe` | same | |
| `ping` | — | Keep-alive |

**Server → client** (every event: `{ type, at, data }`; pushes for a subscription also carry `listingId` or `jobId` at the top level so the PWA can route them; the PWA refetches the item on each event and after a reconnect). Replies to actions: `subscribed` / `unsubscribed` `{ listingId | jobId }`, `pong`, or `error` `{ code: NOT_FOUND | VALIDATION_FAILED }`. A Listing/Job the active role may not see gets `NOT_FOUND`, same as one that does not exist (D27).

Built today: `listing.extracted`/`followUp`/`voiceError`, `listing.changed`, `job.changed`, `notification.new`/`closed`; the finer-grained rows below are Designed (screens refetch on the ids-only pushes instead).

Code: backend `handlers/websocket/`, `handlers/events/live_updates.py`, push helper `adapters/ws_push.py`; PWA `frontend/src/lib/realtime/` (`useLiveResource`).
| Type | To | Data |
|---|---|---|
| `listing.extracted` | Donor | Filled fields + confidence |
| `listing.followUp` | Donor | `{ questionText, audioUrl }` (Polly) |
| `listing.voiceError` | Donor | Transcription / extraction failed, retry hint |
| `listing.changed` | Listing subscribers | `{ event, listingId }` ids only: refetch (Built, D106) |
| `job.changed` | Job subscribers | `{ event, jobId }` ids only, also on each position (Built, D106) |
| `listing.stateChanged` | everyone on Listing | `{ listingId, state }` |
| `offer.new` | Site In-charge | Offer summary + `replyBy` |
| `offer.reminder` | Site In-charge | Half the Reply Window gone (D87) |
| `offer.closed` | Site In-charge | Timed out / withdrawn |
| `matching.exhausted` | Donor | No Site left: Keep trying / Discard (D87) |
| `share.stateChanged` | everyone on Listing | `{ shareId, state, platesAccepted }` |
| `share.needsVolunteers` | Available Volunteers of the Org | Share summary + unclaimed Plates (D88) |
| `job.stateChanged` | everyone on Listing | `{ jobId, state }` |
| `job.position` | allowed watchers (D27) | `{ jobId, lat, lng, etaMin }` |
| `decision.made` | everyone on Listing | Who, accept/reject, Reason |
| `clock.alert` | current holder + everyone on Listing | `{ level: HALF \| FIFTEEN_MIN \| PASSED }` |
| `notification.new` | recipient | Notification summary |
| `notification.closed` | recipient | Someone acted (D34) |
| `impact.updated` | public dashboard subscribers | New totals |

---

## 15. Internal interfaces (not called by the PWA)

| Caller → callee | Purpose |
|---|---|
| S3 event → Transcribe start Lambda | New audio |
| EventBridge (Transcribe done) → extraction Lambda | Bedrock + Follow-up |
| Share workflow (Step Functions) → offer task (callback token) | Wait for Site Decision; accept/reject handlers call `SendTaskSuccess` |
| EventBridge Scheduler → Notifier | Spoilage Clock alerts |
| DynamoDB Streams → aggregator | Stats |
| Notifier → WebSocket `@connections`, SNS email adapter | Delivery of alerts (D81) |

---

## 16. Demo path coverage (D59 → endpoints)

| Beat | Calls |
|---|---|
| Voice listing + follow-up | `POST /uploads`, `POST /listings`, `POST /listings/{id}/voice-turns`, WS `listing.extracted` / `listing.followUp` |
| Verdict | `PATCH /listings/{id}` (preview), `POST /listings/{id}/confirm` |
| Offers + timeout | WS `offer.new`, `POST /shares/{id}/accept`, WS `offer.closed` |
| Volunteer + pickup + kheer split | WS `share.needsVolunteers`, `POST /shares/{id}/claim`, `POST /jobs/{id}/pickup`, `POST /jobs/{id}/split-proof` |
| Live map | `POST /jobs/{id}/positions`, WS `job.position` |
| Delivery + Impact | `POST /jobs/{id}/handover`, `/confirm-delivery`, `/site-outcome`, `GET /public/impact` |
