"""A2A section as a slide deck: what agent-card.json holds and how other agents use it."""

from __future__ import annotations

import json
import pathlib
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
    TEXT,
)
from deck import AMBER_T, PH, PW, PX, PY, box, check, shrink, slide, t

CARD_JSON = json.loads((pathlib.Path(__file__).parents[2] / "agent-card.json").read_text())

dk.reset()

SKILLS = [(s["category"], len(s["capabilities"])) for s in CARD_JSON["skills"]]
PVE = sum(n for c, n in SKILLS if c != "datacenter_manager")
PDM = sum(n for c, n in SKILLS if c == "datacenter_manager")
NCAT = sum(1 for c, _ in SKILLS if c != "datacenter_manager")


@slide(
    "THE CARD",
    PURPLE,
    PURPLE_T,
    "An identity for other agents",
    f"agent-card.json is this server's identity and capability manifest. It lists all {PVE} Proxmox VE tools "
    f"in {NCAT} skill categories, plus the {PDM} Datacenter Manager tools, with authentication requirements "
    "and MCP protocol details.",
)
def v_card(s, e, f):
    o = [
        box(PX + 20, PY + 20, PW - 40, PH - 40, "#0b0f18", PURPLE, 12),
        t(PX + 36, PY + 48, "agent-card.json", 13, PURPLE_T, "mono", weight=700),
    ]
    methods = ", ".join(f'"{m["type"]}"' for m in CARD_JSON["authentication"]["methods"])
    rows = [
        ("name", f'"{CARD_JSON["name"]}"'),
        ("version", f'"{CARD_JSON["version"]}"'),
        ("protocol", f'{{"type": "{CARD_JSON["protocol"]["type"]}", …}}'),
        ("authentication", f"[{methods}]"),
        ("skills", f"[… {len(SKILLS)} categories]"),
        ("capabilities", f"{PVE + PDM} tools"),
    ]
    for i, (k, v) in enumerate(rows):
        y = PY + 84 + i * 30
        o.append(
            f'<g class="{f(0.3 + i * 0.3)}">'
            + t(PX + 36, y, f'"{k}":', 12, MUTED, "mono")
            + t(
                PX + 180,
                y,
                v,
                12,
                TEXT if i < 4 else PURPLE_T,
                "mono",
            )
            + "</g>"
        )
    return o


@slide(
    "SKILLS",
    BLUE,
    BLUE_T,
    "Tools by skill category",
    f"{NCAT} Proxmox VE categories, from nodes and VMs to SDN and appliances, plus datacenter_manager for "
    "the Datacenter Manager tools.",
)
def v_skills(s, e, f):
    o = []
    top = max(n for _, n in SKILLS)
    for i, (c, n) in enumerate(SKILLS):
        col_i, row = divmod(i, 8)
        x = PX + 20 + col_i * 200
        y = PY + 24 + row * 32
        w = round(66 * n / top)
        name = c.replace("_management", "")
        col = PURPLE if c == "datacenter_manager" else BLUE
        o.append(
            f'<g class="{f(0.2 + i * 0.12)}">'
            + t(x, y + 13, name, 11, TEXT, "mono")
            + t(x + 180, y + 13, str(n), 11, MUTED, anchor="end")
            + "</g>"
        )
        o.append(
            f'<rect class="{shrink(s + 0.3 + i * 0.12, s + 0.9 + i * 0.12, 0, w)}" x="{x}" y="{y + 18}" width="{w}" height="5" rx="2.5" fill="{col}"/>'
        )
    return o


