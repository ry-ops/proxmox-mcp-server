"""Compare Proxmox VE's published API with the copy in this repository.

    uv run python scripts/pve_api/check.py --out pve-api-out

Proxmox publishes the schema its API viewer shows as a JavaScript file, and the release those
docs describe on the docs' front page. This reads both, reduces the schema to the parts a caller
depends on (endpoints, parameters, return types, permissions; no descriptions) and compares it
with scripts/pve_api/pve-api.json. A change is any difference there, or a new release (9.3 to
9.4). A new patch release or reworded documentation alone is not one.

On a change it writes to --out the new copy (pve-api.json), a report that puts breaking changes
first and names the tools that call each endpoint (report.md), and the pull request's title and
digest (result.json). .github/workflows/pve-api.yml runs it every day and publish.py opens the
pull request.

The download is untrusted: the JavaScript is never run, only the JSON in it is parsed, and what
the report quotes from it is escaped. A download that isn't a complete schema is an error, never
a report that everything was removed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[2]
SNAPSHOT = pathlib.Path(__file__).with_name("pve-api.json")
DOCS_URL = "https://pve.proxmox.com/pve-docs/index.html"
SCHEMA_URL = "https://pve.proxmox.com/pve-docs/api-viewer/apidoc.js"
FORMAT = 1

MAX_BYTES = 40 * 1024 * 1024
ATTEMPTS = 3
# Proxmox VE 9 has over 600 endpoints. Far fewer means the download isn't the whole schema.
MIN_ENDPOINTS = 400
# Endpoints that have been in every release. A schema without them isn't Proxmox VE's.
LANDMARKS = (
    "GET /version",
    "GET /nodes",
    "GET /cluster/resources",
    "GET /nodes/{node}/qemu/{vmid}/config",
    "POST /nodes/{node}/lxc",
)
# Losing more of the known endpoints than this at once needs --accept-large-change.
MAX_LOSS = 0.15

METHODS = ("GET", "POST", "PUT", "DELETE")
_PATH = re.compile(r"/|(?:/[A-Za-z0-9_.{}-]+)+")

# GitHub refuses a pull request body over 65536 characters.
MAX_REPORT = 60_000

Schema = dict[str, Any]


class CheckError(Exception):
    """The published API could not be read, so there is nothing safe to compare."""


# --- download ---


class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://pve.proxmox.com/"):
            raise CheckError(f"{req.full_url} redirects to another site; not following it")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url: str) -> str:
    """The body of a published page, or a CheckError. Retries what a moment can fix."""
    opener = urllib.request.build_opener(_SameHost)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pve-api-check)"})
    problem = ""
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(5 * attempt)
        try:
            with opener.open(request, timeout=60) as response:
                body: bytes = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise CheckError(f"{url} is larger than {MAX_BYTES >> 20} MB")
            return body.decode("utf-8")
        except urllib.error.HTTPError as e:
            problem = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                break
        except (OSError, UnicodeDecodeError) as e:
            problem = type(e).__name__
    raise CheckError(f"Couldn't download {url}: {problem}")


# --- reading what Proxmox publishes ---


def docs_version(page: str) -> str:
    """The Proxmox VE version the docs' front page says it describes, e.g. 9.3.1."""
    for pattern in (
        r'id="revnumber"[^>]*>\s*version\s+(\d+(?:\.\d+)+)',
        r"^\s*Version\s+(\d+(?:\.\d+)+)\s*<br",
    ):
        if m := re.search(pattern, page, re.M):
            return m[1]
    raise CheckError(f"No version on {DOCS_URL}: the page isn't laid out as it was")


def release_of(version: str) -> str:
    """9.3 for 9.3.1: the part that changes with a Proxmox VE release."""
    return ".".join(version.split(".")[:2])


def parse_apidoc(text: str) -> dict[str, Schema]:
    """Every endpoint in apidoc.js, as {"GET /version": the schema Proxmox gives it}."""
    start = re.search(r"\b(?:apiSchema|pveapi)\s*=\s*(?=\[)", text)
    if not start:
        raise CheckError(f"No API schema in {SCHEMA_URL}: the file isn't laid out as it was")
    try:
        tree, _ = json.JSONDecoder().raw_decode(text, start.end())
    except (ValueError, RecursionError) as e:
        raise CheckError(f"The API schema in {SCHEMA_URL} isn't complete JSON") from e
    found: dict[str, Schema] = {}

    def walk(nodes: Any) -> None:
        if not isinstance(nodes, list):
            raise CheckError("The API schema isn't a tree of endpoints")
        for node in nodes:
            path = node.get("path") if isinstance(node, dict) else None
            if not isinstance(path, str) or not _PATH.fullmatch(path):
                raise CheckError("The API schema has an entry without a usable path")
            for method, info in (node.get("info") or {}).items():
                key = f"{method} {path}"
                if method not in METHODS or not isinstance(info, dict) or key in found:
                    raise CheckError(f"The API schema has an entry this can't read, under {path}")
                found[key] = info
            walk(node.get("children") or [])

    walk(tree)
    return found


