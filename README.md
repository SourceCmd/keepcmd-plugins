# Keep Cmd plugins

The plugin catalog for Keep Cmd (`keepcmd`), the program that runs a keep —
the machine that is a Source Cmd space's server. Each plugin connects your
agents to an outside service — your calendar, your files, your smart home —
through a declared, permissioned set of actions. Plugins run on your keep, so
one installed plugin serves every space and app the keep runs: Loop Cmd chats
and Hearth Cmd households alike.

(This repo was `hearth-plugins`; it was renamed when the catalog stopped
belonging to one app. GitHub redirects the old name.)

Install one on your keep with:

```bash
keepcmd plugin install verge_labs/github
```

`keepcmd plugin list`, `uninstall` and `rollback` do the rest. Browsing this
page **is** the discovery mechanism for now: find the plugin you want below,
copy its slug, and install it. There is no `keepcmd plugin search` yet.

---

## Available plugins

| Slug | Name | Auth | What it does |
|---|---|---|---|
| `verge_labs/google_calendar` | Google Calendar (Service Account) | Service account | Same, for Google Workspace acting as any user. |
| `verge_labs/google_drive` | Google Drive (Service Account) | Service account | Same, for Workspace-wide access. |
| `verge_labs/google_people` | Google People (Service Account) | Service account | Look up people in a Workspace organization. |
| `verge_labs/home_assistant` | Home Assistant (connection only) | API key (an administrator's) | The connection to Home Assistant, shared by its add-ons: read state, list entities by kind and room, call any service (asks). Its add-ons choose what agents can control. |
| `verge_labs/home_assistant_lights` | Lights | Home Assistant's | Add-on: lights, switches, fans, brightness, scenes. |
| `verge_labs/home_assistant_climate` | Climate | Home Assistant's | Add-on: thermostat target and mode. |
| `verge_labs/home_assistant_locks` | Locks | Home Assistant's | Add-on: lock and unlock (both ask). |
| `verge_labs/home_assistant_covers` | Covers | Home Assistant's | Add-on: blinds, shades, garage doors. |
| `verge_labs/home_assistant_media` | Media | Home Assistant's | Add-on: transport, volume and power of media players. |
| `verge_labs/home_assistant_announce` | Announce | Home Assistant's | Add-on: speak on voice satellites. |
| `verge_labs/sonos` | Sonos | OAuth | Play, pause, skip, set volume, start favourites and playlists, group rooms. |
| `verge_labs/spotify` | Spotify | OAuth (your own app) | Search Spotify and play it, control transport and volume, move playback between devices. |
| `verge_labs/home_assistant_music_assistant` | Music Assistant | Home Assistant's | Add-on: play music by name on any speaker Home Assistant drives, per-room volume, grouping, move music between rooms. |
| `verge_labs/github` | GitHub | API key | Read and write GitHub issues, pull requests, files, and commits. |
| `verge_labs/club_automation` | Club Automation courts | Email and password (session sign-in) | Find open courts, book and cancel at a club whose member portal runs on Club Automation. Needs a keep with session sign-in (manifest schema 3). |
| `verge_labs/nixplay` | Nixplay frames | Username and password (session sign-in) | Your Nixplay frames, playlists and albums; put playlists on frames, and send photos to friends' frames (a grandparent's). Nixplay's unofficial web API. Needs manifest schema 3. |

### Three ways to play music

They overlap, and the right one depends on what the house already runs.

- **Music Assistant** is the one to reach for if Home Assistant is already in
  the house. It is provider-agnostic — whatever Music Assistant is connected to
  is reachable — plays by name with no search step, drives any speaker HA can
  drive, and is an add-on of the Home Assistant connection: no token of its own.
- **Sonos** talks to Sonos' own cloud. Use it when the speakers are Sonos and
  there is no Home Assistant. It can only start things already saved as Sonos
  favourites or playlists — there is no search.
- **Spotify** is the only one with the full Spotify catalogue and search, but
  it needs Spotify Premium and a one-time setup where you register your own
  free Spotify app (Spotify serves five users per app, so a shared one could
  never cover more than five households).

If Home Assistant is running and Music Assistant is installed on it, that plugin
is usually the least friction and the widest reach.

The Google plugins need a Google Workspace domain you administer: they connect
with a service account and domain-wide delegation. The per-account OAuth
versions (Google Calendar, Drive and Contacts) were withdrawn on 2026-12-12,
when the Keep stopped carrying a built-in Google OAuth app (D-489).

---

## What a plugin is

