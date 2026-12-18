# 07: Demo seed loader

Status: ready-for-agent
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D62, D76, CLAUDE.md data rules
Blocked by: 02

**What to build:** One script loads the demo world: a user for every role, Verified Organizations, Sites from public DUSIB data, Volunteers and a Donor, so the demo can run from a fresh stack.

- [x] Script creates Cognito users + groups and DynamoDB records from `data/seed/`; safe to re-run (idempotent)
- [ ] Every demo role can sign in; Organizations are Verified (criterion 14)
- [x] Sites carry area name, capacity, purpose, approximate coordinates, Sensitive flag and Meal Services (site-ops 06 adds the Meal Service data); no staff names or phone numbers
- [x] Demo email addresses come from a local untracked file, not the repo
- [x] Dry-run mode prints what would be created

**Notes:** Running it against AWS needs the deployed stack: ask before deploying.

## Comments
- 2026-12-18: All built and tested with fakes (moto DynamoDB + a Cognito stub; moto's Cognito needs the `joserfc` package, not installed). Left open: "every demo role can sign in" needs the deployed stack and real inboxes (28 emails; plus-addressing works). Sites: 6 real DUSIB shelters (NS 003, 046, 041, 195, 018, 191; report 18 Dec 2026), 3 sensitive. Coordinates are approximate area centres, not yet geocoded with Amazon Location (D62). Sites seed with `canReheat: false`, `storagePlates: 0` (unknown → worst case) and no Meal Services (site-ops 06). README must still cite DUSIB (D62).
