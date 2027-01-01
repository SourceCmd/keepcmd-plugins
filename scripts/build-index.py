#!/usr/bin/env python3
"""Build index.json from the plugins/ and modules/ trees.

The index is the only file the hearth CLI parses when installing from this
catalog. It names every plugin, its current version, and the sha256 of each
of its files. One detached signature over this file therefore covers the
entire catalog *including version numbers*, which is what makes rollback
attacks (serving an old vulnerable plugin) detectable — per-file signatures
would not, since every old file remains validly signed.

Deliberately deterministic: sorted keys, no timestamp, LF endings, trailing
newline. Rebuilding an unchanged tree must produce byte-identical output, so
"does this index match these files" is answerable by rebuilding and diffing.
That property is worth more than an embedded build date.

The index is NOT committed. It is generated at release time and uploaded as
a release asset next to catalog.tar.gz. A committed index can silently drift
from the manifests it describes; a generated one cannot.

The index has two sections:

  * plugins: every plugins/<namespace>/<name>/ with its manifest.yaml and,
    optionally, its module.md (the agent-facing instructions; a plugin's
    skill.md, the old name, is refused);
  * modules: the catalog modules (D-474 phase 5), reusable ways of doing a
    kind of job that a blueprint names or an owner adds to an agent. Each is
    modules/<namespace>/<slug>/module.md and nothing else, checked the way a
    Keep checks one before it stores it (internal/agentmodules/catalog.go in
    the Source Cmd repo): a catalog a Keep would refuse is never built.

Base plugins and add-ons (D-474 §6b): a plugin may be a base (`role: base`)
that owns a connection, or an add-on (`extends: <base>`) that runs on its
base's connection. Their fields are checked as a Keep checks them
(internal/addons in the Source Cmd repo, and releasetool check-index): an
add-on declares no credentials, snapshot, session or config, and every
extends names a base in this catalog. The index entry carries role, extends
and when_has, so a browse UI can list add-ons under their base.

Usage:
    scripts/build-index.py <catalog_version> [output_path]
    scripts/build-index.py --check     # validate only, write nothing
"""

import hashlib
import json
import os
import re
import sys

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required: pip install pyyaml (or apt install python3-yaml)")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_lint  # noqa: E402  (beside this file)

INDEX_SCHEMA = 1

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGINS_DIR = os.path.join(REPO_ROOT, "plugins")
MODULES_DIR = os.path.join(REPO_ROOT, "modules")

# A plugin's agent-facing instructions: its plugin module. Keeps read only
# this name (D-474 phase 5).
MODULE_FILE = "module.md"
# The old name, which no Keep reads any more: a plugin still shipping it
# would install and run without its instructions, so it fails the build.
OLD_SKILL_FILE = "skill.md"

# Files we publish for a plugin. Anything else in the directory is ignored
# rather than silently shipped — an author's scratch notes or editor backups
# must not become part of a signed artifact.
PUBLISHED_FILES = ("manifest.yaml", MODULE_FILE)

# A catalog module's caps, as the Keep's (internal/agentmodules/catalog.go):
# a module over any of them is refused by every Keep's sync and by
# releasetool check-index, so it fails here first. Sizes are bytes of UTF-8.
MODULE_ESSENTIALS_MAX = 1600
MODULE_DETAILS_MAX = 16 << 10
MODULE_NAME_MAX = 60
MODULE_SUMMARY_MAX = 200
MODULE_FILE_MAX = 20 << 10
MODULE_FRONT_MATTER = ("id", "version", "name", "summary")
DETAILS_MARKER = "<!-- details -->"
# Base plugins and add-ons, as the Keep's internal/addons: the fields need
# manifest_schema 5, and a has string (a when_has, covers or has_tags tag)
# is lowercase, 64 characters at most, 32 to a list.
ADDON_MIN_SCHEMA = 5
ADDON_FIELDS = ("role", "extends", "when_has", "covers", "has_tags", "summary_group")
HAS_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,63}$")
HAS_MAX = 32
PLUGIN_SLUG_RE = re.compile(r"^[a-z0-9_][a-z0-9_-]{0,39}/[a-z0-9_][a-z0-9_-]{0,63}$")
MODULE_ID_RE = re.compile(r"^[a-z0-9_][a-z0-9_-]{0,39}/[a-z0-9_][a-z0-9_-]{0,63}$")
SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


DESCRIPTION_MAX = 240


