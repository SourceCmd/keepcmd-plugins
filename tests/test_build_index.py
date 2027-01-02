"""Tests for scripts/build-index.py: plugin modules and catalog modules.

Standard library only (plus PyYAML, which the build itself needs):

    python3 -m unittest discover -s tests

The catalog module checks mirror the Keep's (ParseCatalogModule in
internal/agentmodules/catalog.go, and releasetool check-index), so a case
here that passes would pass there.
"""

import hashlib
import importlib.util
import json
import os
import re
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_index", os.path.join(ROOT, "scripts", "build-index.py"))
bi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bi)
import contract_lint as cl  # noqa: E402  (build-index.py put scripts/ on the path)
import yaml  # noqa: E402

# The `keepcmd` commands the Keep's built-in modules teach (the Source Cmd
# repo's internal/agentmodules/mechanics.go; `blueprintcheck -mechanics`
# prints them). A catalog module is job knowledge: it names what to do with
# a screen or a speaker in words, never the Keep's commands, which the
# built-in modules teach and may change.
MECHANICS = [
    r"\bkeepcmd\s+display\s+(publish|clear|scroll|query|list)\b",
    r"\bkeepcmd\s+voice\s+handoff\b",
    r"\bkeepcmd\s+presence\s+assert\b",
    r"\bkeepcmd\s+resource\s+invoke\b",
    r"\bkeepcmd\s+acquire\b",
]


def module_md(id="sourcecmd/lists", version="1.0.0", name="Lists", summary="Keeping a list together",
              essentials="Keep the list in a file.", details=None, extra_front=""):
    s = "---\nid: %s\nversion: %s\nname: %s\nsummary: %s\n%s---\n%s\n" % (
        id, version, name, summary, extra_front, essentials)
    if details is not None:
        s += "<!-- details -->\n" + details + "\n"
    return s.encode()


class ParseModule(unittest.TestCase):
    def ok(self, raw):
        m, problems = bi.parse_module(raw)
        self.assertEqual(problems, [])
        return m

    def bad(self, raw, want):
        m, problems = bi.parse_module(raw)
        self.assertIsNone(m)
        self.assertTrue(any(want in p for p in problems), problems)

    def test_plain_module(self):
        m = self.ok(module_md(details="### More\nThe edge cases."))
        self.assertEqual(m["id"], "sourcecmd/lists")
        self.assertEqual(m["version"], "1.0.0")
        self.assertEqual(m["essentials"], "Keep the list in a file.")
        self.assertEqual(m["details"], "### More\nThe edge cases.")

    def test_details_are_optional(self):
        self.assertEqual(self.ok(module_md())["details"], "")

    def test_crlf_reads_as_lf(self):
        self.ok(module_md().replace(b"\n", b"\r\n"))

    def test_version_stays_text(self):
        # A YAML number would be 1.0; the Keep reads text, and wants semver.
        self.bad(module_md(version="1.0"), "semver")
        self.ok(module_md(version="10.20.3"))
        self.bad(module_md(version="01.0.0"), "semver")

    def test_front_matter_is_exactly_four_fields(self):
        self.bad(module_md(extra_front="when: always\n"), "id, version, name and summary only")
        raw = b"---\nid: sourcecmd/lists\nversion: 1.0.0\nname: Lists\n---\nText\n"
        self.bad(raw, "summary is required")

    def test_front_matter_must_open_and_close(self):
        self.bad(b"id: sourcecmd/lists\n", "no front matter")
        self.bad(b"---\nid: sourcecmd/lists\n", "isn't closed")

    def test_id(self):
        self.bad(module_md(id="lists"), "<namespace>/<slug>")
        self.bad(module_md(id="SourceCmd/lists"), "<namespace>/<slug>")
        self.ok(module_md(id="sourcecmd/step_by_step"))

    def test_name_and_summary_caps(self):
        self.ok(module_md(name="n" * 60))
        self.bad(module_md(name="n" * 61), "name is 61 bytes")
        self.ok(module_md(summary="s" * 200))
        self.bad(module_md(summary="s" * 201), "summary is 201 bytes")
        # Bytes, not characters, as the Keep counts.
        self.bad(module_md(name="é" * 31), "name is 62 bytes")

    def test_essentials_cap(self):
        self.ok(module_md(essentials="e" * 1600))
        self.bad(module_md(essentials="e" * 1601), "the essentials are 1601 bytes")
        # Surrounding whitespace isn't counted, as the Keep trims it.
        self.ok(module_md(essentials="\n\n" + "e" * 1600 + "\n\n"))

    def test_essentials_required(self):
        self.bad(module_md(essentials="  ", details="Only details."), "no essentials")

    def test_details_cap(self):
        self.ok(module_md(details="d" * (16 << 10)))
        self.bad(module_md(details="d" * ((16 << 10) + 1)), "the details are")

    def test_whole_file_cap(self):
        raw = module_md(details="d" * (16 << 10)) + b"#" * (4 << 10)
        self.bad(raw, "at most 20480")

    def test_markers(self):
        self.bad(module_md(details=""), "a details marker with no details")
        self.bad(module_md(details="a\n<!-- details -->\nb"), "more than one details marker")

    def test_control_characters(self):
        self.bad(module_md(essentials="a\x07b"), "control character")
        self.bad(module_md(details="a\x7fb"), "control character")
        self.ok(module_md(essentials="a\tb\nc"))

    def test_not_utf8(self):
        self.bad(module_md(essentials="x").replace(b"x", b"\xff"), "UTF-8")


