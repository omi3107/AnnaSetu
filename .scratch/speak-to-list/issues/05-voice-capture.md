# 05: Voice capture and transcription

Status: ready-for-agent
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D26, D29, D66, D86
Blocked by: 03

**What to build:** The Donor taps the mic, speaks in Hindi, English or Hinglish, and the recording is uploaded, transcribed and sent through the same extraction as typed text.

- [ ] Capture screen: mic permission (denied state with typing fallback), recording timer, auto-stop and upload at 2:00 (criterion 12)
- [ ] Upload via presigned PUT starts when recording stops; retries with backoff; the recording is kept on failure (criterion 13)
- [ ] `voice-turns {audioKey}` starts a Transcribe job limited to `hi-IN` / `en-IN`; an EventBridge rule on job completion runs extraction
- [ ] Transcript appears on screen; criterion 1 passes end to end with fakes
- [ ] Integration tests with a fake Transcribe; component tests with a fake MediaRecorder

## Comments
