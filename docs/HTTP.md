# Run it over HTTP

Serve the tools over MCP streamable HTTP, with one token and role per client.


`proxmox-mcp-server-http` serves the same tools over MCP streamable HTTP at `/mcp`, so the server can run as a network service instead of a process each client spawns. `PROXMOX_TOOLSETS` and `PROXMOX_READ_ONLY` apply as usual, and `/healthz` answers without auth for container health checks.

```bash
# Local only, no token needed:
uv run proxmox-mcp-server-http                       # http://127.0.0.1:8811/mcp

# On the network, a token is required:
MCP_HTTP_HOST=0.0.0.0 MCP_AUTH_TOKEN="$(openssl rand -hex 32)" uv run proxmox-mcp-server-http
```

The same image runs it in Docker:

```bash
docker run -p 8811:8811 --env-file .env -e MCP_HTTP_HOST=0.0.0.0 -e MCP_AUTH_TOKEN \
  ghcr.io/ry-ops/proxmox-mcp-server:latest proxmox-mcp-server-http
```

Clients send `Authorization: Bearer <token>`. For Claude Code:

```bash
claude mcp add --transport http proxmox http://pve-mcp.lan:8811/mcp \
  --header "Authorization: Bearer $MCP_AUTH_TOKEN"
```

**Anyone who can reach this endpoint can use every loaded tool with your Proxmox credentials.** So the server binds to `127.0.0.1` by default. It refuses any other address unless a token is set, or you opt out with `MCP_HTTP_ALLOW_NO_AUTH=true` because a proxy in front of it authenticates clients. The token check runs in constant time. On loopback, DNS-rebinding protection rejects requests whose Host header isn't a local address. Put TLS in front of it, for example with a reverse proxy, when the token crosses a network.

<a id="roles"></a>

## 🎭 One token per client, each with a role

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="http-roles-narrow.svg">
    <img src="http-roles.svg" width="100%" alt="Four clients call the HTTP server: ops with the admin role sees 372 tools, ci with the operator role sees 294, grafana with the read role sees 159, and a client with no token gets 401. The audit log records ci's clone as ok and grafana's stop_vm as refused.">
  </picture>
</p>

Give every client its own token, so you can tell them apart in the [audit log](../README.md#audit) and revoke one without the others. Each token carries a role:

| Role | Can use |
|---|---|
| `read` | only tools that read, like a dashboard or a monitoring agent |
| `operator` | everything except destructive tools: start, create, clone, snapshot, migrate |
| `admin` | everything the server loads |

```bash
MCP_AUTH_TOKENS="ops:admin:$(openssl rand -hex 32),grafana:read:$(openssl rand -hex 32)"
# or a file with one "name role token" per line, comments with #:
MCP_AUTH_TOKENS_FILE=/run/secrets/proxmox-mcp-tokens
```

Each client sees only the tools its role allows, and a call outside its role is refused before anything reaches Proxmox. Roles only narrow what the server already allows: `PROXMOX_READ_ONLY`, `PROXMOX_NO_DESTRUCTIVE`, toolsets and protected guests still apply to everyone. Tokens must be at least 16 characters, and names and tokens must be unique. `MCP_AUTH_TOKEN` still works, as an admin token named `default`.

<a id="wait"></a>

