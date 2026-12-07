"""TLS certificate pinning: trust one certificate by its SHA-256 fingerprint.

    PROXMOX_TLS_FINGERPRINT=AB:CD:...:EF     # Datacenter > node > System > Certificates
    PDM_TLS_FINGERPRINT=AB:CD:...:EF         # Datacenter Manager's dashboard shows it too

A lab node with Proxmox's default self-signed certificate can then be verified without a CA
file and without PROXMOX_INSECURE_TLS=true. The fingerprint is checked right after the TLS
handshake, on every new connection and before any request (or its token) is sent: a
connection to a server with another certificate is closed and the call fails.

Pinning replaces the chain and hostname checks, as it does in Proxmox's own tools (the
cluster join and the Backup Server storage both pin this way). With a CA bundle set as well,
both checks apply.
"""

from __future__ import annotations

import hashlib
import re
import ssl
import sys
from typing import Any

import httpcore
import httpx

_HEX = re.compile(r"[0-9a-f]{64}")


def parse(value: str, setting: str) -> str:
    """Normalise "AB:CD:..." (or plain hex) to 64 lowercase hex digits. Exit if malformed."""
    digits = re.sub(r"[\s:]", "", value or "").lower()
    if not _HEX.fullmatch(digits):
        print(
            f"Error: {setting} must be a SHA-256 fingerprint: 32 bytes in hex, e.g. AB:CD:...:EF "
            f"(Proxmox shows it under the node's System > Certificates)",
            file=sys.stderr,
        )
        sys.exit(1)
    return digits


def pretty(digits: str) -> str:
    return ":".join(digits[i : i + 2] for i in range(0, len(digits), 2)).upper()


def fetch_fingerprint(host: str, port: int, server_name: str = "", timeout: float = 5.0) -> str | None:
    """The SHA-256 fingerprint of the certificate host:port presents, or None if it can't be read.

    Only the TLS handshake happens: nothing is sent after it, so no token or password leaves.
    Used to fill in the startup error; the user is told to confirm the value on the node.
    """
    import socket

    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with unverified_context().wrap_socket(sock, server_hostname=server_name or host) as tls:
                der = tls.getpeercert(binary_form=True)
    except (OSError, ValueError):
        return None
    return hashlib.sha256(der).hexdigest() if der else None


def unverified_context() -> ssl.SSLContext:
    """A context that completes the handshake with any certificate; the pin is the check."""
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


class FingerprintMismatch(httpcore.ConnectError):
    """The server's certificate isn't the pinned one. A ConnectError, so httpx reports it as a
    transport error (httpx.ConnectError) and the request is never written."""


class _PinnedStream(httpcore.AsyncNetworkStream):
    def __init__(self, stream: httpcore.AsyncNetworkStream, host: str, digest: str, setting: str):
        self._stream = stream
        self._host = host
        self._digest = digest
        self._setting = setting

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return await self._stream.read(max_bytes, timeout)

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        await self._stream.write(buffer, timeout)

    async def aclose(self) -> None:
        await self._stream.aclose()

    def get_extra_info(self, info: str) -> Any:
        return self._stream.get_extra_info(info)

    async def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.AsyncNetworkStream:
        stream = await self._stream.start_tls(ssl_context, server_hostname, timeout)
        # Through an HTTPS proxy, the first handshake is with the proxy: only the pinned host's
        # certificate is compared.
        if server_hostname == self._host:
            ssl_object = stream.get_extra_info("ssl_object")
            der = ssl_object.getpeercert(binary_form=True) if ssl_object else None
            got = hashlib.sha256(der).hexdigest() if der else "none"
            if got != self._digest:
                await stream.aclose()
                raise FingerprintMismatch(
                    f"certificate fingerprint mismatch: the server sent {pretty(got) if der else 'no certificate'}, "
                    f"{self._setting} is {pretty(self._digest)}"
                )
        return _PinnedStream(stream, self._host, self._digest, self._setting)


