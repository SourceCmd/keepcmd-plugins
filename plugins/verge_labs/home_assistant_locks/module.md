---
name: home_assistant_locks
description: >
  Use when checking, locking or unlocking a door's smart lock through Home
  Assistant's Locks add-on.
---

# Locks (Home Assistant)

Your connection is `home_assistant_locks`. Find locks with its
`list_entities` (`{"kind":"ha.lock"}`) and check one with `get_state`
(`locked`, `unlocked`, `jammed`, `unavailable`).

```
keepcmd resource invoke home_assistant_locks lock   '{"entity_id":"lock.front_door"}'
keepcmd resource invoke home_assistant_locks unlock '{"entity_id":"lock.front_door"}'
```

- **Both ask the household, every call.** That's the setting, not an
  error: say what you're about to do and that it needs their approval.
- "Lock up" is vague: work out exactly which doors first, since each one
  is a separate approval. Skip a door that's already locked.
- **Never unlock on a schedule, a guess or an inference.** Unlock because a
  person in this conversation asked you to, now.
- `jammed` needs a person at the door: say so, don't retry.
