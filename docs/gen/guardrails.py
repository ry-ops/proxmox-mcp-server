"""Safety section as a slide deck: modes, protected guests, the audit log and the rest of the security picture."""

from __future__ import annotations

import sys
from html import escape

import deck as dk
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
    PURPLE,
    PURPLE_T,
    RED,
    RED_T,
    TEXT,
)
from deck import AMBER_T, PH, PW, PX, PY, box, check, chip, cross, keyframes, shrink, slide, t

dk.reset()

TOTAL, KEPT, READ = 371, 293, 159


@slide(
    "THREE MODES",
    ORANGE,
    ORANGE_T,
    "Choose how much it can touch",
    "Every tool by default, no destructive tools with PROXMOX_NO_DESTRUCTIVE, or reads only with "
    "PROXMOX_READ_ONLY. The client only ever sees the tools it may use.",
)
def v_modes(s, e, f):
    o = [
        t(
            PX + 24,
            PY + 34,
            "TOOLS THE CLIENT SEES",
            11,
            MUTED,
            weight=700,
            extra=' letter-spacing=".1em"',
        )
    ]
    modes = [
        ("default", TOTAL, ORANGE, ORANGE_T),
        ("PROXMOX_NO_DESTRUCTIVE=true", KEPT, AMBER, AMBER_T),
        ("PROXMOX_READ_ONLY=true", READ, BLUE, BLUE_T),
    ]
    for i, (lab, n, col, tcol) in enumerate(modes):
        y = PY + 70 + i * 68
        w = round(300 * n / TOTAL)
        o.append(
            f'<g class="{f(0.2 + i * 0.6)}">'
            + t(PX + 24, y, lab, 12.5, tcol, "mono", weight=700)
            + "</g>"
        )
        o.append(
            f'<rect x="{PX + 24}" y="{y + 10}" width="300" height="18" rx="9" fill="#232c3f"/>'
        )
        o.append(
            f'<rect class="{shrink(s + 0.3 + i * 0.6, s + 1.1 + i * 0.6, 0, w)}" x="{PX + 24}" y="{y + 10}" width="{w}" height="18" rx="9" fill="{col}"/>'
        )
        o.append(
            f'<g class="{f(1.1 + i * 0.6)}">'
            + t(PX + 34 + w, y + 25, str(n), 16, tcol, weight=800)
            + "</g>"
        )
    return o


@slide(
    "READ-ONLY",
    BLUE,
    BLUE_T,
    "Look, don't touch",
    "PROXMOX_READ_ONLY=true sends only GET requests. Every create, update, delete or action is refused inside "
    "the server, before it reaches the network. Three read-style tools that POST are hidden too.",
)
def v_ro(s, e, f):
    o = []
    o.append(
        box(PX + 20, PY + 24, 120, 50, CARD, LINE)
        + t(PX + 80, PY + 54, "client", 13, TEXT, anchor="middle")
    )
    o.append(
        box(PX + 160, PY + 24, 120, 50, CARD, ORANGE)
        + t(PX + 220, PY + 54, "server", 13, ORANGE_T, anchor="middle", weight=700)
    )
    o.append(
        box(PX + 300, PY + 24, 104, 50, CARD, BLUE)
        + t(PX + 352, PY + 54, "Proxmox", 13, BLUE_T, anchor="middle", weight=700)
    )
    o.append(
        f'<line x1="{PX + 140}" y1="{PY + 49}" x2="{PX + 160}" y2="{PY + 49}" stroke="{LINE}" stroke-width="2"/><line x1="{PX + 280}" y1="{PY + 49}" x2="{PX + 300}" y2="{PY + 49}" stroke="{LINE}" stroke-width="2"/>'
    )
    o.append(
        f'<g class="{f(0.4)}">'
        + check(PX + 26, PY + 104)
        + t(PX + 48, PY + 110, "GET /nodes/pve1/qemu", 12, GREEN_T, "mono")
        + t(PX + PW - 22, PY + 110, "sent", 11.5, GREEN_T, anchor="end")
        + "</g>"
    )
    o.append(
        f'<g class="{f(0.9)}">'
        + cross(PX + 26, PY + 140)
        + t(PX + 48, PY + 142, "POST …/qemu/120/status/stop", 12, RED_T, "mono")
        + t(PX + PW - 22, PY + 142, "refused in the server", 11.5, RED_T, anchor="end")
        + "</g>"
    )
    o.append(
        f'<g class="{f(1.6)}">'
        + t(
            PX + 24,
            PY + 186,
            "HIDDEN TOO (THEY POST)",
            11,
            MUTED,
            weight=700,
            extra=' letter-spacing=".1em"',
        )
        + "</g>"
    )
    for i, n in enumerate(["vm_agent_ping", "get_vm_vnc_proxy", "get_vm_spice_proxy"]):
        c, _ = chip(PX + 24 + [0, 130, 0][i], PY + 198 + [0, 0, 32][i], n, BLUE, BLUE_T, size=11.5)
        o.append(f'<g class="{f(1.9 + i * 0.25)}">{c}</g>')
    return o


