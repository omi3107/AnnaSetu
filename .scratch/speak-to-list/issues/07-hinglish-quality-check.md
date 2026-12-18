# 07: Hinglish extraction quality check

Status: ready-for-human
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D29, D86
Blocked by: 05

**What to build:** A person records 20 sample voice notes (Hindi, English, Hinglish, noisy) and compares the extracted fields with what is expected, to find Transcribe or prompt problems on day 1.

- [ ] 20 sample notes recorded with their expected fields written down
- [ ] Each run through the real pipeline; matches and misses recorded
- [ ] Results and any prompt changes noted in the spec's Further Notes

**Notes:** Needs real AWS (Transcribe, Bedrock): ask before deploying. Recordings must not contain personal data.

## Comments
