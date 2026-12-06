"""ACME/TLS certificate tools: accounts, plugins, certificates, node certs.

setup_acme_cloudflare gets a node a Let's Encrypt certificate through Cloudflare DNS (the DNS-01
challenge), so the node needn't be reachable from the internet. Its Cloudflare API token comes
from the server's environment, never from a tool argument, so it doesn't pass through the model:

    PROXMOX_ACME_CF_TOKEN   Cloudflare API token with Zone > DNS > Edit on the zone (the
                            "Edit zone DNS" template), ideally with an expiry date

Proxmox keeps DNS plugin credentials in clear text and returns them when the plugin is read, so
get_acme_plugin and list_acme_plugins mask every value in a plugin's `data`.
"""

from __future__ import annotations

import base64
import binascii
import datetime
import os
import re
from typing import Any

import httpx

from .. import gates, tasks
from ..client import ProxmoxClient

CF_TOKEN_ENV = "PROXMOX_ACME_CF_TOKEN"
CF_API = "https://api.cloudflare.com/client/v4"
# Tests swap in an httpx.MockTransport.
CF_TRANSPORT: httpx.AsyncBaseTransport | None = None
DIRECTORIES = {
    "production": "https://acme-v02.api.letsencrypt.org/directory",
    "staging": "https://acme-staging-v02.api.letsencrypt.org/directory",
}
# Proxmox renews ACME certificates 30 days before they expire; less than this means renewal
# has been failing.
CERT_WARN_DAYS = 25
TOKEN_WARN_DAYS = 30
_DOMAIN = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_ZONE_ID = re.compile(r"^[0-9a-f]{32}$")

NODE = {"type": "string", "description": "Node name (e.g. pve01)"}
OPT_STR = lambda desc: {"type": "string", "description": desc}  # noqa: E731
OPT_BOOL = lambda desc: {"type": "boolean", "description": desc}  # noqa: E731


