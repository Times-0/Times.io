# Friends-cp / Firebase presence bridge stubs

**Status:** deferred pipeline stubs (not live product)  
**Date:** 2026-12-08 (America/Los_Angeles)  
**Constraint:** Apache-2.0 clean-room — no GPL Friends-cp / Timeline source, no Firebase credentials, no `firebase-admin`.

## Why stubs (not full XT)

Friends-cp ([Times-0/Friends-cp](https://github.com/Times-0/Friends-cp)) is a **client SWF / play-page** companion for Disney’s friends list UI, not a server XT category. Classic buddy opcodes already land on `FriendService`:

| XT | Enum | FriendService hook |
|----|------|--------------------|
| `b#gb` | `BuddyAction.GET_BUDDIES` | `list_buddy_entries` |
| `b#bf` | `BuddyAction.BUDDY_FIND` | `find_place_ext_id` |
| `b#br` | `BuddyAction.BUDDY_REQUEST` | `add_friend` |
| `b#ba` | `BuddyAction.BUDDY_ACCEPT` | `accept_friend` |
| `b#rb` | `BuddyAction.BUDDY_REMOVE` | `remove_friend` |

Admin jump-target (`GET …/friends/{id}/jump-target`) stays on `FriendService.jump_target` + Redis registry.

There is **no additional XT family** for Friends-cp. The Disney UI historically used a **side channel** (Firebase-shaped presence / web companions). Times.io freezes that boundary as typed ports + in-memory adapters.

## Stub API

### Friends-cp social plane — `timesio.domain.friends_cp`

| Type | Role |
|------|------|
| `FriendsCpPlane` | Port: presence publish/clear, best-friend pins, character buddies, event drain |
| `MemoryFriendsCpPlane` | Process-local adapter |
| `FriendsCpPresenceSnapshot` / `FriendsCpRosterEntry` / `FriendsCpEvent` | Pydantic boundary DTOs |
| `FriendsCpBridge` | Projects `FriendService` (+ Redis presence) into the plane |
| `FriendsCpPresenceState` / `FriendsCpEventKind` | Central enums |

### Firebase bridge — `timesio.domain.firebase_bridge`

| Type | Role |
|------|------|
| `FirebaseAuthPort` / `StubFirebaseAuth` | ID-token verify stub; accepts only `stub:<penguin_id>` (or registered tokens) |
| `FirebasePresencePort` / `MemoryFirebasePresence` | Local presence mirror — never RTDB |
| `FireLoginRequest` / `FireLoginStubResult` | Parsed `$fire` nick path; always `DEFERRED` / `REJECTED` |
| `is_fire_nick` / `FIRE_NICK_PREFIX` | `$fire…` marker helpers (login wiring stays deferred) |
| `stub_uid_for_penguin` | Deterministic `stub-uid-{id}` — not a Google uid |

**Explicit non-goals:** no service-account JSON, no `GOOGLE_APPLICATION_CREDENTIALS`, no live token minting, no product LLM.

### Combined façade — `timesio.domain.friends_presence_bridge`

`FriendsPresenceBridge` composes FriendService → Friends-cp plane + Firebase presence stub:

- `publish_online` / `publish_offline` — sync Redis presence into both mirrors
- `roster` / `roster_from_buddy_xt` — social roster (+ XT `b#gb` hook helper)
- `firebase_presence` — read the local Firebase-shaped row

`WorldEngine.friends_presence` defaults to this bridge (bound to `WorldEngine.friends`).

## XT hooks (side-channel)

Buddy handlers **do not** require the bridge today. When a Disney friends client is enabled later:

1. After `b#gb`, call `engine.friends_presence.roster_from_buddy_xt(penguin_id, entries)` to build pinned/best-friend ordering for the side channel.
2. On world join / leave, call `publish_online` / `publish_offline` so Friends-cp cards + Firebase stubs track Redis.
3. Keep Argon2id login; treat `$fire` via `StubFirebaseAuth.attempt_fire_login` until product re-opens Firebase clients.

## Tests

- `tests/unit/test_friends_cp_plane.py`
- `tests/unit/test_firebase_bridge.py`
- `tests/unit/test_friends_presence_bridge.py`

## References

- Project deferred queue: Friends-cp (#3), Firebase auth (#4)
- `domain/friends.py` — FriendService presence spine
- `docs/auth-and-confirm-design.md` — `$fire` non-goal
