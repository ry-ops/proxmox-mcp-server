"""Proxmox VE API client with token and password auth."""

from __future__ import annotations

import asyncio
import os
import re
import ssl
import sys
import time
from typing import Any

import httpx
from dotenv import load_dotenv

from . import gates, tlspin

# Load .env before reading the settings below; they are read once, at import time. python-dotenv
# looks for it upward from this package's folder, so a clone's .env applies wherever the server
# is started from. PROXMOX_DOTENV=0 skips it: the environment alone configures the server (the
# test suite and the lab smoke test use it, so a developer's real .env can't leak in).
if os.getenv("PROXMOX_DOTENV", "1").strip().lower() not in ("0", "false", "no", "off"):
    load_dotenv()

PROXMOX_HOST = os.getenv("PROXMOX_HOST", "")
PROXMOX_PORT = os.getenv("PROXMOX_PORT", "8006")
PROXMOX_USER = os.getenv("PROXMOX_USER", "")
PROXMOX_TOKEN_NAME = os.getenv("PROXMOX_TOKEN_NAME", "")
PROXMOX_TOKEN_VALUE = os.getenv("PROXMOX_TOKEN_VALUE", "")
PROXMOX_PASSWORD = os.getenv("PROXMOX_PASSWORD", "")
PROXMOX_VERIFY_SSL = os.getenv("PROXMOX_VERIFY_SSL", "false").lower() == "true"
# The Proxmox cluster CA (/etc/pve/pve-root-ca.pem on any node). Set, it turns verification on
# against that CA, so nodes with their default self-signed certificates can be verified.
PROXMOX_CA_BUNDLE = os.getenv("PROXMOX_CA_BUNDLE", "")
# The node certificate's SHA-256 fingerprint. Set, only that certificate is trusted (see tlspin).
PROXMOX_TLS_FINGERPRINT = os.getenv("PROXMOX_TLS_FINGERPRINT", "")
# Name to check the certificate against when PROXMOX_HOST is an address it doesn't name, e.g. a
# Let's Encrypt certificate for pve01.example.com reached at 10.0.0.5. Unlike a pin, it survives
# renewals.
PROXMOX_TLS_NAME = os.getenv("PROXMOX_TLS_NAME", "")
# Since 3.0 an unverified connection must be asked for by name; nothing set means refuse to start.
PROXMOX_INSECURE_TLS = os.getenv("PROXMOX_INSECURE_TLS", "false").lower() == "true"
PROXMOX_READ_ONLY = os.getenv("PROXMOX_READ_ONLY", "false").lower() == "true"

# A "." or ".." segment would let a tool argument move the request to another endpoint
# (httpx resolves them before sending), and "?", "#" or "\\" would change the URL's meaning.
# Tools never build such paths, so refuse them outright.
_UNSAFE_PATH = re.compile(r"(?:^|/)\.{1,2}(?:/|$)|[?#\\]")

# Proxmox tickets (password auth) expire after 2 hours. Log in again well before that.
TICKET_LIFETIME = 90 * 60


def user_problems(user: str, token_name: str) -> list[str]:
    """Mistakes in the user and token name that Proxmox would only answer with a bare 401."""
    problems = []
    if "@" not in user:
        problems.append(
            f"PROXMOX_USER={user!r} has no realm. A Proxmox user is name@realm, e.g. root@pam "
            "(a Linux user on the node) or mcp@pve (a Proxmox VE user). For an API token it's the "
            "part before the ! in the token ID."
        )
    if "!" in token_name or "@" in token_name:
        problems.append(
            f"PROXMOX_TOKEN_NAME={token_name!r} looks like a whole token ID. It's only the part "
            "after the !: for root@pam!mcp, PROXMOX_USER=root@pam and PROXMOX_TOKEN_NAME=mcp."
        )
    return problems


def _validate_config() -> None:
    """Check the Proxmox VE settings. Without PROXMOX_HOST there is nothing to check: the
    server may be talking only to Proxmox Datacenter Manager (see server._validate_config)."""
    if not PROXMOX_HOST:
        return
    if not PROXMOX_USER:
        print("Error: PROXMOX_HOST and PROXMOX_USER must be set", file=sys.stderr)
        sys.exit(1)
    problems = user_problems(PROXMOX_USER, PROXMOX_TOKEN_NAME)
    if problems:
        print("\n".join(f"Error: {p}" for p in problems), file=sys.stderr)
        sys.exit(1)
    use_token = PROXMOX_TOKEN_NAME and PROXMOX_TOKEN_VALUE
    use_password = PROXMOX_PASSWORD
    if not use_token and not use_password:
        print(
            "Error: Either PROXMOX_TOKEN_NAME+PROXMOX_TOKEN_VALUE or PROXMOX_PASSWORD must be set",
            file=sys.stderr,
        )
        sys.exit(1)


