"""Tool registry: which tools load, and how each one is labelled for MCP clients.

Two levers keep the tool list small, because every advertised tool's schema sits in the
client's context on every turn (all 341 cost about 44k tokens):

* PROXMOX_TOOLSETS picks the API areas to load, e.g. "nodes,qemu,lxc,storage".
* Read-only mode advertises only the tools that read; the others would be refused anyway.

Every tool also carries MCP annotations (readOnlyHint, destructiveHint) so clients can
auto-approve reads and ask before anything that deletes, stops or overwrites.
"""

from __future__ import annotations

import fnmatch
from types import ModuleType
from typing import Any

from mcp.types import Tool, ToolAnnotations

from . import dryrun
from .tools import (
    access,
    acme,
    appliances,
    ceph,
    cluster,
    disks,
    firewall,
    lxc,
    nodes,
    notifications,
    pdm,
    pools,
    qemu,
    sdn,
    storage,
    tasks,
)

# Toolset name -> module. The order here is the order tools are advertised in.
TOOLSETS: dict[str, ModuleType] = {
    "nodes": nodes,
    "qemu": qemu,
    "lxc": lxc,
    "storage": storage,
    "cluster": cluster,
    "access": access,
    "firewall": firewall,
    "disks": disks,
    "ceph": ceph,
    "acme": acme,
    "sdn": sdn,
    "notifications": notifications,
    "pools": pools,
    "appliances": appliances,
    # Proxmox Datacenter Manager: loads only with PDM_HOST set (see server.py).
    "pdm": pdm,
}
# Toolsets that talk to a Proxmox VE API directly.
PVE_TOOLSETS = [name for name in TOOLSETS if name != "pdm"]

# Loaded with every toolset selection: tools any of them may need.
CORE = [tasks]

# Long-running tools that return a task ID (UPID). They accept `wait: true` to return only
# once the task has finished.
WAITABLE = {
    "start_vm", "stop_vm", "shutdown_vm", "reboot_vm",
    "start_container", "stop_container", "shutdown_container", "reboot_container",
    "create_vm", "clone_vm", "delete_vm", "migrate_vm", "move_vm_disk",
    "create_container", "clone_container", "delete_container", "migrate_container",
    "move_container_disk",
    "create_vm_snapshot", "rollback_vm_snapshot", "delete_vm_snapshot",
    "create_container_snapshot", "rollback_container_snapshot", "delete_container_snapshot",
    "backup_vm", "restore_vm_backup", "restore_container_backup",
    "download_url_to_storage",
    "refresh_node_apt_index", "bulk_suspend_guests",
} | pdm.WAITABLE
WAIT_PROPERTY = {
    "type": "boolean",
    "description": "Wait for the task to finish and return its outcome (default false)",
}

# Friendlier names people reach for first.
ALIASES = {"vms": "qemu", "vm": "qemu", "containers": "lxc", "ct": "lxc"}

# Tools whose name does not say what they do to the cluster.
# These only GET, though their names do not start with get_/list_:
_READS = {"vm_agent_exec_status", "wait_for_task", "dry_run", "analyze_schedule"}
# These POST (they open a console ticket), though their names start with get_:
_WRITES = {"get_vm_vnc_proxy", "get_vm_spice_proxy"}

# Writes that remove, stop, overwrite or irreversibly change something.
_DESTRUCTIVE_PREFIXES = (
    "delete_",
    "wipe_",
    "rollback_",
    "revert_",
    "reset_",
    "stop_",
    "shutdown_",
    "reboot_",
    "restore_",
    "deregister_",
    "revoke_",
    "unlink_",
    "convert_",
)
_DESTRUCTIVE = {
    "node_shutdown",
    "node_stopall",
    "bulk_shutdown_guests",
    "init_disk_gpt",
    "vm_agent_exec",
    "vm_agent_set_user_password",
    "change_user_password",
    "relocate_ha_resource",  # stops the guest, then starts it elsewhere
    "set_node_maintenance",  # moves every HA guest off the node
    "disarm_ha",  # no fencing until re-armed
    "setup_acme_cloudflare",  # replaces the certificate pveproxy serves and restarts it
}


def is_read_only(name: str) -> bool:
    """True when the tool only issues GET requests."""
    if name in pdm.NAMES:
        return name in pdm.READS
    if name in _READS:
        return True
    if name in _WRITES:
        return False
    return name.startswith(("get_", "list_", "vm_agent_get_"))


def is_destructive(name: str) -> bool:
    """True when the tool can remove, stop, overwrite or irreversibly change something."""
    if name in pdm.NAMES:
        return name in pdm.DESTRUCTIVE
    return name.startswith(_DESTRUCTIVE_PREFIXES) or name in _DESTRUCTIVE


