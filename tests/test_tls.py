"""PROXMOX_CA_BUNDLE, PROXMOX_VERIFY_SSL, PROXMOX_INSECURE_TLS, the startup refusal and warning."""

import datetime
import hashlib
import http.server
import ipaddress
import ssl
import threading

import pytest

from proxmox_mcp import client as client_mod
from proxmox_mcp import pdm_client, tlspin

x509 = pytest.importorskip("cryptography.x509")
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402


def _cert(subject, issuer, key, issuer_key, ca, san=None):
    now = datetime.datetime.now(datetime.timezone.utc)
    builder = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, subject)]))
        .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, issuer)]))
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
    )
    if ca:
        builder = builder.add_extension(
            x509.KeyUsage(False, False, False, False, False, True, True, False, False),
            critical=True,
        )
    if san:
        builder = builder.add_extension(x509.SubjectAlternativeName(san), critical=False)
    return builder.sign(issuer_key, hashes.SHA256())


@pytest.fixture(scope="module")
def pve(tmp_path_factory):
    """An HTTPS server whose certificate is signed by a throwaway "Proxmox" CA."""
    tmp = tmp_path_factory.mktemp("tls")
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca = _cert(
        "Proxmox Virtual Environment", "Proxmox Virtual Environment", ca_key, ca_key, ca=True
    )
    key = ec.generate_private_key(ec.SECP256R1())
    san = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    cert = _cert("pve", "Proxmox Virtual Environment", key, ca_key, ca=False, san=san)
    (tmp / "ca.pem").write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    (tmp / "other-ca.pem").write_bytes(
        _cert(
            "Other", "Other", ca_key := ec.generate_private_key(ec.SECP256R1()), ca_key, ca=True
        ).public_bytes(serialization.Encoding.PEM)
    )
    (tmp / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (tmp / "key.pem").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = b'{"data": {"version": "9.2"}}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(tmp / "cert.pem", tmp / "key.pem")
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield tmp, server.server_address[1]
    server.shutdown()


def settings(
    monkeypatch, ca="", verify=False, insecure=False, fingerprint="", host="pve.test", port="8006", name=""
):
    monkeypatch.setattr(client_mod, "PROXMOX_HOST", host)
    monkeypatch.setattr(client_mod, "PROXMOX_TLS_NAME", name)
    monkeypatch.setattr(client_mod, "PROXMOX_PORT", port)
    monkeypatch.setattr(client_mod, "PROXMOX_CA_BUNDLE", ca)
    monkeypatch.setattr(client_mod, "PROXMOX_VERIFY_SSL", verify)
    monkeypatch.setattr(client_mod, "PROXMOX_INSECURE_TLS", insecure)
    monkeypatch.setattr(client_mod, "PROXMOX_TLS_FINGERPRINT", fingerprint)


async def get_version(port):
    c = client_mod.ProxmoxClient()
    c.base_url = f"https://127.0.0.1:{port}/api2/json"
    c.token = "PVEAPIToken=test"
    try:
        return await c.get("/version")
    finally:
        await c.close()


async def test_ca_bundle_verifies_a_self_signed_proxmox_certificate(pve, monkeypatch):
    # The test certificates have no Authority Key Identifier, like those older Proxmox
    # releases issued; Python 3.13+'s strict checks would reject them.
    tmp, port = pve
    settings(monkeypatch, ca=str(tmp / "ca.pem"))
    assert (await get_version(port))["data"]["version"] == "9.2"


async def test_ca_bundle_rejects_a_certificate_from_another_ca(pve, monkeypatch):
    tmp, port = pve
    settings(monkeypatch, ca=str(tmp / "other-ca.pem"))
    with pytest.raises(ConnectionError, match="CERTIFICATE_VERIFY_FAILED.*PROXMOX_CA_BUNDLE"):
        await get_version(port)


async def test_verify_ssl_uses_system_cas_which_reject_the_proxmox_ca(pve, monkeypatch):
    _, port = pve
    settings(monkeypatch, verify=True)
    with pytest.raises(ConnectionError, match="CERTIFICATE_VERIFY_FAILED.*PROXMOX_CA_BUNDLE"):
        await get_version(port)


async def test_default_verifies_against_system_cas(pve, monkeypatch):
    # Nothing set: the startup check refuses (below), and the client itself still verifies.
    _, port = pve
    settings(monkeypatch)
    with pytest.raises(ConnectionError, match="CERTIFICATE_VERIFY_FAILED"):
        await get_version(port)


async def test_insecure_tls_must_be_asked_for_by_name(pve, monkeypatch):
    _, port = pve
    settings(monkeypatch, insecure=True)
    assert (await get_version(port))["data"]["version"] == "9.2"


async def test_verify_ssl_wins_over_insecure_tls(pve, monkeypatch):
    _, port = pve
    settings(monkeypatch, verify=True, insecure=True)
    with pytest.raises(ConnectionError, match="CERTIFICATE_VERIFY_FAILED"):
        await get_version(port)


def test_nothing_set_refuses_to_start_and_shows_the_fingerprint(pve, monkeypatch):
    tmp, port = pve
    der = ssl.PEM_cert_to_DER_cert((tmp / "cert.pem").read_text())
    expected = tlspin.pretty(hashlib.sha256(der).hexdigest())
    settings(monkeypatch, host="127.0.0.1", port=str(port))
    problem = client_mod.tls_problem()
    assert problem.startswith("Error: nothing checks the Proxmox VE TLS certificate")
    assert f"PROXMOX_TLS_FINGERPRINT={expected}" in problem
    assert "Confirm it under" in problem
    for other in ("PROXMOX_CA_BUNDLE", "PROXMOX_VERIFY_SSL=true", "PROXMOX_INSECURE_TLS=true"):
        assert other in problem


def test_unreachable_host_still_explains_what_to_set(monkeypatch):
    settings(monkeypatch, host="127.0.0.1", port="1")
    problem = client_mod.tls_problem()
    assert "couldn't reach 127.0.0.1:1" in problem
    assert "PROXMOX_TLS_FINGERPRINT=AB:CD:..." in problem


@pytest.mark.parametrize(
    "kw",
    [{"ca": "/ca.pem"}, {"verify": True}, {"fingerprint": "ab" * 32}, {"insecure": True}],
)
def test_any_choice_lets_it_start(monkeypatch, kw):
    settings(monkeypatch, **kw)
    assert client_mod.tls_problem() is None


def test_server_validate_config_exits_on_a_tls_problem(monkeypatch, capsys):
    from proxmox_mcp import server

    monkeypatch.setattr(server, "PROXMOX_HOST", "pve.test")
    monkeypatch.setattr(server, "_validate_pve_config", lambda: None)
    monkeypatch.setattr(server, "tls_problem", lambda: "Error: nothing checks it")
    monkeypatch.setattr(server.pdm_client, "startup_errors", lambda: None)
    monkeypatch.setattr(server.pdm_client, "tls_problem", lambda: None)
    with pytest.raises(SystemExit):
        server._validate_config()
    assert "nothing checks it" in capsys.readouterr().err


def test_pdm_refuses_too(monkeypatch):
    monkeypatch.setattr(pdm_client, "PDM_HOST", "127.0.0.1")
    monkeypatch.setattr(pdm_client, "PDM_PORT", "1")
    for name in ("PDM_CA_BUNDLE", "PDM_TLS_FINGERPRINT"):
        monkeypatch.setattr(pdm_client, name, "")
    monkeypatch.setattr(pdm_client, "PDM_VERIFY_SSL", False)
    monkeypatch.setattr(pdm_client, "PDM_INSECURE_TLS", False)
    problem = pdm_client.tls_problem()
    assert "Datacenter Manager" in problem and "PDM_INSECURE_TLS=true" in problem
    assert pdm_client.tls_warning() is None
    monkeypatch.setattr(pdm_client, "PDM_INSECURE_TLS", True)
    assert pdm_client.tls_problem() is None
    assert "PDM_INSECURE_TLS=true" in pdm_client.tls_warning()


def test_missing_ca_bundle_stops_the_server(tmp_path, monkeypatch, capsys):
    settings(monkeypatch, ca=str(tmp_path / "missing.pem"))
    with pytest.raises(SystemExit):
        client_mod.tls_verify()
    assert "PROXMOX_CA_BUNDLE" in capsys.readouterr().err


@pytest.mark.parametrize(
    "kw,warns",
    [
        ({"insecure": True}, True),
        ({}, False),  # refused at startup instead
        ({"insecure": True, "ca": "/ca.pem"}, False),
        ({"insecure": True, "fingerprint": "ab" * 32}, False),
    ],
)
def test_warning_only_for_an_explicit_insecure_choice(monkeypatch, kw, warns):
    settings(monkeypatch, **kw)
    warning = client_mod.tls_warning()
    assert (warning is not None) == warns
    if warns:
        assert "PROXMOX_INSECURE_TLS=true" in warning


def test_ca_bundle_still_checks_the_hostname(pve, monkeypatch):
    tmp, _ = pve
    settings(monkeypatch, ca=str(tmp / "ca.pem"))
    ctx = client_mod.tls_verify()
    assert ctx.check_hostname is True and ctx.verify_mode == ssl.CERT_REQUIRED


def test_no_warning_without_a_proxmox_ve_host(monkeypatch):
    # A server that only talks to Datacenter Manager has no Proxmox VE certificate to check.
    settings(monkeypatch, insecure=True)
    monkeypatch.setattr(client_mod, "PROXMOX_HOST", "")
    assert client_mod.tls_warning() is None
    assert client_mod.tls_problem() is None


# --- PROXMOX_TLS_NAME: check a publicly trusted certificate by name, reached at an IP ---


async def test_tls_name_checks_the_certificate_against_that_name(pve, monkeypatch):
    tmp, port = pve
    settings(monkeypatch, ca=str(tmp / "ca.pem"), host="127.0.0.1", name="localhost")
    assert (await get_version(port))["data"]["version"] == "9.2"


async def test_tls_name_the_certificate_does_not_name_is_refused(pve, monkeypatch):
    # The certificate names 127.0.0.1 too, so this fails only if the name replaced the IP.
    tmp, port = pve
    settings(monkeypatch, ca=str(tmp / "ca.pem"), host="127.0.0.1", name="pve01.evil.example")
    with pytest.raises(ConnectionError, match="CERTIFICATE_VERIFY_FAILED"):
        await get_version(port)


async def test_pin_covers_the_tls_name(pve, monkeypatch):
    tmp, port = pve
    der = ssl.PEM_cert_to_DER_cert((tmp / "cert.pem").read_text())
    settings(monkeypatch, fingerprint=hashlib.sha256(der).hexdigest(), host="127.0.0.1", name="localhost")
    assert (await get_version(port))["data"]["version"] == "9.2"


async def test_pin_with_tls_name_still_refuses_another_certificate(pve, monkeypatch):
    _, port = pve
    settings(monkeypatch, fingerprint="ab" * 32, host="127.0.0.1", name="localhost")
    with pytest.raises(ConnectionError, match="fingerprint mismatch"):
        await get_version(port)



def test_hostname_mismatch_says_to_set_tls_name(monkeypatch):
    monkeypatch.setattr(client_mod, "PROXMOX_HOST", "10.0.0.5")
    monkeypatch.setattr(client_mod, "PROXMOX_TLS_NAME", "")
    cause = Exception("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: IP address mismatch")
    error = client_mod._tls_name_hint(ConnectionError("Can't reach Proxmox"), cause)
    assert "set PROXMOX_TLS_NAME" in str(error)
    # A pin mismatch is a different problem, with its own hint.
    pin = Exception("certificate fingerprint mismatch: the server sent AB")
    assert "PROXMOX_TLS_NAME" not in str(client_mod._tls_name_hint(ConnectionError("x"), pin))


def test_fingerprint_mismatch_suggests_checking_by_name():
    error = client_mod._network_error(
        client_mod.httpx.ConnectError("certificate fingerprint mismatch"), "https://pve:8006/api2/json"
    )
    assert "PROXMOX_TLS_NAME" in str(error) and "PROXMOX_VERIFY_SSL=true" in str(error)
