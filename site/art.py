"""Inline SVG artwork for the site: the hero (wide and phone layouts), the social card, the logo
mark and the trust icons.

The hero tells three true stories from the README, one after another on a 15-second loop:
set_vm_config with a dry run stops at the dry-run checkpoint and sends nothing; clone_vm passes
every checkpoint and a new guest comes up; stop_vm on a protected guest is refused at the guards.
Colours come from the page's CSS variables (style.css), so the art follows light and dark mode.
With no animation (reduced motion, or a still render for the social card) the default styles
show the last frame: all three outcomes at once.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

MONO_ADV = 0.6  # JetBrains Mono advance width, in em


def _pill(
    x: float,
    y: float,
    label: str,
    *,
    size: float,
    cls: str,
    anim: str,
    dx: float = 0,
    dy: float = 0,
) -> str:
    w = len(label) * size * MONO_ADV + size * 1.3
    h = size * 2
    style = f' style="--dx:{dx:g}px;--dy:{dy:g}px"'
    return (
        f'<g class="pill {cls} {anim}"{style}><rect x="{x:g}" y="{y - h / 2:g}" width="{w:g}" height="{h:g}" rx="{h / 2:g}"/>'
        f'<text x="{x + w / 2:g}" y="{y + size * 0.36:g}" text-anchor="middle" style="font-size:{size:g}px">{escape(label)}</text></g>'
    )


def pill_width(label: str, size: float) -> float:
    return len(label) * size * MONO_ADV + size * 1.3


def _lock(x: float, y: float) -> str:
    return (
        f'<g class="hair" style="stroke:var(--ink);stroke-width:1.3" transform="translate({x:g} {y:g})">'
        '<rect x="-5" y="-1" width="10" height="8" rx="1.5"/><path d="M-3 -1v-3a3 3 0 0 1 6 0v3"/></g>'
    )


def _note(x: float, y: float, text: str, cls: str, anim: str, size: float = 11.5) -> str:
    w = len(text) * size * MONO_ADV + 10
    return (
        f'<g class="{anim}"><rect x="{x - 5:g}" y="{y - size:g}" width="{w:g}" height="{size * 1.6:g}" rx="3" style="fill:var(--panel)"/>'
        f'<text x="{x:g}" y="{y:g}" class="note {cls}" style="font-size:{size:g}px">{escape(text)}</text></g>'
    )


def _dots(w: int, h: int, pid: str) -> str:
    return (
        f'<defs><pattern id="{pid}" width="16" height="16" patternUnits="userSpaceOnUse">'
        '<circle cx="1" cy="1" r="1" style="fill:var(--rule)"/></pattern></defs>'
        f'<rect width="{w}" height="{h}" fill="url(#{pid})"/>'
    )


def hero_wide(title_id: str = "hw-t", desc_id: str = "hw-d") -> str:
    W, H = 960, 500
    lanes = [160, 270, 380]
    o = [_dots(W, H, "hw-dots")]
    lab = 'class="mono dim" style="font-size:11px;letter-spacing:.08em"'
    o.append(f'<text x="32" y="78" {lab}>YOU, TO YOUR ASSISTANT</text>')
    o.append(f'<text x="680" y="78" {lab}>PROXMOX VE CLUSTER</text>')

    prompts = [
        ("Raise VM 106 to 8 GB of memory.", "Show me before you change it."),
        ("Clone template 9000 as web-02", "and start it."),
        ("Stop VM 104.", "It's on pve3."),
    ]
    for i, (y, (a, b)) in enumerate(zip(lanes, prompts, strict=True), start=1):
        o.append(
            f'<rect class="bubble a-b{i}" x="32" y="{y - 34}" width="268" height="68" rx="16"/>'
        )
        o.append(f'<text x="50" y="{y - 6}" style="font-size:15px">{escape(a)}</text>')
        o.append(f'<text x="50" y="{y + 16}" class="dim" style="font-size:14px">{escape(b)}</text>')
        o.append(f'<path class="wire" d="M300 {y}H380"/><path class="wire" d="M620 {y}H680"/>')

    # the server and its four checkpoints
    o.append('<rect class="card" x="380" y="96" width="240" height="350" rx="18"/>')
    o.append(
        '<text x="500" y="124" text-anchor="middle" class="mono" style="font-size:12.5px;font-weight:600">proxmox-mcp-server</text>'
    )
    o.append('<path class="hair" d="M396 138H604"/>')
    slabs = [("tools", 420), ("guards", 470), ("dry run", 520), ("API·TLS", 570)]
    for name, x in slabs:
        anim = {"dry run": " a-g1", "guards": " a-g3"}.get(name, "")
        o.append(f'<rect class="slab{anim}" x="{x - 4}" y="152" width="8" height="256" rx="4"/>')
        o.append(
            f'<text x="{x}" y="430" text-anchor="middle" class="mono dim" style="font-size:10.5px">{name}</text>'
        )
    for y in lanes:
        o.append(f'<path class="hair" d="M380 {y}H620"/>')

    # nodes
    guests = [
        ["100", "101", "102", "200"],
        ["105", "106", None, "201"],
        ["104", "107", "108", "202"],
    ]
    for n, (y, row) in enumerate(zip(lanes, guests, strict=True), start=1):
        top = y - 42
        o.append(f'<rect class="card" x="680" y="{top}" width="248" height="84" rx="12"/>')
        o.append(
            f'<text x="696" y="{top + 22}" class="mono" style="font-size:12.5px;font-weight:600">pve{n}</text>'
        )
        o.append(f'<circle class="led" cx="914" cy="{top + 18}" r="3.5"/>')
        for i, vmid in enumerate(row):
            tx = 696 + i * 56
            if vmid is None:
                o.append(
                    f'<rect class="slot" x="{tx}" y="{top + 34}" width="50" height="36" rx="6"/>'
                )
                o.append(
                    f'<g class="a-n2"><rect class="tile live" x="{tx}" y="{top + 34}" width="50" height="36" rx="6"/>'
                    f'<text x="{tx + 25}" y="{top + 56}" text-anchor="middle" class="mono okf" style="font-size:10.5px;font-weight:600">web-02</text></g>'
                )
                continue
            o.append(f'<rect class="tile" x="{tx}" y="{top + 34}" width="50" height="36" rx="6"/>')
            ct = vmid.startswith("2")
            o.append(
                f'<text x="{tx + (19 if vmid == "104" else 25)}" y="{top + 56}" text-anchor="middle" class="mono" style="font-size:11px">'
                f"{'CT ' if ct else ''}{vmid}</text>"
            )
            if vmid == "104":
                o.append(_lock(tx + 38, top + 49))

    # three calls, each held at its stop in the still frame
    size, start = 12, 236
    a, b, c = "set_vm_config", "clone_vm", "stop_vm 104"
    o.append(
        _pill(
            start, lanes[0], a, size=size, cls="", anim="a-p1", dx=516 - start - pill_width(a, size)
        )
    )
    o.append(
        _pill(
            start, lanes[1], b, size=size, cls="", anim="a-p2", dx=676 - start - pill_width(b, size)
        )
    )
    o.append(
        _pill(
            start,
            lanes[2],
            c,
            size=size,
            cls="no",
            anim="a-p3",
            dx=466 - start - pill_width(c, size),
        )
    )
    o.append(_note(400, lanes[0] + 34, "dry run: 4096 → 8192 MiB, not sent", "", "a-n1", 11))
    o.append(_note(400, lanes[2] + 34, "refused: VM 104 is protected", "acc", "a-n3", 11))
    o.append(_note(686, lanes[1] + 60, "clone_vm · start_vm · running", "okf", "a-n2", 11))

    o.append(
        '<text x="500" y="476" text-anchor="middle" class="mono dim" style="font-size:11px">'
        "every write: one JSON line in the audit log, secrets as ***</text>"
    )
    return _svg(W, H, "wide", title_id, desc_id, "".join(o))


def hero_narrow(title_id: str = "hn-t", desc_id: str = "hn-d") -> str:
    W, H = 340, 560
    o = [_dots(W, H, "hn-dots")]
    o.append(
        '<text x="12" y="28" class="mono dim" style="font-size:10.5px;letter-spacing:.06em">EVERY CALL PASSES FOUR CHECKPOINTS:</text>'
    )
    o.append(
        '<text x="12" y="46" class="mono" style="font-size:10.5px">tool list › guards › dry run › API client</text>'
    )
    stories = [
        (
            "Raise VM 106 to 8 GB. Dry run first.",
            "set_vm_config",
            "",
            176,
            "dry run: 4096 → 8192, nothing sent",
            "",
            2,
        ),
        (
            "Clone 9000 as web-02 and start it.",
            "clone_vm",
            "",
            258,
            "web-02 running on pve2",
            "okf",
            None,
        ),
        ("Stop VM 104.", "stop_vm 104", "no", 148, "refused: VM 104 is protected", "acc", 1),
    ]
    size = 11
    for i, (prompt, label, cls, stop, note, ncls, slab_lit) in enumerate(stories, start=1):
        y0 = 64 + (i - 1) * 162
        o.append(f'<rect class="bubble a-b{i}" x="4" y="{y0}" width="332" height="150" rx="16"/>')
        o.append(f'<text x="18" y="{y0 + 30}" style="font-size:15px">{escape(prompt)}</text>')
        fy = y0 + 76
        o.append(f'<rect class="card" x="106" y="{fy - 30}" width="140" height="60" rx="10"/>')
        for k, sx in enumerate([128, 156, 184, 212]):
            anim = ""
            if slab_lit is not None and k == slab_lit:
                anim = " a-g1" if i == 1 else " a-g3"
            o.append(
                f'<rect class="slab{anim}" x="{sx - 3}" y="{fy - 22}" width="6" height="44" rx="3"/>'
            )
        o.append(f'<rect class="card" x="262" y="{fy - 30}" width="68" height="60" rx="10"/>')
        o.append(
            f'<text x="272" y="{fy - 12}" class="mono" style="font-size:10px;font-weight:600">pve{2 if i < 3 else 3}</text>'
        )
        o.append(f'<circle class="led" cx="320" cy="{fy - 15}" r="3"/>')
        if i == 2:
            o.append(f'<rect class="slot" x="272" y="{fy - 4}" width="48" height="26" rx="5"/>')
            o.append(
                f'<g class="a-n2"><rect class="tile live" x="272" y="{fy - 4}" width="48" height="26" rx="5"/>'
                f'<text x="296" y="{fy + 13}" text-anchor="middle" class="mono okf" style="font-size:9.5px;font-weight:600">web-02</text></g>'
            )
        else:
            vmid = "106" if i == 1 else "104"
            o.append(f'<rect class="tile" x="272" y="{fy - 4}" width="48" height="26" rx="5"/>')
            o.append(
                f'<text x="{288 if i == 3 else 296}" y="{fy + 13}" text-anchor="middle" class="mono" style="font-size:10px">{vmid}</text>'
            )
            if i == 3:
                o.append(_lock(310, fy + 7))
        o.append(
            _pill(
                12,
                fy,
                label,
                size=size,
                cls=cls,
                anim=f"a-p{i}",
                dx=stop - 12 - pill_width(label, size),
            )
        )
        o.append(_note(18, y0 + 130, note, ncls, f"a-n{i}", 11))
    return _svg(W, H, "narrow", title_id, desc_id, "".join(o))


ALT = (
    "An assistant sends three requests through proxmox-mcp-server to a three-node Proxmox VE cluster. "
    "Each call passes four checkpoints: the tool list, the guards, the dry run and the API client with its TLS check. "
    "set_vm_config with a dry run stops at the dry-run checkpoint and shows memory going from 4096 to 8192 MiB, sending nothing. "
    "clone_vm passes every checkpoint and web-02 comes up running on pve2. "
    "stop_vm on VM 104, a protected guest, is refused at the guards. Every write is one JSON line in the audit log."
)


def _svg(w: int, h: int, cls: str, title_id: str, desc_id: str, body: str) -> str:
    return (
        f'<svg class="art {cls}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{title_id} {desc_id}" '
        f'xmlns="http://www.w3.org/2000/svg"><title id="{title_id}">How proxmox-mcp-server handles three requests</title>'
        f'<desc id="{desc_id}">{escape(ALT)}</desc>{body}</svg>'
    )


# --- social card ---------------------------------------------------------------------------

LIGHT = {
    "--bg": "#f2f0e9", "--panel": "#faf9f5", "--clay": "#e6dfd2", "--clay2": "#d8cfbf", "--ink": "#161514",
    "--ink2": "#3d3c39", "--stone": "#5f5d57", "--rule": "#d8d4c9", "--accent": "#d9442a", "--accent-ink": "#b0331b",
    "--ok": "#3f6b4a", "--ok-wash": "#dde9df",
}  # fmt: skip


def social_card(pve: int, pdm: int, read: int) -> str:
    """1200x630 still card for og:image. Uses the light palette with fixed colours, since link
    previews show a PNG with no page CSS around it. It carries no version number, so it only
    goes stale when the tool counts change, and tests/test_site.py catches that."""
    rules = (
        "text{font-family:'Schibsted Grotesk',sans-serif;fill:var(--ink)}.mono{font-family:'JetBrains Mono',monospace}"
        ".dim{fill:var(--stone)}.acc{fill:var(--accent)}.okf{fill:var(--ok)}"
        ".card{fill:var(--panel);stroke:var(--ink);stroke-width:1}.hair{fill:none;stroke:var(--rule);stroke-width:1}"
        ".wire{fill:none;stroke:var(--clay2);stroke-width:1.2;stroke-dasharray:3 5}.tile{fill:var(--clay)}"
        ".tile.live{fill:var(--ok-wash);stroke:var(--ok)}.slot{fill:none;stroke:var(--stone);stroke-dasharray:4 3}"
        ".slab{fill:var(--clay)}.a-g1{fill:var(--ink)}.a-g3{fill:var(--accent)}.led{fill:var(--ok)}"
        ".pill rect{fill:var(--ink)}.pill text{fill:var(--bg);font-family:'JetBrains Mono',monospace}"
        ".pill.no rect{fill:var(--accent)}.pill.no text{fill:#fff}.note{font-family:'JetBrains Mono',monospace}"
        ".bubble{fill:var(--bg);stroke:var(--rule)}"
    )
    art = hero_wide("og-t", "og-d")
    inner = art[art.index("</desc>") + 7 : art.rindex("</svg>")]
    # SVG 1.1 renderers ignore CSS transforms: bake the still frame's translate into each pill.
    inner = re.sub(
        r'<g class="pill ([^"]*)" style="--dx:([-\d.]+)px;--dy:([-\d.]+)px">',
        lambda m: f'<g class="pill {m.group(1)}" transform="translate({m.group(2)} {m.group(3)})">',
        inner,
    )
    body = (
        "<style>" + rules + "</style>"
        '<rect width="1200" height="630" fill="var(--bg)"/>'
        '<rect width="1200" height="8" fill="var(--accent)"/>'
        f'<g transform="translate(1088 42) scale(.3)"><path fill="var(--ink)" d="{RYOPS_PATH}"/></g>'
        '<text x="1070" y="80" text-anchor="end" class="mono" style="font-size:18px;letter-spacing:.4px">ry-ops.dev</text>'
        '<text x="64" y="80" class="mono dim" style="font-size:18px;letter-spacing:1.4px">000 / RY-OPS / OPEN SOURCE / MIT</text>'
        '<text x="61" y="156" style="font-size:68px;font-weight:700;letter-spacing:-2.4px">proxmox-mcp-server</text>'
        '<text x="64" y="206" class="dim" style="font-size:30px;font-weight:500">Let Claude manage Proxmox VE, within limits you set.</text>'
        '<path d="M64 250H496" style="stroke:var(--ink);stroke-width:1"/>'
    )
    for i, (n, what) in enumerate(
        [(pve, "Proxmox VE tools"), (pdm, "Datacenter Manager tools"), (read, "read-only tools")]
    ):
        y = 318 + i * 84
        body += f'<text x="62" y="{y}" style="font-size:58px;font-weight:700;letter-spacing:-2px">{n}</text>'
        body += f'<text x="200" y="{y - 8}" class="dim" style="font-size:24px">{what}</text>'
        body += f'<path d="M64 {y + 22}H496" class="hair"/>'
    body += (
        '<text x="64" y="590" class="mono" style="font-size:17px">dry run \u00b7 protected guests \u00b7 audit log \u00b7 TLS checked</text>'
        '<g transform="translate(528 236) scale(.64)">'
        '<rect x="0" y="0" width="960" height="500" rx="24" style="fill:var(--panel);stroke:var(--rule)"/>'
        f"{inner}</g>"
    )
    # librsvg and most preview renderers don't resolve CSS variables: write the colours out.
    body = re.sub(r"var\(--([a-z0-9-]+)(?:,[^)]*)?\)", lambda m: LIGHT[f"--{m.group(1)}"], body)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">{body}</svg>'


# --- small marks -----------------------------------------------------------------------------

# The ry-ops mark, copied unchanged from ry-ops.dev (site/ry-ops.svg). Don't redraw it.
RYOPS_PATH = re.search(r' d="([^"]+)"', (Path(__file__).with_name("ry-ops.svg")).read_text()).group(
    1
)
RYOPS_BOX = "0 0 163.493 180.469"


def ryops(cls: str = "mark", title: str = "") -> str:
    """The ry-ops mark in the current text colour, so it follows light and dark mode."""
    label = f'role="img" aria-label="{escape(title)}"' if title else 'aria-hidden="true"'
    return f'<svg class="{cls}" viewBox="{RYOPS_BOX}" {label} focusable="false"><path fill="currentColor" d="{RYOPS_PATH}"/></svg>'


SUN = (
    '<svg class="sun ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/>'
    '<path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>'
)
MOON = '<svg class="moon ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>'

# 44x44 line icons for the trust cards, one per control, each with a small motion of its own.
ICONS = {
    "modes": '<rect x="7" y="9" width="30" height="7" rx="3.5"/><rect x="7" y="19" width="30" height="7" rx="3.5"/>'
    '<rect x="7" y="29" width="30" height="7" rx="3.5"/><g class="sw"><circle class="a" cx="12" cy="22.5" r="2"/></g>',
    "dryrun": '<g class="eye"><path d="M5 22s6-10 17-10 17 10 17 10-6 10-17 10S5 22 5 22z"/><circle class="a" cx="22" cy="22" r="4.5"/></g>',
    "protected": '<path d="M22 5l14 5v10c0 9-6 15-14 19C14 35 8 29 8 20V10z"/><path class="a tick" d="M15 21l5 5 9-10"/>',
    "switches": '<rect x="6" y="12" width="32" height="12" rx="6"/><g class="sw"><circle class="a" cx="12" cy="18" r="3.5"/></g>'
    '<path d="M8 32h28"/><path d="M8 37h18"/>',
    "audit": '<rect x="9" y="5" width="26" height="34" rx="3"/><clipPath id="clip-audit"><rect x="11" y="9" width="22" height="26"/></clipPath>'
    '<g clip-path="url(#clip-audit)"><g class="scroll"><path d="M14 12h16M14 18h12M14 24h16M14 30h10M14 36h16M14 42h12"/></g></g>',
    "untrusted": '<path d="M8 10h28v20H20l-7 6v-6H8z"/><path class="a" d="M15 17h2M15 23h2M27 17h2M27 23h2"/>',
    "tls": '<g class="spin"><circle cx="22" cy="22" r="14" stroke-dasharray="4 4"/></g><rect x="15" y="20" width="14" height="11" rx="2"/>'
    '<path d="M18 20v-3a4 4 0 0 1 8 0v3"/><circle class="a" cx="22" cy="25.5" r="1.4"/>',
    "builds": '<path d="M22 5l15 8v18l-15 8-15-8V13z"/><path d="M7 13l15 8 15-8M22 21v18"/><path class="a tick" d="M16 26l4 4 8-9"/>',
}


def icon(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 44 44" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'
