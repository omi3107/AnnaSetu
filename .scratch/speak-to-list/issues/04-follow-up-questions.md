# 04: Follow-up Questions with voice

Status: ready-for-agent
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D32, D66, D86
Blocked by: 03

**What to build:** When a key detail is missing or vague, the app asks one short question in the Donor's language, as text and spoken audio, up to 3 rounds; the Donor answers by typing or speaking, or taps Skip.

- [ ] Follow-up adapter writes the question in the detected language; Polly renders Hindi or English audio to S3; pushed as `listing.followUp` (criteria 2, 3)
- [ ] `POST /listings/{id}/voice-turns/skip` opens the review form at once (criterion 5)
- [ ] After 3 rounds the form opens with gaps shown as worst-case assumptions (criterion 4)
- [ ] Follow-up panel covers asking, playing, answer processing and autoplay-blocked states; audio autoplays once, with replay and mute
- [ ] Integration tests with fake Bedrock / Polly; component tests for the panel

## Comments