TOOLS = [
    # --- ACME accounts ---
    {
        "name": "list_acme_accounts",
        "description": "List registered ACME accounts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_acme_account",
        "description": "Get details of an ACME account.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": OPT_STR("Account name (default 'default')"),
            },
            "required": ["name"],
        },
    },
    {
        "name": "register_acme_account",
        "description": "Register a new ACME account (Let's Encrypt).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": OPT_STR("Account name"),
                "contact": OPT_STR("Email address for registration"),
                "directory": OPT_STR("ACME directory URL (default Let's Encrypt)"),
                "tos_url": OPT_STR("Terms of service URL to accept"),
            },
            "required": ["contact"],
        },
    },
    {
        "name": "deregister_acme_account",
        "description": "Deregister an ACME account.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": OPT_STR("Account name"),
            },
            "required": ["name"],
        },
    },
    # --- ACME plugins ---
    {
        "name": "list_acme_plugins",
        "description": "List ACME challenge plugins. Credential values in each plugin's data are masked.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "type": OPT_STR("Filter by type: dns or standalone"),
            },
        },
    },
    {
        "name": "get_acme_plugin",
        "description": "Get an ACME plugin configuration. Credential values in its data are masked.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": OPT_STR("Plugin ID"),
            },
            "required": ["id"],
        },
    },
    {
        "name": "create_acme_plugin",
        "description": "Create an ACME DNS challenge plugin.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": OPT_STR("Plugin ID"),
                "type": OPT_STR("Plugin type: dns or standalone"),
                "api": OPT_STR(
                    "Proxmox's ID for the DNS provider API: cf for Cloudflare, aws for Route 53, "
                    "hetzner, ... (list_acme_challenge_schemas lists them)"
                ),
                "data": OPT_STR(
                    "API credentials as KEY=value lines, e.g. CF_Token=...; base64-encoded for you. "
                    "For Cloudflare, setup_acme_cloudflare keeps the token out of the conversation"
                ),
                "disable": OPT_BOOL("Disable this plugin"),
                "validation-delay": OPT_STR("Validation delay in seconds"),
            },
            "required": ["id", "type"],
        },
    },
    {
        "name": "update_acme_plugin",
        "description": "Update an ACME plugin.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": OPT_STR("Plugin ID"),
                "data": OPT_STR("API credentials as KEY=value lines; base64-encoded for you"),
                "disable": OPT_BOOL("Disable plugin"),
                "delete": OPT_STR("Keys to delete"),
                "digest": OPT_STR("Config digest"),
            },
            "required": ["id"],
        },
    },
    {
        "name": "delete_acme_plugin",
        "description": "Delete an ACME plugin.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": OPT_STR("Plugin ID"),
            },
            "required": ["id"],
        },
    },
    # --- Node certificates ---
    {
        "name": "get_node_certificates",
        "description": "Get certificate info for a node.",
        "inputSchema": {
            "type": "object",
            "properties": {"node": NODE},
            "required": ["node"],
        },
    },
    {
        "name": "order_node_acme_cert",
        "description": "Order or renew an ACME certificate for a node.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node": NODE,
                "force": OPT_BOOL("Force renewal even if not expiring"),
            },
            "required": ["node"],
        },
    },
    {
        "name": "revoke_node_acme_cert",
        "description": "Revoke the ACME certificate for a node.",
        "inputSchema": {
            "type": "object",
            "properties": {"node": NODE},
            "required": ["node"],
        },
    },
    {
        "name": "upload_node_custom_cert",
        "description": "Upload a custom TLS certificate for a node.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node": NODE,
                "certificates": OPT_STR("PEM-encoded certificate chain"),
                "key": OPT_STR("PEM-encoded private key"),
                "force": OPT_BOOL("Overwrite existing certificate"),
                "restart": OPT_BOOL("Restart services after upload"),
            },
            "required": ["node", "certificates"],
        },
    },
    {
        "name": "delete_node_custom_cert",
        "description": "Delete the custom TLS certificate for a node (reverts to self-signed).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node": NODE,
                "restart": OPT_BOOL("Restart services after deletion"),
            },
            "required": ["node"],
        },
    },
    # --- ACME metadata / directories ---
    {
        "name": "list_acme_directories",
        "description": "List available ACME directory URLs (Let's Encrypt, staging, etc.).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_acme_tos",
        "description": "Get the Terms of Service URL for an ACME directory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "directory": OPT_STR("ACME directory URL"),
            },
        },
    },
    {
        "name": "list_acme_challenge_schemas",
        "description": "List available ACME DNS challenge schemas (supported DNS providers).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    # --- Guided setup and health ---
    {
        "name": "setup_acme_cloudflare",
        "description": (
            "Get a node a Let's Encrypt certificate through Cloudflare DNS (DNS-01), so it needn't "
            "be reachable from the internet. Checks the Cloudflare token (from the server's "
            f"{CF_TOKEN_ENV}, never an argument) and its access to the zone, registers the ACME "
            "account if needed, creates or updates the 'cloudflare' DNS plugin, sets the node's "
            "domain, then orders the certificate. Proxmox renews it by itself. Use staging first: "
            "its certificates aren't trusted but prove the setup without Let's Encrypt's rate "
            "limits. The order restarts pveproxy with the new certificate, which breaks a "
            "PROXMOX_TLS_FINGERPRINT pin; check it by name instead (PROXMOX_VERIFY_SSL=true, "
            "PROXMOX_TLS_NAME). Every certificate's names are published in Certificate "
            "Transparency logs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "node": NODE,
                "domain": OPT_STR("Name to issue the certificate for, e.g. pve01.lab.example.com"),
                "zone_id": OPT_STR(
                    "Cloudflare zone ID (32 hex digits, on the zone's Overview page). Optional when "
                    "the token can read zones (Zone > Zone > Read)"
                ),
                "contact": OPT_STR("Email for the ACME account; needed only to register a new one"),
                "staging": OPT_BOOL(
                    "Use Let's Encrypt staging (default true): an untrusted test certificate. "
                    "Set false for a trusted one"
                ),
                "validation_delay": {
                    "type": "integer",
                    "description": "Seconds to wait for the TXT record to propagate (default 30)",
                },
            },
            "required": ["node", "domain"],
        },
    },
    {
        "name": "get_acme_status",
        "description": (
            "A node's certificate and ACME health: the certificate pveproxy serves (issuer, "
            "names, days left), its ACME account and domains, and, when the server has "
            f"{CF_TOKEN_ENV}, whether that Cloudflare token is active and when it expires. "
            "Warns when renewal looks stuck, when the token expires within 30 days, and when a "
            "PROXMOX_TLS_FINGERPRINT pin will break at the next renewal."
        ),
        "inputSchema": {"type": "object", "properties": {"node": NODE}, "required": ["node"]},
    },
]


