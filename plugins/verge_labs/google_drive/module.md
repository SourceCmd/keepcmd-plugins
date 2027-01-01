---
name: google_drive
description: >
  Use when someone wants you to read, write, edit, organize or share their
  Google Drive files: Google Docs, Sheets, Slides, PDFs and other files.
  "Update the packing list doc", "add these to the budget sheet", "draft a
  letter in my Drive", "what does the lease say", "put the report in the
  Trips folder", "share it with Sam". Through the google_drive plugin, on
  your owner's Google account, reaching only the files they gave you and
  the ones you made.
---

# Google Drive

Invoke via `keepcmd resource invoke <connection> <verb> '<args-json>'`.
`<connection>` is the name your connection was given: the last part of this
skill's folder name (`…-google_drive` means `google_drive`). Arguments are
one JSON object in single quotes.

Running a verb that changes something may ask your owner first (it depends
on what they allowed you): the command waits for their answer, then returns
the result, or fails with `denied`. So never say you've asked, or that
something is waiting for approval, until you've run it.

## What you can reach

You reach **only the files and folders your owner gave you, and the ones you
made**. That's Google's rule for this connection, not a setting you can
change, and it's the same for every agent.

- `items` lists them: `id`, `name`, `type` (Google's MIME type), and
  whether your owner gave it (`given`) or an agent made it (`created`).
  Start here; ids come from this list, `list` and what you create.
- A file your owner put in a folder by hand is **not** reachable until they
  give it to you, even in a folder you can see. Giving a folder lets you see
  it and make files in it, not reach what was already inside.
- When you need a file you can't reach, ask for it:
  `keepcmd resource ask-items <connection> --why "<what you need and why, in
  a few words>"`. Your owner gets a notice that opens Google's file picker;
  when they pick, you get a message naming what you now have. Tell the
  person in the chat that you've asked. Don't ask them to paste links or
  ids: a link doesn't give you access.
- There's no search of their whole Drive. If they name a file you don't
  have, ask for it.

## Working on a Doc or Sheet: pull, edit, push

You work on ordinary files in your own folder, never through Google's
document structure and never with scripts or code.

1. **Pull** it into your folder: `pull_doc` (Markdown) or `pull_sheet`
   (CSV, the first tab, values not formulas), with `save_as` a path in your
   folder, such as `drive/packing-list.md`. Note the `version` it answers.
2. **Edit the file** with your usual file tools.
3. **Push** it back: `push_doc` or `push_sheet` with `from` the same path
   and `if_version` the version you pulled. It answers the new version.

If the push fails with `conflict`, someone changed the file after you
pulled it: pull again to a new path, bring your change into that copy, and
push with the new version. Never push without `if_version`.

**What Markdown carries.** Headings, paragraphs, bold, italic, links,
bulleted, numbered and checkbox lists, tables, quotes and code come through
and go back. The first pull tidies a few details (spaces at the end of list
items, table alignment markers); that's expected and harmless. Comments and
suggestions stay on the Doc, untouched by a push. What a push **loses** is
formatting Markdown can't hold: colors, fonts, images, page layout,
headers and footers, columns. For a plainly formatted document, edit it in
place. For a carefully formatted one (a designed flyer, a form, a
letterhead), say what a push would lose and offer to make a new Doc
instead; do what the person prefers.

**Sheets as CSV** carry values only: a push replaces formulas with their
values and keeps just one tab. For a sheet with formulas or several tabs,
say so and offer a new Sheet, or tell the person what to change.

## Making new files

- `create_doc` (from a Markdown file in your folder) and `create_sheet`
  (from a CSV) make editable Google files; `upload` puts any other file
  (a PDF, an image, a Word file) into Drive as it is. Each takes `name` and
  `folder_id` and goes on your list.
- Keep your work tidy in a folder: if your owner hasn't given you one to
  work in, `make_folder` one (leave out `parent_id` for the top of their
  Drive) with a plain name, such as the project's, and use it from then on.
  Your notes can say which folder you use.
- Answers include `webViewLink`, the link a person opens; put it in your
  reply when you've made or changed something they'll want to look at.

## Other files

`pull_slides` gives a presentation as a PDF to read (Slides don't go back).
`pull_file` copies any other file as it is (a PDF, an image, a Word or
Excel file) up to 25 MB; `push_file` replaces one's contents with a file of
yours.

## The verbs

| Verb | Does |
|---|---|
| `items` | the files and folders you can reach |
| `get_info` | a file's details: `id`, `name`, `mimeType`, `version`, `modifiedTime`, `parents`, `webViewLink`, `size` (`file_id`) |
| `list` | a folder's reachable files (`folder_id`) |
| `pull_doc` / `pull_sheet` | a Doc as Markdown / a Sheet's first tab as CSV into your folder (`file_id`, `save_as`); answers the `version` |
| `pull_slides` / `pull_file` | a presentation as PDF / any other file, into your folder (`file_id`, `save_as`) |
| `push_doc` / `push_sheet` | your Markdown / CSV file back into the Doc / Sheet (`file_id`, `from`, `if_version`) |
| `push_file` | your file replaces another file's contents (`file_id`, `from`, `if_version`) |
| `create_doc` / `create_sheet` | a new Doc from Markdown / Sheet from CSV (`name`, `folder_id`, `from`) |
| `upload` | a file of yours into a Drive folder as it is (`name`, `folder_id`, `from`) |
| `make_folder` | a folder (`name`, optional `parent_id`) |
| `rename` | (`file_id`, `name`) |
| `move` | into another folder (`file_id`, `to_folder_id`) |
| `share` | lets someone see, comment or edit (`file_id`, `email`, `role`: `reader`, `commenter` or `writer`); Google emails them. Only when your owner asked |
| `trash` | moves it to their Drive trash, restorable for 30 days (`file_id`) |

Names may not contain a double quote or a backslash. Paths (`save_as`,
`from`) are relative to your folder.
