"""dry_run: run a write tool up to its first write, and return that request instead of sending it.

The `dry_run` tool takes a write tool's name and arguments; passing `dry_run: true` to the write
tool itself does the same. Every write tool can be checked except the deploy tools (see
registry.NO_DRY_RUN). The
tool's handler runs as usual: its argument checks, the protected-guest check and any reads it
makes to build the request (finding a free VMID, the current rule list, ...) all happen, so a
request that would be refused is refused here too. Its first POST, PUT or DELETE is not sent.
The result is that request, with secrets redacted, and for a settings change (a PUT, or a POST
to a .../config path) the current value of every key it would change, read from the same path.

Most tools make one write. For the few that make several, each depending on the one before
(add a firewall rule, then move it into place), the result shows the first and says so.
"""

from __future__ import annotations

from typing import Any

from . import audit, gates
from .client import _UNSAFE_PATH

WRITE_METHODS = ("POST", "PUT", "DELETE")


async def handle(name: str, args: dict[str, Any], client: Any) -> Any:
    """The dry_run tool is dispatched by server.call_tool, which knows every tool's handler."""
    raise RuntimeError("dry_run is handled by the server, not called directly")


class Planned(Exception):
    """Raised at the first write, so the handler stops before it acts on a made-up response."""


class DryRunClient:
    """Wraps a ProxmoxClient or PdmClient: reads go through, the first write is recorded."""

    def __init__(self, inner: Any, tool: str) -> None:
        self._inner = inner
        self._tool = tool
        self.request_plan: dict[str, Any] | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    async def _plan(
        self, method: str, path: str, params: dict[str, Any] | None, **extra: Any
    ) -> Any:
        if _UNSAFE_PATH.search(path):
            raise PermissionError(f"Refusing {method} {path!r}: unsafe API path")
        gates.check_request(method, path, params)  # a gated action is refused, not planned
        if self.request_plan is not None:  # a handler that swallowed Planned and carried on
            raise Planned()
        plan: dict[str, Any] = {"method": method, "path": path}
        if params:
            plan["params"] = audit.redact(dict(params), self._tool)
        plan.update({k: v for k, v in extra.items() if v})
        self.request_plan = plan
        changes = await self._changes(method, path, params)
        if changes is not None:
            plan["changes"] = changes
        raise Planned()

    async def _changes(
        self, method: str, path: str, params: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        """For a settings change, each key's current and new value. None when it can't tell."""
        if not params or not (method == "PUT" or (method == "POST" and path.endswith("/config"))):
            return None
        try:
            current = (await self._inner.get(path)) or {}
        except Exception:
            return None  # not a readable path (e.g. an action under the same name)
        current = current.get("data") if isinstance(current, dict) else None
        if not isinstance(current, dict):
            return None
        current = audit.redact(current, self._tool)
        new = audit.redact(dict(params), self._tool)
        changes: dict[str, Any] = {}
        for key, value in new.items():
            if key in ("delete", "digest", "revert"):
                continue
            before = current.get(key)
            if before is None or _norm(before) != _norm(value):
                changes[key] = {"from": before, "to": value}
        for key in _split(new.get("delete")):
            if key in current:
                changes[key] = {"from": current[key], "to": None}
        return changes

    # --- the ProxmoxClient interface ---

    async def request(self, method: str, path: str, *args: Any, **kwargs: Any) -> Any:
        if method.upper() not in WRITE_METHODS:
            return await self._inner.request(method, path, *args, **kwargs)
        if (
            "body" in kwargs or "params" in kwargs
        ):  # PdmClient.request(method, path, params=, body=)
            params = {**(kwargs.get("params") or {}), **(kwargs.get("body") or {})}
            return await self._plan(method.upper(), path, params)
        data = args[0] if args else kwargs.get("data")
        files = kwargs.get("files") or (args[1] if len(args) > 1 else None)
        upload = {k: spec[0] for k, spec in files.items()} if files else None
        return await self._plan(method.upper(), path, data, upload=upload)

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return await self._inner.get(path, params)

    async def post(self, path: str, data: dict[str, Any] | None = None) -> Any:
        return await self._plan("POST", path, data)

    async def put(self, path: str, data: dict[str, Any] | None = None) -> Any:
        return await self._plan("PUT", path, data)

    async def delete(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return await self._plan("DELETE", path, params)

    async def upload(
        self,
        node: str,
        storage: str,
        content: str,
        filename: str,
        fileobj: Any,
        timeout: float = 3600,
    ) -> Any:
        return await self._plan(
            "POST",
            f"/nodes/{node}/storage/{storage}/upload",
            {"content": content},
            upload={"filename": filename},
        )


def _norm(value: Any) -> str:
    if isinstance(value, bool):
        return str(int(value))
    return str(value).strip()


def _split(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value]
    return [v.strip() for v in str(value).replace(";", ",").split(",") if v.strip()]


def result(
    tool: str,
    args: dict[str, Any],
    client: DryRunClient,
    handler_result: Any = None,
    error: BaseException | None = None,
) -> dict[str, Any]:
    """What a dry run returns."""
    if client.request_plan is None:
        if error is not None:
            raise error
        return {
            "dry_run": True,
            "tool": tool,
            "request": None,
            "note": "This call would send no write request (nothing to change).",
            "result": handler_result,
        }
    out: dict[str, Any] = {"dry_run": True, "tool": tool, "request": client.request_plan}
    note = "Nothing was sent. Run the same call without dry_run to make this request."
    if tool in ADD_RULE_TOOLS and str(args.get("pos") or "0").strip() not in ("", "0"):
        note += (
            f" Proxmox adds every rule on top; the tool then moves it to position {args['pos']} "
            "with a second request built from the first, which isn't shown."
        )
    out["note"] = note
    return out


# Tools that add a rule on top and then move it to `pos` (see firewall._add_rule).
ADD_RULE_TOOLS = frozenset(
    {
        "add_cluster_firewall_rule",
        "add_firewall_group_rule",
        "add_node_firewall_rule",
        "add_vm_firewall_rule",
        "add_container_firewall_rule",
    }
)