# Documentation, not behaviour. These are dropped, so rewording them isn't a change.
_PROSE = {
    "description", "verbose_description", "format_description", "typetext", "title",
    "links", "renderer", "print_width",
}  # fmt: skip
_NUMBERS = {"minimum", "maximum", "minLength", "maxLength"}


def _number(value: Any) -> Any:
    """1 for 1, 1.0 and "1": Proxmox's schema has all of them."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    return int(number) if number.is_integer() else number


def _named(properties: Any) -> dict[str, Any]:
    """A map of names to schemas. Its keys are names, even when one is called `description`."""
    if not isinstance(properties, dict):
        raise CheckError("The API schema has parameters that aren't a map of names")
    return {name: normalize(spec) for name, spec in properties.items()}


def normalize(spec: Any) -> Any:
    """A JSON Schema reduced to what callers depend on, written one way.

    The published file comes from Perl hashes, so the order of enum values and whether a number is
    quoted can differ between two builds of the same API.
    """
    if not isinstance(spec, dict):
        return spec
    out: dict[str, Any] = {}
    for key, value in spec.items():
        if key in _PROSE:
            continue
        if key in ("properties", "patternProperties") or (
            key == "format" and isinstance(value, dict)
        ):
            out[key] = _named(value)
        elif key in ("items", "additionalProperties") and isinstance(value, dict):
            out[key] = normalize(value)
        elif key in ("oneOf", "anyOf", "allOf") and isinstance(value, list):
            out[key] = [normalize(v) for v in value]
        elif key in ("optional", "additionalProperties"):
            if value not in (0, "0", False, None, ""):  # false is what leaving it out means here
                out[key] = True
        elif key in _NUMBERS:
            out[key] = _number(value)
        elif key == "default":
            out[key] = value if isinstance(value, (dict, list)) else _plain(value)
        elif isinstance(value, list) and all(isinstance(v, (str, int, float)) for v in value):
            out[key] = sorted({_plain(v) for v in value})
        else:
            out[key] = value
    return out


def _plain(value: Any) -> str:
    if isinstance(value, bool):
        return str(int(value))
    return "" if value is None else str(value)


def endpoint(info: Schema) -> Schema:
    """One endpoint, reduced to its parameters, return type and who may call it."""
    parameters = normalize(info.get("parameters") or {})
    returns = normalize(info.get("returns") or {"type": "null"})
    if not isinstance(parameters, dict) or not isinstance(returns, dict):
        raise CheckError("The API schema has parameters or a return type this can't read")
    out: Schema = {
        "parameters": parameters.get("properties", {}),
        "returns": returns,
    }
    if parameters.get("additionalProperties"):
        out["additionalProperties"] = parameters["additionalProperties"]
    if isinstance(info.get("permissions"), dict):
        out["permissions"] = {k: v for k, v in info["permissions"].items() if k != "description"}
    if info.get("allowtoken") in (0, "0", False):
        out["allowtoken"] = False
    return out


def snapshot(apidoc: str, docs_page: str) -> Schema:
    """The published API in the form this repository keeps. Raises when it isn't all there."""
    raw = parse_apidoc(apidoc)
    missing = [e for e in LANDMARKS if e not in raw]
    if len(raw) < MIN_ENDPOINTS or missing:
        lacks = f" and lacks {', '.join(missing)}" if missing else ""
        raise CheckError(f"The published schema has only {len(raw)} endpoints{lacks}")
    return {
        "format": FORMAT,
        "source": SCHEMA_URL,
        "version": docs_version(docs_page),
        "endpoints": {key: endpoint(info) for key, info in raw.items()},
    }


