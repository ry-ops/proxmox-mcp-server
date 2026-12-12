"""Build the GitHub Pages site: python3 site/build.py [OUTDIR] (default: _site).

Two pages and the files search and answer engines read:

- index.html: the landing page. Its words come from README.md (summary, trust controls, switches,
  checklist, prompts, resources, deploy and Datacenter Manager sections, quick start, FAQ) and its
  numbers from the tool registry, so the site can't drift from the repository.
- tools/index.html: every tool, searchable, generated from the registry like docs/TOOLS.md.
- JSON-LD (one @graph per page), llms.txt, llms-full.txt, tools.json, sitemap.xml, robots.txt,
  404.html, the ry-ops mark as favicon and the social card (site/og.png).

python3 site/build.py --og redraws site/og.png from site/art.py (needs rsvg-convert) and stamps
site/og.json with the counts on it; tests/test_site.py fails when the stamp is out of date.
The .github/workflows/pages.yml workflow runs the build and deploys the result.
site/PLAYBOOK.md says how the site is put together and what each new ry-ops site must match.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
os.environ.setdefault("PROXMOX_DOTENV", "0")
for _p in (ROOT, ROOT / "scripts", ROOT / "docs" / "gen", HERE):
    sys.path.insert(0, str(_p))

import art  # noqa: E402
import counts as C  # noqa: E402
import gen_tool_reference as G  # noqa: E402

from proxmox_mcp import gates, registry  # noqa: E402

SITE = "https://ry-ops.github.io/proxmox-mcp-server/"
REPO = "https://github.com/ry-ops/proxmox-mcp-server"
BLOB = REPO + "/blob/main/"
NAME = "proxmox-mcp-server"
BRAND = "ry-ops"
BRAND_URL = "https://ry-ops.dev"
TITLE = "proxmox-mcp-server: let Claude manage Proxmox VE, within limits you set"
QEMU_ONLY = C._n(["qemu"], read_only=False)
SLUG = "ry-ops/proxmox-mcp-server"
STAR = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z"/></svg>'
)

# README anchors that have a home on this page; any other #anchor links to the README.
ANCHORS = {
    "talk": "talk", "read-only": "trust", "dry-run": "trust", "untrusted": "trust", "pin": "trust",
    "audit": "trust", "gates": "switches", "deny": "switches", "checklist": "checklist", "tools": "tools",
    "deploy": "deploy", "pdm": "pdm", "prompts": "prompts", "quick-start": "quick-start", "faq": "faq",
    "how": "how",
}  # fmt: skip


def version() -> str:
    m = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M)
    assert m, "no version in pyproject.toml"
    return m.group(1)


# --- README sections ---------------------------------------------------------------------------


def section(readme: str, heading: str) -> str:
    """The body of the ## section whose heading contains heading, up to the next ## heading."""
    m = re.search(rf"^## [^\n]*{re.escape(heading)}[^\n]*\n(.*?)(?=^## |\Z)", readme, re.M | re.S)
    assert m, f"README has no section {heading!r}"
    return m.group(1)


def subsection(readme: str, heading: str) -> str:
    """The body of the ### section whose heading contains heading, up to the next ## or ###."""
    m = re.search(
        rf"^### [^\n]*{re.escape(heading)}[^\n]*\n(.*?)(?=^###? |\Z)", readme, re.M | re.S
    )
    assert m, f"README has no subsection {heading!r}"
    return m.group(1)


def summary(readme: str) -> str:
    """The README's opening sentence: the bold part of the first centred paragraph."""
    m = re.search(r'<p align="center"><b>(proxmox-mcp-server is .*?)</b>', readme, re.S)
    assert m, "README lost its opening sentence"
    return re.sub(r"\s+", " ", m.group(1)).strip()


def faq(readme: str) -> list[tuple[str, str]]:
    body = section(readme, "FAQ")
    items = re.findall(r"^### (.+?)\n(.*?)(?=^### |\Z)", body, re.M | re.S)
    out = [(q.strip(), _strip_anchors(a).strip()) for q, a in items]
    assert out, "README FAQ is empty"
    return out


def table(md: str) -> list[list[str]]:
    """The rows of the first Markdown table in md, header row first, separator dropped."""
    rows: list[list[str]] = []
    for line in md.splitlines():
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if not all(re.fullmatch(r":?-+:?", c) for c in cells):
            rows.append(cells)
    assert len(rows) > 1, "no table found"
    return rows


def checklist(readme: str) -> list[tuple[str, str]]:
    rows = table(section(readme, "What to look for"))[1:]
    return [(q, a.replace("✅", "").strip()) for q, a in rows]


def bullets(md: str) -> list[tuple[str, str]]:
    """Top-level '- **Title.** text' or '- **Title:** text' bullets, as (title, text)."""
    out = []
    for line in md.splitlines():
        m = re.match(r"- (?:<a id=[^>]*></a>)?\*\*(.+?)[.:]\*\*\s*(.+)$", line)
        if m:
            out.append((m.group(1), m.group(2)))
    assert out, "no bullets found"
    return out


def asks(readme: str) -> list[str]:
    """The example questions under 'Talk to your cluster'."""
    out = re.findall(r'^> \*"(.+?)"\*$', section(readme, "Talk to your cluster"), re.M)
    assert out, "README lost its example questions"
    return out


def readme_alt(readme: str, name: str) -> str:
    m = re.search(rf'<img src="docs/{re.escape(name)}\.svg" width="100%" alt="([^"]*)">', readme)
    assert m, f"README has no image docs/{name}.svg"
    return html.unescape(m.group(1))


# --- Markdown: the parts the README uses ---------------------------------------------------------

ITALIC = r"(?<![*\w])\*(?![\s*])(.+?)(?<![\s*])\*(?![*\w])"


def _strip_anchors(md: str) -> str:
    return re.sub(r"<a id=[^>]*></a>", "", md)


def _link(url: str, depth: int = 0) -> str:
    if url.startswith(("http://", "https://")):
        return url
    if url.startswith("#"):
        home = ANCHORS.get(url[1:])
        return "../" * depth + "#" + home if home else REPO + url
    return BLOB + url


def inline(md: str, depth: int = 0) -> str:
    """Inline Markdown to HTML: code spans, bold, italics and links. Everything else is escaped."""
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash, _strip_anchors(md))
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(ITALIC, r"<em>\1</em>", s)
    s = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: (
            f'<a href="{html.escape(_link(html.unescape(m.group(2)), depth))}">{m.group(1)}</a>'
        ),
        s,
    )
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)


