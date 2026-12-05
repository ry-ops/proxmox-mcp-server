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

        await ha_rules(s, names)


def items(value) -> set[str]:
    """`vm:1,vm:2` or `pve1:2,pve2` as a set, so order and spacing don't matter."""
    return {p.strip() for p in str(value or "").split(",") if p.strip()}


def info(what: str) -> None:
    print("  info  " + what, flush=True)


# Two diskless VMs that are never started, managed by HA in the "ignored" state so the HA
# manager never acts on them (the lab has no watchdog, so it couldn't fence anyway).
HA_VMS = (9101, 9102)
SIDS = tuple(f"vm:{v}" for v in HA_VMS)
RULES = ("smoke-node", "smoke-apart")


async def ha_cleanup(s: ClientSession, node: str) -> None:
    for rule in RULES:
        await call(s, "delete_ha_rule", {"rule": rule})
    for sid in SIDS:
        await call(s, "delete_ha_resource", {"sid": sid})
    for vmid in HA_VMS:
        await call(s, "delete_vm", {"node": node, "vmid": vmid, "purge": True, "wait": True})


async def ha_rules(s: ClientSession, names: list[str]) -> None:
    """Step 4 of ROADMAP.md's live testing: HA rules, create, read, update, filter, delete."""
    print("HA rules:")
    if len(names) < 2:
        check(False, f"HA rules need two nodes, have {names}")
        return
    n1, n2 = names[0], names[1]
    await ha_cleanup(s, n1)  # leftovers from an aborted run
    try:
        for vmid in HA_VMS:
            err, out = await call(
                s,
                "create_vm",
                {"node": n1, "vmid": vmid, "name": f"ha-smoke-{vmid}", "memory": 64, "wait": True},
            )
            check(not err, f"create_vm {vmid} (no disks, never started): {out if err else 'ok'}")
        for sid in SIDS:
            err, out = await call(s, "add_ha_resource", {"sid": sid, "state": "ignored"})
            check(not err, f"add_ha_resource {sid} state=ignored: {out if err else 'ok'}")
        err, res = await call(s, "list_ha_resources", {"type": "vm"})
        listed = {r.get("sid") for r in data(res) or []}
        check(not err and set(SIDS) <= listed, f"list_ha_resources: {sorted(listed)}")

        # node-affinity: create, read back, update, read back
        nodes = f"{n1}:2,{n2}:1"
        err, out = await call(
            s,
            "create_ha_rule",
            {
                "rule": RULES[0],
                "type": "node-affinity",
                "resources": SIDS[0],
                "nodes": nodes,
                "comment": "pvelab smoke",
            },
        )
        check(not err, f"create_ha_rule node-affinity: {out if err else 'ok'}")
        err, got = await call(s, "get_ha_rule", {"rule": RULES[0]})
        rule = data(got) or {}
        check(
            not err
            and rule.get("type") == "node-affinity"
            and items(rule.get("resources")) == {SIDS[0]}
            and items(rule.get("nodes")) == items(nodes),
            f"get_ha_rule {RULES[0]}: {rule}",
        )
        err, out = await call(
            s,
            "update_ha_rule",
            {"rule": RULES[0], "type": "node-affinity", "strict": True, "comment": "updated"},
        )
        check(not err, f"update_ha_rule strict=true: {out if err else 'ok'}")
        err, got = await call(s, "get_ha_rule", {"rule": RULES[0]})
        rule = data(got) or {}
        check(
            not err and rule.get("strict") in (1, True) and rule.get("comment") == "updated",
            f"get_ha_rule after update: strict={rule.get('strict')} comment={rule.get('comment')}",
        )

        # Proxmox checks rules against each other: a negative resource-affinity rule may not
        # include a guest that a node-affinity rule gives more than one priority.
        apart = {
            "rule": RULES[1],
            "type": "resource-affinity",
            "resources": ",".join(SIDS),
            "affinity": "negative",
        }
        err, out = await call(s, "create_ha_rule", apart)
        check(
            err and "multiple priorities" in str(out),
            f"create_ha_rule conflicting with {RULES[0]} is refused: {str(out)[:200]}",
        )
        err, out = await call(s, "delete_ha_rule", {"rule": RULES[0]})
        check(not err, f"delete_ha_rule {RULES[0]}: {out if err else 'ok'}")
        err, out = await call(s, "get_ha_rule", {"rule": RULES[0]})
        check(err, f"get_ha_rule after delete is an error: {str(out)[:120]}")

        # A negative rule needs as many "available" nodes as resources, counted by the HA
        # manager. The lab has no watchdog, so its HA manager never runs and counts none.
        err, out = await call(s, "create_ha_rule", apart)
        info(f"create_ha_rule negative (keep apart): {'refused' if err else 'accepted'}: {out}")
        if not err:
            await call(s, "delete_ha_rule", {"rule": RULES[1]})
        err, out = await call(s, "get_ha_status")
        info(f"get_ha_status: {data(out)}")

        # resource-affinity: keep the two VMs together, then disable the rule
        err, out = await call(s, "create_ha_rule", {**apart, "affinity": "positive"})
        check(not err, f"create_ha_rule resource-affinity positive: {out if err else 'ok'}")
        err, got = await call(s, "get_ha_rule", {"rule": RULES[1]})
        rule = data(got) or {}
        check(
            not err
            and rule.get("affinity") == "positive"
            and items(rule.get("resources")) == set(SIDS),
            f"get_ha_rule {RULES[1]}: {rule}",
        )
        err, out = await call(
            s, "update_ha_rule", {"rule": RULES[1], "type": "resource-affinity", "disable": True}
        )
        check(not err, f"update_ha_rule disable=true: {out if err else 'ok'}")
        err, got = await call(s, "get_ha_rule", {"rule": RULES[1]})
        check(
            not err and (data(got) or {}).get("disable") in (1, True),
            f"get_ha_rule after disable: disable={(data(got) or {}).get('disable')}",
        )

        # filters
        err, out = await call(s, "list_ha_rules", {"type": "resource-affinity"})
        ids = {r.get("rule") for r in data(out) or []}
        check(not err and ids == {RULES[1]}, f"list_ha_rules type=resource-affinity: {ids}")
        err, out = await call(s, "list_ha_rules", {"type": "node-affinity"})
        ids = {r.get("rule") for r in data(out) or []}
        check(not err and not ids, f"list_ha_rules type=node-affinity: {ids}")
        for sid in SIDS:
            err, out = await call(s, "list_ha_rules", {"resource": sid})
            ids = {r.get("rule") for r in data(out) or []}
            check(not err and ids == {RULES[1]}, f"list_ha_rules resource={sid}: {ids}")

        # what Proxmox does with a rule for a guest HA doesn't manage: recorded, not judged
        err, out = await call(
            s,
            "create_ha_rule",
            {
                "rule": "smoke-unmanaged",
                "type": "node-affinity",
                "resources": "vm:9199",
                "nodes": n1,
            },
        )
        info(f"create_ha_rule for an unmanaged guest: {'refused' if err else 'accepted'}: {out}")
        if not err:
            await call(s, "delete_ha_rule", {"rule": "smoke-unmanaged"})

        err, out = await call(s, "get_ha_manager_status")
        check(not err, "get_ha_manager_status")
        err, out = await call(s, "get_ha_status")
        check(not err, "get_ha_status")

        err, out = await call(s, "delete_ha_rule", {"rule": RULES[1]})
        check(not err, f"delete_ha_rule {RULES[1]}: {out if err else 'ok'}")
        err, out = await call(s, "delete_ha_rule", {"rule": "smoke-never-existed"})
        info(f"delete_ha_rule for a rule that doesn't exist: {'error' if err else 'no error'}")
        err, out = await call(s, "list_ha_rules")
        check(not err and not data(out), f"list_ha_rules is empty again: {data(out)}")
    finally:
        await ha_cleanup(s, n1)
        err, res = await call(s, "list_ha_resources")
        left = {r.get("sid") for r in data(res) or []} & set(SIDS)
        check(not left, f"cleanup: no HA resources left ({sorted(left)})")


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
        err, _ = await call(s, "list_ha_rules")
        check(not err, "list_ha_rules works")
        err, refused = await call(
            s,
            "create_ha_rule",
            {
                "rule": "denied",
                "type": "node-affinity",
                "resources": "vm:9101",
                "nodes": "mcplab-1",
            },
        )
        check(
            err and "403" in str(refused),
            f"create_ha_rule is refused with 403: {str(refused)[:160]}",
        )


async def main(path: str) -> int:
    env = read_env(path)
    await as_admin(env)
    await as_auditor(env)
    print(f"\n{len(failures)} failed" if failures else "\nall checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))
