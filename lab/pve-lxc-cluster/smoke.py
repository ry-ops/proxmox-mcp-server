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
# A node name no lab uses, for checks that a target outside the cluster is refused.
NOT_A_MEMBER = "pvelab-not-a-member"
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
        command=sys.executable,
        args=["-m", "proxmox_mcp.server"],
        # PROXMOX_DOTENV=0: only the lab's settings, never a .env in the clone (a real cluster's).
        env={**os.environ, **env, "PROXMOX_DOTENV": "0"},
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
        await ha_moves(s, names)
        await ha_switches(s, names)
        await container_move(s, names, env.get("PVELAB_CT_TEMPLATE", ""))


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
        # Proxmox wraps this 400 in a 500; the HA tools report the 400.
        error = out.get("error", "") if isinstance(out, dict) else str(out)
        check(error.startswith("400 "), f"the refusal is reported as a 400: {error[:60]}")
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


# Migrate and relocate. Two HA guests and one plain guest, all diskless and never started.
MOVE_HA = (9111, 9112)
MOVE_PLAIN = 9113
MOVE_SIDS = tuple(f"vm:{v}" for v in MOVE_HA)
MOVE_RULE = "smoke-together"


async def where(s: ClientSession, vmid: int) -> str | None:
    """The node a guest is on, from the cluster's resource list."""
    err, out = await call(s, "get_cluster_resources", {"type": "vm"})
    for r in data(out) or []:
        if r.get("vmid") == vmid:
            return r.get("node")
    return None


async def moves_cleanup(s: ClientSession) -> None:
    await call(s, "delete_ha_rule", {"rule": MOVE_RULE})
    for sid in MOVE_SIDS:
        await call(s, "delete_ha_resource", {"sid": sid})
    for vmid in (*MOVE_HA, MOVE_PLAIN):
        node = await where(s, vmid)
        if node:
            await call(s, "delete_vm", {"node": node, "vmid": vmid, "purge": True, "wait": True})


def short(out) -> str:
    return str(out.get("error", out) if isinstance(out, dict) else out)[:220]


