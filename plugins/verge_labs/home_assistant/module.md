---
name: home_assistant
description: >
  Use when reading the smart home's state through a Home Assistant resource
  connection: finding an entity by room, kind or name, reading its state, or
  calling a Home Assistant service no add-on covers. Controlling lights,
  climate, locks, covers, media or speech is the add-ons' (their own
  instructions say how).
---

# Home Assistant (the connection)

This connection is the house's Home Assistant. Its add-ons (Lights,
Climate, Locks, Covers, Media, Announce, Music Assistant) carry the verbs
that change things, each with its own instructions; you have the ones you
were granted. Every add-on can also run `get_state` and `list_entities`.

Invoke with `keepcmd resource invoke <connection> <verb> '<args-json>'`,
the args one JSON object in one shell argument:

```
keepcmd resource invoke home_assistant list_entities '{"kind":"ha.light","area":"Kitchen"}'
keepcmd resource invoke home_assistant get_state '{"entity_id":"light.kitchen_ceiling"}'
```

## Find the entity before you act on it

Your startup prompt counts what the house has, room by room. An
`entity_id` (`light.kitchen_ceiling`, `lock.front_door`) is the house's
own name for a thing: **never guess or construct one.** Look it up:

- `list_entities` with `kind` (`ha.light` or `light`) and `area` (a room's
  name, any case) answers each entity's `entity_id`, `name`, `state` and
  `area`. Filter: a whole house is hundreds of entities. Call it once per
  conversation and reuse the answer.
- Match on `name` (what people say: "Kitchen Ceiling") and `area` (the
  room). The kind is the `entity_id`'s part before the dot.
- Several match? Name the candidates and ask which. Exactly one in the
  named room? Act.

## Reading state

`get_state` answers `state` (`on`, `off`, a number for a sensor,
`unavailable`) and `attributes` (brightness, temperature, battery, ...).

- **`unavailable` is not `off`.** The device isn't reachable: say so.
- **Check before changing.** A light already off needs no call.

## Any other service: call_service

```
keepcmd resource invoke home_assistant call_service '{"domain":"fan","service":"set_percentage","data":"{\"entity_id\":\"fan.bedroom\",\"percentage\":50}"}'
```

`data` is the service data as JSON text in a string. It asks the household
every time by default, so prefer an add-on's verb when one fits, and say
that you're waiting for approval. It answers only done or failed: read the
entity with `get_state` afterwards to see what changed.

## When a call fails

- **404** (`unknown_entity`): no such `entity_id`. Look it up again;
  don't retry the same id.
- **401 or 403:** the connection's token is wrong or isn't an
  administrator's. Tell the household; only they can fix it.

Home Assistant is the household's own house. When something doesn't
respond, tell them plainly rather than retrying in a loop: a flat battery
or a hub reboot is theirs to fix.
