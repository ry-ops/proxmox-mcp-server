"""Highlights as a slide deck: one animated slide per README highlight."""

from __future__ import annotations

import sys
from html import escape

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
    Anim,
    svg,
)

W, H = 960, 440
D = 4.5  # seconds per slide
PX, PY, PW, PH = 496, 92, 424, 286  # visual panel

AMBER_T = "#ffd48a"


def wrap(s: str, n: int) -> list[str]:
    lines, cur = [], ""
    for word in s.split():
        if cur and len(cur) + 1 + len(word) > n:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        lines.append(cur)
    return lines


def t(x, y, s, size=13, col=None, cls="", anchor="start", weight=None, extra=""):
    st = f' style="fill:{col}"' if col else ""
    if "  " in s:
        extra += ' xml:space="preserve"'
    c = f' class="{cls}"' if cls else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    wgt = f' font-weight="{weight}"' if weight else ""
    return f'<text x="{x}" y="{y}" font-size="{size}"{a}{wgt}{c}{st}{extra}>{escape(s)}</text>'


def box(x, y, w, h, fill=CARD, stroke=LINE, rx=10, sw=1.5, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'


def chip(x, y, s, col, tcol, mono=True, size=12):
    w = round(len(s) * size * (0.61 if mono else 0.56)) + 18
    cls = "mono" if mono else ""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="24" rx="12" fill="{col}" fill-opacity=".14" stroke="{col}" stroke-opacity=".6"/>'
        + t(x + 9, y + 16.5, s, size, tcol, cls)
    ), w


def check(x, y, col=GREEN):
    return f'<path d="M{x} {y} l4 4 l8 -9" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'


def cross(x, y, col=RED):
    return f'<path d="M{x} {y - 4} l8 8 M{x + 8} {y - 4} l-8 8" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round"/>'


A = Anim(0)  # duration set once the slide count is known
SLIDES = []


def slide(emoji_word, col, tcol, title, body):
    def deco(fn):
        SLIDES.append((emoji_word, col, tcol, title, body, fn))
        return fn

    return deco


# Each visual gets (s, e, f): slide start, slide end, and f(offset) -> fade class.


@slide(
    "DEPLOY",
    ORANGE,
    ORANGE_T,
    "Ask for a machine, get a running one",
    '"Spin up a Kali VM" runs deploy_kali_vm: official image, checksum checked, installed unattended, '
    "address reported. Ubuntu, Windows 11 (TPM, Secure Boot, VirtIO) and Datacenter Manager work the same way.",
)
def v_deploy(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.2)}">'
        + box(PX + 150, PY + 22, 250, 36, "#1b3a52", BLUE, 18)
        + t(PX + 275, PY + 45, "Spin up a Kali VM", 14, BLUE_T, anchor="middle", weight=700)
        + "</g>"
    )
    o.append(
        f'<g class="{f(0.7)}">'
        + t(PX + 24, PY + 90, "deploy_kali_vm", 14, ORANGE_T, "mono", weight=700)
        + "</g>"
    )
    steps = [
        "official image fetched",
        "SHA-256 checked",
        "installed unattended (cloud-init)",
        "running at 10.0.0.77",
    ]
    for i, st in enumerate(steps):
        y = PY + 122 + i * 28
        o.append(
            f'<g class="{f(1.0 + i * 0.45)}">'
            + check(PX + 26, y - 6)
            + t(PX + 48, y, st, 13.5, GREEN_T if i == 3 else TEXT, weight=700 if i == 3 else None)
            + "</g>"
        )
    x = PX + 24
    for i, name in enumerate(["Ubuntu", "Kali", "Windows 11", "Datacenter Manager"]):
        c, w = chip(x, PY + PH - 44, name, ORANGE, ORANGE_T, mono=False)
        o.append(f'<g class="{f(2.9 + i * 0.15)}">{c}</g>')
        x += w + 8
    return o


