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
├── fanout.py        one read per node or zone, where Proxmox has no endpoint for all of them
└── tools/           one module per API area:
                     nodes, qemu, lxc, storage, cluster, access, firewall,
                     disks, ceph, acme, sdn, notifications, pools, appliances
scripts/             generators, and pve_api/, the daily check of Proxmox's published API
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

## README animations and the social preview

Every SVG the README shows is generated: `python3 docs/gen/build.py` rebuilds them all, with their phone layouts, and `tests/test_readme_svgs.py` fails when a committed one is stale. The tool counts in them come from the registry.

`docs/social-preview.png` (1280×640) is `docs/social-preview.svg` rendered in a browser. It is the repository's social preview (Settings → General → Social preview) and the Pages site's `og:image`. Re-render it after changing `docs/gen/social.py`, then upload it again in the repository settings.

The Pages site is built by `site/build.py` from the README and the registry, and deployed by `.github/workflows/pages.yml`.

## Proxmox VE API changes

`.github/workflows/pve-api.yml` runs every day. It reads the schema behind [Proxmox's API viewer](https://pve.proxmox.com/pve-docs/api-viewer/) and compares it with the copy in `scripts/pve_api/pve-api.json`. It opens a pull request when an endpoint, parameter, return type or permission changed, or when the docs move to a new release (9.3 to 9.4). A new patch release or reworded documentation alone doesn't open one.

The pull request updates the copy, and its description lists the changes: breaking ones first, each with the tools that call that endpoint. It changes no tool; merging it only makes the new API the one to compare with, so fix or add tools on its branch or in a pull request of their own. While one is open, later changes are added to it. Close one without merging and it stays closed until the API changes again.

It needs one setting: **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests**. GitHub holds the test runs on a pull request opened this way until you press **Approve workflows to run** on it.

A download that isn't a complete schema fails the run instead of opening a pull request. So does one that lost more than 15% of the known endpoints or went back a version; if that's real, run the workflow by hand with *accept_large_change*.

To compare by hand: `uv run python scripts/pve_api/check.py --out pve-api-out`. `scripts/pve_api/tool_calls.py` works out which endpoints a tool calls from its handler's code, and `tests/test_pve_api.py` fails when it can't read one.
