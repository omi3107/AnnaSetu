# Spec: Speak-to-List

Status: ready-for-agent
Labels: tier:built, speak-to-list
Decisions: D5, D15, D26, D28, D29, D30, D32, D33, D45, D63, D66, D70, D73, D74, D85, D86
Related docs: `docs/flow.md` §3.1 · `docs/architecture.md` §4.3 · `docs/api.md` §3, §4, WebSocket · `docs/data-model.md` §2.2 · `docs/specs/food-safety.md`

## Problem Statement

A caterer packing up after a wedding at 11 pm has food left, wet hands, and no time for a long form. Typing dish names, quantities and times on a phone is slow, and many donors are more comfortable speaking Hindi or Hinglish than typing English. If listing is hard, the food goes in the bin. If listing is sloppy, the safety check and matching work on bad data.

## Solution

The Donor taps "List food", takes at least one photo and says what they have, in Hindi, English or Hinglish ("40 kilo dal-chawal, 8 baje bana, abhi garam hai"). The system transcribes the voice, and AI (Bedrock) fills a structured form from the transcript and photos: Dishes, Food Categories, quantity, Cooked Time, Holding State, Diet, allergens and pickup window, each with a confidence. If a key detail is missing or vague, or the AI is unsure of it, the AI asks a short **Follow-up Question** out loud in the Donor's language, up to five times (D100). The Donor then sees the filled form with a live preview Verdict, fixes anything, marks Indivisible Dishes and confirms. Typing instead of speaking, and filling the form by hand, always work.

AI only fills fields; the Donor confirms them and the Safety Rules decide safety (D5).

## Tier

| Part | Tier |
|---|---|
| Voice + photo capture, upload, Transcribe, Bedrock extraction with confidence | Built |
| Follow-up Questions with Polly voice (≤ 5 rounds, AI-written, D100) | Built |
| Typed input path and "Fill in myself" form | Built |
| Unit conversion to Plates | Built |
| Review form + preview Verdict + confirm (Decision) | Built (Verdict logic in `food-safety`) |
| Caterer licence check (D15, D70) | Stubbed (format only) |
| Audio deleted after 30 days | Built |
| Live streaming transcription, more languages, Donor staff (D77) | Designed |

## Personas

- **Donor** (Rajesh, caterer; also Venue, Function Organizer, Religious Place, Party Organizer, Restaurant/Hotel): the only actor.
- **System**: Transcribe, Bedrock (Haiku main, Opus fallback), Polly.
- Downstream readers: Site In-charge and Volunteer see the confirmed Dishes, photos and Plates.

## User Stories

### Starting and capturing
1. As a Donor, I want one "List food" button on my home screen, so that I can start in one tap.
2. As a Donor, I want my pickup address prefilled from my profile, so that I don't repeat it.
3. As a Donor, I want to take or pick 1–5 photos, so that the AI and the Site can see the food.
4. As a Donor, I want to be told a photo is required before confirming, so that I'm not surprised at the end.
5. As a Donor, I want to tap once to record a voice note (no holding) up to 2 minutes, so that I can speak while packing.
6. As a Donor, I want to see a timer and a sound level while recording, so that I know it's working (D66).
7. As a Donor, I want to type instead of speaking, so that I can list in a noisy hall or quiet place.
8. As a Donor, I want to speak Hindi, English or a mix, so that I can talk naturally (D29).
9. As a Donor who denied microphone access, I want a clear message and the typing option, so that I'm not stuck.

### Processing
10. As a Donor, I want to see each step (uploading, transcribing, filling the form), so that I know the app hasn't frozen (D66).
11. As a Donor, I want to see the transcript of what I said, so that I can check the AI heard me right.
12. As a Donor, I want the AI to recognise Dishes from my photo as well as my words, so that I say less (D26).
13. As a Donor, I want the AI to suggest each Dish's Food Category and Diet, so that I only correct mistakes.
14. As a Donor, I want "40 kilo" or "20 litre" turned into Plates automatically, so that I don't do maths (D30).
15. As a Donor, I want the amount I said kept on record, so that the impact numbers show kg (D73).
16. As a Donor, I want "pickup till 11" understood, so that the window is set from my words.