@slide(
    "PDM",
    BLUE,
    BLUE_T,
    "Every cluster through one connection",
    "Point it at Proxmox Datacenter Manager and 89 tools reach every Proxmox VE cluster and Backup Server it "
    "manages, including cross-cluster migration.",
)
def v_pdm(s, e, f):
    o = []
    cy = PY + PH / 2
    o.append(
        f'<g class="{f(0.1)}">'
        + box(PX + 16, cy - 22, 104, 44, CARD, ORANGE)
        + t(PX + 68, cy + 5, "proxmox-mcp", 12.5, ORANGE_T, "mono", "middle", 700)
        + "</g>"
    )
    o.append(
        f'<g class="{f(0.4)}">'
        + box(PX + 150, cy - 30, 110, 60, "#14304a", BLUE)
        + t(PX + 205, cy - 4, "Datacenter", 13, BLUE_T, anchor="middle", weight=700)
        + t(PX + 205, cy + 14, "Manager", 13, BLUE_T, anchor="middle", weight=700)
        + "</g>"
    )
    o.append(
        f'<line x1="{PX + 120}" y1="{cy}" x2="{PX + 150}" y2="{cy}" stroke="{LINE}" stroke-width="2"/>'
    )
    o.append(
        f'<circle class="{A.move(s + 0.6, s + 1.0, 30, 0)}" cx="{PX + 120}" cy="{cy}" r="4" fill="{ORANGE}"/>'
    )
    remotes = [
        ("pve-prod", "cluster"),
        ("pve-lab", "cluster"),
        ("pve-edge", "cluster"),
        ("pbs-01", "Backup Server"),
    ]
    for i, (n, kind) in enumerate(remotes):
        y = PY + 26 + i * 62
        col, tcol = (GREEN, GREEN_T) if kind == "Backup Server" else (BLUE, BLUE_T)
        o.append(
            f'<path d="M{PX + 260} {cy} C{PX + 280} {cy} {PX + 270} {y + 22} {PX + 286} {y + 22}" fill="none" stroke="{LINE}" stroke-width="2"/>'
        )
        o.append(
            f'<g class="{f(0.9 + i * 0.2)}">'
            + box(PX + 286, y, 104, 44, CARD, col)
            + t(PX + 338, y + 20, n, 12.5, tcol, "mono", "middle", 700)
            + t(PX + 338, y + 36, kind, 10.5, MUTED, anchor="middle")
            + "</g>"
        )
        o.append(
            f'<circle class="{A.move(s + 1.2 + i * 0.12, s + 1.7 + i * 0.12, 26, y + 22 - cy)}" cx="{PX + 260}" cy="{cy}" r="4" fill="{BLUE}"/>'
        )
    # migrate pve-lab -> pve-prod
    o.append(
        f'<g class="{f(2.4)}"><path d="M{PX + 394} {PY + 110} C{PX + 412} {PY + 96} {PX + 412} {PY + 66} {PX + 394} {PY + 52}" fill="none" stroke="{PURPLE}" stroke-width="2" stroke-dasharray="4 4"/></g>'
    )
    o.append(
        f'<rect class="{A.move(s + 2.6, s + 3.4, 0, -58)}" x="{PX + 401}" y="{PY + 76}" style="display:none" width="12" height="10" rx="2" fill="{PURPLE}"/>'
    )
    o.append(
        f'<g class="{f(2.6)}">'
        + t(
            PX + 205,
            PY + PH - 18,
            "migrate web-01: pve-lab to pve-prod",
            11.5,
            PURPLE_T,
            "mono",
            "middle",
        )
        + "</g>"
    )
    o.append(
        f'<g class="{f(0.6)}">'
        + t(PX + 205, PY + 28, "89 pdm_* tools", 12, MUTED, "mono", "middle")
        + "</g>"
    )
    return o


@slide(
    "COVERAGE",
    PURPLE,
    PURPLE_T,
    "The whole API, not a demo",
    "371 tools across 14 areas: nodes, QEMU VMs, LXC containers, storage and backup, cluster and HA, access "
    "control, firewall, disks, Ceph, ACME, SDN, notifications, pools and appliances.",
)
def v_tools(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.1)}">'
        + t(PX + PW / 2, PY + 70, "371", 58, PURPLE_T, anchor="middle", weight=800)
        + t(PX + PW / 2, PY + 94, "tools", 13, MUTED, anchor="middle")
        + "</g>"
    )
    areas = [
        "nodes",
        "QEMU VMs",
        "LXC",
        "storage",
        "cluster + HA",
        "access",
        "firewall",
        "disks",
        "Ceph",
        "ACME",
        "SDN",
        "notifications",
        "pools",
        "appliances",
    ]
    cols = [ORANGE, BLUE, GREEN, PURPLE, AMBER, RED, BLUE_T]
    for i, a in enumerate(areas):
        r, c = divmod(i, 4)
        x = PX + 22 + c * 97
        y = PY + 116 + r * 40
        if r == 3:
            x += 97
        col = cols[i % len(cols)]
        o.append(
            f'<g class="{f(0.5 + i * 0.12)}">'
            + f'<rect x="{x}" y="{y}" width="89" height="32" rx="8" fill="{col}" fill-opacity=".16" stroke="{col}" stroke-opacity=".7"/>'
            + t(x + 44.5, y + 21, a, 12, TEXT, anchor="middle", weight=600)
            + "</g>"
        )
    return o


@slide(
    "PROMPTS",
    GREEN,
    GREEN_T,
    "Workflows built in",
    "Five MCP prompts, such as a cluster health check and a snapshot-change-verify routine, plus live "
    "cluster state as MCP resources.",
)
def v_prompts(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.1)}">'
        + box(PX + 20, PY + 18, PW - 40, 30, "#101724", LINE, 8)
        + t(PX + 34, PY + 38, "/mcp__proxmox__", 13, GREEN_T, "mono")
        + "</g>"
    )
    names = [
        ("cluster_health_check", "Cluster health check"),
        ("capacity_report", "Capacity report"),
        ("safe_change", "Snapshot, change, verify"),
        ("investigate_failed_tasks", "Investigate failed tasks"),
        ("decommission_guest", "Decommission a guest"),
    ]
    for i, (n, title) in enumerate(names):
        y = PY + 60 + i * 34
        hi = i == 2
        o.append(
            f'<g class="{f(0.5 + i * 0.25)}">'
            + box(PX + 20, y, PW - 40, 28, "#1a3a2a" if hi else CARD, GREEN if hi else LINE, 7)
            + t(PX + 32, y + 18.5, n, 12, GREEN_T if hi else TEXT, "mono")
            + t(PX + PW - 32, y + 18.5, title, 11.5, MUTED, anchor="end")
            + "</g>"
        )
    c, _ = chip(
        PX + 20, PY + PH - 40, "resource: proxmox://cluster/resources", BLUE, BLUE_T, size=11.5
    )
    o.append(f'<g class="{f(2.4)}">{c}</g>')
    return o