@slide(
    "NO DESTRUCTIVE",
    AMBER,
    AMBER_T,
    "The middle ground",
    "PROXMOX_NO_DESTRUCTIVE=true hides the 78 tools labelled destructive: deleting, stopping, wiping, rolling "
    "back, restoring over a guest, and running commands inside one. Safe writes stay, so 293 tools remain.",
)
def v_nd(s, e, f):
    o = [
        t(PX + 24, PY + 34, "HIDDEN", 11, AMBER_T, weight=700, extra=' letter-spacing=".1em"'),
        t(
            PX + 224,
            PY + 34,
            "STILL AVAILABLE",
            11,
            GREEN_T,
            weight=700,
            extra=' letter-spacing=".1em"',
        ),
    ]
    hid = [
        "delete_vm",
        "stop_vm",
        "wipe_disk",
        "rollback_vm_snapshot",
        "restore_vm_backup",
        "vm_agent_exec",
    ]
    kept = ["start_vm", "create_vm", "clone_vm", "create_vm_snapshot", "set_vm_config", "backup_vm"]
    for i, n in enumerate(hid):
        y = PY + 64 + i * 32
        tt = s + 0.4 + i * 0.2
        c = keyframes(
            f"0%,{dk.A.pct(tt)} {{ opacity: 1; }} {dk.A.pct(tt + 0.3)},100% {{ opacity: .3; }}"
        )
        o.append(f'<g class="{c}">' + t(PX + 24, y, n, 12, TEXT, "mono") + "</g>")
        o.append(
            f'<g class="{f(0.5 + i * 0.2)}"><line x1="{PX + 22}" y1="{y - 4}" x2="{PX + 26 + len(n) * 7.3:.0f}" y2="{y - 4}" stroke="{AMBER}" stroke-width="2"/></g>'
        )
    for i, n in enumerate(kept):
        y = PY + 64 + i * 32
        o.append(
            f'<g class="{f(1.8 + i * 0.15)}">'
            + check(PX + 224, y - 6)
            + t(PX + 244, y, n, 12, GREEN_T, "mono")
            + "</g>"
        )
    return o


@slide(
    "PROTECTED GUESTS",
    GREEN,
    GREEN_T,
    "Fence off what matters",
    "PROXMOX_PROTECTED_VMIDS=100,101,9000-9010 names guests no tool may change, such as your router, DNS or "
    "backup server. Every write is checked before it is sent. Reads always work.",
)
def v_prot(s, e, f):
    o = []
    x, y = PX + 24, PY + 26
    o.append(
        box(x, y, 120, 84, CARD, GREEN, 12, 2.5)
        + t(x + 60, y + 38, "100", 22, TEXT, anchor="middle", weight=800)
        + t(x + 60, y + 60, "router", 12, MUTED, anchor="middle")
    )
    o.append(
        f'<g class="{f(0.3)}"><rect x="{x + 94}" y="{y - 10}" width="24" height="19" rx="4" fill="{GREEN}"/><path d="M{x + 99} {y - 10} v-5 a7 7 0 0 1 14 0 v5" fill="none" stroke="{GREEN}" stroke-width="2.4"/></g>'
    )
    blocked = [
        "power actions",
        "config changes",
        "snapshots",
        "migration",
        "disk moves",
        "deletion",
        "agent commands",
        "HA changes",
        "deleting its volumes or backups",
    ]
    for i, b in enumerate(blocked):
        col, row = divmod(i, 4)
        bx = PX + 168 + col * 122
        by = PY + 36 + row * 26
        if i == 8:
            bx, by = PX + 24, PY + 140
        o.append(
            f'<g class="{f(0.6 + i * 0.15)}">'
            + cross(bx, by)
            + t(bx + 16, by + 4, b, 11.5, RED_T)
            + "</g>"
        )
    o.append(
        f'<g class="{f(2.2)}">'
        + check(PX + 24, PY + 184)
        + t(
            PX + 44,
            PY + 190,
            "get_vm_status, get_vm_config, list_vm_snapshots …",
            12,
            GREEN_T,
            "mono",
        )
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.4)}">' + t(PX + 44, PY + 212, "reads always work", 12, MUTED) + "</g>"
    )
    o.append(
        f'<g class="{f(2.8)}">'
        + t(PX + 24, PY + 250, "guest 100 is protected", 12.5, RED_T, "mono", weight=700)
        + t(PX + PW - 24, PY + 250, "delete_vm refused", 11.5, MUTED, anchor="end")
        + "</g>"
    )
    return o