def check_plausible(old: Schema, new: Schema) -> None:
    """Refuse a new copy that can't be a real next release of the old one."""
    if old.get("format") != FORMAT:
        raise CheckError(f"{SNAPSHOT.name} has format {old.get('format')!r}, not {FORMAT}")
    lost = [e for e in old["endpoints"] if e not in new["endpoints"]]
    if len(lost) > MAX_LOSS * len(old["endpoints"]):
        raise CheckError(
            f"The published schema lacks {len(lost)} of the {len(old['endpoints'])} known endpoints. "
            "If Proxmox really removed them, run the workflow by hand with accept_large_change"
        )
    before, after = (tuple(map(int, s["version"].split("."))) for s in (old, new))
    if after < before:
        raise CheckError(
            f"The published docs went back from {old['version']} to {new['version']}. "
            "If that's right, run the workflow by hand with accept_large_change"
        )


def dump(value: Any, depth: int = 4, indent: int = 0) -> str:
    """JSON with one line per parameter, so a git diff shows which ones changed."""
    if depth == 0 or not isinstance(value, dict) or not value:
        return json.dumps(value, sort_keys=True, ensure_ascii=True)
    pad = " " * (indent + 1)
    rows = [f"{pad}{json.dumps(k)}: {dump(value[k], depth - 1, indent + 1)}" for k in sorted(value)]
    return "{\n" + ",\n".join(rows) + "\n" + " " * indent + "}"


def digest(snap: Schema) -> str:
    """Identifies an API: the same for two patch releases whose API is the same."""
    what = [release_of(snap["version"]), snap["endpoints"]]
    return hashlib.sha256(json.dumps(what, sort_keys=True).encode()).hexdigest()


# --- comparing ---

BREAKING, CHANGED, ADDED = "breaking", "changed", "added"


@dataclass(frozen=True)
class Change:
    kind: str
    endpoint: str
    text: str
    parameter: str | None = None


def code(value: Any) -> str:
    """Text from the schema as inline code that can't end early, span lines or notify anyone."""
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    text = "".join(c if c.isprintable() else " " for c in text).replace("`", "'").strip()
    return f"`{text[:117] + '...' if len(text) > 120 else text or ' '}`"


def _spec_changes(old: Schema, new: Schema, label: str, result: bool) -> list[tuple[str, str]]:
    """What changed between two versions of one parameter (or, with result, one return value)."""
    # A caller has to match a parameter's rules; a result's rules only describe it.
    strict = CHANGED if result else BREAKING
    out: list[tuple[str, str]] = []
    for key in sorted({*old, *new}):
        a, b = old.get(key), new.get(key)
        if a == b:
            continue
        if key in ("properties", "patternProperties") or (
            key == "format" and isinstance(a, dict) and isinstance(b, dict)
        ):
            out += _named_changes(a or {}, b or {}, label, result)
        elif key == "items" and isinstance(a, dict) and isinstance(b, dict):
            out += _spec_changes(a, b, f"{label}[]", result)
        elif key == "optional":
            if b:
                out.append((CHANGED, f"{code(label)} is now optional"))
            else:
                out.append((strict, f"{code(label)} is now required"))
        elif key == "enum":
            gone = [v for v in a or [] if v not in (b or [])] if b is not None else []
            more = [v for v in b or [] if v not in (a or [])] if a is not None else []
            if a is None:
                allowed = ", ".join(map(code, b or []))
                out.append((strict, f"{code(label)} now only takes {allowed}"))
            elif b is None:
                out.append((CHANGED, f"{code(label)} no longer has a fixed list of values"))
            if gone:
                out.append((strict, f"{code(label)} no longer has {', '.join(map(code, gone))}"))
            if more:
                out.append((ADDED, f"{code(label)} also has {', '.join(map(code, more))}"))
        elif key == "type":
            kind = CHANGED if a == "null" else BREAKING
            out.append((kind, f"{code(label)} changed type from {code(a)} to {code(b)}"))
        else:
            was = "none" if a is None else code(a)
            now = "none" if b is None else code(b)
            out.append((CHANGED, f"{code(label)}: {key if key.isidentifier() else code(key)} {was} → {now}"))
    return out


def _named_changes(old: Schema, new: Schema, label: str, result: bool) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for name in sorted({*old, *new}):
        full = f"{label}.{name}" if label else name
        if name not in new:
            out.append((CHANGED if result else BREAKING, f"{code(full)} removed"))
        elif name not in old:
            required = not result and isinstance(new[name], dict) and not new[name].get("optional")
            out.append(
                (BREAKING, f"{code(full)} added, and required")
                if required
                else (ADDED, f"{code(full)} added")
            )
        elif old[name] != new[name]:
            a, b = ({"value": s} if not isinstance(s, dict) else s for s in (old[name], new[name]))
            out += _spec_changes(a, b, full, result)
    return out