def short_description(manifest):
    """The manifest description's first paragraph, unwrapped.

    Exists so a browse UI (and the server-side poller in phase 2) can render
    a plugin list without fetching and parsing every manifest.

    Manifest descriptions are hand-wrapped YAML block scalars, so the first
    *line* is usually a sentence fragment ("...via the"). Joining the first
    paragraph and collapsing whitespace gives a usable sentence; the trailing
    paragraphs are AUTH notes and cross-references that belong in the detail
    view, not a list row.
    """
    desc = manifest.get("description") or ""
    paragraph = []
    for line in desc.splitlines():
        line = line.strip()
        if not line:
            if paragraph:
                break
            continue
        paragraph.append(line)
    text = " ".join(paragraph)
    if len(text) <= DESCRIPTION_MAX:
        return text
    # Truncate on a word boundary so the ellipsis doesn't land mid-word.
    clipped = text[:DESCRIPTION_MAX].rsplit(" ", 1)[0]
    return clipped + "…"


def discover_plugins():
    """Yield (slug, directory) for every plugins/<namespace>/<name>/."""
    if not os.path.isdir(PLUGINS_DIR):
        sys.exit("no plugins/ directory at %s" % PLUGINS_DIR)
    for namespace in sorted(os.listdir(PLUGINS_DIR)):
        ns_dir = os.path.join(PLUGINS_DIR, namespace)
        if not os.path.isdir(ns_dir):
            continue
        for name in sorted(os.listdir(ns_dir)):
            plugin_dir = os.path.join(ns_dir, name)
            if not os.path.isfile(os.path.join(plugin_dir, "manifest.yaml")):
                continue
            yield "%s/%s" % (namespace, name), plugin_dir


def validate_verbs(slug, manifest):
    """Check the verb block the way the daemon's ValidateManifest will.

    This repo is now the only home for first-party manifests, so this script
    is the last gate before publishing. It used to be backed up by Go tests in
    the monorepo that read the same files; those went away with the copy they
    read, so what they checked has to happen here instead.

    Deliberately mirrors the daemon's rules rather than inventing looser ones:
    a manifest that passes here and fails at install would be a catalog that
    publishes plugins nobody can install.
    """
    verbs = manifest.get("verbs") or []
    if not verbs:
        # Legal but almost certainly a mistake in a published plugin.
        print("  warning: %s declares no verbs" % slug)
        return

    seen = set()
    for i, verb in enumerate(verbs):
        if not isinstance(verb, dict):
            sys.exit("%s: verbs[%d] is not a mapping" % (slug, i))
        name = verb.get("name")
        if not name:
            sys.exit("%s: verbs[%d] has no name" % (slug, i))
        # Duplicate verb names are ambiguous everywhere downstream: IAM rules
        # are keyed on external_resource.<slug>.<verb>, so two verbs sharing a
        # name cannot be granted independently.
        if name in seen:
            sys.exit("%s: duplicate verb name %r" % (slug, name))
        seen.add(name)

        # A verb is one request (http:) or, from manifest_schema 4 (D-453),
        # a chain of 2 to 6 (steps:; 6 from Keep Cmd 0.1.95). The keep's own parser checks the rest
        # when the catalog is published.
        http = verb.get("http")
        steps = verb.get("steps")
        if http is not None and steps is not None:
            sys.exit("%s: verb %r has both http: and steps:" % (slug, name))
        if steps is not None:
            if int(manifest.get("manifest_schema") or 0) < 4:
                sys.exit("%s: verb %r uses steps:, which needs manifest_schema 4"
                         % (slug, name))
            # Schema 8 allows one step, for the step-only fields
            # (save_response_to, paginate, expect).
            fewest = 1 if int(manifest.get("manifest_schema") or 0) >= 8 else 2
            if not isinstance(steps, list) or not fewest <= len(steps) <= 6:
                sys.exit("%s: verb %r needs %d to 6 steps" % (slug, name, fewest))
            requests = steps
        elif http is not None:
            requests = [http]
        else:
            sys.exit("%s: verb %r has no http: or steps: block. Only declarative "
                     "plugins may be published here." % (slug, name))
        for req in requests:
            what = "step %r" % req.get("name") if steps is not None else "http"
            if not req.get("method"):
                sys.exit("%s: verb %r %s is missing its method" % (slug, name, what))
            if not req.get("url"):
                sys.exit("%s: verb %r %s is missing its url" % (slug, name, what))