# --- Plugin credentials ------------------------------------------------------------------------


def encode_plugin_data(data: str) -> str:
    """Proxmox takes DNS plugin data base64-encoded. Encode KEY=value lines; leave data that
    is already base64 of such lines as it is."""
    text = data.strip()
    if re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", text):
        try:
            decoded = base64.b64decode(text, validate=True).decode()
        except (binascii.Error, UnicodeDecodeError):
            decoded = ""
        if "=" in decoded:
            return text
    return base64.b64encode((text + "\n").encode()).decode()


def mask_plugin_data(data: Any) -> Any:
    """KEY=*** for every KEY=value line: Proxmox returns DNS API credentials in clear text."""
    if not isinstance(data, str):
        return data
    return "\n".join(
        f"{line.split('=', 1)[0]}=***" if "=" in line else "***" for line in data.splitlines() if line
    )


def _masked(result: Any) -> Any:
    data = result.get("data") if isinstance(result, dict) else None
    if isinstance(data, dict) and "data" in data:
        return {**result, "data": {**data, "data": mask_plugin_data(data["data"])}}
    if isinstance(data, list):
        return {
            **result,
            "data": [
                {**p, "data": mask_plugin_data(p["data"])} if isinstance(p, dict) and "data" in p else p
                for p in data
            ],
        }
    return result


# --- Cloudflare ----------------------------------------------------------------------------------


async def _cloudflare(token: str, path: str, params: dict[str, Any] | None = None) -> Any:
    """GET a Cloudflare API path with the token. Raises ValueError with Cloudflare's reason."""
    async with httpx.AsyncClient(base_url=CF_API, timeout=20.0, transport=CF_TRANSPORT) as cf:
        try:
            response = await cf.get(path, params=params, headers={"Authorization": f"Bearer {token}"})
        except httpx.TransportError as e:
            raise ConnectionError(f"Can't reach the Cloudflare API: {e or type(e).__name__}") from e
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.is_error or not body.get("success"):
        errors = "; ".join(str(e.get("message", e)) for e in body.get("errors") or []) or response.reason_phrase
        raise ValueError(f"Cloudflare refused GET {path}: {response.status_code} {errors}")
    return body.get("result")


def _days_until(when: str | int | None) -> int | None:
    if when in (None, ""):
        return None
    if isinstance(when, int):
        moment = datetime.datetime.fromtimestamp(when, datetime.timezone.utc)
    else:
        moment = datetime.datetime.fromisoformat(str(when).replace("Z", "+00:00"))
    return (moment - datetime.datetime.now(datetime.timezone.utc)).days


async def cloudflare_token_status(token: str) -> dict[str, Any]:
    """Whether the token is active and when it expires. Never includes the token."""
    result = await _cloudflare(token, "/user/tokens/verify")
    expires = result.get("expires_on")
    return {"status": result.get("status"), "expires_on": expires, "days_left": _days_until(expires)}


