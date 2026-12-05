"""docs/TOOLS.md and the README's tool counts come from the registry and can't drift from it."""

import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gen_tool_reference", ROOT / "scripts" / "gen_tool_reference.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

README_AREAS = {
    "Nodes": "nodes", "QEMU VMs": "qemu", "LXC containers": "lxc", "Storage & backup": "storage",
    "Cluster": "cluster", "Access control": "access", "Firewall": "firewall", "Disks": "disks",
    "Ceph": "ceph", "ACME & certificates": "acme", "SDN": "sdn", "Notifications": "notifications",
    "Pools": "pools", "Appliances": "appliances",
}  # fmt: skip


def test_tools_md_is_up_to_date():
    assert (ROOT / "docs" / "TOOLS.md").read_text() == gen.render(), (
        "docs/TOOLS.md is stale: run python3 scripts/gen_tool_reference.py"
    )


def test_readme_area_table_matches_the_registry():
    readme = (ROOT / "README.md").read_text()
    counts = gen.counts()
    seen = {}
    for label, number in re.findall(r"^\| ([^|]+?) \| (\d+) \|", readme, re.M):
        if label in README_AREAS:
            seen[README_AREAS[label]] = int(number)
    assert seen == {ts: n for ts, n in counts.items() if ts != "pdm"}


def test_readme_totals_match_the_registry():
    readme = (ROOT / "README.md").read_text()
    counts = gen.counts()
    pve = sum(n for ts, n in counts.items() if ts != "pdm") + 2  # wait_for_task, dry_run
    assert f"## 🧰 {pve} tools" in readme
    assert f"badge/tools-{pve}-" in readme
    assert f"Datacenter_Manager-{counts['pdm']}_tools" in readme
