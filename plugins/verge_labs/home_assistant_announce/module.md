---
name: home_assistant_announce
description: >
  Use when speaking a message out loud, unprompted, on one of the house's
  voice satellites through Home Assistant's Announce add-on: a timer or a
  long job finishing, something the household asked to be told about, a
  reminder.
---

# Announce (Home Assistant)

Your connection is `home_assistant_announce`. `announce` speaks a message
on a voice satellite; `start_conversation` speaks **and then opens the
microphone** for a reply, with no wake word.

```
keepcmd resource invoke home_assistant_announce announce '{"entity_id":"assist_satellite.kitchen","message":"The dishwasher has finished."}'
```

`announce_in_voice` and `start_conversation_in_voice` do the same in the
voice of an assistant (`agent_entity_id`, a `conversation.…` entity, such
as your own); they need the Hearth Cmd integration on Home Assistant.
Without it, use the plain two: they speak in the satellite's default voice.

## Not for answering someone who just spoke to you

A voice message reaching you says how to reply (the `<hearth-voice>`
marker): wrap the words to speak, and your Keep speaks them on the right
satellite. Calling `announce` as well makes the house say it **twice**.
Don't invoke these verbs on a voice turn.

## What they are for

Speaking when nobody asked: a timer, a finished job, something the
household asked to hear about, a reminder they set. Pick the satellite
nearest whoever needs to hear it (`list_entities` with
`{"kind":"ha.assist_satellite","area":"Kitchen"}`). Use
`start_conversation` only for a real question that expects an answer: an
open microphone in an empty room records a conversation nobody meant to
have.

A house that talks unprompted all day gets muted. Speak when it earns the
interruption.
