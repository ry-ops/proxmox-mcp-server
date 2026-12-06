"""Talk to your cluster: four questions, the tools each one runs, and what comes back.

Each beat: a question, the tool calls it makes (with their read-only or destructive label),
and the answer drawn on the right (or below, in the narrow layout).
"""

from __future__ import annotations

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
from scene import SceneAnim, box, check, cross, g, t, tw, write_pair

SECS = 5.5
SAY = [
    "db-01 on pve1 uses the most: 14.2 GB.",
    "Root is 71% full on VM 120.",
    "One backup failed: nas is full.",
    "Here's your lab as a diagram.",
]
BEATS = [
    ("Which guests use the most memory?", [("get_cluster_resources", "type=vm", "read")], "memory"),
    (
        "Run df -h / inside VM 120",
        [("vm_agent_exec", 'command="df" args=["-h","/"]', "destructive"), ("vm_agent_exec_status", "pid=4242", "read")],
        "df",
    ),
    ("What failed overnight?", [("list_cluster_tasks", "", "read"), ("get_task_log", "upid=…vzdump:118…", "read")], "tasks"),
    ("Draw my lab as a diagram", [("get_cluster_topology", "format=mermaid", "read")], "topology"),
]
TABS = ["memory", "guest exec", "failures", "topology"]
DUR = SECS * len(BEATS)


def label(kind):
    return ("READ-ONLY", GREEN_T) if kind == "read" else ("DESTRUCTIVE", RED_T)


def result(A, kind, x, y, w, h, t0, t1, rm):
    o = [box(x, y, w, h, "#0b0f18", LINE, 12)]
    f = lambda dt: A.fade(t0 + dt, t1, rm=rm)  # noqa: E731
    if kind == "memory":
        o.append(t(x + 18, y + 30, "TOP MEMORY · all nodes", 11.5, MUTED, weight=800))
        rows = [("db-01", "pve1", 14.2), ("docker", "pve1", 11.8), ("web-02", "pve2", 7.6), ("k3s-1", "pve3", 4.1)]
        bw = w - 190
        for i, (n, node, gb) in enumerate(rows):
            ry = y + 62 + i * 34
            o.append(
                g(
                    f(0.3 + i * 0.25),
                    t(x + 18, ry, n, 14, TEXT, "mono", weight=700),
                    t(x + 92, ry, node, 12, MUTED, "mono"),
                    f'<rect x="{x + 140}" y="{ry - 12}" width="{bw * gb / 16:.0f}" height="14" rx="4" fill="{ORANGE if i == 0 else BLUE}" fill-opacity=".8"/>',
                    t(x + 148 + bw * gb / 16, ry, f"{gb} GB", 12.5, TEXT, "mono"),
                )
            )
    elif kind == "df":
        o.append(t(x + 18, y + 30, "OUTPUT · VM 120 · via QEMU guest agent", 11.5, MUTED, weight=800))
        lines = [
            ("Filesystem  Size  Used Avail Use% Mounted on", MUTED),
            ("/dev/sda1    32G   22G  9.1G  71% /", TEXT),
        ]
        for i, (s, col) in enumerate(lines):
            o.append(g(f(0.6 + i * 0.3), t(x + 18, y + 64 + i * 26, s, 13, col, "mono")))
        o.append(g(f(1.4), t(x + 18, y + 136, "exit code 0", 13, GREEN_T, "mono", weight=700)))
        o.append(g(f(1.8), t(x + 18, y + 168, "71% used: resize_vm_disk can grow it.", 13.5, TEXT)))
    elif kind == "tasks":
        o.append(t(x + 18, y + 30, "FAILED TASKS · last 12 h", 11.5, MUTED, weight=800))
        o.append(
            g(
                f(0.4),
                cross(x + 20, y + 64, RED),
                t(x + 40, y + 68, "vzdump 118  ·  02:00  ·  pve2", 13.5, TEXT, "mono", weight=700),
            )
        )
        o.append(g(f(0.9), t(x + 40, y + 96, "TASK ERROR: storage 'nas' is full", 13, RED_T, "mono")))
        o.append(g(f(1.4), check(x + 20, y + 128, GREEN), t(x + 40, y + 132, "11 other tasks OK", 13.5, TEXT)))
        o.append(g(f(1.9), t(x + 18, y + 170, "Prune old backups on nas, then rerun.", 13.5, AMBER)))
    else:
        o.append(t(x + 18, y + 30, "TOPOLOGY · rendered from mermaid", 11.5, MUTED, weight=800))
        cx = x + w / 2
        nodes = [(cx - w * 0.3, "pve1"), (cx, "pve2"), (cx + w * 0.3, "pve3")]
        o.append(g(f(0.3), box(cx - 70, y + 46, 140, 32, PANEL, PURPLE, 8), t(cx, y + 67, "cluster: lab", 13, PURPLE_T, "mono", "middle", 700)))
        for i, (nx, n) in enumerate(nodes):
            o.append(
                g(
                    f(0.6 + i * 0.2),
                    f'<line x1="{cx}" y1="{y + 78}" x2="{nx}" y2="{y + 104}" stroke="{LINE}" stroke-width="2"/>',
                    box(nx - 40, y + 104, 80, 30, CARD, BLUE, 8),
                    t(nx, y + 124, n, 13, BLUE_T, "mono", "middle", 700),
                    f'<line x1="{nx}" y1="{y + 134}" x2="{nx}" y2="{y + 150}" stroke="{LINE}" stroke-width="2"/>',
                    box(nx - 40, y + 150, 80, 24, CARD, LINE, 6),
                    t(nx, y + 167, ["db-01 · 104", "web-02", "k3s-1"][i], 11, TEXT, "mono", "middle"),
                )
            )
        o.append(g(f(1.6), t(cx, y + h - 16, "vmbr1 · VLAN 150 · storage nas", 12, MUTED, "mono", "middle")))
    return o