def ca_context(ca_bundle: str, setting: str) -> ssl.SSLContext:
    """An SSL context that trusts ca_bundle. A file that can't be loaded stops the server
    rather than falling back to no verification."""
    try:
        ctx = ssl.create_default_context(cafile=ca_bundle)
    except (OSError, ssl.SSLError) as e:
        print(f"Error: {setting}={ca_bundle}: {e}", file=sys.stderr)
        sys.exit(1)
    # Python 3.13+ turns on strict RFC 5280 checks, which reject node certificates that
    # older Proxmox releases issued without an Authority Key Identifier. The chain to this
    # CA and the hostname are still verified.
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    # Accept a self-signed server certificate in the file as the trust anchor (Python 3.13+
    # does this by default), so a Proxmox product's own certificate can be pinned this way.
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    return ctx


def tls_verify() -> ssl.SSLContext | bool:
    """What the client checks the Proxmox certificate against.

    PROXMOX_CA_BUNDLE: that CA file. PROXMOX_TLS_FINGERPRINT: only that certificate (see
    make_http_client). PROXMOX_INSECURE_TLS=true: nothing. Otherwise the system's trusted CAs;
    with none of these set the server has already refused to start (see tls_problem).
    """
    if PROXMOX_CA_BUNDLE:
        return ca_context(PROXMOX_CA_BUNDLE, "PROXMOX_CA_BUNDLE")
    if PROXMOX_TLS_FINGERPRINT:
        return tlspin.unverified_context()  # the fingerprint is the check
    if PROXMOX_INSECURE_TLS and not PROXMOX_VERIFY_SSL:
        return tlspin.unverified_context()  # asked for by name; tls_warning says so at startup
    return True


def make_http_client(
    verify: ssl.SSLContext | bool, timeout: float, host: str, fingerprint: str, setting: str
) -> httpx.AsyncClient:
    """An httpx client; with `fingerprint`, one that only talks to that certificate on `host`."""
    client = httpx.AsyncClient(verify=verify, timeout=timeout)
    if fingerprint:
        tlspin.pin(client, host, tlspin.parse(fingerprint, setting), setting)
    return client


def tls_trust_set() -> bool:
    """Whether the settings say how to check the Proxmox VE certificate."""
    return bool(PROXMOX_CA_BUNDLE or PROXMOX_VERIFY_SSL or PROXMOX_TLS_FINGERPRINT)


def tls_problem() -> str | None:
    """Why the server must not start, when nothing says how to check the Proxmox VE certificate."""
    if not PROXMOX_HOST or tls_trust_set() or PROXMOX_INSECURE_TLS:
        return None
    return unverified_tls_error(
        product="Proxmox VE",
        prefix="PROXMOX",
        host=PROXMOX_HOST,
        port=int(PROXMOX_PORT),
        server_name=PROXMOX_TLS_NAME,
        where="the node's System > Certificates, or run "
        "`openssl x509 -in /etc/pve/local/pve-ssl.pem -noout -fingerprint -sha256` on it",
        ca_hint="/etc/pve/pve-root-ca.pem from any node",
    )


def unverified_tls_error(
    product: str, prefix: str, host: str, port: int, server_name: str, where: str, ca_hint: str
) -> str:
    """The startup error for a product whose certificate nothing checks, with the fingerprint the
    host presents filled in when it can be read."""
    seen = tlspin.fetch_fingerprint(host, port, server_name)
    if seen:
        pin = (
            f"  {prefix}_TLS_FINGERPRINT={tlspin.pretty(seen)}\n"
            f"      This is the certificate {host}:{port} presented just now. Confirm it under "
            f"{where} before you trust it.\n"
        )
    else:
        pin = (
            f"  {prefix}_TLS_FINGERPRINT=AB:CD:...  (couldn't reach {host}:{port} to read it; see "
            f"{where})\n"
        )
    return (
        f"Error: nothing checks the {product} TLS certificate, so anyone on the network path could "
        f"read the API token. Since 3.0 the server won't start like this. Set one of:\n"
        f"{pin}"
        f"  {prefix}_CA_BUNDLE=/path/to/ca.pem   (copy {ca_hint})\n"
        f"  {prefix}_VERIFY_SSL=true             (a publicly trusted certificate)\n"
        f"  {prefix}_INSECURE_TLS=true           (no check at all; not recommended)"
    )


def tls_warning() -> str | None:
    """A startup warning when PROXMOX_INSECURE_TLS turned verification off, else None."""
    if not PROXMOX_HOST or tls_trust_set() or not PROXMOX_INSECURE_TLS:
        return None
    return (
        "Warning: PROXMOX_INSECURE_TLS=true, so the Proxmox TLS certificate is not checked and "
        "anyone on the network path can read the API token or password. Set "
        "PROXMOX_TLS_FINGERPRINT or PROXMOX_CA_BUNDLE instead."
    )


