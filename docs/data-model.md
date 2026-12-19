# Data Model

What AnnaSetu stores, how it is keyed in DynamoDB and S3, and how long it is kept.
Terms: [GLOSSARY.md](../GLOSSARY.md). Lifecycle states: D75. Architecture: [architecture.md](architecture.md) (D80). Decisions: [DECISIONS.md](../DECISIONS.md) (this doc's choices: D82).
Tiers: **Built** · **Stubbed** · **Designed** (D58).

---

## 1. Conventions

| Thing | Rule |
|---|---|
| IDs | ULID strings (sortable by time), prefixed by type in keys: `LST#01J…` |
| Time | ISO 8601 UTC in storage; shown in IST in the UI |
| Quantity | Plates (integer). Donor's original unit kept for estimated kg (D30, D73) |
| Enums | UPPER_SNAKE in storage (`PARTLY_MATCHED`); UI labels from i18n |
| Versioning | Every mutable item has `version` (integer) for optimistic locking (conditional writes) |
| Rules | Every Verdict and Decision stores `rulesVersion` (D5) |
| Deletes | No hard deletes of Listings, Shares, Jobs or Audit entries. Accounts: soft-delete + anonymise (Designed) |

---

## 2. Entities (ER view)

```mermaid
erDiagram
  USER ||--o{ ROLE_MEMBERSHIP : has
  ROLE_MEMBERSHIP }o--o| DONOR : "as Donor"
  ROLE_MEMBERSHIP }o--o| ORGANIZATION : "as Org Admin / Volunteer"
  ROLE_MEMBERSHIP }o--o| SITE : "as Site In-charge"
  ORGANIZATION ||--o{ SITE : runs
  ORGANIZATION ||--o{ VOLUNTEER_PROFILE : has
  DONOR ||--o{ LISTING : creates
  LISTING ||--|{ DISH : contains
  LISTING ||--o{ VOICE_TURN : "Speak-to-List"
  LISTING ||--o{ SHARE : "split into"
  SHARE }o--|| SITE : "offered to"
  SHARE ||--o{ JOB : "carried by"
  JOB }o--o| VOLUNTEER_PROFILE : "assigned to"
  LISTING ||--o{ AUDIT_ENTRY : "trail"
  USER ||--o{ NOTIFICATION : receives
  USER ||--o{ CONNECTION : "WebSocket"
  SITE ||--o{ HEADCOUNT : "per Meal Service per day"
  DONOR ||--o{ PLEDGE : "Designed"
  ORGANIZATION ||--o{ ORG_DOCUMENT : "Designed"
  LISTING ||--o{ COMPLAINT : "Designed"
```

### 2.1 People and organizations

**User** — Built. One login (Cognito `sub`).
| Field | Type | Notes |
|---|---|---|
| userId | string | Cognito `sub` |
| name | string | |
| email | string | Login + email alerts |
| phone | string? | Optional |
| preferredLanguage | `hi` \| `en` | UI, notifications; Follow-up Questions follow speech (D86) |
| notificationPrefs | {email, push} | Both default on (D90) |
| lastActiveRole | string? | `<ROLE>:<scopeId>`; also kept on device (D91) |
| createdAt | time | |

**RoleMembership** — Built (D76). One per role a User holds.
| Field | Type | Notes |
|---|---|---|
| role | `DONOR` \| `SITE_INCHARGE` \| `VOLUNTEER` \| `ORG_ADMIN` \| `PLATFORM_ADMIN` | Mirrors Cognito group |
| scopeId | string | donorId, siteId or orgId the role applies to; none for Platform Admin |
| status | `INVITED` \| `ACTIVE` \| `SUSPENDED` \| `REMOVED` | INVITED → ACTIVE when onboarding completes (D91) |
| onboardedAt | time? | Set when that role's sign-up path is complete |

**Donor** — Built.
| Field | Type | Notes |
|---|---|---|
| donorId | ULID | |
| donorType | string | From config list (D45) |
| businessName | string | |
| fssaiNumber | string? | 14 digits; format-checked (Stubbed, D15) |
| licensedCaterer | {name, fssaiNumber}? | Required when no own number (D15, D70) |
| pickupAddress | {text, lat, lng, area, city} | |
| termsAcceptedAt, termsVersion | time, string | D18; new version must be accepted before next listing (D91) |
| status, statusReason | `ACTIVE` \| `SUSPENDED`, string? | Platform Admin (D91) |
| reliabilityScore | number | Fixed value (Stubbed, D9) |

**Organization** — Built (data) / Stubbed (verification).
| Field | Type | Notes |
|---|---|---|
| orgId | ULID | |
| name, orgType | string | NGO, shelter operator, food bank, community kitchen, govt night shelter |
| verificationStatus | `PENDING` \| `VERIFIED` \| `SUSPENDED` | Seeded `VERIFIED` (D13, D14) |
| fssaiNumber, fssaiExpiry | string, date | |
| darpanId, pan, registrationNo | string? | D13 |
| facilities | {transport, storage, reheating} | Surplus Regs 5(2) |
| city | string | `delhi` for demo |

**Site** — Built.
| Field | Type | Notes |
|---|---|---|
| siteId | ULID | |
| orgId | ULID | |
| name | string | Area-based, e.g. "Shahdara Site 1" (D62) |
| area, city | string | Shown to everyone allowed to see the Site |
| location | {lat, lng} | Approximate, geocoded (D62) |
| exactAddress | string | Returned only per D27 (Sensitive Site: after Assigned) |
| sensitive | bool | Women/family/children (D27) |
| purpose | string | From DUSIB data |
| capacity | int | From DUSIB data |
| diets | [`VEG` \| `NON_VEG` \| `JAIN`] | Accepted Diets |
| canReheat, storagePlates | bool, int | Matching filter (D21, D24) |
| mealServices | [{mealServiceId, name, start, end}] | Time windows, may cross midnight (D92) |
| offersPausedUntil | time? | "Pause Offers"; auto-resumes (D92) |
| reliabilityScore | number | Fixed (Stubbed) |
| source | string | "DUSIB occupancy report, <date>" (D62) |

**Headcount** — Built. One per Site per Meal Service per day (D92).
| Field | Type | Notes |
|---|---|---|
| siteId, date, mealServiceId | | Date = IST date the Meal Service starts |
| headcount | int | Set by Site In-charge |
| platesReceived | int | Updated on each Delivery counted for this Meal Service; Need = headcount − platesReceived |
| estimated, countedJobs | bool, [jobId] | Created by a Delivery before any Headcount; Jobs already counted (D107) |

**VolunteerProfile** — Built.
| Field | Type | Notes |
|---|---|---|
| userId, orgId | | |
| vehicle | `SCOOTER` \| `CAR` | |
| capacityPlates | int | Default per vehicle from config, editable |
| available | bool | D25 |
| trainingCompletedAt | time? | Stubbed one-screen training (D20) |
| reliabilityScore | number | Fixed (Stubbed) |

### 2.2 Food and listing

**Listing** — Built.
| Field | Type | Notes |
|---|---|---|
| listingId, donorId | ULID | |
| state | `DRAFT` \| `OPEN` \| `PARTLY_MATCHED` \| `MATCHED` \| `CLOSED` \| `WITHDRAWN` | D75 |
| plates | int | Total |
| originalQuantity | {value, unit}? | e.g. 40 kg, "2 handi"; for estimated kg (D73) |
| cookedAt | time? | Missing → assumed 2 h before listing (D85) |
| cookedAtUnknown | bool | Donor said "not sure" (D85) |
| holdingState | `HOT` \| `ROOM_TEMP` \| `CHILLED` \| null | Listing default (D71, D85); null → Room temperature |
| servedOrDisplayed | bool? | Surplus Regs 2(1)(d); allowed per D17 |
| pickupAddress, pickupWindow | object | Copied from Donor, editable |
| photoKeys | [string] | ≥1 (D26) |
| verdict | `SAFE` \| `CAUTION` \| `UNSAFE` | Set by Safety Rules only |
| reasons | [{code, params}] | Rendered via i18n |
| safeUntil | time | Can only get earlier after Reassessment (D85) |
| assessedAt | time | Last confirm or Reassessment |
| rulesVersion | string | |
| fssaiLabel | object | D7 Reg 6(3) fields |
| expired | bool | Flag, not a state (D75) |
| aiExtraction | {model, fallbackUsed, confidence per field} | D63 |
| intake | {status: CAPTURING \| PROCESSING \| ASKING \| REVIEW, round, detectedLanguage, turns[]} | D86 |
| fieldSources | {field: AI \| DONOR} | Hand edits never overwritten (D86) |
| catererLicence | {name, fssaiNumber}? | Per Listing, prefilled from profile (D15, D70) |
| ttl | epoch? | Drafts expire after 24 h (D86) |
| journeyHidden | bool | Hidden from public Journey of a meal (D93) |
| excludedSiteIds | [ULID] | Sites that rejected / timed out on this Listing (D87) |
| discardedPlates | int | Discarded by the Donor when no Site left (D23) |
| scheduleIds | [string] | 3 clock-alert schedules (D80) |
| confirmedAt, closedAt | time? | |
| version | int | |

**Dish** — Built.
| Field | Type | Notes |
|---|---|---|
| dishId, listingId | | |
| name | string | As said/confirmed by Donor |
| foodCategories | [string] | Safety Rules list (D85); AI suggests, Donor confirms |
| holdingState | `HOT` \| `ROOM_TEMP` \| `CHILLED` \| null | null = Listing default (D85) |
| diet | `VEG` \| `NON_VEG` \| `JAIN` | |
| allergens | [string] | Extra, not legally required (D7) |
| indivisible | bool | Default false (D74) |
| plates | int? | Share of total if known |

**VoiceTurn** — Built. One per Donor voice note or Follow-up Question.
| Field | Type | Notes |
|---|---|---|
| listingId, turnNo | | |
| speaker | `DONOR` \| `SYSTEM` | |
| audioKey | string? | Expires at 30 days (D33) |
| transcript / questionText | string | Kept |
| language | string | Detected |

### 2.3 Matching and delivery

**Share** — Built. One per Offer (D72, D75).
| Field | Type | Notes |
|---|---|---|
| shareId, listingId, siteId | | |
| parentShareId | ULID? | Set when replanned from a rejected / timed-out / partial Share |
| state | `OFFERED` \| `ACCEPTED` \| `REJECTED` \| `TIMED_OUT` \| `WITHDRAWN` \| `CANCELLED` \| `COMPLETED` | D75 |
| platesOffered, platesAccepted | int | Partial accept (D74) |
| platesUnclaimed | int | Not yet Claimed by Volunteers; conditional write on Claim (D88) |
| dishes | [{dishId, plates, ratio}] | Includes Indivisible Dish ratios |
| matchScore, matchFactors | number, {need, margin, travel, volunteers, fairness} | Inputs kept for the Audit Log (D87) |
| matchRulesVersion | string | Config version used |
| isTopUp | bool | Top-up Offer (D75, D87) |
| matchReason | {distanceKm, travelMin, need, marginMin} | Rendered via i18n |
| caution | bool | Arrival after Safe-until risk (D21) |
| offeredAt, replyBy | time | Reply window (D22, D23) |
| decidedBy, decidedAt, reason | | |
| workflowExecutionArn, taskToken | string | Step Functions (D80); token never sent to clients |
| version | int | Conditional write: `OFFERED → ACCEPTED` (D80) |

**Job** — Built.
| Field | Type | Notes |
|---|---|---|
| jobId, shareId, listingId, siteId, orgId | | |
| volunteerId | string? | Set at Assigned |
| state | `ASSIGNED` \| `PICKED_UP` \| `HANDED_OVER` \| `DELIVERED` \| `REJECTED_AT_PICKUP` \| `DISCARDED` \| `CANCELLED` | D75 |
| plates, platesActual | int | Actual counted at pickup |
| checklist | {look, smell, packaging, holdingState, dietsApart, …} | Pickup Checklist answers |
| splitProofKey | string? | First Volunteer divides Indivisible Dish (D74) |
| splitBy | jobId? | On later Jobs: who divided |
| handoverPhotoKey | string? | D75 |
| tripStartedAt | time? | Live Tracking window starts (D89) |
| checklistReasons | [{code, params}] | One per "No" (D89) |
| splitDuty | bool | This Job must upload Split Proof (D89) |
| cannotPhotographReason | string? | Split Proof camera failure (D89) |
| expectedArrival | time? | Live recompute (D87) |
| siteOutcome | `SERVED` \| `DISCARDED` \| null | After Delivered |
| deliveredAt, deliveredWithinSafeTime | time, bool | For "% served within safe time" (D51) |
| trackerDeviceId | string | `JOB#<jobId>`: positions tied to the Job, not the person |
| version | int | |

### 2.4 Records and messaging

**AuditEntry** — Built. Append-only (D5, D80).
| Field | Type | Notes |
|---|---|---|
| listingId, at, entryId | | |
| entity, entityId | `LISTING` \| `SHARE` \| `JOB` \| … | |
| action | string | e.g. `SHARE_ACCEPTED`, `JOB_PICKED_UP`, `VERDICT_SET` |
| fromState, toState | string? | |
| actorUserId, actorRole | | `SYSTEM` for automatic steps |
| decision | `ACCEPT` \| `REJECT` \| null | D61 |
| reason | string? | Required on every Decision |
| verdict, safeUntil, rulesVersion | | Snapshot at the time |
| evidence | {photoKeys, checklist, transcript} | |
| plates, holdingState, area | | Sch-II record fields (D7) |

**Notification** — Built.
| Field | Type | Notes |
|---|---|---|
| userId, at, notificationId | | |
| type | string | `OFFER_NEW`, `CLOCK_50`, `DECISION`, … |
| listingId, entityId | | |
| dedupeKey | string | `<type>#<entityId>#<userId>`: no duplicates (D34) |
| readAt, closedAt | time? | Closed when someone acts |
| actionNeeded | bool | Also email + push (D90) |
| closesOn | [eventType] | Events that close it (D34) |
| deepLink | string | Screen + role to open |
| channelsSent | {inApp, email, push} | |
| ttl | epoch | 30 days |

**PushSubscription** — Built (D90). `{userId, subscriptionId, endpoint, keys, userAgent, createdAt}`; deleted on sign-out or HTTP 404/410.

**Connection** — Built. `{userId, connectionId, role, scopeId, connectedAt}`, expires after 24 h. Lives in the `connections` table (§3.4, ADR 0002).

**Stats** — Built (D46, D73).
| Field | Type | Notes |
|---|---|---|
| scope | `CITY#delhi` \| `SITE#…` \| `MEAL#<siteId>#<mealServiceId>` \| `AREA#…` \| `DONOR#…` \| `ORG#…` \| `VOL#<userId>` | Meal Service scope (D92); area ids from `impact_rules_v1.json` (D108) |
| period | `DAY#2026-12-19` \| `TOTAL` | |
| mealsServed, estimatedKg | number | Confirmed Deliveries only |
| platesListed, platesDelivered, platesServed, platesDiscarded | int | D53 funnel |
| deliveredWithinSafeTime | int | D51 |
| platesOutcomeNotRecorded | int | Delivered without Site Outcome (D89) |
| verdictCounts, unsafeAccepted | {safe, caution, unsafe}, int | Platform Admin only (D51) |
| rejectionsByReason, discardsByReason | {code: int} | Platform Admin only (D51) |

### 2.5 Designed only
| Entity | Key fields |
|---|---|
| Pledge (D40–D44) | donorId, eventAt, venue, guests, menu, expectedPlates, readyAt, softReserves[{siteId, plates}], state |
| OrgDocument (D13, D16) | orgId, docType, s3Key, extracted fields, aiReport {result, reasons}, decidedBy |
| Complaint (D8, D38) | listingId, raisedBy, text/audioKey, openedAt, escalationStep, state |
| DonorStaff (D77) | donorId, userId, role |
| Feedback (D9) | entity, ratings, checklist trends → reliability scores |

---

## 3. DynamoDB tables (D80)

All tables: on-demand capacity, encryption at rest, point-in-time recovery on (`demo`, `prod`).

### 3.1 `core` table (single table, Streams on)

| Item | PK | SK |
|---|---|---|
| User | `USER#<userId>` | `PROFILE` |
| RoleMembership | `USER#<userId>` | `ROLE#<role>#<scopeId>` (`ROLE#PLATFORM_ADMIN` for the unscoped role) |
| Notification | `USER#<userId>` | `NOTIF#<notificationId>` (ULID: sorts by time) |
| Notification dedupe marker | `USER#<userId>` | `NOTIFKEY#<dedupeKey>` (same transaction, D34) |
| PushSubscription | `USER#<userId>` | `PUSH#<subscriptionId>` |
| Donor | `DONOR#<donorId>` | `PROFILE` |
| Organization | `ORG#<orgId>` | `PROFILE` |
| Site | `ORG#<orgId>` | `SITE#<siteId>` |
| VolunteerProfile | `ORG#<orgId>` | `VOL#<userId>` |
| Headcount | `SITE#<siteId>` | `HC#<date>#<mealServiceId>` |
| Headcount reminder sent (marker, D107) | `SITE#<siteId>` | `HCREMIND#<date>#<mealServiceId>` |
| Listing | `LST#<listingId>` | `META` |
| Dish | `LST#<listingId>` | `DISH#<dishId>` |
| VoiceTurn | `LST#<listingId>` | `VOICE#<turnNo>` |
| Share | `LST#<listingId>` | `SHARE#<shareId>` |
| Job | `LST#<listingId>` | `JOB#<jobId>` |
| ProcessedEvent (consumer idempotency, TTL 7 days) | `EVT#<eventId>` | `CONSUMER#<consumer>` |

Everything about one Listing (Dishes, Shares, Jobs, voice) is one item collection: one query loads a whole Listing screen and its notification recipients.

**Global secondary indexes**
| GSI | PK | SK | Serves |
|---|---|---|---|
| `GSI1` | `DONOR#<donorId>` | `LST#<state>#<createdAt>` | Donor's Listings by state |
| `GSI2` | `SITE#<siteId>` | `SHARE#<state>#<offeredAt>` / `JOB#<state>#<at>` | Site's open Offers and incoming Jobs |
| `GSI3` | `VOL#<userId>` | `JOB#<state>#<at>` | Volunteer's Jobs |
| `GSI4` | `ORG#<orgId>#OPENSHARES` (sparse, only Accepted Shares with unclaimed Plates) | `<at>` | Shares waiting for Volunteers in an Org (D88) |
| `GSI5` | `ORG#<orgId>#AVAILABLE` (sparse, only `available=true`) | `VOL#<userId>` | Available Volunteers to alert |
| `GSI6` | `CITY#<city>#SITES` | `SITE#<siteId>` | Candidate Sites for matching |
| `GSI7` | `ENTITY#<id>` (Share/Job id) | `META` | Look up a Share or Job by id alone (from workflows, APIs) |
| `GSI8` | `MEMBERS#<role>[#<scopeId>]` on ACTIVE RoleMemberships; `CLOSE#<closeKey>` on open closable Notifications (removed on close) | `USER#<userId>` / `<type>#<userId>` | Notification recipients by role; close-on-act (D105) |

Matching loads all Verified Sites in the city (tens, not thousands) and filters by distance in the domain. Production at larger scale: geohash-prefixed key (Designed).

### 3.2 `audit` table
| PK | SK | GSI `byActor` |
|---|---|---|
| `LST#<listingId>` | `<at>#<entryId>` | PK `USER#<actorUserId>`, SK `<at>` |
App IAM roles get `PutItem` only, never `UpdateItem` / `DeleteItem` (D80).

### 3.3 `stats` table
| PK | SK |
|---|---|
| `<scope>` | `<period>` |
Updated by the impact aggregator (domain events on the bus, D108) with atomic `ADD`. Idempotent: each event's updates and an `EVT#<eventId>` / `APPLIED` marker (TTL 7 days) are one transaction. Map counters (`verdictCounts`, `…ByReason`) are stored as flat `map.key` attributes and folded on read. Journey index: `JOURNEYS#<city>` / `<deliveredAt>#<jobId>` → `{listingId, jobId, deliveredAt}`.

### 3.4 `connections` table (ADR 0002)
| Item | PK | SK |
|---|---|---|
| Connection | `CONN#<connectionId>` | `META` |
| Subscription | `SUB#LST#<listingId>` / `SUB#JOB#<jobId>` | `CONN#<connectionId>` |

TTL on `ttl` (24 h). GSIs (keys only): `byConnection` (`connectionId`, `pk`) for cleanup; `byUser` (`userId`, `connectionId`, Connection items only) for pushes to a user. No Streams.

### 3.5 Attribute names
Keys are generic: `pk`, `sk` on every table; `core` GSIs use `gsi1pk`/`gsi1sk` … `gsi7pk`/`gsi7sk`; `audit` GSI uses `byActorPk`/`byActorSk`. Items carry only the GSI attributes they need (sparse indexes).

---

## 4. Access patterns

| # | Pattern | How |
|---|---|---|
| 1 | Load a Listing with Dishes, Shares, Jobs | Query `core` PK `LST#id` |
| 2 | Donor's active Listings | `GSI1` PK `DONOR#id`, SK begins_with `LST#OPEN` etc. |
| 3 | Site's pending Offers | `GSI2` PK `SITE#id`, SK begins_with `SHARE#OFFERED` |
| 4 | Site's incoming Jobs | `GSI2` SK begins_with `JOB#PICKED_UP` / `JOB#HANDED_OVER` |
| 5 | Volunteer's current Job | `GSI3` PK `VOL#id` |
| 6 | Jobs waiting for Volunteers in an Org | `GSI4` |
| 7 | Available Volunteers in an Org | `GSI5` |
| 8 | Candidate Sites + Need for the target Meal Service | `GSI6` + batch get `SITE#id / HC#date` |
| 9 | Accept an Offer (first wins) | `TransactWriteItems`: Share update with condition `state = OFFERED AND version = :v` + Audit put (cross-table) |
| 10 | Any state change | Same pattern: conditional update + Audit put in one transaction |
| 11 | User's roles | Query `core` PK `USER#id`, SK begins_with `ROLE#` |
| 12 | User's notifications / connections | Query `core` PK `USER#id`, SK begins_with `NOTIF#` / `CONN#` |
| 13 | Audit trail of a Listing | Query `audit` PK `LST#id` |
| 14 | Public totals | Get `stats` `CITY#delhi` / `TOTAL` + day range query |
| 15 | Share/Job by id | `GSI7` |

---

## 5. S3 layout (media bucket, private)

| Prefix | Contents | Retention |
|---|---|---|
| `audio/<listingId>/<turnNo>.webm` | Donor voice notes | **Deleted after 30 days** (lifecycle, D33) |
| `tts/<listingId>/<turnNo>.mp3` | Polly Follow-up Questions | 30 days |
| `photos/<listingId>/<n>.jpg` | Listing photos (evidence) | Kept with Audit Log |
| `proof/<jobId>/split.jpg`, `proof/<jobId>/handover.jpg` | Split Proof, Hand-over | Kept with Audit Log |
| `transcribe/<listingId>/` | Transcribe output JSON | 30 days (transcript copied into VoiceTurn) |
| `orgdocs/<orgId>/` | Verification documents | Designed, separate bucket |

Uploads use short-lived presigned URLs scoped to one key; images resized/EXIF location stripped before display (Designed: server-side strip; Built: client-side resize).

---

## 6. Config files (versioned data, `backend/src/annasetu/config/`)

| File | Holds |
|---|---|
| `safety_rules_v<N>.json` | Food Categories, holding limits per Holding State, discard list, worst-case defaults, Reason codes (D7, D19) |
| `match_weights_v<N>.json` | Score weights, start radius, reply window, minimum Share, max Shares (D21, D22, D24) |
| `escalation_v<N>.json` | Ladder steps, wait times (D34) |
| `donor_types.json` | Donor Types + licence rule (D45, D70) |
| `vehicles.json` | Default carrying capacity per vehicle: only prefills the Volunteer's profile (D88) |
| `impact.json` | Grams per Plate (D48) |
| `models.json` | Bedrock model / profile IDs, confidence threshold (D63) |

The version string (e.g. `safety_rules_v1`) is what goes into `rulesVersion`.

---

## 7. Personal data and retention

| Data | Where | Who sees | Kept |
|---|---|---|---|
| Name, email, phone | User | Self; Org Admin for own members; Platform Admin | While account active |
| Donor pickup address | Donor, Listing | Assigned Volunteer, Site of an accepted Share, Platform Admin | With Listing |
| Sensitive Site exact address | Site | Assigned Volunteer only, after Assigned; Org Admin; Platform Admin | While Site active |
| Volunteer live location | Amazon Location Tracker, device = `JOB#<jobId>` | Per D27, only while Job active | Tracker history 30 days (to verify) |
| Voice audio | S3 | Donor, Platform Admin | 30 days |
| Transcripts, photos, checklist, Decisions | VoiceTurn, S3, Audit | Per Listing access | Kept (legal traceability, D8). Production retention period: legal check (D18) |
| Aadhaar | — | — | **Never stored** (D13) |
| Shelter staff names/phones | — | — | **Never stored** in seed (D62) |

---

## 8. Seed data (D62)
`data/seed/` JSON: 3 Organizations, 6 Sites (DUSIB-based, area names, real capacity + purpose, geocoded coordinates, `sensitive` set for women/family/children), 15 VolunteerProfiles, 3 Donors, Headcount for demo night, one Platform Admin. Loaded by `scripts/seed.py`; idempotent (re-run safe).