@slide(
    "STILL ALLOWED",
    GREEN,
    GREEN_T,
    "Use it, leave it as it is",
    "Cloning from a protected template, backing it up and opening its console stay allowed, because they "
    "leave the guest as it is.",
)
def v_allowed(s, e, f):
    o = []
    x, y = PX + 24, PY + 100
    o.append(
        box(x, y, 120, 80, CARD, GREEN, 12, 2.5)
        + t(x + 60, y + 36, "9000", 20, TEXT, anchor="middle", weight=800)
        + t(x + 60, y + 58, "template", 12, MUTED, anchor="middle")
    )
    acts = [
        ("clone_vm", "new VM 123"),
        ("backup_vm", "vzdump archive"),
        ("get_vm_vnc_proxy", "console ticket"),
    ]
    for i, (n, what) in enumerate(acts):
        ty = PY + 50 + i * 80
        o.append(
            f'<path d="M{x + 120} {y + 40} C{x + 160} {y + 40} {x + 150} {ty} {x + 190} {ty}" fill="none" stroke="{LINE}" stroke-width="2"/>'
        )
        o.append(
            f'<circle class="{dk.A.move(s + 0.4 + i * 0.5, s + 1.0 + i * 0.5, 70, ty - y - 40)}" cx="{x + 120}" cy="{y + 40}" r="4" fill="{GREEN}"/>'
        )
        o.append(
            f'<g class="{f(0.9 + i * 0.5)}">'
            + box(x + 190, ty - 22, 186, 44, CARD, GREEN, 9)
            + t(x + 202, ty - 3, n, 12.5, GREEN_T, "mono", weight=700)
            + t(x + 202, ty + 14, what, 11, MUTED)
            + check(x + 352, ty - 6)
            + "</g>"
        )
    return o


@slide(
    "BULK AND HA",
    AMBER,
    AMBER_T,
    "Bulk actions name their guests",
    "While any guest is protected, node-wide and bulk start, stop and migrate need an explicit vms list. HA "
    "rules that name a protected guest are refused. Whole-node shutdown and reboot, HA maintenance mode and "
    "disarming HA are not covered.",
)
def v_bulk(s, e, f):
    o = []
    rows = [
        (False, "node_stopall node=pve1", "refused: name the vms"),
        (True, "node_stopall node=pve1 vms=120,130", "ok"),
        (False, "create_ha_rule resources=vm:100", "refused: 100 is protected"),
    ]
    for i, (ok, call, res) in enumerate(rows):
        y = PY + 40 + i * 52
        mark = check(PX + 26, y - 6) if ok else cross(PX + 26, y - 4)
        o.append(
            f'<g class="{f(0.3 + i * 0.6)}">'
            + mark
            + t(PX + 46, y, call, 12, TEXT, "mono")
            + t(PX + 46, y + 20, res, 11.5, GREEN_T if ok else RED_T)
            + "</g>"
        )
    o.append(
        f'<g class="{f(2.2)}">'
        + t(PX + 24, PY + 200, "NOT COVERED", 11, MUTED, weight=700, extra=' letter-spacing=".1em"')
        + "</g>"
    )
    x = PX + 24
    for i, n in enumerate(["node shutdown", "node reboot", "HA maintenance", "HA disarm"]):
        c, w = chip(x, PY + 214, n, LINE, MUTED, mono=False, size=11.5)
        o.append(f'<g class="{f(2.4 + i * 0.15)}">{c}</g>')
        x += w + 6
    return o


