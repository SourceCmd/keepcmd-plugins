---
name: home_assistant_media
description: >
  Use when pausing, resuming, skipping, changing the volume of or turning
  on or off a TV or speaker through Home Assistant's Media add-on.
---

# Media (Home Assistant)

Your connection is `home_assistant_media`. Find players with its
`list_entities` (`{"kind":"ha.media_player","area":"Living Room"}`) and
read one with `get_state`: `state` (`playing`, `paused`, `idle`, `off`),
`volume_level` (0.0 to 1.0), `media_title`, `media_artist`.

```
keepcmd resource invoke home_assistant_media pause '{"entity_id":"media_player.living_room"}'
keepcmd resource invoke home_assistant_media set_volume '{"entity_id":"media_player.kitchen","volume_level":0.3}'
keepcmd resource invoke home_assistant_media set_mute '{"entity_id":"media_player.kitchen","is_volume_muted":true}'
```

Also `play`, `next_track`, `previous_track`, `turn_on` and `turn_off`, each
taking `entity_id`.

- `volume_level` is a fraction: 30% is `0.3`. "A bit louder" is about
  0.1 more than now (read it first), never a jump to full.
- These control what's already there; choosing music to play is the
  Music Assistant add-on's, when the house has it.
- `unavailable` means the device is off the network: say so.
