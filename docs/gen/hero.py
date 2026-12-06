"""The README's hero: one conversation that does real work, previews a change, and is refused.

Three beats loop: clone and start a VM; preview a memory change with dry_run (nothing sent);
try to stop a protected guest (refused inside the server). A strip of the safety features sits
underneath. Wide and narrow layouts share every drawing; only the panel positions differ.
"""

from __future__ import annotations

import counts as C
from common import (
    AMBER,
    BLUE,
    BLUE_T,
    CARD,
    GREEN,
    GREEN_T,
    LINE,
    MUTED,
    ORANGE,
    ORANGE_T,
    PANEL,
    PURPLE,
    PURPLE_T,
    RED,
    RED_T,
    TEXT,
)
from scene import SceneAnim, box, check, cross, g, pill, t, tw, write_pair

DUR = 18.0
B1, B2, B3 = (0.3, 6.1), (6.5, 11.9), (12.3, 17.5)  # beat start/end
AMBER_T = "#ffd48a"
TRUST = [
    "Read-only mode",
    "Dry run any write",
    "Protected guests",
    "Audit log",
    "TLS checked",
    "Untrusted text marked",
]


def bubble(A, x, y, w, s, t_in, t_out, rm):
    """The user's message, right-aligned in a chat column of width w starting at x."""
    bw = tw(s, 14.5) + 30
    bx = x + w - bw
    return g(A.fade(t_in, t_out, rm=rm), box(bx, y, bw, 34, "#2a3550", "#3a4868", 17), t(bx + 15, y + 22, s, 14.5))


def tool_row(A, x, y, name, args, col, tcol, t_in, t_ok, t_out, rm, ok=True):
    w = tw(name, 13.5, True) + tw(args, 12.5, True) + 64
    mark = check(x + w - 22, y + 13, GREEN) if ok else cross(x + w - 22, y + 17, RED)
    return g(
        A.fade(t_in, t_out, rm=rm),
        box(x, y, w, 30, CARD, col, 9),
        t(x + 12, y + 20, name, 13.5, tcol, "mono", weight=700),
        t(x + 18 + tw(name, 13.5, True), y + 20, args, 12.5, MUTED, "mono"),
        g(A.fade(t_ok, t_out, rise=0, rm=rm), mark),
    )


def chat(A, x, y, w, h):
    o = [box(x, y, w, h, PANEL, LINE, 16)]
    o.append(t(x + 18, y + 28, "YOU AND YOUR ASSISTANT", 11.5, MUTED, weight=800, extra=' letter-spacing=".12em"'))
    ix, iw = x + 18, w - 36
    # Beat 1: clone and start
    o.append(bubble(A, ix, y + 46, iw, "Clone VM 9000 to web-02 and start it", B1[0], B1[1], "show"))
    o.append(tool_row(A, ix, y + 96, "clone_vm", "9000 → 123", ORANGE, ORANGE_T, B1[0] + 0.9, B1[0] + 2.0, B1[1], "show"))
    o.append(tool_row(A, ix, y + 134, "start_vm", "pve2 · 123", ORANGE, ORANGE_T, B1[0] + 2.3, B1[0] + 3.1, B1[1], "show"))
    o.append(g(A.fade(B1[0] + 3.5, B1[1], rm="show"), t(ix, y + 196, "web-02 is running on pve2.", 15, GREEN_T, weight=700)))
    # Beat 2: preview with dry_run
    s0, s1 = B2
    o.append(bubble(A, ix, y + 46, iw, "Give it 8 GB of RAM. Show me first.", s0, s1, "hide"))
    o.append(tool_row(A, ix, y + 96, "dry_run", "set_vm_config", PURPLE, PURPLE_T, s0 + 0.8, s0 + 1.6, s1, "hide"))
    card = [
        box(ix, y + 136, iw, 86, CARD, AMBER, 10),
        t(ix + 14, y + 160, "PUT /nodes/pve2/qemu/123/config", 12.5, AMBER_T, "mono"),
        t(ix + 14, y + 184, "memory  4096 → 8192", 14, TEXT, "mono", weight=700),
        t(ix + 14, y + 207, "previewed · nothing sent", 12.5, MUTED),
    ]
    o.append(g(A.fade(s0 + 1.9, s1, rm="hide"), *card))
    # Beat 3: a protected guest
    s0, s1 = B3
    o.append(bubble(A, ix, y + 46, iw, "Stop VM 104", s0, s1, "hide"))
    o.append(tool_row(A, ix, y + 96, "stop_vm", "pve2 · 104", RED, RED_T, s0 + 0.8, s0 + 1.5, s1, "hide", ok=False))
    o.append(
        g(
            A.fade(s0 + 1.9, s1, rm="hide"),
            t(ix, y + 162, "Refused inside the server:", 14, RED_T, weight=700),
            t(ix, y + 186, "guest 104 is protected", 14, TEXT, "mono"),
            t(ix, y + 208, "(PROXMOX_PROTECTED_VMIDS)", 12, MUTED, "mono"),
        )
    )
    return o