@slide(
    "EVERY TOOL",
    GREEN,
    GREEN_T,
    "Each tool, fully described",
    "Every capability has its name, description and inputs, and read_only and destructive flags, so an agent "
    "can plan safely before it calls anything.",
)
def v_tool(s, e, f):
    cap = next(
        c for sk in CARD_JSON["skills"] for c in sk["capabilities"] if c["name"] == "clone_vm"
    )
    o = [box(PX + 20, PY + 20, PW - 40, PH - 40, "#0b0f18", LINE, 12)]
    ins = cap.get("inputs", [])
    lines = [
        ("{", MUTED),
        (f'  "name": "{cap["name"]}",', TEXT),
        ('  "description": "Clone a VM …",', MUTED),
        ('  "inputs": [' + ", ".join(f'"{x}"' for x in ins[:2]) + ", …],", BLUE_T),
        (f'  "read_only": {str(cap.get("read_only")).lower()},', GREEN_T),
        (f'  "destructive": {str(cap.get("destructive")).lower()}', AMBER_T),
        ("}", MUTED),
    ]
    for i, (ln, col) in enumerate(lines):
        o.append(
            f'<g class="{f(0.2 + i * 0.3)}">'
            + t(PX + 38, PY + 56 + i * 28, ln, 12, col, "mono")
            + "</g>"
        )
    return o


@slide(
    "NO DRIFT",
    AMBER,
    AMBER_T,
    "It can't fall out of date",
    "A test fails if the card drifts from the tool registry or the package version, so what other agents "
    "discover is what the server serves.",
)
def v_drift(s, e, f):
    o = []
    items = [
        ("agent-card.json", PURPLE, PURPLE_T),
        ("tool registry", ORANGE, ORANGE_T),
        ("version", BLUE, BLUE_T),
    ]
    for i, (n, col, tcol) in enumerate(items):
        x = PX + 20 + i * 132
        o.append(
            f'<g class="{f(0.2 + i * 0.3)}">'
            + box(x, PY + 40, 112, 54, CARD, col)
            + t(x + 56, PY + 72, n, 11.5, tcol, anchor="middle", weight=700)
            + "</g>"
        )
        if i:
            o.append(
                f'<g class="{f(0.5 + i * 0.3)}">'
                + t(x - 10, PY + 73, "=", 16, MUTED, anchor="middle", weight=800)
                + "</g>"
            )
    o.append(
        f'<g class="{f(1.4)}">'
        + box(PX + 20, PY + 140, PW - 40, 96, "#0b0f18", LINE, 10)
        + t(PX + 34, PY + 168, "$ uv run pytest", 12, TEXT, "mono")
        + t(PX + 34, PY + 194, "test_agent_card_matches_registry", 12, MUTED, "mono")
        + "</g>"
    )
    o.append(
        f'<g class="{f(2.2)}">'
        + t(PX + 34, PY + 220, "passed", 12, GREEN_T, "mono", weight=700)
        + check(PX + PW - 50, PY + 208)
        + "</g>"
    )
    return o


@slide(
    "USE IT",
    ORANGE,
    ORANGE_T,
    "Discover, call, orchestrate",
    "Read the card to discover the skills, call the tools over MCP, and hand results to other agents. "
    "Examples for each are below.",
)
def v_use(s, e, f):
    o = []
    steps = [
        ("discover", "json.load(agent-card.json)", PURPLE, PURPLE_T),
        ("call", 'session.call_tool("list_vms")', BLUE, BLUE_T),
        ("orchestrate", "snapshot, then hand off", GREEN, GREEN_T),
    ]
    for i, (n, code, col, tcol) in enumerate(steps):
        y = PY + 28 + i * 84
        o.append(
            f'<g class="{f(0.3 + i * 0.7)}">'
            + box(PX + 20, y, PW - 40, 60, CARD, col, 12)
            + f'<circle cx="{PX + 50}" cy="{y + 30}" r="15" fill="{col}" fill-opacity=".2" stroke="{col}"/>'
            + t(PX + 50, y + 35, str(i + 1), 14, tcol, anchor="middle", weight=800)
            + t(PX + 80, y + 26, n, 14, tcol, weight=800)
            + t(PX + 80, y + 46, code, 11.5, MUTED, "mono")
            + "</g>"
        )
        if i < 2:
            o.append(
                f'<circle class="{dk.A.move(s + 0.9 + i * 0.7, s + 1.3 + i * 0.7, 0, 24)}" cx="{PX + 50}" cy="{y + 60}" r="4" fill="{col}"/>'
            )
    return o


dk.render(
    "AGENT-TO-AGENT",
    "Agent-to-agent (A2A): agent-card.json",
    "A slide deck about the A2A agent card:",
    sys.argv[1] if len(sys.argv) > 1 else "a2a.svg",
)
