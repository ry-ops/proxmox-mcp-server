"""Build the GitHub Pages site: python3 site/build.py [OUTDIR] (default: _site).

One landing page, plus the files search and answer engines read: JSON-LD (SoftwareApplication and
FAQPage), llms.txt, sitemap.xml and robots.txt. The intro, the checklist and the FAQ are read from
README.md and the tool counts from the registry, so the site can't drift from the repository.
The .github/workflows/pages.yml workflow runs this and deploys the result.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "docs" / "gen"))
os.environ.setdefault("PROXMOX_DOTENV", "0")

import counts as C  # noqa: E402

SITE = "https://ry-ops.github.io/proxmox-mcp-server/"
REPO = "https://github.com/ry-ops/proxmox-mcp-server"
BLOB = REPO + "/blob/main/"
NAME = "proxmox-mcp-server"
SVGS = ["hero", "chat", "how-it-works", "tools", "deploy", "pdm"]
ANCHORS = {"faq", "checklist", "trust", "quick-start", "tools", "talk", "deploy", "pdm"}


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


def summary(readme: str) -> str:
    """The README's opening sentence: the bold part of the first centred paragraph."""
    m = re.search(r'<p align="center"><b>(proxmox-mcp-server is .*?)</b>', readme, re.S)
    assert m, "README lost its opening sentence"
    return re.sub(r"\s+", " ", m.group(1)).strip()


def faq(readme: str) -> list[tuple[str, str]]:
    body = section(readme, "FAQ")
    items = re.findall(r"^### (.+?)\n(.*?)(?=^### |\Z)", body, re.M | re.S)
    out = [(q.strip(), re.sub(r"<a id=[^>]*></a>", "", a).strip()) for q, a in items]
    assert out, "README FAQ is empty"
    return out


def checklist(readme: str) -> list[tuple[str, str]]:
    body = section(readme, "What to look for")
    rows = re.findall(r"^\| (?!Question|---)(.+?) \| (.+?) \|$", body, re.M)
    assert rows, "README checklist is empty"
    return [(q, a.replace("✅", "").strip()) for q, a in rows]


# --- Markdown: just the inline parts the README uses ---------------------------------------------


def _link(url: str) -> str:
    if url.startswith(("http://", "https://")):
        return url
    if url.startswith("#"):
        return url if url[1:] in ANCHORS else REPO + url
    return BLOB + url