def plain(md: str) -> str:
    """Markdown to plain text, for JSON-LD, llms.txt and meta tags."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", _strip_anchors(md))
    s = s.replace("**", "").replace("`", "")
    s = re.sub(ITALIC, r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def blocks(md: str) -> str:
    """Block Markdown to HTML: paragraphs, fenced code, GitHub alerts and <details> blocks."""
    lines, out, i = md.strip("\n").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            lang, j = line[3:].strip(), i + 1
            while not lines[j].startswith("```"):
                j += 1
            code = html.escape("\n".join(lines[i + 1 : j]))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{code}</code></pre>")
            i = j + 1
        elif line.startswith("<details"):
            j = i + 1
            while not lines[j].startswith("</details>"):
                j += 1
            inner = "\n".join(lines[i + 1 : j])
            m = re.match(r"\s*<summary>(?:<b>)?(.+?)(?:</b>)?</summary>\n?", inner)
            assert m, "details block without a summary"
            opened = " open" if " open" in line else ""
            out.append(
                f'<details class="opt"{opened}><summary>{inline(m.group(1))}</summary>'
                f"<div>{blocks(inner[m.end() :])}</div></details>"
            )
            i = j + 1
        elif line.startswith("> [!"):
            j = i + 1
            while j < len(lines) and lines[j].startswith(">"):
                j += 1
            text = " ".join(x[1:].strip() for x in lines[i + 1 : j])
            out.append(f'<div class="warn" role="note"><p>{inline(text)}</p></div>')
            i = j
        else:
            j = i
            while (
                j < len(lines)
                and lines[j].strip()
                and not lines[j].startswith(("```", "<details", "> [!"))
            ):
                j += 1
            out.append(f"<p>{inline(' '.join(lines[i:j]))}</p>")
            i = j
    return "\n".join(out)


def quick_start(readme: str) -> tuple[str, list[tuple[str, str, str]], str]:
    """The quick start as (intro html, [(step title, step html, step plain text)], outro html)."""
    body = _strip_anchors(section(readme, "Quick start"))
    parts = re.split(r"^\*\*(\d)\. (.+?)\*\*[ \t]*", body, flags=re.M)
    intro, raw = parts[0], []
    for k in range(1, len(parts), 3):
        raw.append((parts[k + 1].rstrip("."), parts[k + 2]))
    assert len(raw) >= 3, "README quick start lost its numbered steps"
    # The last step is one paragraph; what follows it (the TLS note) is the outro.
    last_title, last = raw[-1]
    last_head, _, outro = last.strip().partition("\n\n")
    raw[-1] = (last_title, last_head)
    # "**2. Run the server** with one of these:" reads on from its title; keep the two together.
    raw = [(t, f"{t} {b.strip()}" if re.match(r"[a-z(]", b.strip()) else b) for t, b in raw]
    steps = [(t, blocks(b), plain(b.strip().split("\n\n")[0]) or t) for t, b in raw]
    return blocks(intro), steps, blocks(outro)


# --- Data from the registry ----------------------------------------------------------------------

DESCRIPTIONS = {
    t["name"]: t["description"]
    for m in [*registry.TOOLSETS.values(), *registry.CORE]
    for t in m.TOOLS
}
DESCRIPTIONS["dry_run"] = registry.DRY_RUN_TOOL["description"]


def short(name: str) -> str:
    return G._summary(DESCRIPTIONS[name]).replace("\\|", "|")


def tools() -> list[dict]:
    names = registry.all_tool_names()
    switched = {var: gates.tools_for(var, names) for var in gates.GATES}
    out = []
    for ts, mod in [*registry.TOOLSETS.items(), ("core", registry.CORE[0])]:
        rows = [(d["name"], d) for d in mod.TOOLS]
        if ts == "core":
            rows.append(("dry_run", registry.DRY_RUN_TOOL))
        for name, d in rows:
            out.append(
                {
                    "name": name,
                    "toolset": ts,
                    "area": G.TITLES.get(ts, "Every toolset"),
                    "kind": G._kind(name),
                    "read_only": registry.is_read_only(name),
                    "destructive": registry.is_destructive(name),
                    "off_with": [v for v in gates.GATES if name in switched[v]],
                    "required": list(d["inputSchema"].get("required", [])),
                    "summary": short(name),
                }
            )
    return out


def kind(name: str) -> str:
    """Read-only / write / destructive label, from the same registry the client sees."""
    if registry.is_read_only(name):
        return '<span class="k read">read-only</span>'
    if registry.is_destructive(name):
        return '<span class="k destructive">destructive</span>'
    return '<span class="k write">write</span>'


def call(name: str) -> str:
    return f'<span class="call"><code>{name}</code>{kind(name)}</span>'


# --- Shared page parts --------------------------------------------------------------------------

CSS = (HERE / "style.css").read_text()
FONT = "fonts/schibsted-grotesk-latin-wght-normal.woff2"
ORG_ID = SITE + "#ry-ops"
ORG = {
    "@type": "Organization", "@id": ORG_ID, "name": BRAND, "url": BRAND_URL,
    "logo": {"@type": "ImageObject", "url": SITE + "ry-ops.png", "width": 512, "height": 512},
    "sameAs": ["https://github.com/ry-ops"],
}  # fmt: skip


def ld_script(graph: list[dict]) -> str:
    blob = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    # "</" can't appear inside a script element; JSON allows "<\/" for it.
    return '<script type="application/ld+json">' + blob.replace("</", "<\\/") + "</script>"


def head(
    *, title: str, desc: str, url: str, depth: int, graph: list[dict], og_alt: str, robots: str = ""
) -> str:
    up = "../" * depth
    css = CSS.replace("url(fonts/", f"url({up}fonts/")
    robots = robots or "index, follow, max-image-preview:large, max-snippet:-1"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="author" content="{BRAND}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f2f0e9">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#181715">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME} by {BRAND}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(og_alt)}">
<meta property="og:logo" content="{SITE}ry-ops.png">
<meta property="article:author" content="{BRAND_URL}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{html.escape(desc)}">
<meta name="twitter:image" content="{SITE}og.png">
<meta name="twitter:image:alt" content="{html.escape(og_alt)}">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}ry-ops.png">
<link rel="author" href="{BRAND_URL}">
<link rel="alternate" type="text/plain" title="llms.txt" href="{up}llms.txt">
<link rel="alternate" type="application/json" title="Every tool, as JSON" href="{up}tools.json">
<link rel="preload" href="{up}{FONT}" as="font" type="font/woff2" crossorigin>
<script>try{{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t;if(localStorage.getItem("motion")==="off")document.documentElement.classList.add("still")}}catch(e){{}}document.documentElement.classList.add("js")</script>
{ld_script(graph)}
<style>{css}</style>
<script src="{up}site.js" defer></script>
</head>"""


