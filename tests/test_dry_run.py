"""dry_run on write tools, and PROXMOX_DENY_TOOLS."""

import asyncio
import json

import pytest
from test_registry import ALL, DUMMY, HANDLERS, OS_DEPLOY, REAL_ARGS

from proxmox_mcp import dryrun, registry, server


class Node:
    """A fake node: answers reads from a dict of paths, records every request."""

    def __init__(self, reads=None):
        self.reads = reads or {}
        self.calls: list[tuple[str, str, dict | None]] = []

    async def request(self, method, path, data=None, params=None, body=None, **_):
        self.calls.append((method, path, data or params or body))
        if method == "GET":
            if path in self.reads:
                return {"data": self.reads[path]}
            if "/tasks/" in path and path.endswith("/status"):
                return {"data": {"status": "stopped", "exitstatus": "OK"}}
            return {"data": []}
        return {"data": "UPID:pve1:0003A1B2:01C9D3E4:6720F0A1:qmstart:100:root@pam:"}

    async def get(self, path, params=None):
        return await self.request("GET", path, params)

    async def post(self, path, data=None):
        return await self.request("POST", path, data)

    async def put(self, path, data=None):
        return await self.request("PUT", path, data)

    async def delete(self, path, params=None):
        return await self.request("DELETE", path, params)

    @property
    def writes(self):
        return [c for c in self.calls if c[0] != "GET"]


@pytest.fixture
def node(monkeypatch):
    fake = Node()
    monkeypatch.setattr(server, "proxmox", fake)
    monkeypatch.setattr(server, "PROTECTED", frozenset())
    return fake


async def call(name, **args):
    result = await server.call_tool(name, args)
    return json.loads(result.content[0].text), result.is_error


# --- which tools take it ---


def test_one_dry_run_tool_instead_of_an_input_on_every_write_tool():
    names = [t.name for t in ALL]
    assert names.count("dry_run") == 1
    assert not any("dry_run" in t.input_schema.get("properties", {}) for t in ALL)
    tool = next(t for t in ALL if t.name == "dry_run")
    assert tool.annotations.read_only_hint is True
    assert tool.input_schema["required"] == ["tool"]


def test_dry_run_tool_is_hidden_in_read_only_mode_and_by_deny():
    tools, _ = registry.build(list(registry.TOOLSETS), read_only=True)
    assert "dry_run" not in {t.name for t in tools}
    tools, _ = registry.build(list(registry.TOOLSETS), read_only=False, deny=frozenset({"dry_run"}))
    assert "dry_run" not in {t.name for t in tools}


def test_read_role_does_not_see_dry_run():
    from proxmox_mcp import auth

    assert not auth.allows("read", "dry_run")
    assert auth.allows("operator", "dry_run")


def test_no_dry_run_names_are_real_tools():
    assert registry.NO_DRY_RUN <= set(registry.all_tool_names())


@pytest.mark.parametrize(
    "tool",
    [t for t in ALL if registry.takes_dry_run(t.name) and t.name not in OS_DEPLOY],
    ids=lambda t: t.name,
)
async def test_dry_run_never_sends_a_write(tool):
    """The guarantee: whatever the tool, a dry run sends no POST, PUT or DELETE."""
    props = tool.input_schema.get("properties", {})
    args = {
        k: REAL_ARGS.get(k, (props[k].get("enum") or [DUMMY[props[k].get("type", "string")]])[0])
        for k in tool.input_schema.get("required", [])
    }
    if tool.name == "pdm_stop_task":
        args["upid"] = "UPID:localhost:00001234:0000ABCD:00000001:6720F0A1:aptupdate::root@pam:"
    inner = Node()
    planner = dryrun.DryRunClient(inner, tool.name)
    try:
        await asyncio.wait_for(HANDLERS[tool.name].handle(tool.name, args, planner), 2)
    except dryrun.Planned:
        pass
    except ValueError:
        pass  # refused its dummy arguments before any request
    assert not inner.writes, inner.writes


# --- what it returns ---


async def plan(tool, **args):
    return await call("dry_run", tool=tool, arguments=args)


async def test_dry_run_returns_the_request_and_sends_nothing(node):
    out, error = await plan("start_vm", node="pve1", vmid=100)
    assert not error
    assert out["dry_run"] is True
    assert out["request"] == {"method": "POST", "path": "/nodes/pve1/qemu/100/status/start"}
    assert "Nothing was sent" in out["note"]
    assert node.writes == []


async def test_dry_run_input_on_the_tool_itself_works_too(node):
    out, error = await call("start_vm", node="pve1", vmid=100, dry_run=True)
    assert not error and out["request"]["path"] == "/nodes/pve1/qemu/100/status/start"
    assert node.writes == []


@pytest.mark.parametrize(
    "tool, message",
    [
        ("get_vm_config", "only reads"),
        ("deploy_ubuntu_vm", "has no dry run"),
        ("", "needs tool"),
        ("nope", "Unknown"),
    ],
)
async def test_dry_run_of_a_tool_it_cannot_check(node, tool, message):
    out, error = await plan(tool, node="pve1", vmid=100)
    assert error and message in out["error"]
    assert node.calls == []


async def test_dry_run_keeps_the_callers_role(node):
    from proxmox_mcp import auth

    ci = auth.Principal("ci", "operator", "x" * 16)
    result = await server.call_tool(
        "dry_run", {"tool": "delete_vm", "arguments": {"node": "pve1", "vmid": 100}}, ci
    )
    assert result.is_error and "not allowed" in result.content[0].text
    assert node.calls == []


