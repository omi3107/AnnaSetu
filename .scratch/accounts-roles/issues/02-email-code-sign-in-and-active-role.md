# 02: Email-code sign-in and active role

Status: done
Labels: tier:built, accounts-roles
Spec: `docs/specs/accounts-roles.md`
Decisions: D2, D76, D91
Blocked by: 01; foundation 02, 03

**What to build:** Anyone can sign in with a one-time code sent to their email, stay signed in for 30 days, edit their profile, and every API call is checked against the role they are acting as.

- [x] `AuthStack`: Cognito user pool, email username, passwordless email code, 30-day refresh, one group per role
- [x] Sign-in screen covers all spec states; a new email lands on the "choose" screen with no roles (criterion 1); 3 wrong codes → error + resend, no session (criterion 2)
- [x] `GET /me`, `PATCH /me` (name, phone, preferred language); language applies to the UI
- [x] Every REST handler resolves `X-Active-Role` and calls `can`; WebSocket connect checks the `role` param (criteria 8, 9)
- [x] Sign-out clears tokens (criterion 13; push subscription deletion is added in notifications 04)
- [x] Integration tests with moto Cognito + DynamoDB; component tests for sign-in

**Notes:** Verify before deploy: Cognito Essentials tier cost and built-in email daily limit at demo volume.

## Comments

Done 2026-12-18. Backend: `services/accounts.py` (`get_me`, `update_me`, `acting_role`, `authorize`), `handlers/rest/common.py`, `handlers/rest/me.py`. Infra: `AuthStack` + Cognito authorizer on REST routes (`ApiStack.route`), WS authorizer reads the pool from AuthStack. PWA: `cognito.ts`, `authStore.ts`, `AuthContext.tsx`, sign-in / welcome / account screens, `RequireAuth`. Details in D95.
- Role checks: `acting_role` + `authorize` are the per-request check; `/me` is role-free, so the first role-scoped routes using them are the Listing routes (speak-to-list 02).
- Cognito tokens are checked by the API Gateway Cognito authorizer (REST) and `CognitoTokenVerifier` (WS, already tested), so the Lambda tests use authorizer claims, not moto Cognito.
- Not done here (needs deploy, user OK): real email code delivery; check Cognito Essentials cost and the built-in email daily limit (50/day) at demo volume.
