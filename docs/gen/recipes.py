"""Handy recipes as a slide deck: which tools to chain for common jobs."""

from __future__ import annotations

import sys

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
)
from deck import AMBER_T, PH, PW, PX, PY, box, check, slide, t

dk.reset()


def chain(s, f, steps, note=None, col=BLUE, tcol=BLUE_T):
    """Numbered tool cards down the panel, joined by a line a dot travels along."""
    o = []
    n = len(steps)
    room = PH - 40 - (34 if note else 0)
    gap = min(58, room // n)
    h = min(40, gap - 8)
    top = PY + 20 + (room - ((n - 1) * gap + h)) // 2
    x0, w = PX + 24, PW - 48
    if n > 1:
        o.append(
            f'<line x1="{x0 + 22}" y1="{top + h / 2}" x2="{x0 + 22}" y2="{top + (n - 1) * gap + h / 2}" stroke="{LINE}" stroke-width="2"/>'
        )
    for i, st in enumerate(steps):
        tool, hint = st if isinstance(st, tuple) else (st, "")
        y = top + i * gap
        cy = y + h / 2
        o.append(
            f'<g class="{f(0.25 + i * 0.35)}">'
            + box(x0, y, w, h, CARD, col, 10)
            + f'<circle cx="{x0 + 22}" cy="{cy}" r="11" fill="{col}" fill-opacity=".22" stroke="{col}"/>'
            + t(x0 + 22, cy + 4.5, str(i + 1), 12, tcol, anchor="middle", weight=800)
            + t(x0 + 44, cy + 4.5, tool, 13, tcol, "mono", weight=700)
            + (t(x0 + w - 14, cy + 4, hint, 11.5, MUTED, anchor="end") if hint else "")
            + "</g>"
        )
    if n > 1:
        o.append(
            f'<circle class="{dk.A.move(s + 0.4, s + 0.4 + n * 0.35, 0, (n - 1) * gap)}" cx="{x0 + 22}" cy="{top + h / 2}" r="5" fill="{tcol}"/>'
        )
    if note:
        o.append(
            f'<g class="{f(0.6 + n * 0.35)}">'
            + check(x0, PY + PH - 34)
            + t(x0 + 20, PY + PH - 28, note, 12.5, GREEN_T, weight=700)
            + "</g>"
        )
    return o


R = [
    (
        "INVENTORY",
        BLUE,
        BLUE_T,
        "What do I have?",
        "List nodes, every guest and storage across the cluster in a few read-only calls.",
        ["list_nodes", "get_cluster_resources", "list_vms", "list_containers", "list_storage"],
        "all read-only",
    ),
    (
        "MAP THE LAB",
        PURPLE,
        PURPLE_T,
        "Map the lab",
        "get_cluster_topology returns hosts, bonds, bridges, VLANs, VNets, guest NICs and disks, and storage as one graph, or a Mermaid diagram with format: mermaid.",
        [("get_cluster_topology", ""), ("format: mermaid", "a diagram instead of JSON")],
        "one call, the whole lab",
    ),
    (
        "VM LIFECYCLE",
        ORANGE,
        ORANGE_T,
        "VM lifecycle",
        "Create, clone, start, shut down, reboot, stop and migrate VMs.",
        ["create_vm", "clone_vm", "start_vm", "shutdown_vm", "reboot_vm", "migrate_vm"],
        None,
    ),
    (
        "DISK IMAGES",
        BLUE,
        BLUE_T,
        "Boot from a disk image",
        "Download an image with content=import, then create a VM that imports it as its disk, or import it into an existing VM.",
        [
            ("download_url_to_storage", "content=import"),
            ("create_vm", "scsi0=…,import-from=…"),
            ("import_vm_disk", "or into an existing VM"),
        ],
        None,
    ),
    (
        "UPDATES",
        GREEN,
        GREEN_T,
        "Updates and kernels",
        "See which kernel is installed and running, compare package versions, refresh the index, list pending updates, history and repositories.",
        [
            ("get_node_kernel", "is 7.3 installed, and running?"),
            "get_node_apt_versions",
            "refresh_node_apt_index",
            "get_node_apt_update",
            "get_node_apt_history",
            "get_node_apt_repositories",
        ],
        None,
    ),
    (
        "HIGH AVAILABILITY",
        RED,
        RED_T,
        "High availability",
        "Keep guests on chosen nodes, together or apart, move HA resources, and put a node into maintenance.",
        [
            ("list_ha_rules", ""),
            ("create_ha_rule", "together, apart, or on chosen nodes"),
            "migrate_ha_resource",
            "set_node_maintenance",
            "get_ha_manager_status",
        ],
        None,
    ),
    (
        "SNAPSHOTS",
        AMBER,
        AMBER_T,
        "Snapshots",
        "Take a snapshot, list them, roll back, and clean up.",
        ["create_vm_snapshot", "list_vm_snapshots", "rollback_vm_snapshot", "delete_vm_snapshot"],
        None,
    ),
    (
        "MONITORING",
        GREEN,
        GREEN_T,
        "Monitoring",
        "Node and guest status, RRD metrics over time, and storage use.",
        ["get_node_status", "get_vm_status", "get_vm_rrddata", "get_node_storage_status"],
        "all read-only",
    ),
    (
        "TASKS",
        ORANGE,
        ORANGE_T,
        "Tasks",
        "Find running and recent tasks across the cluster or on a node, check one, and read its log.",
        ["list_cluster_tasks", "list_node_tasks", "get_task_status", "get_task_log"],
        None,
    ),
    (
        "GUEST AGENT",
        BLUE,
        BLUE_T,
        "Run a command in a guest",
        "vm_agent_exec starts the command and returns a PID; vm_agent_exec_status gives the exit code and output.",
        [("vm_agent_exec", "returns a PID"), ("vm_agent_exec_status", "exit code and output")],
        None,
    ),
    (
        "CLUSTER NODES",
        PURPLE,
        PURPLE_T,
        "Build cluster nodes",
        "Download a cloud image with content=import, build VMs from it with deploy_cloud_vms, and hand the IPs to k3s-mcp-server's create_cluster.",
        [
            ("download_url_to_storage", "content=import"),
            ("deploy_cloud_vms", "SSH key, static IP each"),
            ("create_cluster", "k3s-mcp-server"),
        ],
        None,
    ),
]

for kicker, col, tcol, title, text, steps, note in R:
    slide(kicker, col, tcol, title, text)(
        lambda s, e, f, _st=steps, _n=note, _c=col, _t=tcol: chain(s, f, _st, _n, _c, _t)
    )

dk.render(
    "RECIPES",
    "Handy recipes: which tools to use for common jobs",
    "A slide deck of tool recipes:",
    sys.argv[1] if len(sys.argv) > 1 else "recipes.svg",
)