def header(depth: int) -> str:
    links = [
        ("#talk", "Ask it", True),
        ("#how", "How it works", True),
        ("#trust", "Safety", False),
        ("tools/", "Tools", False),
        ("#quick-start", "Install", False),
        ("#faq", "FAQ", True),
    ]
    items = []
    for href, label, opt in links:
        cur = ""
        if depth:
            href, cur = ("./", ' aria-current="page"') if href == "tools/" else ("../" + href, "")
        items.append(f'<li{" class=opt" if opt else ""}><a href="{href}"{cur}>{label}</a></li>')
    home = "../" if depth else "./"
    return f"""<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
<div class="wrap">
<a class="by" href="{BRAND_URL}" title="ry-ops.dev">{art.ryops("mark", "ry-ops")}</a>
<span class="sep" aria-hidden="true">/</span>
<a class="brand" href="{home}">{NAME}</a>
<nav aria-label="Main"><ul>
{chr(10).join(items)}
</ul></nav>
<a class="star" href="{REPO}" title="Star {NAME} on GitHub">{STAR}<span class="w">Star</span><span class="n" data-stars="{SLUG}"></span></a>
<button class="toggle" type="button" aria-label="Dark theme" aria-pressed="false">{art.SUN}{art.MOON}</button>
</div>
</header>"""


def share(url: str, text: str) -> str:
    """Plain share-intent links: no third-party scripts, nothing loads until someone clicks."""
    from urllib.parse import quote

    u, t = quote(url, safe=""), quote(text, safe="")
    links = [
        ("X", f"https://x.com/intent/tweet?text={t}&url={u}"),
        ("LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={u}"),
        ("Bluesky", f"https://bsky.app/intent/compose?text={t}%20{u}"),
        ("Hacker News", f"https://news.ycombinator.com/submitlink?u={u}&t={t}"),
        ("Reddit", f"https://www.reddit.com/submit?url={u}&title={t}"),
    ]
    a = "".join(
        f'<a href="{html.escape(h)}" target="_blank" rel="noopener noreferrer">{n}<span class="sr"> (opens in a new tab)</span></a>'
        for n, h in links
    )
    return (
        f'<aside class="share" aria-label="Share this page"><span class="lbl">Share</span>{a}'
        f'<button class="copylink" type="button" data-url="{url}">Copy link</button>'
        f'<button class="native" type="button" data-url="{url}">Share…</button>'
        f'<a class="star" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></aside>'
    )


def footer(ver: str, depth: int, url: str = SITE, text: str = TITLE) -> str:
    up = "../" * depth
    docs = [
        ("Configuration", BLOB + "docs/CONFIGURATION.md"),
        ("Safety controls", BLOB + "docs/SAFETY.md"),
        ("Tool reference", BLOB + "docs/TOOLS.md"),
        ("Run it over HTTP", BLOB + "docs/HTTP.md"),
        ("Datacenter Manager", BLOB + "docs/PDM.md"),
        ("Troubleshooting", BLOB + "docs/TROUBLESHOOTING.md"),
    ]
    project = [
        ("Releases", REPO + "/releases"),
        ("Changelog", BLOB + "CHANGELOG.md"),
        ("Security policy", BLOB + "SECURITY.md"),
        ("Roadmap", BLOB + "ROADMAP.md"),
        ("Contributing", BLOB + "CONTRIBUTING.md"),
    ]
    machine = [
        ("Every tool", up + "tools/" if depth == 0 else "./"),
        ("llms.txt", up + "llms.txt"),
        ("llms-full.txt", up + "llms-full.txt"),
        ("tools.json", up + "tools.json"),
        ("sitemap.xml", up + "sitemap.xml"),
    ]

    def col(title: str, links: list[tuple[str, str]]) -> str:
        lis = "".join(f'<li><a href="{h}">{t}</a></li>' for t, h in links)
        return f"<div><h2>{title}</h2><ul>{lis}</ul></div>"

    return f"""<footer>
<div class="wrap">
{share(url, text)}
<div class="cols">
<div class="me">
<a class="by big" href="{BRAND_URL}">{art.ryops("mark")}<span>ry-ops</span></a>
<p>Hi, I'm Ryan, and ry-ops is the name I make things under. I build small tools for the computers and gadgets I use and share them openly, so anyone can see how they work. {NAME} lets an AI assistant like Claude look after the virtual machines on a Proxmox server, just by asking. You'll find more of my work at <a href="{BRAND_URL}">ry-ops.dev</a>.</p>
<p>This page rebuilds itself from {NAME}'s own instructions and code every time I make a change, so it always matches the latest version. You're looking at version {ver}. It's free for anyone to use under the MIT license.</p>
</div>
{col("Docs", docs)}
{col("Project", project)}
{col("For machines", machine)}
</div>
<p class="legal"><a href="{BRAND_URL}">ry-ops.dev</a> · <a href="{REPO}">Source on GitHub</a> · Proxmox is a registered trademark of Proxmox Server Solutions GmbH. This project is independent and not affiliated with Proxmox.</p>
</div>
</footer>
</body>
</html>
"""


# --- Landing page ----------------------------------------------------------------------------

TRUST_ICONS = {
    "Three modes": "modes",
    "Protected guests": "protected",
    "Dry run any write": "dryrun",
    "Switches and a deny list": "switches",
    "Audit log": "audit",
    "Untrusted text is marked": "untrusted",
    "TLS checked by default": "tls",
    "Verifiable builds": "builds",
}

# The four questions from the README's chat animation, with the tools that answer them.
CHAT = [
    ("Which guests use the most memory?", ["get_cluster_resources"]),
    ("Run df -h / inside VM 120.", ["vm_agent_exec", "vm_agent_exec_status"]),
    ("What failed overnight?", ["list_cluster_tasks", "get_task_log"]),
    ("Draw my lab.", ["get_cluster_topology"]),
]

