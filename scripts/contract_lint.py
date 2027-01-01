"""The plugin verb contract's catalog checks (phase C3).

The Source Cmd repo's docs/20261217-plugin-verb-contract-spec.md assigns
these to the catalog build (build-index.py): the readers (the Keep, the
phone) check the rest. A manifest these refuse is never published.

  * No argument of type url or host, at any schema (spec §3.1).
  * hosts (§7.1): each entry a lower-case DNS name of two labels or more, or
    `*.` before one; a `*.` suffix must sit under a registrable domain, not
    be a public suffix (`*.co.uk`, `*.github.io` refused; `*.myclub.co.uk`
    fine). `hosts: owner` needs host_from, no session and no device verbs.
    upload_hosts' `*.` entries get the same public-suffix check (§10 item 11).
  * Schema 6's device.hosts_pattern (§7.3): anchored, every `.` escaped
    outside a character class, and unable to match a host made of one
    ordinary label before a public suffix (`^[a-z0-9-]+\\.com$` refused).
  * Device verbs (§6, §7.2): a verb in device.verbs, or whose runs_on
    includes device, is declarative, takes no file argument before schema 8
    (D-746: from 8 the Keep and the phone move files), has a label,
    and every request of it and of its confirm_with verb, and of the
    plugin's session, is https with no argument in its scheme, host or
    path; the plugin names hosts or hosts_pattern; runs_on is a list of
    keep and device, and a device-block verb doesn't say [keep].
  * The contract schema (7, §8.4): every verb has label and returns at the
    verb; the plugin names hosts (a list, or owner); the device block holds
    only verbs with allow_without_asking (its hosts_pattern, and a device
    verb's label, confirm_with and returns, are refused); an argument of a
    type the contract doesn't know is refused, and summary is type: summary.
    The readers make the same checks at load; the build refuses first.
  * returns (§5): required on every verb in the contract schema (7);
    warned about on a legacy verb that has it neither at the verb nor in
    the device block. §8.2: warned when the verb and the device block both
    give label, confirm_with or returns and they differ.

The public suffix list is a pinned copy of publicsuffix.org's, ICANN and
private sections both, vendored beside this file (public_suffix_list.dat;
its VERSION and COMMIT lines say which). Refresh it by downloading
https://publicsuffix.org/list/public_suffix_list.dat over it, in a PR of
its own.
"""

import os
import re

PSL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public_suffix_list.dat")

CONTRACT_SCHEMA = 7
FORBIDDEN_ARG_TYPES = ("url", "host")
RUNS_ON = ("keep", "device")
# The argument types the contract knows (spec §3.1), legacy spellings and
# no type included.
KNOWN_ARG_TYPES = ("", "string", "integer", "int", "number", "float", "boolean", "bool",
                   "date", "time", "datetime", "enum", "summary", "file")
# Schema 8's (D-739, D-740): an id on the connection's given-items list,
# and a path in the agent's folder a response is saved to. Keep only: the
# Keep refuses them on device verbs.
SCHEMA8_ARG_TYPES = ("item", "save_path")

LABEL = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
DNS_NAME_RE = re.compile(r"^%s(?:\.%s)+$" % (LABEL, LABEL))

# Ordinary labels a too-wide hosts_pattern would let stand for a
# registrable domain: letters, digits, a hyphen, an IDN, short and long.
PROBE_LABELS = ("x", "ab", "abc", "abcd", "abcde", "abcdefgh", "example", "a1", "1a",
                "1", "12", "a-b", "xn--p1ai", "abcdefghijklmnopqrstuvwxyz0123456789")

_psl = None


def public_suffixes():
    """The list's rules: (normal, wildcard parents, exceptions), ASCII."""
    global _psl
    if _psl is not None:
        return _psl
    normal, wild, exc = set(), set(), set()
    with open(PSL_PATH, encoding="utf-8") as f:
        for line in f:
            rule = line.strip().split()[0] if line.strip() else ""
            if not rule or rule.startswith("//"):
                continue
            kind = normal
            if rule.startswith("!"):
                kind, rule = exc, rule[1:]
            elif rule.startswith("*."):
                kind, rule = wild, rule[2:]
            try:
                rule = ".".join(l.encode("idna").decode("ascii") if l else l
                                for l in rule.lower().split("."))
            except UnicodeError:
                continue
            kind.add(rule)
    _psl = (normal, wild, exc)
    return _psl


def psl_version():
    with open(PSL_PATH, encoding="utf-8") as f:
        for line in f:
            if line.startswith("// VERSION:"):
                return line.split(":", 1)[1].strip()
    return "unknown"