@slide(
    "GUEST AGENT",
    BLUE,
    BLUE_T,
    "Inside your guests too",
    "Run commands through the QEMU guest agent (vm_agent_exec, then vm_agent_exec_status) and read back "
    "the exit code and output.",
)
def v_agent(s, e, f):
    o = [box(PX + 16, PY + 16, PW - 32, PH - 32, "#0b0f18", LINE, 12)]
    for i, c in enumerate([RED, AMBER, GREEN]):
        o.append(
            f'<circle cx="{PX + 34 + i * 16}" cy="{PY + 34}" r="5" fill="{c}" fill-opacity=".8"/>'
        )
    o.append(t(PX + PW / 2, PY + 38, "VM 120 · guest agent", 11, MUTED, "mono", "middle"))
    lines = [
        (0.3, '> vm_agent_exec vmid=120 command="df -h /"', BLUE_T),
        (0.9, '  {"pid": 4211}', MUTED),
        (1.5, "> vm_agent_exec_status vmid=120 pid=4211", BLUE_T),
        (2.1, "  exited: true   exitcode: 0", GREEN_T),
        (2.5, "  Filesystem  Size  Used  Avail  Use%", TEXT),
        (2.7, "  /dev/sda1    32G  9.1G    21G   31%", TEXT),
    ]
    for i, (dt, s_, col) in enumerate(lines):
        o.append(
            f'<g class="{f(dt)}">' + t(PX + 32, PY + 76 + i * 30, s_, 12, col, "mono") + "</g>"
        )
    return o


def shrink(t0, t1, w0, w1, end):
    A.n += 1
    c = f"a{A.n}"
    A.rules.append(
        f"@keyframes {c} {{ 0%,{A.pct(t0)} {{ width: {w0}px; }} {A.pct(t1)},100% {{ width: {w1}px; }} }} "
        f".{c} {{ animation: {c} {A.dur}s infinite; }}"
    )
    return c


@slide(
    "READ-ONLY",
    BLUE,
    BLUE_T,
    "Look but don't touch, with one switch",
    "PROXMOX_READ_ONLY=true refuses every write inside the server, and the client sees only the 151 "
    "read-only tools.",
)
def v_readonly(s, e, f):
    o = []
    o.append(t(PX + 24, PY + 44, "PROXMOX_READ_ONLY", 14, BLUE_T, "mono", weight=700))
    A.n += 1
    k = f"a{A.n}"
    A.rules.append(
        f"@keyframes {k} {{ 0%,{A.pct(s + 0.5)} {{ transform: translateX(0); }} {A.pct(s + 0.8)},100% {{ transform: translateX(22px); }} }} .{k} {{ animation: {k} {A.dur}s infinite; }}"
    )
    A.n += 1
    kb = f"a{A.n}"
    A.rules.append(
        f"@keyframes {kb} {{ 0%,{A.pct(s + 0.5)} {{ fill: #2c3750; }} {A.pct(s + 0.8)},100% {{ fill: {BLUE}; }} }} .{kb} {{ animation: {kb} {A.dur}s infinite; }}"
    )
    o.append(
        f'<rect class="{kb}" x="{PX + PW - 78}" y="{PY + 26}" width="52" height="28" rx="14" fill="#2c3750"/>'
    )
    o.append(f'<circle class="{k}" cx="{PX + PW - 62}" cy="{PY + 40}" r="10" fill="{TEXT}"/>')
    o.append(t(PX + 24, PY + 90, "tools the client sees", 12, MUTED))
    o.append(f'<rect x="{PX + 24}" y="{PY + 100}" width="300" height="18" rx="9" fill="#232c3f"/>')
    o.append(
        f'<rect class="{shrink(s + 0.9, s + 1.8, 300, round(300 * 151 / 371), e)}" x="{PX + 24}" y="{PY + 100}" width="300" height="18" rx="9" fill="{BLUE}"/>'
    )
    o.append(
        f'<g class="{f(0.1, 1.0)}">' + t(PX + 336, PY + 115, "371", 16, TEXT, weight=800) + "</g>"
    )
    o.append(
        f'<g class="{f(1.8)}">'
        + t(PX + 34 + round(300 * 151 / 371), PY + 115, "151", 16, BLUE_T, weight=800)
        + "</g>"
    )
    rows = [
        ("GET", "/nodes/pve1/qemu", True),
        ("POST", "/nodes/pve1/qemu/120/status/stop", False),
        ("DELETE", "/nodes/pve1/qemu/130", False),
    ]
    for i, (m, p, ok) in enumerate(rows):
        y = PY + 160 + i * 36
        mark = check(PX + 28, y - 6) if ok else cross(PX + 28, y - 4)
        o.append(
            f'<g class="{f(2.2 + i * 0.35)}">'
            + mark
            + t(PX + 50, y, m, 12, GREEN_T if ok else RED_T, "mono", weight=700)
            + t(PX + 110, y, p, 12, TEXT if ok else MUTED, "mono")
            + t(
                PX + PW - 22,
                y,
                "passes" if ok else "refused",
                11.5,
                GREEN_T if ok else RED_T,
                anchor="end",
            )
            + "</g>"
        )
    return o


