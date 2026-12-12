"""Node packages and kernels, APT repositories, subscription, node config, bulk suspend."""

import json
import urllib.parse

import httpx
import pytest

from proxmox_mcp import audit, registry, server
from proxmox_mcp.client import ProxmoxClient

ALL, _ = registry.build(list(registry.TOOLSETS), read_only=False)
BY_NAME = {t.name: t for t in ALL}

VERSIONS = [
    {"Package": "proxmox-ve", "Version": "9.2.0", "RunningKernel": "7.3.5-1-pve", "CurrentState": "Installed"},
    {"Package": "pve-manager", "Version": "9.2.4", "CurrentState": "Installed"},
    {"Package": "proxmox-kernel-helper", "Version": "9.0.4", "CurrentState": "Installed"},
    {"Package": "proxmox-kernel-7.0", "Version": "7.0.14-30", "CurrentState": "Installed"},
    {"Package": "proxmox-kernel-7.0.14-30-pve-signed", "Version": "7.0.14-30", "CurrentState": "Installed"},
    {"Package": "proxmox-kernel-7.3", "Version": "7.3.5-1", "CurrentState": "Installed"},
    {"Package": "proxmox-kernel-7.3.5-1-pve-signed", "Version": "7.3.5-1", "CurrentState": "Installed"},
    {"Package": "proxmox-kernel-6.17.2-1-pve-signed", "Version": "6.17.2-1", "CurrentState": "ConfigFiles"},
]


@pytest.fixture
def sent(monkeypatch):
    """A real ProxmoxClient over a fake transport: (method, path, query, form) per request."""
    requests = []

    def answer(request):
        form = dict(urllib.parse.parse_qsl(request.content.decode())) if request.content else {}
        path = request.url.path.removeprefix("/api2/json")
        requests.append((request.method, path, dict(request.url.params), form))
        data = VERSIONS if path.endswith("/apt/versions") else None
        return httpx.Response(200, json={"data": data})

    client = ProxmoxClient()
    client.base_url = "https://pve.test:8006/api2/json"
    client.token = "PVEAPIToken=test"
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(server, "proxmox", client)
    monkeypatch.setattr(server, "PROTECTED", frozenset())
    return requests


async def call(name, args):
    result = await server.call_tool(name, args)
    return result.is_error, result.content[0].text


async def test_kernel_summary(sent):
    failed, body = await call("get_node_kernel", {"node": "pve1"})
    assert not failed, body
    summary = json.loads(body)
    assert summary["running_kernel"] == "7.3.5-1-pve"
    assert summary["running_series"] == "7.3"
    assert summary["installed_series"] == ["7.0", "7.3"]
    # Kernel images only: not the helper, not removed kernels with only config files left.
    assert [p["package"] for p in summary["kernel_packages"]] == [
        "proxmox-kernel-7.0", "proxmox-kernel-7.0.14-30-pve-signed",
        "proxmox-kernel-7.3", "proxmox-kernel-7.3.5-1-pve-signed",
    ]
    assert sent == [("GET", "/nodes/pve1/apt/versions", {}, {})]


def test_kernel_summary_without_data():
    from proxmox_mcp.tools import nodes

    assert nodes._kernel_summary({"data": []}) == {
        "running_kernel": None, "running_series": None, "installed_series": [], "kernel_packages": []}


