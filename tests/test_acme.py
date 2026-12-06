"""ACME tools: plugin data encoding and masking, setup_acme_cloudflare and get_acme_status."""

import base64
import json
import time

import httpx
import pytest

from proxmox_mcp import audit, dryrun, gates, registry, server
from proxmox_mcp.tools import acme

TOKEN = "cfut_" + "x" * 40
ZONE = "055fc6396e0456826c7e31684284f5be"
UPID = "UPID:pve01:0010B8AA:01D49613:6B15B41F:acmeregister::root@pam:"


class FakeProxmox:
    """A node with no ACME setup yet. Records every request."""

    def __init__(self, accounts=(), plugins=(), config=None, certs=None):
        self.accounts = [{"name": a} for a in accounts]
        self.plugins = [{"plugin": p, "type": "dns", "api": "cf", "data": "CF_Token=old\nCF_Zone_ID=z"} for p in plugins]
        self.config = config or {}
        self.certs = certs or []
        self.calls = []

    async def get(self, path, params=None):
        self.calls.append(("GET", path, params))
        if path == "/cluster/acme/account":
            return {"data": self.accounts}
        if path == "/cluster/acme/tos":
            return {"data": "https://letsencrypt.org/documents/LE-SA.pdf"}
        if path == "/cluster/acme/plugins":
            return {"data": self.plugins}
        if path.startswith("/cluster/acme/plugins/"):
            return {"data": self.plugins[0]}
        if path.endswith("/config"):
            return {"data": self.config}
        if path.endswith("/certificates/info"):
            return {"data": self.certs}
        if path.endswith("/status"):
            return {"data": {"status": "stopped", "exitstatus": "OK"}}
        return {"data": None}

    async def post(self, path, data=None):
        self.calls.append(("POST", path, data))
        return {"data": UPID}

    async def put(self, path, data=None):
        self.calls.append(("PUT", path, data))
        return {"data": None}

    def writes(self):
        return [(m, p, d) for m, p, d in self.calls if m != "GET"]


def cloudflare(status="active", expires="2027-12-06T00:00:00Z", zones=True, dns=True):
    """A mock Cloudflare API. Records the paths it was asked for and the tokens it saw."""
    seen = {"paths": [], "auth": set()}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["paths"].append(request.url.path)
        seen["auth"].add(request.headers.get("authorization"))
        path = request.url.path.removeprefix("/client/v4")
        if path == "/user/tokens/verify":
            return httpx.Response(200, json={"success": True, "result": {"status": status, "expires_on": expires}})
        if path == "/zones":
            if not zones:
                return httpx.Response(403, json={"success": False, "errors": [{"message": "Unauthorized"}]})
            name = request.url.params.get("name")
            return httpx.Response(200, json={"success": True, "result": [{"id": ZONE}] if name == "ry-ops.dev" else []})
        if path == f"/zones/{ZONE}/dns_records":
            if not dns:
                return httpx.Response(403, json={"success": False, "errors": [{"message": "Authentication error"}]})
            return httpx.Response(200, json={"success": True, "result": []})
        return httpx.Response(404, json={"success": False, "errors": [{"message": "not found"}]})

    return httpx.MockTransport(handler), seen


@pytest.fixture
def cf(monkeypatch):
    monkeypatch.setenv(acme.CF_TOKEN_ENV, TOKEN)
    monkeypatch.delenv("PROXMOX_TLS_FINGERPRINT", raising=False)

    def use(**kw):
        transport, seen = cloudflare(**kw)
        monkeypatch.setattr(acme, "CF_TRANSPORT", transport)
        return seen

    return use


# --- plugin data ---


def test_plugin_data_is_base64_encoded_for_proxmox():
    encoded = acme.encode_plugin_data("CF_Token=abc\nCF_Zone_ID=123")
    assert base64.b64decode(encoded).decode() == "CF_Token=abc\nCF_Zone_ID=123\n"


def test_plugin_data_already_encoded_is_left_alone():
    encoded = base64.b64encode(b"CF_Token=abc\n").decode()
    assert acme.encode_plugin_data(encoded) == encoded


async def test_create_and_update_plugin_send_encoded_data():
    fake = FakeProxmox()
    await acme.handle("create_acme_plugin", {"id": "cf1", "type": "dns", "api": "cf", "data": "CF_Token=abc"}, fake)
    await acme.handle("update_acme_plugin", {"id": "cf1", "data": "CF_Token=def"}, fake)
    (_, _, created), (_, _, updated) = fake.writes()
    assert base64.b64decode(created["data"]).decode() == "CF_Token=abc\n"
    assert base64.b64decode(updated["data"]).decode() == "CF_Token=def\n"


