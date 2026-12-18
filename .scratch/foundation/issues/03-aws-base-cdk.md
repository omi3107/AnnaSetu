# 03: AWS base infrastructure (CDK)

Status: done
Labels: tier:built, foundation
Spec: `docs/architecture.md` (no spec; foundation)
Decisions: D63, D64, D80, D82, D84
Blocked by: 01

**What to build:** The AWS base every feature deploys into, defined as code: data tables, media bucket, domain event bus and a REST API with a health check.

- [x] CDK (Python) app with `DataStack` (core table + Streams, Audit Log, Stats, connections; GSIs from `docs/data-model.md`), S3 media bucket with lifecycle rules, EventBridge bus `annasetu-domain` + dead-letter queue + alarm, `ApiStack` with `GET /health`
- [x] All resources in `ap-south-1`; one IAM role per Lambda with least privilege
- [x] `cdk synth` passes; snapshot or assertion tests cover table keys, GSIs and bucket lifecycle
- [x] Deploy steps documented; **deploying needs the user's OK** (creates AWS resources)

## Comments

- Done on `feat/foundation-infra`. Stacks `Data`, `Events` (bus `annasetu-domain-<stage>`), `Api`; checks and deploy steps in `infra/README.md`. Connections table shape: ADR 0002. Tables use DynamoDB-owned encryption keys (no KMS cost). Not deployed.