def has_list(slug, field, value):
    """A list of has strings, or exit naming what's wrong."""
    if value is None:
        return []
    if not isinstance(value, list) or not value:
        sys.exit("%s: %s must be a non-empty list" % (slug, field))
    if len(value) > HAS_MAX:
        sys.exit("%s: %s lists %d; at most %d" % (slug, field, len(value), HAS_MAX))
    for v in value:
        if not isinstance(v, str) or not HAS_RE.match(v):
            sys.exit("%s: %s: %r isn't a has string (lowercase letters, digits, "
                     "._:-, 64 at most)" % (slug, field, v))
    return value


def validate_addon_fields(slug, manifest):
    """Check a manifest's base and add-on fields the way the Keep will.

    Returns the fields (an empty dict for a plain plugin). Mirrors
    addons.Validate (internal/addons/addons.go in the Source Cmd repo).
    """
    fields = {k: manifest[k] for k in ADDON_FIELDS if manifest.get(k) is not None}
    if not fields:
        return {}
    if int(manifest.get("manifest_schema") or 0) < ADDON_MIN_SCHEMA:
        sys.exit("%s: %s need manifest_schema %d" % (slug, ", ".join(sorted(fields)), ADDON_MIN_SCHEMA))
    role = fields.get("role")
    if role not in (None, "base"):
        sys.exit("%s: role must be base, or left out" % slug)
    extends = fields.get("extends")
    if role == "base" and extends:
        sys.exit("%s: a base extends nothing" % slug)
    has_list(slug, "when_has", fields.get("when_has"))
    has_list(slug, "covers", fields.get("covers"))
    if extends is not None:
        if not isinstance(extends, str) or not PLUGIN_SLUG_RE.match(extends):
            sys.exit("%s: extends must name a plugin (<namespace>/<name>)" % slug)
        if extends == slug:
            sys.exit("%s: extends itself" % slug)
        # An add-on runs on its base's connection: its address, credential,
        # sign-in and entities are the base's.
        for key in ("credentials", "snapshot", "session", "config_schema", "executable"):
            if manifest.get(key):
                sys.exit("%s: an add-on declares no %s; it uses its base's" % (slug, key))
        for key in ("has_tags", "summary_group"):
            if key in fields:
                sys.exit("%s: %s belongs to a base" % (slug, key))
        return fields
    if role != "base":
        sys.exit("%s: %s belong to a base (role: base) or an add-on (extends:)"
                 % (slug, ", ".join(sorted(fields))))
    for key in ("when_has", "covers"):
        if key in fields:
            sys.exit("%s: %s belongs to an add-on" % (slug, key))
    snapshot = manifest.get("snapshot") or {}
    labels = set(((snapshot.get("extract") or {}).get("labels") or {}).keys())
    group = fields.get("summary_group")
    if group is not None:
        if not snapshot:
            sys.exit("%s: summary_group needs a snapshot" % slug)
        if group not in labels:
            sys.exit("%s: summary_group %r isn't one of the snapshot's labels" % (slug, group))
    tags = fields.get("has_tags")
    if tags is not None:
        if not snapshot:
            sys.exit("%s: has_tags needs a snapshot" % slug)
        if not isinstance(tags, list) or not tags or len(tags) > HAS_MAX:
            sys.exit("%s: has_tags must list 1 to %d tags" % (slug, HAS_MAX))
        for t in tags:
            if not isinstance(t, dict) or set(t) - {"tag", "label", "equals", "contains"}:
                sys.exit("%s: a has_tags entry is {tag, label, equals | contains}" % slug)
            has_list(slug, "has_tags tag", [t.get("tag")])
            if t.get("label") not in labels:
                sys.exit("%s: has_tags %r: label %r isn't one of the snapshot's labels"
                         % (slug, t.get("tag"), t.get("label")))
            if (t.get("equals") is None) == (t.get("contains") is None):
                sys.exit("%s: has_tags %r: exactly one of equals or contains"
                         % (slug, t.get("tag")))
    return fields


def check_family(plugins):
    """Every extends names a base in the catalog."""
    for slug, entry in sorted(plugins.items()):
        base = entry.get("extends")
        if not base:
            continue
        if base not in plugins:
            sys.exit("%s: extends %s, which isn't in this catalog" % (slug, base))
        if plugins[base].get("role") != "base":
            sys.exit("%s: extends %s, which isn't a base (role: base)" % (slug, base))


