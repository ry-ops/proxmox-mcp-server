"""Protected guests: VM and container IDs the server refuses to change.

PROXMOX_PROTECTED_VMIDS lists IDs and ranges, e.g. "100,101,9000-9010". Any write tool aimed at
one of them is refused before a request is sent: power actions, config changes, snapshots,
migration, disk moves, deletion, guest-agent commands, HA changes, replication jobs,
attaching its disks to another guest (or importing from them), and deleting its volumes or
backups. Reads are never blocked. Three writes stay allowed because they
leave the guest as it is: cloning from it (only the new ID is checked), backing it up, and
opening a console.

Node-wide and bulk power or migrate actions without an explicit guest list would include
protected guests, so they are refused too. Whole-node shutdown and reboot (node_shutdown)
are not covered.
"""

from __future__ import annotations

import re
from typing import Any

# Writes that do not change the guest named by `vmid`.
_SOURCE_ONLY = {"clone_vm", "clone_container"}  # vmid is the source; newid is checked
_HARMLESS = {"backup_vm", "get_vm_vnc_proxy", "get_vm_spice_proxy"}
# These act on every guest on a node (or every guest) when no list is given.
_ALL_GUESTS_BY_DEFAULT = {
    "node_startall",
    "node_stopall",
    "node_migrateall",
    "bulk_start_guests",
    "bulk_shutdown_guests",
    "bulk_migrate_guests",
    "node_suspendall",
    "bulk_suspend_guests",
}
# Guest IDs inside volume names: vm-100-disk-0, base-9000-disk-0, subvol-101-disk-0,
# and backups such as vzdump-qemu-100-2026_10_30-01_00_00.vma.zst.
_VOLUME_ID = re.compile(r"(?:^|[/:])(?:vm|base|subvol)-(\d+)-|vzdump-(?:qemu|lxc|openvz)-(\d+)-")
# Disk inputs (rootfs, mp0, scsi0, virtio1, efidisk0, ...) can name an existing volume, and so
# attach another guest's disk: "local-lvm:vm-100-disk-0,mp=/data" names guest 100.
_DISK_KEY = re.compile(r"(?:rootfs|mp\d+|unused\d+|scsi\d+|virtio\d+|ide\d+|sata\d+|efidisk\d+|tpmstate\d+)")
# Replication job IDs name their guest: "100-0" is job 0 of guest 100.
_REPLICATION_TOOLS = {"create_replication_job", "update_replication_job", "delete_replication_job"}
_REPLICATION_ID = re.compile(r"\s*(\d+)-\d+\s*")


def parse_protected(value: str | None) -> frozenset[int]:
    """Turn "100,101,9000-9010" into a set of IDs."""
    ids: set[int] = set()
    for part in (value or "").replace(" ", "").split(","):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise ValueError(f"Invalid PROXMOX_PROTECTED_VMIDS entry: {part!r} (use IDs or ranges like 100-110)")
        lo, hi = int(m[1]), int(m[2] or m[1])
        if hi < lo or hi - lo > 100_000:
            raise ValueError(f"Invalid PROXMOX_PROTECTED_VMIDS range: {part!r}")
        ids.update(range(lo, hi + 1))
    return frozenset(ids)


def _ids(value: Any) -> set[int]:
    """Guest IDs in a value such as 100, "100", "100,101", ["100", 101] or "vm:100"."""
    if value is None or isinstance(value, bool):
        return set()
    items = value if isinstance(value, (list, tuple)) else re.split(r"[,\s;]+", str(value))
    found = set()
    for item in items:
        m = re.fullmatch(r"(?:vm:|ct:)?(\d+)", str(item).strip())
        if m:
            found.add(int(m[1]))
    return found


def targets(name: str, args: dict[str, Any]) -> set[int]:
    """The guest IDs a write tool would change."""
    found: set[int] = set()
    if name not in _SOURCE_ONLY and name not in _HARMLESS:
        found |= _ids(args.get("vmid"))
    found |= _ids(args.get("newid"))
    found |= _ids(args.get("target-vmid"))
    found |= _ids(args.get("vms"))
    found |= _ids(args.get("sid"))
    if name in ("create_ha_rule", "update_ha_rule"):
        found |= _ids(args.get("resources"))  # a rule can move or stop the guests it names
    for m in _VOLUME_ID.finditer(str(args.get("volume", ""))):
        found.add(int(m[1] or m[2]))
    extra = args.get("extra_config")
    for source in (args, extra if isinstance(extra, dict) else {}):
        for key, value in source.items():
            if _DISK_KEY.fullmatch(str(key)):
                for m in _VOLUME_ID.finditer(str(value)):
                    found.add(int(m[1] or m[2]))
    if name in _REPLICATION_TOOLS:
        job = _REPLICATION_ID.fullmatch(str(args.get("id", "")))
        if job:
            found.add(int(job[1]))
    return found


_INTEGER = re.compile(r"\s*-?\d+\s*")