def convo(A, i, x, y, w, t0, t1, rm):
    q, calls, _ = BEATS[i]
    o = []
    bw = tw(q, 15) + 32
    o.append(g(A.fade(t0, t1, rm=rm), box(x + w - bw, y, bw, 36, "#2a3550", "#3a4868", 18), t(x + w - bw + 16, y + 23, q, 15)))
    for j, (name, args, kind) in enumerate(calls):
        lab, lcol = label(kind)
        cy = y + 54 + j * 40
        col, tcol = (ORANGE, ORANGE_T) if kind != "read" else (BLUE, BLUE_T)
        rw = w
        room = rw - 36 - tw(name, 13.5, True) - tw(lab, 9.5) * 1.35 - 24  # caps run wide
        shown = args if tw(args, 12, True) <= room else ""
        o.append(
            g(
                A.fade(t0 + 0.6 + j * 0.5, t1, rm=rm),
                box(x, cy, rw, 32, CARD, col, 9),
                t(x + 12, cy + 21, name, 13.5, tcol, "mono", weight=700),
                t(x + 18 + tw(name, 13.5, True), cy + 21, shown, 12, MUTED, "mono"),
                t(x + rw - 12, cy + 20, lab, 9.5, lcol, anchor="end", weight=800, extra=' letter-spacing=".05em"'),
            )
        )
    sy = y + 54 + len(calls) * 40 + 26
    o.append(g(A.fade(t0 + 1.6, t1, rm=rm), t(x, sy, SAY[i], 15.5, GREEN_T, weight=700)))
    return o


def tabs(A, x, y, w):
    o = []
    tw_ = w / len(TABS)
    for i, s in enumerate(TABS):
        cx = x + i * tw_ + tw_ / 2
        o.append(f'<rect x="{x + i * tw_ + 6:g}" y="{y}" width="{tw_ - 12:g}" height="4" rx="2" fill="{LINE}"/>')
        o.append(g(A.fade(i * SECS, (i + 1) * SECS - 0.3, rise=0, rm="show" if i == 0 else "hide"),
                   f'<rect x="{x + i * tw_ + 6:g}" y="{y}" width="{tw_ - 12:g}" height="4" rx="2" fill="url(#hl)"/>'))
        o.append(t(cx, y + 24, s, 12.5, MUTED, anchor="middle", weight=600))
    return o


def build(narrow: bool):
    A = SceneAnim(DUR)
    o = []
    if not narrow:
        W, H = 960, 470
        o.append(t(40, 60, "Talk to your cluster", 30, TEXT, weight=800))
        o.append(t(40, 90, "Plain English in. The right Proxmox API calls out, labelled read-only or destructive.", 16, MUTED))
        cx, cy, cw = 40, 124, 470
        rx, ry, rw, rh = 540, 118, 390, 236
        ty = 404
    else:
        W, H = 480, 690
        o.append(t(28, 56, "Talk to your cluster", 28, TEXT, weight=800))
        o.append(t(28, 86, "Plain English in. The right Proxmox", 16, MUTED))
        o.append(t(28, 108, "API calls out, labelled for approval.", 16, MUTED))
        cx, cy, cw = 28, 136, 424
        rx, ry, rw, rh = 28, 340, 424, 236
        ty = 618
    for i, (_, _, kind) in enumerate(BEATS):
        t0, t1 = i * SECS + 0.2, (i + 1) * SECS - 0.35
        rm = "show" if i == 0 else "hide"
        o += convo(A, i, cx, cy, cw, t0, t1, rm)
        o.append(g(A.fade(t0 + 1.0, t1, rm=rm), *result(A, kind, rx, ry, rw, rh, t0 + 1.0, t1, rm)))
    o += tabs(A, cx if narrow else 40, ty, (W - 56) if narrow else 880)
    title = "Talk to your Proxmox cluster in plain English"
    desc = (
        "Four questions and the tools that answer them. Which guests use the most memory: get_cluster_resources, "
        "read-only, lists db-01 at 14.2 GB first. Run df -h / inside VM 120: vm_agent_exec with command df and args "
        "-h and /, labelled destructive, then vm_agent_exec_status, read-only, shows 71% used. What failed overnight: "
        "list_cluster_tasks and get_task_log find a vzdump backup of 118 that failed because storage nas is full. "
        "Draw my lab: get_cluster_topology with format mermaid draws the cluster, its three nodes and their guests."
    )
    return W, H, title, desc, A.style(), "\n".join("  " + x for x in o)


if __name__ == "__main__":
    write_pair(build)