def check_module_coverage(slug, manifest, plugin_dir):
    """Report verbs the plugin's module.md never mentions.

    A verb reaches an agent as a name in a list and nothing more. module.md is
    the only place it gets an example, an argument shape, or a warning about
    the trap in it — so a verb the module doesn't mention is one the agent
    will either ignore or use wrong. Worse, a module written before the verb
    existed often steers *away* from it: google_calendar_oauth's datetime
    rules told agents every datetime needs an offset for months after
    create_all_day_event shipped needing plain dates.

    Nothing else catches this. Adding a verb touches only manifest.yaml, and
    the index builder happily publishes and signs the result.

    Warns rather than fails. module.md is documented as optional and a release
    shouldn't be blocked on prose — but main() re-prints these at the end, so
    a warning can't quietly scroll past in a long build.
    """
    warnings = []
    verbs = [v.get("name") for v in (manifest.get("verbs") or [])
             if isinstance(v, dict) and v.get("name")]
    if not verbs:
        return warnings

    module_path = os.path.join(plugin_dir, MODULE_FILE)
    if not os.path.isfile(module_path):
        warnings.append("%s: no %s — %d verbs ship with no agent "
                        "guidance at all" % (slug, MODULE_FILE, len(verbs)))
        return warnings

    with open(module_path) as f:
        module = f.read()

    # Word-boundary match so `lock` doesn't count as covered by `unlock`.
    missing = [v for v in verbs
               if not re.search(r"\b%s\b" % re.escape(v), module)]
    if missing:
        warnings.append("%s: %s never mentions %s"
                        % (slug, MODULE_FILE, ", ".join(missing)))
    return warnings


def device_verbs(manifest):
    """The verbs that can run on people's own phones, in the manifest's
    order: a chief of staff reads them before the plugin is installed."""
    block = (manifest.get("device") or {}).get("verbs") or {}
    return [v["name"] for v in manifest.get("verbs") or []
            if v["name"] in block or "device" in (v.get("runs_on") or [])]


def build_entry(slug, plugin_dir):
    with open(os.path.join(plugin_dir, "manifest.yaml")) as f:
        manifest = yaml.safe_load(f)

    # The directory path IS the slug. The hearth daemon enforces the same
    # invariant at load time (plugin_registry.go), and the whole install
    # addressing scheme falls apart if the two disagree, so catch it here
    # rather than shipping a catalog that cannot be installed.
    declared = manifest.get("plugin_slug")
    if declared != slug:
        sys.exit("%s: manifest.plugin_slug is %r; must equal its directory path"
                 % (slug, declared))

    version = manifest.get("version")
    if not version:
        sys.exit("%s: manifest has no version" % slug)

    schema = manifest.get("manifest_schema")
    if not schema:
        sys.exit("%s: manifest has no manifest_schema" % slug)

    # Declarative-only through the fetch path. A declarative manifest is YAML
    # describing HTTP calls; a binary plugin is arbitrary code running as the
    # daemon user. Those are different risk classes and must not share a
    # trust path, so a binary plugin cannot enter the catalog at all.
    if manifest.get("executable"):
        sys.exit("%s: declares an executable. Only declarative plugins may be "
                 "published to this catalog; binary plugins install from a "
                 "local archive, where a human handled the file." % slug)

    validate_verbs(slug, manifest)
    fields = validate_addon_fields(slug, manifest)
    check_contract(slug, manifest)

    if os.path.exists(os.path.join(plugin_dir, OLD_SKILL_FILE)):
        sys.exit("%s: ships %s, which no Keep reads any more; rename it %s "
                 "(D-474 phase 5)" % (slug, OLD_SKILL_FILE, MODULE_FILE))

    files = {}
    for filename in PUBLISHED_FILES:
        path = os.path.join(plugin_dir, filename)
        if os.path.isfile(path):
            files[filename] = sha256_file(path)

    entry = {
        "version": str(version),
        "display_name": manifest.get("display_name") or slug,
        "description": short_description(manifest),
        "manifest_schema": int(schema),
        "files": files,
    }
    if manifest.get("auth_scheme"):
        entry["auth_scheme"] = manifest["auth_scheme"]
    if manifest.get("min_daemon_version"):
        entry["min_daemon_version"] = str(manifest["min_daemon_version"])
    for key in ("role", "extends", "when_has"):
        if key in fields:
            entry[key] = fields[key]
    phones = device_verbs(manifest)
    if phones:
        entry["device_verbs"] = phones
    return entry, check_module_coverage(slug, manifest, plugin_dir)


