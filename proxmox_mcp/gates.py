"""Finer write gates: switch off one kind of action, next to PROXMOX_READ_ONLY and
PROXMOX_NO_DESTRUCTIVE.

    PROXMOX_NO_DELETE      Deleting anything: guests, snapshots, storage, users, rules, ... and
                           wiping or unlinking disks
    PROXMOX_NO_GUEST_EXEC  Running commands or reading/writing files inside a guest (QEMU guest
                           agent), setting a guest user's password, and opening a console
    PROXMOX_NO_SECRETS     Creating or setting credentials: API tokens (their secret is returned
                           once), passwords, TFA, custom certificates and keys, ACME accounts,
                           ACME DNS plugins (their API credentials), and console tickets
    PROXMOX_NO_POWER       Starting, stopping, shutting down, rebooting, resetting, suspending or
                           resuming guests and nodes, waking nodes, and creating, restoring or
                           rolling back with start=1

Each switch works twice, so one tool can't do another's job behind its back:

* by name: the matching tools are hidden and refused, as with PROXMOX_DENY_TOOLS;
* by request: the API client refuses any matching request, whichever tool builds it. A deploy tool
  that boots the VM it made, or a restore with start=1, is stopped by PROXMOX_NO_POWER too.

The switches apply to Proxmox VE and Datacenter Manager alike, and to dry runs, so a dry run of a
gated action says it would be refused.
"""

from __future__ import annotations

import os
import re
from typing import Any

GATES: dict[str, str] = {
    "PROXMOX_NO_DELETE": "deleting",
    "PROXMOX_NO_GUEST_EXEC": "commands, files and consoles inside guests",
    "PROXMOX_NO_SECRETS": "creating or setting credentials",
    "PROXMOX_NO_POWER": "power actions on guests and nodes",
}


def _on(var: str) -> bool:
    return os.getenv(var, "false").lower() == "true"


# Read once at import, like PROXMOX_READ_ONLY. Tests set ENABLED directly.
ENABLED: set[str] = {var for var in GATES if _on(var)}

# --- By name: which tools each switch hides -------------------------------------------------

_DELETE_PREFIXES = ("delete_", "wipe_", "unlink_", "deregister_")
# Their API call is a DELETE, though their names don't say so.
_DELETE = {"revert_node_network", "revoke_node_acme_cert"}

_GUEST_EXEC = {
    "vm_agent_exec",
    "vm_agent_exec_status",
    "vm_agent_set_user_password",
    "get_vm_vnc_proxy",
    "get_vm_spice_proxy",
}

_SECRETS = {
    "create_user_token",
    "change_user_password",
    "vm_agent_set_user_password",
    "add_tfa",
    "upload_node_custom_cert",
    "set_node_subscription_key",
    "register_acme_account",
    "create_acme_plugin",
    "update_acme_plugin",
    "setup_acme_cloudflare",
    "get_vm_vnc_proxy",
    "get_vm_spice_proxy",
}

_POWER = {
    "start_vm", "stop_vm", "shutdown_vm", "reboot_vm", "reset_vm", "suspend_vm", "resume_vm",
    "start_container", "stop_container", "shutdown_container", "reboot_container",
    "suspend_container", "resume_container",
    "node_shutdown", "node_startall", "node_stopall", "node_suspendall", "wakeonlan",
    "bulk_start_guests", "bulk_shutdown_guests", "bulk_suspend_guests",
    "pdm_pve_start_guest", "pdm_pve_stop_guest", "pdm_pve_shutdown_guest", "pdm_pve_resume_vm",
}  # fmt: skip


def _matches(var: str, name: str) -> bool:
    if var == "PROXMOX_NO_DELETE":
        return name.startswith(_DELETE_PREFIXES) or "_delete_" in name or name in _DELETE
    if var == "PROXMOX_NO_GUEST_EXEC":
        return name in _GUEST_EXEC
    if var == "PROXMOX_NO_SECRETS":
        return name in _SECRETS
    if var == "PROXMOX_NO_POWER":
        return name in _POWER
    return False


def tools_for(var: str, names: list[str]) -> frozenset[str]:
    """The tools among names that the switch var hides."""
    return frozenset(n for n in names if _matches(var, n))


def hidden(names: list[str], enabled: set[str] | None = None) -> frozenset[str]:
    """Every tool the enabled switches hide."""
    on = ENABLED if enabled is None else enabled
    return frozenset().union(*(tools_for(var, names) for var in on)) if on else frozenset()


# --- By request: what the API clients refuse -------------------------------------------------

_GUEST = r"/(?:qemu|lxc)/[^/]+"
_RULES: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "PROXMOX_NO_DELETE": [
        ("DELETE", re.compile(r"^(?!.*/tasks/).*$")),  # stopping a task is a DELETE too
        ("PUT", re.compile(r"/disks/wipedisk$|" + _GUEST + r"/unlink$")),
    ],
    "PROXMOX_NO_GUEST_EXEC": [
        ("POST", re.compile(r"/agent/(?:exec|file-write|set-user-password)$")),
        ("GET", re.compile(r"/agent/(?:exec-status|file-read)$")),
        ("POST", re.compile(r"/(?:vncproxy|spiceproxy|termproxy)$")),
    ],
    "PROXMOX_NO_SECRETS": [
        ("POST", re.compile(r"^/access/users/[^/]+/token/[^/]+$")),
        ("PUT", re.compile(r"^/access/password$")),
        ("POST", re.compile(r"^/access/tfa/[^/]+$")),
        ("POST", re.compile(r"^/nodes/[^/]+/certificates/custom$")),
        ("PUT", re.compile(r"^/nodes/[^/]+/subscription$")),
        ("POST", re.compile(r"^/cluster/acme/account$")),
        ("POST", re.compile(r"^/cluster/acme/plugins$")),  # DNS API credentials
        ("PUT", re.compile(r"^/cluster/acme/plugins/[^/]+$")),
        ("POST", re.compile(r"/agent/set-user-password$")),
        ("POST", re.compile(r"/(?:vncproxy|spiceproxy|termproxy)$")),
    ],
    "PROXMOX_NO_POWER": [
        # Proxmox VE: /nodes/n/qemu/100/status/start; Datacenter Manager: .../qemu/100/start
        ("POST", re.compile(_GUEST + r"(?:/status)?/(?:start|stop|shutdown|reboot|reset|suspend|resume)$")),
        ("POST", re.compile(r"^/nodes/[^/]+/(?:status|startall|stopall|suspendall|wakeonlan)$")),
        ("POST", re.compile(r"^/cluster/bulk-action/guest/(?:start|shutdown|suspend)$")),
    ],
}  # fmt: skip

_TRUE = {"1", "true", "yes", "on"}  # str() of True and 1 included


def check_request(method: str, path: str, data: dict[str, Any] | None = None) -> None:
    """Refuse a request an enabled switch covers. Raises PermissionError."""
    for var in ENABLED:
        for want, pattern in _RULES.get(var, []):
            if method == want and pattern.search(path):
                raise PermissionError(f"{var}: refusing {method} {path} ({GATES[var]} is switched off)")
    if "PROXMOX_NO_POWER" in ENABLED and method == "POST" and data:
        if isinstance(data, dict) and str(data.get("start")).lower() in _TRUE:
            raise PermissionError(
                f"PROXMOX_NO_POWER: refusing {method} {path} with start=1 (it would power the guest on)"
            )


def summary() -> str:
    """For the startup banner: which switches are on."""
    return ", ".join(sorted(v.removeprefix("PROXMOX_").lower() for v in ENABLED))
