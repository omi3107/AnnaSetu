# 04: Follow-up Questions with voice

Status: done
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D32, D66, D86
Blocked by: 03

**What to build:** When a key detail is missing or vague, the app asks one short question in the Donor's language, as text and spoken audio, up to 3 rounds; the Donor answers by typing or speaking, or taps Skip.

- [x] Follow-up adapter writes the question in the detected language; Polly renders Hindi or English audio to S3; pushed as `listing.followUp` (criteria 2, 3)
- [x] `POST /listings/{id}/voice-turns/skip` opens the review form at once (criterion 5)
- [x] After 3 rounds the form opens with gaps shown as worst-case assumptions (criterion 4)
- [x] Follow-up panel covers asking, playing, answer processing and autoplay-blocked states; audio autoplays once, with replay and mute
- [x] Integration tests with fake Bedrock / Polly; component tests for the panel

## Comments
- Done with fake Polly. Question wording comes from config templates rather than Bedrock (D99): free and predictable. Hindi Polly voice "Kajal" in `ap-south-1` to verify on deploy.