def has_control(text):
    """A control character other than a newline or a tab (or DEL)."""
    return any((ord(c) < 0x20 and c not in "\n\t") or ord(c) == 0x7F
               for c in text)


def one_line(field, value, cap):
    if not isinstance(value, str) or value.strip() == "":
        return ["%s is required" % field]
    if len(value.encode()) > cap:
        return ["%s is %d bytes; at most %d" % (field, len(value.encode()), cap)]
    if any(c in value for c in "\n\r\t") or has_control(value):
        return ["%s is one line of text" % field]
    return []


def parse_module(raw):
    """Parse a catalog module's module.md as the Keep does.

    Returns (module, problems): module is {id, version, name, summary,
    essentials, details} when problems is empty. Mirrors
    ParseCatalogModule (internal/agentmodules/catalog.go): front matter with
    exactly id, version, name and summary; then the essentials (no heading of
    their own: the Keep heads them with the name); then, optionally, the
    details marker and the details. The text is the catalog's, never a
    template.
    """
    if len(raw) > MODULE_FILE_MAX:
        return None, ["module.md is %d bytes; at most %d" % (len(raw), MODULE_FILE_MAX)]
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, ["module.md isn't UTF-8"]
    s = s.replace("\r\n", "\n")
    if not s.startswith("---\n"):
        return None, ["module.md has no front matter"]
    end = s.find("\n---\n", 4)
    if end < 0:
        return None, ["module.md's front matter isn't closed"]
    front, body = s[4:end], s[end + len("\n---\n"):]
    try:
        # BaseLoader reads every scalar as text, as the Keep's string fields
        # do: version 1.0.0 stays "1.0.0" and never becomes a number.
        fm = yaml.load(front, Loader=yaml.BaseLoader)
    except yaml.YAMLError:
        fm = None
    if not isinstance(fm, dict) or set(fm) - set(MODULE_FRONT_MATTER):
        return None, ["module.md's front matter: want id, version, name and summary only"]
    problems = []
    if not isinstance(fm.get("id"), str) or not MODULE_ID_RE.match(fm["id"]):
        problems.append("id must be <namespace>/<slug>, lowercase")
    if not isinstance(fm.get("version"), str) or not SEMVER_RE.match(fm["version"]):
        problems.append("version must be semver (1.0.0)")
    problems += one_line("name", fm.get("name"), MODULE_NAME_MAX)
    problems += one_line("summary", fm.get("summary"), MODULE_SUMMARY_MAX)
    essentials, found, details = body.partition(DETAILS_MARKER)
    essentials, details = essentials.strip(), details.strip()
    if essentials == "":
        problems.append("no essentials")
    elif len(essentials.encode()) > MODULE_ESSENTIALS_MAX:
        problems.append("the essentials are %d bytes; at most %d"
                        % (len(essentials.encode()), MODULE_ESSENTIALS_MAX))
    if found and details == "":
        problems.append("a details marker with no details")
    if DETAILS_MARKER in details:
        problems.append("more than one details marker")
    if len(details.encode()) > MODULE_DETAILS_MAX:
        problems.append("the details are %d bytes; at most %d"
                        % (len(details.encode()), MODULE_DETAILS_MAX))
    if has_control(essentials) or has_control(details):
        problems.append("the text holds a control character")
    if problems:
        return None, problems
    return {"id": fm["id"], "version": fm["version"], "name": fm["name"],
            "summary": fm["summary"], "essentials": essentials,
            "details": details}, []


def discover_modules():
    """Yield (id, directory) for every modules/<namespace>/<slug>/."""
    if not os.path.isdir(MODULES_DIR):
        return
    for namespace in sorted(os.listdir(MODULES_DIR)):
        ns_dir = os.path.join(MODULES_DIR, namespace)
        if not os.path.isdir(ns_dir):
            sys.exit("modules/%s: only folders belong in modules/" % namespace)
        for slug in sorted(os.listdir(ns_dir)):
            module_dir = os.path.join(ns_dir, slug)
            if not os.path.isdir(module_dir):
                sys.exit("modules/%s/%s: only folders belong in modules/%s/"
                         % (namespace, slug, namespace))
            yield "%s/%s" % (namespace, slug), module_dir


