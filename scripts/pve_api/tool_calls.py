"""Which Proxmox VE API calls each tool can make, read from the tools' own code.

`calls()` maps every tool to the requests its handler can send, as (method, path) pairs such as
("GET", "/nodes/{}/status"), with {} where an argument or a value from an earlier answer goes. It
follows the handlers' syntax trees and never runs a handler, so it covers the branches a single
call would miss (a VM or a container, a deploy tool's cleanup).

It understands what the handlers do today: `if name == ...` chains, f-string paths, helper
functions that are given the client. tests/test_pve_api.py fails when a tool's calls can't be
read, so a handler written another way shows up there and not as a gap in a report.
"""

from __future__ import annotations

import ast
import functools
import importlib
import inspect
import itertools
import textwrap
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from proxmox_mcp import registry, resources

Call = tuple[str, str]
Env = dict[str, Any]

ANY = "{}"
UNKNOWN = frozenset([ANY])
METHODS = {"get": "GET", "post": "POST", "put": "PUT", "delete": "DELETE"}
_MISSING = object()


@dataclass(frozen=True)
class _Global:
    """A name bound by an import inside a function."""

    value: Any


class _Walker:
    """Walks one tool's handler and everything it calls with the client."""

    def __init__(self) -> None:
        self.found: set[Call] = set()
        self._seen: set[Any] = set()

    # --- functions ---

    def function(self, func: Callable[..., Any], bound: Env) -> None:
        key = (func.__module__, func.__qualname__, _frozen(bound))
        if key in self._seen:
            return
        self._seen.add(key)
        node = ast.parse(textwrap.dedent(inspect.getsource(func))).body[0]
        assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        self._body(node, bound, func.__globals__)

    def _body(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, bound: Env, scope: dict[str, Any]
    ) -> None:
        env: Env = {"": scope}
        args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
        for arg in args:
            env[arg.arg] = bound.get(arg.arg, UNKNOWN)
        self._block(node.body, env)

    # --- statements ---

    def _block(self, body: Iterable[ast.stmt], env: Env) -> bool:
        """Walk statements in order. True when the block always leaves the function."""
        return any(self._statement(stmt, env) for stmt in body)

    def _statement(self, stmt: ast.stmt, env: Env) -> bool:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            env[stmt.name] = (stmt, env)  # a closure, walked where it is called
            return False
        if isinstance(stmt, ast.ImportFrom):  # a helper imported inside a function
            module = importlib.import_module("." * stmt.level + (stmt.module or ""), env[""]["__package__"])
            for alias in stmt.names:
                env[alias.asname or alias.name] = _Global(getattr(module, alias.name, _MISSING))
            return False
        if isinstance(stmt, ast.If):
            self._calls(stmt.test, env)
            known = self._truth(stmt.test, env)
            if known is not None:
                return self._block(stmt.body if known else stmt.orelse, env)
            return self._branches([stmt.body, stmt.orelse], env)
        if isinstance(stmt, (ast.For, ast.AsyncFor)):
            self._calls(stmt.iter, env)
            self._assign(stmt.target, UNKNOWN, env)
            self._branches([[*stmt.body, *stmt.orelse], []], env)
            return False
        if isinstance(stmt, ast.While):
            self._calls(stmt.test, env)
            self._branches([[*stmt.body, *stmt.orelse], []], env)
            return False
        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            for item in stmt.items:
                self._calls(item.context_expr, env)
            return self._block(stmt.body, env)
        if isinstance(stmt, ast.Try):
            handlers = [[*h.body] for h in stmt.handlers]
            left = self._branches([[*stmt.body, *stmt.orelse], *handlers], env)
            return self._block(stmt.finalbody, env) or left
        self._calls(stmt, env)
        if isinstance(stmt, ast.Assign):
            value = self._text(stmt.value, env)
            for target in stmt.targets:
                self._assign(target, value, env)
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            self._assign(stmt.target, self._text(stmt.value, env), env)
        elif isinstance(stmt, ast.AugAssign):
            self._assign(stmt.target, UNKNOWN, env)
        return isinstance(stmt, (ast.Return, ast.Raise, ast.Continue, ast.Break))

    def _branches(self, bodies: list[list[ast.stmt]], env: Env) -> bool:
        """Walk branches that may each run; afterwards a variable can hold any branch's value."""
        ends, left = [], []
        for body in bodies:
            branch = dict(env)
            left.append(self._block(body, branch))
            if not left[-1]:
                ends.append(branch)
        for key in {k for branch in ends for k in branch if k}:
            values = [branch[key] for branch in ends if key in branch]
            if all(isinstance(v, frozenset) for v in values):
                env[key] = frozenset().union(*values)
            else:
                env[key] = values[0]
        return all(left)

    @staticmethod
    def _assign(target: ast.expr, value: frozenset[str], env: Env) -> None:
        if isinstance(target, ast.Name):
            env[target.id] = value
            return
        for part in ast.walk(target):
            if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Store):
                env[part.id] = UNKNOWN

    # --- expressions ---

    def _calls(self, node: ast.AST, env: Env) -> None:
        """Record the client requests in an expression, and follow helpers given the client."""
        if isinstance(node, ast.Call):
            self._call(node, env)
        for child in ast.iter_child_nodes(node):
            self._calls(child, env)

    def _call(self, node: ast.Call, env: Env) -> None:
        func = node.func
        if isinstance(func, ast.Attribute) and _is_client(func.value):
            if func.attr in METHODS and node.args:
                self._record(METHODS[func.attr], self._text(node.args[0], env))
            elif func.attr == "request" and len(node.args) > 1:
                for method in self._text(node.args[0], env):
                    self._record(method, self._text(node.args[1], env))
            elif func.attr == "upload":
                self._record("POST", ["/nodes/{}/storage/{}/upload"])
            return
        target = env.get(func.id) if isinstance(func, ast.Name) else None
        if isinstance(target, tuple):  # a function defined inside this one
            inner, closure = target
            bound = self._bind([a.arg for a in inner.args.args], node, env)
            walk = {**{k: v for k, v in closure.items() if k}, **bound}
            self._closure(inner, walk, closure)
            return
        if not any(_is_client(a) for a in [*node.args, *(k.value for k in node.keywords)]):
            return
        target = self._value(func, env)
        if inspect.isfunction(target) and target.__module__.startswith("proxmox_mcp"):
            names = list(inspect.signature(target).parameters)
            self.function(target, self._bind(names, node, env))

    def _closure(self, node: Any, bound: Env, closure: Env) -> None:
        key = (id(node), _frozen(bound))
        if key not in self._seen:
            self._seen.add(key)
            self._block(node.body, {**bound, "": closure[""]})

    def _bind(self, names: list[str], node: ast.Call, env: Env) -> Env:
        bound = {
            name: self._text(arg, env) for name, arg in zip(names, node.args, strict=False)
        }
        bound.update({k.arg: self._text(k.value, env) for k in node.keywords if k.arg})
        return bound

    def _record(self, method: str, paths: Iterable[str]) -> None:
        self.found.update((method, p) for p in paths if p.startswith("/"))

    def _text(self, node: ast.expr, env: Env) -> frozenset[str]:
        """The strings an expression can be, with {} for the parts only a call would settle."""
        if isinstance(node, ast.Constant):
            return frozenset([node.value]) if isinstance(node.value, str) else UNKNOWN
        if isinstance(node, ast.JoinedStr):
            return self._joined([self._text(part, env) for part in node.values])
        if isinstance(node, ast.FormattedValue):
            return self._text(node.value, env)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return self._joined([self._text(node.left, env), self._text(node.right, env)])
        if isinstance(node, ast.IfExp):
            known = self._truth(node.test, env)
            if known is not None:
                return self._text(node.body if known else node.orelse, env)
            return self._text(node.body, env) | self._text(node.orelse, env)
        if isinstance(node, ast.BoolOp):
            return frozenset().union(*(self._text(v, env) for v in node.values))
        if isinstance(node, ast.Name):
            value = env.get(node.id, _MISSING)
            if isinstance(value, frozenset):
                return value
        value = self._value(node, env)
        return frozenset([value]) if isinstance(value, str) else UNKNOWN

    @staticmethod
    def _joined(parts: list[frozenset[str]]) -> frozenset[str]:
        return frozenset("".join(combo) for combo in itertools.product(*parts))

    def _value(self, node: ast.expr, env: Env) -> Any:
        """What a global name or an attribute of one (os_deploy.NAMES) holds, else _MISSING."""
        if isinstance(node, ast.Name) and isinstance(env.get(node.id), _Global):
            return env[node.id].value
        if isinstance(node, ast.Name) and node.id not in env:
            return env[""].get(node.id, _MISSING)
        if isinstance(node, ast.Attribute):
            owner = self._value(node.value, env)
            if inspect.ismodule(owner):
                return getattr(owner, node.attr, _MISSING)
        return _MISSING

    def _truth(self, test: ast.expr, env: Env) -> bool | None:
        """Whether a test on a known string (the tool's name) holds. None when it can't tell."""
        if not isinstance(test, ast.Compare) or len(test.ops) != 1:
            return None
        left = self._text(test.left, env)
        if len(left) != 1 or ANY in next(iter(left)):
            return None
        (value,) = left
        op, right = test.ops[0], test.comparators[0]
        if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant):
            return (value == right.value) == isinstance(op, ast.Eq)
        if isinstance(op, (ast.In, ast.NotIn)):
            try:
                options = ast.literal_eval(right)
            except ValueError:
                options = self._value(right, env)
            if isinstance(options, (tuple, list, set, frozenset, dict)):
                return (value in options) == isinstance(op, ast.In)
        return None


