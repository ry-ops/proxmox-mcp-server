"""The social preview card (1280x640): what link previews on GitHub, chat apps and the site show.

Still, not animated: previews show a single frame. docs/social-preview.png is this SVG rendered
at 1280x640; GitHub's repository settings and the site's og:image use the PNG. After a change,
rebuild with docs/gen/build.py and re-render the PNG (see docs/DEVELOPMENT.md).
"""

from __future__ import annotations

import sys

import counts as C
from common import (
    BG,
    BLUE,
    BLUE_T,
    GREEN,
    GREEN_T,
    LINE,
    MUTED,
    ORANGE,
    ORANGE_T,
    PANEL,
    RED,
    RED_T,
    TEXT,
)
from scene import box, check, cross, doc, pill, t

W, H = 1280, 640
TRUST = ["Read-only mode", "Dry run any write", "Protected guests", "Audit log", "TLS checked", "Untrusted text marked"]


def build() -> str:
    o = [f'<rect width="{W}" height="{H}" fill="{BG}"/>']
    # subtle grid of guest tiles on the right, as in the hero's cluster panel
    o.append(box(760, 96, 440, 448, PANEL, LINE, 22))
    o.append(t(792, 140, "PROXMOX VE CLUSTER", 15, MUTED, weight=800, extra=' letter-spacing=".12em"'))
    for i, node in enumerate(["pve1", "pve2", "pve3"]):
        y = 168 + i * 116
        o.append(box(792, y, 376, 96, "#1d2536", LINE, 14))
        o.append(f'<circle cx="{814}" cy="{y + 30}" r="6" fill="{GREEN}"/>')
        o.append(t(830, y + 36, node, 20, TEXT, weight=800))
        for k in range(4):
            fill = "#2e6b4c" if (i, k) != (1, 1) else "#2a4a66"
            o.append(box(814 + k * 64, y + 52, 54, 30, fill, fill if (i, k) != (1, 1) else BLUE, 7))
        if i == 1:
            o.append(t(814 + 64 + 27, y + 72, "104", 13, BLUE_T, "mono", "middle", 700))
    # refused / dry-run badges over the cluster
    o.append(box(960, 288, 196, 34, "#2a1418", RED, 17, 1.5) + cross(976, 309, RED) + t(996, 311, "stop_vm 104 refused", 14, RED_T, weight=700))
    o.append(box(960, 404, 196, 34, "#141f2e", BLUE, 17, 1.5) + t(976, 427, "dry_run · nothing sent", 14, BLUE_T, weight=700))
    # left: title block
    o.append(t(72, 150, "Proxmox MCP Server", 66, "url(#hl)", weight=800))
    o.append(t(74, 206, "Let Claude manage Proxmox VE,", 32, TEXT, weight=700))
    o.append(t(74, 248, "within limits you set.", 32, TEXT, weight=700))
    x = 74
    for s, col, tcol in [(f"{C.PVE} Proxmox VE tools", ORANGE, ORANGE_T), (f"{C.PDM} Datacenter Manager tools", BLUE, BLUE_T)]:
        svg, w = pill(x, 286, s, col, tcol, size=17, h=38)
        o.append(svg)
        x += w + 14
    for i, s in enumerate(TRUST):
        cx, cy = 76 + (i % 2) * 300, 378 + (i // 2) * 44
        o.append(check(cx, cy, GREEN, 1.25) + t(cx + 28, cy + 8, s, 21, TEXT))
    o.append(t(74, 572, "github.com/ry-ops/proxmox-mcp-server", 20, MUTED, "mono"))
    o.append(t(1200, 586, "MIT · signed builds · tested live on Proxmox VE 9.3", 15, GREEN_T, anchor="end"))
    title = "proxmox-mcp-server: let Claude manage Proxmox VE, within limits you set"
    desc = (
        f"Proxmox MCP Server: {C.PVE} Proxmox VE tools and {C.PDM} Datacenter Manager tools, with read-only mode, "
        "dry run on any write, protected guests, an audit log, TLS checked and untrusted text marked. A three-node "
        "cluster panel shows stop_vm on protected VM 104 refused and a dry run that sent nothing."
    )
    style = '<style>text{font-family:"Inter","Segoe UI",system-ui,-apple-system,sans-serif;fill:#e6ebf5}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}</style>'
    return doc(W, H, title, desc, style, "\n".join("  " + x for x in o))


if __name__ == "__main__":
    with open(sys.argv[1] if len(sys.argv) > 1 else "social-preview.svg", "w") as fh:
        fh.write(build())
