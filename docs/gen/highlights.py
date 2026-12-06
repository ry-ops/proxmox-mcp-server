"""Highlights tour: one animated slide each for the features the other README scenes don't show."""

from __future__ import annotations

import os
import sys

import counts as C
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
from deck import AMBER_T, PH, PW, PX, PY, box, check, chip, shrink, slide, t

dk.reset()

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
    f"Point it at Proxmox Datacenter Manager and {C.PDM} tools reach every Proxmox VE cluster and Backup Server it "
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
        f'<circle class="{dk.A.move(s + 0.6, s + 1.0, 30, 0)}" cx="{PX + 120}" cy="{cy}" r="4" fill="{ORANGE}"/>'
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
            f'<circle class="{dk.A.move(s + 1.2 + i * 0.12, s + 1.7 + i * 0.12, 26, y + 22 - cy)}" cx="{PX + 260}" cy="{cy}" r="4" fill="{BLUE}"/>'
        )
    # migrate pve-lab -> pve-prod
    o.append(
        f'<g class="{f(2.4)}"><path d="M{PX + 394} {PY + 110} C{PX + 412} {PY + 96} {PX + 412} {PY + 66} {PX + 394} {PY + 52}" fill="none" stroke="{PURPLE}" stroke-width="2" stroke-dasharray="4 4"/></g>'
    )
    o.append(
        f'<rect class="{dk.A.move(s + 2.6, s + 3.4, 0, -58)}" x="{PX + 401}" y="{PY + 76}" style="display:none" width="12" height="10" rx="2" fill="{PURPLE}"/>'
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
        + t(PX + 205, PY + 28, f"{C.PDM} pdm_* tools", 12, MUTED, "mono", "middle")
        + "</g>"
    )
    return o


@slide(
    "COVERAGE",
    PURPLE,
    PURPLE_T,
    "The whole API, not a demo",
    f"{C.PVE} tools across {C.AREAS} areas: nodes, QEMU VMs, LXC containers, storage and backup, cluster and HA, access "
    "control, firewall, disks, Ceph, ACME, SDN, notifications, pools and appliances.",
)
def v_tools(s, e, f):
    o = []
    o.append(
        f'<g class="{f(0.1)}">'
        + t(PX + PW / 2, PY + 70, str(C.PVE), 58, PURPLE_T, anchor="middle", weight=800)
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
            f'<rect class="{dk.A.grow(s + t0, s + t1, 280 if i < 2 else 190, e)}" x="{PX + 24}" y="{y + 16}" width="{280 if i < 2 else 190}" height="14" rx="7" fill="{col}"/>'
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
    f"PROXMOX_TOOLSETS=nodes,qemu,lxc,storage cuts the tool list from {C.PVE} to {C.STARTER}, and the context it costs by "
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
            ("tools", 300, round(300 * C.STARTER / C.PVE), str(C.PVE), str(C.STARTER)),
            ("context", 300, 128, "100%", "less than half"),
        ]
    ):
        y = PY + 84 + i * 72
        o.append(t(PX + 24, y, lab, 12, MUTED))
        o.append(
            f'<rect x="{PX + 24}" y="{y + 10}" width="300" height="20" rx="10" fill="#232c3f"/>'
        )
        o.append(
            f'<rect class="{shrink(s + 0.7 + i * 0.3, s + 1.7 + i * 0.3, w0, w1)}" x="{PX + 24}" y="{y + 10}" width="{w0}" height="20" rx="10" fill="{PURPLE}"/>'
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
        f'<circle class="{dk.A.move(s + 0.5, s + 1.0, 80, 0)}" cx="{PX + 140}" cy="{PY + 42}" r="4" fill="{BLUE}"/>'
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
            f'<circle class="{dk.A.move(s + 1.8 + i * 0.3, s + 2.4 + i * 0.3, 60, sy - y - 22)}" cx="{PX + 170}" cy="{y + 22}" r="4" fill="{col}"/>'
        )
    o.append(
        f'<g class="{f(2.8)}">'
        + t(PX + 317, sy + 48, "streamable HTTP + bearer token", 11, MUTED, anchor="middle")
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
            f'<circle class="{dk.A.move(s + 2.3 + i * 0.3, s + 2.9 + i * 0.3, -70, 0)}" cx="{PX + 326}" cy="{y + 24}" r="4" fill="{PURPLE}"/>'
        )
    o.append(
        f'<g class="{f(3.0)}">'
        + t(PX + 350, PY + 140, "discover", 11.5, MUTED, anchor="middle")
        + "</g>"
    )
    return o


dk.render(
    "HIGHLIGHTS",
    "Highlights of proxmox-mcp-server",
    "A slide deck with one slide per highlight:",
    sys.argv[1] if len(sys.argv) > 1 else "highlights.svg",
)

# Phone versions of the README's one-off scenes, drawn from the matching slide.
dk.render_cards(
    {
        "DEPLOY": "deploy-narrow.svg",
        "PDM": "pdm-narrow.svg",
        "PROMPTS": "prompts-narrow.svg",
        "TASKS": "wait-narrow.svg",
        "TRANSPORT": "http-roles-narrow.svg",
        "COVERAGE": "tools-narrow.svg",
    },
    os.path.dirname(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "highlights.svg")),
)
