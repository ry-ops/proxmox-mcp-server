"""PROXMOX_TLS_FINGERPRINT / PDM_TLS_FINGERPRINT: certificate pinning against a real TLS server."""

import asyncio
import datetime
import hashlib
import ssl

import httpx
import pytest

from proxmox_mcp import client as client_mod
from proxmox_mcp import tlspin

x509 = pytest.importorskip("cryptography.x509")
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

PROXY_VARS = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")


def _self_signed(tmp_path, name="pve1"):
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .sign(key, hashes.SHA256())
    )
    cert_file, key_file = tmp_path / f"{name}.pem", tmp_path / f"{name}.key"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    fingerprint = hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()
    return cert_file, key_file, fingerprint


@pytest.fixture
async def tls_server(tmp_path, monkeypatch):
    """A one-route HTTPS server on 127.0.0.1 with a self-signed certificate. Records whether any
    request bytes arrived, so a test can check the token was never sent."""
    for var in PROXY_VARS:
        monkeypatch.delenv(var, raising=False)
    cert_file, key_file, fingerprint = _self_signed(tmp_path)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert_file, key_file)
    received: list[bytes] = []

    async def handle(reader, writer):
        try:
            data = await reader.readuntil(b"\r\n\r\n")
            received.append(data)
            body = b'{"data":"ok"}'
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                + str(len(body)).encode()
                + b"\r\n\r\n"
                + body
            )
            await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError, ssl.SSLError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0, ssl=ctx)
    port = server.sockets[0].getsockname()[1]
    yield {
        "url": f"https://127.0.0.1:{port}/api2/json/version",
        "fingerprint": fingerprint,
        "received": received,
    }
    server.close()
    await server.wait_closed()


def test_parse_accepts_proxmox_format_and_plain_hex():
    digest = "ab" * 32
    assert tlspin.parse(":".join(["AB"] * 32), "X") == digest
    assert tlspin.parse(digest.upper(), "X") == digest
    assert tlspin.pretty(digest) == ":".join(["AB"] * 32)


@pytest.mark.parametrize("bad", ["", "AB:CD", "zz" * 32, "ab" * 33])
def test_parse_rejects_malformed(bad, capsys):
    with pytest.raises(SystemExit):
        tlspin.parse(bad, "PROXMOX_TLS_FINGERPRINT")
    assert "PROXMOX_TLS_FINGERPRINT must be a SHA-256 fingerprint" in capsys.readouterr().err


async def test_matching_fingerprint_connects_to_self_signed_node(tls_server):
    client = client_mod.make_http_client(
        tlspin.unverified_context(),
        5,
        "127.0.0.1",
        tls_server["fingerprint"],
        "PROXMOX_TLS_FINGERPRINT",
    )
    async with client:
        response = await client.get(tls_server["url"])
    assert response.json() == {"data": "ok"}


async def test_other_certificate_is_refused_before_the_request_is_sent(tls_server):
    pinned = "00" * 32
    client = client_mod.make_http_client(
        tlspin.unverified_context(), 5, "127.0.0.1", pinned, "PROXMOX_TLS_FINGERPRINT"
    )
    async with client:
        with pytest.raises(httpx.ConnectError, match="fingerprint mismatch") as e:
            await client.get(tls_server["url"], headers={"Authorization": "PVEAPIToken=secret"})
    assert tlspin.pretty(tls_server["fingerprint"]) in str(e.value)
    await asyncio.sleep(0.05)
    assert tls_server["received"] == []  # the token never left


async def test_mismatch_message_names_the_setting(tls_server):
    client = client_mod.make_http_client(
        tlspin.unverified_context(), 5, "127.0.0.1", "11" * 32, "PROXMOX_TLS_FINGERPRINT"
    )
    async with client:
        with pytest.raises(httpx.ConnectError) as e:
            await client.get(tls_server["url"])
    error = client_mod._network_error(e.value, "https://127.0.0.1:8006/api2/json")
    assert "update PROXMOX_TLS_FINGERPRINT" in str(error)


async def test_unpinned_host_is_not_checked(tls_server):
    # The pin covers PROXMOX_HOST only; the first handshake through an HTTPS proxy is the
    # proxy's own and must not be compared.
    client = client_mod.make_http_client(
        tlspin.unverified_context(), 5, "pve.example", "00" * 32, "PROXMOX_TLS_FINGERPRINT"
    )
    async with client:
        response = await client.get(tls_server["url"])
    assert response.status_code == 200


def test_proxy_transports_are_pinned_too(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")
    client = client_mod.make_http_client(False, 5, "pve1", "ab" * 32, "PROXMOX_TLS_FINGERPRINT")
    pools = [client._transport._pool] + [t._pool for t in client._mounts.values() if t is not None]
    assert len(pools) >= 2
    assert all(isinstance(p._network_backend, tlspin._PinningBackend) for p in pools)


def test_no_fingerprint_means_no_pinning():
    client = client_mod.make_http_client(False, 5, "pve1", "", "PROXMOX_TLS_FINGERPRINT")
    assert not isinstance(client._transport._pool._network_backend, tlspin._PinningBackend)


def test_fingerprint_satisfies_the_startup_check(monkeypatch):
    monkeypatch.setattr(client_mod, "PROXMOX_HOST", "127.0.0.1")
    monkeypatch.setattr(client_mod, "PROXMOX_PORT", "1")
    monkeypatch.setattr(client_mod, "PROXMOX_CA_BUNDLE", "")
    monkeypatch.setattr(client_mod, "PROXMOX_VERIFY_SSL", False)
    monkeypatch.setattr(client_mod, "PROXMOX_INSECURE_TLS", False)
    monkeypatch.setattr(client_mod, "PROXMOX_TLS_FINGERPRINT", "")
    assert "PROXMOX_TLS_FINGERPRINT" in client_mod.tls_problem()
    monkeypatch.setattr(client_mod, "PROXMOX_TLS_FINGERPRINT", "ab" * 32)
    assert client_mod.tls_problem() is None
    assert client_mod.tls_warning() is None
    assert isinstance(client_mod.tls_verify(), ssl.SSLContext)


async def test_fetch_fingerprint_reads_the_presented_certificate(tls_server):
    port = int(tls_server["url"].rsplit(":", 1)[1].split("/")[0])
    # A blocking call; run it off the event loop that serves the handshake.
    seen = await asyncio.to_thread(tlspin.fetch_fingerprint, "127.0.0.1", port)
    assert seen == tls_server["fingerprint"]
    await asyncio.sleep(0.05)
    assert tls_server["received"] == []  # only the handshake, nothing sent