def server(A, cx, cy, vertical):
    """The server node with a status line that changes per beat."""
    o = []
    w, h = (156, 70) if vertical else (108, 96)
    x, y = cx - w / 2, cy - h / 2
    o.append(box(x, y, w, h, PANEL, ORANGE, 14, 2))
    ly = y + (28 if vertical else 36)
    if vertical:
        o.append(t(cx, ly, "proxmox-mcp-server", 14, TEXT, anchor="middle", weight=800))
    else:
        o.append(t(cx, ly, "proxmox", 15, TEXT, anchor="middle", weight=800))
        o.append(t(cx, ly + 18, "mcp-server", 15, TEXT, anchor="middle", weight=800))
    sy = y + h - 16
    for (s0, s1), label, col, rm in (
        (B1, "2 calls sent", GREEN_T, "show"),
        (B2, "dry run", PURPLE_T, "hide"),
        (B3, "refused", RED_T, "hide"),
    ):
        o.append(g(A.fade(s0 + 1.0, s1, rise=0, rm=rm), t(cx, sy, label, 11.5, col, "mono", "middle")))
    return o


def node_card(A, x, y, w, name, cpu, tiles, extra=()):
    o = [box(x, y, w, 78, CARD, LINE, 12)]
    o.append(f'<circle cx="{x + 18}" cy="{y + 22}" r="4.5" fill="{GREEN}"/>')
    o.append(t(x + 30, y + 27, name, 15, TEXT, weight=800))
    if cpu is not None:
        o.append(t(x + w - 14, y + 27, f"cpu {cpu}%", 12, MUTED, "mono", "end"))
    for i, col in enumerate(tiles):
        o.append(f'<rect x="{x + 16 + i * 46}" y="{y + 40}" width="38" height="26" rx="6" fill="{col}" fill-opacity=".55"/>')
    o.extend(extra)
    return o


def cluster(A, x, y, w, h):
    o = [box(x, y, w, h, PANEL, LINE, 16)]
    o.append(t(x + 18, y + 28, "PROXMOX VE CLUSTER", 11.5, MUTED, weight=800, extra=' letter-spacing=".12em"'))
    cw = w - 36
    gap = (h - 46 - 3 * 78) / 2
    ys = [y + 42 + i * (78 + gap) for i in range(3)]
    o += node_card(A, x + 18, ys[0], cw, "pve1", 31, [GREEN, GREEN, GREEN, LINE])
    # pve2: web-02 appears in beat 1; VM 104 carries a lock
    nx, ny = x + 18, ys[1]
    new_x = nx + 16 + 3 * 46
    lock_x = nx + 16 + 1 * 46
    extra = [
        g(
            A.fade(B1[0] + 1.6, B1[1] + 11.0, rm="show"),
            f'<rect x="{new_x}" y="{ny + 40}" width="38" height="26" rx="6" fill="{ORANGE}" fill-opacity=".85"/>',
        ),
        g(
            A.fade(B1[0] + 2.8, B1[1] + 11.0, rise=0, rm="show"),
            f'<rect x="{new_x}" y="{ny + 40}" width="38" height="26" rx="6" fill="{GREEN}"/>',
            t(new_x + 19, ny + 58, "123", 11, "#0f1420", "mono", "middle", 800),
        ),
        g(
            A.fade(B1[0] + 1.6, B1[1], rm="show"),
            t(nx + cw - 14, ny + 27, "web-02 · new", 12, GREEN_T, anchor="end", weight=700),
        ),
        # lock on 104
        f'<rect x="{lock_x}" y="{ny + 40}" width="38" height="26" rx="6" fill="{BLUE}" fill-opacity=".35" stroke="{BLUE}"/>',
        t(lock_x + 19, ny + 58, "104", 11, BLUE_T, "mono", "middle", 800),
        g(
            A.fade(B3[0] + 1.4, B3[1], rm="hide"),
            f'<rect x="{lock_x - 3}" y="{ny + 37}" width="44" height="32" rx="8" fill="none" stroke="{RED}" stroke-width="2.5"/>',
            t(nx + cw - 14, ny + 27, "104 · protected", 12, RED_T, anchor="end", weight=700),
        ),
    ]
    o += node_card(A, nx, ny, cw, "pve2", None, [GREEN, LINE, GREEN], extra)
    o += node_card(A, x + 18, ys[2], cw, "pve3", 44, [GREEN, GREEN, GREEN, GREEN])
    return o