def is_public_suffix(name):
    """Whether name is a public suffix (a TLD counts: the list's implicit *)."""
    normal, wild, exc = public_suffixes()
    name = name.lower().strip(".")
    if name in exc:
        return False
    if "." not in name or name in normal:
        return True
    return name.split(".", 1)[1] in wild


def suffix_probes():
    """A host for every public suffix: an ordinary label before it."""
    normal, wild, _ = public_suffixes()
    suffixes = sorted(normal | {"w." + p for p in wild})
    for s in suffixes:
        for label in PROBE_LABELS:
            yield label + "." + s


def check_host_entry(where, entry, problems):
    if not isinstance(entry, str):
        problems.append("%s isn't a host name" % where)
        return
    name = entry[2:] if entry.startswith("*.") else entry
    if not DNS_NAME_RE.match(name):
        problems.append("%s %r: a lower-case DNS name of two labels or more, or *. before one"
                        % (where, entry))
        return
    if entry.startswith("*.") and is_public_suffix(name):
        problems.append("%s %r: %s is a public suffix; a *. entry must sit under a registrable domain"
                        % (where, entry, name))


def unescaped_dot(pattern):
    """Whether pattern has a `.` outside a character class, unescaped."""
    i, in_class = 0, False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            i += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
        elif c == "[":
            in_class = True
            # A ] first in a class is literal.
            if pattern[i + 1:i + 2] == "^":
                i += 1
            if pattern[i + 1:i + 2] == "]":
                i += 1
        elif c == ".":
            return True
        i += 1
    return False


def check_hosts_pattern(pattern, problems):
    where = "device.hosts_pattern"
    if not isinstance(pattern, str) or not pattern:
        problems.append("%s must be a regex" % where)
        return
    if not pattern.startswith("^") or not pattern.endswith("$") or pattern.endswith("\\$"):
        problems.append("%s must be anchored: start with ^ and end with $" % where)
        return
    if unescaped_dot(pattern):
        problems.append("%s %r has an unescaped . (it matches any character); write \\." % (where, pattern))
        return
    try:
        rx = re.compile(pattern)
    except re.error as e:
        problems.append("%s: %s" % (where, e))
        return
    for host in suffix_probes():
        if rx.fullmatch(host):
            problems.append("%s %r is too wide: it matches %s, a single label before a public suffix"
                            % (where, pattern, host))
            return


def before_query(url):
    """The template up to its query or fragment, as the readers cut it."""
    depth, i = 0, 0
    while i < len(url):
        if url.startswith("{{", i):
            depth += 1
            i += 2
            continue
        if depth > 0 and url.startswith("}}", i):
            depth -= 1
            i += 2
            continue
        if depth == 0 and url[i] in "?#":
            return url[:i]
        i += 1
    return url


def refers_to_args(text):
    return any(re.search(r"\bargs\.", expr) for expr in re.findall(r"\{\{(.*?)\}\}", text, re.S))


STEP_REF = r"\s*steps\.[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*\s*"
PATH_ARG_TYPES = ("integer", "int", "enum")
# From schema 8 an item (an id on the connection's given list, D-745) may
# sit in a device url's path too: the phone checks it against its list.
PATH_ARG_TYPES_8 = PATH_ARG_TYPES + ("item",)


def literal_host(url):
    """The host a url writes out, or None when a template names it."""
    m = re.match(r"https?://([^/?#]+)", url)
    return m.group(1).lower() if m and "{{" not in m.group(1) else None


def on_upload_host(host, upload_hosts):
    return any(host == h or (h.startswith("*.") and host.split(".", 1)[1:] == [h[2:]])
               for h in upload_hosts if isinstance(h, str))


def check_step_ids(where, url, upload_hosts, problems):
    """§7.2 rule 5: an earlier answer in a url that writes its host out."""
    if not isinstance(url, str):
        return
    host = literal_host(url)
    refs = [e for e in re.findall(r"\{\{(.*?)\}\}", url, re.S) if re.search(r"\bsteps\.", e)]
    if host is None or not refs or on_upload_host(host, upload_hosts):
        return
    if not url.startswith("https://"):
        problems.append("%s: a url taking an id from an earlier answer must start with https://" % where)
    elif not all(re.fullmatch(STEP_REF, e) for e in refs):
        problems.append("%s: url may take an earlier answer only as {{steps.<step>.<capture>}}, alone" % where)