@pytest.mark.parametrize("tool, args, expected", [
    ("get_node_apt_versions", {"node": "pve1"}, ("GET", "/nodes/pve1/apt/versions", {}, {})),
    ("get_node_apt_history", {"node": "pve1", "package": "proxmox-kernel-7.3", "limit": 5},
     ("GET", "/nodes/pve1/apt/history", {"package": "proxmox-kernel-7.3", "limit": "5"}, {})),
    ("get_node_apt_repositories", {"node": "pve1"}, ("GET", "/nodes/pve1/apt/repositories", {}, {})),
    # The journal API has no limit parameter: Proxmox VE 9.3.1 answers 400 if one is sent.
    # A limit from an older caller becomes lastentries; an explicit lastentries wins.
    ("get_node_journal", {"node": "pve1", "lastentries": 50, "limit": 10},
     ("GET", "/nodes/pve1/journal", {"lastentries": "50"}, {})),
    ("get_node_journal", {"node": "pve1", "limit": 10},
     ("GET", "/nodes/pve1/journal", {"lastentries": "10"}, {})),
    ("refresh_node_apt_index", {"node": "pve1", "notify": True}, ("POST", "/nodes/pve1/apt/update", {}, {"notify": "1"})),
    ("set_node_apt_repository",
     {"node": "pve1", "path": "/etc/apt/sources.list.d/pve-enterprise.sources", "index": 0, "enabled": False},
     ("POST", "/nodes/pve1/apt/repositories", {},
      {"path": "/etc/apt/sources.list.d/pve-enterprise.sources", "index": "0", "enabled": "0"})),
    ("add_node_apt_repository", {"node": "pve1", "handle": "no-subscription"},
     ("PUT", "/nodes/pve1/apt/repositories", {}, {"handle": "no-subscription"})),
    ("set_node_subscription_key", {"node": "pve1", "key": "pve2c-0123456789"},
     ("PUT", "/nodes/pve1/subscription", {}, {"key": "pve2c-0123456789"})),
    ("refresh_node_subscription", {"node": "pve1", "force": True}, ("POST", "/nodes/pve1/subscription", {}, {"force": "1"})),
    ("delete_node_subscription", {"node": "pve1"}, ("DELETE", "/nodes/pve1/subscription", {}, {})),
    ("get_node_config", {"node": "pve1", "property": "wakeonlan"}, ("GET", "/nodes/pve1/config", {"property": "wakeonlan"}, {})),
    ("set_node_config", {"node": "pve1", "wakeonlan": "mac=aa:bb:cc:dd:ee:ff", "startall-onboot-delay": 30},
     ("PUT", "/nodes/pve1/config", {}, {"wakeonlan": "mac=aa:bb:cc:dd:ee:ff", "startall-onboot-delay": "30"})),
    ("node_suspendall", {"node": "pve1", "vms": "200,201"}, ("POST", "/nodes/pve1/suspendall", {}, {"vms": "200,201"})),
    ("bulk_suspend_guests", {"vms": "200,201", "to-disk": True},
     ("POST", "/cluster/bulk-action/guest/suspend", {}, {"vms": "200,201", "to-disk": "1"})),
])
async def test_requests(sent, tool, args, expected):
    failed, body = await call(tool, args)
    assert not failed, body
    assert sent == [expected]


@pytest.mark.parametrize("tool, args", [
    ("node_suspendall", {"node": "pve1"}),
    ("bulk_suspend_guests", {}),
])
async def test_suspending_everything_needs_a_list_while_guests_are_protected(sent, monkeypatch, tool, args):
    monkeypatch.setattr(server, "PROTECTED", frozenset({100}))
    failed, body = await call(tool, args)
    assert failed and "vms" in body
    assert sent == []


def test_subscription_key_is_redacted_in_the_audit_log():
    assert audit.redact({"node": "pve1", "key": "pve2c-0123456789"}, "set_node_subscription_key") == {
        "node": "pve1", "key": "***"}


def test_safety_classes():
    for tool in ("get_node_kernel", "get_node_apt_versions", "get_node_apt_history", "get_node_apt_repositories"):
        assert BY_NAME[tool].annotations.read_only_hint is True, tool
    assert BY_NAME["delete_node_subscription"].annotations.destructive_hint is True
    for tool in ("refresh_node_apt_index", "set_node_apt_repository", "add_node_apt_repository", "set_node_config",
                 "node_suspendall", "bulk_suspend_guests"):
        assert BY_NAME[tool].annotations.read_only_hint is False, tool
        assert BY_NAME[tool].annotations.destructive_hint is False, tool


def test_index_refresh_and_bulk_suspend_can_wait():
    assert "wait" in BY_NAME["refresh_node_apt_index"].input_schema["properties"]
    assert "wait" in BY_NAME["bulk_suspend_guests"].input_schema["properties"]


def _failing(monkeypatch, status, message):
    """A ProxmoxClient whose every request gets this Proxmox error."""
    def answer(request):
        return httpx.Response(status, json={"data": None, "message": message})

    client = ProxmoxClient()
    client.base_url = "https://pve.test:8006/api2/json"
    client.token = "PVEAPIToken=test"
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(server, "proxmox", client)
    monkeypatch.setattr(server, "PROTECTED", frozenset())