def trust(x, y, w, cols):
    """Check-marked safety features. One row spreads them by width; more rows use even columns."""
    o = []
    widths = [20 + tw(s, 14.5) for s in TRUST]
    if cols == len(TRUST):
        gap = (w - sum(widths)) / (cols - 1)
        xs = [x + sum(widths[:i]) + gap * i for i in range(cols)]
    else:
        xs = [x + (i % cols) * (w / cols) for i in range(len(TRUST))]
    for i, s in enumerate(TRUST):
        cx, cy = xs[i], y + (i // cols) * 30
        o.append(check(cx, cy - 5, GREEN))
        o.append(t(cx + 20, cy + 4, s, 14.5, TEXT, weight=600))
    return o


def wires(A, pts, label, lx, ly, anchor="middle"):
    """A dashed wire through pts with a label, and two packets along it in beat 1."""
    (x1, y1), (x2, y2) = pts
    o = [f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{LINE}" stroke-width="2" stroke-dasharray="4 4"/>']
    o.append(t(lx, ly, label, 11.5, MUTED, "mono", anchor))
    for k, t0 in enumerate((B1[0] + 0.9, B1[0] + 2.3, B2[0] + 0.8, B3[0] + 0.8)):
        col = ORANGE if k < 2 else (PURPLE if k == 2 else RED)
        o.append(f'<circle class="{A.move(t0, t0 + 0.5, x2 - x1, y2 - y1)}" cx="{x1:g}" cy="{y1:g}" r="5" fill="{col}" opacity="0"/>')
    return o


def build(narrow: bool):
    A = SceneAnim(DUR)
    o = []
    if not narrow:
        W, H = 960, 590
        o.append(t(40, 72, "Proxmox MCP Server", 44, None, weight=800, extra=' fill="url(#hl)" style="fill:url(#hl)"'))
        o.append(t(40, 106, "Talk to your Proxmox cluster. Set the limits it can't cross.", 18, MUTED))
        x = 930
        for s, col, tc in ((f"{C.PDM} Datacenter Manager tools", BLUE, BLUE_T), (f"{C.PVE} Proxmox VE tools", ORANGE, ORANGE_T)):
            p, w = pill(0, 0, s, col, tc, 13)
            x -= w
            o.append(f'<g transform="translate({x} 34)">{p}</g>')
            x -= 10
        p, w = pill(0, 0, "Tested live on Proxmox VE 9.3", GREEN, GREEN_T, 13, icon="check")
        o.append(f'<g transform="translate({930 - w} 72)">{p}</g>')
        o += chat(A, 30, 136, 360, 330)
        o += cluster(A, 570, 136, 360, 330)
        o += wires(A, ((390, 300), (426, 300)), "MCP", 408, 288)
        o += wires(A, ((534, 300), (570, 300)), "HTTPS", 552, 288)
        o += server(A, 480, 300, False)
        o.append(f'<line x1="30" y1="498" x2="930" y2="498" stroke="{LINE}"/>')
        o += trust(40, 536, 900, 6)
    else:
        W, H = 480, 1010
        o.append(t(28, 62, "Proxmox MCP Server", 34, None, weight=800, extra=' fill="url(#hl)" style="fill:url(#hl)"'))
        o.append(t(28, 94, "Talk to your Proxmox cluster.", 18, MUTED))
        o.append(t(28, 118, "Set the limits it can't cross.", 18, MUTED))
        p, w1 = pill(0, 0, f"{C.PVE} Proxmox VE tools", ORANGE, ORANGE_T, 13)
        o.append(f'<g transform="translate(28 138)">{p}</g>')
        p, _ = pill(0, 0, f"{C.PDM} Datacenter Manager", BLUE, BLUE_T, 13)
        o.append(f'<g transform="translate({28 + w1 + 8} 138)">{p}</g>')
        p, _ = pill(0, 0, "Tested live on Proxmox VE 9.3", GREEN, GREEN_T, 13, icon="check")
        o.append(f'<g transform="translate(28 176)">{p}</g>')
        o += chat(A, 28, 222, 424, 250)
        o += wires(A, ((240, 472), (240, 500)), "MCP", 252, 491, "start")
        o += server(A, 240, 535, True)
        o += wires(A, ((240, 570), (240, 598)), "HTTPS :8006", 252, 589, "start")
        o += cluster(A, 28, 598, 424, 300)
        o += trust(36, 936, 420, 2)
    title = "Proxmox MCP Server: talk to your Proxmox cluster, with limits it can't cross"
    desc = (
        f"An MCP server for Proxmox VE with {C.PVE} tools, plus {C.PDM} for Proxmox Datacenter Manager, tested live on "
        "Proxmox VE 9.3. A conversation plays in three beats. You ask to clone VM 9000 to web-02 and start it: "
        "clone_vm and start_vm run and web-02 (VM 123) starts on pve2. You ask for 8 GB of RAM but to see it first: "
        "dry_run shows the PUT to /nodes/pve2/qemu/123/config changing memory from 4096 to 8192, and nothing is sent. "
        "You ask to stop VM 104: stop_vm is refused inside the server because guest 104 is protected "
        "(PROXMOX_PROTECTED_VMIDS). Below: read-only mode, dry run any write, protected guests, audit log, "
        "TLS checked, and untrusted text marked."
    )
    return W, H, title, desc, A.style(), "\n".join("  " + x for x in o)


if __name__ == "__main__":
    write_pair(build)