async def test_reading_plugins_masks_their_credentials():
    fake = FakeProxmox(plugins=["cloudflare"])
    one = await acme.handle("get_acme_plugin", {"id": "cloudflare"}, fake)
    many = await acme.handle("list_acme_plugins", {}, fake)
    assert one["data"]["data"] == "CF_Token=***\nCF_Zone_ID=***"
    assert many["data"][0]["data"] == "CF_Token=***\nCF_Zone_ID=***"
    assert "old" not in json.dumps([one, many])


# --- setup_acme_cloudflare ---


async def test_setup_needs_the_token_in_the_environment(monkeypatch):
    monkeypatch.delenv(acme.CF_TOKEN_ENV, raising=False)
    with pytest.raises(ValueError, match="PROXMOX_ACME_CF_TOKEN isn't set"):
        await acme.handle("setup_acme_cloudflare", {"node": "pve01", "domain": "pve01.lab.ry-ops.dev"}, FakeProxmox())


def test_setup_takes_no_token_argument():
    schema = next(t for t in acme.TOOLS if t["name"] == "setup_acme_cloudflare")["inputSchema"]
    assert not any("token" in k.lower() for k in schema["properties"])


async def test_setup_from_scratch_on_staging(cf):
    seen = cf()
    fake = FakeProxmox()
    result = await acme.handle(
        "setup_acme_cloudflare",
        {"node": "pve01", "domain": "pve01.lab.ry-ops.dev", "contact": "acme@ry-ops.dev"},
        fake,
    )
    assert result["ok"] and result["environment"] == "staging" and result["order_task"] == UPID
    assert seen["auth"] == {f"Bearer {TOKEN}"}
    writes = fake.writes()
    assert [(m, p) for m, p, _ in writes] == [
        ("POST", "/cluster/acme/account"),
        ("POST", "/cluster/acme/plugins"),
        ("PUT", "/nodes/pve01/config"),
        ("POST", "/nodes/pve01/certificates/acme/certificate"),
    ]
    account, plugin, config, order = (d for _, _, d in writes)
    assert account["directory"] == acme.DIRECTORIES["staging"] and account["name"] == "staging"
    assert account["tos_url"].startswith("https://letsencrypt.org/")
    assert plugin["api"] == "cf" and plugin["validation-delay"] == 30
    assert base64.b64decode(plugin["data"]).decode() == f"CF_Token={TOKEN}\nCF_Zone_ID={ZONE}\n"
    assert config == {"acme": "account=staging", "acmedomain0": "domain=pve01.lab.ry-ops.dev,plugin=cloudflare"}
    assert order == {"force": True}
    # The token never comes back in the result.
    assert TOKEN not in json.dumps(result)
    assert any("Certificate Transparency" in w for w in result["warnings"])


async def test_setup_for_production_reuses_account_plugin_and_domain_slot(cf):
    cf()
    fake = FakeProxmox(
        accounts=["default"],
        plugins=["cloudflare"],
        config={"acme": "account=staging", "acmedomain0": "domain=other.example.com", "acmedomain1": "domain=pve01.lab.ry-ops.dev,plugin=cloudflare"},
    )
    result = await acme.handle(
        "setup_acme_cloudflare",
        {"node": "pve01", "domain": "PVE01.lab.ry-ops.dev.", "staging": False, "zone_id": ZONE},
        fake,
    )
    assert result["environment"] == "production"
    assert [(m, p) for m, p, _ in fake.writes()] == [
        ("PUT", "/cluster/acme/plugins/cloudflare"),
        ("PUT", "/nodes/pve01/config"),
        ("POST", "/nodes/pve01/certificates/acme/certificate"),
    ]
    config = fake.writes()[1][2]
    assert config == {"acme": "account=default", "acmedomain1": "domain=pve01.lab.ry-ops.dev,plugin=cloudflare"}


async def test_setup_without_contact_for_a_new_account_is_refused_before_any_write(cf):
    cf()
    fake = FakeProxmox()
    with pytest.raises(ValueError, match="needs contact"):
        await acme.handle("setup_acme_cloudflare", {"node": "pve01", "domain": "pve01.lab.ry-ops.dev"}, fake)
    assert fake.writes() == []


@pytest.mark.parametrize(
    "kw, match",
    [
        ({"status": "disabled"}, "is disabled, not active"),
        ({"dns": False}, "Cloudflare refused GET /zones/"),
        ({"zones": False}, "Pass zone_id"),
    ],
)
async def test_setup_stops_when_cloudflare_says_no(cf, kw, match):
    cf(**kw)
    fake = FakeProxmox(accounts=["staging"])
    with pytest.raises(ValueError, match=match):
        await acme.handle("setup_acme_cloudflare", {"node": "pve01", "domain": "pve01.lab.ry-ops.dev"}, fake)
    assert fake.writes() == []