PIPE = [
    ("Your MCP client", "Claude Desktop, Claude Code, or anything that speaks MCP.", False),
    ("Transport", "stdio, or streamable HTTP with one bearer token and role per client.", False),
    (
        "Tool list",
        "Toolsets, roles, switches and the deny list decide which tools exist at all.",
        True,
    ),
    ("Guards", "Every argument is checked, and protected guests are refused.", True),
    ("Dry run", "Any write can stop here, showing its request with current and new values.", True),
    (
        "API client",
        "Read-only gate and TLS check, then HTTPS to the Proxmox VE API on port 8006.",
        True,
    ),
]

OUTCOMES = [
    ("list_vms", "pass", "passes", "Clears every checkpoint. A guest's description comes back marked as untrusted data."),
    ("stop_vm 104", "stop", "refused", "VM 104 is protected, so the guards refuse it. Nothing reaches Proxmox."),
    ("delete_vm + dry_run", "hold", "held, unsent", "Stops at the dry run with the request it would have sent. Nothing is deleted."),
]  # fmt: skip

# The Kali deploy from the README's deploy animation.
DEPLOY_LINES = [
    ("p", "you › Make me a Kali VM."),
    ("d", "› deploy_kali_vm"),
    ("", "  fetch Kali's official cloud image, SHA-256 checked"),
    ("", "  repack the sparse 25 GiB disk as a 1.06 GiB qcow2"),
    ("", "  build a cloud-init seed ISO"),
    ("", "  create and boot VM 120"),
    ("", "  guest agent reports 10.0.0.77"),
    ("", "  delete the seed ISO"),
    ("ok", "✓ ready · VM 120 · 10.0.0.77"),
]


def tile_size(n: int) -> str:
    return "xl" if n >= 40 else "l" if n >= 26 else "m" if n >= 14 else "s"


def tool_map() -> str:
    tiles = []
    sets = [s for s in registry.TOOLSETS if s != "pdm"]
    for ts in sorted(sets, key=lambda s: -C.PER_SET[s]):
        n = C.PER_SET[ts]
        tiles.append(
            f'<a class="{tile_size(n)}" href="tools/#{ts}" data-set="{ts}">'
            f"<b>{n}</b><span>{html.escape(G.TITLES[ts])}</span><small>{ts}</small></a>"
        )
    tiles.append(
        f'<a class="s" href="tools/#core" data-set="core"><b>{C.CORE}</b><span>wait_for_task, dry_run</span>'
        "<small>every toolset</small></a>"
    )
    tiles.append(
        f'<a class="pdm" href="tools/#pdm"><b>+{C.PDM}</b><span>Proxmox Datacenter Manager: every cluster through one '
        "connection</span><small>pdm</small></a>"
    )
    starter = ",".join(C.STARTER_SETS)
    chips = [
        ("Everything", "", C.PVE, "default: every Proxmox VE toolset", True),
        (starter, starter + ",core", C.STARTER, f"PROXMOX_TOOLSETS={starter}", False),
        ("qemu", "qemu,core", QEMU_ONLY, "PROXMOX_TOOLSETS=qemu", False),
    ]
    buttons = "".join(
        f'<button class="chip" type="button" data-sets="{s}" data-total="{t}" data-env="{html.escape(e)}" '
        f'aria-pressed="{str(on).lower()}">{html.escape(label)}</button>'
        for label, s, t, e, on in chips
    )
    return f"""<div class="toolbar" role="group" aria-label="Preview a PROXMOX_TOOLSETS value">
<span class="lbl">Load</span>{buttons}
<p class="sum" aria-live="polite"><b>{C.PVE}</b> tools · <span class="env">default: every Proxmox VE toolset</span></p>
</div>
<nav class="map" aria-label="Tools by API area">
{chr(10).join(tiles)}
</nav>"""


def site_nodes(desc: str) -> list[dict]:
    return [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": NAME, "description": desc, "inLanguage": "en", "publisher": {"@id": ORG_ID}},
        ORG,
    ]  # fmt: skip


