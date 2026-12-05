"""The tool registry: names, schemas, read/write labels, toolsets and read-only filtering."""

import asyncio

import pytest

from proxmox_mcp import registry

ALL, HANDLERS = registry.build(list(registry.TOOLSETS), read_only=False)
DUMMY = {"string": "x", "integer": 1, "number": 1, "boolean": True, "array": [], "object": {}}
# Arguments that must look real for the tool to reach the API.
REAL_ARGS = {
    "upid": "UPID:pve:0003A1B2:01C9D3E4:6720F0A1:qmstart:100:root@pam:",
    # PDM inputs carry PDM's own patterns.
    "remote": "pve01",
    "target": "pve02",
    "node": "pve01",
    "datastore": "store1",
    "storage": "local",
    "cluster": "5d8e1c3a-7b2f-4e6d-9a1c-3f0b2e4d6a8c",
    "snapname": "snap1",
    "vnet": "vnet1",
    "zone": "zone1",
    "name": "pve-manager",
    # HA resource and rule IDs end up in API paths and are checked.
    "sid": "vm:100",
    "rule": "keep-apart",
    "resources": "vm:100,vm:101",
    "nodes": "pve01:2,pve02",
}


class RecordingClient:
    """Stands in for ProxmoxClient and records which HTTP methods a tool sends."""

    def __init__(self) -> None:
        self.methods: set[str] = set()

    async def request(self, method, path, data=None, params=None, body=None):
        self.methods.add(method)
        if "/tasks/" in path and path.endswith("/status"):
            return {"data": {"status": "stopped", "exitstatus": "OK"}}
        return {"data": []}

    async def get(self, path, params=None):
        return await self.request("GET", path, params)

    async def post(self, path, data=None):
        return await self.request("POST", path, data)

    async def put(self, path, data=None):
        return await self.request("PUT", path, data)

    async def delete(self, path, params=None):
        return await self.request("DELETE", path, params)


def test_names_are_unique():
    names = [t.name for t in ALL]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("tool", ALL, ids=lambda t: t.name)
def test_schema_is_well_formed(tool):
    schema = tool.input_schema
    assert schema["type"] == "object"
    props = schema.get("properties", {})
    missing = set(schema.get("required", [])) - set(props)
    assert not missing, f"required but not in properties: {missing}"
    assert tool.description.strip()


# The OS deploy tools fetch images from the internet and drive a whole install; they're covered
# step by step in tests/test_os_deploy.py instead.
OS_DEPLOY = {"deploy_ubuntu_vm", "deploy_kali_vm", "deploy_pdm_vm", "deploy_windows11_vm"}


# dry_run is dispatched by the server to another tool's handler; tests/test_dry_run.py covers it.
@pytest.mark.parametrize(
    "tool", [t for t in ALL if t.name not in OS_DEPLOY | {"dry_run"}], ids=lambda t: t.name
)
async def test_read_only_label_matches_http_methods(tool):
    """A tool labelled read-only must only GET; any other tool must send a write."""
    props = tool.input_schema.get("properties", {})
    args = {
        k: REAL_ARGS.get(k, (props[k].get("enum") or [DUMMY[props[k].get("type", "string")]])[0])
        for k in tool.input_schema.get("required", [])
    }
    if tool.name in ("pdm_task_status", "pdm_task_log", "pdm_stop_task"):
        # Datacenter Manager's own tasks use the Backup Server UPID format, with a task ID field.
        args["upid"] = "UPID:localhost:00001234:0000ABCD:00000001:6720F0A1:aptupdate::root@pam:"
    if tool.name == "get_node_scan":
        args["server"] = "nas.test"  # the first scan type, nfs, needs a server
    client = RecordingClient()
    try:
        await asyncio.wait_for(HANDLERS[tool.name].handle(tool.name, args, client), 2)
    except ValueError:
        # The deploy_* tools validate their inputs before calling the API.
        assert not client.methods and not registry.is_read_only(tool.name)
        return
    assert client.methods, f"{tool.name} sent no request"
    assert (client.methods == {"GET"}) == registry.is_read_only(tool.name), client.methods