def _network_error(
    error: httpx.TransportError, base_url: str, product: str = "Proxmox", prefix: str = "PROXMOX"
) -> ConnectionError:
    """A ConnectionError that says which address failed and how.

    httpx's own messages are often empty (a connect timeout has none), which reached clients
    as {"error": ""}.
    """
    where = base_url.removesuffix("/api2/json")
    if isinstance(error, httpx.TimeoutException):
        what = "timed out"
    else:
        what = str(error).strip() or type(error).__name__
    if "fingerprint mismatch" in what:
        hint = (
            f"This isn't the pinned certificate: if the node's certificate was renewed, update "
            f"{prefix}_TLS_FINGERPRINT; otherwise something on the network path is answering instead."
        )
        if prefix == "PROXMOX":
            hint += (
                " A publicly trusted certificate (e.g. Let's Encrypt, renewed every 60 days) is "
                "better checked by name: PROXMOX_VERIFY_SSL=true with PROXMOX_TLS_NAME set to the "
                "name it was issued for, and no pin."
            )
    elif "CERTIFICATE_VERIFY_FAILED" in what:
        ca = "the cluster CA (/etc/pve/pve-root-ca.pem)" if prefix == "PROXMOX" else "its certificate"
        hint = (
            f"The certificate isn't trusted: set {prefix}_CA_BUNDLE to {ca}, and use a "
            f"{prefix}_HOST the certificate names."
        )
    else:
        hint = (
            f"Check {prefix}_HOST and {prefix}_PORT, and that this machine can route to that "
            "address (a VPN can capture the traffic)."
        )
    return ConnectionError(f"Can't reach {product} at {where}: {what}. {hint}")


def _tls_name_hint(error: ConnectionError, cause: Exception) -> ConnectionError:
    """Name PROXMOX_TLS_NAME when the certificate is fine but doesn't name PROXMOX_HOST."""
    if "mismatch" in str(cause) and "fingerprint" not in str(cause) and not PROXMOX_TLS_NAME:
        return ConnectionError(
            f"{error} The certificate doesn't name {PROXMOX_HOST}: set PROXMOX_TLS_NAME to a name "
            "it does (e.g. the name a Let's Encrypt certificate was issued for)."
        )
    return error


def _api_error(response: httpx.Response) -> httpx.HTTPStatusError:
    """An HTTPStatusError that keeps the reason Proxmox gives in the response body.

    Proxmox puts the useful detail there, e.g. {"errors": {"scsi0": "invalid format ..."}}
    for "400 Parameter verification failed", which the status line alone does not show.
    """
    detail = ""
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        errors = body.get("errors")
        if isinstance(errors, dict) and errors:
            detail = "; ".join(f"{k}: {str(v).strip()}" for k, v in errors.items())
        elif body.get("message"):
            detail = str(body["message"]).strip()
    elif response.text:
        detail = response.text.strip()[:300]
    message = f"{response.status_code} {response.reason_phrase} for {response.request.method} {response.request.url.path}"
    if detail:
        message += f": {detail}"
    if "property is not defined in schema" in detail:
        # Newer options (e.g. sync-time-on-resume, Proxmox VE 9.3) are refused by older nodes.
        message += " (this Proxmox VE version doesn't have that option; it may need a newer release)"
    return httpx.HTTPStatusError(message, request=response.request, response=response)