def landing(readme: str, ver: str) -> str:
    desc = (
        f"Open-source MCP server that lets Claude and other AI assistants manage Proxmox VE: {C.PVE} tools in "
        f"{C.AREAS} areas plus {C.PDM} for Datacenter Manager, with read-only mode, dry runs, protected guests "
        "and an audit log."
    )
    trust = bullets(section(readme, "Built to be trusted"))
    for t, _ in trust:
        assert t in TRUST_ICONS, f"no icon for trust control {t!r}"
    switches = table(subsection(readme, "Switch off one kind of action"))
    deploy = subsection(readme, "Deploy an OS by asking")
    deploy_rows = table(deploy)
    deploy_live = re.search(r"^\*\*Tested live\*\*.+$", deploy, re.M)
    assert deploy_live, "README lost its deploy live-test note"
    pdm_body = subsection(readme, "Proxmox Datacenter Manager")
    pdm_intro = re.search(r"^If you run .+$", pdm_body, re.M)
    assert pdm_intro, "README lost its Datacenter Manager intro"
    pr_body = subsection(readme, "Built-in prompts and resources")
    prompt_rows = table(pr_body)
    resource_rows = table(pr_body[pr_body.index("**MCP resources**") :])
    qs_intro, steps, qs_outro = quick_start(readme)
    checks = checklist(readme)
    faqs = faq(readme)

    # Structured data: one graph, every node with an @id so engines can join them.
    app_id, page_id = SITE + "#app", SITE + "#webpage"
    graph = [
        *site_nodes(desc),
        {
            "@type": "WebPage", "@id": page_id, "url": SITE, "name": TITLE, "description": desc, "inLanguage": "en",
            "isPartOf": {"@id": SITE + "#website"}, "about": {"@id": app_id}, "mainEntity": {"@id": app_id},
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
            "primaryImageOfPage": {"@type": "ImageObject", "url": SITE + "og.png", "width": 1200, "height": 630},
            "dateModified": date.today().isoformat(),
            "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": NAME, "item": SITE}]},
        },
        {
            "@type": "SoftwareApplication", "@id": app_id, "name": NAME, "alternateName": "Proxmox MCP Server",
            "description": summary(readme), "url": SITE,
            "applicationCategory": "DeveloperApplication", "applicationSubCategory": "Model Context Protocol server",
            "operatingSystem": "Linux, macOS, Windows", "softwareVersion": ver,
            "softwareRequirements": "Python 3.10+ or Docker; Proxmox VE 6.0+",
            "license": "https://opensource.org/licenses/MIT", "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "downloadUrl": REPO + "/releases/latest", "installUrl": SITE + "#quick-start",
            "releaseNotes": BLOB + "CHANGELOG.md",
            "softwareHelp": {"@type": "CreativeWork", "url": BLOB + "docs/CONFIGURATION.md"},
            "image": SITE + "og.png", "screenshot": SITE + "og.png", "sameAs": [REPO],
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
            "featureList": [
                f"{C.PVE} Proxmox VE tools across {C.AREAS} API areas",
                f"{C.PDM} Proxmox Datacenter Manager tools",
                *[f"{t}: {plain(d)}" for t, d in trust],
            ],
            "keywords": "Proxmox, Proxmox VE, MCP, Model Context Protocol, Claude, AI assistant, homelab, "
            "virtualization, Datacenter Manager",
        },
        {
            "@type": "SoftwareSourceCode", "@id": SITE + "#source", "name": NAME, "codeRepository": REPO,
            "programmingLanguage": {"@type": "ComputerLanguage", "name": "Python"}, "runtimePlatform": "Python 3.10+",
            "license": "https://opensource.org/licenses/MIT", "targetProduct": {"@id": app_id},
            "author": {"@id": ORG_ID}, "version": ver,
        },
        {
            "@type": "FAQPage", "@id": SITE + "#faq", "isPartOf": {"@id": page_id},
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}}
                for q, a in faqs
            ],
        },
        {
            "@type": "HowTo", "@id": SITE + "#quick-start", "name": "How to connect Claude to Proxmox VE with proxmox-mcp-server",
            "description": "Make a Proxmox API token, run the server, connect your MCP client and restart it.",
            "tool": [{"@type": "HowToTool", "name": "Python 3.10+ with uv, or Docker"}, {"@type": "HowToTool", "name": "Proxmox VE 6.0 or later"}],
            "step": [
                {"@type": "HowToStep", "position": i, "name": t, "text": p, "url": f"{SITE}#step-{i}"}
                for i, (t, _, p) in enumerate(steps, 1)
            ],
        },
    ]  # fmt: skip

    facts = [
        (C.PVE, "Proxmox VE tools"),
        (C.AREAS, "API areas"),
        (C.PDM, "Datacenter Manager tools"),
        (C.PVE_READ, "tools in read-only mode"),
        (C.PVE_SAFE, "with destructive tools hidden"),
    ]
    fact_lis = "".join(f'<li><b data-count="{n}">{n}</b><span>{w}</span></li>' for n, w in facts)
    fact_lis += f"<li><b>v{ver}</b><span>latest release, MIT</span></li>"

    chat = "".join(
        f'<li><p class="q">{html.escape(q)}</p><div class="calls">{"".join(call(n) for n in names)}</div>'
        f'<p class="a">{html.escape(short(names[0]))}</p></li>'
        for q, names in CHAT
    )
    questions = asks(readme)
    ticker = "".join(f"<li>{html.escape(a)}</li>" for a in questions)
    ticker += "".join(f'<li aria-hidden="true">{html.escape(a)}</li>' for a in questions)
    pipe = "".join(
        f"<li{' class=gate' if gate else ''}><h3>{t}</h3><p>{d}</p></li>" for t, d, gate in PIPE
    )
    outcomes = "".join(
        f'<li><code>{c}</code><span class="st {s}">{label}</span><p>{d}</p></li>'
        for c, s, label, d in OUTCOMES
    )
    cards = "".join(
        f'<li><span class="n">{i:02d}</span>{art.icon(TRUST_ICONS[t])}<h3>{html.escape(t)}</h3><p>{inline(d)}</p></li>'
        for i, (t, d) in enumerate(trust, 1)
    )
    switch_rows = "".join(
        f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td><td class="num">{inline(c)}</td></tr>'
        for a, b, c in switches[1:]
    )
    check_rows = "".join(
        f'<tr><th scope="row">{inline(q)}</th><td><span class="yes" aria-hidden="true">✓</span>{inline(a)}</td></tr>'
        for q, a in checks
    )
    deploy_trs = "".join(
        f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td></tr>' for a, b in deploy_rows[1:]
    )
    term = "".join(
        f'<li style="--i:{i}"{f" class={c}" if c else ""}>{html.escape(t)}</li>'
        for i, (c, t) in enumerate(DEPLOY_LINES)
    )
    deploy_label = readme_alt(readme, "deploy").split(" Below,")[0]
    pdm_lis = "".join(
        f"<li><h3>{html.escape(t)}</h3><p>{inline(d)}</p></li>" for t, d in bullets(pdm_body)
    )
    prompt_trs = "".join(
        f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td></tr>' for a, b in prompt_rows[1:]
    )
    res_trs = "".join(
        f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td></tr>'
        for a, b in resource_rows[1:]
    )
    step_lis = "".join(
        f'<li id="step-{i}"><div><h3>{html.escape(t)}</h3>{b}</div></li>'
        for i, (t, b, _) in enumerate(steps, 1)
    )
    faq_items = "".join(f"<div><h3>{html.escape(q)}</h3><p>{inline(a)}</p></div>" for q, a in faqs)
    og_alt = (
        f"proxmox-mcp-server by ry-ops: let Claude manage Proxmox VE, within limits you set. {C.PVE} Proxmox VE "
        f"tools, {C.PDM} Datacenter Manager tools, {C.PVE_READ} read-only tools."
    )

    return f"""{head(title=TITLE, desc=desc, url=SITE, depth=0, graph=graph, og_alt=og_alt)}
{header(0)}
<main id="main">

<section class="hero" aria-labelledby="top-h">
<div class="wrap">
<span class="run"><b>000</b> / <a href="{BRAND_URL}">ry-ops</a> / {NAME} / v{ver}</span>
<h1 id="top-h">Let Claude manage Proxmox VE, <em>within limits you set.</em></h1>
<p class="lede">{inline(summary(readme))}</p>
<ul class="cta">
<li><a class="btn on" href="#quick-start">Install it</a></li>
<li><a class="btn" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></li>
<li><a class="btn" href="tools/">Browse all {C.ALL} tools</a></li>
</ul>
<figure class="heroart">
{art.hero_wide()}
{art.hero_narrow()}
<button class="motion" type="button" aria-pressed="false">Pause motion</button>
</figure>
<ul class="facts">{fact_lis}</ul>
</div>
</section>

<section class="band" id="talk" aria-labelledby="talk-h">
<div class="wrap">
<span class="run"><b>001</b> / Talk to your cluster</span>
<div class="split">
<div>
<h2 id="talk-h">What can you ask it?</h2>
<p class="intro">Anything the Proxmox VE API can answer or do, in plain English. The assistant picks the tools, and each one is labelled read-only, write or destructive, so your client can ask you before every change.</p>
</div>
<ol class="chat" data-reveal aria-label="Four questions and the tools that answer them">{chat}</ol>
</div>
</div>
<div class="ticker"><ul aria-label="More things to ask">{ticker}</ul></div>
</section>

<section class="band alt" id="how" aria-labelledby="how-h">
<div class="wrap">
<span class="run"><b>002</b> / How a call travels</span>
<h2 id="how-h">What happens to every tool call?</h2>
<p class="intro">Every call passes the same four checkpoints inside the server before anything reaches Proxmox. Each one is enforced in code and covered by tests, so the model doesn't have to be careful for you.</p>
<div class="pipebox"><ol class="pipe">{pipe}</ol><span class="packet" aria-hidden="true"></span></div>
<ol class="outcomes" data-reveal aria-label="Three calls and how they end">{outcomes}</ol>
<p class="intro" style="margin-top:22px">Every write is also one JSON line in the audit log, with secrets written as <code>***</code>.</p>
</div>
</section>

<section class="band" id="trust" aria-labelledby="trust-h">
<div class="wrap">
<span class="run"><b>003</b> / Built to be trusted</span>
<h2 id="trust-h">How does it keep your cluster safe?</h2>
<p class="intro">A model can misread a request, and text it reads can try to steer it. So the server doesn't rely on the model: these {len(trust)} limits are enforced in code, and tests check each one.</p>
<ul class="cards" data-reveal>{cards}</ul>
<h3 id="switches" class="sub">Switch off one kind of action</h3>
<table class="tbl stack">
<caption>Four switches, each off by default. Each hides its tools, and the API client refuses the matching requests too.</caption>
<thead><tr><th scope="col">{inline(switches[0][0])}</th><th scope="col">{inline(switches[0][1])}</th><th scope="col" class="num">{inline(switches[0][2])}</th></tr></thead>
<tbody>{switch_rows}</tbody>
</table>
<p style="margin-top:18px"><a href="{BLOB}docs/SAFETY.md">Every safety control in detail</a> · <a href="{BLOB}SECURITY.md">Security policy</a></p>
</div>
</section>

<section class="band alt" id="checklist" aria-labelledby="check-h">
<div class="wrap">
<span class="run"><b>004</b> / Checklist</span>
<h2 id="check-h">What should you look for in a Proxmox MCP server?</h2>
<p class="intro">An MCP server holds your Proxmox credentials and acts on what a model decides. Before you connect one, ask these {len(checks)} questions. Here is how this one answers.</p>
<table class="tbl stack">
<thead><tr><th scope="col">Question</th><th scope="col">{NAME}</th></tr></thead>
<tbody>{check_rows}</tbody>
</table>
</div>
</section>

<section class="band" id="tools" aria-labelledby="tools-h">
<div class="wrap">
<span class="run"><b>005</b> / {C.PVE} tools, {C.AREAS} areas</span>
<h2 id="tools-h">Which parts of Proxmox can it manage?</h2>
<p class="intro">All of them: nodes, QEMU VMs, LXC containers, storage and backup, clusters and HA, access control, firewall, disks, Ceph, ACME, SDN, notifications, pools and appliances. Load only the areas you use with <code>PROXMOX_TOOLSETS</code>; pick one below to see what stays.</p>
{tool_map()}
<p style="margin-top:22px"><a href="tools/">Search every tool</a> · <a href="{BLOB}docs/TOOLS.md">docs/TOOLS.md</a></p>
</div>
</section>

<section class="band alt" id="deploy" aria-labelledby="deploy-h">
<div class="wrap">
<span class="run"><b>006</b> / Deploy by asking</span>
<div class="split">
<div>
<h2 id="deploy-h">Can it build a VM from nothing?</h2>
<p class="intro">Yes. Ask for one by name and the server fetches the official image, checks its checksum, builds a seed ISO with the first-boot settings, creates and starts the VM, waits until its guest agent answers, and tells you how to reach it.</p>
<p class="intro">{inline(deploy_live.group(0))}</p>
</div>
<figure class="term" data-reveal role="img" aria-label="{html.escape(deploy_label)}">
<div class="bar" aria-hidden="true"><i></i><i></i><i></i><span>deploy_kali_vm</span></div>
<ol aria-hidden="true">{term}</ol>
</figure>
</div>
<table class="tbl stack">
<thead><tr><th scope="col">Tool</th><th scope="col">What you get</th></tr></thead>
<tbody>{deploy_trs}</tbody>
</table>
</div>
</section>

<section class="band" id="pdm" aria-labelledby="pdm-h">
<div class="wrap">
<span class="run"><b>007</b> / Datacenter Manager</span>
<h2 id="pdm-h">Can it manage several clusters at once?</h2>
<p class="intro">{inline(pdm_intro.group(0))}</p>
<ul class="cards three" data-reveal>{pdm_lis}</ul>
<p style="margin-top:18px"><a href="{BLOB}docs/PDM.md">Token roles, protected guests and certificates for Datacenter Manager</a></p>
</div>
</section>

<section class="band alt" id="prompts" aria-labelledby="prompts-h">
<div class="wrap">
<span class="run"><b>008</b> / Prompts and resources</span>
<h2 id="prompts-h">What ready-made workflows does it ship?</h2>
<p class="intro">{len(prompt_rows) - 1} MCP prompts your client lists by name, and {len(resource_rows) - 1} resources that attach live cluster state without a tool call. Prompts only guide the model: every step is still an ordinary tool call, so roles, read-only mode and protected guests apply as usual.</p>
<div class="split even">
<table class="tbl stack"><caption>Prompts</caption><thead><tr><th scope="col">Prompt</th><th scope="col">What it does</th></tr></thead><tbody>{prompt_trs}</tbody></table>
<table class="tbl stack"><caption>Resources</caption><thead><tr><th scope="col">Resource</th><th scope="col">Contents</th></tr></thead><tbody>{res_trs}</tbody></table>
</div>
</div>
</section>

<section class="band" id="quick-start" aria-labelledby="qs-h">
<div class="wrap">
<span class="run"><b>009</b> / Quick start</span>
<h2 id="qs-h">How do you install it?</h2>
<div class="intro">{qs_intro}</div>
<ol class="steps">{step_lis}</ol>
<div class="intro">{qs_outro}</div>
</div>
</section>

<section class="band alt" id="faq" aria-labelledby="faq-h">
<div class="wrap">
<span class="run"><b>010</b> / FAQ</span>
<h2 id="faq-h">Questions people ask</h2>
<div class="faq">{faq_items}</div>
</div>
</section>

</main>
{footer(ver, 0)}"""


