"""Build the Claude Desktop bundle: python3 scripts/build_mcpb.py [--pack] [--out dist]

Writes dist/mcpb/ (manifest.json, the package, pyproject.toml, uv.lock, icon) and, with --pack,
validates it with the mcpb CLI and packs dist/proxmox-mcp-server-<version>.mcpb.

The manifest is generated from the code: the version from pyproject.toml, the tool list from the
registry, and the settings form from SETTINGS below, so none of them can drift from the server.
tests/test_bundle.py checks the mapping.

The bundle uses the "uv" server type: Claude Desktop installs Python and the locked dependencies
itself. It starts read-only; the user turns writes on in the form.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MCPB_CLI = "@anthropic-ai/mcpb@2.1.2"

# (user_config key, environment variable, user_config entry). Order is the form's order.
SETTINGS: list[tuple[str, str, dict]] = [
    ("proxmox_host", "PROXMOX_HOST", {
        "type": "string", "title": "Proxmox host",
        "description": "Hostname or IP of a Proxmox VE node (no https://, no port)",
        "required": True}),
    ("proxmox_port", "PROXMOX_PORT", {
        "type": "number", "title": "API port", "description": "Proxmox VE API port",
        "default": 8006, "min": 1, "max": 65535}),
    ("proxmox_user", "PROXMOX_USER", {
        "type": "string", "title": "User",
        "description": "Include the realm: root@pam, not root (or mcp@pve for a Proxmox VE user)",
        "required": True}),
    ("proxmox_token_name", "PROXMOX_TOKEN_NAME", {
        "type": "string", "title": "API token name",
        "description": "The token ID after the !, e.g. mcp for root@pam!mcp", "required": True}),
    ("proxmox_token_value", "PROXMOX_TOKEN_VALUE", {
        "type": "string", "title": "API token secret", "description": "The token's secret (a UUID)",
        "sensitive": True, "required": True}),
    ("proxmox_tls_fingerprint", "PROXMOX_TLS_FINGERPRINT", {
        "type": "string", "title": "Certificate fingerprint (SHA-256)",
        "description": "The node certificate's fingerprint, from Datacenter > node > System > "
        "Certificates (pve-ssl.pem). Required unless you set a CA file or use a publicly trusted "
        "certificate: the server won't send the token over an unchecked connection.",
        "default": ""}),
    ("proxmox_ca_bundle", "PROXMOX_CA_BUNDLE", {
        "type": "file", "title": "Cluster CA file (instead of a fingerprint)",
        "description": "A copy of /etc/pve/pve-root-ca.pem from any node"}),
    ("proxmox_verify_ssl", "PROXMOX_VERIFY_SSL", {
        "type": "boolean", "title": "Publicly trusted certificate",
        "description": "The node has a certificate from a public CA (e.g. Let's Encrypt)",
        "default": False}),
    ("read_only", "PROXMOX_READ_ONLY", {
        "type": "boolean", "title": "Read-only",
        "description": "Only read: every write is refused and write tools are hidden. Turn off to "
        "let Claude make changes.", "default": True}),
    ("no_destructive", "PROXMOX_NO_DESTRUCTIVE", {
        "type": "boolean", "title": "No destructive tools",
        "description": "Hide tools that delete, stop, wipe, roll back or run commands in guests",
        "default": False}),
    ("no_delete", "PROXMOX_NO_DELETE", {
        "type": "boolean", "title": "No deleting", "description": "Refuse every delete and disk wipe",
        "default": False}),
    ("no_guest_exec", "PROXMOX_NO_GUEST_EXEC", {
        "type": "boolean", "title": "No commands inside guests",
        "description": "Refuse guest-agent commands and file access, and console tickets",
        "default": False}),
    ("no_secrets", "PROXMOX_NO_SECRETS", {
        "type": "boolean", "title": "No credentials",
        "description": "Refuse creating tokens, setting passwords, TFA, certificates and keys",
        "default": False}),
    ("no_power", "PROXMOX_NO_POWER", {
        "type": "boolean", "title": "No power actions",
        "description": "Refuse starting, stopping, rebooting or suspending guests and nodes",
        "default": False}),
    ("protected_vmids", "PROXMOX_PROTECTED_VMIDS", {
        "type": "string", "title": "Protected guests",
        "description": "Guest IDs and ranges no tool may change, e.g. 100,101,9000-9010",
        "default": ""}),
    ("toolsets", "PROXMOX_TOOLSETS", {
        "type": "string", "title": "Toolsets",
        "description": "Only load these API areas, e.g. nodes,qemu,lxc,storage (empty: all). Fewer "
        "tools leave Claude more room.", "default": ""}),
]  # fmt: skip


def version() -> str:
    # A regex rather than tomllib, which Python 3.10 doesn't have.
    match = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M)
    assert match, "no version in pyproject.toml"
    return match.group(1)


def tools() -> list[dict[str, str]]:
    from proxmox_mcp import registry

    built, _ = registry.build(registry.PVE_TOOLSETS, read_only=False)
    return [{"name": t.name, "description": t.description.split(". ")[0].rstrip(".")[:200]} for t in built]


def manifest() -> dict:
    return {
        "manifest_version": "0.4",
        "name": "proxmox-mcp-server",
        "display_name": "Proxmox VE",
        "version": version(),
        "description": "Manage Proxmox VE from Claude: VMs, containers, storage, backups, clustering, "
        "Ceph, SDN, firewall and more, with read-only mode, protected guests and dry runs.",
        "long_description": (
            "The whole Proxmox VE API as MCP tools. Starts **read-only**; turn writes on in the "
            "settings, and keep the guardrails you want: no deleting, no power actions, no commands "
            "inside guests, protected guests and dry runs. The node certificate is checked before "
            "the token is sent. Text other people wrote (VM descriptions, notes, guest output) is "
            "marked as untrusted. Docs: https://github.com/ry-ops/proxmox-mcp-server"
        ),
        "author": {"name": "ry-ops", "url": "https://github.com/ry-ops"},
        "repository": {"type": "git", "url": "https://github.com/ry-ops/proxmox-mcp-server.git"},
        "homepage": "https://github.com/ry-ops/proxmox-mcp-server",
        "documentation": "https://github.com/ry-ops/proxmox-mcp-server#readme",
        "support": "https://github.com/ry-ops/proxmox-mcp-server/issues",
        "icon": "icon.png",
        "server": {
            "type": "uv",
            "entry_point": "proxmox_mcp/bundle.py",
            "mcp_config": {
                "command": "uv",
                "args": ["run", "--directory", "${__dirname}", "--frozen", "--no-dev",
                         "python", "-m", "proxmox_mcp.bundle"],
                "env": {env: f"${{user_config.{key}}}" for key, env, _ in SETTINGS},
            },
        },
        "tools": tools(),
        "tools_generated": False,
        "compatibility": {
            "platforms": ["darwin", "linux", "win32"],
            "runtimes": {"python": ">=3.10"},
        },
        "user_config": {key: entry for key, _, entry in SETTINGS},
        "keywords": ["proxmox", "virtualization", "homelab", "infrastructure", "vm", "lxc"],
        "license": "MIT",
    }


def stage(out: pathlib.Path) -> pathlib.Path:
    stage_dir = out / "mcpb"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(ROOT / "proxmox_mcp", stage_dir / "proxmox_mcp", ignore=ignore)
    for name in ("pyproject.toml", "uv.lock", "README.md", "LICENSE"):
        shutil.copy2(ROOT / name, stage_dir / name)
    shutil.copy2(ROOT / "mcpb" / "icon.png", stage_dir / "icon.png")
    (stage_dir / ".mcpbignore").write_text(".venv/\n__pycache__/\n*.pyc\n")
    (stage_dir / "manifest.json").write_text(json.dumps(manifest(), indent=2) + "\n")
    return stage_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "dist"))
    parser.add_argument("--pack", action="store_true", help="validate and pack with the mcpb CLI")
    args = parser.parse_args()
    out = pathlib.Path(args.out)
    stage_dir = stage(out)
    print("staged", stage_dir)
    if args.pack:
        target = out / f"proxmox-mcp-server-{version()}.mcpb"
        subprocess.run(["npx", "-y", MCPB_CLI, "validate", str(stage_dir / "manifest.json")], check=True)
        subprocess.run(["npx", "-y", MCPB_CLI, "pack", str(stage_dir), str(target)], check=True)
        print("packed", target)


if __name__ == "__main__":
    main()
