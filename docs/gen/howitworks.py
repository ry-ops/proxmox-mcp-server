"""How it works: every tool call passes the same checkpoints inside the server.

Three requests take turns: list_vms passes every checkpoint, reaches Proxmox and comes back with
a guest description marked as untrusted; stop_vm on a protected guest is refused at the guards;
delete_vm with dry_run stops at the first write and returns it unsent. The audit log underneath
collects an entry for each write.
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
from scene import SceneAnim, box, g, t, tw, write_pair

SECS = 6.0
DUR = 3 * SECS
AMBER_T = "#ffd48a"
STAGES = [
    ("Tool list", ["toolsets · roles", "switches · deny list"], BLUE, BLUE_T),
    ("Guards", ["argument checks", "protected guests"], RED, RED_T),
    ("Dry run", ["stops at the first", "write, returns it"], PURPLE, PURPLE_T),
    ("API client", ["read-only gate", "TLS pinned or CA"], GREEN, GREEN_T),
]
# (tool chip, colour, stop stage index or 4 for Proxmox, verdict, verdict colour, audit line)
REQS = [
    ("list_vms", BLUE, BLUE_T, 4, "GET 200 · description marked untrusted", AMBER_T, None),
    ("stop_vm 104", ORANGE, ORANGE_T, 1, "refused: guest 104 is protected", RED_T, '{"tool":"stop_vm","outcome":"refused"}'),
    ("delete_vm 123", ORANGE, ORANGE_T, 2, "DELETE …/qemu/123 · not sent", PURPLE_T, '{"tool":"delete_vm","outcome":"dry_run"}'),
]


def chip(x, y, s, col, tcol):
    w = tw(s, 13, True) + 24
    return box(x - w / 2, y - 15, w, 30, CARD, col, 15, 2) + t(x, y + 5, s, 13, tcol, "mono", "middle", 700)


def build(narrow: bool):
    A = SceneAnim(DUR)
    o = []
    if not narrow:
        W, H = 960, 500
        o.append(t(40, 58, "How it works", 30, TEXT, weight=800))
        o.append(t(40, 88, "Every tool call passes the same checkpoints inside the server, before anything reaches Proxmox.", 16, MUTED))
        lane = 236
        o.append(box(30, 150, 120, 190, PANEL, LINE, 14))
        o.append(t(90, 196, "MCP", 15, TEXT, anchor="middle", weight=800))
        o.append(t(90, 216, "client", 15, TEXT, anchor="middle", weight=800))
        o.append(t(90, 316, "stdio or HTTP", 11.5, MUTED, "mono", "middle"))
        o.append(box(810, 150, 120, 190, "#2a1c0e", ORANGE, 14, 2))
        o.append(t(870, 196, "Proxmox", 15, ORANGE_T, anchor="middle", weight=800))
        o.append(t(870, 216, "VE API", 15, ORANGE_T, anchor="middle", weight=800))
        o.append(t(870, 316, "HTTPS :8006", 11.5, MUTED, "mono", "middle"))
        xs = [228 + i * 152 for i in range(4)]
        for (name, sub, col, tcol), x in zip(STAGES, xs, strict=True):
            o.append(box(x - 62, 150, 124, 190, PANEL, col, 14, 1.5, ' stroke-opacity=".7"'))
            o.append(t(x, 180, name, 15, tcol, anchor="middle", weight=800))
            for k, s in enumerate(sub):
                o.append(t(x, 308 + k * 17, s, 11.5, MUTED, anchor="middle"))
        o.append(f'<line x1="150" y1="{lane}" x2="810" y2="{lane}" stroke="{LINE}" stroke-width="2" stroke-dasharray="5 5"/>')
        stop_x = xs + [870]
        start = (90, lane)
        verdict_at = lambda i: (stop_x[i], 128)  # noqa: E731
        audit_y = 376
        ax, aw = 30, 900
    else:
        W, H = 480, 860
        o.append(t(28, 54, "How it works", 28, TEXT, weight=800))
        o.append(t(28, 84, "Every tool call passes the same", 16, MUTED))
        o.append(t(28, 106, "checkpoints before reaching Proxmox.", 16, MUTED))
        lane = 380  # x of the vertical lane
        o.append(box(28, 128, 424, 62, PANEL, LINE, 14))
        o.append(t(48, 165, "MCP client", 16, TEXT, weight=800))
        o.append(t(48, 182, "stdio or HTTP", 11.5, MUTED, "mono"))
        ys = [214 + i * 108 for i in range(4)]
        for (name, sub, col, tcol), y in zip(STAGES, ys, strict=True):
            o.append(box(28, y, 424, 92, PANEL, col, 14, 1.5, ' stroke-opacity=".7"'))
            o.append(t(48, y + 32, name, 17, tcol, weight=800))
            for k, s in enumerate(sub):
                o.append(t(48, y + 56 + k * 18, s, 13, MUTED))
        py = 214 + 4 * 108
        o.append(box(28, py, 424, 62, "#2a1c0e", ORANGE, 14, 2))
        o.append(t(48, py + 30, "Proxmox VE API", 16, ORANGE_T, weight=800))
        o.append(t(48, py + 48, "HTTPS :8006", 11.5, MUTED, "mono"))
        o.append(f'<line x1="{lane}" y1="190" x2="{lane}" y2="{py}" stroke="{LINE}" stroke-width="2" stroke-dasharray="5 5"/>')
        stops = [y + 46 for y in ys] + [py + 31]
        start = (lane, 160)
        audit_y = py + 92
        ax, aw = 28, 424
    # requests
    for i, (label, col, tcol, stop, verdict, vcol, _audit) in enumerate(REQS):
        t0 = i * SECS + 0.3
        t_out = (i + 1) * SECS - 0.4
        if not narrow:
            dx, dy = stop_x[stop] - start[0], 0
        else:
            dx, dy = 0, stops[stop] - start[1]
        travel = 0.6 + 0.45 * (stop + 1)
        o.append(f'<g class="{A.travel(t0, t0 + travel, dx, dy, t_out)}">{chip(start[0], start[1], label, col, tcol)}</g>')
        # verdict
        hit = t0 + travel
        if not narrow:
            vx, vy = verdict_at(stop)
            anchor = "end" if stop == 4 else "middle"
            vx = 930 if stop == 4 else vx
            o.append(g(A.fade(hit, t_out, rm="hide"), t(vx, vy, verdict, 13.5, vcol, "mono", anchor, 700)))
            if stop < 4:
                sx = stop_x[stop]
                o.append(g(A.fade(hit, t_out, rise=0, rm="hide"), box(sx - 64, 148, 128, 194, "none", vcol, 15, 3)))
        else:
            sy = (ys[stop] if stop < 4 else py)
            o.append(g(A.fade(hit, t_out, rise=0, rm="hide"), box(26, sy - 2, 428, (92 if stop < 4 else 62) + 4, "none", vcol, 15, 3)))
            vx_, vy_, va = (452 - 14, sy + 22, "end") if stop < 4 else (300, sy + 36, "end")
            o.append(g(A.fade(hit, t_out, rm="hide"), t(vx_, vy_, verdict.split(" · ")[0], 12.5, vcol, "mono", va, 700)))
        if stop == 4:  # the answer comes back, marked
            back = -dx if not narrow else 0
            backy = 0 if not narrow else -dy
            o.append(
                f'<g class="{A.travel(hit + 0.4, hit + 1.6, back, backy, t_out)}">'
                + chip(start[0] + dx - (0 if not narrow else 40), start[1] + dy + (36 if not narrow else 0), "result ⚠ untrusted" if not narrow else "⚠ untrusted", AMBER, AMBER_T)
                + "</g>"
            )
    # audit log
    o.append(box(ax, audit_y, aw, (90 if not narrow else 120), "#0b0f18", LINE, 12))
    o.append(t(ax + 18, audit_y + 28, "AUDIT LOG", 11.5, MUTED, weight=800, extra=' letter-spacing=".12em"'))
    o.append(t(ax + aw - 18, audit_y + 28, "PROXMOX_AUDIT_LOG", 11.5, MUTED, "mono", "end"))
    k = 0
    for i, req in enumerate(REQS):
        if not req[6]:
            continue
        t_hit = i * SECS + 0.3 + 0.6 + 0.45 * (req[3] + 1) + 0.3
        line = req[6] if not narrow else req[6].replace('{"tool":', "").replace(',"outcome":', " → ").rstrip("}").replace('"', "")
        o.append(g(A.fade(t_hit, DUR - 0.4, rm="show"), t(ax + 18, audit_y + 56 + k * 24, line, 13, TEXT, "mono")))
        k += 1
    if narrow:
        o.append(t(ax + 18, audit_y + 104, "one line per write, secrets as ***", 12.5, MUTED))
    else:
        o.append(t(ax + aw - 18, audit_y + 80, "one JSON line per write · secrets written as ***", 12, MUTED, anchor="end"))
    title = "How proxmox-mcp-server checks every tool call"
    desc = (
        "An MCP client's tool calls pass four checkpoints inside the server before reaching the Proxmox VE API over "
        "HTTPS on port 8006: the tool list (toolsets, roles, switches and the deny list decide which tools exist), "
        "guards (argument checks and protected guests), dry run (stops at the first write and returns it), and the API "
        "client (the read-only gate, and TLS checked by a pinned fingerprint or a CA). list_vms passes every "
        "checkpoint and its result comes back with a guest description marked as untrusted text. stop_vm on VM 104 is "
        "refused at the guards because the guest is protected. delete_vm on VM 123 with dry_run stops at the dry run "
        "and the DELETE is not sent. The audit log records one JSON line for each write: stop_vm refused, delete_vm "
        f"dry_run, with secrets written as ***. Read-only mode leaves the client {C.PVE_READ} read tools."
    )
    return W, H, title, desc, A.style(), "\n".join("  " + x for x in o)


if __name__ == "__main__":
    write_pair(build)