async def test_dry_run_ignores_wait(node):
    out, _ = await plan("start_vm", node="pve1", vmid=100, wait=True)
    assert out["request"]["path"].endswith("/status/start")
    assert node.calls == []  # no task polling either


async def test_dry_run_false_runs_the_tool(node):
    out, _ = await call("start_vm", node="pve1", vmid=100, dry_run=False)
    assert "dry_run" not in out
    assert node.writes == [("POST", "/nodes/pve1/qemu/100/status/start", None)]


async def test_dry_run_shows_which_settings_change(node):
    node.reads["/cluster/options"] = {
        "keyboard": "en-us",
        "migration": "type=secure",
        "mac_prefix": "BC:24:11",
    }
    out, _ = await plan(
        "set_cluster_options",
        keyboard="en-us",
        migration="type=insecure,network=10.10.0.0/24",
        delete="mac_prefix",
    )
    assert out["request"]["method"] == "PUT"
    assert out["request"]["changes"] == {
        "migration": {"from": "type=secure", "to": "type=insecure,network=10.10.0.0/24"},
        "mac_prefix": {"from": "BC:24:11", "to": None},
    }
    assert node.writes == []


async def test_dry_run_redacts_secrets(node):
    out, _ = await call(
        "change_user_password", userid="alice@pve", password="hunter2hunter2", dry_run=True
    )
    assert "hunter2" not in json.dumps(out)
    assert out["request"]["params"]["password"] == "***"


async def test_dry_run_still_refuses_protected_guests(node, monkeypatch):
    monkeypatch.setattr(server, "PROTECTED", frozenset({100}))
    out, error = await plan("stop_vm", node="pve1", vmid=100)
    assert error and "protected" in out["error"]
    assert node.calls == []


async def test_dry_run_still_checks_arguments(node):
    out, error = await call("start_vm", node="pve1", vmid="100/../101", dry_run=True)
    assert error and "whole number" in out["error"]


async def test_dry_run_of_add_rule_with_pos_says_a_move_follows(node):
    out, _ = await call(
        "add_cluster_firewall_rule",
        type="in",
        action="ACCEPT",
        pos=3,
        dport="22",
        proto="tcp",
        dry_run=True,
    )
    assert out["request"]["method"] == "POST"
    assert "position 3" in out["note"]
    assert node.writes == []


async def test_dry_run_is_audited(node, monkeypatch, tmp_path):
    from proxmox_mcp import audit

    log = tmp_path / "audit.jsonl"
    monkeypatch.setattr(audit, "AUDIT_LOG", str(log))
    await plan("start_vm", node="pve1", vmid=100)
    entry = json.loads(log.read_text().splitlines()[-1])
    assert entry["outcome"] == "dry_run" and entry["dry_run"] is True
    assert entry["tool"] == "start_vm"


def test_planner_refuses_unsafe_paths():
    planner = dryrun.DryRunClient(Node(), "x")
    with pytest.raises(PermissionError, match="unsafe"):
        asyncio.run(planner.post("/nodes/pve1/../access/users"))


async def test_pdm_requests_are_planned_with_their_body():
    inner = Node()
    planner = dryrun.DryRunClient(inner, "pdm_pve_start_guest")
    with pytest.raises(dryrun.Planned):
        await planner.request("POST", "/pve/remotes/pve01/qemu/100/start", body={"target": "n2"})
    assert planner.request_plan == {
        "method": "POST",
        "path": "/pve/remotes/pve01/qemu/100/start",
        "params": {"target": "n2"},
    }
    assert inner.calls == []


async def test_upload_is_planned_without_the_bytes():
    planner = dryrun.DryRunClient(Node(), "upload_to_storage")
    with pytest.raises(dryrun.Planned):
        await planner.upload("pve1", "local", "iso", "seed.iso", object())
    assert planner.request_plan["upload"] == {"filename": "seed.iso"}


# --- PROXMOX_DENY_TOOLS ---


def test_deny_names_and_patterns():
    denied = registry.parse_deny("vm_agent_exec, delete_vm_*")
    assert "vm_agent_exec" in denied
    assert "delete_vm_snapshot" in denied
    assert "delete_container" not in denied


def test_deny_empty_is_nothing():
    assert registry.parse_deny("") == frozenset()
    assert registry.parse_deny(None) == frozenset()


@pytest.mark.parametrize("value", ["vm_agent_exce", "nope_*"])
def test_deny_typo_is_an_error(value):
    with pytest.raises(ValueError, match="no tool is named"):
        registry.parse_deny(value)


def test_denied_tools_are_not_offered():
    denied = registry.parse_deny("vm_agent_exec,delete_*")
    tools, handlers = registry.build(list(registry.TOOLSETS), read_only=False, deny=denied)
    names = {t.name for t in tools}
    assert "vm_agent_exec" not in names and "vm_agent_exec" not in handlers
    assert not any(n.startswith("delete_") for n in names)
    assert "start_vm" in names


async def test_denied_tool_call_is_refused(monkeypatch, node):
    tools, handlers = registry.build(
        list(registry.TOOLSETS), read_only=False, deny=registry.parse_deny("start_vm")
    )
    monkeypatch.setattr(server, "TOOL_MODULE", handlers)
    out, error = await call("start_vm", node="pve1", vmid=100)
    assert error and "PROXMOX_DENY_TOOLS" in out["error"]
    assert node.calls == []
