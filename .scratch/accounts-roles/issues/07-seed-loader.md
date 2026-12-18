# 07: Demo seed loader

Status: ready-for-agent
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D62, D76, CLAUDE.md data rules
Blocked by: 02

**What to build:** One script loads the demo world: a user for every role, Verified Organizations, Sites from public DUSIB data, Volunteers and a Donor, so the demo can run from a fresh stack.

- [ ] Script creates Cognito users + groups and DynamoDB records from `data/seed/`; safe to re-run (idempotent)
- [ ] Every demo role can sign in; Organizations are Verified (criterion 14)
- [ ] Sites carry area name, capacity, purpose, approximate coordinates, Sensitive flag and Meal Services (site-ops 06 adds the Meal Service data); no staff names or phone numbers
- [ ] Demo email addresses come from a local untracked file, not the repo
- [ ] Dry-run mode prints what would be created

**Notes:** Running it against AWS needs the deployed stack: ask before deploying.

## Comments
