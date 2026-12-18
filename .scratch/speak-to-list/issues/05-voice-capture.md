# 05: Voice capture and transcription

Status: done
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D26, D29, D66, D86
Blocked by: 03

**What to build:** The Donor taps the mic, speaks in Hindi, English or Hinglish, and the recording is uploaded, transcribed and sent through the same extraction as typed text.

- [x] Capture screen: mic permission (denied state with typing fallback), recording timer, auto-stop and upload at 2:00 (criterion 12)
- [x] Upload via presigned PUT starts when recording stops; retries with backoff; the recording is kept on failure (criterion 13)
- [x] `voice-turns {audioKey}` starts a Transcribe job limited to `hi-IN` / `en-IN`; an EventBridge rule on job completion runs extraction
- [x] Transcript appears on screen; criterion 1 passes end to end with fakes
- [x] Integration tests with a fake Transcribe; component tests with a fake MediaRecorder

## Comments
- Done with fake Transcribe and a fake MediaRecorder. Not built: sound-level meter (spec story 6) and upload Cancel; photos stay on the review form, not the capture screen. Real Hinglish transcription is ticket 07.
