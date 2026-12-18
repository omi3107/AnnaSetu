# 05: WebSocket base with polling fallback

Status: done
Labels: tier:built, foundation
Spec: `docs/architecture.md`, `docs/api.md` (WebSocket) (no spec; foundation)
Decisions: D64, D80, D83
Blocked by: 01, 03

**What to build:** Live updates for every screen: clients connect, subscribe to a Listing or Job they may see, and receive server-pushed events; when the socket drops, the app polls every 5 s instead.

- [x] WebSocket API in CDK with connect (auth token checked), disconnect and `subscribe` action; connections table with TTL
- [x] Subscribe is refused for a Listing/Job the user's active role may not see (D27, server-side)
- [x] Server helper pushes an event to all subscribers of a Listing/Job; stale connections are cleaned up
- [x] Frontend hook: connect, resubscribe on reconnect, fall back to 5 s polling of the REST resource, and back again
- [x] Integration tests for subscribe rules and push; hook tests with a fake socket

## Comments

- Done on `feat/foundation-infra`. Backend: `handlers/websocket/` (authorizer checks Cognito ID token + ACTIVE RoleMembership; fails closed with no user pool), `adapters/ws_push.push_to_subscribers` (removes gone connections). Infra: WebSocket API in `ApiStack`, `ApiStack.grant_push(fn)` for future pushers (Notifier). PWA: `useLiveResource(subject, load, { client: realtime })`. User pool comes from CDK context until AuthStack exists. Not deployed.
