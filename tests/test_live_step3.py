"""Fixes from live test step 3 (writes on Proxmox VE 9.2.24)."""

import urllib.parse

import httpx
import pytest

from proxmox_mcp import server
from proxmox_mcp.client import ProxmoxClient


def fake(monkeypatch, answer=None):
    requests = []

    def handler(request):
        form = dict(urllib.parse.parse_qsl(request.content.decode())) if request.content else {}
        requests.append((request.method, request.url.path.removeprefix("/api2/json"), form))
        return answer(request) if answer else httpx.Response(200, json={"data": None})

    client = ProxmoxClient()
    client.base_url = "https://pve.test:8006/api2/json"
    client.token = "PVEAPIToken=test"
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(server, "proxmox", client)
    monkeypatch.setattr(server, "PROTECTED", frozenset())
    return requests


async def call(name, args):
    result = await server.call_tool(name, args)
    return result.is_error, result.content[0].text


RULE = {"type": "in", "action": "DROP", "proto": "tcp", "dport": "9", "enable": 0}


@pytest.mark.parametrize(
    "name,args,rules",
    [
        ("add_node_firewall_rule", {"node": "pve"}, "/nodes/pve/firewall/rules"),
        ("add_cluster_firewall_rule", {}, "/cluster/firewall/rules"),
        ("add_firewall_group_rule", {"group": "web"}, "/cluster/firewall/groups/web"),
        ("add_vm_firewall_rule", {"node": "pve", "vmid": 101}, "/nodes/pve/qemu/101/firewall/rules"),
        ("add_container_firewall_rule", {"node": "pve", "vmid": 102}, "/nodes/pve/lxc/102/firewall/rules"),
    ],
)
async def test_new_rule_is_moved_to_pos(monkeypatch, name, args, rules):
    # Live: Proxmox put a rule sent with pos=2 on top, and moveto=2 from the top landed at 1.
    sent = fake(monkeypatch)
    failed, body = await call(name, {**args, **RULE, "pos": 2})
    assert not failed, body
    assert sent[0][0] == "POST" and sent[0][1] == rules and "pos" not in sent[0][2]
    assert sent[1] == ("PUT", f"{rules}/0", {"moveto": "3"})


@pytest.mark.parametrize("extra", [{}, {"pos": 0}])
async def test_rule_on_top_needs_no_move(monkeypatch, extra):
    sent = fake(monkeypatch)
    failed, body = await call("add_node_firewall_rule", {"node": "pve", **RULE, **extra})
    assert not failed, body
    assert [m for m, *_ in sent] == ["POST"]


async def test_option_the_node_lacks_says_so(monkeypatch):
    def refuse(request):
        return httpx.Response(
            400,
            json={
                "errors": {
                    "sync-time-on-resume": "property is not defined in schema and the schema does not allow additional properties"
                },
                "data": None,
            },
        )

    fake(monkeypatch, refuse)
    failed, body = await call("resume_vm", {"node": "pve", "vmid": 101, "sync-time-on-resume": True})
    assert failed
    assert "sync-time-on-resume" in body and "newer release" in body