A plugin is **declarative**: a `manifest.yaml` describing HTTP calls, plus an
optional `module.md` (the plugin's module) that teaches an agent how to use
them. There is no
executable and no plugin process — the keep makes the calls itself.

That is a deliberate constraint, not a limitation we intend to lift casually.
A manifest can only do what it declares, and every verb in it is subject to
your permission rules. Arbitrary code running as you on your keep is a very
different risk, so binary plugins cannot be published here at all; they install
from a local archive, where a human handled the file.

```
plugins/<namespace>/<name>/
  manifest.yaml     # required — verbs, credentials, config schema
  module.md         # optional — agent-facing usage notes
```

The directory path must equal the manifest's `plugin_slug`. The index builder
and the keep both enforce this.

`module.md` was called `skill.md` until Keep Cmd 0.1.58 (D-474 phase 5).
Keeps read only `module.md` now, so the index builder refuses a plugin that
still ships `skill.md`, and every plugin declares `min_daemon_version:
"0.1.58"` so an older Keep refuses it plainly instead of running it without
its instructions.

`module.md` is optional in the format, but in practice a verb with no module
coverage is a verb agents use wrong — it reaches them as a bare name with no
example and no warning about its traps, and a module written before the verb
existed can actively steer away from it. So the index builder warns about any
verb its plugin's `module.md` never mentions, and about a plugin that has no
`module.md` at all. The warnings don't block a release; they print last, after
the "wrote index.json" line. Every first-party plugin should build clean.

`module.md`'s `description` frontmatter does double duty. Beyond steering an
agent that *already has* the plugin, it is the canonical capability summary a
**discovery agent** reads to decide whether this plugin fits a need it is trying
to solve — when we one day index the catalog for such agents to search, this is
the text they will search and then read. Write it so a reasoner with no prior
knowledge of the service can tell **what the plugin is for and which problems it
solves**, not only which verbs it exposes. Lead with the real-world scenarios
("scheduling meetings," "putting music on in a room," "saving energy by turning
things off") — a keyword search for a household problem should land here. The
`manifest.description` stays the mechanics/setup blurb; the two do not need to
repeat each other, and a plugin needs no separate "discovery" block — this
frontmatter is it.

### OAuth plugins

A plugin whose upstream needs OAuth declares its endpoints on the credential:

```yaml
credentials:
  - name: user_token
    type: oauth2_sonos          # the suffix IS the provider slug
    secret: true
    oauth:
      authorize_url: https://api.sonos.com/login/v3/oauth
      token_url: https://api.sonos.com/login/v3/oauth/access
      client_auth: basic        # basic (default) | form
      # authorize_params: {access_type: offline}   # optional, upstream-specific
    scopes: [playback-control-all]
```

That is the whole integration. The keep has one generic provider that reads
this block; there is no per-upstream code to write. Sign-in runs between the
app and your keep (PKCE), and the refresh token is sealed to your keep —
the relay never holds it.

**What is not here, and cannot be:** a `client_id` or `client_secret`. Google
plugins use Source Cmd's own app client, built into keepcmd. For any other
upstream, the person connecting registers their own free app with the
upstream (as Spotify's setup describes) and gives its client details to the
connection; its redirect URI is `https://relaycmd.com/oauth/redirect`, a
page that only hands the code back to the Source Cmd app.

Prefer `api_key` auth when the upstream offers it — the user pastes their own
token and nothing needs to be registered by anyone.

### Compatibility

A manifest may declare `min_daemon_version`. It means "this plugin needs a
runtime feature that older keepcmd binaries don't have" — for example
a plugin that uses the `||` fallback operator in its templates needs a
binary that has it, since older ones parse it as a literal path. Declaring the floor
turns a confusing runtime error into a refusal at install time telling you to
update the keep (`keepcmd hub update`).

This is distinct from `manifest_schema`, which says which *format* the
manifest is written in. Schema 3 adds two optional things: a top-level
`session:` block for sites that sign in with a username and password and keep
a cookie (the keep holds the session; the agent never sees the password or
the cookie), and a per-verb `effect:` — `read`, `change` or `send` — which
the rules view, the approval ask and taint handling all read (a verb without
one counts as `change`). Club Automation and Nixplay use schema 3; the
format is specified in the Source Cmd repo
(`docs/20261030-plugin-session-sign-in-design.md`).

### Base plugins and add-ons (manifest schema 5)

A platform's plugin can be split (D-474 §6b in the Source Cmd repo): a
**base** (`role: base`) owns the connection (address, credential, sign-in,
the snapshot) and its generic verbs; an **add-on** (`extends: <base>`) adds
verbs and its own `module.md`, and runs on its base's connection: it may not
declare credentials, a snapshot, a session or a config of its own. Installing
an add-on attaches it to every connection of its base; agents are granted
add-ons one by one.

- `when_has: [ha.lock]`: the add-on shows only when the base's snapshot has
  one of these strings. The base's `has` is every entity kind its snapshot
  finds, plus tags from `has_tags` (`{tag, label, equals | contains}`, tested
  on a snapshot label). What each string means is the base's to document.
- `covers: [ha.media_player]`: the kinds an add-on acts on, for the entity
  summary in an agent's prompt (defaults to `when_has`).
- `summary_group: area`: the snapshot label a base's entity summary groups
  by.
- `kind: {from: $.entity_id, before: ".", prefix: "ha."}`: a snapshot's kind
  from a field, cut before a separator and prefixed.

The Home Assistant base's `has` strings are `ha.<domain>` for every entity
domain it finds (`ha.light`, `ha.lock`, `ha.media_player`, ...) and
`ha.music_assistant` when an entity belongs to the Music Assistant
integration. It reads rooms through Home Assistant's template API, which
needs an administrator's token. It can't yet limit itself to the entities
exposed to Assist: Home Assistant answers that only over its WebSocket API,
which the Keep's declarative executor doesn't speak.

`scripts/build-index.py` checks these fields as a Keep does and refuses an
add-on with credentials or a snapshot, or one whose `extends` isn't a base in
this catalog. The index entry carries `role`, `extends` and `when_has`.

---

## Catalog modules

A **catalog module** is a reusable way of doing a kind of job: walking
someone through steps, keeping a list together, booking on the owner's
behalf. A blueprint names the ones its job uses (format 5's `modules:`), or
an owner adds one to any agent; it grants nothing. The Keep puts each one's
essentials in the agent's startup instructions, under "Ways of working",
and serves its details on demand (`keepcmd help <id>`).

They're job knowledge, never the Keep's mechanics: the Keep's own built-in
modules teach how to use a screen, a speaker, a chat or a connection, and
change with Keep Cmd. A catalog module says what to do with them in words
("works best with a screen: put the current step on it"), never a `keepcmd`
command.

```
modules/<namespace>/<slug>/
  module.md         # the module, and the only file in its folder
```

```markdown
---
id: sourcecmd/lists
version: 1.0.0
name: Lists
summary: Keeping a list together with people (shopping, packing, chores); add, tick off, read back
---
The essentials: what an agent needs to act. No heading of their own (the
Keep heads them with the name).
<!-- details -->
### Edge cases
The details, fetched when needed.
```

The index builder checks each one the way a Keep does before it stores it,
so a module every Keep would refuse never ships:

- front matter with exactly `id`, `version`, `name` and `summary`; `id` is
  its folder (`<namespace>/<slug>`), `version` plain semver;
- `name` at most 60 bytes and `summary` at most 200, each one line;
- essentials at most 1,600 bytes, details at most 16 KB, the file at most
  20 KB, UTF-8 with no control characters;
- `module.md` alone in its folder.

A published module version is never changed: a change is a new version.
Agents stay pinned to the version they got until their owner moves them.

| Id | What it's for |
|---|---|
| `sourcecmd/step_by_step` | Walking someone through a procedure, one step at a time |
| `sourcecmd/lists` | Keeping a list together: add, tick off, read back, group |
| `sourcecmd/timeline` | Planning backward from a deadline across several tasks |
| `sourcecmd/directory` | Knowing who and what people mean by their names for them |
| `sourcecmd/ledger` | A dated log of events, called back when relevant |
| `sourcecmd/transactions` | Booking, sending or changing things on the owner's behalf |
| `sourcecmd/research` | Answering from sources: search, read, compare, cite, date |
| `sourcecmd/panel` | Sharing a chat with other agents who each bring a view |
| `sourcecmd/safety` | Topics where a wrong answer hurts: standard guidance, never guess |

The build's tests: `python3 -m unittest discover -s tests`.

---

## Releases

Keeps fetch the catalog from **https://get.keepcmd.com/plugins/**
(`index.json`, `index.json.sig`, `catalog.tar.gz`), never from this repo or
its GitHub releases. Publishing is done from the Source Cmd repo:

```bash
SOURCECMD_PLUGIN_CATALOG_KEY=<plugin-catalog key file> \
  scripts/plugins/publish.sh <this checkout> <SourceCmd/keepcmd checkout> 2026.11.01
```

It runs this repo's `scripts/release.sh` to build `dist/`, signs the index,
checks it the way a keep will, and copies it into the get.keepcmd.com feed
checkout; it prints the commit and push commands rather than running them.

`index.json` is **not** committed. It is generated at publish time, because a
committed index can drift from the manifests it claims to describe.

Both artifacts are **reproducible**: the index has sorted keys and no
timestamp, and the tarball is built with a fixed mtime and owner. Rebuilding
an unchanged tree yields byte-identical files, so "do these artifacts match
this tree?" is answerable by rebuilding and comparing hashes.

### index.json

```json
{
  "schema": 1,
  "catalog_version": "2026.07.21",
  "plugins": {
    "verge_labs/google_drive_oauth": {
      "version": "0.1.3",
      "display_name": "Google Drive",
      "description": "Read and write files in Google Drive…",
      "auth_scheme": "oauth2_user",
      "manifest_schema": 2,
      "min_daemon_version": "0.1.58",
      "files": {
        "manifest.yaml": "<sha256 hex>",
        "module.md": "<sha256 hex>"
      }
    }
  },
  "modules": {
    "sourcecmd/lists": {
      "version": "1.0.0",
      "name": "Lists",
      "summary": "Keeping a list together…",
      "files": {"module.md": "<sha256 hex>"}
    }
  }
}
```

The index carries the sha256 of every published file, so one signature over
this one file covers the whole catalog **including version numbers**. That is
what makes a rollback attack — serving an old, vulnerable plugin — detectable.
Per-file signatures would not, because every old file remains validly signed.

The CLI additionally cross-checks the index's `version` against the extracted
`manifest.yaml` and refuses on mismatch, so a bad index build fails loudly
instead of installing something mislabelled.

### History and revocation

At publish time (not here: `publish.sh` in the Source Cmd repo, through
`releasetool catalog-history`), each plugin's entry gains `previous`: every
version published before the current one, newest first, with its manifest's
sha256, kept indefinitely. A bad version is marked `"revoked": true`, and every
Keep and phone refuses it. Each listed version's manifest is also served alone
at `plugins/<slug>/<version>/manifest.yaml`, so a phone fetches the one file a
request names. So a version is never republished with other content: change a
manifest, bump its version.

## The verb contract's checks

`scripts/build-index.py` (and `--check`) also runs the plugin verb contract's
catalog checks (`scripts/contract_lint.py`; the Source Cmd repo's
`docs/20261217-plugin-verb-contract-spec.md`, phase C3). It refuses a manifest
with an argument of type `url` or `host`; a `hosts` entry that isn't a DNS
name, or whose `*.` suffix is a public suffix (`*.co.uk`, `*.github.io`; an
`upload_hosts` `*.` entry too); a schema-6 `device.hosts_pattern` that isn't
anchored, has an unescaped `.`, or can match an ordinary label before a public
suffix (`^[a-z0-9-]+\.com$`); and a device verb that isn't declarative, has no
label, takes a file, or sends a request that isn't `https` or puts an argument
in a URL's scheme, host or path. It warns about verbs without `returns`.

The public suffix list is `scripts/public_suffix_list.dat`, a pinned copy of
https://publicsuffix.org/list/public_suffix_list.dat (ICANN and private
sections; its `VERSION` line says which, and `--check` prints it). Refresh it
by downloading that URL over it, in a PR of its own.

Tests: `python3 -m unittest discover -s tests`. With `SOURCECMD_REPO` set to a
Source Cmd checkout, they also run its conformance case for these checks
(`testdata/plugins/catalog-hosts-public-suffix`).

---

## Signing

TLS proves you reached get.keepcmd.com. It does not prove it served what we
published — a compromised repo, a stolen credential, or a bad upload all serve
perfectly valid TLS. The signature closes that gap, and it is the only reason
`keepcmd plugin install <name>` is meaningfully safer than piping a URL into a
shell.

`index.json` is signed with Ed25519, and `index.json.sig` is the detached
signature. Because the index carries a hash of every published file, one
signature covers the whole catalog.

The signing key is not compiled into keepcmd. Keep Cmd's root keys are, and
they delegate a key for the `plugin_catalog` role in a signed delegations
document on the same feed, with an expiry and a revocation list. A keep
verifies the delegation, then the catalog under the delegated key, so the
catalog key can be rotated or revoked without shipping a new binary. The
plugin-catalog key lives offline and is brought onto a machine only to sign.

### Superseded scripts

`scripts/keygen.sh` and `scripts/sign-index.sh` belong to the old scheme —
a single catalog key compiled into each binary, and a GitHub release per
catalog. Current keeps don't trust that key, and nothing reads GitHub
releases any more; key generation and signing are now Keep Cmd's release
tooling, driven by `publish.sh`. They are kept here for reference only.
`scripts/release.sh` and `scripts/build-index.py` are still used: they build
`dist/`.

---

## Contributing

Community plugin authoring isn't open yet — the signing and review process
that would make third-party plugins safe to distribute doesn't exist. If
you've built something you'd like to see here, open an issue.