def check_device_url(where, url, problems, args=None, schema=0, upload_hosts=()):
    # §7.2 rule 4: an upload address, an earlier answer whole.
    if isinstance(url, str) and upload_hosts and re.fullmatch(r"\{\{" + STEP_REF + r"\}\}", url):
        return
    if not isinstance(url, str) or not url.lower().startswith("https://"):
        problems.append("%s: url must start with https://" % where)
    elif refers_to_args(before_query(url)):
        # Rule 2: in the contract schema an integer or an enum may sit in the path.
        if schema >= CONTRACT_SCHEMA and literal_host(url):
            for e in re.findall(r"\{\{(.*?)\}\}", before_query(url), re.S):
                for name in re.findall(r"\bargs\.([^\s,()|]*)", e):
                    spec = (args or {}).get(name)
                    allowed = PATH_ARG_TYPES_8 if schema >= 8 else PATH_ARG_TYPES
                    if not isinstance(spec, dict) or spec.get("type") not in allowed:
                        problems.append("%s: url has {{args.%s}} in its path; on a device only integer, "
                                        "enum and item arguments may go there" % (where, name))
            return
        problems.append("%s: url has {{args.*}} in its scheme, host or path; arguments may go only "
                        "in query, form, JSON body and header values" % where)


def requests_of(verb):
    if isinstance(verb.get("http"), dict):
        return [("http", verb["http"])]
    steps = verb.get("steps")
    if isinstance(steps, list):
        return [("step %r" % (s.get("name") if isinstance(s, dict) else i), s)
                for i, s in enumerate(steps) if isinstance(s, dict)]
    return []


def session_requests(session):
    if not isinstance(session, dict):
        return []
    out = []
    for key in ("sign_in", "check", "sign_out"):
        v = session.get(key)
        for i, s in enumerate(v if isinstance(v, list) else [v] if isinstance(v, dict) else []):
            if isinstance(s, dict):
                out.append(("session.%s[%d]" % (key, i), s))
    return out