### Follow-up Questions
17. As a Donor, I want the AI to ask me out loud when it missed something important, so that I can answer by voice.
18. As a Donor, I want the question in the language I spoke, so that I understand it.
19. As a Donor, I want the question shown as text too, so that I can read it in a loud hall.
20. As a Donor, I want to answer a question by voice or text, so that I use whatever is easier.
21. As a Donor, I want at most five questions, so that listing never drags on.
22. As a Donor, I want to skip questions and go to the form, so that I'm in control.
23. As a Donor, I want vague units like "2 handi" to trigger "about how many people can it feed?", so that Plates are right.
24. As a Donor, I want to replay or mute the spoken question, so that I can use it in any setting.

### Review and confirm
25. As a Donor, I want to see the filled form with low-confidence fields highlighted, so that I check those first.
26. As a Donor, I want gaps shown with the worst-case assumption the rules will use, so that I can fill them or accept the risk.
27. As a Donor, I want to edit any field, add or remove a Dish, so that the Listing is exactly right.
28. As a Donor, I want to set Holding State for the Listing and change it per Dish (D85), so that mixed food is judged right.
29. As a Donor, I want to mark a Dish as Indivisible (one handi of kheer), so that splitting handles it (D74).
30. As a Donor, I want a live preview Verdict while I edit, so that I see the effect before confirming.
31. As a Donor, I want to say whether the food was on display at a buffet, so that the Verdict is honest (D17).
32. As a Function Organizer or Religious Place without my own FSSAI number, I want to enter my caterer's licence number (prefilled from last time), so that the food traces to a licensed kitchen (D15, D70).
33. As a Donor, I want confirming to need one clear tap (and "I accept" + Reason if Unsafe), so that it's quick but deliberate.
34. As a Donor, I want to withdraw a draft any time, so that I'm never forced to list.

### Resilience and privacy
35. As a Donor with a weak connection, I want uploads to retry, so that I don't redo my recording.
36. As a Donor, I want my draft saved automatically, so that a call or app switch doesn't lose it.
37. As a Donor, I want "Fill in myself" if the AI fails, so that I can always list.
38. As a Donor, I want my voice recording deleted after 30 days, so that my voice isn't kept forever (D33).
39. As the team, I want every model call, fallback and confidence logged, so that we can improve extraction (D63).

## Implementation Decisions

### Modules
- **Listing intake domain module** (pure, no AWS):
  - `merge_turn(draft, extraction, rules)` → updated draft fields + `next_step`: `ASK {fields, questionIntent}` or `REVIEW`. Applies D86: key fields = Dishes, quantity, Cooked Time, Holding State; ask if missing or vague, then if unsure (< 70 %) (D100); max 5 Follow-up rounds; "Skip" → `REVIEW`. Never overwrites a field the Donor edited by hand.
  - `to_plates(quantity, unit, rules)` → Plates or `VAGUE` (handi, degh, tray, unknown unit).
  - `default_pickup_window(now, safe_until)` → now … min(now + 60 min, Safe-until).
  - `validate_for_confirm(draft)` → list of blocking problems (no photo, no Dish, no Plates, licence missing or bad format for D15/D70 Donor Types).
- **Extraction adapter** (Bedrock): input transcript(s) + photo keys + Donor language hint + Food Category list; output JSON validated against a schema with per-field confidence and the detected language. On schema failure or a key field < 70 % confidence → one retry on the fallback model (D63). Both calls logged with model id.
- **Follow-up adapter**: Bedrock writes one short question from the conversation for the fields to ask, in the detected language (config wording as fallback, D100); Polly renders audio (Hindi or English voice) to S3; pushed as `listing.followUp`.
- **Transcribe adapter**: starts a job on audio upload with language identification limited to `hi-IN` / `en-IN`; EventBridge "job completed" → extraction handler.
- **Intake config**: grams per Plate (400), vague unit words (English + Hindi), key fields, max rounds (5), confidence threshold (0.7), max recording (120 s), max photos (5), draft TTL (24 h).

