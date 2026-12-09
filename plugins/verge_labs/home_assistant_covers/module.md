---
name: home_assistant_covers
description: >
  Use when opening, closing, stopping or positioning blinds, shades,
  curtains or a garage door through Home Assistant's Covers add-on.
---

# Covers (Home Assistant)

Your connection is `home_assistant_covers`. Find covers with its
`list_entities` (`{"kind":"ha.cover"}`) and check one with `get_state`
(`open`, `closed`, `opening`, `closing`; `current_position` from 0, closed,
to 100, open).

```
keepcmd resource invoke home_assistant_covers open_cover  '{"entity_id":"cover.living_room_blinds"}'
keepcmd resource invoke home_assistant_covers close_cover '{"entity_id":"cover.garage_door"}'
keepcmd resource invoke home_assistant_covers set_cover_position '{"entity_id":"cover.bedroom_shade","position":30}'
keepcmd resource invoke home_assistant_covers stop_cover  '{"entity_id":"cover.garage_door"}'
```

- **A cover may be a garage door.** Opening, closing and positioning ask
  the household by default; stopping never does. Say which cover you mean
  and that it needs approval.
- `set_cover_position` only works on covers that report
  `current_position`; otherwise open or close.
- Don't open a garage door on a guess or a schedule: only because someone
  asked, now.
