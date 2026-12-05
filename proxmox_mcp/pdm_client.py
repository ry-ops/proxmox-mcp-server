"""Proxmox Datacenter Manager (PDM) API client, for the `pdm` toolset.

    PDM_HOST           PDM hostname or IP. Set, the `pdm` toolset loads.
    PDM_PORT           API port (default: 8443)
    PDM_TOKEN_ID       API token ID, user@realm!name (e.g. root@pam!proxmox-mcp)
    PDM_TOKEN_SECRET   API token secret
    PDM_CA_BUNDLE      File with PDM's certificate (or the CA that signed it) to verify against
    PDM_TLS_NAME       Name to check the certificate against when PDM_HOST is an IP it doesn't
                       name. PDM's self-signed certificate names `pdm` and `localhost`, not its IP.
    PDM_VERIFY_SSL     Verify against the system's trusted CAs instead
    PDM_TLS_FINGERPRINT  Trust only the certificate with this SHA-256 fingerprint (see tlspin)
    PDM_INSECURE_TLS   Don't check the certificate at all (not recommended). One of these four
                       must be set: since 3.0 the server won't start without a way to check it.

PDM tokens get their permissions from ACL entries on the token itself (Configuration ->
Access Control -> Permissions in PDM's UI).
"""

from __future__ import annotations

import os
import ssl
import sys
from typing import Any

import httpx

from . import gates, tlspin
from .client import (
    _UNSAFE_PATH,
    PROXMOX_READ_ONLY,
    _api_error,
    _network_error,
    ca_context,
    make_http_client,
    unverified_tls_error,
)

PDM_HOST = os.getenv("PDM_HOST", "")
PDM_PORT = os.getenv("PDM_PORT", "8443")
PDM_TOKEN_ID = os.getenv("PDM_TOKEN_ID", "")
PDM_TOKEN_SECRET = os.getenv("PDM_TOKEN_SECRET", "")
PDM_CA_BUNDLE = os.getenv("PDM_CA_BUNDLE", "")
PDM_VERIFY_SSL = os.getenv("PDM_VERIFY_SSL", "false").lower() == "true"
PDM_TLS_NAME = os.getenv("PDM_TLS_NAME", "")
PDM_TLS_FINGERPRINT = os.getenv("PDM_TLS_FINGERPRINT", "")
PDM_INSECURE_TLS = os.getenv("PDM_INSECURE_TLS", "false").lower() == "true"

# The Authorization scheme PDM's API expects for tokens: PDMAPIToken=user@realm!name:secret.
TOKEN_SCHEME = "PDMAPIToken"


def configured() -> bool:
    return bool(PDM_HOST)


def config_errors() -> list[str]:
    """What's wrong with the PDM settings, if PDM_HOST is set."""
    if not PDM_HOST:
        return []
    errors = []
    if not PDM_TOKEN_ID or "!" not in PDM_TOKEN_ID or "@" not in PDM_TOKEN_ID.split("!")[0]:
        errors.append("PDM_TOKEN_ID must be an API token ID: user@realm!name")
    if not PDM_TOKEN_SECRET:
        errors.append("PDM_TOKEN_SECRET must be set")
    return errors


def tls_verify() -> ssl.SSLContext | bool:
    if PDM_CA_BUNDLE:
        return ca_context(PDM_CA_BUNDLE, "PDM_CA_BUNDLE")
    if PDM_TLS_FINGERPRINT:
        return tlspin.unverified_context()  # the fingerprint is the check
    if PDM_INSECURE_TLS and not PDM_VERIFY_SSL:
        return tlspin.unverified_context()  # asked for by name; tls_warning says so at startup
    return True


def tls_trust_set() -> bool:
    return bool(PDM_CA_BUNDLE or PDM_VERIFY_SSL or PDM_TLS_FINGERPRINT)


def tls_problem() -> str | None:
    """Why the server must not start, when nothing says how to check PDM's certificate."""
    if not PDM_HOST or tls_trust_set() or PDM_INSECURE_TLS:
        return None
    return unverified_tls_error(
        product="Datacenter Manager",
        prefix="PDM",
        host=PDM_HOST,
        port=int(PDM_PORT),
        server_name=PDM_TLS_NAME,
        where="Datacenter Manager's dashboard, or run `openssl x509 -in "
        "/etc/proxmox-datacenter-manager/auth/api.pem -noout -fingerprint -sha256` on its host",
        ca_hint="/etc/proxmox-datacenter-manager/auth/api.pem from the PDM host",
    )


def tls_warning() -> str | None:
    if not PDM_HOST or tls_trust_set() or not PDM_INSECURE_TLS:
        return None
    return (
        "Warning: PDM_INSECURE_TLS=true, so the Datacenter Manager TLS certificate is not checked "
        "and anyone on the network path can read the API token. Set PDM_TLS_FINGERPRINT or "
        "PDM_CA_BUNDLE instead."
    )


class PdmClient:
    """Requests against PDM's /api2/json, with token auth and the same path safety as the
    Proxmox VE client."""

    def __init__(self) -> None:
        self.base_url = f"https://{PDM_HOST}:{PDM_PORT}/api2/json"
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        # Created on first use, so a server without PDM settings never loads a CA bundle.
        if self._client is None:
            # The handshake names PDM_TLS_NAME when it's set, so that's the host the pin covers.
            self._client = make_http_client(
                tls_verify(), 60.0, PDM_TLS_NAME or PDM_HOST, PDM_TLS_FINGERPRINT, "PDM_TLS_FINGERPRINT"
            )
        return self._client

    @client.setter
    def client(self, value: httpx.AsyncClient) -> None:
        self._client = value

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"{TOKEN_SCHEME}={PDM_TOKEN_ID}:{PDM_TOKEN_SECRET}"}

    async def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Any:
        if PROXMOX_READ_ONLY and method != "GET":
            raise PermissionError(f"Read-only mode (PROXMOX_READ_ONLY): refusing {method} {path}")
        if _UNSAFE_PATH.search(path):
            raise PermissionError(f"Refusing {method} {path!r}: unsafe API path")
        gates.check_request(method, path, body or params)
        if method not in ("GET", "POST", "PUT", "DELETE"):
            raise ValueError(f"Unsupported method: {method}")
        if params:
            # PDM reads booleans in query strings as true/false.
            params = {k: str(v).lower() if isinstance(v, bool) else v for k, v in params.items()}
        try:
            response = await self.client.request(
                method,
                f"{self.base_url}{path}",
                headers=self._headers(),
                params=params or None,
                json=body if body else None,
                # Check the certificate against this name while connecting to PDM_HOST.
                extensions={"sni_hostname": PDM_TLS_NAME} if PDM_TLS_NAME else None,
            )
        except httpx.TransportError as e:
            error = _network_error(e, self.base_url, "Proxmox Datacenter Manager", "PDM")
            if "mismatch" in str(e) and not PDM_TLS_NAME:
                error = ConnectionError(
                    f"{error} PDM's certificate doesn't name {PDM_HOST}: set PDM_TLS_NAME to a "
                    "name it does (PDM's own certificate names pdm and localhost)."
                )
            raise error from e
        if response.is_error:
            raise _api_error(response)
        return response.json()

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return await self.request("GET", path, params=params)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()


def startup_errors() -> None:
    """Print PDM setting problems and exit, like the Proxmox VE checks do."""
    errors = config_errors()
    if errors:
        for e in errors:
            print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