@slide(
    "GUARDRAILS",
    AMBER,
    AMBER_T,
    "Safe writes, protected guests",
    "PROXMOX_NO_DESTRUCTIVE=true hides the 73 tools that delete, stop, wipe or roll back. "
    "PROXMOX_PROTECTED_VMIDS names guests no tool may change.",
)
def v_guard(s, e, f):
    o = []
    o.append(t(PX + 24, PY + 36, "PROXMOX_NO_DESTRUCTIVE=true", 13, AMBER_T, "mono", weight=700))
    for i, n in enumerate(["delete_vm", "stop_vm", "wipe_disk", "rollback_vm_snapshot"]):
        y = PY + 66 + (i // 2) * 32
        x = PX + 24 + (i % 2) * 190
        A.n += 1
        c = f"a{A.n}"
        tt = s + 0.6 + i * 0.25
        A.rules.append(
            f"@keyframes {c} {{ 0%,{A.pct(tt)} {{ opacity: 1; }} {A.pct(tt + 0.3)},100% {{ opacity: .28; }} }} .{c} {{ animation: {c} {A.dur}s infinite; }}"
        )
        o.append(f'<g class="{c}">' + t(x, y, n, 12.5, TEXT, "mono") + "</g>")
        o.append(
            f'<g class="{f(0.7 + i * 0.25)}"><line x1="{x - 2}" y1="{y - 4}" x2="{x + len(n) * 7.7:.0f}" y2="{y - 4}" stroke="{AMBER}" stroke-width="2"/></g>'
        )
    o.append(
        f'<g class="{f(1.7)}">'
        + t(PX + 24, PY + 140, "298 tools left, 73 hidden", 12, MUTED)
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.0)}">'
        + t(PX + 24, PY + 178, "PROXMOX_PROTECTED_VMIDS=100,101", 13, GREEN_T, "mono", weight=700)
        + "</g>"
    )
    guests = [(100, "router", True), (101, "dns", True), (120, "web-01", False), (130, "db", False)]
    for i, (vm, name, prot) in enumerate(guests):
        x = PX + 24 + i * 96
        y = PY + 196
        o.append(
            f'<g class="{f(2.2 + i * 0.12)}">'
            + box(x, y, 86, 56, CARD, GREEN if prot else LINE, 10, 2)
            + t(x + 43, y + 24, str(vm), 15, TEXT, anchor="middle", weight=800)
            + t(x + 43, y + 42, name, 11, MUTED, anchor="middle")
            + "</g>"
        )
        if prot:
            o.append(
                f'<g class="{f(2.8 + i * 0.15)}"><rect x="{x + 60}" y="{y - 8}" width="20" height="16" rx="4" fill="{GREEN}"/><path d="M{x + 64} {y - 8} v-4 a6 6 0 0 1 12 0 v4" fill="none" stroke="{GREEN}" stroke-width="2.2"/></g>'
            )
    return o


@slide(
    "TASKS",
    ORANGE,
    ORANGE_T,
    "Waits for the slow stuff",
    "Clone, migrate, backup and restore take wait:\u00a0true, and wait_for_task follows any task to the end, "
    "with the log when it fails.",
)
def v_wait(s, e, f):
    o = []
    rows = [
        ("clone_vm", "wait: true", 0.3, 1.6, "OK", GREEN, GREEN_T),
        ("wait_for_task", "UPID:pve1:…:vzdump", 1.4, 3.0, "OK", GREEN, GREEN_T),
        ("wait_for_task", "UPID:pve1:…:qmrestore", 2.0, 3.2, "failed: see log", RED, RED_T),
    ]
    for i, (tool, arg, t0, t1, res, col, tcol) in enumerate(rows):
        y = PY + 30 + i * 80
        o.append(
            f'<g class="{f(t0 - 0.2)}">'
            + t(PX + 24, y + 4, tool, 13.5, ORANGE_T, "mono", weight=700)
            + t(PX + 24 + len(tool) * 8.4 + 10, y + 4, arg, 12, MUTED, "mono")
            + "</g>"
        )
        o.append(
            f'<rect x="{PX + 24}" y="{y + 16}" width="280" height="14" rx="7" fill="#232c3f"/>'
        )
        o.append(
            f'<rect class="{A.grow(s + t0, s + t1, 280 if i < 2 else 190, e)}" x="{PX + 24}" y="{y + 16}" width="{280 if i < 2 else 190}" height="14" rx="7" fill="{col}"/>'
        )
        o.append(f'<g class="{f(t1)}">' + t(PX + 318, y + 28, res, 12.5, tcol, weight=700) + "</g>")
    o.append(
        f'<g class="{f(3.3)}">'
        + t(PX + 24, PY + PH - 24, "ERROR: storage 'backup' is not online", 11.5, RED_T, "mono")
        + "</g>"
    )
    return o


@slide(
    "TOOLSETS",
    PURPLE,
    PURPLE_T,
    "Load only what you use",
    "PROXMOX_TOOLSETS=nodes,qemu,lxc,storage cuts the tool list from 371 to 139, and the context it costs by "
    "more than half. Results come back as compact JSON.",
)
def v_toolsets(s, e, f):
    o = []
    o.append(
        t(
            PX + 24,
            PY + 38,
            "PROXMOX_TOOLSETS=nodes,qemu,lxc,storage",
            12.5,
            PURPLE_T,
            "mono",
            weight=700,
        )
    )
    for i, (lab, w0, w1, n0, n1) in enumerate(
        [
            ("tools", 300, round(300 * 139 / 371), "371", "139"),
            ("context", 300, 128, "100%", "less than half"),
        ]
    ):
        y = PY + 84 + i * 72
        o.append(t(PX + 24, y, lab, 12, MUTED))
        o.append(
            f'<rect x="{PX + 24}" y="{y + 10}" width="300" height="20" rx="10" fill="#232c3f"/>'
        )
        o.append(
            f'<rect class="{shrink(s + 0.7 + i * 0.3, s + 1.7 + i * 0.3, w0, w1, e)}" x="{PX + 24}" y="{y + 10}" width="{w0}" height="20" rx="10" fill="{PURPLE}"/>'
        )
        o.append(
            f'<g class="{f(0.1, 0.9 + i * 0.3)}">'
            + t(PX + 334, y + 26, n0, 15, TEXT, weight=800)
            + "</g>"
        )
        o.append(
            f'<g class="{f(1.7 + i * 0.3)}">'
            + t(PX + 34 + w1, y + 26, n1, 15, PURPLE_T, weight=800)
            + "</g>"
        )
    o.append(
        f'<g class="{f(2.5)}">'
        + box(PX + 24, PY + 214, PW - 48, 44, "#101724", LINE, 8)
        + t(
            PX + 36,
            PY + 241,
            '{"vmid":120,"name":"web-01","status":"running"}',
            12,
            GREEN_T,
            "mono",
        )
        + "</g>"
    )
    return o


