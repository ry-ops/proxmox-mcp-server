"""Live smoke test: drive proxmox-mcp-server over stdio against a pvelab cluster.

Usage (from the repository root): uv run --locked python lab/pve-lxc-cluster/smoke.py <mcp.env>

Talks to the server only as an MCP client would, so it checks the whole path: startup, TLS
pinning, tokens, tool calls and the real API's answers. Every write is undone.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

EXPECTED_NODES = int(os.environ.get("PVELAB_NODES", "3"))
failures: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("  ok    " if ok else "  FAIL  ") + what, flush=True)
    if not ok:
        failures.append(what)


def read_env(path: str) -> dict[str, str]:
    env = {}
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key] = value
    return env


@asynccontextmanager
async def server(env: dict[str, str]):
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "proxmox_mcp.server"], env={**os.environ, **env}
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def call(session: ClientSession, tool: str, args: dict | None = None):
    result = await session.call_tool(tool, args or {})
    text = result.content[0].text if result.content else ""
    try:
        payload = json.loads(text)
    except ValueError:
        payload = text
    return result.is_error, payload


def data(payload):
    return payload.get("data") if isinstance(payload, dict) else None


async def as_admin(env: dict[str, str]) -> None:
    print("admin token:")
    async with server(env) as s:
        err, status = await call(s, "get_cluster_status")
        entries = data(status) or []
        cluster = next((e for e in entries if e.get("type") == "cluster"), {})
        nodes = [e for e in entries if e.get("type") == "node"]
        check(not err and cluster.get("quorate") == 1, f"get_cluster_status: quorate ({cluster})")
        check(
            len(nodes) == EXPECTED_NODES,
            f"get_cluster_status: {len(nodes)} of {EXPECTED_NODES} nodes",
        )
        check(all(n.get("online") == 1 for n in nodes), "get_cluster_status: every node online")

        err, listed = await call(s, "list_nodes")
        names = sorted(n.get("node", "") for n in data(listed) or [])
        check(not err and len(names) == EXPECTED_NODES, f"list_nodes: {names}")

        err, version = await call(s, "get_cluster_version")
        check(not err, f"get_cluster_version: {data(version) if not err else version}")

        err, _ = await call(s, "list_storage")
        check(not err, "list_storage")

        err, rules = await call(s, "list_ha_rules")
        check(not err, f"list_ha_rules: {data(rules)}")

        pool = "pvelab-smoke"
        await call(s, "delete_pool", {"poolid": pool})  # leftovers from an aborted run
        err, created = await call(
            s, "create_pool", {"poolid": pool, "comment": "pvelab smoke test"}
        )
        check(not err, f"create_pool: {created if err else 'created'}")
        err, got = await call(s, "get_pool", {"poolid": pool})
        check(
            not err and (data(got) or {}).get("comment") == "pvelab smoke test",
            "get_pool: reads it back",
        )
        err, deleted = await call(s, "delete_pool", {"poolid": pool})
        check(not err, f"delete_pool: {deleted if err else 'deleted'}")


async def as_auditor(env: dict[str, str]) -> None:
    print("read-only token (PVEAuditor):")
    env = {
        **env,
        "PROXMOX_TOKEN_NAME": env["PVELAB_AUDIT_TOKEN_NAME"],
        "PROXMOX_TOKEN_VALUE": env["PVELAB_AUDIT_TOKEN_VALUE"],
    }
    async with server(env) as s:
        err, _ = await call(s, "list_nodes")
        check(not err, "list_nodes works")
        err, refused = await call(s, "create_pool", {"poolid": "pvelab-denied"})
        check(err, f"create_pool is refused by Proxmox: {str(refused)[:160]}")


async def main(path: str) -> int:
    env = read_env(path)
    await as_admin(env)
    await as_auditor(env)
    print(f"\n{len(failures)} failed" if failures else "\nall checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))