def _token() -> str:
    token = os.getenv(CF_TOKEN_ENV, "").strip()
    if not token:
        raise ValueError(
            f"{CF_TOKEN_ENV} isn't set on the server. Create a Cloudflare API token from the "
            "'Edit zone DNS' template, limited to the zone and with an expiry date, set it in the "
            "server's environment (not in the conversation) and restart the server."
        )
    return token


async def _zone_id(token: str, domain: str, zone_id: str | None) -> str:
    if zone_id:
        if not _ZONE_ID.fullmatch(zone_id):
            raise ValueError(f"zone_id {zone_id!r} isn't a Cloudflare zone ID (32 hex digits)")
        return zone_id
    labels = domain.split(".")
    for i in range(len(labels) - 1):
        candidate = ".".join(labels[i:])
        try:
            zones = await _cloudflare(token, "/zones", {"name": candidate})
        except ValueError as e:
            raise ValueError(
                f"Couldn't look up the zone for {domain} ({e}). Pass zone_id (the zone's "
                "Overview page shows it), or give the token Zone > Zone > Read."
            ) from e
        if zones:
            return str(zones[0]["id"])
    raise ValueError(f"No Cloudflare zone this token can see contains {domain}. Pass zone_id.")


# --- Guided setup --------------------------------------------------------------------------------


def _acme_domains(config: dict[str, Any]) -> dict[str, str]:
    """acmedomainN key -> its domain, from a node's config."""
    found = {}
    for key, value in config.items():
        if re.fullmatch(r"acmedomain\d+", key):
            m = re.search(r"(?:^|,)(?:domain=)?([^,=]+)(?:,|$)", str(value))
            found[key] = m.group(1) if m else ""
    return found