class ModuleTree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = bi.MODULES_DIR
        bi.MODULES_DIR = self.tmp

    def tearDown(self):
        bi.MODULES_DIR = self.saved
        shutil.rmtree(self.tmp)

    def put(self, rel, raw):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(raw)

    def entries(self):
        return {mid: bi.build_module_entry(mid, d)[0] for mid, d in bi.discover_modules()}

    def test_entry_shape(self):
        raw = module_md()
        self.put("sourcecmd/lists/module.md", raw)
        self.assertEqual(self.entries(), {"sourcecmd/lists": {
            "version": "1.0.0",
            "name": "Lists",
            "summary": "Keeping a list together",
            "files": {"module.md": hashlib.sha256(raw).hexdigest()},
        }})

    def test_module_md_alone(self):
        self.put("sourcecmd/lists/module.md", module_md())
        self.put("sourcecmd/lists/notes.txt", b"scratch")
        with self.assertRaises(SystemExit) as cm:
            self.entries()
        self.assertIn("module.md alone", str(cm.exception))

    def test_id_matches_folder(self):
        self.put("sourcecmd/shopping/module.md", module_md(id="sourcecmd/lists"))
        with self.assertRaises(SystemExit) as cm:
            self.entries()
        self.assertIn("must equal its folder", str(cm.exception))

    def test_missing_file(self):
        os.makedirs(os.path.join(self.tmp, "sourcecmd", "lists"))
        with self.assertRaises(SystemExit) as cm:
            self.entries()
        self.assertIn("no module.md", str(cm.exception))

    def test_bad_module_fails_the_build(self):
        self.put("sourcecmd/lists/module.md", module_md(essentials="e" * 2000))
        with self.assertRaises(SystemExit) as cm:
            self.entries()
        self.assertIn("the essentials are 2000 bytes", str(cm.exception))

    def test_no_modules_folder(self):
        bi.MODULES_DIR = os.path.join(self.tmp, "absent")
        self.assertEqual(self.entries(), {})