async def ha_moves(s: ClientSession, names: list[str]) -> None:
    """migrate_ha_resource and relocate_ha_resource, and a real offline migrate_vm.

    The lab's HA manager is in watchdog standby, so HA moves are only queued: what Proxmox
    accepts or refuses is checked, and where the guest ends up is recorded, not judged.
    migrate_vm doesn't go through HA, so that move is real and checked.
    """
    print("migrate and relocate:")
    if len(names) < 2:
        check(False, f"moves need two nodes, have {names}")
        return
    n1, n2 = names[0], names[1]
    await moves_cleanup(s)  # leftovers from an aborted run
    try:
        for vmid in (*MOVE_HA, MOVE_PLAIN):
            err, out = await call(
                s,
                "create_vm",
                {
                    "node": n1,
                    "vmid": vmid,
                    "name": f"move-smoke-{vmid}",
                    "memory": 64,
                    "wait": True,
                },
            )
            check(not err, f"create_vm {vmid} on {n1}: {short(out) if err else 'ok'}")
        for sid in MOVE_SIDS:
            err, out = await call(s, "add_ha_resource", {"sid": sid, "state": "ignored"})
            check(not err, f"add_ha_resource {sid} state=ignored: {short(out) if err else 'ok'}")

        # Refused: a guest HA doesn't manage.
        plain = f"vm:{MOVE_PLAIN}"
        for tool in ("migrate_ha_resource", "relocate_ha_resource"):
            err, out = await call(s, tool, {"sid": plain, "node": n2})
            check(err, f"{tool} {plain} (not HA-managed) is refused: {short(out)}")

        # A guest in the "ignored" state counts as not HA-managed too.
        sid = MOVE_SIDS[0]
        err, out = await call(s, "migrate_ha_resource", {"sid": sid, "node": n2})
        check(
            err and "not HA managed" in str(out),
            f"migrate_ha_resource {sid} in state ignored is refused: {short(out)}",
        )

        for one in MOVE_SIDS:
            err, out = await call(s, "update_ha_resource", {"sid": one, "state": "stopped"})
            check(not err, f"update_ha_resource {one} state=stopped: {short(out) if err else 'ok'}")
        # Proxmox would queue this; the tools check the target is a cluster member.
        for tool in ("migrate_ha_resource", "relocate_ha_resource"):
            err, out = await call(s, tool, {"sid": sid, "node": NOT_A_MEMBER})
            check(
                err and "not in the cluster" in str(out),
                f"{tool} to a node not in the cluster is refused: {short(out)}",
            )
        err, out = await call(s, "migrate_ha_resource", {"sid": sid, "node": n2})
        check(
            not err and (data(out) or {}).get("requested-node") == n2,
            f"migrate_ha_resource {sid} -> {n2} is accepted: {short(out)}",
        )
        info(f"migrate_ha_resource answer: {data(out)!r}")
        err, out = await call(s, "relocate_ha_resource", {"sid": MOVE_SIDS[1], "node": n2})
        check(not err, f"relocate_ha_resource {MOVE_SIDS[1]} -> {n2} is accepted: {short(out)}")
        info(f"relocate_ha_resource answer: {data(out)!r}")

        # With a keep-together rule, Proxmox 9 says which guests would move along.
        err, out = await call(
            s,
            "create_ha_rule",
            {
                "rule": MOVE_RULE,
                "type": "resource-affinity",
                "resources": ",".join(MOVE_SIDS),
                "affinity": "positive",
            },
        )
        check(not err, f"create_ha_rule {MOVE_RULE} (positive): {short(out) if err else 'ok'}")
        err, out = await call(s, "migrate_ha_resource", {"sid": sid, "node": n2})
        info(
            f"migrate_ha_resource with a keep-together rule: {'error' if err else 'ok'}: {out!r}"[
                :400
            ]
        )

        await asyncio.sleep(10)
        info(f"after 10s, {sid} is on {await where(s, MOVE_HA[0])} (no HA manager in the lab)")
        err, out = await call(s, "get_ha_manager_status")
        info(f"get_ha_manager_status: {str(data(out))[:300]}")

        # A real move: offline migrate_vm of the plain guest, there and back.
        for src, dst in ((n1, n2), (n2, n1)):
            err, out = await call(
                s, "migrate_vm", {"node": src, "vmid": MOVE_PLAIN, "target": dst, "wait": True}
            )
            task = out.get("task", {}) if isinstance(out, dict) else {}
            check(
                not err and task.get("ok") is True,
                f"migrate_vm {MOVE_PLAIN} {src} -> {dst} (offline): {short(out) if err else task}",
            )
            now = await where(s, MOVE_PLAIN)
            check(now == dst, f"{MOVE_PLAIN} is on {dst} after the move (on {now})")
    finally:
        await moves_cleanup(s)
        left = [v for v in (*MOVE_HA, MOVE_PLAIN) if await where(s, v)]
        check(not left, f"cleanup: no move-smoke guests left ({left})")


def ha_view(out, node: str | None = None) -> str:
    """The HA status lines worth recording: quorum, the master, and one node's LRM."""
    keep = []
    for e in data(out) or []:
        if e.get("type") in ("quorum", "master", "fencing") or (node and e.get("node") == node):
            keep.append(f"{e.get('id')}={e.get('status')}")
    return "; ".join(keep)[:300]


async def ha_switches(s: ClientSession, names: list[str]) -> None:
    """set_node_maintenance, disarm_ha and arm_ha: cluster-wide switches, so lab only.

    Like moves, these are commands for the HA manager, which is in watchdog standby in the
    lab: what Proxmox accepts or refuses is checked, the HA status is recorded. Maintenance is
    switched off and HA re-armed at the end, whatever happened.
    """
    print("maintenance, disarm and arm:")
    if len(names) < 2:
        check(False, f"needs two nodes, have {names}")
        return
    n2 = names[1]
    try:
        err, out = await call(s, "get_ha_status")
        info(f"get_ha_status before: {ha_view(out, n2)}")

        # The HA manager has never run in the lab, so it tracks no node, and Proxmox refuses
        # maintenance either way. (A cluster with a running HA manager should accept both;
        # that is untested here.)
        for mode in ("enable", "disable"):
            err, out = await call(s, "set_node_maintenance", {"node": n2, "maintenance-mode": mode})
            check(
                err and "not tracked by HA" in str(out),
                f"set_node_maintenance {n2} {mode} is refused (node not tracked by HA): {short(out)}",
            )

        err, out = await call(
            s, "set_node_maintenance", {"node": NOT_A_MEMBER, "maintenance-mode": "enable"}
        )
        check(err, f"set_node_maintenance on a node not in the cluster is refused: {short(out)}")

        for mode in ("freeze", "ignore"):
            err, out = await call(s, "disarm_ha", {"resource-mode": mode})
            check(not err, f"disarm_ha resource-mode={mode} is accepted: {short(out)}")
            err, out = await call(s, "get_ha_status")
            info(f"get_ha_status disarmed ({mode}): {ha_view(out)}")
            err, out = await call(s, "arm_ha")
            check(not err, f"arm_ha after {mode} is accepted: {short(out)}")
        err, out = await call(s, "get_ha_manager_status")
        info(f"get_ha_manager_status after: {str(data(out))[:300]}")
    finally:
        await call(s, "set_node_maintenance", {"node": n2, "maintenance-mode": "disable"})
        await call(s, "arm_ha")


