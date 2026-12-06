"""Tool counts for the README animations, read from the live tool registry so they can't drift.

PVE counts cover every Proxmox VE toolset plus the core tools every toolset loads (wait_for_task,
dry_run). Datacenter Manager (pdm) is counted on its own.
"""

from __future__ import annotations

import os
import pathlib
import sys

os.environ.setdefault("PROXMOX_DOTENV", "0")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from proxmox_mcp import registry  # noqa: E402

PVE_SETS = [s for s in registry.TOOLSETS if s != "pdm"]


def _n(sets, **kw) -> int:
    return len(registry.build(list(sets), **kw)[0])


def _area(s: str) -> int:
    """Tools a toolset adds by itself: dry_run and wait_for_task belong to every toolset."""
    names = {t.name for t in registry.build([s], read_only=False, core=False)[0]}
    return len(names - {"dry_run", "wait_for_task"})


PVE = _n(PVE_SETS, read_only=False)
PVE_READ = _n(PVE_SETS, read_only=True)
PVE_SAFE = _n(PVE_SETS, read_only=False, no_destructive=True)
PVE_DESTRUCTIVE = PVE - PVE_SAFE
PER_SET = {s: _area(s) for s in registry.TOOLSETS}
PDM = PER_SET["pdm"]
ALL = PVE + PDM
CORE = PVE - sum(PER_SET[s] for s in PVE_SETS)  # wait_for_task and dry_run
AREAS = len(PVE_SETS)
STARTER_SETS = ["nodes", "qemu", "lxc", "storage"]
STARTER = _n(STARTER_SETS, read_only=False)

if __name__ == "__main__":
    for k in ("PVE", "PVE_READ", "PVE_SAFE", "PVE_DESTRUCTIVE", "PDM", "ALL", "CORE", "AREAS", "STARTER"):
        print(k, globals()[k])
    print(PER_SET)
