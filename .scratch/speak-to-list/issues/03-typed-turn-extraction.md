# 03: Typed Turn: AI fills the form

Status: done
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D5, D29, D63, D86
Blocked by: 02; foundation 05

**What to build:** A Donor types a description ("40 kilo dal chawal, 8 baje bana, abhi garam hai") and Bedrock fills the form fields, each with a confidence, live on the screen.

- [x] `POST /listings/{id}/voice-turns {text}` returns 202; result pushed as `listing.extracted` (fields, confidence, detected language); polling fallback via `intake.status`
- [x] Extraction adapter validates JSON against a schema; on schema failure or a key field under 70 %, one retry on the fallback model; both calls logged with model id (criterion 6)
- [x] On a second failure, `listing.voiceError` offers "Fill in myself"
- [x] Fields under 70 % are highlighted "Please check" (criterion 7); hand-edited fields never overwritten (criterion 8)
- [x] Criterion 1 passes for typed input with a fake Bedrock fixture; criterion 11
- [x] Integration tests with a fake Bedrock adapter; prompt and model ids in config

## Comments
- Done 2026-12-18 with a fake Bedrock (keyword fixture); real Bedrock not called yet (saving credits). Model ids in `config/intake_ai.json` to verify on deploy. D99.
