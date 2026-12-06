"""Tile map of the tools by toolset, with counts read from agent-card.json."""

from __future__ import annotations

import sys
from html import escape

import counts as C
from common import AMBER, BLUE, GREEN, ORANGE, ORANGE_T, PURPLE, svg

PINK = "#ff5c8a"
CAT_SET = {
    "node_management": "nodes", "cluster_management": "cluster", "virtual_machine_management": "qemu",
    "access_control": "access", "ceph_management": "ceph", "firewall_management": "firewall",
    "container_management": "lxc", "notification_management": "notifications", "disk_management": "disks",
    "certificate_management": "acme", "sdn_management": "sdn", "storage_management": "storage",
    "appliances": "appliances", "pool_management": "pools",
}  # fmt: skip
COUNT = {cat: C.PER_SET[ts] for cat, ts in CAT_SET.items()}

# (category, label, toolset, colour, example tools), largest first within each row
ROWS = [
    (
        104,
        [
            ("node_management", "Nodes", "nodes", BLUE, ["get_node_status", "get_node_kernel"]),
            (
                "cluster_management",
                "Cluster & HA",
                "cluster",
                PURPLE,
                ["get_cluster_resources", "create_ha_rule"],
            ),
            (
                "virtual_machine_management",
                "QEMU VMs",
                "qemu",
                ORANGE,
                ["clone_vm", "migrate_vm", "vm_agent_exec"],
            ),
        ],
    ),
    (
        90,
        [
            (
                "access_control",
                "Access control",
                "access",
                GREEN,
                ["create_user_token", "update_acl"],
            ),
            ("ceph_management", "Ceph", "ceph", PINK, ["list_ceph_osds", "create_ceph_pool"]),
            ("firewall_management", "Firewall", "firewall", AMBER, ["add_cluster_firewall_rule"]),
        ],
    ),
    (
        80,
        [
            (
                "container_management",
                "LXC containers",
                "lxc",
                BLUE,
                ["start_container", "migrate_container"],
            ),
            (
                "notification_management",
                "Notifications",
                "notifications",
                PURPLE,
                ["create_gotify_endpoint"],
            ),
            ("disk_management", "Disks", "disks", GREEN, ["get_disk_smart"]),
            ("certificate_management", "ACME & certs", "acme", PINK, ["order_node_acme_cert"]),
        ],
    ),
    (
        64,
        [
            ("sdn_management", "SDN", "sdn", AMBER, ["apply_sdn"]),
            ("storage_management", "Storage & backup", "storage", ORANGE, ["backup_vm"]),
            ("appliances", "Appliances", "appliances", PINK, ["deploy_kali_vm"]),
            ("pool_management", "Pools", "pools", BLUE, ["create_pool"]),
        ],
    ),
]
KEEP = {"nodes", "qemu", "lxc", "storage"}
TOTAL = C.PVE
SUBSET = C.STARTER
assert TOTAL == sum(COUNT.values()) + C.CORE and len(COUNT) == C.AREAS
DUR = 12.0

rules = []
tiles = []
x0, width, gap, y = 30, 900, 6, 112
n = 0
for h, row in ROWS:
    total = sum(COUNT[c] for c, *_ in row)
    avail = width - gap * (len(row) - 1)
    x = x0
    for j, (cat, label, ts, col, examples) in enumerate(row):
        w = round(avail * COUNT[cat] / total) if j < len(row) - 1 else x0 + width - x
        a, b = 2.5 + n * 2.9167, 5.83 + n * 2.9167
        rules.append(
            f"@keyframes t{n} {{ 0%,{a:.2f}% {{ opacity: 0; transform: scale(.85); }} {b:.2f}%,94% {{ opacity: 1; transform: scale(1); }} "
            f"100% {{ opacity: 0; transform: scale(1); }} }} .t{n} {{ animation: t{n} {DUR}s infinite; transform-box: fill-box; transform-origin: center; }}"
        )
        big = h >= 80
        ty = y + (26 if big else 23)
        ex_lines = examples if big else examples[:1]
        ex = "".join(
            f'<text x="{x + 14}" y="{y + h - 12 - k * 15}" font-size="11" class="mono" style="fill:{col}" opacity=".85">{escape(e)}</text>'
            for k, e in enumerate(reversed(ex_lines))
            if w > len(e) * 6.7 + 20
        )
        g = (
            f'  <g class="t{n}">\n'
            f'    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-opacity=".7"/>\n'
            f'    <text x="{x + 14}" y="{ty}" font-size="15" font-weight="700">{escape(label)}</text>\n'
            f'    <text x="{x + w - 12}" y="{ty + 1}" text-anchor="end" font-size="20" font-weight="800" style="fill:{col}">{COUNT[cat]}</text>\n'
            f'    <text x="{x + w - 12}" y="{ty + (16 if big else 13)}" text-anchor="end" font-size="10" class="mono muted">{ts}</text>\n'
            f"    {ex}\n  </g>"
        )
        tiles.append(g if ts in KEEP else f'  <g class="dim">{g.strip()}</g>')
        x += w + gap
        n += 1
    y += h + gap