# --- Tools page ------------------------------------------------------------------------------


def tools_page(ver: str, rows: list[dict]) -> str:
    url = SITE + "tools/"
    title = f"All {len(rows)} proxmox-mcp-server tools, by Proxmox API area"
    desc = (
        f"Search every tool in proxmox-mcp-server: {C.PVE} for Proxmox VE and {C.PDM} for Datacenter Manager. "
        "What each one does, whether it reads, writes or destroys, which switches turn it off, and its required inputs."
    )
    order = [*registry.TOOLSETS, "core"]
    by_set = {ts: [r for r in rows if r["toolset"] == ts] for ts in order}
    graph = [
        *site_nodes(desc),
        {
            "@type": "CollectionPage", "@id": url + "#webpage", "url": url, "name": title, "description": desc,
            "inLanguage": "en", "isPartOf": {"@id": SITE + "#website"}, "about": {"@id": SITE + "#app"},
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
            "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": NAME, "item": SITE},
                {"@type": "ListItem", "position": 2, "name": "Tools", "item": url},
            ]},
            "mainEntity": {
                "@type": "ItemList", "numberOfItems": len(rows),
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "name": r["name"], "url": f"{url}#{r['name']}", "description": r["summary"]}
                    for i, r in enumerate(rows, 1)
                ],
            },
        },
    ]  # fmt: skip
    idx = "".join(
        f'<li><a href="#{ts}">{html.escape(G.TITLES.get(ts, "Every toolset"))} <span>{len(by_set[ts])}</span></a></li>'
        for ts in order
    )
    sections = []
    for ts in order:
        trs = []
        for r in by_set[ts]:
            k = "read" if r["read_only"] else ("write destructive" if r["destructive"] else "write")
            text = " ".join([r["name"], r["summary"], r["area"], ts, *r["required"]]).lower()
            off = ", ".join(G.SWITCH[v] for v in r["off_with"])
            req = " ".join(f"<code>{html.escape(x)}</code>" for x in r["required"])
            trs.append(
                f'<tr id="{r["name"]}" data-k="{k}" data-text="{html.escape(text)}">'
                f'<th scope="row"><a href="#{r["name"]}"><code>{r["name"]}</code></a></th><td>{kind(r["name"])}</td>'
                f'<td>{html.escape(r["summary"])}</td><td class="req">{req}</td><td class="off">{off}</td></tr>'
            )
        title_ts = G.TITLES.get(ts, "Loaded with every toolset")
        sections.append(
            f'<section class="area" id="{ts}" aria-labelledby="h-{ts}"><h2 id="h-{ts}">{html.escape(title_ts)} '
            f"<small>{ts} · {len(by_set[ts])} tools</small></h2>"
            '<table class="tbl stack tools"><thead><tr><th scope="col">Tool</th><th scope="col">Kind</th>'
            '<th scope="col">What it does</th><th scope="col">Required inputs</th><th scope="col">Off with</th></tr></thead>'
            f"<tbody>{''.join(trs)}</tbody></table></section>"
        )
    reads = sum(r["read_only"] for r in rows)
    destr = sum(r["destructive"] for r in rows)
    og_alt = f"proxmox-mcp-server by ry-ops: {C.PVE} Proxmox VE tools and {C.PDM} Datacenter Manager tools."
    return f"""{head(title=title, desc=desc, url=url, depth=1, graph=graph, og_alt=og_alt)}
{header(1)}
<main id="main">
<section class="hero slim" aria-labelledby="top-h">
<div class="wrap">
<span class="run"><b>005</b> / <a href="../">{NAME}</a> / tools</span>
<h1 id="top-h">Every tool, <em>all {len(rows)} of them.</em></h1>
<p class="lede">{C.PVE} for Proxmox VE in {C.AREAS} areas, and {C.PDM} for Datacenter Manager. {reads} only read; {destr} change something that is hard to undo. I generate this list from the same registry your MCP client sees.</p>
<ul class="areaidx">{idx}</ul>
</div>
</section>
<div class="wrap">
<div class="filters" role="search">
<label class="sr" for="q">Search tools</label>
<input id="q" type="search" placeholder="Search: snapshot, firewall, ceph pool…" autocomplete="off" spellcheck="false">
<div class="kinds" role="group" aria-label="Kind">
<button class="chip" type="button" data-kind="" aria-pressed="true">All</button>
<button class="chip" type="button" data-kind="read" aria-pressed="false">Read-only</button>
<button class="chip" type="button" data-kind="write" aria-pressed="false">Writes</button>
<button class="chip" type="button" data-kind="destructive" aria-pressed="false">Destructive</button>
</div>
<p class="count" aria-live="polite">{len(rows)} tools</p>
</div>
{"".join(sections)}
<p class="none">No tool matches. Try fewer words.</p>
</div>
</main>
{footer(ver, 1, url, title)}"""


