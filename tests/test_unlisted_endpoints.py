"""Tools that called endpoints Proxmox VE never had now call the ones it does have."""

import json
import urllib.parse

import httpx
import pytest

from proxmox_mcp import registry, server
from proxmox_mcp.client import ProxmoxClient


@pytest.fixture
def pve(monkeypatch):
    """A real ProxmoxClient over a fake Proxmox: only the paths put in `answers` exist."""

    class Pve:
        answers = {}
        sent = []

    fake = Pve()
    fake.answers, fake.sent = {}, []

    def answer(request):
        path = request.url.path.removeprefix("/api2/json")
        form = dict(urllib.parse.parse_qsl(request.content.decode())) if request.content else {}
        fake.sent.append((request.method, path, dict(request.url.params), form))
        status, data = fake.answers.get((request.method, path), (501, None))
        if status != 200:
            return httpx.Response(status, json={"data": None, "message": data or "not implemented"})
        return httpx.Response(200, json={"data": data})

    client = ProxmoxClient()
    client.base_url = "https://pve.test:8006/api2/json"
    client.token = "PVEAPIToken=test"
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(server, "proxmox", client)
    monkeypatch.setattr(server, "PROTECTED", frozenset())
    return fake


async def call(name, args):
    result = await server.call_tool(name, args)
    return result.is_error, json.loads(result.content[0].text)


# --- Ceph: the new daemon's or filesystem's name goes in the path ---


@pytest.mark.parametrize(
    ("tool", "args", "path", "form"),
    [
        ("create_ceph_mon", {}, "mon/pve1", {}),
        ("create_ceph_mon", {"monid": "a", "mon-address": "10.0.0.1"}, "mon/a", {"mon-address": "10.0.0.1"}),
        ("create_ceph_mgr", {}, "mgr/pve1", {}),
        ("create_ceph_mgr", {"id": "b"}, "mgr/b", {}),
        ("create_ceph_mds", {}, "mds/pve1", {}),
        ("create_ceph_mds", {"name": "c", "hotstandby": True}, "mds/c", {"hotstandby": "1"}),
        ("create_ceph_fs", {}, "fs/cephfs", {}),
        (
            "create_ceph_fs",
            {"name": "media", "pg_num": 64, "add-storage": True},
            "fs/media",
            {"pg_num": "64", "add-storage": "1"},
        ),
    ],
)
async def test_ceph_create_names_it_in_the_path(pve, tool, args, path, form):
    path = f"/nodes/pve1/ceph/{path}"
    pve.answers["POST", path] = (200, "UPID:pve1:...")
    failed, body = await call(tool, {"node": "pve1", **args})
    assert not failed, body
    assert pve.sent == [("POST", path, {}, form)]


# --- analyze_schedule ---


async def test_analyze_schedule_is_a_read(pve):
    path = "/cluster/jobs/schedule-analyze"
    pve.answers["GET", path] = (200, [{"timestamp": 1798333200, "utc": "Sun Dec 27 01:00:00 2026"}])
    failed, body = await call("analyze_schedule", {"schedule": "*/15", "iterations": 1})
    assert not failed, body
    assert pve.sent == [("GET", path, {"schedule": "*/15", "iterations": "1"}, {})]
    assert "analyze_schedule" in {t.name for t in registry.build(["cluster"], read_only=True)[0]}


# --- get_cluster_firewall_log ---


def nodes(**status):
    return 200, [{"node": n, "status": s} for n, s in status.items()]


async def test_cluster_firewall_log_reads_every_node(pve):
    pve.answers["GET", "/nodes"] = nodes(pve2="online", pve1="online", pve3="offline")
    for n in ("pve1", "pve2"):
        pve.answers["GET", f"/nodes/{n}/firewall/log"] = (200, [{"n": 1, "t": f"DROP on {n}"}])
    failed, body = await call("get_cluster_firewall_log", {"limit": 5, "since": 1798333200})
    assert not failed, body
    assert body["data"] == [
        {"node": "pve1", "log": [{"n": 1, "t": "DROP on pve1"}]},
        {"node": "pve2", "log": [{"n": 1, "t": "DROP on pve2"}]},
        {"node": "pve3", "error": "offline"},
    ]
    assert {s[1] for s in pve.sent} == {"/nodes", "/nodes/pve1/firewall/log", "/nodes/pve2/firewall/log"}
    assert all(s[2] == {"limit": "5", "since": "1798333200"} for s in pve.sent[1:])


async def test_cluster_firewall_log_keeps_the_nodes_that_answer(pve):
    pve.answers["GET", "/nodes"] = nodes(pve1="online", pve2="online")
    pve.answers["GET", "/nodes/pve1/firewall/log"] = (200, [])
    pve.answers["GET", "/nodes/pve2/firewall/log"] = (595, "No route to host")
    failed, body = await call("get_cluster_firewall_log", {})
    assert not failed, body
    assert body["data"][0] == {"node": "pve1", "log": []}
    assert "No route to host" in body["data"][1]["error"]


async def test_cluster_firewall_log_fails_when_no_node_can_be_read(pve):
    pve.answers["GET", "/nodes"] = nodes(pve1="online", pve2="online")
    for n in ("pve1", "pve2"):
        pve.answers["GET", f"/nodes/{n}/firewall/log"] = (403, "Permission check failed (Sys.Syslog)")
    failed, body = await call("get_cluster_firewall_log", {})
    assert failed and "Sys.Syslog" in body["error"]


# --- list_node_sdn_vnets ---


async def test_node_vnets_come_from_each_zone(pve):
    base = "/nodes/pve1/sdn/zones"
    pve.answers["GET", base] = (200, [{"zone": "lab", "status": "available"}, {"zone": "dmz", "status": "error"}])
    pve.answers["GET", f"{base}/lab/content"] = (200, [{"vnet": "v10", "status": "available"}])
    pve.answers["GET", f"{base}/dmz/content"] = (200, [{"vnet": "v20", "status": "error", "statusmsg": "no bridge"}])
    failed, body = await call("list_node_sdn_vnets", {"node": "pve1"})
    assert not failed, body
    assert body == {
        "data": [
            {"zone": "dmz", "vnet": "v20", "status": "error", "statusmsg": "no bridge"},
            {"zone": "lab", "vnet": "v10", "status": "available"},
        ]
    }


async def test_node_vnets_name_the_zones_they_could_not_read(pve):
    base = "/nodes/pve1/sdn/zones"
    pve.answers["GET", base] = (200, [{"zone": "lab"}, {"zone": "dmz"}])
    pve.answers["GET", f"{base}/lab/content"] = (200, [{"vnet": "v10"}])
    pve.answers["GET", f"{base}/dmz/content"] = (403, "Permission check failed")
    failed, body = await call("list_node_sdn_vnets", {"node": "pve1"})
    assert not failed, body
    assert body["data"] == [{"zone": "lab", "vnet": "v10"}]
    assert "Permission check failed" in body["unreadable_zones"]["dmz"]


async def test_node_without_sdn_has_no_vnets(pve):
    pve.answers["GET", "/nodes/pve1/sdn/zones"] = (200, [])
    assert await call("list_node_sdn_vnets", {"node": "pve1"}) == (False, {"data": []})