@slide(
    "ANNOTATIONS",
    GREEN,
    GREEN_T,
    "Labelled for safe approval",
    "Every tool carries MCP readOnlyHint and destructiveHint annotations, so clients can auto-approve reads "
    "and ask before a delete, stop or rollback.",
)
def v_annot(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.2)}">'
        + box(PX + 20, PY + 22, PW - 40, 92, CARD, GREEN, 12)
        + t(PX + 38, PY + 52, "get_vm_status", 14, TEXT, "mono", weight=700)
        + t(PX + 38, PY + 76, "readOnlyHint: true", 12, GREEN_T, "mono")
        + "</g>"
    )
    o.append(
        f'<g class="{f(0.9)}">'
        + chip(PX + 38, PY + 82, "auto-approved", GREEN, GREEN_T, mono=False)[0]
        + check(PX + PW - 52, PY + 64)
        + "</g>"
    )
    o.append(
        f'<g class="{f(1.4)}">'
        + box(PX + 20, PY + 132, PW - 40, 132, CARD, RED, 12)
        + t(PX + 38, PY + 162, "delete_vm", 14, TEXT, "mono", weight=700)
        + t(PX + 38, PY + 186, "destructiveHint: true", 12, RED_T, "mono")
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.1)}">'
        + t(PX + 38, PY + 218, "Allow delete_vm on VM 130?", 13, AMBER_T, weight=700)
        + box(PX + 38, PY + 228, 70, 26, AMBER, AMBER, 8)
        + t(PX + 73, PY + 246, "Allow", 12, "#1a1300", anchor="middle", weight=700)
        + box(PX + 116, PY + 228, 70, 26, "#232c3f", LINE, 8)
        + t(PX + 151, PY + 246, "Deny", 12, TEXT, anchor="middle", weight=700)
        + "</g>"
    )
    return o


@slide(
    "PROTOCOL",
    BLUE,
    BLUE_T,
    "Current protocol, old clients welcome",
    "Built on MCP SDK 2: clients on the stateless 2026-07-28 protocol and on every handshake version back to "
    "2024-11-05 connect. Failed calls are flagged as errors, so clients show them as failures.",
)
def v_proto(s, e, f):
    o = []
    vers = [
        ("2026-07-28", "stateless"),
        ("2025-11-25", "handshake"),
        ("2025-06-18", "handshake"),
        ("2025-03-26", "handshake"),
        ("2024-11-05", "handshake"),
    ]
    for i, (v, kind) in enumerate(vers):
        y = PY + 24 + i * 38
        hi = i == 0
        o.append(
            f'<g class="{f(0.2 + i * 0.3)}">'
            + box(PX + 20, y, 250, 30, "#14304a" if hi else CARD, BLUE if hi else LINE, 8)
            + t(PX + 34, y + 20, v, 13, BLUE_T if hi else TEXT, "mono", weight=700)
            + t(PX + 256, y + 20, kind, 11.5, MUTED, anchor="end")
            + check(PX + 284, y + 14)
            + t(PX + 304, y + 20, "connects", 12, GREEN_T)
            + "</g>"
        )
    o.append(
        f'<g class="{f(2.4)}">'
        + box(PX + 20, PY + 222, PW - 40, 44, "#2a1519", RED, 8)
        + t(PX + 34, PY + 249, "isError: true", 13, RED_T, "mono", weight=700)
        + t(PX + PW - 34, PY + 249, "shown as a failure", 12, MUTED, anchor="end")
        + "</g>"
    )
    return o


@slide(
    "AUTH",
    ORANGE,
    ORANGE_T,
    "API tokens or passwords",
    "Tokens are recommended; pair them with a PVEAuditor role for monitoring.",
)
def v_auth(s, e, f):
    o = []
    cy = PY + 90
    o.append(
        f'<g class="{f(0.2)}"><circle cx="{PX + 58}" cy="{cy}" r="20" fill="none" stroke="{ORANGE}" stroke-width="5"/><path d="M{PX + 78} {cy} h58 m-14 0 v14 m-16 -14 v10" fill="none" stroke="{ORANGE}" stroke-width="5" stroke-linecap="round"/></g>'
    )
    o.append(
        f'<g class="{f(0.6)}">'
        + t(PX + 160, cy - 6, "root@pam!monitor", 14, ORANGE_T, "mono", weight=700)
        + t(PX + 160, cy + 16, "API token, recommended", 12, MUTED)
        + "</g>"
    )
    o.append(
        f'<g class="{f(1.1)}"><path d="M{PX + 200} {cy + 30} v26" stroke="{LINE}" stroke-width="2"/>'
        + chip(PX + 160, cy + 60, "role: PVEAuditor", GREEN, GREEN_T)[0]
        + t(PX + 160, cy + 106, "monitoring without write access", 12, GREEN_T)
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.0)}">'
        + f'<line x1="{PX + 20}" y1="{PY + PH - 62}" x2="{PX + PW - 20}" y2="{PY + PH - 62}" stroke="{LINE}"/>'
        + t(PX + 24, PY + PH - 34, "or user + password", 13, TEXT, weight=700)
        + t(PX + 24, PY + PH - 14, "a ticket that renews itself", 12, MUTED)
        + "</g>"
    )
    return o


