# 06: Deep links with role switch

Status: ready-for-agent
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D76, D90
Blocked by: 02; accounts-roles 04

**What to build:** Tapping a notification opens the right screen with the right role active, switching role if the user holds it.

- [ ] Deep links include role and scope (`?role=SITE_INCHARGE:<siteId>`)
- [ ] Held role → switch and open the screen; role not held → safe fallback screen with a message (criterion 12)
- [ ] Works from inbox, email and push
- [ ] Component tests for each case

## Comments