class PluginModules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = bi.PLUGINS_DIR
        bi.PLUGINS_DIR = self.tmp
        d = os.path.join(self.tmp, "acme", "lamp")
        os.makedirs(d)
        with open(os.path.join(d, "manifest.yaml"), "w") as f:
            f.write("plugin_slug: acme/lamp\nversion: 1.0.0\nmanifest_schema: 2\n"
                    "verbs:\n  - name: turn_on\n    http: {method: POST, url: 'https://lamp.example/on'}\n"
                    "  - name: turn_off\n    http: {method: POST, url: 'https://lamp.example/off'}\n")
        self.dir = d

    def tearDown(self):
        bi.PLUGINS_DIR = self.saved
        shutil.rmtree(self.tmp)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), "w") as f:
            f.write(text)

    def test_module_md_is_published(self):
        self.write("module.md", "turn_on and turn_off")
        entry, warnings = bi.build_entry("acme/lamp", self.dir)
        self.assertEqual(sorted(entry["files"]), ["manifest.yaml", "module.md"])
        self.assertEqual(warnings, [])

    def test_skill_md_is_refused(self):
        self.write("skill.md", "turn_on and turn_off")
        with self.assertRaises(SystemExit) as cm:
            bi.build_entry("acme/lamp", self.dir)
        self.assertIn("rename it module.md", str(cm.exception))

    def test_coverage_warns_on_module_md(self):
        self.write("module.md", "turn_on only")
        _, warnings = bi.build_entry("acme/lamp", self.dir)
        self.assertEqual(warnings, ["acme/lamp: module.md never mentions turn_off"])
        os.remove(os.path.join(self.dir, "module.md"))
        _, warnings = bi.build_entry("acme/lamp", self.dir)
        self.assertIn("no module.md", warnings[0])


HUB_BASE = """plugin_slug: acme/hub
version: 1.0.0
manifest_schema: 5
role: base
summary_group: room
has_tags:
  - {tag: acme.party, label: source, equals: party}
credentials:
  - {name: token, secret: true}
verbs:
  - name: list_entities
    http: {method: GET, url: 'https://hub.example/list'}
snapshot:
  http: {method: GET, url: 'https://hub.example/all'}
  extract:
    iterate: $[*]
    entity_id: $.id
    kind: {from: $.id, before: ".", prefix: "acme."}
    labels: {room: $.room, source: $.source}
"""

HUB_LAMPS = """plugin_slug: acme/hub_lamps
version: 1.0.0
manifest_schema: 5
extends: acme/hub
when_has: [acme.lamp]
verbs:
  - name: lamp_on
    http: {method: POST, url: 'https://hub.example/on'}
"""


