---
name: home_assistant_lights
description: >
  Use when turning lights, switches or fans on or off, dimming a light, or
  setting a mood with one of the household's scenes, through Home
  Assistant's Lights add-on.
---

# Lights (Home Assistant)

Your connection is `home_assistant_lights`. Look entities up first with its
`list_entities` (`{"kind":"ha.light","area":"Kitchen"}`; also `ha.switch`,
`ha.fan`, `ha.scene`) and never guess an `entity_id`.

```
keepcmd resource invoke home_assistant_lights turn_on  '{"entity_id":"light.kitchen_ceiling"}'
keepcmd resource invoke home_assistant_lights turn_off '{"entity_id":"switch.porch"}'
keepcmd resource invoke home_assistant_lights set_brightness '{"entity_id":"light.desk","brightness_pct":40}'
keepcmd resource invoke home_assistant_lights set_scene '{"entity_id":"scene.movie_night"}'
```

- `turn_on` and `turn_off` work on lights, switches and fans alike.
- **Only lights are pre-approved.** A switch or fan asks the household
  every time (it might be a heater or a pump): say you're waiting for
  their approval rather than reporting a hang.
- `set_brightness` turns a light on at 1 to 100 percent. Colour isn't
  offered; say so, and offer a scene.
- **Prefer a scene for a mood** ("make it cosy", "we're going to bed"):
  the household already decided what it means. Look for `ha.scene`
  entities before driving six lights yourself.
- "Turn off the light" with several candidates: name them and ask which.
  Exactly one in the named room: act.
- Check `get_state` before changing: a light already off needs no call,
  and `unavailable` means unreachable, not off.