def inline(md: str) -> str:
    """Inline Markdown to HTML: code spans, bold and links. Everything else is escaped."""
    out = []
    for p in re.split(r"(`[^`]+`)", md):
        if len(p) > 1 and p.startswith("`") and p.endswith("`"):
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
            continue
        s = html.escape(p, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(
            r"\[([^\]]+)\]\(([^)\s]+)\)",
            lambda m: f'<a href="{html.escape(_link(html.unescape(m.group(2))))}">{m.group(1)}</a>',
            s,
        )
        out.append(s)
    return "".join(out)


def plain(md: str) -> str:
    """Markdown to plain text, for JSON-LD, llms.txt and meta tags."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    s = s.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


# --- Page --------------------------------------------------------------------------------------


def picture(name: str, alt: str, eager: bool = False) -> str:
    narrow = ROOT / "docs" / f"{name}-narrow.svg"
    src = f'<source media="(max-width: 640px)" srcset="img/{name}-narrow.svg">' if narrow.exists() else ""
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return f'<picture>{src}<img src="img/{name}.svg" alt="{html.escape(alt)}" {load}></picture>'


def readme_alt(readme: str, name: str) -> str:
    m = re.search(rf'<img src="docs/{re.escape(name)}\.svg" width="100%" alt="([^"]*)">', readme)
    assert m, f"README has no image docs/{name}.svg"
    return html.unescape(m.group(1))


def jsonld(readme: str, ver: str) -> list[dict]:
    app = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": NAME,
        "alternateName": "Proxmox MCP Server",
        "description": summary(readme),
        "url": SITE,
        "applicationCategory": "DeveloperApplication",
        "applicationSubCategory": "Model Context Protocol server",
        "operatingSystem": "Linux, macOS, Windows",
        "softwareVersion": ver,
        "softwareRequirements": "Python 3.10+ or Docker; Proxmox VE 6.0+",
        "license": "https://opensource.org/licenses/MIT",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "downloadUrl": REPO + "/releases/latest",
        "installUrl": REPO + "#quick-start",
        "sameAs": [REPO],
        "image": SITE + "social-preview.png",
        "screenshot": SITE + "social-preview.png",
        "author": {"@type": "Organization", "name": "ry-ops", "url": "https://github.com/ry-ops"},
        "featureList": [
            f"{C.PVE} Proxmox VE tools across {C.AREAS} API areas",
            f"{C.PDM} Proxmox Datacenter Manager tools",
            f"Read-only mode ({C.PVE_READ} tools), enforced in the API client",
            "Dry run for any write, with current and new values",
            "Protected guests, per-action switches and a tool deny list",
            "JSON-lines audit log with secrets redacted",
            "Untrusted text from guests and other admins marked as data",
            "TLS checked by default: pinned fingerprint or CA",
            "stdio and streamable HTTP with per-client tokens and roles",
            "Signed container image with build provenance and SBOM",
        ],
        "keywords": "Proxmox, Proxmox VE, MCP, Model Context Protocol, Claude, AI assistant, homelab, "
        "virtualization, Datacenter Manager",
    }
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}}
            for q, a in faq(readme)
        ],
    }
    return [app, faq_ld]


CSS = """
:root{--bg:#0f1420;--panel:#161d2b;--card:#1d2536;--line:#2c3750;--text:#e6ebf5;--muted:#a3aec4;
--orange:#ff8a1f;--blue:#6fd3ff;--green:#3ddc84}
*{box-sizing:border-box}html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--blue)}
a:focus-visible,summary:focus-visible{outline:3px solid var(--orange);outline-offset:3px;border-radius:4px}
.skip{position:absolute;left:-999px;top:0;background:var(--orange);color:#140a00;padding:8px 14px;z-index:9;font-weight:700}
.skip:focus{left:8px;top:8px}
header,main,footer{max-width:1040px;margin:0 auto;padding:0 20px}
nav{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;justify-content:space-between;padding:18px 0}
nav .brand{font-weight:800;color:var(--text);text-decoration:none;font-size:18px}
nav ul{display:flex;flex-wrap:wrap;gap:4px 16px;list-style:none;margin:0;padding:0}
nav ul a{color:var(--muted);text-decoration:none;display:inline-block;padding:6px 0}
nav ul a:hover{color:var(--text)}
h1{font-size:clamp(28px,5vw,44px);line-height:1.15;margin:28px 0 12px}
h2{font-size:clamp(22px,3.5vw,30px);margin:56px 0 12px;scroll-margin-top:16px}
h3{font-size:18px;margin:0;display:inline}
.lede{font-size:clamp(17px,2.2vw,20px);color:var(--muted);max-width:820px}
.cta{display:flex;flex-wrap:wrap;gap:12px;margin:22px 0 30px}
.btn{display:inline-block;padding:11px 18px;border-radius:10px;font-weight:700;text-decoration:none;
border:1px solid var(--line);color:var(--text);background:var(--card)}
.btn.primary{background:var(--orange);color:#140a00;border-color:var(--orange)}
.btn:hover{filter:brightness(1.1)}
picture img{width:100%;height:auto;display:block;border-radius:16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:18px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card h3{display:block}.card p{margin:6px 0 0;color:var(--muted)}
.tablewrap{overflow-x:auto;border-radius:14px;border:1px solid var(--line)}
table{width:100%;border-collapse:collapse;background:var(--panel)}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted)}td:last-child::before{content:"✓ ";color:var(--green);font-weight:800}
code{font:0.9em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);padding:1px 5px;border-radius:5px}
pre{background:#0b0f18;border:1px solid var(--line);border-radius:12px;padding:14px 16px;overflow-x:auto}
pre code{background:none;padding:0}
details{background:var(--panel);border:1px solid var(--line);border-radius:12px;margin:10px 0;padding:0 18px}
summary{cursor:pointer;padding:14px 0}details[open] summary{border-bottom:1px solid var(--line)}
details p{color:var(--muted)}
.warn{border-left:4px solid var(--orange);background:var(--panel);padding:12px 16px;border-radius:8px;color:var(--muted)}
footer{color:var(--muted);padding:48px 20px 64px;font-size:14px}
td code{overflow-wrap:anywhere}
@media (max-width:640px){
thead{position:absolute;left:-999px}
table,tbody,tr,td{display:block;width:100%}
tr{border-bottom:1px solid var(--line);padding:6px 0}
td{border:0;padding:4px 14px}td:first-child{font-weight:700}
}
"""

TRUST = [
    ("Three modes", "All {PVE} tools, {SAFE} without destructive ones, or {READ} read-only, enforced in the API client too."),
    ("Dry run any write", "See the exact request and each setting's current and new value. Nothing is sent."),
    ("Protected guests", "Name the VMs and containers no tool may power, change, migrate or delete."),
    ("Switches and deny list", "Turn off deleting, power, guest commands or credentials, or single tools by name."),
    ("Audit log", "One JSON line per write call, with secrets written as ***."),
    ("Untrusted text marked", "Guest descriptions, comments and guest output come back as data, never as instructions."),
    ("TLS checked by default", "No token is sent until a pinned fingerprint or a CA has checked the certificate."),
    ("Verifiable builds", "Signed image, build provenance and SBOM, SHA-pinned Actions, signed commits."),
]


def page(readme: str, ver: str) -> str:
    desc = (
        f"Open-source MCP server that lets Claude and other AI assistants manage Proxmox VE: {C.PVE} tools, "
        f"{C.PDM} for Datacenter Manager, with read-only mode, dry runs, protected guests and an audit log."
    )
    title = "proxmox-mcp-server: let Claude manage Proxmox VE, within limits you set"
    rows = "\n".join(f"<tr><td>{inline(q)}</td><td>{inline(a)}</td></tr>" for q, a in checklist(readme))
    faqs = "\n".join(
        f"<details><summary><h3>{html.escape(q)}</h3></summary><p>{inline(a)}</p></details>"
        for q, a in faq(readme)
    )
    cards = "\n".join(
        f'<div class="card"><h3>{t}</h3><p>{d.format(PVE=C.PVE, SAFE=C.PVE_SAFE, READ=C.PVE_READ)}</p></div>'
        for t, d in TRUST
    )
    # "</" can't appear inside a script element; JSON allows "<\/" for it.
    blobs = [json.dumps(d, ensure_ascii=False).replace("</", "<\\/") for d in jsonld(readme, ver)]
    ld = "\n".join(f'<script type="application/ld+json">{b}</script>' for b in blobs)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{SITE}">
<meta name="theme-color" content="#0f1420">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{SITE}">
<meta property="og:image" content="{SITE}social-preview.png">
<meta property="og:image:width" content="1280">
<meta property="og:image:height" content="640">
<meta property="og:image:alt" content="Proxmox MCP Server: {C.PVE} Proxmox VE tools and {C.PDM} Datacenter Manager tools, with read-only mode, dry runs, protected guests and an audit log.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE}social-preview.png">
<link rel="alternate" type="text/plain" title="llms.txt" href="llms.txt">
{ld}
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header>
<nav aria-label="Main">
<a class="brand" href="./">proxmox-mcp-server</a>
<ul>
<li><a href="#trust">Safety</a></li>
<li><a href="#checklist">What to look for</a></li>
<li><a href="#quick-start">Quick start</a></li>
<li><a href="#faq">FAQ</a></li>
<li><a href="{REPO}">GitHub</a></li>
</ul>
</nav>
</header>
<main id="main">
<h1>Let Claude manage Proxmox VE, within limits you set</h1>
<p class="lede">{inline(summary(readme))} It is built to be trusted: read-only mode, dry runs, protected guests, an audit log, TLS checked by default, and untrusted text marked as data.</p>
<div class="cta">
<a class="btn primary" href="#quick-start">Quick start</a>
<a class="btn" href="{REPO}">View on GitHub</a>
<a class="btn" href="{REPO}/releases/latest">Release {ver}</a>
</div>
{picture("hero", readme_alt(readme, "hero"), eager=True)}

<h2 id="talk">Talk to your cluster</h2>
<p>Ask in plain English. Each tool the assistant calls is labelled read-only or destructive, so your client can ask before every change.</p>
{picture("chat", readme_alt(readme, "chat"))}

<h2 id="trust">Built to be trusted</h2>
<p>A model can misread a request, and text it reads can try to steer it. So every limit is enforced in code, and tests check each one.</p>
<div class="grid">
{cards}
</div>
{picture("how-it-works", readme_alt(readme, "how-it-works"))}
<p><a href="{BLOB}docs/SAFETY.md">Every safety control in detail</a> · <a href="{BLOB}SECURITY.md">Security policy</a></p>

<h2 id="checklist">What to look for in a Proxmox MCP server</h2>
<p>An MCP server holds your Proxmox credentials and acts on what a model decides. Before you connect one, check:</p>
<div class="tablewrap"><table>
<thead><tr><th scope="col">Question</th><th scope="col">proxmox-mcp-server</th></tr></thead>
<tbody>
{rows}
</tbody>
</table></div>

<h2 id="tools">{C.PVE} tools in {C.AREAS} areas, plus {C.PDM} for Datacenter Manager</h2>
<p>Nodes, QEMU VMs, LXC containers, storage and backup, clusters and HA, access control, firewall, disks, Ceph, ACME, SDN, notifications, pools and appliances. Load only the areas you use with <code>PROXMOX_TOOLSETS</code>.</p>
{picture("tools", readme_alt(readme, "tools"))}
<p><a href="{BLOB}docs/TOOLS.md">Every tool, generated from the code</a></p>

<h2 id="deploy">Ask for a machine, get a running one</h2>
{picture("deploy", readme_alt(readme, "deploy"))}

<h2 id="pdm">Every cluster through Datacenter Manager</h2>
{picture("pdm", readme_alt(readme, "pdm"))}

<h2 id="quick-start">Quick start</h2>
<p>Make an API token in Proxmox (<strong>Datacenter → Permissions → API Tokens</strong>), then, for Claude Code:</p>
<pre><code>git clone {REPO} &amp;&amp; cd proxmox-mcp-server &amp;&amp; uv sync
claude mcp add proxmox \\
  -e PROXMOX_HOST=192.168.1.100 -e PROXMOX_USER=root@pam \\
  -e PROXMOX_TOKEN_NAME=automation -e PROXMOX_TOKEN_VALUE=your-token \\
  -e PROXMOX_TLS_FINGERPRINT=AB:CD:… \\
  -- uv --directory "$PWD" run proxmox-mcp-server</code></pre>
<p>Claude Desktop users can install the one-click <code>.mcpb</code> bundle from the <a href="{REPO}/releases/latest">latest release</a>, and a signed image is at <code>ghcr.io/ry-ops/proxmox-mcp-server</code>. <a href="{REPO}#quick-start">Every install option</a>.</p>
<p class="warn"><strong>Not on PyPI.</strong> <code>pip install proxmox-mcp-server</code> installs an unrelated project.</p>

<h2 id="faq">FAQ</h2>
{faqs}
</main>
<footer>
<p>{NAME} {ver} · MIT license · <a href="{REPO}">GitHub</a> · <a href="{BLOB}CHANGELOG.md">Changelog</a> · <a href="llms.txt">llms.txt</a></p>
<p>Proxmox is a registered trademark of Proxmox Server Solutions GmbH. This project is independent and not affiliated with Proxmox.</p>
</footer>
</body>
</html>
"""


def llms_txt(readme: str) -> str:
    raw = "https://raw.githubusercontent.com/ry-ops/proxmox-mcp-server/main/"
    docs = [
        ("README", "README.md", "overview, quick start, safety summary, checklist and FAQ"),
        ("Configuration", "docs/CONFIGURATION.md", "every setting, toolsets, several clusters, waiting for tasks"),
        ("Safety controls", "docs/SAFETY.md", "read-only, protected guests, audit log, dry run, switches, untrusted text, TLS"),
        ("Tool reference", "docs/TOOLS.md", "every tool: what it does, whether it reads, writes or destroys"),
        ("HTTP transport", "docs/HTTP.md", "streamable HTTP, bearer tokens and per-client roles"),
        ("Datacenter Manager", "docs/PDM.md", "the pdm toolset, token roles and protected guests"),
        ("Troubleshooting", "docs/TROUBLESHOOTING.md", "common errors and fixes"),
        ("Security policy", "SECURITY.md", "reporting vulnerabilities and verifying images"),
    ]
    lines = [f"# {NAME}", "", f"> {plain(summary(readme))}", ""]
    lines += [
        "Install it from GitHub releases, a clone with uv, or ghcr.io/ry-ops/proxmox-mcp-server. "
        "The PyPI package named proxmox-mcp-server is an unrelated project.",
        "",
        "## Docs",
        "",
    ]
    lines += [f"- [{t}]({raw}{p}): {d}" for t, p, d in docs]
    lines += ["", "## FAQ", ""]
    lines += [f"- {q} {plain(a)}" for q, a in faq(readme)]
    lines += ["", "## Optional", "", f"- [Changelog]({raw}CHANGELOG.md)", f"- [A2A agent card]({raw}agent-card.json)", ""]
    return "\n".join(lines)


def build(out: Path) -> None:
    readme = (ROOT / "README.md").read_text()
    ver = version()
    if out.exists():
        shutil.rmtree(out)
    (out / "img").mkdir(parents=True)
    for name in SVGS:
        for suffix in ("", "-narrow"):
            src = ROOT / "docs" / f"{name}{suffix}.svg"
            if src.exists():
                shutil.copy(src, out / "img" / src.name)
    shutil.copy(ROOT / "docs" / "social-preview.png", out / "social-preview.png")
    (out / "index.html").write_text(page(readme, ver))
    (out / "llms.txt").write_text(llms_txt(readme))
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n")
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{SITE}</loc><lastmod>{date.today().isoformat()}</lastmod></url>\n"
        "</urlset>\n"
    )
    (out / ".nojekyll").write_text("")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
    build(target)
    print("built", target)