def check_args(name: str, args: dict[str, Any], schema: dict[str, Any] | None) -> None:
    """Raise PermissionError if an argument has the wrong shape for its place in an API path.

    The MCP SDK doesn't validate arguments against the tool's input schema, so this does the
    part that matters for safety: integer arguments (vmid, newid, ...) must be whole numbers
    (digit strings are accepted), and `node` can't contain "/". Without it, a vmid such as
    "999/../100" reached guest 100 while the protected-guest check saw no guest at all.
    """
    props = (schema or {}).get("properties", {})
    missing = [k for k in (schema or {}).get("required", []) if args.get(k) in (None, "")]
    if missing:
        # Without this, a missing node built a path such as /nodes//lxc, and Proxmox answered
        # with something else (the node index) instead of an error.
        raise ValueError(f"{name} needs {', '.join(missing)}")
    for key, value in args.items():
        if props.get(key, {}).get("type") != "integer" or value is None:
            continue
        ok = (isinstance(value, int) and not isinstance(value, bool)) or (
            isinstance(value, float) and value.is_integer()
        )
        if not ok and not (isinstance(value, str) and _INTEGER.fullmatch(value)):
            raise PermissionError(f"Refusing {name}: {key} must be a whole number, got {value!r}")
    node = args.get("node")
    if node is not None and "/" in str(node):
        raise PermissionError(f"Refusing {name}: node {node!r} can't contain '/'")


def check(name: str, args: dict[str, Any], protected: frozenset[int]) -> None:
    """Raise PermissionError if a write tool would change a protected guest."""
    if not protected:
        return
    if name in _ALL_GUESTS_BY_DEFAULT and not _ids(args.get("vms")):
        raise PermissionError(
            f"{name} without a 'vms' list would include protected guests "
            f"(PROXMOX_PROTECTED_VMIDS); list the guests explicitly"
        )
    hit = sorted(targets(name, args) & protected)
    if hit:
        raise PermissionError(
            f"Refusing {name}: guest {', '.join(map(str, hit))} is protected (PROXMOX_PROTECTED_VMIDS)"
        )


# --- Proxmox Datacenter Manager ---
#
# VMIDs are only unique within a cluster, so PDM_PROTECTED_GUESTS names the remote too:
# "pve01:104,pve01:105" or "*:9000-9010" (every remote). PROXMOX_PROTECTED_VMIDS doesn't apply
# to PDM tools: PDM can't tell which of its remotes is the Proxmox VE host this server uses.

# The worker ID (a VMID for guest tasks) in a UPID. Proxmox VE UPIDs are
# node:pid:pstart:starttime:type:id:user; PDM and Backup Server add a task ID after pstart.
_UPID_WID = re.compile(
    r"UPID:[^:]+:[0-9A-Fa-f]{8}:[0-9A-Fa-f]{8,9}:(?:[0-9A-Fa-f]{8,16}:)?[0-9A-Fa-f]{8}:[^:]+:(\d+):"
)


def parse_pdm_protected(value: str | None) -> dict[str, frozenset[int]]:
    """Turn "pve01:104,*:9000-9010" into {"pve01": {104}, "*": {9000, ..., 9010}}."""
    found: dict[str, set[int]] = {}
    for part in (value or "").replace(" ", "").split(","):
        if not part:
            continue
        remote, sep, ids = part.rpartition(":")
        if not sep or not remote or not ids or not re.fullmatch(r"\*|[A-Za-z0-9_][A-Za-z0-9._\-]*", remote):
            raise ValueError(
                f"Invalid PDM_PROTECTED_GUESTS entry: {part!r} (use remote:ID, remote:ID-ID or *:ID)"
            )
        try:
            found.setdefault(remote, set()).update(parse_protected(ids))
        except ValueError as e:
            raise ValueError(f"Invalid PDM_PROTECTED_GUESTS entry: {part!r} ({e})") from e
    return {r: frozenset(ids) for r, ids in found.items()}


def pdm_targets(name: str, args: dict[str, Any]) -> set[tuple[str, int]]:
    """The (remote, VMID) pairs a PDM write tool would change."""
    found: set[tuple[str, int]] = set()
    remote = str(args.get("remote", ""))
    for vmid in _ids(args.get("vmid")):
        found.add((remote, vmid))
    if name == "pdm_pve_remote_migrate_guest" and args.get("target"):
        target_ids = _ids(args.get("target-vmid")) or _ids(args.get("vmid"))
        found |= {(str(args["target"]), vmid) for vmid in target_ids}
    if name.endswith("_stop_task") and remote:
        m = _UPID_WID.search(str(args.get("upid", "")))
        if m:
            found.add((remote, int(m[1])))
    return found


def check_pdm(name: str, args: dict[str, Any], protected: dict[str, frozenset[int]]) -> None:
    """Raise PermissionError if a PDM write tool would change a protected guest."""
    if not protected:
        return
    hit = sorted(
        f"{remote}:{vmid}"
        for remote, vmid in pdm_targets(name, args)
        if vmid in protected.get(remote, frozenset()) or vmid in protected.get("*", frozenset())
    )
    if hit:
        raise PermissionError(
            f"Refusing {name}: guest {', '.join(hit)} is protected (PDM_PROTECTED_GUESTS)"
        )
