---
name: club_automation
description: >
  Use when someone asks to find, book or cancel a court (tennis, squash,
  pickleball, padel, racquetball) at the owner's club, or asks what's open
  or what's already booked. Covers looking up sports and courts, listing open
  times for a date, previewing and booking a slot, listing the owner's
  reservations, and cancelling one, through the club_automation plugin.
---

# Club courts

Invoke via `keepcmd resource invoke <connection> <verb> '<args-json>'`.
`<connection>` is the name your connection was given: the last part of this
skill's folder name (`…-club` means `club`). Use it as it is; there's no
need to list your resources. Arguments are one JSON object in single quotes.

**Whose booking it is:** a court is booked on the membership of whoever
asked for it. When your owner asks, book in their name, with your own
connection. When anyone else asks for a court for themselves, book it **as
them**, on their own membership, from their own phone (below), even if
they don't say "as me". Book for someone else on your owner's membership
only when your owner tells you to in the chat.

**Running `reserve` or `cancel` in your owner's name is what asks your
owner:** the command waits until they answer, then returns the result (or
fails with `denied` if they decline). Nothing asks them before you run it:
a preview asks no one. So never say you've asked, or that a booking is
waiting for approval, until you've run `reserve` (or `cancel`).

## The verbs

| Verb | Does | Asks the owner |
|---|---|---|
| `list_options` | sports and locations (value + label) | no |
| `list_courts` | a sport's courts on a date (value + label) | no |
| `list_slots` | open start times for a sport, date and length | no |
| `my_reservations` | upcoming bookings, with ids | no |
| `reserve_preview` | what a booking would be, and who's invoiced | no |
| `reserve` | books it | **yes, every time** |
| `cancel_check` | the portal's warning about cancelling (charges) | no |
| `cancel` | cancels it | **yes, every time** |

## Dates: the local day, never UTC

The verbs' `date` argument is the local day, `MM/DD/YYYY`. Work out "today",
"tomorrow" and "Saturday" from the local clock: run
`date '+%A %m/%d/%Y %H:%M %Z'` (the keep's local time). Never take the date
from a message's timestamp: it is in UTC, and in the evening UTC is already
tomorrow. If you can't run `date`, name the day you mean ("Thursday 12/4?")
and let them confirm before you search.

## Booking: always in this order

1. **Find the sport's value** (once; remember it for the conversation):
   `list_options` → find the label (`Squash`, `Tennis`) and its value.
   To pick a court, call `list_courts` with `sport` and `date` and read the
   court labels (`Court 3`).
2. **List open times:** `list_slots` with `sport`, `date` as `MM/DD/YYYY`,
   `minutes` (60 or 90, whatever the person asked; 60 when left out),
   and `court` if they named one.
   ```
   keepcmd resource invoke <connection> list_slots '{"sport":"38","date":"10/31/2026","minutes":60}'
   ```
   Each slot has `start` (a number), `location`, `surface` and `time`
   (`7:00pm`). Copy `start`, `location` and `surface` as they are. **Never
   compute or guess `start`.**
   An empty list means the portal showed nothing for that search, which
   also happens for a date it doesn't book yet. Say what you searched, with
   the day's name: "Nothing open for squash on Fri 12/5, 60 min." Never
   just "no courts are open".
3. **Match exactly or ask.** Book only a slot whose `time` is the time asked
   for, on the date asked for. If it isn't open, say what's open nearby and
   let them choose. "Tomorrow evening" is not a time: offer the open ones.
4. **Preview:** `reserve_preview` with the same arguments plus `start`,
   `location`, `surface`. Read the day, time, place and invoice it shows.
5. **Book, straight after the preview:** `reserve` with the same arguments
   plus `summary`: the day, time and court in words, as the preview showed
   them, and any charge, e.g.
   `"Fri Oct 31, 7:00–8:00 PM, Center Court 3, no invoice"`. The summary
   is what your owner reads when asked; it must match the slot.
6. **Confirm:** `reserve` answers only done or failed; done means the
   portal said the reservation completed. Reply in the chat with the day,
   time and court, as the preview showed them.

One booking per request. If someone asks for several, list them and confirm
before booking each.

## Cancelling

1. `my_reservations` → find the booking by date, time and court; take `id`.
   If more than one could match, ask which.
2. `cancel_check` with `id` → read the warning. If it mentions a charge, tell
   the person and ask whether to go ahead before you cancel.
3. `cancel` with `id` and `summary` (the booking in words, plus the warning).
   It answers only done or failed.
4. `my_reservations` again to confirm it's gone, then say so.

## Booking as someone else in the chat

When someone other than your owner asks for a court **for themselves** ("get
me court 3", "book me in", "can we play at 8?"), book it as them, on their
own membership, from their phone: add `--for <their name>` to `reserve`,
`cancel` or `my_reservations`. The same goes for "what have I booked?" and
"cancel my court": their bookings are on their membership, not your
owner's. Their phone signs in with their own club password (you and
your owner never see it), shows them the club's own preview, and asks them.

- Find the slot as usual, with your own connection: `list_options`,
  `list_courts`, `list_slots` and `reserve_preview` stay without `--for`.
- Then `reserve` with the same arguments, `summary`, and `--for <name>`:
  ```
  keepcmd resource invoke <connection> reserve '{…,"summary":"Thu Dec 18, 6:00–7:00 PM, Court 3"}' --for Alex
  ```
  It answers at once with `{"status":"pending",…}`: say "Alex, check your
  phone to confirm." The outcome arrives later as a new message: "done"
  (say it's booked, with the day, time and court), "declined", "expired"
  (they can ask again), or "failed" with a code.
- `"waiting_for_owner"`: your owner is asked first whether you may act for
  them. Say so, and wait for the outcome.
- `"unsupported"`: their app can't do this yet. Say so. Book it in your
  owner's name only if your owner says so in the chat.
- `sign_in_rejected` in a failure: their club password needs checking on
  their phone. Tell them; don't retry.
- Cancelling as them: `my_reservations` with `--for <name>` finds their
  bookings (the fields come back in the outcome message); then `cancel` with
  `id`, `summary` and `--for <name>`. Don't run `cancel_check` yourself: it
  would look at your owner's bookings. Their phone runs it and shows them
  the club's warning before they confirm.
- Only for the person who asked, in the chat they asked in. Never use
  `--for` to book for someone who didn't ask you.

## When things fail

- `bad_args`: an argument wasn't in the shape the verb takes. Ids
  (`sport`, `location`, `surface`, `court`, `id`) are exactly as the lists
  gave them, `date` is `MM/DD/YYYY`, `minutes` and `start` are numbers
  without quotes. Fix it and run the verb again.

- `auth_failed`: the keep couldn't sign in to the portal. Tell your owner
  their club email or password needs checking on the keep. Don't retry.
- `upstream_refused`: the portal said no (the slot was taken, a limit was
  reached). Relay what it said, then list open times again.
- An ask your owner declined: say they declined; don't try another way.
- Never try to reach the portal any other way than these verbs.