# --- Text files for answer engines --------------------------------------------------------------

DOCS = [
    ("README", "README.md", "overview, quick start, safety summary, checklist and FAQ"),
    (
        "Configuration",
        "docs/CONFIGURATION.md",
        "every setting, toolsets, several clusters, waiting for tasks",
    ),
    (
        "Safety controls",
        "docs/SAFETY.md",
        "read-only, protected guests, audit log, dry run, switches, untrusted text, TLS",
    ),
    (
        "Tool reference",
        "docs/TOOLS.md",
        "every tool: what it does, whether it reads, writes or destroys",
    ),
    ("HTTP transport", "docs/HTTP.md", "streamable HTTP, bearer tokens and per-client roles"),
    ("Datacenter Manager", "docs/PDM.md", "the pdm toolset, token roles and protected guests"),
    ("Troubleshooting", "docs/TROUBLESHOOTING.md", "common errors and fixes"),
    ("Security policy", "SECURITY.md", "reporting vulnerabilities and verifying images"),
]
RAW = "https://raw.githubusercontent.com/ry-ops/proxmox-mcp-server/main/"


def llms_txt(readme: str) -> str:
    lines = [f"# {NAME}", "", f"> {plain(summary(readme))}", ""]
    lines += [
        "Install it from GitHub releases, a clone with uv, or ghcr.io/ry-ops/proxmox-mcp-server. "
        "The PyPI package named proxmox-mcp-server is an unrelated project.",
        "",
        f"Made by ry-ops: {BRAND_URL}",
        "",
        "## Site",
        "",
        f"- [Landing page]({SITE}): what it does, how a call is checked, safety controls, install steps, FAQ",
        f"- [Every tool]({SITE}tools/): searchable list of all {C.ALL} tools by API area",
        f"- [tools.json]({SITE}tools.json): the same list as JSON",
        f"- [llms-full.txt]({SITE}llms-full.txt): safety controls, checklist, install steps, FAQ and every tool in one file",
        "",
        "## Docs",
        "",
    ]
    lines += [f"- [{t}]({RAW}{p}): {d}" for t, p, d in DOCS]
    lines += ["", "## FAQ", ""]
    lines += [f"- {q} {plain(a)}" for q, a in faq(readme)]
    lines += [
        "",
        "## Optional",
        "",
        f"- [Changelog]({RAW}CHANGELOG.md)",
        f"- [A2A agent card]({RAW}agent-card.json)",
        f"- [ry-ops.dev]({BRAND_URL}): the author's site",
        "",
    ]
    return "\n".join(lines)


