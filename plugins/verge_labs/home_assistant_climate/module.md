---
name: home_assistant_climate
description: >
  Use when checking or changing a thermostat (target temperature, heating or
  cooling mode) through Home Assistant's Climate add-on.
---

# Climate (Home Assistant)

Your connection is `home_assistant_climate`. Find thermostats with its
`list_entities` (`{"kind":"ha.climate"}`), and read one with `get_state`
before changing it: its attributes say the current and target
temperature (`current_temperature`, `temperature`, or `target_temp_low`
and `target_temp_high` for a range), its `hvac_modes`, and its
`min_temp` and `max_temp`, which show whether the house uses Celsius or
Fahrenheit.

```
keepcmd resource invoke home_assistant_climate set_temperature '{"entity_id":"climate.living_room","temperature":21}'
keepcmd resource invoke home_assistant_climate set_hvac_mode '{"entity_id":"climate.living_room","hvac_mode":"heat"}'
```

- `temperature` is in the house's own unit (Celsius or Fahrenheit),
  within `min_temp` and `max_temp`. Someone asking for "warmer" means a
  degree or two, not the maximum.
- `hvac_mode` is one of the thermostat's `hvac_modes` (`heat`, `cool`,
  `heat_cool`, `auto`, `off`, ...). Changing the mode asks the household
  by default; a target temperature doesn't.
- A thermostat with a range (`heat_cool`) has a low and a high target,
  which `set_temperature` doesn't set: say so.
