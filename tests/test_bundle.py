"""The Claude Desktop bundle: its launcher and the generated manifest."""

import importlib.util
import pathlib
import re

from proxmox_mcp import bundle, registry

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_mcpb", ROOT / "scripts" / "build_mcpb.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
MANIFEST = build.manifest()


def test_unfilled_and_empty_settings_are_removed():
    env = {
        "PROXMOX_HOST": "pve1",
        "PROXMOX_CA_BUNDLE": "${user_config.proxmox_ca_bundle}",
        "PROXMOX_TLS_FINGERPRINT": "  ",
        "PDM_HOST": "",
        "HOME": "",
        "OTHER": "${user_config.x}",
    }
    removed = bundle.scrub(env)
    assert sorted(removed) == ["PDM_HOST", "PROXMOX_CA_BUNDLE", "PROXMOX_TLS_FINGERPRINT"]
    assert env == {"PROXMOX_HOST": "pve1", "HOME": "", "OTHER": "${user_config.x}"}


def test_version_comes_from_pyproject():
    from importlib.metadata import version

    assert MANIFEST["version"] == version("proxmox-mcp-server")


def test_every_setting_is_one_the_server_reads():
    source = "\n".join(p.read_text() for p in (ROOT / "proxmox_mcp").rglob("*.py"))
    read = set(re.findall(r'os\.getenv\("([A-Z_]+)"', source)) | set(bundle_gate_names())
    env = MANIFEST["server"]["mcp_config"]["env"]
    assert set(env) <= read, set(env) - read


def bundle_gate_names():
    from proxmox_mcp import gates

    return list(gates.GATES)


def test_env_and_form_match():
    env = MANIFEST["server"]["mcp_config"]["env"]
    refs = {re.fullmatch(r"\$\{user_config\.(\w+)\}", v).group(1) for v in env.values()}
    assert refs == set(MANIFEST["user_config"])


def test_secure_defaults():
    form = MANIFEST["user_config"]
    assert form["proxmox_token_value"]["sensitive"] is True
    assert form["read_only"]["default"] is True
    assert "PROXMOX_INSECURE_TLS" not in MANIFEST["server"]["mcp_config"]["env"]
    assert all(form[k]["required"] for k in ("proxmox_host", "proxmox_user", "proxmox_token_name"))


def test_tools_match_the_registry():
    built, _ = registry.build(registry.PVE_TOOLSETS, read_only=False)
    assert [t["name"] for t in MANIFEST["tools"]] == [t.name for t in built]


def test_runs_the_launcher_with_the_lockfile():
    cfg = MANIFEST["server"]
    assert cfg["type"] == "uv" and cfg["entry_point"] == "proxmox_mcp/bundle.py"
    assert cfg["mcp_config"]["args"][-2:] == ["-m", "proxmox_mcp.bundle"]
    assert "--frozen" in cfg["mcp_config"]["args"]