extra = (
    "\n    ".join(rules)
    + """
    .sweep { animation: sweep 12s ease-in-out infinite; }
    @keyframes sweep { 0%,44% { transform: translateX(-300px); } 58%,100% { transform: translateX(1000px); } }
    .dim { animation: dim 12s infinite; }
    @keyframes dim { 0%,60% { opacity: 1; } 64%,88% { opacity: .15; } 92%,100% { opacity: 1; } }
    .alt { opacity: 0; }
    .sa { animation: sa 12s infinite; }
    @keyframes sa { 0%,60% { opacity: 1; } 63%,89% { opacity: 0; } 92%,100% { opacity: 1; } }
    .sb { animation: sb 12s infinite; }
    @keyframes sb { 0%,61% { opacity: 0; } 64%,88% { opacity: 1; } 91%,100% { opacity: 0; } }"""
)
style = f"""<style>
    text {{ font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; fill: #e6ebf5; }}
    .muted {{ fill: #8b96ad; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    {extra}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>
  <defs><linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>"""

body = [
    '  <text x="30" y="56" font-size="28" font-weight="800">The whole Proxmox VE API</text>',
    '  <g class="sa"><text x="30" y="84" font-size="15" class="muted">Each area is a toolset. Bigger tile, more tools. Load only what you need.</text></g>',
    f'  <g class="sb alt"><text x="30" y="84" font-size="14" class="mono"><tspan style="fill:{ORANGE_T}">PROXMOX_TOOLSETS=nodes,qemu,lxc,storage</tspan><tspan class="muted"> → {SUBSET} tools</tspan></text></g>',
    f'  <g class="sa"><text x="930" y="62" text-anchor="end" font-size="44" font-weight="800" style="fill:{ORANGE}">{TOTAL}</text>',
    f'  <text x="930" y="84" text-anchor="end" font-size="13" class="muted">tools · {C.AREAS} toolsets + wait_for_task, dry_run</text></g>',
    f'  <g class="sb alt"><text x="930" y="62" text-anchor="end" font-size="44" font-weight="800" style="fill:{ORANGE}">{SUBSET}</text>',
    '  <text x="930" y="84" text-anchor="end" font-size="13" class="muted">tools · 4 toolsets + wait_for_task, dry_run</text></g>',
    *tiles,
    f'  <rect class="sweep" x="0" y="112" width="240" height="{y - 112 - gap}" fill="url(#shine)"/>',
]
listing = ", ".join(f"{label} {COUNT[c]}" for _, row in ROWS for c, label, *_ in row)
desc = escape(
    f"A tile map of the server's tools by API area, bigger tiles for more tools: {listing}, plus wait_for_task "
    f"and dry_run, which every toolset loads: {TOTAL} in all. Each tile names its toolset. Then everything but nodes, qemu, lxc "
    f"and storage dims, and the count drops to {SUBSET}: what PROXMOX_TOOLSETS=nodes,qemu,lxc,storage loads."
)
out = svg(
    960,
    y + 12 - gap,
    f"{TOTAL} tools in {C.AREAS} toolsets across the Proxmox VE API",
    desc,
    style,
    "\n".join(body),
)
open(sys.argv[1] if len(sys.argv) > 1 else "tools.svg", "w").write(out)