### API (as in `docs/api.md` §3–4)
- `POST /listings` → Draft with pickup address prefilled.
- `POST /uploads` (kind AUDIO or PHOTO) → presigned PUT; client uploads, then attaches keys with `PATCH`.
- `POST /listings/{id}/voice-turns` `{ audioKey }` or `{ text }` → `202`. Results over WebSocket: `listing.extracted` (fields + confidence + transcript), `listing.followUp` (`questionText`, `audioUrl`, `round`), `listing.voiceError` (stage + retry hint). Polling fallback: `GET /listings/{id}` includes `intake.status`.
- `POST /listings/{id}/voice-turns/skip` → `REVIEW` (added to `docs/api.md`).
- `PATCH /listings/{id}` → preview Verdict (`food-safety` spec). Hand-edited fields are flagged `source: DONOR`.
- `POST /listings/{id}/confirm` → `422 VALIDATION` with the `validate_for_confirm` problems, or the `food-safety` confirm behaviour.

### Schema additions (to `docs/data-model.md`)
- Listing `intake`: `{ status: CAPTURING | PROCESSING | ASKING | REVIEW, round, detectedLanguage, turns: [{ at, audioKey?, text?, transcript }] }`.
- Each extracted field keeps `source: AI | DONOR` and `confidence`.
- Listing `catererLicence?` (D15, D70), per Listing, prefilled from the Donor profile.
- Drafts expire after 24 h (DynamoDB TTL); audio objects after 30 days (S3 lifecycle). Transcript goes to the Audit Log on confirm.

### Interactions
- Record-then-upload (no streaming). Upload starts as soon as recording stops; retries with backoff.
- Photos are compressed on the device before upload (long edge ~1600 px).
- Polly audio autoplays once when allowed by the browser; otherwise a play button shows. Text always visible.

## UI screens and states

Visual design follows the design document when it arrives; this is the content and state outline.

### Capture screen
| State | Shows |
|---|---|
| Idle | Photo slots (1 required), big mic button, "Type instead", "Fill in myself" |
| Mic denied | Message how to allow + typing box |
| Recording | Timer (to 2:00), sound level, Stop; auto-stop at 2:00 |
| Uploading | Progress; Cancel |
| Upload failed | "Couldn't upload" + Retry (recording kept) |
| Transcribing | Step indicator |
| Filling form | Step indicator; transcript appears when ready |
| Error (transcribe/AI) | Reason + "Try again" / "Type instead" / "Fill in myself" |

### Follow-up panel
| State | Shows |
|---|---|
| Asking | Question text, play/replay/mute, "Round n of 5", mic + type answer, "Skip" |
| Playing | Audio progress |
| Answer processing | Same steps as capture |
| Autoplay blocked | Play button |

### Review form
| State | Shows |
|---|---|
| Ready | Dishes (name, Food Category, Diet, Holding State override, Indivisible toggle, allergens), Plates (with "from 40 kg"), Cooked Time or "Not sure", Holding State, on-display question, pickup address + window, photos, caterer licence if needed, preview Verdict card |
| Low confidence | Field highlighted "Please check" |
| Gap | Field shows the worst-case assumption ("Not known: we'll assume 2 h ago") |
| Invalid | Inline errors (no photo, no Dish, bad licence format); Confirm disabled |
| Saving | Auto-save indicator |
| Confirming | Decision sheet (`food-safety`) |
| Confirmed | Success screen: Verdict, Safe-until, "Finding Sites…", link to FSSAI Label |
| Draft expired | "This draft expired" + start again |

## Acceptance Criteria