class _PinningBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, backend: httpcore.AsyncNetworkBackend, host: str, digest: str, setting: str):
        self._backend = backend
        self._args = (host, digest, setting)

    async def connect_tcp(self, *args: Any, **kwargs: Any) -> httpcore.AsyncNetworkStream:
        return _PinnedStream(await self._backend.connect_tcp(*args, **kwargs), *self._args)

    async def connect_unix_socket(self, *args: Any, **kwargs: Any) -> httpcore.AsyncNetworkStream:
        return _PinnedStream(await self._backend.connect_unix_socket(*args, **kwargs), *self._args)

    async def sleep(self, seconds: float) -> None:
        await self._backend.sleep(seconds)


class _NamedStream(httpcore.AsyncNetworkStream):
    """Starts TLS to `host` as `name`: the SNI and the certificate check use the name."""

    def __init__(self, stream: httpcore.AsyncNetworkStream, host: str, name: str):
        self._stream = stream
        self._host = host
        self._name = name

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return await self._stream.read(max_bytes, timeout)

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        await self._stream.write(buffer, timeout)

    async def aclose(self) -> None:
        await self._stream.aclose()

    def get_extra_info(self, info: str) -> Any:
        return self._stream.get_extra_info(info)

    async def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.AsyncNetworkStream:
        # Through an HTTPS proxy, the first handshake is with the proxy: only the host is renamed.
        if server_hostname == self._host:
            server_hostname = self._name
        return await self._stream.start_tls(ssl_context, server_hostname, timeout)


class _NamingBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, backend: httpcore.AsyncNetworkBackend, host: str, name: str):
        self._backend = backend
        self._args = (host, name)

    async def connect_tcp(self, *args: Any, **kwargs: Any) -> httpcore.AsyncNetworkStream:
        return _NamedStream(await self._backend.connect_tcp(*args, **kwargs), *self._args)

    async def connect_unix_socket(self, *args: Any, **kwargs: Any) -> httpcore.AsyncNetworkStream:
        return _NamedStream(await self._backend.connect_unix_socket(*args, **kwargs), *self._args)

    async def sleep(self, seconds: float) -> None:
        await self._backend.sleep(seconds)


def check_as(client: httpx.AsyncClient, host: str, name: str) -> httpx.AsyncClient:
    """Make every TLS connection `client` opens to `host` (usually an IP) send `name` as the
    SNI and check the certificate against `name`, e.g. a Let's Encrypt certificate's name.

    Wraps the network backend, as pin() does, so it covers every request the client makes; a pin
    installed first then compares the certificate of the connection to `name`.
    """
    for transport in [client._transport, *client._mounts.values()]:
        pool = getattr(transport, "_pool", None)
        if pool is None:
            continue
        backend = getattr(pool, "_network_backend", None)
        if backend is None:  # pragma: no cover - every httpcore pool has one
            raise RuntimeError("this httpcore version can't check a certificate against another name")
        if not isinstance(backend, _NamingBackend):
            pool._network_backend = _NamingBackend(backend, host, name)
    return client


def pin(client: httpx.AsyncClient, host: str, digest: str, setting: str) -> httpx.AsyncClient:
    """Make every connection `client` opens to `host` check the certificate's fingerprint.

    Covers the client's own transport and the proxy transports httpx mounts from the
    environment (HTTPS_PROXY), whose tunnels do their TLS handshake the same way.
    """
    transports = [client._transport, *client._mounts.values()]
    for transport in transports:
        pool = getattr(transport, "_pool", None)
        if pool is None:
            continue
        backend = getattr(pool, "_network_backend", None)
        if backend is None:  # pragma: no cover - every httpcore pool has one
            raise RuntimeError(f"{setting}: this httpcore version can't pin certificates")
        if not isinstance(backend, _PinningBackend):
            pool._network_backend = _PinningBackend(backend, host, digest, setting)
    return client
