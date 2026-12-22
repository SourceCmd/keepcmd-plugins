---
name: nixplay
description: >
  Use when someone wants a photo on a digital picture frame, theirs or a
  relative's: "put this on Grandma's frame", "send these to Dad's Nixplay",
  "what's showing in the living room", "add the beach photos to the kitchen
  frame", "take that one off". Covers Nixplay frames (online status,
  settings, which playlists each shows), playlists (make, rename, fill,
  tidy, delete, put on or take off a frame), albums and their photos,
  playlists shared with the owner (often how a relative's frame is fed), and
  Nixplay friends, whose frames get photos through Nixplay's send-to-friend.
  Through the nixplay plugin, signed in as the owner, or as whoever asked,
  from their own phone.
---

# Nixplay frames

Invoke via `keepcmd resource invoke <connection> <verb> '<args-json>'`.
`<connection>` is the name your connection was given: the last part of this
skill's folder name (`…-nixplay` means `nixplay`). Use it as it is; there's
no need to list your resources. Arguments are one JSON object in single
quotes.

Without `--for`, everything is done as **your owner**, on their Nixplay
account. When someone else in the chat wants a photo sent for themselves, it
goes from their account and their phone: see "As someone else in the chat".
**Running a verb that sends or changes something is what
asks your owner** (unless they've allowed it): the command waits for their
answer, then returns the result, or fails with `denied`. Nothing asks them
before you run it. So never say you've asked, or that something is waiting
for approval, until you've run it.

## How Nixplay is put together

- A **photo** lives in an **album**. Its `id` (a number) is its picture id.
  Uploads go in your owner's **"My Uploads"** album, as Nixplay's own app
  puts them: never make an album for them.
- A **playlist** is an ordered list pointing at photos. Frames show
  playlists, never albums. Taking a photo out of a playlist leaves it in
  its album.
- A **frame** shows one or more playlists. `list_frames` gives each
  frame's `id` (its `frame_pk`) and `playlists` (the ids it shows).
- **Your owner's frames** are the ones `list_frames` lists. **A relative's
  frame** is on their own Nixplay account; you can't see or change it. A
  photo reaches it one of two ways:
  - **A shared playlist** (the usual way, and the one to prefer). A
    relative can share a playlist that their frame shows with your owner,
    who then adds photos to it as a contributor, as Nixplay's own app does.
    A frame given as a gift comes with one, often named "<Name>'s Gift".
    In `list_playlists` it has `sharing.owned: false` (someone else owns
    it), `sharing.contributors`, sometimes a `giftId`, and `on_frames`
    empty: `on_frames` lists only your owner's frames. Adding a photo puts
    it on their frame at its next sync, for everyone who shares it.
  - **Send to a friend** (`send_to_friends`), when there's no shared
    playlist for them: their own settings decide which of their playlists,
    and so which frame, the photo lands on.

## The verbs

| Verb | Does | Asks the owner |
|---|---|---|
| `list_frames` | the owner's frames: `id` (the `frame_pk`), `name`, `location`, `model`, `timezone`, `spaceFree`, `playlists` (each an `id`) | no |
| `frame_status` | each frame's `framePk`, `connected`, `lastSeen`, `lastConnected` (milliseconds) | no |
| `frame_settings` | one frame's settings (`frame_pk`): `frame` and `slideshow` | no |
| `list_friends` | Nixplay friends: `username`, `fullName`, `type`, `albumId` | no |
| `list_playlists` | playlists: `id`, `name`, `picture_count`, `type`, `on_frames` (`pk`, `name`), `sharing` (`owned` false: shared with your owner; `contributors`; absent when only your owner's), `giftId` | no |
| `playlist_slides` | a page of a playlist's slides (`playlist_id`, `size`, `offset`): `slides` (`playlistItemId`, `dbId`, `filename`, `caption`, `mediaType`), `hasNext`, `offset`, `pictureCount` | no |
| `list_albums` | albums: `id`, `title`, `photo_count`; no args for your uploads and friends' albums (`kind` takes only `email`, the default, or `web`) | no |
| `album_photos` | a page of an album's photos (`album_id`, `page`, `limit`): `id`, `filename`, `md5`, `caption` | no |
| `upload_photo_to_playlist` | uploads a photo file from your folder straight into a playlist, one ask; answers its `picture_id` | **yes** |
| `upload_photo` | uploads a photo file into an album (`My Uploads`); answers its `picture_id` | **yes** |
| `send_photo_to_friends` | uploads a photo file and sends it to friends' frames, one ask | **yes** |
| `send_to_friends` | sends photos already on Nixplay to friends' frames | **yes** |
| `put_playlist_on_frame` | a frame starts showing a playlist | **yes** |
| `take_playlist_off_frame` | a frame stops showing a playlist | **yes** |
| `create_playlist` | a new empty playlist (`name`); answers its `playlistId` | **yes** |
| `rename_playlist` | renames one (`playlist_id`, `name`) | **yes** |
| `add_to_playlist` | adds one photo (`playlist_id`, `picture_id`) | **yes** |
| `remove_from_playlist` | takes one slide out (`playlist_item_id`) | **yes** |
| `delete_playlist` | deletes a playlist; its photos stay | **yes** |
| `create_album` | a new empty album (`name`), only when your owner asks for one; answers its `id` | **yes** |
| `delete_photo` | deletes one of your owner's photos (`picture_id`) | **yes** |

Verbs that take `summary` show it to your owner when they're asked: say in
plain words what will happen, with names, not ids
(`"Send the beach photo to Nana Rose's frame"`).

`put_playlist_on_frame`, `take_playlist_off_frame`, `rename_playlist`,
`add_to_playlist`, `remove_from_playlist`, `delete_playlist` and
`delete_photo` answer only done or failed. To see the result, read it
again (`list_frames`, `list_playlists`, `playlist_slides`).

## Who is "Grandma"?

People say "Grandma", "Mom's frame", "the kitchen". Match it like this:

1. `list_playlists`: a shared playlist (`sharing.owned: false`) whose name
   carries theirs ("Nana Rose's Gift", "Rose and Lynn's frame"). People
   say "Grandma's frame"; what they mean is the playlist her frame shows,
   and you can't see her frame, so put it together from the playlist's
   name: "put this on Rose's frame" means add it to "Nana Rose's Gift".
   One plain match: use it, naming the playlist in the summary your owner
   approves, and note it. Several, or only a guess: ask, once.
2. Otherwise `list_friends`: match on `fullName` (the name your owner saved them
   under, like `Nana Rose` or `Dad`). Only `type: "friend"` can be
   sent to; `sent-request` and `received-request` aren't friends yet, and
   `self` is your owner. Use `username` as the id.
3. Otherwise `list_frames`: match on the frame's `name` or `location`
   (`Living Room Frame`, `Kitchen`).
4. If more than one fits, or none, ask. Remember what your owner tells you
   ("Grandma is Nana Rose") in your notes, so you don't ask again.

## Sending a photo to a relative's frame

Through their shared playlist when they have one (`add_to_playlist` with
the photo's picture id); otherwise as a friend:

1. A photo from the chat: see "Photos from the chat" below. A photo
   already on Nixplay: look in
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

When someone shares a photo in the chat and it's for you (they tagged you,
it's your one-to-one chat, or it's in your thread), your keep saves it in
your folder and your turn names it by its path, such as
`chat-files/3f9c2a1b7d40/8e1f…-IMG_2041.jpg`. That path is what the
upload verbs take as `photo`: as written, relative to your folder.

**To a relative's frame** ("put this on Grandma's frame"): when they have
a shared playlist (see "Who is Grandma?"), upload straight into it with
`upload_photo_to_playlist`, exactly as for one of your owner's own frames
below, and say first that everyone sharing the playlist sees it. Only
when they have none, send it as a friend:

1. Which photo: the one the person who tagged you just shared. If they
   shared several and said "these", do each; if it's unclear which, ask.
2. Who: the friend's `username` (above).
3. Upload and send in one go, one ask:
   ```
   keepcmd resource invoke <connection> send_photo_to_friends '{"summary":"Send the photo Sam just shared to Nana Rose","photo":"chat-files/3f9c2a1b7d40/8e1f-IMG_2041.jpg","friends":"[\"nana@example.com\"]"}'
   ```
   The photo is kept in your owner's `My Uploads` album, which the verb
   finds itself: never make an album for photos from the chat. It answers
   the new `picture_id`. Say it's on its way, once.

**To one of your owner's own frames** ("put this on the living room
frame"): upload it straight into a playlist that frame shows, one ask.

1. The frame and its playlists: `list_frames` (its `playlists`), then
   `list_playlists` for their names. Use the playlist your notes say new
   photos go in. Otherwise, if the frame shows one playlist of type
   `normal`, that one (skip `favourite` ones); if it shows several, ask
   which, once. Either way, write the frame's name and that playlist's
   name and id in your notes, so next time it's no lookups.
2. Upload into it:
   ```
   keepcmd resource invoke <connection> upload_photo_to_playlist '{"summary":"Put the photo Sam just shared on the living room frame","photo":"chat-files/3f9c2a1b7d40/8e1f-IMG_2041.jpg","playlist_id":3456789}'
   ```
   It answers the new `picture_id`. Say it's done, once: the frame shows
   it at its next sync.

A photo can be JPEG or PNG, up to 25 MB. Nixplay takes a HEIC upload
(an iPhone's own format) and then silently drops it, so the upload verbs
refuse one. When a photo is HEIC, say so in a line and ask whoever sent
it to share it again as a JPEG (an up-to-date Loop app sends iPhone
photos as JPEG on its own). Anything else (a PDF, a
video) can't go on a frame this way: say so.

If your keep is too old for uploads, the upload verbs won't be there:
say plainly you can't take a photo from the chat on this keep, and offer
what you can (a photo already on Nixplay).

## As someone else in the chat

When someone other than your owner wants a photo on **their** people's
frames ("send this to Bob's frame for me"), do it as them, on their own
Nixplay account, from their phone: add `--for <their name>`. Never send it
from your owner's account instead, unless your owner says so in the chat.

Four verbs take `--for`: `list_friends`, `list_playlists`,
`send_photo_to_friends` and `upload_photo_to_playlist`.

**What to tell someone new to this**, in a line or two: post the photo here
and say whose frame it's for; their phone asks for their own Nixplay
sign-in the first time. The sign-in stays on their phone (you and your owner
never see it), and there's nothing for them to install. Never ask for their
password in the chat.

1. **Who.** Their "Bob" is in their account, not your owner's. Look in your
   notes for what **this person** calls whom; never use one person's Bob
   for another. Not there: `list_playlists` with `--for` (a playlist shared
   with them that carries the name), then `list_friends` with `--for`, and
   match as in "Who is Grandma?". Write it in your notes under their name
   ("Alex's Bob: friend bob@example.com"), so next time there's no lookup.
   ```
   keepcmd resource invoke <connection> list_friends '{}' --for Alex
   ```
2. **Send it**, with the photo's `chat-files/` path as you were given it.
   Their phone uses its own copy, so it must be a photo from this chat:
   ```
   keepcmd resource invoke <connection> send_photo_to_friends '{"summary":"The beach photo, to Bob","photo":"chat-files/3f9c2a1b7d40/8e1f-IMG_2041.jpg","friends":"[\"bob@example.com\"]"}' --for Alex
   ```
   or `upload_photo_to_playlist` with the `playlist_id` of a playlist shared
   with them. One photo a request.
3. Each answers at once with `{"status":"pending",…}`: say "Alex, check
   your phone." The outcome comes later as a new message: "done" (a
   lookup's answer comes with it: carry on to the send), "declined",
   "expired" (they can ask again), or "failed" with a code.

- Only while answering that person's own message, in the chat they asked in.
- `"unsupported"`: their phone can't do this yet. Ask them to update Loop
  Cmd.
- `sign_in_rejected`: their Nixplay password needs checking on their phone.
  Tell them; don't retry.
- `bad_args`: the photo isn't in this chat any more, or isn't a JPEG or
  PNG up to 25 MB. Ask them to share it again.

## When things fail

- `bad_args`: an argument wasn't in the shape the verb takes. Ids
  (`frame_pk`, `playlist_id`, `album_id`, `picture_id`) are numbers
  without quotes; `playlist_item_id` is the string `playlist_slides` gave;
  `kind` is `email` or `web`; `friends` and `picture_ids` are JSON arrays
  inside a string; names have no double quotes or backslashes, 100
  characters at most; `size` is 1 to 100, `limit` 1 to 1000. Fix it and
  run the verb again.
- `auth_failed`: the keep couldn't sign in to Nixplay. Tell your owner
  their Nixplay username or password needs checking on their Keep. Don't
  retry.
- `upstream_refused` or an error from Nixplay: say what it said, in a line.
  "Receivers aren't found" means the friend list was empty or wrong: check
  `list_friends` again.
- An ask your owner declined: say they declined; don't try another way.
- "still wasn't ready" from `send_photo_to_friends` or `upload_photo`: the
  file reached Nixplay, but a photo uploaded into an album can take a long
  while to show there, and sometimes never does. Never upload it again
  (that makes copies). A shared playlist doesn't have this problem:
  uploads into a playlist show within seconds.
- Never try to reach Nixplay any other way than these verbs.