async def test_apt_history_on_a_node_without_it_says_why(monkeypatch):
    # Live on Proxmox VE 9.2.24: GET /nodes/{node}/apt/history answers 501.
    _failing(monkeypatch, 501, "Method 'GET /nodes/pve1/apt/history' not implemented")
    failed, body = await call("get_node_apt_history", {"node": "pve1"})
    assert failed
    assert "no APT history API" in body and "9.2" in body and "/var/log/apt/history.log" in body


async def test_scan_without_datastore_allocate_says_which_privilege(monkeypatch):
    # Live on Proxmox VE 9.2.24 with a PVEAuditor token: every scan type answers 403.
    _failing(monkeypatch, 403, "Permission check failed (/storage, Datastore.Allocate)")
    failed, body = await call("get_node_scan", {"node": "pve1", "type": "zfs"})
    assert failed
    assert "403" in body and "Datastore.Allocate" in body and "PVEAuditor" in body


async def test_apt_versions_labels_installed_and_candidate(monkeypatch):
    # Proxmox's fields, as a live node returns them: OldVersion installed, Version candidate.
    live = [
        {"Package": "pve-manager", "OldVersion": "9.2.24", "Version": "9.3.1", "CurrentState": "Installed"},
        {"Package": "proxmox-kernel-helper", "OldVersion": "9.2.2", "Version": "9.2.2", "CurrentState": "Installed"},
    ]

    def answer(request):
        return httpx.Response(200, json={"data": live})

    client = ProxmoxClient()
    client.base_url = "https://pve.test:8006/api2/json"
    client.token = "PVEAPIToken=test"
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(server, "proxmox", client)
    failed, body = await call("get_node_apt_versions", {"node": "pve1"})
    assert not failed, body
    manager, helper = json.loads(body)["data"]
    assert (manager["installed"], manager["candidate"], manager["upgradable"]) == ("9.2.24", "9.3.1", True)
    assert (helper["installed"], helper["candidate"], helper["upgradable"]) == ("9.2.2", "9.2.2", False)
    assert manager["OldVersion"] == "9.2.24" and manager["Version"] == "9.3.1"


T0 = 1797094000  # an entry every 10 s from here: seqnum 1 at T0 + 10 ... seqnum 6 at T0 + 60
ENTRIES = [(n, T0 + 10 * n, f"entry {n}") for n in range(1, 7)]


def cursor(seqnum, at, journal="5eq"):
    return f"s={journal};i={seqnum:x};b=b007;m={seqnum:x};t={at * 1_000_000:x};x=f00d"


@pytest.fixture
def journal(monkeypatch):
    """A node journal that answers like Proxmox VE 9.3, including its empty 200 for a start
    point plus lastentries or for two start points. Records each request's query."""
    requests = []

    def answer(request):
        q = dict(request.url.params)
        requests.append(q)
        starts = {"since", "startcursor"} & q.keys()
        if len(starts) > 1 or (starts and "lastentries" in q):
            return httpx.Response(200, content=b"", headers={"content-type": "application/json"})
        seq = lambda c: int(dict(p.split("=") for p in c.split(";"))["i"], 16)  # noqa: E731
        kept = [
            e for e in ENTRIES
            if ("since" not in q or e[1] >= int(q["since"]))
            and ("until" not in q or e[1] <= int(q["until"]))
            and ("startcursor" not in q or e[0] >= seq(q["startcursor"]))
            and ("endcursor" not in q or e[0] <= seq(q["endcursor"]))
        ]
        if "lastentries" in q:
            kept = kept[-int(q["lastentries"]):]
        data = [cursor(*kept[0][:2]), *(e[2] for e in kept), cursor(*kept[-1][:2])] if kept else []
        return httpx.Response(200, json={"data": data, "success": 1})

    client = ProxmoxClient()
    client.base_url = "https://pve.test:8006/api2/json"
    client.token = "PVEAPIToken=test"
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(server, "proxmox", client)
    return requests


async def journal_lines(args):
    failed, body = await call("get_node_journal", {"node": "pve1", **args})
    assert not failed, body
    return json.loads(body)["data"]


