# 02: Email-code sign-in and active role

Status: ready-for-agent
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D2, D76, D91
Blocked by: 01; foundation 02, 03

**What to build:** Anyone can sign in with a one-time code sent to their email, stay signed in for 30 days, edit their profile, and every API call is checked against the role they are acting as.

- [ ] `AuthStack`: Cognito user pool, email username, passwordless email code, 30-day refresh, one group per role
- [ ] Sign-in screen covers all spec states; a new email lands on the "choose" screen with no roles (criterion 1); 3 wrong codes → error + resend, no session (criterion 2)
- [ ] `GET /me`, `PATCH /me` (name, phone, preferred language); language applies to the UI
- [ ] Every REST handler resolves `X-Active-Role` and calls `can`; WebSocket connect checks the `role` param (criteria 8, 9)
- [ ] Sign-out clears tokens (criterion 13; push subscription deletion is added in notifications 04)
- [ ] Integration tests with moto Cognito + DynamoDB; component tests for sign-in

**Notes:** Verify before deploy: Cognito Essentials tier cost and built-in email daily limit at demo volume.

## Comments
