# 06: Audio expiry and transcript in Audit Log

Status: done
Labels: tier:built, speak-to-list
Spec: `docs/specs/speak-to-list.md`
Decisions: D33, D86, CLAUDE.md data rules
Blocked by: 05; food-safety 03

**What to build:** Voice recordings never live longer than 30 days, and the transcript that led to a Listing is kept in the Audit Log when it is confirmed.

- [x] S3 lifecycle deletes audio objects after 30 days (CDK assertion test)
- [x] On confirm, the Turn transcripts are written to the Audit Log with the Listing (criterion 14)
- [x] Integration test for the confirm path

## Comments
- Lifecycle for `audio/`, `tts/`, `transcribe/` was already in DataStack with a CDK test. Confirm now writes one `TRANSCRIPT_RECORDED` entry (D99).