async def setup_acme_cloudflare(args: dict[str, Any], client: ProxmoxClient) -> dict[str, Any]:
    # Refuse under PROXMOX_NO_SECRETS before anything else, Cloudflare included.
    gates.check_request("POST", "/cluster/acme/plugins")
    node = args["node"]
    domain = str(args["domain"]).strip().lower().rstrip(".")
    if not _DOMAIN.fullmatch(domain):
        raise ValueError(f"{domain!r} isn't a DNS name a certificate can be issued for")
    staging = args.get("staging", True) is not False
    environment = "staging" if staging else "production"
    account = "staging" if staging else "default"
    plugin = "cloudflare"
    delay = int(args.get("validation_delay", 30))
    if not 0 <= delay <= 172800:
        raise ValueError("validation_delay must be 0 to 172800 seconds")

    token = _token()
    steps: list[str] = []
    warnings: list[str] = []
    token_status = await cloudflare_token_status(token)
    if token_status["status"] != "active":
        raise ValueError(f"The Cloudflare token in {CF_TOKEN_ENV} is {token_status['status']}, not active")
    if token_status["days_left"] is None:
        warnings.append("The Cloudflare token never expires. One with an expiry date limits the damage if it leaks.")
    elif token_status["days_left"] < TOKEN_WARN_DAYS:
        warnings.append(f"The Cloudflare token expires in {token_status['days_left']} days; renewals fail after that.")
    zone = await _zone_id(token, domain, args.get("zone_id"))
    await _cloudflare(token, f"/zones/{zone}/dns_records", {"per_page": 1})
    steps.append(f"Cloudflare token active and can reach zone {zone}")

    accounts = {a.get("name") for a in (await client.get("/cluster/acme/account")).get("data") or []}
    if account in accounts:
        steps.append(f"ACME account '{account}' already registered")
    else:
        if not args.get("contact"):
            raise ValueError(f"Registering ACME account '{account}' needs contact (an email address)")
        directory = DIRECTORIES[environment]
        tos = (await client.get("/cluster/acme/tos", {"directory": directory})).get("data")
        body = {"name": account, "contact": args["contact"], "directory": directory}
        if tos:
            body["tos_url"] = tos
        upid = (await client.post("/cluster/acme/account", body)).get("data")
        outcome = await tasks.wait(client, upid, timeout=120)
        if not outcome.get("ok"):
            return {"ok": False, "step": "register ACME account", "task": outcome, "steps": steps}
        steps.append(f"Registered ACME account '{account}' with Let's Encrypt {environment}")

    data = encode_plugin_data(f"CF_Token={token}\nCF_Zone_ID={zone}")
    plugins = {p.get("plugin") for p in (await client.get("/cluster/acme/plugins")).get("data") or []}
    if plugin in plugins:
        await client.put(f"/cluster/acme/plugins/{plugin}", {"data": data, "validation-delay": delay})
        steps.append(f"Updated DNS plugin '{plugin}'")
    else:
        await client.post(
            "/cluster/acme/plugins",
            {"id": plugin, "type": "dns", "api": "cf", "data": data, "validation-delay": delay},
        )
        steps.append(f"Created DNS plugin '{plugin}' (Proxmox's cf API)")

    config = (await client.get(f"/nodes/{node}/config")).get("data") or {}
    domains = _acme_domains(config)
    key = next((k for k, d in domains.items() if d == domain), None)
    if key is None:
        free = [f"acmedomain{i}" for i in range(6) if f"acmedomain{i}" not in domains]
        if not free:
            raise ValueError(f"{node} already has 6 ACME domains; remove one first")
        key = free[0]
    await client.put(
        f"/nodes/{node}/config", {"acme": f"account={account}", key: f"domain={domain},plugin={plugin}"}
    )
    steps.append(f"Set {node} to use account '{account}' and {key}: {domain} via '{plugin}'")

    upid = (await client.post(f"/nodes/{node}/certificates/acme/certificate", {"force": True})).get("data")
    steps.append("Ordered the certificate")
    if staging:
        warnings.append(
            "Staging certificates aren't trusted. Once this works, run again with staging: false."
        )
    if os.getenv("PROXMOX_TLS_FINGERPRINT"):
        warnings.append(
            "pveproxy restarts with the new certificate when the order finishes, and this server's "
            "PROXMOX_TLS_FINGERPRINT pin will refuse it. For a trusted certificate set "
            f"PROXMOX_VERIFY_SSL=true and PROXMOX_TLS_NAME={domain} and remove the pin; then restart "
            "the server."
        )
    warnings.append(f"{domain} is now public in Certificate Transparency logs.")
    return {
        "ok": True,
        "environment": environment,
        "domain": domain,
        "order_task": upid,
        "cloudflare_token": token_status,
        "steps": steps,
        "warnings": warnings,
        "next": (
            f"The order task finishes in about {delay + 30} seconds. Then get_acme_status shows the "
            "certificate. If it failed, the task log says why."
        ),
    }


async def acme_status(node: str, client: ProxmoxClient) -> dict[str, Any]:
    certs = (await client.get(f"/nodes/{node}/certificates/info")).get("data") or []
    by_file = {c.get("filename"): c for c in certs}
    served = by_file.get("pveproxy-ssl.pem") or by_file.get("pve-ssl.pem") or {}
    config = (await client.get(f"/nodes/{node}/config")).get("data") or {}
    days = _days_until(served.get("notafter"))
    status: dict[str, Any] = {
        "certificate": {
            "file": served.get("filename"),
            "subject": served.get("subject"),
            "issuer": served.get("issuer"),
            "names": served.get("san"),
            "notafter": served.get("notafter"),
            "days_left": days,
            "fingerprint": served.get("fingerprint"),
        },
        "acme": {"account": config.get("acme"), "domains": _acme_domains(config)},
    }
    warnings: list[str] = []
    acme_on = bool(status["acme"]["domains"])
    if acme_on and days is not None and days < CERT_WARN_DAYS:
        warnings.append(
            f"The certificate expires in {days} days. Proxmox renews 30 days ahead, so renewal is "
            "failing: look at the node's acmerenew tasks."
        )
    if os.getenv(CF_TOKEN_ENV, "").strip():
        try:
            token = await cloudflare_token_status(_token())
            status["cloudflare_token"] = token
            if token["status"] != "active":
                warnings.append(f"The Cloudflare token is {token['status']}: renewals will fail.")
            elif token["days_left"] is not None and token["days_left"] < TOKEN_WARN_DAYS:
                warnings.append(
                    f"The Cloudflare token expires in {token['days_left']} days. Roll it, then run "
                    "setup_acme_cloudflare again (or update the plugin) so renewals keep working."
                )
        except (ValueError, ConnectionError) as e:
            status["cloudflare_token"] = {"error": str(e)}
    if acme_on and os.getenv("PROXMOX_TLS_FINGERPRINT"):
        warnings.append(
            "This server pins the certificate (PROXMOX_TLS_FINGERPRINT), and every renewal changes "
            "it. Check it by name instead: PROXMOX_VERIFY_SSL=true and PROXMOX_TLS_NAME."
        )
    status["warnings"] = warnings
    return status