def _is_client(node: ast.expr) -> bool:
    return isinstance(node, ast.Name) and node.id == "client"


def _frozen(bound: Env) -> frozenset[tuple[str, frozenset[str]]]:
    return frozenset((k, v) for k, v in bound.items() if isinstance(v, frozenset))


@functools.cache
def calls() -> dict[str, set[Call]]:
    """Every Proxmox VE tool and resource, with the API requests it can make."""
    out: dict[str, set[Call]] = {}
    modules = [registry.TOOLSETS[ts] for ts in registry.PVE_TOOLSETS] + registry.CORE
    for module in modules:
        for tool in module.TOOLS:
            walker = _Walker()
            walker.function(module.handle, {"name": frozenset([tool["name"]])})
            out[tool["name"]] = walker.found
    for static in resources.STATIC:
        out[static.uri] = {("GET", static.path)}
    for template, _, path in resources.TEMPLATES:
        out[template.uri_template] = {("GET", path)}
    return out


def inputs() -> dict[str, set[str]]:
    """The input names each Proxmox VE tool offers."""
    modules = [registry.TOOLSETS[ts] for ts in registry.PVE_TOOLSETS] + registry.CORE
    return {
        tool["name"]: set(tool["inputSchema"].get("properties", {}))
        for module in modules
        for tool in module.TOOLS
    }


def _is_param(segment: str) -> bool:
    return segment.startswith("{") and segment.endswith("}")


def match(call: Call, endpoints: Iterable[str]) -> set[str]:
    """The endpoints ("GET /nodes/{node}/status") a tool's call can reach.

    A fixed segment in the call prefers the same fixed segment in the schema, and a {} prefers a
    parameter. Failing that, {} matches any segment: get_node_scan calls /nodes/{}/scan/{}, and
    the schema has one endpoint per kind of scan.
    """
    method, path = call
    want = path.strip("/").split("/")
    best: dict[int, set[str]] = {}
    for endpoint in endpoints:
        verb, _, template = endpoint.partition(" ")
        have = template.strip("/").split("/")
        if verb != method or len(have) != len(want):
            continue
        loose = 0
        for w, h in zip(want, have, strict=True):
            if w == h or (_is_param(w) and _is_param(h)):
                continue
            if _is_param(h) or _is_param(w):
                loose += 1
            elif not (ANY in w and _is_param(h)):
                break
        else:
            best.setdefault(loose, set()).add(endpoint)
    return best[min(best)] if best else set()