@slide(
    "TRANSPORT",
    BLUE,
    BLUE_T,
    "Local or on the network",
    "Clients spawn it over stdio, or proxmox-mcp-server-http serves it over streamable HTTP. Give each client "
    "its own token and a role: read, operator or admin.",
)
def v_net(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.1)}">'
        + box(PX + 20, PY + 22, 120, 40, CARD, LINE)
        + t(PX + 80, PY + 47, "desktop client", 12, TEXT, anchor="middle")
        + f'<line x1="{PX + 140}" y1="{PY + 42}" x2="{PX + 220}" y2="{PY + 42}" stroke="{LINE}" stroke-width="2"/>'
        + t(PX + 180, PY + 36, "stdio", 11, MUTED, "mono", "middle")
        + box(PX + 220, PY + 22, 184, 40, CARD, ORANGE)
        + t(PX + 312, PY + 47, "proxmox-mcp-server", 12, ORANGE_T, "mono", "middle")
        + "</g>"
    )
    o.append(
        f'<circle class="{A.move(s + 0.5, s + 1.0, 80, 0)}" cx="{PX + 140}" cy="{PY + 42}" r="4" fill="{BLUE}"/>'
    )
    sy = PY + 170
    o.append(
        f'<g class="{f(1.0)}">'
        + box(PX + 230, sy - 26, 174, 52, CARD, ORANGE)
        + t(PX + 317, sy - 4, "proxmox-mcp-", 12, ORANGE_T, "mono", "middle")
        + t(PX + 317, sy + 13, "server-http", 12, ORANGE_T, "mono", "middle")
        + "</g>"
    )
    clients = [
        ("ops", "admin", RED, RED_T),
        ("ci", "operator", AMBER, AMBER_T),
        ("grafana", "read", GREEN, GREEN_T),
    ]
    for i, (n, role, col, tcol) in enumerate(clients):
        y = PY + 96 + i * 58
        o.append(
            f'<g class="{f(1.3 + i * 0.3)}">'
            + box(PX + 20, y, 150, 44, CARD, col)
            + t(PX + 34, y + 19, n, 12.5, TEXT, "mono", weight=700)
            + t(PX + 34, y + 35, f"role: {role}", 11, tcol, "mono")
            + f'<path d="M{PX + 170} {y + 22} C{PX + 200} {y + 22} {PX + 200} {sy} {PX + 230} {sy}" fill="none" stroke="{LINE}" stroke-width="2"/></g>'
        )
        o.append(
            f'<circle class="{A.move(s + 1.8 + i * 0.3, s + 2.4 + i * 0.3, 60, sy - y - 22)}" cx="{PX + 170}" cy="{y + 22}" r="4" fill="{col}"/>'
        )
    o.append(
        f'<g class="{f(2.8)}">'
        + t(PX + 317, sy + 48, "streamable HTTP + bearer token", 11, MUTED, anchor="middle")
        + "</g>"
    )
    return o


@slide(
    "AUDIT",
    GREEN,
    GREEN_T,
    "Every change on the record",
    "PROXMOX_AUDIT_LOG writes one JSON line per write call: who, what, the outcome and the task, with secrets "
    "redacted.",
)
def v_audit(s, e, f):
    o = [box(PX + 16, PY + 16, PW - 32, PH - 32, "#0b0f18", LINE, 12)]
    o.append(t(PX + 32, PY + 42, "audit.jsonl", 11.5, MUTED, "mono"))
    entries = [
        [
            ('{"who":', MUTED),
            ('"ci"', BLUE_T),
            (',"tool":', MUTED),
            ('"clone_vm"', TEXT),
            (",", MUTED),
        ],
        [(' "outcome":', MUTED), ('"ok"', GREEN_T), (',"upid":"UPID:pve1:…"}', MUTED)],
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
    for i, parts in enumerate(entries):
        y = PY + 76 + i * 30 + (i // 2) * 10
        spans = "".join(f'<tspan style="fill:{c}">{escape(p)}</tspan>' for p, c in parts)
        o.append(
            f'<g class="{f(0.4 + (i // 2) * 0.8)}"><text x="{PX + 32}" y="{y}" font-size="12" class="mono">{spans}</text></g>'
        )
    return o


@slide(
    "PACKAGING",
    BLUE,
    BLUE_T,
    "Runs anywhere",
    "Use uv from a clone, or the multi-arch image on ghcr.io.",
)
def v_pkg(s, e, f):
    o = []
    for i, (cmd, dt) in enumerate(
        [
            ("$ uv run proxmox-mcp-server", 0.3),
            ("$ docker pull ghcr.io/ry-ops/proxmox-mcp-server", 1.2),
        ]
    ):
        y = PY + 30 + i * 74
        o.append(
            f'<g class="{f(dt)}">'
            + box(PX + 20, y, PW - 40, 46, "#0b0f18", LINE, 8)
            + t(PX + 34, y + 28, cmd, 12, GREEN_T if i == 0 else BLUE_T, "mono")
            + "</g>"
        )
    x = PX + 20
    for i, a in enumerate(["linux/amd64", "linux/arm64"]):
        c, w = chip(x, PY + 186, a, BLUE, BLUE_T)
        o.append(f'<g class="{f(2.0 + i * 0.25)}">{c}</g>')
        x += w + 10
    o.append(
        f'<g class="{f(2.6)}">'
        + t(PX + 20, PY + 248, "stdio or HTTP, in a clone or a container", 12.5, MUTED)
        + "</g>"
    )
    return o


@slide(
    "SESSIONS",
    GREEN,
    GREEN_T,
    "Long sessions just work",
    "Password logins renew their Proxmox ticket before it expires.",
)
def v_ticket(s, e, f):
    o = []
    cx, cy, r = PX + 130, PY + PH / 2, 70
    circ = 2 * 3.14159 * r
    A.n += 1
    c = f"a{A.n}"
    A.rules.append(
        f"@keyframes {c} {{ 0%,{A.pct(s + 0.2)} {{ stroke-dashoffset: 0; stroke: {GREEN}; }} {A.pct(s + 2.0)} {{ stroke-dashoffset: {circ * 0.85:.1f}; stroke: {AMBER}; }} "
        f"{A.pct(s + 2.5)},100% {{ stroke-dashoffset: 0; stroke: {GREEN}; }} }} .{c} {{ animation: {c} {A.dur}s infinite; }}"
    )
    o.append(
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#232c3f" stroke-width="12"/>'
    )
    o.append(
        f'<circle class="{c}" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{GREEN}" stroke-width="12" stroke-linecap="round" stroke-dasharray="{circ:.1f}" transform="rotate(-90 {cx} {cy})"/>'
    )
    o.append(t(cx, cy - 2, "ticket", 13, MUTED, anchor="middle"))
    o.append(t(cx, cy + 18, "2 h", 16, TEXT, anchor="middle", weight=800))
    o.append(
        f'<g class="{f(1.6, 2.4)}">'
        + t(PX + 230, cy - 20, "about to expire…", 13, AMBER_T, weight=700)
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.3)}">'
        + check(PX + 230, cy - 26)
        + t(PX + 252, cy - 20, "renewed", 14, GREEN_T, weight=700)
        + t(PX + 230, cy + 4, "the session carries on", 12, MUTED)
        + "</g>"
    )
    return o