async def handle(name: str, args: dict[str, Any], client: ProxmoxClient) -> Any:
    if name == "list_acme_accounts":
        return await client.get("/cluster/acme/account")

    elif name == "get_acme_account":
        return await client.get(f"/cluster/acme/account/{args['name']}")

    elif name == "register_acme_account":
        data = dict(args.items())
        return await client.post("/cluster/acme/account", data)

    elif name == "deregister_acme_account":
        return await client.delete(f"/cluster/acme/account/{args['name']}")

    elif name == "list_acme_plugins":
        params = {k: args[k] for k in ("type",) if k in args}
        return _masked(await client.get("/cluster/acme/plugins", params or None))

    elif name == "get_acme_plugin":
        return _masked(await client.get(f"/cluster/acme/plugins/{args['id']}"))

    elif name == "create_acme_plugin":
        data = dict(args.items())
        if data.get("data"):
            data["data"] = encode_plugin_data(data["data"])
        return await client.post("/cluster/acme/plugins", data)

    elif name == "update_acme_plugin":
        plugin_id = args["id"]
        data = {k: v for k, v in args.items() if k != "id"}
        if data.get("data"):
            data["data"] = encode_plugin_data(data["data"])
        return await client.put(f"/cluster/acme/plugins/{plugin_id}", data)

    elif name == "delete_acme_plugin":
        return await client.delete(f"/cluster/acme/plugins/{args['id']}")

    elif name == "get_node_certificates":
        return await client.get(f"/nodes/{args['node']}/certificates/info")

    elif name == "order_node_acme_cert":
        data = {}
        if "force" in args:
            data["force"] = args["force"]
        return await client.post(f"/nodes/{args['node']}/certificates/acme/certificate", data or None)

    elif name == "revoke_node_acme_cert":
        return await client.delete(f"/nodes/{args['node']}/certificates/acme/certificate")

    elif name == "upload_node_custom_cert":
        node = args["node"]
        data = {k: v for k, v in args.items() if k != "node"}
        return await client.post(f"/nodes/{node}/certificates/custom", data)

    elif name == "delete_node_custom_cert":
        params = {}
        if "restart" in args:
            params["restart"] = args["restart"]
        return await client.delete(f"/nodes/{args['node']}/certificates/custom", params or None)

    elif name == "list_acme_directories":
        return await client.get("/cluster/acme/directories")

    elif name == "get_acme_tos":
        params = {k: args[k] for k in ("directory",) if k in args}
        return await client.get("/cluster/acme/tos", params or None)

    elif name == "list_acme_challenge_schemas":
        return await client.get("/cluster/acme/challenge-schema")

    elif name == "setup_acme_cloudflare":
        return await setup_acme_cloudflare(args, client)

    elif name == "get_acme_status":
        return await acme_status(args["node"], client)

    raise ValueError(f"Unknown tool: {name}")