def llms_full(readme: str, ver: str, rows: list[dict]) -> str:
    out = [f"# {NAME} {ver}", "", f"> {plain(summary(readme))}", ""]
    out += [f"Site: {SITE}", f"Source: {REPO}", f"Author: ry-ops, {BRAND_URL}", ""]
    out += ["## Built to be trusted", ""]
    out += [f"- {t}: {plain(d)}" for t, d in bullets(section(readme, "Built to be trusted"))]
    out += ["", "## What to look for in a Proxmox MCP server", ""]
    out += [f"- {plain(q)} {plain(a)}" for q, a in checklist(readme)]
    out += ["", "## Install", ""]
    _, steps, _ = quick_start(readme)
    out += [f"{i}. {t}: {p}" for i, (t, _, p) in enumerate(steps, 1)]
    out += [
        "",
        "The PyPI package named proxmox-mcp-server is an unrelated project.",
        "",
        "## FAQ",
        "",
    ]
    for q, a in faq(readme):
        out += [f"### {q}", "", plain(a), ""]
    out += [
        "## Tools",
        "",
        "Kind is read, write, or write, destructive. Off with names the switches that hide a tool.",
        "",
    ]
    for ts in [*registry.TOOLSETS, "core"]:
        mine = [r for r in rows if r["toolset"] == ts]
        out += [f"### {G.TITLES.get(ts, 'Loaded with every toolset')} ({ts}, {len(mine)})", ""]
        for r in mine:
            extra = f"; off with {', '.join(r['off_with'])}" if r["off_with"] else ""
            out.append(f"- {r['name']} ({r['kind']}{extra}): {r['summary']}")
        out.append("")
    return "\n".join(out)


def page_404() -> str:
    base = "/proxmox-mcp-server/"
    top = head(
        title=f"Not found · {NAME}", desc="This page doesn't exist.", url=SITE + "404.html", depth=0,
        graph=site_nodes("Not found"), og_alt=NAME, robots="noindex",
    )  # fmt: skip
    # GitHub serves 404.html for any missing path, so its links must not be relative.
    top = re.sub(
        r'(href|src)="(?!https?:|#|/)([^"]+)"', lambda m: f'{m.group(1)}="{base}{m.group(2)}"', top
    )
    top = top.replace("url(fonts/", f"url({base}fonts/")
    return f"""{top}
<body>
<main id="main" class="hero"><div class="wrap">
<span class="run"><b>404</b> / <a href="{BRAND_URL}">ry-ops</a> / {NAME}</span>
<h1>That page isn't here.</h1>
<p class="lede">Try the <a href="{base}">home page</a>, the <a href="{base}tools/">tool list</a> or the <a href="{REPO}">repository</a>.</p>
</div></main>
</body>
</html>
"""


# --- Social card ---------------------------------------------------------------------------------


def og_stamp() -> dict:
    return {"pve": C.PVE, "pdm": C.PDM, "read": C.PVE_READ}


def draw_og() -> None:
    """Redraw site/og.png from the social card SVG. Needs rsvg-convert (librsvg2-bin)."""
    rsvg = shutil.which("rsvg-convert")
    assert rsvg, "install rsvg-convert (librsvg2-bin) to draw the social card"
    s = og_stamp()
    svg = art.social_card(s["pve"], s["pdm"], s["read"])
    subprocess.run(
        [rsvg, "-w", "1200", "-h", "630", "-o", str(HERE / "og.png")],
        input=svg.encode(),
        check=True,
    )
    (HERE / "og.json").write_text(json.dumps(s) + "\n")


# --- Build ---------------------------------------------------------------------------------------


def build(out: Path) -> None:
    readme = (ROOT / "README.md").read_text()
    ver = version()
    rows = tools()
    if out.exists():
        shutil.rmtree(out)
    (out / "tools").mkdir(parents=True)
    shutil.copytree(HERE / "fonts", out / "fonts")
    for name in ("site.js", "og.png", "ry-ops.png"):
        shutil.copy(HERE / name, out / name)
    shutil.copy(HERE / "ry-ops.svg", out / "favicon.svg")
    (out / "index.html").write_text(landing(readme, ver))
    (out / "tools" / "index.html").write_text(tools_page(ver, rows))
    (out / "404.html").write_text(page_404())
    (out / "tools.json").write_text(
        json.dumps({"name": NAME, "version": ver, "site": SITE, "tools": rows}, indent=1) + "\n"
    )
    (out / "llms.txt").write_text(llms_txt(readme))
    (out / "llms-full.txt").write_text(llms_full(readme, ver, rows))
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n")
    today = date.today().isoformat()
    urls = "".join(
        f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in (SITE, SITE + "tools/")
    )
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'
    )
    (out / ".nojekyll").write_text("")


if __name__ == "__main__":
    if sys.argv[1:] == ["--og"]:
        draw_og()
        print("drew", HERE / "og.png")
    else:
        target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
        build(target)
        print("built", target)