def test_annotations():
    by_name = {t.name: t.annotations for t in ALL}
    assert by_name["list_vms"].read_only_hint is True
    assert by_name["list_vms"].destructive_hint is False
    assert by_name["start_vm"].read_only_hint is False
    assert by_name["start_vm"].destructive_hint is False
    for name in ("delete_vm", "wipe_disk", "rollback_vm_snapshot", "vm_agent_exec"):
        assert by_name[name].read_only_hint is False
        assert by_name[name].destructive_hint is True


@pytest.mark.parametrize("value", [None, "", "all", " ALL ", "qemu,all"])
def test_all_toolsets_by_default(value):
    assert registry.parse_toolsets(value) == list(registry.TOOLSETS)


def test_toolsets_keep_registry_order_and_accept_aliases():
    assert registry.parse_toolsets("storage, vms ,containers,qemu") == ["qemu", "lxc", "storage"]


def test_unknown_toolset_is_an_error():
    with pytest.raises(ValueError, match="Unknown PROXMOX_TOOLSETS value.*qmeu"):
        registry.parse_toolsets("qemu,qmeu")


def test_toolsets_limit_tools():
    tools, handlers = registry.build(["pools"], read_only=False)
    core = {d["name"] for m in registry.CORE for d in m.TOOLS}
    # pools has write tools, so dry_run loads with it.
    expected = {d["name"] for d in registry.TOOLSETS["pools"].TOOLS} | core | {"dry_run"}
    assert {t.name for t in tools} == expected
    assert set(handlers) == {t.name for t in tools}


def test_read_only_mode_hides_writes():
    tools, handlers = registry.build(list(registry.TOOLSETS), read_only=True)
    assert tools
    assert all(t.annotations.read_only_hint for t in tools)
    assert "list_vms" in handlers and "delete_vm" not in handlers
    # dry_run only reads, but it checks writes, so it goes with them.
    assert len(tools) == sum(registry.is_read_only(t.name) for t in ALL) - 1
    assert "dry_run" not in handlers


def test_agent_card_matches_registry():
    """agent-card.json lists every tool once, with the same labels, and the package version."""
    import json
    import re
    from pathlib import Path

    root = Path(__file__).parent.parent
    card = json.loads((root / "agent-card.json").read_text())
    caps = {c["name"]: c for s in card["skills"] for c in s["capabilities"]}
    assert set(caps) == {t.name for t in ALL}
    for t in ALL:
        assert caps[t.name]["read_only"] == t.annotations.read_only_hint, t.name
        assert caps[t.name]["destructive"] == t.annotations.destructive_hint, t.name
    version = re.search(r'^version = "(.+)"', (root / "pyproject.toml").read_text(), re.M)[1]
    assert card["version"] == version


def test_no_destructive_hides_only_destructive_tools():
    tools, handlers = registry.build(list(registry.TOOLSETS), read_only=False, no_destructive=True)
    assert not any(t.annotations.destructive_hint for t in tools)
    assert {"start_vm", "create_vm_snapshot", "list_vms"} <= set(handlers)
    assert not {"delete_vm", "stop_vm", "rollback_vm_snapshot"} & set(handlers)
    assert len(tools) == len(ALL) - sum(bool(t.annotations.destructive_hint) for t in ALL)


def test_wait_property_only_on_waitable_tools():
    # PDM's task-status endpoints take `wait` themselves; the tool follows the task instead.
    own_wait = {"pdm_pve_task_status", "pdm_pbs_task_status"}
    for t in ALL:
        expected = t.name in registry.WAITABLE or t.name in own_wait
        assert ("wait" in t.input_schema["properties"]) == expected, t.name