1. **Given** the Donor says "40 kilo dal chawal, 8 baje bana, abhi garam hai" with a photo, **then** the form shows Dishes dal and rice, Plates 100, from 40 kg, Cooked Time 20:00, Holding State Hot, Diet Veg, and no Follow-up is asked.
2. **Given** a voice note without Cooked Time, **then** a Follow-up asks for it in the language spoken, as text and audio.
3. **Given** "2 handi biryani", **then** a Follow-up asks how many people it can feed.
4. **Given** five Follow-up rounds still leave a gap, **then** the form opens with the gap shown as its worst-case assumption.
5. **Given** the Donor taps Skip, **then** the form opens at once.
6. **Given** extraction output fails the schema, **then** the fallback model is called once, and both calls are logged; if it fails again, `listing.voiceError` offers "Fill in myself".
7. **Given** a field under 70 % confidence, **then** it is highlighted, and if it is a key field a Follow-up asks the Donor to confirm or correct it (D100).
8. **Given** the Donor edits a field by hand, **then** later Turns never overwrite it.
9. **Given** no photo, **then** confirm returns `422 VALIDATION` and the form says a photo is needed.
10. **Given** Donor Type Function Organizer or Religious Place without own FSSAI number and no valid caterer licence format, **then** confirm returns `422 VALIDATION`.
11. **Given** typed text instead of voice, **then** the same extraction and Follow-up rules apply.
12. **Given** a recording reaches 2:00, **then** it stops and uploads automatically.
13. **Given** an upload fails, **then** it retries, and the recording is not lost.
14. **Given** a confirmed Listing, **then** the transcript is in the Audit Log and the audio object has a 30-day expiry.
15. **Given** an untouched draft for 24 h, **then** it is gone and the Donor sees "draft expired".
16. Pickup window defaults to now … earlier of +60 min and Safe-until.
17. All screens and questions work in Hindi and English.

## Testing Decisions

- Test behaviour at the seams, not internals.
- **Seam 1 — intake domain (TDD, pytest):** `merge_turn` (ask vs review, max rounds, skip, hand-edit protection, two-field questions), `to_plates` (kg, litres, rounding, vague units in English and Hindi), `default_pickup_window`, `validate_for_confirm` per Donor Type.
- **Seam 2 — API integration (pytest, moto, fake Transcribe / Bedrock / Polly adapters returning fixtures):** full Turn flow from `voice-turns` to `listing.extracted` / `listing.followUp`, fallback on schema failure, skip, confirm validation, TTL and lifecycle settings in CDK assertions.
- **Extraction quality (manual eval, not CI):** 20 recorded sample notes (Hindi, English, Hinglish, noisy) with expected fields; run on day 1 to check Transcribe Hinglish (D29) and prompt quality. Results noted in the spec's Further Notes.
- **Frontend:** component tests for every capture, Follow-up and review state (fake MediaRecorder, fake WebSocket).

## Out of Scope

- Safety logic and the Decision sheet (`food-safety`).
- Matching after confirm (`matching-offers`).
- Donor sign-up and profile (`accounts-roles`).
- Live streaming transcription, languages beyond Hindi/English/Hinglish, Donor staff accounts (D77), editing after confirm beyond lowering Plates (D75), Pre-Pledge (D40–D44) — Designed or other specs.

## Further Notes

- **Demo providers (D111, 2026-12-20):** voice is turned into text in the browser (Web Speech API, `hi-IN`/`en-IN`) and sent as a text Turn; extraction and Follow-up Questions use Gemini Flash instead of Bedrock. Audio upload + Transcribe stay behind `VITE_VOICE_UPLOAD=on`. Production goes back to Bedrock/Transcribe in `ap-south-1` (D63).

- **To verify on day 1:** Transcribe language identification on Hinglish; Polly Hindi voice in `ap-south-1`; Bedrock image input via `in.` profile; per-call cost.
- **Assumption:** 400 g per Plate is our estimate of a full meal; it lives in config.
- **Risk:** browsers may block audio autoplay; the play button covers this.
- **Suggested ticket slices:** intake domain (`merge_turn`, `to_plates`, window, validation) · uploads + Draft API · Transcribe + EventBridge wiring · extraction adapter + fallback · Follow-up + Polly · capture screen · Follow-up panel · review form + confirm · audio lifecycle + draft TTL.
