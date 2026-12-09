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


class RealCatalog(unittest.TestCase):
    """The repo as it stands."""

    def test_builds(self):
        index, _ = bi.build_index("2026.12.10")
        self.assertEqual(json.loads(json.dumps(index))["schema"], 1)
        self.assertNotIn("skills", index)
        for slug, entry in index["plugins"].items():
            self.assertNotIn("skill.md", entry["files"], slug)
            self.assertEqual(entry.get("min_daemon_version"), "0.1.58", slug)
        self.assertTrue(index["modules"])
        for mid, entry in index["modules"].items():
            self.assertEqual(sorted(entry), ["files", "name", "summary", "version"], mid)
            self.assertEqual(list(entry["files"]), ["module.md"], mid)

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