MOVE_CT = 9114


async def container_move(s: ClientSession, names: list[str], template: str) -> None:
    """Offline migrate_container there and back: a real move of a container's root disk."""
    print("container migration:")
    if not template:
        info("skipped: no PVELAB_CT_TEMPLATE in the env file (pvelab-docker sets it)")
        return
    if len(names) < 2:
        check(False, f"needs two nodes, have {names}")
        return
    n1, n2 = names[0], names[1]

    async def cleanup() -> None:
        node = await where(s, MOVE_CT)
        if node:
            await call(
                s, "delete_container", {"node": node, "vmid": MOVE_CT, "purge": True, "wait": True}
            )

    await cleanup()  # leftovers from an aborted run
    try:
        # A directory root disk ("local:0"): created by unpacking the template, no loop mount.
        err, out = await call(
            s,
            "create_container",
            {
                "node": n1,
                "vmid": MOVE_CT,
                "ostemplate": template,
                "hostname": "move-smoke-ct",
                "rootfs": "local:0",
                "memory": 64,
                "unprivileged": False,
                "wait": True,
            },
        )
        task = out.get("task", {}) if isinstance(out, dict) else {}
        check(
            not err and task.get("ok") is True,
            f"create_container {MOVE_CT} from {template}: {short(out) if err else task}",
        )
        for src, dst in ((n1, n2), (n2, n1)):
            err, out = await call(
                s,
                "migrate_container",
                {"node": src, "vmid": MOVE_CT, "target": dst, "wait": True},
            )
            task = out.get("task", {}) if isinstance(out, dict) else {}
            check(
                not err and task.get("ok") is True,
                f"migrate_container {MOVE_CT} {src} -> {dst} (offline): {short(out) if err else task}",
            )
            now = await where(s, MOVE_CT)
            check(now == dst, f"{MOVE_CT} is on {dst} after the move (on {now})")
    finally:
        await cleanup()
        check(not await where(s, MOVE_CT), "cleanup: container removed")


async def as_auditor(env: dict[str, str]) -> None:
    print("read-only token (PVEAuditor):")
    env = {
        **env,
        "PROXMOX_TOKEN_NAME": env["PVELAB_AUDIT_TOKEN_NAME"],
        "PROXMOX_TOKEN_VALUE": env["PVELAB_AUDIT_TOKEN_VALUE"],
    }
    async with server(env) as s:
        err, listed = await call(s, "list_nodes")
        check(not err, "list_nodes works")
        first = min((n.get("node", "") for n in data(listed) or []), default="")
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
                "nodes": first,
            },
        )
        check(
            err and "403" in str(refused),
            f"create_ha_rule is refused with 403: {str(refused)[:160]}",
        )
        err, refused = await call(
            s, "set_node_maintenance", {"node": first, "maintenance-mode": "enable"}
        )
        check(
            err and "403" in str(refused),
            f"set_node_maintenance is refused with 403: {str(refused)[:160]}",
        )
        err, refused = await call(s, "disarm_ha", {"resource-mode": "freeze"})
        check(err and "403" in str(refused), f"disarm_ha is refused with 403: {str(refused)[:160]}")


async def main(path: str) -> int:
    env = read_env(path)
    await as_admin(env)
    await as_auditor(env)
    print(f"\n{len(failures)} failed" if failures else "\nall checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))
