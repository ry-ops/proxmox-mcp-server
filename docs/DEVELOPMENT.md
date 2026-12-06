# Development

Run the server and the tests from a clone.


```bash
uv sync                          # dependencies, including dev tools
uv run proxmox-mcp-server        # run the server directly (stdio)
uv run proxmox-mcp-server-http   # or over streamable HTTP
uv run pytest                    # tests
uv run ruff check .              # lint, as CI runs it
```

```
proxmox_mcp/
├── server.py        stdio entrypoint: tool calls, roles, guards, waits, audit
├── server_http.py   streamable-HTTP entrypoint: bearer tokens, loopback default
├── registry.py      toolsets, read-only and no-destructive filtering, annotations
├── auth.py          HTTP tokens and roles
├── audit.py         JSON-lines audit log
├── guards.py        protected guests
├── tasks.py         waiting for Proxmox tasks
├── prompts.py       MCP prompts: built-in workflows
├── resources.py     MCP resources: read-only cluster views
├── client.py        Proxmox API client: token/password auth, ticket renewal, read-only guard
└── tools/           one module per API area:
                     nodes, qemu, lxc, storage, cluster, access, firewall,
                     disks, ceph, acme, sdn, notifications, pools, appliances
tests/               pytest suite, run in CI on Python 3.10–3.13
docs/                these pages and the README animations; docs/gen/build.py regenerates every SVG
agent-card.json      A2A agent card
Dockerfile, docker-compose.yaml, setup.sh, test-connection.sh
QUICKSTART.md · SETUP.md · USAGE.md · CHANGELOG.md
```

## Dependencies
- **`mcp`** (>=2.3, <3): the MCP SDK. It serves both the handshake protocol (2024-11-05 to 2025-11-25) and the stateless 2026-07-28 protocol, so older and newer clients both connect.
- **`httpx`**: the async HTTP client.
- **`python-dotenv`**: loads `.env`.
- **`starlette`** and **`uvicorn`**: serve the HTTP entrypoint. `mcp` already depends on both.

