# Reference video analysis

Source: "Quench: Serverless Water Control Room for Plastic-Free Events | Built on AWS" (YouTube, `9mnuVYX-nVo`), a past Environmental Hacks 2026 entry.
Goal: copy its **format** (not its content) for the AnnaSetu demo video.
Method: page text + YouTube transcript + ~20 frames sampled at known timestamps. Paraphrased only.

## 1. Basics

| | |
|---|---|
| Length | **2:51** (171 s), under the 3-min limit with ~9 s to spare |
| Aspect | **Landscape 16:9** (854×480 served; likely recorded at 1080p) |
| Pacing | Fast. ~160 wpm narration, no pauses. A new visual every 3–8 s. Problem 45 s, product 60 s, proof 15 s, AWS 40 s, close 10 s |
| Chapters | None set on YouTube. On-screen section labels instead (see §3) |
| Title | `<Name>: <one-line what it is> \| Built on AWS` |
| Description | 2 sentences: what it does for whom → "Built serverless on AWS (list of services) for <hackathon>, <track>" |

## 2. Structure (timestamps)

| # | Time | Len | Section label on screen | Purpose | What is shown |
|---|---|---|---|---|---|
| 1 | 0:00–0:16 | 16 s | `01 · THE PROBLEM` | **Hook** with a shocking number | Full-bleed photo (plastic in water), big count-up number (0 → ~240k), small source citation. Then a bar chart: India vs other countries, India in accent colour |
| 2 | 0:16–0:30 | 14 s | `01 · THE PROBLEM` | Make it concrete for the user group | Split screen: crowd photo left, huge stat right ("60,000 bottles at one marathon") |
| 3 | 0:30–0:43 | 13 s | `02 · WHY <X>` | **Root cause**: why people don't already do the right thing | Dark slide, 2-line headline (white + accent line), then 4 numbered pain questions appear one by one |
| 4 | 0:43–0:50 | 7 s | `03 · HOW IT WORKS` | **Name reveal** | Light slide, product name in huge type + one-line promise |
| 5 | 0:50–1:44 | 54 s | `03 · HOW IT WORKS` + step tabs `1 PLAN · 2 TAP · 3 PREDICT · 4 RUN` | **Solution / demo**, one step per role | Left: big headline per step ("Five quick questions", "A QR code at every station", "The runner's phone buzzes") + result number. Right: **phone mockup** with the real app screen. Step 3 swaps to a **desktop browser frame** (control room). Named persona ("Asha") for the human moment |
| 6 | 1:44–1:58 | 14 s | `04 · DOES IT WORK?` | **Proof / impact** | Side-by-side simulation: "old way (WhatsApp group)" vs "our app", same inputs, live counters ("59 dry min" vs "21 dry min"). Result over 20 simulated runs |
| 7 | 1:58–2:38 | 40 s | `05 · BUILT ON AWS` | **Tech / AWS** | Headline = the *why* ("Serverless, because an event is idle 364 days a year"). One architecture diagram stays on screen; each service box is **highlighted in turn** while a right-side card explains it (`1 OF 6 · SERVERLESS`, … `6 OF 6 · AWS SAM`) with one hard number each (500 taps / 0 lost, every 2 min, $0.71 bill) |
| 8 | 2:38–2:51 | 13 s | — | **Close + CTA** | Full-bleed product-related photo (clay cups), 2-line slogan (white + accent), then URL + track + GitHub repo in small mono text. Ends on product name + promise |

## 3. Visual style

- **Motion-graphics slides + app screenshots**, no face cam, no live screen-capture of clicking around. Looks built in a slide/motion tool (or HTML) with app screens placed in frames.
- **Device frames:** phone mockup on the right for mobile roles; plain browser window frame for the desktop dashboard.
- **Type:** tall condensed bold sans (all caps) for headlines; clean sans for body; **monospace** for section labels, citations, URLs. Huge numbers as heroes.
- **Colour:** two backgrounds alternating: cream/off-white (product, how-it-works) and near-black (problem, AWS). Accent orange-red for the key word/number; dark teal for the brand name and app UI. Photos are darkened under text.
- **Section system:** small mono label top-left `NN · NAME`, plus a thin **segmented progress bar** across the top (one segment per section) so viewers know where they are.
- **Step tabs** inside the demo section (`1 PLAN 2 TAP …`), active tab filled black.
- **Data viz:** count-up number, simple bar chart with one highlighted bar, live side-by-side simulation.
- **Citations** in tiny mono under each stat (author, journal, year). Builds trust.
- **Transitions:** simple cuts/fades; elements build in one at a time (lists, highlights). No flashy effects.
- **B-roll:** only still photos (polluted water, marathon crowd, clay cups). Possibly stock.
- **Captions:** YouTube auto-captions only (no burned-in subtitles seen); on-screen headlines carry the message without sound.

## 4. Audio