class Addons(unittest.TestCase):
    """Base plugins and add-ons, checked as the Keep's internal/addons."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = bi.PLUGINS_DIR
        bi.PLUGINS_DIR = self.tmp

    def tearDown(self):
        bi.PLUGINS_DIR = self.saved
        shutil.rmtree(self.tmp)

    def put(self, slug, text):
        d = os.path.join(self.tmp, *slug.split("/"))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "manifest.yaml"), "w") as f:
            f.write(text)
        return d

    def entries(self):
        plugins = {slug: bi.build_entry(slug, d)[0] for slug, d in bi.discover_plugins()}
        bi.check_family(plugins)
        return plugins

    def refused(self, want):
        with self.assertRaises(SystemExit) as cm:
            self.entries()
        self.assertIn(want, str(cm.exception))

    def test_family_builds_and_is_indexed(self):
        self.put("acme/hub", HUB_BASE)
        self.put("acme/hub_lamps", HUB_LAMPS)
        e = self.entries()
        self.assertEqual(e["acme/hub"]["role"], "base")
        self.assertNotIn("extends", e["acme/hub"])
        self.assertEqual(e["acme/hub_lamps"]["extends"], "acme/hub")
        self.assertEqual(e["acme/hub_lamps"]["when_has"], ["acme.lamp"])
        self.assertNotIn("role", e["acme/hub_lamps"])

    def test_addon_with_credentials(self):
        self.put("acme/hub", HUB_BASE)
        self.put("acme/hub_lamps", HUB_LAMPS + "credentials:\n  - {name: token, secret: true}\n")
        self.refused("declares no credentials")

    def test_addon_with_snapshot(self):
        self.put("acme/hub", HUB_BASE)
        self.put("acme/hub_lamps", HUB_LAMPS + "snapshot:\n  http: {method: GET, url: 'https://x/'}\n")
        self.refused("declares no snapshot")

    def test_addon_with_config(self):
        self.put("acme/hub", HUB_BASE)
        self.put("acme/hub_lamps", HUB_LAMPS + "config_schema: {type: object}\n")
        self.refused("declares no config_schema")

    def test_extends_needs_a_base(self):
        self.put("acme/hub_lamps", HUB_LAMPS)
        self.refused("isn't in this catalog")
        self.put("acme/hub", HUB_BASE.replace("role: base\n", "").replace("summary_group: room\n", "")
                 .replace("has_tags:\n  - {tag: acme.party, label: source, equals: party}\n", ""))
        self.refused("isn't a base")

    def test_old_schema(self):
        self.put("acme/hub", HUB_BASE.replace("manifest_schema: 5", "manifest_schema: 4"))
        self.refused("need manifest_schema 5")

    def test_group_is_a_label(self):
        self.put("acme/hub", HUB_BASE.replace("summary_group: room", "summary_group: floor"))
        self.refused("isn't one of the snapshot's labels")

    def test_tag_has_one_test(self):
        self.put("acme/hub", HUB_BASE.replace("equals: party", "equals: party, contains: par"))
        self.refused("exactly one of equals or contains")

    def test_has_strings(self):
        self.put("acme/hub", HUB_BASE)
        self.put("acme/hub_lamps", HUB_LAMPS.replace("[acme.lamp]", "[Acme Lamp]"))
        self.refused("isn't a has string")

    def test_fields_on_the_wrong_side(self):
        self.put("acme/hub", HUB_BASE + "when_has: [acme.lamp]\n")
        self.refused("when_has belongs to an add-on")
        shutil.rmtree(os.path.join(self.tmp, "acme"))
        self.put("acme/hub", HUB_BASE)
        self.put("acme/hub_lamps", HUB_LAMPS + "summary_group: room\n")
        self.refused("summary_group belongs to a base")
        shutil.rmtree(os.path.join(self.tmp, "acme"))
        self.put("acme/plain", "plugin_slug: acme/plain\nversion: 1.0.0\nmanifest_schema: 5\n"
                 "when_has: [acme.lamp]\nverbs:\n  - name: x\n    http: {method: GET, url: 'https://x/'}\n")
        self.refused("belong to a base (role: base) or an add-on")


def contract_manifest(extra="", verb_extra="", schema=6, url="https://{{config.host}}/x", args=""):
    return yaml.safe_load(
        "plugin_slug: acme/demo\ndisplay_name: Demo\nmanifest_schema: %d\n%s"
        "verbs:\n  - name: get_it\n    label: Get it\n    effect: read\n%s%s"
        "    http:\n      method: GET\n      url: \"%s\"\n" % (schema, extra, verb_extra, args, url))


class Contract(unittest.TestCase):
    """The plugin verb contract's catalog checks (contract_lint.py, spec C3)."""

    def problems(self, m):
        return cl.lint(m)[0]

    def refused(self, m, want):
        p = self.problems(m)
        self.assertTrue(any(x.startswith(want) or want in x for x in p), p)

    def test_public_suffixes(self):
        for name in ("com", "co.uk", "github.io", "s3.amazonaws.com", "anything.ck"):
            self.assertTrue(cl.is_public_suffix(name), name)
        for name in ("myclub.co.uk", "example.com", "clubautomation.com", "www.ck"):
            self.assertFalse(cl.is_public_suffix(name), name)
        self.assertNotEqual(cl.psl_version(), "unknown")

    def test_hosts(self):
        ok = 'hosts: ["api.example.com", "*.clubautomation.com", "*.myclub.co.uk"]\n'
        self.assertEqual(self.problems(contract_manifest(ok, "    runs_on: [keep, device]\n")), [])
        for entry, want in (('"*.co.uk"', "hosts[0]"), ('"*.github.io"', "hosts[0]"), ('"*.com"', "hosts[0]"),
                            ('"Example.com"', "hosts[0]"), ('"localhost"', "hosts[0]"), ('"*.*.example.com"', "hosts[0]"),
                            ('"https://example.com"', "hosts[0]"), ('"a.*.example.com"', "hosts[0]")):
            self.refused(contract_manifest("hosts: [%s]\n" % entry), want)
        self.refused(contract_manifest("hosts: []\n"), "hosts must be")

    def test_hosts_owner(self):
        self.assertEqual(self.problems(contract_manifest("hosts: owner\nhost_from: ha_url\n")), [])
        self.refused(contract_manifest("hosts: owner\n"), "hosts: owner needs host_from")
        self.refused(contract_manifest("hosts: owner\nhost_from: ha_url\n", "    runs_on: [keep, device]\n"),
                     "hosts: owner can't run on a device")
        self.refused(contract_manifest("hosts: owner\nhost_from: ha_url\nsession: {hosts: [x]}\n"),
                     "hosts: owner can't have a session")

    def test_upload_hosts(self):
        self.assertEqual(self.problems(contract_manifest('upload_hosts: ["up.s3.amazonaws.com", "*.uploads.example.com"]\n')), [])
        self.refused(contract_manifest('upload_hosts: ["*.s3.amazonaws.com"]\n'), "upload_hosts[0]")

    def test_url_and_host_args(self):
        for t in ("url", "host"):
            self.refused(contract_manifest(args="    args:\n      where: {type: %s}\n" % t), "verb 'get_it' arg 'where' is type")

    def test_hosts_pattern(self):
        def pat(p):
            return contract_manifest("device:\n  hosts_pattern: '%s'\n  verbs:\n    get_it: {label: Get it}\n" % p)
        self.assertEqual(self.problems(pat(r"^[a-z0-9-]+\.clubautomation\.com$")), [])
        self.assertEqual(self.problems(pat(r"^(api|www)\.example\.com$")), [])
        self.refused(pat(r"^myclub.example.com$"), "device.hosts_pattern")
        self.refused(pat(r"^[a-z0-9-]+\.com$"), "device.hosts_pattern")
        self.refused(pat(r"^[a-z]+\.co\.uk$"), "device.hosts_pattern")
        self.refused(pat(r"^[^/]+$"), "device.hosts_pattern")
        self.refused(pat(r"[a-z]+\.example\.com$"), "device.hosts_pattern must be anchored")
        self.refused(pat(r"^[a-z]+\.example\.com\$"), "device.hosts_pattern must be anchored")
        # A dot in a character class is literal.
        self.assertEqual(self.problems(pat(r"^[a-z.]+\.clubautomation\.com$")), [])

    def test_device_verbs(self):
        dev = "device:\n  hosts_pattern: '^api\\.example\\.com$'\n  verbs:\n    get_it: {label: Get it}\n"
        self.assertEqual(self.problems(contract_manifest(dev)), [])
        self.refused(contract_manifest(dev, url="http://{{config.host}}/x"), "verb 'get_it' http: url must start with https://")
        self.refused(contract_manifest(dev, url="https://{{config.host}}/{{args.id}}"), "url has {{args.*}}")
        self.assertEqual(self.problems(contract_manifest(dev, url="https://{{config.host}}/x?id={{args.id}}")), [])
        self.refused(contract_manifest(dev, "    runs_on: [keep]\n"), "verb 'get_it' is in device.verbs and says runs_on: [keep]")
        self.refused(contract_manifest(dev, "    runs_on: [phone]\n"), "runs_on must list")
        # A file: the person's phone uses its own copy (D-584).
        self.assertEqual(self.problems(contract_manifest(dev, args="    args:\n      photo: {type: file}\n")), [])
        self.refused(contract_manifest(dev, "    confirm_with: nope\n"), "confirm_with names no verb")
        self.refused(contract_manifest(dev, schema=5), "a device: block needs manifest_schema 6")
        self.refused(contract_manifest("", "    runs_on: [device]\n"), "must name hosts")
        nolabel = contract_manifest(dev)
        del nolabel["verbs"][0]["label"]
        self.assertEqual(self.problems(nolabel), [])  # the device block's label
        nolabel["device"]["verbs"]["get_it"] = {}
        self.refused(nolabel, "has no label")
        signin = contract_manifest(dev + "session:\n  sign_in:\n    - {name: a, method: GET, url: 'http://x.example.com/'}\n")
        self.refused(signin, "session.sign_in[0]: url must start with https://")

    def test_returns(self):
        p, w = cl.lint(contract_manifest())
        self.assertEqual(p, [])
        self.assertTrue(any("without returns" in x and "get_it" in x for x in w), w)
        p, w = cl.lint(contract_manifest(verb_extra="    returns: [id]\n"))
        self.assertEqual(w, [])
        self.refused(contract_manifest('hosts: ["api.example.com"]\n', schema=7), "verb 'get_it' has no returns")
        dev = "device:\n  hosts_pattern: '^api\\.example\\.com$'\n  verbs:\n    get_it: {label: Another}\n"
        _, w = cl.lint(contract_manifest(dev))
        self.assertTrue(any("gives label at the verb and in device.verbs" in x for x in w), w)

    def test_contract_schema(self):
        hosts = 'hosts: ["api.example.com"]\n'
        ok = contract_manifest(hosts, "    returns: [text]\n", schema=7)
        self.assertEqual(self.problems(ok), [])
        nolabel = contract_manifest(hosts, "    returns: [text]\n", schema=7)
        del nolabel["verbs"][0]["label"]
        self.refused(nolabel, "verb 'get_it' has no label")
        self.refused(contract_manifest("", "    returns: [text]\n", schema=7), "hosts is required")
        dev = hosts + "device:\n  verbs:\n    get_it: {allow_without_asking: true}\n"
        self.assertEqual(self.problems(contract_manifest(dev, "    returns: [text]\n", schema=7)), [])
        for extra in ("label: Get it", "returns: [text]", "confirm_with: get_it"):
            m = contract_manifest(hosts + "device:\n  verbs:\n    get_it: {%s}\n" % extra,
                                  "    returns: [text]\n", schema=7)
            self.refused(m, "device.verbs.get_it.")
        m = contract_manifest(hosts + "device:\n  hosts_pattern: '^api\\.example\\.com$'\n  verbs:\n    get_it: {}\n",
                              "    returns: [text]\n", schema=7)
        self.refused(m, "device.hosts_pattern is not part")
        self.refused(contract_manifest(hosts, "    returns: [text]\n", schema=7,
                                       args="    args:\n      a: {type: colour}\n"), "type 'colour' is not")
        self.refused(contract_manifest(hosts, "    returns: [text]\n", schema=7,
                                       args="    args:\n      summary: {type: string}\n"), "must be type: summary")
        self.assertEqual(self.problems(contract_manifest(hosts, "    returns: [text]\n", schema=7,
                                                         args="    args:\n      summary: {type: summary}\n      n: {type: int}\n")), [])

    def test_refused_at_build(self):
        tmp = tempfile.mkdtemp()
        try:
            d = os.path.join(tmp, "acme", "demo")
            os.makedirs(d)
            with open(os.path.join(d, "manifest.yaml"), "w") as f:
                f.write("plugin_slug: acme/demo\nversion: 1.0.0\nmanifest_schema: 6\nhosts: ['*.co.uk']\n"
                        "verbs:\n  - name: get_it\n    http: {method: GET, url: 'https://x.co.uk/'}\n")
            with self.assertRaises(SystemExit) as cm:
                bi.build_entry("acme/demo", d)
            self.assertIn("acme/demo: hosts[0]", str(cm.exception))
        finally:
            shutil.rmtree(tmp)

    def test_conformance_corpus(self):
        """The Source Cmd repo's corpus case for these checks,
        testdata/plugins/catalog-hosts-public-suffix (its readers skip it),
        when SOURCECMD_REPO points at a checkout."""
        repo = os.environ.get("SOURCECMD_REPO")
        if not repo:
            self.skipTest("SOURCECMD_REPO not set")
        with open(os.path.join(repo, "testdata", "plugins", "catalog-hosts-public-suffix", "case.json")) as f:
            case = json.load(f)
        for c in case["manifest_checks"]:
            p = self.problems(yaml.safe_load(c["yaml"]))
            if c["ok"]:
                self.assertEqual(p, [], c["name"])
            else:
                self.assertTrue(any(x.startswith(c["error_prefix"]) for x in p), (c["name"], p))