@slide(
    "A2A",
    PURPLE,
    PURPLE_T,
    "A2A-ready",
    "agent-card.json lists every tool, Proxmox VE and Datacenter Manager, by skill category, for "
    "agent-to-agent discovery.",
)
def v_a2a(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.2)}">'
        + box(PX + 20, PY + 20, 236, PH - 40, "#0b0f18", PURPLE, 10)
        + t(PX + 34, PY + 46, "agent-card.json", 12.5, PURPLE_T, "mono", weight=700)
        + "</g>"
    )
    skills = [
        "node_management",
        "virtual_machine_…",
        "container_management",
        "storage_management",
        "cluster_management",
        "firewall_management",
        "ceph_management",
        "datacenter_manager",
        "… 15 categories",
    ]
    for i, sk in enumerate(skills):
        last = sk.startswith("…")
        o.append(
            f'<g class="{f(0.5 + i * 0.15)}">'
            + t(
                PX + 34,
                PY + 74 + i * 22,
                sk if last else f'"{sk}"',
                11.5,
                MUTED if last else (PURPLE_T if sk == "datacenter_manager" else TEXT),
                "mono",
            )
            + "</g>"
        )
    for i, (n, y) in enumerate([("agent A", PY + 60), ("agent B", PY + 170)]):
        o.append(
            f'<g class="{f(1.8 + i * 0.3)}"><circle cx="{PX + 350}" cy="{y + 24}" r="24" fill="{CARD}" stroke="{BLUE}" stroke-width="2"/>'
            + t(PX + 350, y + 28, n, 11, BLUE_T, anchor="middle")
            + f'<line x1="{PX + 256}" y1="{y + 24}" x2="{PX + 326}" y2="{y + 24}" stroke="{LINE}" stroke-width="2" stroke-dasharray="4 4"/></g>'
        )
        o.append(
            f'<circle class="{A.move(s + 2.3 + i * 0.3, s + 2.9 + i * 0.3, -70, 0)}" cx="{PX + 326}" cy="{y + 24}" r="4" fill="{PURPLE}"/>'
        )
    o.append(
        f'<g class="{f(3.0)}">'
        + t(PX + 350, PY + 140, "discover", 11.5, MUTED, anchor="middle")
        + "</g>"
    )
    return o


@slide(
    "APPLIANCES",
    RED,
    RED_T,
    "Appliances",
    "deploy_fortigate_vm builds a FortiGate-VM from Fortinet's KVM image, with WAN/LAN NICs on the bridges and "
    "VLANs you choose. deploy_cloud_vms builds cluster-ready VMs with your SSH key and a static IP each, ready "
    "for k3s-mcp-server's create_cluster.",
)
def v_appl(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.2)}">'
        + box(PX + 20, PY + 20, 128, 80, CARD, RED, 10)
        + t(PX + 84, PY + 54, "FortiGate-VM", 13, RED_T, anchor="middle", weight=700)
        + t(PX + 84, PY + 74, "KVM image", 11, MUTED, anchor="middle")
        + "</g>"
    )
    for i, (port, br) in enumerate([("port1 WAN", "vmbr0"), ("port2 LAN", "vmbr1 · VLAN 160")]):
        y = PY + 40 + i * 40
        o.append(
            f'<g class="{f(0.7 + i * 0.3)}"><line x1="{PX + 148}" y1="{y}" x2="{PX + 196}" y2="{y}" stroke="{RED}" stroke-width="2"/>'
            + t(PX + 202, y + 4, port, 11.5, TEXT, "mono")
            + t(PX + 278, y + 4, br, 11.5, MUTED, "mono")
            + "</g>"
        )
    o.append(
        f'<g class="{f(1.4)}">'
        + t(PX + 20, PY + 138, "deploy_cloud_vms", 13, ORANGE_T, "mono", weight=700)
        + "</g>"
    )
    for i in range(3):
        x = PX + 20 + i * 92
        o.append(
            f'<g class="{f(1.7 + i * 0.2)}">'
            + box(x, PY + 152, 82, 54, CARD, ORANGE, 9)
            + t(x + 41, PY + 174, f"k3s-{i + 1}", 12, TEXT, "mono", "middle", 700)
            + t(x + 41, PY + 194, f".18{i + 1}", 11.5, ORANGE_T, "mono", "middle")
            + "</g>"
        )
    o.append(
        f'<g class="{f(2.6)}"><path d="M{PX + 300} {PY + 179} h28" stroke="{GREEN}" stroke-width="2.5" marker-end="url(#arr)"/>'
        + box(PX + 334, PY + 156, 70, 46, "#1a3a2a", GREEN, 9)
        + t(PX + 369, PY + 176, "k3s", 12, GREEN_T, anchor="middle", weight=700)
        + t(PX + 369, PY + 192, "cluster", 11, GREEN_T, anchor="middle")
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.9)}">'
        + t(PX + 20, PY + 240, "SSH key + static IP each, then", 12, MUTED)
        + t(PX + 20, PY + 260, "k3s-mcp-server create_cluster", 12, GREEN_T, "mono")
        + "</g>"
    )
    return o