def compare(old: Schema, new: Schema) -> list[Change]:
    """Every difference between two copies' endpoints.

    Breaking follows Proxmox's own list (an endpoint or parameter removed, a return type other
    than null changed: https://pve.proxmox.com/wiki/Proxmox_VE_API) plus what makes a call that
    worked before fail: a parameter that became required, changed type or lost a value, and an
    endpoint that stopped accepting API tokens.
    """
    before, after = old["endpoints"], new["endpoints"]
    changes: list[Change] = []
    for key in sorted({*before, *after}, key=lambda e: (e.split(" ")[1], e)):
        if key not in after:
            changes.append(Change(BREAKING, key, "endpoint removed"))
            continue
        if key not in before:
            changes.append(Change(ADDED, key, "new endpoint"))
            continue
        a, b = before[key], after[key]
        for name in sorted({*a["parameters"], *b["parameters"]}):
            pick = [{name: s["parameters"][name]} if name in s["parameters"] else {} for s in (a, b)]
            changes += [
                Change(kind, key, f"parameter {text}", name)
                for kind, text in _named_changes(pick[0], pick[1], "", result=False)
            ]
        changes += [
            Change(kind, key, text)
            for kind, text in _spec_changes(a["returns"], b["returns"], "result", result=True)
        ]
        if a.get("allowtoken") != b.get("allowtoken"):
            refused = b.get("allowtoken") is False
            text = "no longer accepts API tokens" if refused else "now accepts API tokens"
            changes.append(Change(BREAKING if refused else CHANGED, key, text))
        for field in ("permissions", "additionalProperties"):
            if a.get(field) != b.get(field):
                was, now = (code(s[field]) if field in s else "none" for s in (a, b))
                changes.append(Change(CHANGED, key, f"{field} {was} → {now}"))
    return changes


# --- the report ---


@dataclass
class Usage:
    """Which tools call which endpoints (see tool_calls.py)."""

    by_endpoint: dict[str, list[str]]
    inputs: dict[str, set[str]]
    unlisted: list[tuple[str, str]]  # (tool, call) the schema has no endpoint for

    @classmethod
    def of(cls, *snaps: Schema) -> Usage:
        import tool_calls

        by_endpoint: dict[str, set[str]] = {}
        unlisted: list[tuple[str, str]] = []
        for tool, calls in tool_calls.calls().items():
            for call in sorted(calls):
                for snap in snaps:
                    hits = tool_calls.match(call, snap["endpoints"])
                    for hit in hits:
                        by_endpoint.setdefault(hit, set()).add(tool)
                if not hits:  # in the newest copy
                    unlisted.append((tool, " ".join(call)))
        return cls({e: sorted(t) for e, t in by_endpoint.items()}, tool_calls.inputs(), unlisted)

    def tools_with(self, tools: list[str], parameter: str) -> list[str]:
        """The tools that offer a parameter as an input (net0 is the schema's net[n])."""
        name = re.compile(re.escape(parameter).replace(r"\[n\]", r"\d+"))
        return [t for t in tools if any(name.fullmatch(i) for i in self.inputs.get(t, ()))]


def _tools(names: list[str]) -> str:
    shown = ", ".join(f"`{n}`" for n in names[:10])
    return f"{shown} and {len(names) - 10} more" if len(names) > 10 else shown


def _section(title: str, changes: list[Change], usage: Usage) -> list[str]:
    if not changes:
        return []
    grouped: dict[str, list[Change]] = {}
    for change in changes:
        grouped.setdefault(change.endpoint, []).append(change)
    lines = ["", f"### {title}", ""]
    for key, group in grouped.items():
        tools = usage.by_endpoint.get(key, [])
        used = f" (called by {_tools(tools)})" if tools else ""
        if len(group) == 1 and group[0].parameter is None:
            lines.append(f"- {code(key)}: {group[0].text}{used}")
            continue
        lines.append(f"- {code(key)}{used}")
        for change in group:
            takes = usage.tools_with(tools, change.parameter) if change.parameter else []
            lines.append(f"  - {change.text}" + (f"; an input of {_tools(takes)}" if takes else ""))
    return lines


