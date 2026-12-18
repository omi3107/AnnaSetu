# 05: WebSocket base with polling fallback

Status: ready-for-agent
Labels: tier:built, foundation
Spec: `docs/architecture.md`, `docs/api.md` (WebSocket) (no spec; foundation)
Decisions: D64, D80, D83
Blocked by: 01, 03

**What to build:** Live updates for every screen: clients connect, subscribe to a Listing or Job they may see, and receive server-pushed events; when the socket drops, the app polls every 5 s instead.

- [ ] WebSocket API in CDK with connect (auth token checked), disconnect and `subscribe` action; connections table with TTL
- [ ] Subscribe is refused for a Listing/Job the user's active role may not see (D27, server-side)
- [ ] Server helper pushes an event to all subscribers of a Listing/Job; stale connections are cleaned up
- [ ] Frontend hook: connect, resubscribe on reconnect, fall back to 5 s polling of the REST resource, and back again
- [ ] Integration tests for subscribe rules and push; hook tests with a fake socket

## Comments