- **One voiceover**, calm, clear, conversational English, slightly fast. Sounds like a single narrator reading a tight script (could not tell human vs AI voice).
- Background **music** confirmed (transcript tags it), low under the voice. Sound effects: none noticed (can't hear audio, see §8).

## 5. Narration patterns

- **Opens** with a surprising fact before the product name; product appears only at ~0:43 (25% in).
- Uses **"you" / "we"** and plain words; short sentences; rhetorical pain questions ("How many…? Who…?").
- **Every claim has a number:** stat, cups to order, minutes to dry, 500 taps lost 0, cost in cents.
- **One named persona** for the emotional beat (runner gets a buzz).
- **Asks "Does it work?"** and answers with a fair A/B comparison, not just a feature list.
- **Tech section:** starts with *why this architecture fits the problem*, then walks one diagram box by box, one service per sentence, each tied to a user benefit or a test result. Ends with deploy tool + real cost.
- **Ends** with a slogan that echoes the hook, then the product name + promise. CTA is passive: URL + repo on screen, no "like and subscribe".

## 6. Template (beats, ~2:50)

| Beat | Time | Len | Label | Content |
|---|---|---|---|---|
| A Hook | 0:00 | 15 s | `01 · THE PROBLEM` | Full-bleed photo + count-up shock stat + citation; then 1 chart (India highlighted) |
| B Make it local | 0:15 | 15 s | `01 · THE PROBLEM` | Split: photo + one huge everyday stat for the target setting |
| C Why it's not solved | 0:30 | 13 s | `02 · WHY <X>` | 2-line headline (they want to / it's hard) + 3–4 pain questions |
| D Reveal | 0:43 | 7 s | `03 · HOW IT WORKS` | Name + one-line promise |
| E Demo | 0:50 | 55 s | `03 · HOW IT WORKS` + 4 step tabs | 4 steps × ~13 s: headline + result left, phone (or browser) frame right; one named persona |
| F Proof | 1:45 | 15 s | `04 · DOES IT WORK?` | Old way vs our way, same inputs, live counters, final number |
| G Built on AWS | 2:00 | 40 s | `05 · BUILT ON AWS` | Why-this-architecture headline; one diagram; 5–6 services highlighted in turn, each with one number |
| H Close | 2:40 | 10 s | — | Photo + slogan (echo hook) + URL, repo, hackathon/track |

## 7. First draft: template → AnnaSetu

Sources: `docs/design/design.md` §10 (screen order), `docs/flow.md` §1 and §8, D39, D111. Numbers marked **[need source]** must be checked and cited before use. Our story is longer than Quench's, so the demo beat compresses 16 screens into 4 steps.

| Beat | Len | AnnaSetu content | Screens / visuals | AWS shown |
|---|---|---|---|---|
| A Hook | 15 s | India wastes a huge amount of food while many go hungry: count-up food-waste stat + chart (India highlighted) **[need source, e.g. UNEP Food Waste Index]** | Photo of wedding leftovers / bins | — |
| B Make it local | 15 s | One big Delhi wedding leaves ~300 plates at 11 pm; shelters nearby have people waiting | Split: wedding photo + "300 plates" | — |
| C Why not solved | 13 s | Caterers want to give, but: Is it still safe? Which shelter needs it? Who carries it at night? Will they even reply? | Dark slide, 4 questions | — |
| D Reveal | 7 s | **AnnaSetu**: one-line promise (e.g. surplus food to a shelter, safely, before it spoils) | Splash/Landing (snow, logo) | — |
| E1 `1 SPEAK` | 14 s | Rajesh speaks Hinglish + photo; AI fills the form and asks one follow-up aloud | Speak-to-List → Draft review (phone frame) | Polly (spoken question); Lambda. Say honestly: Gemini for extraction in the demo, Bedrock in production (D111) |
| E2 `2 CHECK` | 13 s | Verdict + Reasons + Spoilage Clock + FSSAI label; "notifies, never blocks" | Draft review verdict → FSSAI Label | Lambda (Safety Rules), S3 |
| E3 `3 MATCH` | 14 s | Split into 2 Shares with Match Reasons; Sunita accepts; Site 2 silent → offer moves on | Listing detail → Offer inbox → Listing (escalation) | Location Service, Step Functions, EventBridge Scheduler |
| E4 `4 DELIVER` | 14 s | Arjun claims, Pickup Checklist, kheer Split Proof, live dot, Hand-over, Served. Label "Simulated" for the second Job (D39) | Volunteer Jobs → Job screen → Site delivery | S3 (proof), Location Service tracking, API Gateway WebSocket |
| F Proof | 15 s | Impact dashboard ticks up: Meals Served, kg, hunger gap closed; journey replay. Optional A/B: "WhatsApp forward" vs AnnaSetu (time to shelter, plates wasted) **[only if we can simulate it honestly]** | Impact dashboard (+ desktop Org overview, 2 s) | DynamoDB Streams |
| G Built on AWS | 40 s | Why: food rescue is bursty (late nights, weddings), so serverless, pay per use, data in Mumbai `ap-south-1`. Diagram walk: Cognito → API Gateway + Lambda → DynamoDB (+ Streams) → Step Functions + EventBridge (timers, escalation) → Location Service → SNS/S3/Secrets Manager; Amplify hosting; CDK deploys it. One number each (e.g. reply window, cost so far) **[need real numbers]** | `docs/architecture.md` diagram, restyled | All of the above |
| H Close | 10 s | Slogan echoing the hook + app URL, GitHub repo, "WeMakeDevs × AWS Winter Hacks" | Photo + text | — |

Total ≈ 2:50.

**Gaps to resolve before scripting**
- `docs/flow.md` §8 still lists Transcribe + Bedrock; per D111 the demo uses browser speech + Gemini. The video must say this truthfully.
- Our demo is phone-first (390×844 frame, D112); landscape video with a phone mockup on the side matches the reference.
- Hindi switch moment (design.md §10 beat 2) can be a 2 s flash in beat D or E1.
- Proof beat: Quench used a side-by-side simulation. We have no such simulator yet; impact dashboard alone may have to carry this beat.

## 8. What I could not see

- **Audio:** could not hear it. Voice type (human vs AI), music style and volume, and sound effects are unknown; music is confirmed only by a `[music]` tag in the transcript.
- **Motion details** between frames (exact transitions, animation speed) are inferred from ~20 still frames, not watched.
- Only 480p stream inspected; original resolution unknown.
- Tool used to make it is unknown (looks like animated slides/HTML).