@slide(
    "AUDIT LOG",
    GREEN,
    GREEN_T,
    "Every write on the record",
    "PROXMOX_AUDIT_LOG=/var/log/proxmox-mcp/audit.jsonl writes one JSON line per write call, ok, error or "
    "refused; stderr sends it to container logs. PROXMOX_AUDIT_READS=true logs reads too. Secret-looking "
    "arguments become ***, and a failed write to the log never fails the call.",
)
def v_audit(s, e, f):
    o = [
        box(PX + 16, PY + 16, PW - 32, PH - 32, "#0b0f18", LINE, 12),
        t(PX + 32, PY + 42, "audit.jsonl", 11.5, MUTED, "mono"),
    ]
    lines = [
        [
            ('{"who":', MUTED),
            ('"ci"', BLUE_T),
            (',"via":"http","tool":', MUTED),
            ('"clone_vm"', TEXT),
            (",", MUTED),
        ],
        [(' "args":{"vmid":9000,"newid":123},', MUTED)],
        [(' "outcome":', MUTED), ('"ok"', GREEN_T), (',"task_ok":true,"ms":41873}', MUTED)],
        [
            ('{"who":', MUTED),
            ('"grafana"', BLUE_T),
            (',"tool":', MUTED),
            ('"stop_vm"', TEXT),
            (",", MUTED),
        ],
        [(' "outcome":', MUTED), ('"refused"', RED_T), (',"error":"…(role: read)"}', MUTED)],
        [
            ('{"who":', MUTED),
            ('"ops"', BLUE_T),
            (',"tool":', MUTED),
            ('"create_user"', TEXT),
            (",", MUTED),
        ],
        [
            (' "args":{"password":', MUTED),
            ('"***"', AMBER_T),
            ('},"outcome":', MUTED),
            ('"ok"', GREEN_T),
            ("}", MUTED),
        ],
    ]
    grp = [0, 0, 0, 1, 1, 2, 2]
    for i, parts in enumerate(lines):
        y = PY + 72 + i * 25 + grp[i] * 10
        spans = "".join(f'<tspan style="fill:{c}">{escape(p)}</tspan>' for p, c in parts)
        o.append(
            f'<g class="{f(0.3 + grp[i] * 0.9)}"><text x="{PX + 32}" y="{y}" font-size="11.5" class="mono" xml:space="preserve">{spans}</text></g>'
        )
    return o


@slide(
    "TWO LOCKS",
    BLUE,
    BLUE_T,
    "Monitoring only? Lock it twice",
    "Combine PROXMOX_READ_ONLY=true with a token that has the PVEAuditor role. The flag stops the server "
    "sending writes; the role makes Proxmox refuse them anyway.",
)
def v_locks(s, e, f):
    o = []
    cy = PY + 120
    o.append(
        box(PX + 20, cy - 28, 100, 56, CARD, LINE)
        + t(PX + 70, cy + 5, "client", 13, TEXT, anchor="middle")
    )
    o.append(
        box(PX + 160, cy - 40, 110, 80, CARD, ORANGE)
        + t(PX + 215, cy - 6, "server", 13, ORANGE_T, anchor="middle", weight=700)
        + t(PX + 215, cy + 14, "READ_ONLY", 10.5, BLUE_T, "mono", "middle")
    )
    o.append(
        box(PX + 304, cy - 40, 100, 80, CARD, BLUE)
        + t(PX + 354, cy - 6, "Proxmox", 13, BLUE_T, anchor="middle", weight=700)
        + t(PX + 354, cy + 14, "PVEAuditor", 10.5, GREEN_T, "mono", "middle")
    )
    o.append(
        f'<line x1="{PX + 120}" y1="{cy}" x2="{PX + 160}" y2="{cy}" stroke="{LINE}" stroke-width="2"/><line x1="{PX + 270}" y1="{cy}" x2="{PX + 304}" y2="{cy}" stroke="{LINE}" stroke-dasharray="4 4" stroke-width="2"/>'
    )
    for i, lx in enumerate([PX + 202, PX + 342]):
        o.append(
            f'<g class="{f(0.6 + i * 0.8)}"><rect x="{lx}" y="{cy - 64}" width="26" height="20" rx="4" fill="{GREEN}"/><path d="M{lx + 5} {cy - 64} v-6 a8 8 0 0 1 16 0 v6" fill="none" stroke="{GREEN}" stroke-width="2.6"/></g>'
        )
    o.append(
        f'<circle class="{dk.A.move(s + 1.8, s + 2.3, 36, 0)}" cx="{PX + 120}" cy="{cy}" r="5" fill="{RED}"/>'
    )
    o.append(
        f'<g class="{f(2.3)}">'
        + cross(PX + 146, cy + 40)
        + t(PX + 24, cy + 76, "POST stops at the server; if it ever got through,", 12, MUTED)
        + t(PX + 24, cy + 96, "Proxmox would refuse it too.", 12, MUTED)
        + "</g>"
    )
    return o


