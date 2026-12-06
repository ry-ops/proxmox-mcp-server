# Configuration

Every setting, then the toolsets that keep the tool list small, several clusters, and waiting for long tasks. Safety settings are explained in [SAFETY.md](SAFETY.md); HTTP settings in [HTTP.md](HTTP.md).

<a id="settings"></a>

## Settings

| Variable | Required | Default | What it does |
|---|:---:|---|---|
| `PROXMOX_HOST` | ✅¹ | | Hostname or IP, **without** scheme or port (`192.168.1.100`, not `https://192.168.1.100:8006`) |
| `PROXMOX_USER` | ✅¹ | | e.g. `root@pam`, `admin@pve` |
| `PROXMOX_TOKEN_NAME` + `PROXMOX_TOKEN_VALUE` | one of | | API token auth (recommended) |
| `PROXMOX_PASSWORD` | one of | | Password auth |
| `PROXMOX_PORT` | | `8006` | API port |
| `PROXMOX_TLS_FINGERPRINT` | one of² | | Trust only the node certificate with this SHA-256 fingerprint (`AB:CD:…`, from the node's System > Certificates); see [TLS](../README.md#pin) |
| `PROXMOX_CA_BUNDLE` | one of² | | CA file to verify against, e.g. a copy of `/etc/pve/pve-root-ca.pem`; works with Proxmox's default self-signed certificates |
| `PROXMOX_VERIFY_SSL` | one of² | `false` | Verify against the system's trusted CAs (a publicly trusted certificate) |
| `PROXMOX_TLS_NAME` | | | Name to check the certificate against when `PROXMOX_HOST` is an IP it doesn't name, e.g. `pve01.lab.example.com` for a Let's Encrypt certificate; works with `PROXMOX_VERIFY_SSL`, `PROXMOX_CA_BUNDLE` or a pin. See [Let's Encrypt through Cloudflare](#acme-cloudflare) |
| `PROXMOX_INSECURE_TLS` | one of² | `false` | Don't check the certificate at all. Not recommended: anyone on the network path can read the token |
| `PROXMOX_READ_ONLY` | | `false` | Refuse every write and advertise only read tools; see below |
| `PROXMOX_TOOLSETS` | | all | Comma-separated API areas to load; see below |
| `PROXMOX_NO_DESTRUCTIVE` | | `false` | Hide the 79 tools that delete, stop, wipe or roll back; see [Safety](#read-only) |
| `PROXMOX_PROTECTED_VMIDS` | | | Guest IDs and ranges no tool may change, e.g. `100,101,9000-9010` |
| `PROXMOX_NO_DELETE`, `PROXMOX_NO_GUEST_EXEC`, `PROXMOX_NO_SECRETS`, `PROXMOX_NO_POWER` | | `false` | Switch off one kind of action, by tool and by request; see [Switch off one kind of action](../README.md#gates) |
| `PROXMOX_DENY_TOOLS` | | | Tools never to offer, by name or pattern, e.g. `vm_agent_exec,delete_*`; see [Deny single tools](../README.md#deny) |
| `PROXMOX_ACME_CF_TOKEN` | | | Cloudflare API token for `setup_acme_cloudflare` and `get_acme_status`: Zone > DNS > Edit on the zone, ideally with an expiry date. Read from the environment so it never passes through the model |
| `PROXMOX_WAIT_TIMEOUT` | | `900` | Seconds a `wait` lasts before it returns with the task still running |
| `MCP_HTTP_HOST` | | `127.0.0.1` | HTTP entrypoint only: bind address |
| `MCP_HTTP_PORT` | | `8811` | HTTP entrypoint only: port |
| `MCP_AUTH_TOKEN` | | | HTTP entrypoint only: one admin bearer token; a token is required off loopback |
| `MCP_AUTH_TOKENS` | | | HTTP entrypoint only: several tokens with roles, `name:role:token,…`; see [Roles](../README.md#roles) |
| `MCP_AUTH_TOKENS_FILE` | | | HTTP entrypoint only: the same, one `name role token` per line |
| `PROXMOX_AUDIT_LOG` | | | File, or `stderr`, for a JSON-lines log of every write call; see [Audit log](../README.md#audit) |
| `PROXMOX_DOTENV` | | `1` | `0` to skip loading `.env`, so only the environment configures the server |
| `PROXMOX_AUDIT_READS` | | `false` | Log read calls too |
| `MCP_HTTP_ALLOW_NO_AUTH` | | `false` | HTTP entrypoint only: allow a non-loopback address with no token |
| `PDM_HOST` | ✅¹ | | Proxmox Datacenter Manager hostname or IP; loads the `pdm` toolset. See [Datacenter Manager](../README.md#pdm) |
| `PDM_PORT` | | `8443` | PDM API port |
| `PDM_TOKEN_ID` + `PDM_TOKEN_SECRET` | with `PDM_HOST` | | PDM API token, `user@realm!name`, and its secret |
| `PDM_CA_BUNDLE` | | | PDM's certificate (or its CA) to verify against |
| `PDM_TLS_NAME` | | | Name to check PDM's certificate against when `PDM_HOST` is an IP it doesn't name, e.g. `pdm` |
| `PDM_VERIFY_SSL` | | `false` | Verify PDM's certificate against the system's trusted CAs instead |
| `PDM_TLS_FINGERPRINT` | | | Trust only PDM's certificate with this SHA-256 fingerprint |
| `PDM_INSECURE_TLS` | | `false` | Don't check PDM's certificate at all (not recommended). With `PDM_HOST`, one of the four PDM TLS settings is required² |
| `PDM_PROTECTED_GUESTS` | | | `remote:ID` entries PDM tools may not change, e.g. `pve01:104,*:9000-9010` |

¹ Set `PROXMOX_HOST` (with `PROXMOX_USER` and a token or password) to talk to Proxmox VE directly, `PDM_HOST` to go through Datacenter Manager, or both.

² Since 3.0 the server checks the certificate before it sends a token, and won't start until one of these says how. Not sure which? Start it without any: the error shows the fingerprint your node presents, ready to paste once you've confirmed it on the node.

<a id="toolsets"></a>

<a id="toolsets"></a>

## 🎯 Toolsets: load only what you use

Every tool the server advertises sits in the client's context on every turn, and all 374 schemas come to roughly 48k tokens. Set `PROXMOX_TOOLSETS` to the areas you need:

```bash
PROXMOX_TOOLSETS=nodes,qemu,lxc,storage
```

| Setting | Tools | Approx. tokens |
|---|--:|--:|
| all (default) | 374 | 48k |
| `PROXMOX_NO_DESTRUCTIVE=true` | 295 | 38k |
| `nodes,qemu,lxc,storage,cluster` | 190 | 27k |
| `nodes,qemu,lxc,storage` | 140 | 21k |
| `PROXMOX_READ_ONLY=true` | 160 | 14k |
| `qemu` | 48 | 8k |

Every count includes `wait_for_task`, which loads with any selection, and `dry_run`, which loads with any write tool.

The names are `nodes`, `qemu`, `lxc`, `storage`, `cluster`, `access`, `firewall`, `disks`, `ceph`, `acme`, `sdn`, `notifications`, `pools` and `appliances`. `vms` and `containers` work as aliases for `qemu` and `lxc`. A misspelt name stops the server at startup with the list of valid ones. Toolsets combine with read-only mode.

## 🚦 Tool annotations

Each tool tells the client what it does, through standard MCP annotations:

- **`readOnlyHint: true`** on the 160 tools that only read, `dry_run` among them.
- **`destructiveHint: true`** on the 78 that delete, stop, wipe, roll back, restore over, or run commands in a guest.
- **`destructiveHint: false`** on the other writes, such as create, start or update.

A test sends every tool through a recording client and checks its read-only label against the HTTP methods it sends, so the labels can't drift from the code.

<a id="http"></a>

<a id="clusters"></a>

## 🏢 Several clusters

Run one server per cluster, each under its own name. Every cluster then gets its own credentials, toolsets, safety settings and audit log, and the assistant always knows which cluster a tool acts on, because the tool names carry the server name (`mcp__proxmox-lab__start_vm` and `mcp__proxmox-prod__start_vm`).

```json
{
  "mcpServers": {
    "proxmox-lab": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/proxmox-mcp-server", "run", "proxmox-mcp-server"],
      "env": { "PROXMOX_HOST": "10.0.10.5", "PROXMOX_USER": "root@pam",
               "PROXMOX_TOKEN_NAME": "automation", "PROXMOX_TOKEN_VALUE": "lab-token" }
    },
    "proxmox-prod": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/proxmox-mcp-server", "run", "proxmox-mcp-server"],
      "env": { "PROXMOX_HOST": "10.0.20.5", "PROXMOX_USER": "mcp@pve",
               "PROXMOX_TOKEN_NAME": "readonly", "PROXMOX_TOKEN_VALUE": "prod-token",
               "PROXMOX_NO_DESTRUCTIVE": "true", "PROXMOX_PROTECTED_VMIDS": "100-110",
               "PROXMOX_TOOLSETS": "nodes,qemu,lxc,storage" }
    }
  }
}
```

Give each extra cluster only the toolsets it needs, because every server's tools count against the client's context. Over HTTP, run one `proxmox-mcp-server-http` per cluster on its own port.

<a id="deploy"></a>

<a id="wait"></a>

<a id="acme-cloudflare"></a>

## 🔒 Let's Encrypt through Cloudflare

A node can get a browser-trusted certificate from Let's Encrypt without being reachable from the internet: Proxmox proves it owns the name by adding a TXT record through Cloudflare's API (the DNS-01 challenge), then renews the certificate by itself about 30 days before it expires.

1. In Cloudflare, create an API token from the **Edit zone DNS** template, limited to the zone (for example `example.com`) and with an expiry date.
2. Give it to the server as `PROXMOX_ACME_CF_TOKEN`, next to the Proxmox token, and restart it. The token never appears in a tool argument, a result or the audit log, and `get_acme_plugin` and `list_acme_plugins` mask the credentials Proxmox stores.
3. Ask for a staging certificate first: `setup_acme_cloudflare` with `node`, `domain` (e.g. `pve01.lab.example.com`) and `contact`. Staging certificates aren't trusted, but they prove the setup without Let's Encrypt's rate limits.
4. Run it again with `staging: false` for the trusted certificate.
5. Switch this server from a pin to checking by name, since every renewal changes the fingerprint: remove `PROXMOX_TLS_FINGERPRINT`, set `PROXMOX_VERIFY_SSL=true` and `PROXMOX_TLS_NAME=pve01.lab.example.com`, and restart. `PROXMOX_HOST` can stay an IP.

`get_acme_status` shows the served certificate's days left, the ACME setup and the token's expiry, and warns when renewal looks stuck or the token expires within 30 days. The token needs `Sys.Modify` on `/` in Proxmox to write ACME settings.

Two things to know: every certificate's names are published in Certificate Transparency logs, and the name only works in a browser once your local DNS resolves it to the node.

## ⏳ Waiting for long tasks

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="wait-narrow.svg">
    <img src="wait.svg" width="100%" alt="clone_vm with wait: true returns the finished task's outcome in one call. A backup outlasts the timeout and returns status running; wait_for_task then follows it to OK.">
  </picture>
</p>

Clone, migrate, backup, restore, disk moves, snapshots and power actions start a Proxmox task and return its ID, a UPID. Pass `wait: true` to any of these 30 tools and the result also carries the task's outcome:

```json
{"data":"UPID:pve2:0003A1B2:…:qmclone:9000:root@pam:","task":{"status":"stopped","exitstatus":"OK","ok":true}}
```

`wait_for_task` does the same for any UPID, including ones from the cluster task list. A failed task includes the last 20 lines of its log. A wait never fails just because a task is slow. After `PROXMOX_WAIT_TIMEOUT` seconds, 900 by default, it returns `status: "running"`, and calling `wait_for_task` again keeps waiting.

<a id="read-only"></a>

