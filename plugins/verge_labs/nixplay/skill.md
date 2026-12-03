---
name: nixplay
description: >
  Use when someone wants a photo on a digital picture frame, theirs or a
  relative's: "put this on Grandma's frame", "send these to Dad's Nixplay",
  "what's showing in the living room", "add the beach photos to the kitchen
  frame", "take that one off". Covers Nixplay frames (online status,
  settings, which playlists each shows), playlists (make, rename, fill,
  tidy, delete, put on or take off a frame), albums and their photos, and
  Nixplay friends, whose frames get photos through Nixplay's send-to-friend.
  Through the nixplay plugin, signed in as the owner.
---

# Nixplay frames

Invoke via `keepcmd resource invoke <connection> <verb> '<args-json>'`.
`<connection>` is the name your connection was given: the last part of this
skill's folder name (`…-nixplay` means `nixplay`). Use it as it is; there's
no need to list your resources. Arguments are one JSON object in single
quotes.

Everything is done as **your owner**, on their Nixplay account, whoever in
the chat asked. **Running a verb that sends or changes something is what
asks your owner** (unless they've allowed it): the command waits for their
answer, then returns the result, or fails with `denied`. Nothing asks them
before you run it. So never say you've asked, or that something is waiting
for approval, until you've run it.

## How Nixplay is put together

- A **photo** lives in an **album**. Its `id` (a number) is its picture id.
- A **playlist** is an ordered list pointing at photos. Frames show
  playlists, never albums. Taking a photo out of a playlist leaves it in
  its album.
- A **frame** shows one or more playlists. `list_frames` gives each
  frame's `id` (its `frame_pk`) and `playlists` (the ids it shows).
- **Your owner's frames** are the ones `list_frames` lists. **A relative's
  frame** is on their own Nixplay account: you reach it by sending photos
  to them as a Nixplay **friend** (`send_to_friends`), and their own
  settings decide which of their playlists, and so which frame, the photos
  land on. You can't see or change their frames or playlists.

## The verbs

| Verb | Does | Asks the owner |
|---|---|---|
| `list_frames` | the owner's frames, with the playlists each shows | no |
| `frame_status` | whether each frame is online, last seen | no |
| `frame_settings` | one frame's settings (`frame_pk`) | no |
| `list_friends` | Nixplay friends: `username`, `fullName`, `type` | no |
| `list_playlists` | playlists: `id`, `name`, `picture_count`, `on_frames` | no |
| `playlist_slides` | a page of a playlist's slides (`playlist_id`, `size`, `offset`) | no |
| `list_albums` | albums (`kind`: `email`, the default, or `web`) | no |
| `album_photos` | a page of an album's photos (`album_id`, `page`, `limit`) | no |
| `send_to_friends` | sends photos to friends' frames | **yes** |
| `put_playlist_on_frame` | a frame starts showing a playlist | **yes** |
| `take_playlist_off_frame` | a frame stops showing a playlist | **yes** |
| `create_playlist` | a new empty playlist (`name`) | **yes** |
| `rename_playlist` | renames one (`playlist_id`, `name`) | **yes** |
| `add_to_playlist` | adds one photo (`playlist_id`, `picture_id`) | **yes** |
| `remove_from_playlist` | takes one slide out (`playlist_item_id`) | **yes** |
| `delete_playlist` | deletes a playlist; its photos stay | **yes** |

Verbs that take `summary` show it to your owner when they're asked: say in
plain words what will happen, with names, not ids
(`"Send the beach photo to Nana Rose's frame"`).

## Who is "Grandma"?

People say "Grandma", "Mom's frame", "the kitchen". Match it like this:

1. `list_friends`: match on `fullName` (the name your owner saved them
   under, like `Nana Rose` or `Dad`). Only `type: "friend"` can be
   sent to; `sent-request` and `received-request` aren't friends yet, and
   `self` is your owner. Use `username` as the id.
2. Otherwise `list_frames`: match on the frame's `name` or `location`
   (`Living Room Frame`, `Kitchen`).
3. If more than one fits, or none, ask. Remember what your owner tells you
   ("Grandma is Nana Rose") in your notes, so you don't ask again.

## Sending a photo to a relative's frame

1. Find the photo's picture id. A photo already on Nixplay: look in
   `list_albums` and `album_photos` (by `filename`, or the most recent in
   `My Uploads`), or a slide's `dbId` from `playlist_slides`.
2. Find the friend's `username` (above).
3. Run it, both lists as JSON arrays inside a string:
   ```
   keepcmd resource invoke <connection> send_to_friends '{"summary":"Send the beach photo to Nana Rose","friends":"[\"nana@example.com\"]","picture_ids":"[123456789]"}'
   ```
4. When it succeeds, say it's been sent, once. It shows up when their frame
   next syncs; you can't see their frame to check.

## Putting photos on one of your owner's own frames

A frame shows playlists, so a photo reaches a frame through a playlist the
frame shows.

1. `list_frames` → the frame's `id` and the playlist ids it shows.
   `list_playlists` → their names.
2. Add the photo to one of those playlists (`add_to_playlist`), or make a
   playlist (`create_playlist`, then `add_to_playlist` for each photo) and
   put it on the frame (`put_playlist_on_frame`).
3. A playlist your owner didn't make (`sharing.owned` is `false`) is shared
   with them: adding to it adds for everyone in it. Say so first.

Playlist names: plain words, no double quotes or backslashes.

## Taking things off

- Off a frame, but keep the playlist: `take_playlist_off_frame`.
- One photo out of a playlist: `playlist_slides` → its `playlistItemId` →
  `remove_from_playlist`. The photo stays in its album.
- A whole playlist: `delete_playlist`. Say how many photos it has and which
  frames show it (`on_frames`) in the summary.
- You can't take a photo off a relative's frame: it's theirs now. Say so.

## Photos from the chat

A photo someone sends in the chat arrives in your folder only on keeps
that deliver chat files to agents, and putting a new photo onto Nixplay
needs an upload verb this version of the plugin doesn't have yet. Until
both arrive, say plainly that you can't take a photo from the chat yet,
and offer what you can: send or show a photo that's already on Nixplay
(your owner's uploads, or one a friend sent).

## When things fail

- `auth_failed`: the keep couldn't sign in to Nixplay. Tell your owner
  their Nixplay username or password needs checking on their Keep. Don't
  retry.
- `upstream_refused` or an error from Nixplay: say what it said, in a line.
  "Receivers aren't found" means the friend list was empty or wrong: check
  `list_friends` again.
- An ask your owner declined: say they declined; don't try another way.
- Never try to reach Nixplay any other way than these verbs.