@slide(
    "TOKENS",
    ORANGE,
    ORANGE_T,
    "The token is the real limit",
    "Whatever the token can do, a connected AI client can ask for, including deleting VMs, wiping disks and "
    "running commands in guests. Grant the minimum. Prefer API tokens over passwords: they can be revoked "
    "on their own.",
)
def v_tok(s, e, f):
    o = []
    cx, cy = PX + 150, PY + PH / 2
    rings = [
        (118, "Administrator", RED, RED_T),
        (84, "PVEVMAdmin", AMBER, AMBER_T),
        (50, "PVEAuditor", GREEN, GREEN_T),
    ]
    for i, (r, n, col, tcol) in enumerate(rings):
        o.append(
            f'<g class="{f(0.2 + i * 0.5)}"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{col}" fill-opacity=".07" stroke="{col}" stroke-opacity=".7" stroke-width="2"/>'
            + t(cx, cy - r + 18 if i < 2 else cy + 4, n, 11.5, tcol, "mono", "middle", 700)
            + "</g>"
        )
    o.append(
        f'<g class="{f(1.8)}">'
        + t(PX + 290, cy - 30, "grant the", 13, MUTED)
        + t(PX + 290, cy - 8, "minimum", 18, GREEN_T, weight=800)
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.4)}">'
        + t(PX + 290, cy + 30, "tokens revoke", 12, MUTED)
        + t(PX + 290, cy + 48, "on their own", 12, MUTED)
        + "</g>"
    )
    return o


@slide(
    "TLS AND SECRETS",
    PURPLE,
    PURPLE_T,
    "Verify the certificate",
    "Without it, anyone on the network path can read the token. With Proxmox's self-signed certificates, copy "
    "/etc/pve/pve-root-ca.pem from any node and set PROXMOX_CA_BUNDLE; with a public one, set "
    "PROXMOX_VERIFY_SSL=true. Keep credentials out of git, and firewall the API.",
)
def v_tls(s, e, f):
    o = []
    cmds = [
        ("$ scp root@pve1:/etc/pve/pve-root-ca.pem .", GREEN_T, 0.3),
        ("PROXMOX_CA_BUNDLE=./pve-root-ca.pem", PURPLE_T, 1.0),
        ("# or, with a publicly trusted certificate:", MUTED, 1.6),
        ("PROXMOX_VERIFY_SSL=true", PURPLE_T, 1.8),
    ]
    o.append(box(PX + 16, PY + 16, PW - 32, 150, "#0b0f18", LINE, 12))
    for i, (c, col, dt) in enumerate(cmds):
        o.append(
            f'<g class="{f(dt)}">' + t(PX + 32, PY + 48 + i * 30, c, 11.5, col, "mono") + "</g>"
        )
    o.append(
        f'<g class="{f(2.4)}">'
        + t(PX + 24, PY + 200, "neither set?", 12, MUTED)
        + t(
            PX + 24,
            PY + 222,
            "Warning: the Proxmox TLS certificate",
            12,
            AMBER_T,
            "mono",
            weight=700,
        )
        + t(PX + 24, PY + 242, "is not verified, …", 12, AMBER_T, "mono", weight=700)
        + t(PX + 24, PY + 264, "printed at startup", 12, MUTED)
        + "</g>"
    )
    return o


dk.render(
    "SAFETY",
    "Safety: read-only mode, destructive tools and protected guests",
    "A slide deck about the server's guardrails:",
    sys.argv[1] if len(sys.argv) > 1 else "guardrails.svg",
)