class RealCatalog(unittest.TestCase):
    """The repo as it stands."""

    def test_builds(self):
        index, _ = bi.build_index("2026.12.10")
        self.assertEqual(json.loads(json.dumps(index))["schema"], 1)
        self.assertNotIn("skills", index)
        for slug, entry in index["plugins"].items():
            self.assertNotIn("skill.md", entry["files"], slug)
            # club_automation 0.4.0 is the contract schema (7); nixplay
            # and the Home Assistant family (1.1.0) are too, with
            # JSON field paths in returns (C6).
            want = "0.1.58"
            if slug == "verge_labs/club_automation":
                want = "0.1.81"  # the first Keep Cmd release that reads schema 7
            elif slug == "verge_labs/nixplay":
                want = "0.1.95"  # the first with photos on people's phones (D-584)
            elif slug.startswith("verge_labs/home_assistant"):
                want = "0.1.82"  # the first Keep Cmd release with C6
            elif slug == "verge_labs/google_drive":
                want = "0.1.155"  # the first whose device runs carry files and given items
            self.assertEqual(entry.get("min_daemon_version"), want, slug)
        # What can run on people's own phones, read before an install.
        phones = {slug: e["device_verbs"] for slug, e in index["plugins"].items() if "device_verbs" in e}
        self.assertEqual(sorted(phones), ["verge_labs/club_automation", "verge_labs/google_drive", "verge_labs/nixplay"])
        self.assertEqual(sorted(phones["verge_labs/google_drive"]),
                         ["get_info", "list", "pull_doc", "pull_file", "pull_sheet", "push_doc", "push_sheet"])
        self.assertEqual(phones["verge_labs/nixplay"],
                         ["list_friends", "list_playlists", "upload_photo_to_playlist", "send_photo_to_friends"])
        self.assertTrue(index["modules"])
        for mid, entry in index["modules"].items():
            self.assertEqual(sorted(entry), ["files", "name", "summary", "version"], mid)
            self.assertEqual(list(entry["files"]), ["module.md"], mid)

    def test_home_assistant_family(self):
        index, _ = bi.build_index("2026.12.10")
        p = index["plugins"]
        self.assertEqual(p["verge_labs/home_assistant"]["role"], "base")
        for name in ("lights", "climate", "locks", "covers", "media", "announce", "music_assistant"):
            self.assertEqual(p["verge_labs/home_assistant_" + name]["extends"], "verge_labs/home_assistant", name)

    def test_no_plugin_ships_skill_md(self):
        for ns in os.listdir(bi.PLUGINS_DIR):
            for name in os.listdir(os.path.join(bi.PLUGINS_DIR, ns)):
                self.assertFalse(os.path.exists(os.path.join(bi.PLUGINS_DIR, ns, name, "skill.md")),
                                 "%s/%s" % (ns, name))

    def test_catalog_modules_restate_no_keep_mechanics(self):
        for mid, d in bi.discover_modules():
            with open(os.path.join(d, "module.md")) as f:
                text = f.read()
            for pattern in MECHANICS:
                self.assertIsNone(re.search(pattern, text), "%s names %s" % (mid, pattern))


if __name__ == "__main__":
    unittest.main()