def lint(manifest):
    """(problems, warnings) for one manifest under the contract's catalog checks."""
    problems, warnings = [], []
    schema = int(manifest.get("manifest_schema") or 0)
    verbs = [v for v in (manifest.get("verbs") or []) if isinstance(v, dict)]
    by_name = {v.get("name"): v for v in verbs}
    device = manifest.get("device") if isinstance(manifest.get("device"), dict) else None
    device_verbs = (device or {}).get("verbs") or {}
    if not isinstance(device_verbs, dict):
        problems.append("device.verbs must map verb names to their settings")
        device_verbs = {}

    # §3.1: no argument names a place to send something.
    for v in verbs:
        args = v.get("args") or {}
        if isinstance(args, dict):
            for name, spec in sorted(args.items()):
                t = spec.get("type") if isinstance(spec, dict) else None
                if isinstance(t, str) and t.lower() in FORBIDDEN_ARG_TYPES:
                    problems.append("verb %r arg %r is type %s; no argument may name a place to send something"
                                    % (v.get("name"), name, t))

    # §7.1 hosts.
    hosts = manifest.get("hosts")
    if hosts == "owner":
        if not isinstance(manifest.get("host_from"), str) or not manifest.get("host_from"):
            problems.append("hosts: owner needs host_from, the config key holding the base URL")
        if manifest.get("session"):
            problems.append("hosts: owner can't have a session")
        if device_verbs or any("device" in (v.get("runs_on") or []) for v in verbs if isinstance(v.get("runs_on"), list)):
            problems.append("hosts: owner can't run on a device")
    elif hosts is not None:
        if not isinstance(hosts, list) or not hosts:
            problems.append("hosts must be a non-empty list of host names, or owner")
        else:
            for i, h in enumerate(hosts):
                check_host_entry("hosts[%d]" % i, h, problems)
    for i, h in enumerate(manifest.get("upload_hosts") or []):
        if isinstance(h, str) and h.startswith("*.") and DNS_NAME_RE.match(h[2:]) and is_public_suffix(h[2:]):
            problems.append("upload_hosts[%d] %r: %s is a public suffix" % (i, h, h[2:]))

    for v in verbs:
        for what, req in requests_of(v):
            check_step_ids("verb %r %s" % (v.get("name"), what), req.get("url"), manifest.get("upload_hosts") or [], problems)

    # §7.3 hosts_pattern.
    pattern = (device or {}).get("hosts_pattern")
    if pattern is not None:
        check_hosts_pattern(pattern, problems)

    # §6, §8.2: where each verb runs, and what a device verb must be.
    def field(v, name, key):
        if v.get(key) is not None:
            return v.get(key)
        dv = device_verbs.get(name)
        return dv.get(key) if isinstance(dv, dict) else None

    runs_device = []
    for v in verbs:
        name = v.get("name")
        ro = v.get("runs_on")
        if ro is not None:
            if not isinstance(ro, list) or not ro or len(set(ro)) != len(ro) or any(r not in RUNS_ON for r in ro):
                problems.append("verb %r runs_on must list keep and device, each at most once" % name)
                ro = None
        if name in device_verbs and ro == ["keep"]:
            problems.append("verb %r is in device.verbs and says runs_on: [keep]" % name)
        if name in device_verbs or (ro is not None and "device" in ro):
            runs_device.append(v)
    for name in sorted(n for n in device_verbs if n not in by_name):
        problems.append("device.verbs.%s names no verb of this plugin" % name)
    if device is not None and schema < 6:
        problems.append("a device: block needs manifest_schema 6")
    if runs_device:
        if hosts is None and pattern is None:
            problems.append("a plugin with device verbs must name hosts (or schema 6's device.hosts_pattern)")
        checked = set()
        for v in runs_device:
            name = v.get("name")
            if not requests_of(v):
                problems.append("verb %r runs on a device, so it must be declarative (http: or steps:)" % name)
            if not str(field(v, name, "label") or "").strip():
                problems.append("verb %r runs on a device and has no label" % name)
            targets = [v]
            cw = field(v, name, "confirm_with")
            if cw:
                if cw not in by_name:
                    problems.append("verb %r confirm_with names no verb %r" % (name, cw))
                else:
                    targets.append(by_name[cw])
                    for arg, spec in sorted((by_name[cw].get("args") or {}).items()):
                        if isinstance(spec, dict) and spec.get("type") == "file":
                            problems.append("verb %r arg %r is type: file, which a confirm_with verb "
                                            "can't take on a device" % (cw, arg))
            for t in targets:
                if t.get("name") in checked:
                    continue
                checked.add(t.get("name"))
                for what, req in requests_of(t):
                    check_device_url("verb %r %s" % (t.get("name"), what), req.get("url"), problems,
                                     t.get("args"), schema, manifest.get("upload_hosts") or [])
        for what, req in session_requests(manifest.get("session")):
            url = req.get("url")
            if not isinstance(url, str) or not url.lower().startswith("https://"):
                problems.append("%s: url must start with https:// (a device signs in with it)" % what)

    # §8.4 the contract schema.
    if schema >= CONTRACT_SCHEMA:
        if hosts is None:
            problems.append("hosts is required in the contract schema: a list of host names, or owner")
        if pattern is not None:
            problems.append("device.hosts_pattern is not part of the contract schema; name the plugin's hosts")
        for name, dv in sorted(device_verbs.items()):
            for key in ("label", "confirm_with", "returns"):
                if isinstance(dv, dict) and dv.get(key) is not None:
                    problems.append("device.verbs.%s.%s is not part of the contract schema; it goes on the verb" % (name, key))
        for v in verbs:
            name = v.get("name")
            if not str(v.get("label") or "").strip():
                problems.append("verb %r has no label; the contract schema needs it on every verb" % name)
            args = v.get("args") or {}
            for arg, spec in sorted(args.items() if isinstance(args, dict) else []):
                t = spec.get("type") if isinstance(spec, dict) else None
                t = "" if t is None else str(t)
                known = KNOWN_ARG_TYPES + (SCHEMA8_ARG_TYPES if schema >= 8 else ())
                if t not in known and t.lower() not in FORBIDDEN_ARG_TYPES:
                    problems.append("verb %r arg %r: type %r is not a type the contract knows" % (name, arg, t))
                if arg == "summary" and t != "summary":
                    problems.append("verb %r arg 'summary' must be type: summary" % name)

    # §5 returns; §8.2 the same field in two places.
    no_returns = []
    for v in verbs:
        name = v.get("name")
        if schema >= CONTRACT_SCHEMA:
            if v.get("returns") is None:
                problems.append("verb %r has no returns; the contract schema needs it on every verb" % name)
        elif field(v, name, "returns") is None:
            no_returns.append(name)
        dv = device_verbs.get(name)
        if isinstance(dv, dict):
            for key in ("label", "confirm_with", "returns"):
                if v.get(key) is not None and dv.get(key) is not None and v.get(key) != dv.get(key):
                    warnings.append("verb %r gives %s at the verb and in device.verbs, differently; "
                                    "the verb's wins" % (name, key))
    if no_returns:
        warnings.append("verbs without returns (the Keep hands an agent their whole answer): %s"
                        % ", ".join(str(n) for n in no_returns))
    return problems, warnings