class ProxmoxClient:
    def __init__(self) -> None:
        self.base_url = f"https://{PROXMOX_HOST}:{PROXMOX_PORT}/api2/json"
        # The handshake names PROXMOX_TLS_NAME when it's set, so that's the host the pin covers.
        self.client = make_http_client(
            tls_verify(),
            30.0,
            PROXMOX_TLS_NAME or PROXMOX_HOST,
            PROXMOX_TLS_FINGERPRINT,
            "PROXMOX_TLS_FINGERPRINT",
        )
        if PROXMOX_TLS_NAME:
            # Connect to PROXMOX_HOST, but send and check the certificate against this name.
            tlspin.check_as(self.client, PROXMOX_HOST, PROXMOX_TLS_NAME)
        self.ticket: str | None = None
        self.csrf_token: str | None = None
        self.token: str | None = None
        self.ticket_issued: float = 0.0
        self._login_lock = asyncio.Lock()

    async def authenticate(self) -> None:
        use_token = PROXMOX_TOKEN_NAME and PROXMOX_TOKEN_VALUE
        if use_token:
            self.token = f"PVEAPIToken={PROXMOX_USER}!{PROXMOX_TOKEN_NAME}={PROXMOX_TOKEN_VALUE}"
            print(f"✓ Token auth: {PROXMOX_USER}!{PROXMOX_TOKEN_NAME}", file=sys.stderr)
        else:
            await self._login()
            print(f"✓ Ticket auth: {PROXMOX_USER}", file=sys.stderr)

    async def _login(self) -> None:
        """Get a new ticket with the password."""
        try:
            response = await self.client.post(
                f"{self.base_url}/access/ticket",
                data={"username": PROXMOX_USER, "password": PROXMOX_PASSWORD},
            )
        except httpx.TransportError as e:
            raise _tls_name_hint(_network_error(e, self.base_url), e) from e
        if response.is_error:
            raise _api_error(response)
        data = response.json()["data"]
        self.ticket = data["ticket"]
        self.csrf_token = data["CSRFPreventionToken"]
        self.ticket_issued = time.monotonic()

    async def _renew_ticket(self, stale: str | None) -> None:
        """Log in again, unless a concurrent request already replaced the `stale` ticket."""
        async with self._login_lock:
            if self.ticket == stale:
                await self._login()

    def _headers(self, method: str) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.token:
            headers["Authorization"] = self.token
        elif self.ticket:
            headers["Cookie"] = f"PVEAuthCookie={self.ticket}"
            if method != "GET":
                headers["CSRFPreventionToken"] = self.csrf_token or ""
        return headers

    async def request(
        self,
        method: str,
        path: str,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        """files (multipart uploads) and timeout are for POSTs such as storage uploads."""
        if PROXMOX_READ_ONLY and method != "GET":
            raise PermissionError(
                f"Read-only mode (PROXMOX_READ_ONLY): refusing {method} {path}"
            )
        if _UNSAFE_PATH.search(path):
            raise PermissionError(f"Refusing {method} {path!r}: unsafe API path")
        gates.check_request(method, path, data)
        if method not in ("GET", "POST", "PUT", "DELETE"):
            raise ValueError(f"Unsupported method: {method}")
        url = f"{self.base_url}{path}"
        if data is not None:
            # Proxmox API rejects true/false; it requires 1/0.
            data = {k: int(v) if isinstance(v, bool) else v for k, v in data.items()}
        if self.ticket and time.monotonic() - self.ticket_issued > TICKET_LIFETIME:
            await self._renew_ticket(self.ticket)
        ticket = self.ticket
        response = await self._send(method, url, data, files, timeout)
        if response.status_code == 401 and ticket:
            # The ticket expired or was revoked early: log in once more and retry.
            await self._renew_ticket(ticket)
            for spec in (files or {}).values():
                if hasattr(spec[1], "seek"):
                    spec[1].seek(0)  # send the upload again from the start
            response = await self._send(method, url, data, files, timeout)
        if response.is_error:
            raise _api_error(response)
        if not response.content:
            # Some endpoints fail this way instead of with an error status, e.g. the journal
            # reader when given options it can't combine. Say so rather than fail to parse JSON.
            raise ValueError(
                f"{response.status_code} for {method} {path}: Proxmox VE answered with an empty body, "
                "which usually means it refused the combination of parameters sent"
            )
        return response.json()

    async def _send(
        self,
        method: str,
        url: str,
        data: dict[str, Any] | None,
        files: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        headers = self._headers(method)
        extra: dict[str, Any] = {}
        if timeout is not None:
            extra["timeout"] = timeout
        try:
            if method == "GET":
                response = await self.client.get(url, headers=headers, params=data)
            elif method == "POST":
                response = await self.client.post(url, headers=headers, data=data, files=files, **extra)
            elif method == "PUT":
                response = await self.client.put(url, headers=headers, data=data)
            else:
                response = await self.client.delete(url, headers=headers, params=data)
        except httpx.TransportError as e:
            raise _tls_name_hint(_network_error(e, self.base_url), e) from e
        return response

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return await self.request("GET", path, params)

    async def upload(
        self, node: str, storage: str, content: str, filename: str, fileobj: Any, timeout: float = 3600
    ) -> Any:
        """Upload a file to a storage (content: iso, vztmpl or import). Returns the task."""
        return await self.request(
            "POST",
            f"/nodes/{node}/storage/{storage}/upload",
            {"content": content},
            files={"filename": (filename, fileobj, "application/octet-stream")},
            timeout=timeout,
        )

    async def post(self, path: str, data: dict[str, Any] | None = None) -> Any:
        return await self.request("POST", path, data)

    async def put(self, path: str, data: dict[str, Any] | None = None) -> Any:
        return await self.request("PUT", path, data)

    async def delete(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return await self.request("DELETE", path, params)

    async def close(self) -> None:
        await self.client.aclose()