def parse_toolsets(value: str | None) -> list[str]:
    """Turn a PROXMOX_TOOLSETS value into toolset names. Empty or "all" means every toolset."""
    names = [n.strip().lower() for n in (value or "").split(",") if n.strip()]
    if not names or "all" in names:
        return list(TOOLSETS)
    chosen: list[str] = []
    unknown: list[str] = []
    for n in names:
        n = ALIASES.get(n, n)
        if n not in TOOLSETS:
            unknown.append(n)
        elif n not in chosen:
            chosen.append(n)
    if unknown:
        raise ValueError(
            f"Unknown PROXMOX_TOOLSETS value(s): {', '.join(unknown)}. "
            f"Choose from: {', '.join(TOOLSETS)} (or all)"
        )
    return [n for n in TOOLSETS if n in chosen]


def all_tool_names() -> list[str]:
    """Every tool this server can offer, whichever toolsets load."""
    return [d["name"] for mod in [*TOOLSETS.values(), *CORE] for d in mod.TOOLS] + ["dry_run"]


def parse_deny(value: str | None) -> frozenset[str]:
    """Turn a PROXMOX_DENY_TOOLS value into tool names.

    Entries are tool names or shell-style patterns ("delete_*", "pdm_pve_*_snapshot"). An entry
    that matches no tool is an error, so a typo can't leave a tool you meant to remove in place.
    """
    known = all_tool_names()
    denied: set[str] = set()
    unknown: list[str] = []
    for entry in (value or "").split(","):
        entry = entry.strip()
        if not entry:
            continue
        hits = fnmatch.filter(known, entry) if any(c in entry for c in "*?[") else [entry] if entry in known else []
        if not hits:
            unknown.append(entry)
        denied.update(hits)
    if unknown:
        raise ValueError(f"PROXMOX_DENY_TOOLS: no tool is named {', '.join(map(repr, unknown))}")
    return frozenset(denied)


# Writes that take dry_run. The deploy tools fetch images and build seed ISOs before their
# first API write, and every later step depends on the one before, so a dry run of them would
# do real work and still show only part of the plan.
NO_DRY_RUN = {"deploy_ubuntu_vm", "deploy_kali_vm", "deploy_pdm_vm", "deploy_windows11_vm",
              "deploy_cloud_vms", "deploy_fortigate_vm"}
# One tool for every dry run, rather than a dry_run input on each write tool: that input
# would add its schema to some 220 tools, about 11k tokens on every turn.
DRY_RUN_TOOL: dict[str, Any] = {
    "name": "dry_run",
    "description": (
        "Check a write before making it. Give a write tool's name and the arguments you would "
        "call it with: the tool runs up to its first write and returns that request instead of "
        "sending it (method, path and parameters, secrets redacted), and for a settings change "
        "each key's current and new value. Nothing is changed. The deploy_* tools have no dry run."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "tool": {"type": "string", "description": "The write tool to check, e.g. set_vm_config"},
            "arguments": {"type": "object", "description": "Its arguments, as you would pass them"},
        },
        "required": ["tool"],
    },
}


def takes_dry_run(name: str) -> bool:
    """Whether `name` can be checked with dry_run (every write tool but the deploy tools)."""
    return not is_read_only(name) and name not in NO_DRY_RUN


def build(
    toolsets: list[str],
    read_only: bool,
    no_destructive: bool = False,
    core: bool = True,
    deny: frozenset[str] = frozenset(),
) -> tuple[list[Tool], dict[str, ModuleType]]:
    """The tools to advertise, and the module that handles each one.

    read_only drops every write tool; no_destructive drops only the destructive ones; deny
    drops the named tools (PROXMOX_DENY_TOOLS). core=False leaves out the Proxmox VE core
    tools (wait_for_task), for a server that only talks to Datacenter Manager.
    """
    tools: list[Tool] = []
    handlers: dict[str, Any] = {}
    for mod in [TOOLSETS[ts] for ts in toolsets] + (CORE if core else []):
        for d in mod.TOOLS:
            name = d["name"]
            ro = is_read_only(name)
            if read_only and not ro:
                continue
            if no_destructive and is_destructive(name):
                continue
            if name in deny:
                continue
            schema = d["inputSchema"]
            if name in WAITABLE:
                schema = {**schema, "properties": {**schema.get("properties", {}), "wait": WAIT_PROPERTY}}
            tools.append(
                Tool(
                    name=name,
                    description=d["description"],
                    input_schema=schema,
                    annotations=ToolAnnotations(
                        read_only_hint=ro,
                        destructive_hint=False if ro else is_destructive(name),
                    ),
                )
            )
            handlers[name] = mod
    if any(takes_dry_run(n) for n in handlers) and "dry_run" not in deny:
        tools.append(
            Tool(
                name="dry_run",
                description=DRY_RUN_TOOL["description"],
                input_schema=DRY_RUN_TOOL["inputSchema"],
                annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False),
            )
        )
        handlers["dry_run"] = dryrun
    return tools, handlers
