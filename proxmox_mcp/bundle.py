"""Entry point for the Claude Desktop bundle (.mcpb), built by scripts/build_mcpb.py.

Claude Desktop passes the settings form to the server as environment variables. A field the user
left empty could arrive as the literal placeholder (`${user_config.proxmox_ca_bundle}`) or as an
empty string; either way it must read as "not set", not as a file name or a fingerprint. This
clears those before the server reads its settings (it reads them at import), then starts it.

Absolute imports only: the host may run this file as a script.
"""

from __future__ import annotations

import os

PLACEHOLDER = "${user_config."


def scrub(environ: os._Environ[str] | dict[str, str]) -> list[str]:
    """Remove unfilled or empty bundle settings. Returns the names removed."""
    removed = [
        k
        for k, v in environ.items()
        if (k.startswith(("PROXMOX_", "PDM_")) and (PLACEHOLDER in v or not v.strip()))
    ]
    for k in removed:
        del environ[k]
    return removed


def main() -> None:
    scrub(os.environ)
    from proxmox_mcp.server import run

    run()


if __name__ == "__main__":
    main()