def report(old: Schema | None, new: Schema, changes: list[Change], usage: Usage) -> str:
    """The pull request's description."""
    count = len(new["endpoints"])
    if old is None:
        lines = [
            f"This is the first copy of the published Proxmox VE API: {count} endpoints, from the "
            f"{new['version']} docs. Once it's merged, later checks compare with it and open a "
            "pull request when the API changes.",
        ]
    else:
        lines = [
            f"Proxmox's published API changed: docs {old['version']} → {new['version']}, "
            f"{len(old['endpoints'])} → {count} endpoints. Merging this accepts the new API as the "
            "one to compare with; it changes no tool.",
        ]
        if old["version"].split(".")[0] != new["version"].split(".")[0]:
            lines += ["", "This is a new major release, where Proxmox allows breaking changes."]
        used = [c for c in changes if usage.by_endpoint.get(c.endpoint)]
        unused = [c for c in changes if not usage.by_endpoint.get(c.endpoint)]
        for title, kind, group in (
            ("Breaking, and called by this server", BREAKING, used),
            ("Breaking, not called by any tool", BREAKING, unused),
            ("Changed", CHANGED, changes),
            ("Added", ADDED, changes),
        ):
            lines += _section(title, [c for c in group if c.kind == kind], usage)
        if not changes:
            lines += ["", "No endpoint, parameter, return type or permission changed."]
    if usage.unlisted:
        lines += [
            "",
            "<details><summary>Calls the published API doesn't list "
            f"({len(usage.unlisted)})</summary>",
            "",
            *(f"- `{tool}`: {code(call)}" for tool, call in usage.unlisted),
            "",
            "</details>",
        ]
    return "\n".join(lines) + "\n"


def title(old: Schema | None, new: Schema, changes: list[Change]) -> str:
    if old is None:
        return f"Proxmox VE API: first copy, from the {new['version']} docs"
    was, now = release_of(old["version"]), release_of(new["version"])
    what = f"Proxmox VE API {was} → {now}" if was != now else f"Proxmox VE {now} API changed"
    breaking = sum(c.kind == BREAKING for c in changes)
    count = f"{len(changes)} change{'' if len(changes) == 1 else 's'}"
    return f"{what}: {count}" + (f", {breaking} breaking" if breaking else "")


def shorten(text: str, limit: int, rest: str) -> str:
    """Cut at a line, and say where the rest is."""
    if len(text) <= limit:
        return text
    return text[: text.rindex("\n", 0, limit)] + f"\n\n**The report is too long to show here.** {rest}\n"


# --- the command ---


def run(args: argparse.Namespace) -> bool:
    """Check once. True when the API changed (or there is no copy yet)."""
    apidoc = args.apidoc.read_text("utf-8") if args.apidoc else fetch(SCHEMA_URL)
    page = args.docs.read_text("utf-8") if args.docs else fetch(DOCS_URL)
    new = snapshot(apidoc, page)
    print(f"Published: Proxmox VE {new['version']}, {len(new['endpoints'])} endpoints")
    old = json.loads(args.snapshot.read_text("utf-8")) if args.snapshot.exists() else None
    changes: list[Change] = []
    if old is not None:
        if not args.accept_large_change:
            check_plausible(old, new)
        if digest(old) == digest(new):
            print(f"No change since the copy from {old['version']}")
            _append("GITHUB_STEP_SUMMARY", f"No API change since {old['version']}.\n")
            return False
        changes = compare(old, new)
    usage = Usage.of(*([old, new] if old else [new]))
    text = report(old, new, changes, usage)
    print(f"{len(usage.unlisted)} calls the tools make aren't in the published API")
    for tool, call in usage.unlisted:
        print(f"  {tool}: {call}")
    result = {"title": title(old, new, changes), "digest": digest(new)}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "pve-api.json").write_text(dump(new) + "\n", "utf-8")
    (args.out / "report.md").write_text(
        shorten(text, MAX_REPORT, "The workflow run linked below has all of it."), "utf-8"
    )
    (args.out / "result.json").write_text(json.dumps(result), "utf-8")
    _append("GITHUB_STEP_SUMMARY", shorten(text, 900_000, "The new copy is in the artifact."))
    print(result["title"])
    return True


def _append(variable: str, text: str) -> None:
    if path := os.environ.get(variable):
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the published Proxmox VE API for changes.")
    parser.add_argument("--out", type=pathlib.Path, required=True, help="where to write a change")
    parser.add_argument("--snapshot", type=pathlib.Path, default=SNAPSHOT)
    parser.add_argument("--apidoc", type=pathlib.Path, help="read this apidoc.js, don't download")
    parser.add_argument("--docs", type=pathlib.Path, help="read this docs page, don't download")
    parser.add_argument("--accept-large-change", action="store_true")
    args = parser.parse_args(argv)
    try:
        changed = run(args)
    except CheckError as e:
        print(f"::error title=Proxmox VE API check::{e}")
        return 1
    _append("GITHUB_OUTPUT", f"changed={'true' if changed else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    sys.exit(main())
