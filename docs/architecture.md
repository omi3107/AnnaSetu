# Architecture

How AnnaSetu is built on AWS: the whole system, and the must-have demo subset.
Terms: [GLOSSARY.md](../GLOSSARY.md). Flow: [flow.md](flow.md). Decisions: [DECISIONS.md](../DECISIONS.md) (stack: D63–D65; this doc's choices: D80).
Tiers: **Built** · **Stubbed** · **Designed** (D58). Data shapes are in `data-model.md`; endpoints in `api.md` (next steps).

---

## 1. Principles

| Principle | How | Source |
|---|---|---|
| Data stays in India | Everything in `ap-south-1` (Mumbai). Bedrock via `in.` inference profiles. **Demo exception (D111):** speech-to-text in the browser and Gemini Flash for extraction and questions, because the demo account cannot use Bedrock or Transcribe | D63, D111 |
| Pure domain core | Safety Rules, matching, splitting, state machine = plain Python in `domain/`, no AWS imports. Adapters wrap AWS; handlers wire both | CLAUDE.md, D67 |
| Rules are data | Safety Rules, match weights, thresholds, model IDs = versioned files in `config/`. Every judgement records its version | D5, D21 |
| Notify, never block | Engine returns Verdict + Reasons; people decide; every Decision → Audit Log | D6, D10 |
| Need-to-know location | Role checks on the server for every location read | D27 |
| Serverless, pay per use | Lambda, DynamoDB on-demand, Step Functions, no servers to run | D64 |
| One code path for demo and real | Simulator uses the same API as a real phone | D39 |

---

## 2. Full system diagram (all tiers)

```mermaid
flowchart TB
  classDef built fill:#d8f0dc,stroke:#2e7d32,color:#000
  classDef stubbed fill:#fff4cc,stroke:#b08800,color:#000
  classDef designed fill:#eeeeee,stroke:#888,stroke-dasharray:4 3,color:#555

  subgraph Clients
    PWA[React PWA<br/>Donor · Site In-charge · Volunteer · Org Admin · Platform Admin]:::built
    PUB[Public dashboard<br/>no login]:::built
    SIM[Volunteer simulator<br/>Lambda script]:::built
    CAP[Capacitor app<br/>background GPS]:::designed
  end

  subgraph Edge
    AMP[Amplify Hosting]:::built
    COG[Cognito<br/>user pool + role groups]:::built
    REST[API Gateway REST]:::built
    WS[API Gateway WebSocket<br/>+ 5 s polling fallback]:::built
    WAF[AWS WAF]:::designed
  end

  subgraph Compute[Lambda handlers - Python]
    LST[Listing API]:::built
    VOICE[Voice pipeline<br/>extract + follow-up]:::built
    SAFE[Safety check<br/>domain: Safety Rules]:::built
    MATCH[Matching + splitting<br/>domain]:::built
    OFFER[Offer / Job API<br/>Decisions]:::built
    LOC[Location API]:::built
    NOTIF[Notifier]:::built
    STATS[Impact aggregator]:::built
    ADMIN[Admin API<br/>verification]:::stubbed
    VERIFY[AI org verification]:::designed
    PLEDGE[Pre-Pledge]:::designed
    CMPL[Complaints]:::designed
  end

  subgraph Orchestration
    SFN[Step Functions<br/>Share workflow · Job workflow]:::built
    SCHED[EventBridge Scheduler<br/>Spoilage Clock alerts]:::built
    EB[EventBridge rules<br/>Transcribe job done]:::built
  end

  subgraph AI[AI and media]
    TR[Transcribe<br/>hi-IN / en-IN]:::built
    BR[Bedrock<br/>Haiku 5.5 → Opus 5.5 fallback]:::built
    POLLY[Polly<br/>Hindi voice]:::built
    TX[Textract]:::designed
  end

  subgraph Geo[Amazon Location]
    ROUTES[Routes<br/>car / scooter]:::built
    TRK[Tracker]:::built
    MAPS[Maps tiles → MapLibre]:::built
    PLACES[Places geocoding<br/>seed Sites]:::built
  end

  subgraph Data
    DDB[(DynamoDB core table<br/>+ Streams)]:::built
    AUD[(Audit Log table<br/>append-only)]:::built
    STAT[(Stats table)]:::built
    CONN[(WebSocket connections)]:::built
    S3M[(S3 media<br/>audio 30-day expiry · photos · Split Proof)]:::built
    S3D[(S3 org documents)]:::designed
    ATH[S3 + Athena analytics]:::designed
  end

  subgraph Messaging
    SNS[SNS email]:::built
    SMS[SMS / WhatsApp]:::designed
  end

  subgraph Ops
    CW[CloudWatch logs, metrics, alarms<br/>X-Ray]:::built
    CFG[config/ versioned files<br/>rules · weights · model IDs]:::built
  end

  PWA --> AMP
  PWA --> COG
  PWA --> REST
  PWA <--> WS
  PUB --> REST
  SIM --> REST
  CAP -.-> REST
  WAF -.-> REST

  REST --> LST & OFFER & LOC & STATS & ADMIN
  PWA -- presigned upload --> S3M
  S3M --> TR
  TR --> EB --> VOICE
  VOICE --> BR
  VOICE --> POLLY --> S3M
  LST --> SAFE
  SAFE --> SCHED
  SAFE --> MATCH
  MATCH --> ROUTES
  MATCH --> SFN
  SFN --> OFFER
  SFN --> NOTIF
  SCHED --> NOTIF
  OFFER --> SFN
  LOC --> TRK
  PWA --> MAPS
  NOTIF --> WS
  NOTIF --> SNS
  NOTIF -.-> SMS

  LST & OFFER & MATCH & SAFE & ADMIN --> DDB
  LST & OFFER & SAFE --> AUD
  DDB -- Streams --> STATS --> STAT
  WS --- CONN
  DDB -.-> ATH

  ADMIN -.-> VERIFY
  VERIFY -.-> TX
  VERIFY -.-> BR
  VERIFY -.-> S3D
  PLEDGE -.-> SCHED
  PLEDGE -.-> MATCH
  CMPL -.-> SFN

  Compute --> CW
  Compute --> CFG
```

Legend: green = Built · yellow = Stubbed · grey dashed = Designed.

---

## 3. Must-have demo diagram (Built path only, D59)

```mermaid
flowchart LR
  classDef user fill:#e3f2fd,stroke:#1565c0,color:#000
  classDef aws fill:#fff3e0,stroke:#e65100,color:#000
  classDef data fill:#ede7f6,stroke:#4527a0,color:#000

  D[Donor phone<br/>PWA]:::user
  S[Site In-charge<br/>PWA]:::user
  V[Volunteer phone<br/>PWA]:::user
  SIM[Simulator]:::user
  P[Public dashboard]:::user

  AMP[Amplify Hosting + Cognito]:::aws
  API[API Gateway<br/>REST + WebSocket]:::aws
  L[Lambda handlers<br/>Safety Rules · matching · state machine]:::aws
  TR[Transcribe]:::aws
  BR[Bedrock<br/>Claude Haiku 5.5]:::aws
  PO[Polly]:::aws
  SF[Step Functions<br/>offer · timeout · re-offer]:::aws
  SC[EventBridge Scheduler<br/>clock alerts]:::aws
  LOC[Location Service<br/>Routes · Tracker · Maps]:::aws
  SNS[SNS email]:::aws

  S3[(S3<br/>voice · photos · Split Proof)]:::data
  DB[(DynamoDB<br/>Listings · Shares · Jobs · Audit Log · Stats)]:::data

  D -- 1 voice + photo --> S3
  S3 -- 2 --> TR -- 3 transcript --> L
  L -- 4 extract fields --> BR
  L -- 5 follow-up audio --> PO --> D
  L -- 6 Verdict + Safe-until --> DB
  L -- 7 clock alerts --> SC
  L -- 8 plan Shares, routes --> LOC
  L -- 9 start offers --> SF
  SF -- 10 Offer --> S
  S -- 11 I accept --> API --> SF
  SF -- 12 timeout → next Site --> S
  SF -- 13 Job alert --> V
  V -- 14 checklist, Split Proof --> S3
  V -- 15 live GPS --> API --> LOC
  SIM -- same API --> API
  S -- 16 confirm Delivery --> API --> DB
  DB -- 17 Streams → Stats --> P
  L -- alerts --> SNS
  D & S & V --- AMP
```

Numbers follow the story in flow.md §1. Simulated movement is labelled in the video (D39).

---

## 4. Components

### 4.1 Frontend — Built
- React + TypeScript + Vite PWA on Amplify Hosting (D55, D65). Feature folders under `frontend/src/features/<feature>/`.
- Auth: Cognito user pool via Amplify UI. One user may be in several role groups; the active role is sent with each request and checked on the server against the user's groups (D76).
- Real-time: WebSocket for Offers, Job alerts, clock alerts, live location; falls back to polling every 5 s when the socket drops (D64).
- Maps: MapLibre with Amazon Location map tiles (D27 visibility enforced by the API, not the map).
- i18n: react-i18next, Hindi/English. UI kits: Material 3 mobile, Untitled UI desktop, shared tokens (D56).
- Offline-tolerant basics: app shell cached; uploads retry. Full offline queue: Designed.

### 4.2 API layer — Built
- **REST** (Cognito authorizer) for commands and reads. Public dashboard endpoints have no auth, return city-level totals only, and are cached (D50).
- **WebSocket** (`$connect` authorizes with the Cognito token) for server → client pushes. Connection IDs stored per user + role.
- Every handler: validate input → check role + ownership (D27) → call domain → write state + Audit Log in one DynamoDB transaction → emit notifications.

### 4.3 Voice pipeline (Speak-to-List) — Built
1. PWA records audio (record-then-upload) and uploads audio + photos straight to S3 with presigned URLs.
> **Demo providers (D111):** the browser turns speech into text (Web Speech API) and sends a text Turn; Gemini Flash replaces Bedrock in steps 4 and 6 (`intake_ai.json` `provider`). Steps 2–3 run only with `provider: bedrock` and `VITE_VOICE_UPLOAD=on`.

2. S3 event starts a Transcribe job (Hindi/English; Hinglish accuracy test on day 1, D29).
3. EventBridge rule on "Transcribe job completed" invokes the extraction Lambda.
4. Bedrock (Claude Haiku 5.5, `in.` profile) receives transcript + photos and returns fields with per-field confidence as JSON. Output is validated against a schema.
5. Schema failure or low-confidence field → retry once with Claude Opus 5.5 (`in.` profile); every fallback is logged as a metric (D63).
6. Missing/unclear fields → Bedrock writes a Follow-up Question in the Donor's language → Polly speaks it → audio to S3 → pushed to the PWA. The answer re-enters at step 1.
7. Donor confirms the form. AI never sets the Verdict (D5).
- Audio objects expire after 30 days (S3 lifecycle); transcripts stay in the Audit Log (D33).

### 4.4 Safety check — Built
- Pure function in `domain/`: Dishes + Food Categories + Cooked Time + Holding State + Rules Version → Verdict, Reasons, Safe-until. Riskiest Dish decides; missing data = worst case (D5, D7, D19).
- Generates FSSAI Label fields (D7).
- On confirm: creates three one-time EventBridge Scheduler schedules (50% left, 15 min left, Safe-until) targeting the Notifier. The Notifier checks current state first, so a schedule for a Closed Listing does nothing (D34).

### 4.5 Matching, splitting and Offers — Built
- **Matching (domain):** filter → Match Score → plan Shares from Need → Spoilage Clock check per Share (D21, D24, D74). Travel times from Amazon Location Routes (car / scooter; truck unsupported in India).
- **Share workflow (Step Functions Standard, one per Share):** send Offer → wait for the Site's Decision with a callback token and the reply-window timeout → on accept: create Jobs → on reject / timeout: call matching to replan those Plates (a new Share = a new workflow). Reply window shrinks as Safe-until nears (D23).
- **First accept wins:** the accept handler moves the Share `Offered → Accepted` with a DynamoDB conditional write; a late or second accept fails the condition and gets "already offered elsewhere" (D75).
- **Partial accept:** accepted Plates stay; the rest goes back to matching (D74).

### 4.6 Jobs and live tracking — Built
- On accept: the Share's Plates become unclaimed; alerts go to Available Volunteers of the Site's Organization. Each Volunteer Claims Plates (prefilled from profile, min 10); a Job is created per Claim (D88).
- **Volunteer alert loop (Step Functions, per Share):** unclaimed Plates → wait → (Built) re-alert; (Designed) Org Admin → cross-org re-match (D34, D36).
- Location API: the Volunteer phone (or simulator) posts positions → Lambda checks the Job is active → Amazon Location Tracker update → pushes to allowed watchers only (Donor during pickup, Site In-charge during delivery, Org Admin) over WebSocket (D27, D39).
- Sensitive Site address is returned by the API only after the Volunteer is Assigned (D27).
- Split Proof and Hand-over photos: presigned S3 upload, key stored on the Job, entry in Audit Log (D74, D75).

### 4.6a Domain events bus — Built (D84)
- After each committed state change, the handler publishes a domain event (e.g. `ShareAccepted`, `JobDelivered`) to the custom EventBridge bus `annasetu-domain`.
- Rules route events to subscribers: Notifier, Share/Job workflows, and later Designed features. Subscribers are idempotent on `eventId`; failures go to an SQS dead-letter queue with an alarm.
- Production: transactional outbox (Streams → EventBridge Pipes) so no event is lost (Designed).
- Code: `adapters/unit_of_work.py` (state change + Audit entry in one transaction, then publish), `adapters/event_publisher.py` (retry → DLQ), `adapters/idempotency.py` (consumers skip duplicate `eventId`s). Infra: `infra/annasetu_infra/grants.py` (`grant_state_changes`, audit PutItem only), `EventsStack.subscribe` (rule + target DLQ).

### 4.7 Notifications — Built
- Notifier Lambda subscribes to domain events (D84), decides recipients from the Listing (D61, personas §4), writes an in-app notification, pushes over WebSocket, and sends email through an email adapter: SNS for the demo, SES in production (D35, D81).
- No duplicates: one notification per (event, recipient) key; alerts close when someone acts (D34).
- Action-needed alerts also go by Web Push (VAPID, `pywebpush`; key in Secrets Manager) and email (D90).
- SMS (DLT) and WhatsApp: Designed.

### 4.8 Audit Log — Built
- Append-only table. Written in the same transaction as the state change it records: who, role, when, action, Reason, photo keys, checklist answers, Rules Version (D5, D7 Sch-II).
- No updates or deletes from app code; corrections are new entries (D75).

### 4.9 Impact — Built
- DynamoDB Streams on the core table → aggregator Lambda → Stats table (Meals Served, estimated kg, per Site / area / day). Only confirmed Deliveries count (D46, D73).
- Public, Donor, Org Admin and Platform Admin views read the Stats table with role filters (D50, D51).
- Later: export to S3 + Athena for analytics; no QuickSight (D46).

### 4.10 Admin and verification — Stubbed / Designed
- Stubbed: Organizations seeded as Verified; licence numbers format-checked (D13–D15, D70).
- Designed: documents to S3 → Textract → Bedrock report → Platform Admin decides (D16).

### 4.11 Seed and simulator — Built
- `scripts/` seed loader writes ~3 Organizations, 6 DUSIB-based Sites (coordinates geocoded with Amazon Location Places), 15 Volunteers, 3 Donors (D62).
- Simulator Lambda moves Volunteers along real routes by calling the same Location API as a phone (D39).

---

## 5. Security and privacy

| Area | Control |
|---|---|
| Identity | Cognito; role groups; active role checked per request (D76) |
| Authorization | Server-side role + ownership checks on every read/write; location reads limited by D27 |
| Data in transit / at rest | HTTPS only; DynamoDB and S3 encrypted at rest (AWS-managed keys); S3 buckets private, presigned URLs short-lived |
| Least privilege | One IAM role per Lambda with only the actions it needs (CDK grants) |
| Personal data | No Aadhaar; no shelter staff names/phones in seed; Sensitive Site addresses hidden until Assigned; audio deleted at 30 days (D13, D27, D33, D62) |
| Residency | All resources in `ap-south-1`; Bedrock through `in.` profiles only (D63) |
| Abuse | API throttling (API Gateway usage limits). WAF: Designed |
| Audit | Append-only Audit Log; CloudTrail on (default) |

---

## 6. Infrastructure as code (CDK, Python) — Built

| Stack | Holds |
|---|---|
| `AuthStack` | Cognito user pool, role groups, app client |
| `DataStack` | DynamoDB tables (core + Streams, Audit Log, Stats, connections), S3 media bucket with lifecycle |
| `EventsStack` | EventBridge bus `annasetu-domain-<stage>`, dead-letter queue + alarm (D84) |
| `ApiStack` | REST + WebSocket APIs, handler Lambdas |
| `WorkflowStack` | Step Functions (Share, Job), Scheduler group + role, EventBridge rules |
| `AiStack` | Transcribe/Bedrock/Polly permissions, extraction Lambda |
| `GeoStack` | Location Tracker, route calculator, map, place index |
| `MessagingStack` | SNS topic(s), Notifier |
| `FrontendStack` | Amplify Hosting app |
| `ObservabilityStack` | Dashboards, alarms (errors, Bedrock fallbacks, workflow failures) |

Environments: `dev` (each developer) and `demo`. `prod`: Designed. Nothing is deployed without the user's OK (CLAUDE.md). Commands and deploy steps: [`infra/README.md`](../infra/README.md).

---

## 7. Code layout

```
backend/src/annasetu/
  domain/     safety/, matching/, splitting/, lifecycle/  ← pure, TDD (D67)
  adapters/   dynamo, s3, bedrock, transcribe, polly, location, sns, scheduler, sfn
  handlers/   rest/, websocket/, events/, workflows/
  config/     safety_rules_vN.json, match_weights.json, models.json, thresholds.json
infra/        CDK app + stacks
frontend/src/ app/, features/<feature>/, design/, i18n/, lib/
scripts/      seed loader, simulator
```

---

## 8. Cost notes (assumptions, verify before deploy)
- Most services fit free tiers at demo volume. Main variable costs: Bedrock tokens, Transcribe minutes, Location requests, Step Functions transitions.
- Bedrock: Haiku 5.5 for almost all calls; Opus 5.5 only on fallback. Check AWS credits cover Claude on Bedrock (D63).
- Set an AWS Budget alarm before the first deploy.

---

## 9. To verify (facts not yet checked)
- `in.` inference profiles: which India Regions they route to (Mumbai only, or also Hyderabad); both keep data in India.
- Transcribe: Hindi/English quality on Hinglish speech (D29).
- Polly: which Hindi voices are available in `ap-south-1`.
- Amazon Location: scooter travel mode coverage in Delhi; map tile licence terms for a public demo.
- SNS email: demo recipients must confirm their subscription before the demo (D81).
- Bedrock model IDs and pricing in `ap-south-1` for Claude Haiku 5.5 / Opus 5.5.