N = len(SLIDES)
DUR = N * D
A.dur = DUR

body = []
body.append(
    f'<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{GREEN}"/></marker>'
    f'<linearGradient id="hl" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset=".55" stop-color="#ff5c8a"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient></defs>'
)
body.append(
    '  <text x="48" y="50" font-size="13" font-weight="800" letter-spacing=".14em" fill="url(#hl)" style="fill:url(#hl)">HIGHLIGHTS</text>'
)
body.append('  <text x="172" y="50" font-size="13" class="muted">proxmox-mcp-server</text>')
body.append(f'  <line x1="48" y1="66" x2="{W - 40}" y2="66" stroke="{LINE}"/>')
body.append(
    f'  <rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" rx="16" fill="{PANEL}" stroke="{LINE}"/>'
)
# progress track + dots
DOT0 = W / 2 - (N - 1) * 9
for i in range(N):
    body.append(f'  <circle cx="{DOT0 + i * 18:.1f}" cy="{H - 28}" r="3.5" fill="{LINE}"/>')
A.n += 1
pc = f"a{A.n}"
A.rules.append(
    f"@keyframes {pc} {{ 0% {{ width: 0; }} 100% {{ width: {W - 88}px; }} }} .{pc} {{ animation: {pc} {DUR}s linear infinite; }}"
)
body.append(f'  <rect x="44" y="{H - 6}" width="{W - 88}" height="3" rx="1.5" fill="#1d2536"/>')
body.append(
    f'  <rect class="{pc}" x="44" y="{H - 6}" width="0" height="3" rx="1.5" fill="url(#hl)"/>'
)

for i, (kicker, col, tcol, title, text, fn) in enumerate(SLIDES):
    s, e = i * D, (i + 1) * D - 0.45
    A.n += 1
    sc = f"a{A.n}"
    first = i == 0
    if first:
        A.rules.append(
            f"@keyframes {sc} {{ 0% {{ opacity: 0; transform: translateX(24px); }} {A.pct(0.4)},{A.pct(e)} {{ opacity: 1; transform: translateX(0); }} "
            f"{A.pct(e + 0.4)},100% {{ opacity: 0; transform: translateX(-24px); }} }} .{sc} {{ animation: {sc} {DUR}s infinite; }}"
        )
    else:
        A.rules.append(
            f"@keyframes {sc} {{ 0%,{A.pct(s - 0.3)} {{ opacity: 0; transform: translateX(24px); }} {A.pct(s + 0.1)},{A.pct(e)} {{ opacity: 1; transform: translateX(0); }} "
            f"{A.pct(e + 0.4)},100% {{ opacity: 0; transform: translateX(-24px); }} }} .{sc} {{ animation: {sc} {DUR}s infinite; }}"
        )

    def f(dt, until=None, _s=s, _e=e):
        return A.fade(_s + dt, _s + until if until is not None else _e - 0.05, rise=6, ease=0.3)

    g = [f'  <g class="{sc}" opacity="{1 if first else 0}">']
    g.append(
        f'    <text x="{W - 40}" y="50" font-size="13" text-anchor="end" class="mono muted">{i + 1:02d} / {N}</text>'
    )
    g.append(
        f'    <rect x="48" y="{PY + 6}" width="{len(kicker) * 9.2 + 26:.0f}" height="26" rx="13" fill="{col}" fill-opacity=".15" stroke="{col}" stroke-opacity=".7"/>'
    )
    g.append(
        f'    <text x="61" y="{PY + 23.5}" font-size="12" font-weight="800" letter-spacing=".1em" style="fill:{tcol}">{escape(kicker)}</text>'
    )
    ty = PY + 76
    tl = wrap(title, 22)
    for j, ln in enumerate(tl):
        g.append(
            f'    <text x="48" y="{ty + j * 36}" font-size="30" font-weight="800">{escape(ln)}</text>'
        )
    by = ty + (len(tl) - 1) * 36 + 40
    for j, ln in enumerate(wrap(text, 50)):
        g.append(
            f'    <text x="48" y="{by + j * 23}" font-size="15.5" class="muted">{escape(ln)}</text>'
        )
    g.append(f'    <circle cx="{DOT0 + i * 18:.1f}" cy="{H - 28}" r="5" fill="{col}"/>')
    for el in fn(s, e, f):
        g.append("    " + el)
    g.append("  </g>")
    body.append("\n".join(g))

title = "Highlights of proxmox-mcp-server"
desc = escape(
    "A slide deck with one slide per highlight: "
    + "; ".join(f"{i + 1}. {s[3]}" for i, s in enumerate(SLIDES))
    + "."
)
out = svg(W, H, title, desc, A.style(), "\n".join(body))
open(sys.argv[1] if len(sys.argv) > 1 else "highlights.svg", "w").write(out)