def build_module_entry(module_id, module_dir):
    """The index entry for one catalog module, or exit naming what's wrong.

    The entry repeats the file's version, name and summary, so a Keep can
    list modules without the tarball; the Keep refuses an entry whose file
    says otherwise, so both come from the one file here.
    """
    where = "modules/%s" % module_id
    if not MODULE_ID_RE.match(module_id):
        sys.exit("%s: the folder must be <namespace>/<slug>, lowercase letters, "
                 "digits, _ and -" % where)
    extra = sorted(set(os.listdir(module_dir)) - {MODULE_FILE})
    if extra:
        sys.exit("%s: a module is %s alone; also found %s"
                 % (where, MODULE_FILE, ", ".join(extra)))
    path = os.path.join(module_dir, MODULE_FILE)
    if not os.path.isfile(path):
        sys.exit("%s: no %s" % (where, MODULE_FILE))
    with open(path, "rb") as f:
        raw = f.read()
    module, problems = parse_module(raw)
    if problems:
        sys.exit("%s/%s: %s" % (where, MODULE_FILE, "; ".join(problems)))
    if module["id"] != module_id:
        sys.exit("%s/%s: its id is %r; must equal its folder, %s"
                 % (where, MODULE_FILE, module["id"], module_id))
    entry = {
        "version": module["version"],
        "name": module["name"],
        "summary": module["summary"],
        "files": {MODULE_FILE: hashlib.sha256(raw).hexdigest()},
    }
    return entry, module


def check_contract(slug, manifest):
    """The plugin verb contract's catalog checks (contract_lint.py), or exit
    naming every problem."""
    problems, _ = contract_lint.lint(manifest)
    if problems:
        sys.exit("%s: %s" % (slug, "; ".join(problems)))


def contract_warnings(slug, plugin_dir):
    """The contract checks' warnings for one plugin, each naming it."""
    with open(os.path.join(plugin_dir, "manifest.yaml")) as f:
        manifest = yaml.safe_load(f)
    _, warnings = contract_lint.lint(manifest)
    return ["%s: %s" % (slug, w) for w in warnings]


def build_index(catalog_version):
    """The index, and the warnings (module coverage, then the contract's)."""
    plugins = {}
    module_warnings = []
    other_warnings = []
    for slug, plugin_dir in discover_plugins():
        plugins[slug], warnings = build_entry(slug, plugin_dir)
        module_warnings.extend(warnings)
        other_warnings.extend(contract_warnings(slug, plugin_dir))
    module_warnings.extend(other_warnings)

    if not plugins:
        sys.exit("no plugins found under %s" % PLUGINS_DIR)
    check_family(plugins)

    modules = {}
    for module_id, module_dir in discover_modules():
        modules[module_id], module = build_module_entry(module_id, module_dir)
        print("  module %s %s: essentials %d bytes, details %d bytes"
              % (module_id, module["version"], len(module["essentials"].encode()),
                 len(module["details"].encode())))

    index = {
        "schema": INDEX_SCHEMA,
        "catalog_version": catalog_version,
        "plugins": plugins,
    }
    # Keeps before D-474 phase 5 ignore the key; an index with no modules
    # leaves it out, as the Keep's own encoding does.
    if modules:
        index["modules"] = modules
    return index, module_warnings


def main():
    args = sys.argv[1:]
    check_only = args[:1] == ["--check"]
    if not args:
        sys.exit(__doc__)
    catalog_version = "0" if check_only else args[0]
    out_path = args[1] if len(args) > 1 and not check_only else os.path.join(REPO_ROOT, "index.json")

    index, module_warnings = build_index(catalog_version)

    if check_only:
        print("ok (%d plugins, %d modules; public suffix list %s)"
              % (len(index["plugins"]), len(index.get("modules", {})), contract_lint.psl_version()))
    else:
        body = json.dumps(index, indent=2, sort_keys=True) + "\n"
        with open(out_path, "w", newline="\n") as f:
            f.write(body)
        print("wrote %s (%d plugins, %d modules, catalog_version=%s)"
              % (out_path, len(index["plugins"]), len(index.get("modules", {})),
                 catalog_version))

    # Last thing on screen, so it's still visible when the release script
    # hands back. These don't block the build — see check_module_coverage.
    if module_warnings:
        print("\nwarnings, module coverage and the verb contract (%d):" % len(module_warnings))
        for w in module_warnings:
            print("  " + w)


if __name__ == "__main__":
    main()
