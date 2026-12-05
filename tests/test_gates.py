"""PROXMOX_NO_DELETE, PROXMOX_NO_GUEST_EXEC, PROXMOX_NO_SECRETS and PROXMOX_NO_POWER."""

import asyncio
import json

import pytest
from test_dry_run import Node
from test_registry import ALL, DUMMY, HANDLERS, OS_DEPLOY, REAL_ARGS

from proxmox_mcp import gates, registry, server

NAMES = [t.name for t in ALL]
WRITES = [t for t in ALL if not registry.is_read_only(t.name) and t.name not in OS_DEPLOY | {"dry_run"}]


class GatedNode(Node):
    """A fake node behind the same request check the real clients make."""

    async def request(self, method, path, data=None, params=None, body=None, **_):
        gates.check_request(method, path, data or params or body)
        return await super().request(method, path, data, params, body)


def required_args(tool):
    props = tool.input_schema.get("properties", {})
    args = {
        k: REAL_ARGS.get(k, (props[k].get("enum") or [DUMMY[props[k].get("type", "string")]])[0])
        for k in tool.input_schema.get("required", [])
    }
    if tool.name == "pdm_stop_task":
        args["upid"] = "UPID:localhost:00001234:0000ABCD:00000001:6720F0A1:aptupdate::root@pam:"
    return args


async def run(tool):
    """Run a tool's handler against GatedNode. Returns the PermissionError it hit, or None."""
    try:
        await asyncio.wait_for(HANDLERS[tool.name].handle(tool.name, required_args(tool), GatedNode()), 2)
    except PermissionError as e:
        return e
    except Exception:
        pass  # a dummy argument the tool refused, or a fake answer it couldn't use
    return None


@pytest.fixture
def switch(monkeypatch):
    def on(*names):
        monkeypatch.setattr(gates, "ENABLED", set(names))

    return on


GATED = [
    (var, t)
    for var in gates.GATES
    for t in ALL
    if t.name in gates.tools_for(var, NAMES) and t.name not in OS_DEPLOY
]


@pytest.mark.parametrize("var,tool", GATED, ids=lambda x: x if isinstance(x, str) else x.name)
async def test_every_gated_tool_is_also_refused_by_its_request(switch, var, tool):
    """Hiding by name is the first layer; the request check must catch the same tool on its own."""
    switch(var)
    error = await run(tool)
    assert error is not None and var in str(error), f"{tool.name} reached the API with {var} on"


@pytest.mark.parametrize("var", list(gates.GATES))
async def test_a_switch_refuses_nothing_outside_its_kind(switch, var):
    switch(var)
    over = []
    for tool in WRITES:
        if tool.name in gates.tools_for(var, NAMES):
            continue
        error = await run(tool)
        if error is not None and var in str(error):
            over.append(tool.name)
    assert over == [], over


@pytest.mark.parametrize(
    "method,path,data,var,refused",
    [
        ("POST", "/nodes/pve1/qemu", {"vmid": 100, "start": 1}, "PROXMOX_NO_POWER", True),
        ("POST", "/nodes/pve1/qemu", {"vmid": 100, "archive": "x", "start": "1"}, "PROXMOX_NO_POWER", True),
        ("POST", "/nodes/pve1/qemu", {"vmid": 100, "start": 0}, "PROXMOX_NO_POWER", False),
        ("POST", "/nodes/pve1/qemu/100/snapshot/s1/rollback", {"start": 1}, "PROXMOX_NO_POWER", True),
        ("POST", "/nodes/pve1/qemu/100/status/start", None, "PROXMOX_NO_POWER", True),  # deploy tools
        ("POST", "/pve/remotes/pve01/lxc/101/start", None, "PROXMOX_NO_POWER", True),  # PDM
        ("GET", "/nodes/pve1/syslog", {"start": 1}, "PROXMOX_NO_POWER", False),  # an offset
        ("POST", "/nodes/pve1/ceph/start", None, "PROXMOX_NO_POWER", False),
        ("POST", "/nodes/pve1/services/pveproxy/restart", None, "PROXMOX_NO_POWER", False),
        ("DELETE", "/nodes/pve1/tasks/UPID:pve1:1:2:3:qmstart:100:root@pam:", None, "PROXMOX_NO_DELETE", False),
        ("DELETE", "/nodes/pve1/qemu/100", None, "PROXMOX_NO_DELETE", True),
        ("PUT", "/nodes/pve1/disks/wipedisk", {"disk": "/dev/sdb"}, "PROXMOX_NO_DELETE", True),
        ("GET", "/nodes/pve1/qemu/100/agent/file-read", {"file": "/etc/shadow"}, "PROXMOX_NO_GUEST_EXEC", True),
        ("POST", "/nodes/pve1/qemu/100/agent/file-write", {"file": "/x"}, "PROXMOX_NO_GUEST_EXEC", True),
        ("POST", "/nodes/pve1/termproxy", None, "PROXMOX_NO_GUEST_EXEC", True),
        ("GET", "/access/users/root@pam/token/mcp", None, "PROXMOX_NO_SECRETS", False),
        ("POST", "/access/users/root@pam/token/mcp", None, "PROXMOX_NO_SECRETS", True),
    ],
)
def test_request_rules(switch, method, path, data, var, refused):
    switch(var)
    if refused:
        with pytest.raises(PermissionError, match=var):
            gates.check_request(method, path, data)
    else:
        gates.check_request(method, path, data)


def test_switches_are_off_by_default(switch):
    switch()
    assert not gates.hidden(NAMES)
    gates.check_request("DELETE", "/nodes/pve1/qemu/100")


def test_gated_tools_are_hidden(switch):
    switch("PROXMOX_NO_POWER", "PROXMOX_NO_GUEST_EXEC")
    tools, _ = registry.build(list(registry.TOOLSETS), read_only=False, deny=gates.hidden(NAMES))
    names = {t.name for t in tools}
    assert "start_vm" not in names and "vm_agent_exec" not in names
    assert "delete_vm" in names and "create_user_token" in names


@pytest.fixture
def node(monkeypatch):
    fake = GatedNode()
    monkeypatch.setattr(server, "proxmox", fake)
    monkeypatch.setattr(server, "PROTECTED", frozenset())
    return fake


async def call(name, **args):
    result = await server.call_tool(name, args)
    return json.loads(result.content[0].text), result.is_error


async def test_a_tool_that_powers_on_implicitly_is_stopped(switch, node):
    # restore_vm_backup is not a power tool, but start=1 would boot the guest.
    switch("PROXMOX_NO_POWER")
    body, is_error = await call(
        "restore_vm_backup", node="pve1", vmid=120, archive="local:backup/vzdump-qemu-100.vma.zst", start=True
    )
    assert is_error and "PROXMOX_NO_POWER" in body["error"]
    assert not node.writes


async def test_dry_run_of_a_gated_request_is_refused(switch, node):
    switch("PROXMOX_NO_POWER")
    body, is_error = await call(
        "dry_run",
        tool="restore_vm_backup",
        arguments={"node": "pve1", "vmid": 120, "archive": "local:backup/x.vma.zst", "start": True},
    )
    assert is_error and "PROXMOX_NO_POWER" in body["error"]


def test_summary_names_the_switches(switch):
    switch("PROXMOX_NO_DELETE", "PROXMOX_NO_POWER")
    assert gates.summary() == "no_delete, no_power"