@pytest.mark.parametrize("domain", ["*.lab.ry-ops.dev", "pve01", "pve01.lab.ry-ops.dev,plugin=x", ""])
async def test_setup_refuses_names_it_cannot_issue(cf, domain):
    cf()
    with pytest.raises(ValueError, match="isn't a DNS name"):
        await acme.handle("setup_acme_cloudflare", {"node": "pve01", "domain": domain}, FakeProxmox())


async def test_setup_warns_about_a_pin(cf, monkeypatch):
    cf()
    monkeypatch.setenv("PROXMOX_TLS_FINGERPRINT", "AB:CD")
    result = await acme.handle(
        "setup_acme_cloudflare", {"node": "pve01", "domain": "pve01.lab.ry-ops.dev", "contact": "a@b.dev"}, FakeProxmox()
    )
    assert any("PROXMOX_TLS_NAME=pve01.lab.ry-ops.dev" in w for w in result["warnings"])


async def test_setup_dry_run_shows_the_first_write_with_the_token_redacted(cf):
    cf()
    fake = FakeProxmox(accounts=["staging"])
    client = dryrun.DryRunClient(fake, "setup_acme_cloudflare")
    with pytest.raises(dryrun.Planned):
        await acme.handle("setup_acme_cloudflare", {"node": "pve01", "domain": "pve01.lab.ry-ops.dev"}, client)
    assert client.request_plan["path"] == "/cluster/acme/plugins"
    assert client.request_plan["params"]["data"] == "***"
    assert fake.writes() == []


def test_setup_is_gated_and_destructive():
    assert "setup_acme_cloudflare" in gates.tools_for("PROXMOX_NO_SECRETS", registry.all_tool_names())
    assert registry.is_destructive("setup_acme_cloudflare")
    assert registry.is_read_only("get_acme_status")
    assert audit.redact({"data": "secret"}, "setup_acme_cloudflare") == {"data": "***"}


@pytest.mark.parametrize("method, path", [("POST", "/cluster/acme/plugins"), ("PUT", "/cluster/acme/plugins/cloudflare")])
def test_no_secrets_refuses_plugin_writes_from_any_tool(monkeypatch, method, path):
    monkeypatch.setattr(gates, "ENABLED", {"PROXMOX_NO_SECRETS"})
    with pytest.raises(PermissionError, match="PROXMOX_NO_SECRETS"):
        gates.check_request(method, path, {"data": "x"})


# --- get_acme_status ---


def cert(days, filename="pveproxy-ssl.pem"):
    return {
        "filename": filename,
        "subject": "/CN=pve01.lab.ry-ops.dev",
        "issuer": "/C=US/O=Let's Encrypt/CN=YR2",
        "san": ["pve01.lab.ry-ops.dev"],
        "notafter": int(time.time()) + days * 86400 + 3600,
        "fingerprint": "F9:36",
    }


async def test_status_of_a_healthy_node(cf):
    cf()
    fake = FakeProxmox(
        config={"acme": "account=default", "acmedomain0": "domain=pve01.lab.ry-ops.dev,plugin=cloudflare"},
        certs=[cert(3650, "pve-ssl.pem"), cert(80)],
    )
    status = await acme.handle("get_acme_status", {"node": "pve01"}, fake)
    assert status["certificate"]["file"] == "pveproxy-ssl.pem" and status["certificate"]["days_left"] == 80
    assert status["acme"]["domains"] == {"acmedomain0": "pve01.lab.ry-ops.dev"}
    assert status["cloudflare_token"]["status"] == "active"
    assert status["warnings"] == []
    assert TOKEN not in json.dumps(status)


async def test_status_warns_about_stuck_renewal_expiring_token_and_a_pin(cf, monkeypatch):
    soon = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 10 * 86400))
    cf(expires=soon)
    monkeypatch.setenv("PROXMOX_TLS_FINGERPRINT", "AB:CD")
    fake = FakeProxmox(config={"acmedomain0": "domain=pve01.lab.ry-ops.dev"}, certs=[cert(12)])
    warnings = (await acme.handle("get_acme_status", {"node": "pve01"}, fake))["warnings"]
    assert len(warnings) == 3
    assert "renewal is failing" in warnings[0]
    assert "token expires in" in warnings[1]
    assert "PROXMOX_TLS_FINGERPRINT" in warnings[2]


async def test_status_without_acme_or_token(monkeypatch):
    monkeypatch.delenv(acme.CF_TOKEN_ENV, raising=False)
    fake = FakeProxmox(certs=[cert(3000, "pve-ssl.pem")])
    status = await acme.handle("get_acme_status", {"node": "pve01"}, fake)
    assert status["certificate"]["file"] == "pve-ssl.pem"
    assert "cloudflare_token" not in status and status["warnings"] == []


def test_new_tools_are_registered():
    names = registry.all_tool_names()
    assert {"setup_acme_cloudflare", "get_acme_status"} <= set(names)
    assert server is not None