@pytest.mark.parametrize("args, query", [
    ({"since": T0 + 15, "lastentries": 2}, {"lastentries": "2"}),
    ({"startcursor": cursor(2, T0 + 20), "lastentries": 2}, {"lastentries": "2"}),
    # An old caller's limit becomes lastentries.
    ({"since": T0 + 15, "limit": 2}, {"lastentries": "2"}),
])
async def test_journal_start_point_far_back_takes_one_bounded_read(journal, args, query):
    """More than N entries follow the start point: the newest N are the answer, read with
    lastentries alone, so nothing from the start point onward is pulled through the API."""
    assert await journal_lines(args) == [cursor(5, T0 + 50), "entry 5", "entry 6", cursor(6, T0 + 60)]
    assert journal == [query]


@pytest.mark.parametrize("args, second", [
    ({"since": T0 + 45, "lastentries": 3}, {"since": str(T0 + 45)}),
    ({"startcursor": cursor(5, T0 + 50), "lastentries": 3}, {"startcursor": cursor(5, T0 + 50)}),
    # A cursor from another journal file: compared by time instead.
    ({"startcursor": cursor(5, T0 + 50, journal="0ther"), "lastentries": 3}, {"startcursor": cursor(5, T0 + 50, journal="0ther")}),
])
async def test_journal_few_entries_after_the_start_point_reads_from_it(journal, args, second):
    """Fewer than N entries follow the start point: read from it and keep them all."""
    assert await journal_lines(args) == ["entry 5", "entry 6", cursor(6, T0 + 60)]
    assert journal == [{"lastentries": "3"}, second]


async def test_journal_start_point_keeps_the_end_point(journal):
    lines = await journal_lines({"since": T0 + 15, "until": T0 + 45, "lastentries": 2})
    assert lines == [cursor(3, T0 + 30), "entry 3", "entry 4", cursor(4, T0 + 40)]
    assert journal == [{"until": str(T0 + 45), "lastentries": "2"}]
    lines = await journal_lines({"since": T0 + 35, "until": T0 + 45, "lastentries": 2})
    assert lines == ["entry 4", cursor(4, T0 + 40)]
    assert journal[1:] == [{"until": str(T0 + 45), "lastentries": "2"}, {"since": str(T0 + 35), "until": str(T0 + 45)}]


async def test_journal_lastentries_without_a_start_point_goes_to_proxmox(journal):
    lines = await journal_lines({"until": T0 + 45, "lastentries": 2})
    assert journal == [{"until": str(T0 + 45), "lastentries": "2"}]
    assert lines == [cursor(3, T0 + 30), "entry 3", "entry 4", cursor(4, T0 + 40)]


async def test_journal_refuses_two_start_points(journal):
    failed, body = await call("get_node_journal", {"node": "pve1", "since": T0, "startcursor": cursor(1, T0)})
    assert failed and "since or startcursor" in body
    assert journal == []


async def test_an_empty_success_body_is_reported_plainly(sent, monkeypatch):
    server.proxmox.client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"")))
    failed, body = await call("get_node_report", {"node": "pve1"})
    assert failed
    assert "empty body" in body and "Expecting value" not in body


def test_last_journal_entries_edges():
    from proxmox_mcp.tools import nodes
    lines = [cursor(1, T0), "a", "b", cursor(2, T0 + 10)]
    assert nodes._last_journal_entries({"data": lines}, 0) == {"data": [cursor(2, T0 + 10)]}
    assert nodes._last_journal_entries({"data": lines}, 99) == {"data": lines[1:]}
    assert nodes._last_journal_entries({"data": []}, 3) == {"data": []}
    assert nodes._last_journal_entries({"data": None}, 3) == {"data": None}


def test_starts_at_or_after_cannot_tell_so_says_no():
    from proxmox_mcp.tools import nodes
    read = {"data": [cursor(3, T0 + 30), "x", cursor(3, T0 + 30)]}
    assert nodes._starts_at_or_after(read, {"since": T0 + 30})
    assert not nodes._starts_at_or_after(read, {"since": T0 + 31})
    assert not nodes._starts_at_or_after(read, {"since": "yesterday"})
    assert not nodes._starts_at_or_after(read, {"startcursor": "not a cursor"})
    assert not nodes._starts_at_or_after({"data": ["no cursor"]}, {"since": T0})
    assert not nodes._starts_at_or_after(None, {"since": T0})
