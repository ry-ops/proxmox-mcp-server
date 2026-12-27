<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/hero-narrow.svg">
    <img src="docs/hero.svg" width="100%" alt="proxmox-mcp-server between an AI assistant and a three-node Proxmox cluster. Three requests in turn: clone_vm and start_vm bring up web-02 on pve2; set_vm_config with dry_run previews memory 4096 to 8192 and sends nothing; stop_vm on protected VM 104 is refused. A strip lists the trust controls: read-only mode, dry run on any write, protected guests, audit log, TLS checked, untrusted text marked. Badges: 374 Proxmox VE tools, 89 Datacenter Manager tools, tested live on Proxmox VE 9.3.">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/ry-ops/proxmox-mcp-server/releases"><img src="https://img.shields.io/github/v/release/ry-ops/proxmox-mcp-server?color=ff8a1f&label=release" alt="Release"></a>
  <a href="ROADMAP.md#live-testing"><img src="https://img.shields.io/badge/Proxmox_VE_9.3-tested_live-3ddc84" alt="Proxmox VE 9.3: tested live"></a>
  <img src="https://img.shields.io/badge/tools-374-ff8a1f" alt="374 tools">
  <a href="#pdm"><img src="https://img.shields.io/badge/Datacenter_Manager-89_tools-3ddc84" alt="Proxmox Datacenter Manager: 89 tools"></a>
  <a href="#deploy"><img src="https://img.shields.io/badge/deploy_by_asking-Ubuntu_%C2%B7_Kali_%C2%B7_PDM_%C2%B7_Win11_(untested)-b58cff" alt="Deploy Ubuntu, Kali and PDM by asking; Windows 11 untested"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10+-3ec7ff" alt="Python 3.10+"></a>
  <a href="https://modelcontextprotocol.io/"><img src="https://img.shields.io/badge/MCP-2.x-b58cff" alt="MCP SDK 2.x"></a>
  <a href="https://github.com/ry-ops/proxmox-mcp-server/pkgs/container/proxmox-mcp-server"><img src="https://img.shields.io/badge/docker-ghcr.io-3ddc84" alt="Docker image on ghcr.io"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/ry-ops/proxmox-mcp-server"><img src="https://api.scorecard.dev/projects/github.com/ry-ops/proxmox-mcp-server/badge" alt="OpenSSF Scorecard"></a>

<p align="center"><b>proxmox-mcp-server is an open-source MCP server that lets Claude and other AI assistants manage Proxmox VE: 374 tools across VMs, containers, storage, clusters, Ceph, SDN and more, plus 89 for Proxmox Datacenter Manager.</b> It is built to be trusted: read-only mode, dry runs, protected guests, an audit log, TLS checked by default, and untrusted text marked as data.</p>

<p align="center"><sub>Tested live on Proxmox VE 9.2.24 and 9.3.1 (single node): reads, writes and the Ubuntu, Kali and Datacenter Manager deploys. <a href="ROADMAP.md#live-testing">What was run</a>.</sub></p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#talk">Talk to it</a> ·
  <a href="#read-only">Safety</a> ·
  <a href="#checklist">What to look for</a> ·
  <a href="#tools">374 tools</a> ·
  <a href="#deploy">Deploy by asking</a> ·
  <a href="#pdm">Datacenter Manager</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="docs/CONFIGURATION.md">Configuration</a> ·
  <a href="docs/TROUBLESHOOTING.md">Troubleshooting</a>
</p>

---

## ✨ Highlights

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/highlights-narrow.svg">
    <img src="docs/highlights.svg" width="100%" alt="A tour of the highlights, one animated slide each: deploy an OS by asking, every cluster through Datacenter Manager, 374 tools across 14 areas, built-in prompts, waiting for long tasks, toolsets, stdio or HTTP with per-client roles, and the A2A agent card.">
  </picture>
</p>

<a id="new"></a>

## 🆕 What's new in 3.1.3

- **Seven tools that always failed now work.** They called endpoints Proxmox VE doesn't have. `create_ceph_mon`, `create_ceph_mgr`, `create_ceph_mds` and `create_ceph_fs` now name the daemon or filesystem where Proxmox expects it. `analyze_schedule` is a read, so read-only mode offers it too. `get_cluster_firewall_log` returns every node's log, and `list_node_sdn_vnets` lists each VNet with its zone. Names and inputs are unchanged. Checked against Proxmox's source code, not yet on a live node.
- **A daily check for Proxmox API changes.** When Proxmox changes an endpoint or parameter, a workflow opens a pull request that names the tools it affects. [How it works](docs/DEVELOPMENT.md#proxmox-ve-api-changes).
- **Let's Encrypt certificates through Cloudflare DNS.** `setup_acme_cloudflare` gets a node its certificate without opening the node to the internet, and `get_acme_status` warns when a renewal looks stuck.

Everything in this release is in the [changelog](CHANGELOG.md#313---2026-12-26).

<a id="talk"></a>

## 💬 Talk to your cluster

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/chat-narrow.svg">
    <img src="docs/chat.svg" width="100%" alt="Talk to your cluster: four questions and the tools that answer them, each labelled read-only or destructive. Which guests use the most memory (get_cluster_resources); run df -h / inside VM 120 (vm_agent_exec, then vm_agent_exec_status); what failed overnight (list_cluster_tasks, get_task_log); draw my lab (get_cluster_topology as mermaid).">
  </picture>
</p>

Once it's connected, just ask:

> *"Can you list all VMs in my Proxmox cluster?"*
> *"What's the status of VM 100 on node pve1?"*
> *"Create a snapshot called 'backup-2025' for VM 100 on pve1."*
> *"Show me the storage usage on all nodes."*
> *"List all running tasks in the cluster."*
> *"Clone VM 9000 to a new VM called web-02 and start it."*
> *"Run `df -h` inside VM 120 using the guest agent and show me the output."*
> *"Make three Ubuntu VMs on pve1 at 192.168.1.181–183 with my SSH key, ready for a K3s cluster."*

There are more worked examples in [USAGE.md](USAGE.md).

<a id="prompts"></a>

<a id="quick-start"></a>

## 🚀 Quick start

You need **Python 3.10+** with [`uv`](https://github.com/astral-sh/uv), or Docker, and **Proxmox VE 6.0 or later**.

> [!WARNING]
> **`pip install proxmox-mcp-server` installs a different project.** The `proxmox-mcp-server` package on PyPI is unrelated to this repository. Install this server from a [release](https://github.com/ry-ops/proxmox-mcp-server/releases/latest), a clone or `ghcr.io/ry-ops/proxmox-mcp-server`, as below.

**1. Make an API token.** In the Proxmox UI, go to **Datacenter → Permissions → API Tokens → Add**. For full access, uncheck *Privilege Separation* so the token inherits your user's permissions. Copy the secret; you won't see it again. The full token ID looks like `root@pam!automation`.

**2. Run the server** with one of these:

<details open>
<summary><b>Claude Desktop, one click</b></summary>

Download `proxmox-mcp-server-<version>.mcpb` from the [latest release](https://github.com/ry-ops/proxmox-mcp-server/releases/latest) and open it: Claude Desktop installs it and shows a settings form (host, user, token, certificate fingerprint and the guardrails). It needs no Python of your own: Claude Desktop installs the locked dependencies with `uv`. The bundle starts **read-only**; untick *Read-only* to let Claude make changes. Check where it came from first:

```bash
gh attestation verify proxmox-mcp-server-<version>.mcpb --repo ry-ops/proxmox-mcp-server
```
</details>

<details>
<summary><b>uv, from a clone</b></summary>

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh     # if you don't have uv
git clone https://github.com/ry-ops/proxmox-mcp-server && cd proxmox-mcp-server
./setup.sh                                          # or: uv sync

export PROXMOX_HOST="192.168.1.100"
export PROXMOX_USER="root@pam"
export PROXMOX_TOKEN_NAME="automation"
export PROXMOX_TOKEN_VALUE="your-token-here"
export PROXMOX_TLS_FINGERPRINT="AB:CD:…"           # node > System > Certificates; see TLS below
./test-connection.sh                                # checks TLS, connection, auth and permissions
```

A `.env` file in the project directory is loaded automatically; see [`.env.example`](.env.example).
</details>

<details>
<summary><b>Docker</b></summary>

A multi-arch image is published to GitHub Container Registry on every push to `main` and for each release tag:

```bash
docker pull ghcr.io/ry-ops/proxmox-mcp-server:latest   # or a version tag, e.g. :3.1.3
docker run -i --rm --env-file .env ghcr.io/ry-ops/proxmox-mcp-server:latest
```

MCP clients talk over stdio, so run the container interactively (`-i`). `docker-compose.yaml` does the same using your `.env`. To serve it over HTTP instead, see [Run it over HTTP](docs/HTTP.md).

Images are signed with Sigstore and carry build provenance and an SBOM. [SECURITY.md](SECURITY.md#verify-what-you-run) shows how to verify one before you run it.
</details>

**3. Connect your MCP client.** For Claude Desktop, edit `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, or `%APPDATA%/Claude/claude_desktop_config.json` on Windows:

<details open>
<summary><b>uv + API token (recommended)</b></summary>

```json
{
  "mcpServers": {
    "proxmox": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/proxmox-mcp-server", "run", "proxmox-mcp-server"],
      "env": {
        "PROXMOX_HOST": "192.168.1.100",
        "PROXMOX_USER": "root@pam",
        "PROXMOX_TOKEN_NAME": "automation",
        "PROXMOX_TOKEN_VALUE": "your-token-value-here",
        "PROXMOX_TLS_FINGERPRINT": "AB:CD:…"
      }
    }
  }
}
```
Use the **absolute** path to your clone.
</details>

<details>
<summary><b>uv + password</b></summary>

```json
{
  "mcpServers": {
    "proxmox": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/proxmox-mcp-server", "run", "proxmox-mcp-server"],
      "env": {
        "PROXMOX_HOST": "192.168.1.100",
        "PROXMOX_USER": "root@pam",
        "PROXMOX_PASSWORD": "your-password-here",
        "PROXMOX_TLS_FINGERPRINT": "AB:CD:…"
      }
    }
  }
}
```
</details>

<details>
<summary><b>Docker</b></summary>

```json
{
  "mcpServers": {
    "proxmox": {
      "command": "docker",
      "args": ["run", "-i", "--rm",
        "-e", "PROXMOX_HOST", "-e", "PROXMOX_USER", "-e", "PROXMOX_TOKEN_NAME", "-e", "PROXMOX_TOKEN_VALUE", "-e", "PROXMOX_TLS_FINGERPRINT",
        "ghcr.io/ry-ops/proxmox-mcp-server:latest"],
      "env": {
        "PROXMOX_HOST": "192.168.1.100",
        "PROXMOX_USER": "root@pam",
        "PROXMOX_TOKEN_NAME": "automation",
        "PROXMOX_TOKEN_VALUE": "your-token-value-here",
        "PROXMOX_TLS_FINGERPRINT": "AB:CD:…"
      }
    }
  }
}
```
</details>

<details>
<summary><b>Claude Code</b></summary>

```bash
claude mcp add proxmox \
  -e PROXMOX_HOST=192.168.1.100 -e PROXMOX_USER=root@pam \
  -e PROXMOX_TOKEN_NAME=automation -e PROXMOX_TOKEN_VALUE=your-token-value-here \
  -e PROXMOX_TLS_FINGERPRINT=AB:CD:… \
  -- uv --directory /absolute/path/to/proxmox-mcp-server run proxmox-mcp-server
```
Add `-e PROXMOX_TOOLSETS=nodes,qemu,lxc,storage` to keep the tool list small. For a server you run over HTTP, see [Run it over HTTP](#http).
</details>

**4. Restart your client completely** (quit it, don't just close the window), and ask it to list your VMs. More detail in [QUICKSTART.md](QUICKSTART.md) and [SETUP.md](SETUP.md).

`PROXMOX_TLS_FINGERPRINT` is the node certificate's SHA-256 fingerprint, from the node's **System > Certificates**. Not sure of it? Start the server without it: it stops and prints the fingerprint your node presented, ready to paste once you've confirmed it. A CA bundle works instead; see [TLS](#pin).

<a id="clusters"></a>

<a id="read-only"></a>

## 🔒 Built to be trusted

<a id="audit"></a>

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/trust-narrow.svg">
    <img src="docs/trust.svg" width="100%" alt="The trust deck, one animated slide each: three modes (374 tools by default, 295 without destructive tools, 161 read-only); protected guests; dry run on any write, showing each setting's current and new value; four switches (no delete, no power, no guest exec, no secrets) plus a deny list; the audit log, with secrets written as ***; untrusted text from guests and other admins marked as data, with instruction-like text quoted as a warning; TLS pinned by fingerprint or checked against a CA, or the server won't start; two locks, read-only mode plus a PVEAuditor token; and a verifiable supply chain: signed images, build provenance and SBOM, pinned Actions, signed commits, OpenSSF Scorecard.">
  </picture>
</p>


A model can misread a request, and text it reads can try to steer it. So the server doesn't rely on the model to be careful; every limit below is enforced in code, and tests check each one.

- **Three modes.** All 374 tools by default; 295 with `PROXMOX_NO_DESTRUCTIVE=true`; only the 161 read tools with `PROXMOX_READ_ONLY=true`, which the API client enforces too.
- **Protected guests.** `PROXMOX_PROTECTED_VMIDS=100,101,9000-9010`: no tool may power, change, snapshot, migrate or delete them.
- <a id="dry-run"></a>**Dry run any write.** `dry_run` returns the request a write would send, with each setting's current and new value, and sends nothing.
- **Switches and a deny list.** Turn off one kind of action, or single tools by name ([below](#gates)).
- **Audit log.** `PROXMOX_AUDIT_LOG` writes one JSON line per write call, with secrets as `***`.
- <a id="untrusted"></a>**Untrusted text is marked.** Guest descriptions, comments, guest-agent output and log lines come back marked as data, text that reads like orders to an AI is quoted as a warning, and hidden Unicode is removed.
- <a id="pin"></a>**TLS checked by default.** The server won't send a token until a pinned fingerprint or a CA has checked the certificate.
- **Verifiable builds.** Images are signed with Sigstore and carry build provenance and an SBOM; Actions are pinned to commits and commits to `main` are signed. [Verify what you run](SECURITY.md#verify-what-you-run).

Every control, with its exact behaviour and limits, is in **[docs/SAFETY.md](docs/SAFETY.md)**. To report a vulnerability, see [SECURITY.md](SECURITY.md).

<a id="gates"></a>

### 🎚️ Switch off one kind of action

Between all writes and read-only there are four switches, each off by default:

| Setting | Switches off | Tools hidden |
|---|---|---|
| `PROXMOX_NO_DELETE=true` | Deleting anything (guests, snapshots, storage, users, rules, pools…), wiping or unlinking disks, reverting pending network changes, revoking certificates | 53 |
| `PROXMOX_NO_GUEST_EXEC=true` | Running commands in a guest, reading or writing files in it, setting a guest user's password, opening a console | 5 |
| `PROXMOX_NO_SECRETS=true` | Creating or setting credentials: API tokens (their secret is shown once), passwords, TFA, custom certificates and keys, the subscription key, ACME accounts and DNS plugins, console tickets | 12 |
| `PROXMOX_NO_POWER=true` | Starting, stopping, shutting down, rebooting, resetting, suspending or resuming guests and nodes, waking nodes | 25 |

Each switch works twice: the matching tools are hidden and refused by name, **and** the API client refuses the matching request whichever tool builds it, so `PROXMOX_NO_POWER` also stops a restore with `start=1`. <a id="deny"></a>`PROXMOX_DENY_TOOLS=vm_agent_exec,delete_*` removes single tools by name or pattern. [More](docs/SAFETY.md#gates).

<a id="checklist"></a>

## ✅ What to look for in a Proxmox MCP server

An MCP server holds your Proxmox credentials and acts on what a model decides. Before you connect one, check:

| Question | This server |
|---|---|
| Can it be limited to reads, enforced below the tool list? | ✅ `PROXMOX_READ_ONLY`, checked again in the API client |
| Can you see a change before it is made? | ✅ `dry_run` on any write, with current and new values |
| Can specific guests be made untouchable? | ✅ `PROXMOX_PROTECTED_VMIDS`, and `PDM_PROTECTED_GUESTS` per remote |
| Can one kind of action be switched off? | ✅ no delete, no power, no guest exec, no secrets, plus a deny list |
| Is every write logged, with secrets redacted? | ✅ JSON-lines audit log |
| Is text from guests and other admins treated as data? | ✅ marked, instruction-like text quoted, hidden Unicode removed |
| Does it refuse unchecked TLS? | ✅ won't start without a pinned fingerprint, a CA or an explicit opt-out |
| Over HTTP, is each client authenticated and scoped? | ✅ one bearer token and role (read, operator, admin) per client |
| Can you verify the build you run? | ✅ signed image, build provenance, SBOM; signed commits |
| Does it cover the whole API, or a demo slice? | ✅ 374 Proxmox VE tools in 14 areas, 89 Datacenter Manager tools |
| Can it keep the tool list small? | ✅ `PROXMOX_TOOLSETS`, from 48 to 374 tools |
| Is it tested against a real cluster? | ✅ live on Proxmox VE 9.2 and 9.3; 1,800+ unit tests in CI |

## ⚙️ How it works

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/how-it-works-narrow.svg">
    <img src="docs/how-it-works.svg" width="100%" alt="Every tool call passes four checkpoints inside the server before it reaches the Proxmox VE API: the tool list (toolsets, roles, switches, deny list), guards (argument checks, protected guests), dry run, and the API client (read-only gate, TLS pinned or checked against a CA). list_vms passes and its result comes back with a guest description marked untrusted; stop_vm on protected VM 104 is refused at the guards; delete_vm with dry_run stops at the first write unsent. The audit log records each write.">
  </picture>
</p>

- **Your MCP client** (Claude Desktop, Claude Code, or anything that speaks MCP) starts the server and talks to it over **stdio**. Or you run it as a service and clients connect over **[streamable HTTP](#http)**.
- **`PROXMOX_TOOLSETS`** decides which API areas the server loads, and so which tools the client sees. Each tool is labelled read-only or destructive.
- **The server** (Python, `httpx`, the MCP SDK) turns each tool call into a request to the **Proxmox VE REST API** over HTTPS on port **8006**, authenticated with an **API token** or a **password**.
- **Every call passes the same checks:** the tool list, argument checks and protected guests, the dry run, and the API client's read-only gate and TLS check. Text other people wrote is marked on the way back.

<a id="tools"></a>
## 🧰 374 tools, 14 areas

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/tools-narrow.svg">
    <img src="docs/tools.svg" width="100%" alt="A tile map of the server's tools by API area, bigger tiles for more tools: Nodes 50, Cluster and HA 50, QEMU VMs 46, Access control 33, Ceph 33, Firewall 31, LXC containers 28, Notifications 23, Disks 17, ACME and certs 19, SDN 16, Storage and backup 14, Appliances 7, Pools 5, plus wait_for_task and dry_run, which every toolset loads: 374 in all. Each tile names its toolset. Then everything but nodes, qemu, lxc and storage dims, and the count drops to 140: what PROXMOX_TOOLSETS=nodes,qemu,lxc,storage loads.">
  </picture>
</p>

| Area | Tools | Highlights |
|------|------:|------------|
| Nodes | 50 | Status, config, running and installed kernels, package versions and APT history, APT repositories and index refresh, subscription, DNS/hosts/time, network interfaces, services, syslog, power and suspend-all |
| QEMU VMs | 46 | Lifecycle, create/clone/delete, config, snapshots, migration, disk resize/move, RRD metrics, guest agent (`vm_agent_exec`, `vm_agent_exec_status`), VNC proxy |
| LXC containers | 28 | Lifecycle, create/clone/delete, config, snapshots, migration, resize |
| Storage & backup | 14 | Storage definitions, content and volumes, URL downloads, `vzdump` backup and restore |
| Cluster | 50 | Status, resources, topology graph (`get_cluster_topology`), options, log, tasks, HA resources and rules, HA migrate and relocate, maintenance mode, arm/disarm, replication, backup jobs, bulk start/shutdown/suspend/migrate |
| Access control | 33 | Users, API tokens, groups, roles, ACLs, realms |
| Firewall | 31 | Cluster and node rules, security groups, aliases, IP sets, macros, logs (per-VM and per-container rules are in the guest modules) |
| Disks | 17 | SMART, wipe, GPT init, LVM, LVM-thin, ZFS, directory storage |
| Ceph | 33 | Status, OSDs, monitors, managers, MDS, pools, flags, CRUSH |
| ACME & certificates | 19 | ACME accounts and plugins, node certificate ordering, custom certs, Let's Encrypt through Cloudflare DNS |
| SDN | 16 | Zones, VNets, subnets, apply |
| Notifications | 23 | Gotify, sendmail, SMTP and webhook endpoints, matchers |
| Pools | 5 | Resource pool CRUD |
| Appliances | 7 | Deploy by asking: `deploy_ubuntu_vm`, `deploy_kali_vm`, `deploy_windows11_vm`, `deploy_pdm_vm` and `list_os_images` ([more](#deploy)). `deploy_fortigate_vm`: FortiGate-VM from Fortinet's KVM image, WAN/LAN NICs on chosen bridges and VLANs, sized for the free evaluation license. `deploy_cloud_vms`: VMs from a cloud image (e.g. Ubuntu's) with cloud-init user, SSH key and a static IP or DHCP each, disk grown and started |

One more tool, `wait_for_task`, is loaded with every toolset. It waits for any Proxmox task to finish; see [Waiting for long tasks](#wait).

Tool names follow the Proxmox API: `list_*`, `get_*`, `create_*`, `update_*`/`set_*`, `delete_*`, plus actions such as `start_vm`, `migrate_container` or `apply_sdn`. Each area is one module in [`proxmox_mcp/tools/`](proxmox_mcp/tools/). **[docs/TOOLS.md](docs/TOOLS.md)** lists every tool, generated from the code: what it does, whether it reads, writes or destroys, which switches turn it off, and its required inputs. Your MCP client shows each tool's full input schema, or you can list them all locally:

```bash
uv run python -c "from proxmox_mcp.server import ALL_TOOLS; print('\n'.join(sorted(t.name for t in ALL_TOOLS)))"
```

### Handy recipes

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/recipes-narrow.svg">
    <img src="docs/recipes.svg" width="100%" alt="Handy recipes, one animated slide each, showing the tools to chain: inventory (list_nodes, get_cluster_resources, list_vms, list_containers, list_storage); map the lab (get_cluster_topology, or format: mermaid); VM lifecycle (create_vm, clone_vm, start_vm, shutdown_vm, reboot_vm, migrate_vm); disk images (download_url_to_storage with content=import, then create_vm with import-from, or import_vm_disk); updates and kernels (get_node_kernel, get_node_apt_versions, refresh_node_apt_index, get_node_apt_update, get_node_apt_history, get_node_apt_repositories); high availability (list_ha_rules, create_ha_rule, migrate_ha_resource, set_node_maintenance, get_ha_manager_status); snapshots (create_vm_snapshot, list_vm_snapshots, rollback_vm_snapshot, delete_vm_snapshot); monitoring (get_node_status, get_vm_status, get_vm_rrddata, get_node_storage_status); tasks (list_cluster_tasks, list_node_tasks, get_task_status, get_task_log); guest agent (vm_agent_exec, then vm_agent_exec_status); cluster nodes (download_url_to_storage, deploy_cloud_vms, then k3s-mcp-server create_cluster).">
  </picture>
</p>


### 🧭 Built-in prompts and resources

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/prompts-narrow.svg">
    <img src="docs/prompts.svg" width="100%" alt="Typing /mcp__proxmox__ in the client lists five prompts. Choosing cluster_health_check runs five read-only tools and the assistant reports one critical item, one warning and what is OK. Resources such as proxmox://cluster/resources attach live state without a tool call.">
  </picture>
</p>

The server ships **MCP prompts**, ready-made workflows your client lists by name. In Claude Code, type `/` to see them, for example `/mcp__proxmox__cluster_health_check`.

| Prompt | What it does |
|---|---|
| `cluster_health_check` | Read-only check of quorum, nodes, guests, failed tasks, HA and Ceph, reported by severity |
| `capacity_report` | Read-only storage, CPU and memory report with the biggest consumers; takes `threshold_percent` |
| `safe_change` | Snapshot a guest, make your change after your go-ahead, verify it, and offer a rollback; takes `vmid` and `change` |
| `investigate_failed_tasks` | Read-only: failed tasks, their logs, grouped by cause with fixes; takes `hours` |
| `decommission_guest` | Back up, stop and delete a guest, asking before every change; takes `vmid` |

Prompts only guide the model. Every step is still an ordinary tool call, so roles, read-only mode and protected guests apply as usual.

**MCP resources** let a client attach live cluster state as context without spending tool calls:

| Resource | Contents |
|---|---|
| `proxmox://cluster/status` | Quorum and node membership |
| `proxmox://cluster/resources` | Every node, VM, container and storage with live usage |
| `proxmox://cluster/tasks` | Recent tasks, with status |
| `proxmox://nodes` | Nodes with CPU, memory and uptime |
| `proxmox://storage` | Storage definitions |
| `proxmox://nodes/{node}/status` | One node in detail |
| `proxmox://vms/{node}/{vmid}/config`, `proxmox://cts/{node}/{vmid}/config` | One guest's configuration |

Each resource is a single read, so resources work in read-only mode and for every role.

<a id="how"></a>

<a id="deploy"></a>

### 🧑‍🚀 Deploy an OS by asking

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/deploy-narrow.svg">
    <img src="docs/deploy.svg" width="100%" alt="You ask for a Kali VM and the server runs deploy_kali_vm: it fetches Kali's official cloud image and checks its SHA-256, repacks the sparse 25 GiB disk as a 1.06 GiB qcow2, builds a cloud-init seed ISO, creates and boots VM 120, waits for the guest agent to report 10.0.0.77, and deletes the seed ISO. Below, Ubuntu, Kali, Windows 11 and Datacenter Manager build side by side, each finishing with how to reach the machine.">
  </picture>
</p>

Ask for a VM by name and the server does the rest: fetches the official image (checksum verified, cached on storage and reused), builds a small seed ISO with the first-boot settings, creates and starts the VM, waits until its guest agent answers, and reports how to reach it.

| Tool | What you get |
|---|---|
| `deploy_ubuntu_vm` | Ubuntu 24.04 LTS from the official cloud image |
| `deploy_kali_vm` | Kali Linux from its official cloud image. It ships as `.tar.xz`, which Proxmox can't import, so the server repacks its sparse 25 GiB disk as qcow2 and uploads only the ≈1 GiB of data |
| `deploy_pdm_vm` | Proxmox Datacenter Manager on a Debian 13 VM, installed by cloud-init from the no-subscription repository; reports `https://<ip>:8443` and the `root@pam` login |
| `deploy_windows11_vm` | Windows 11 installed unattended: q35, UEFI, Secure Boot keys, TPM 2.0, VirtIO disk and network, VirtIO guest tools. Uses a Windows 11 ISO already on storage (Microsoft has no stable download link); installs without a product key, so activation is yours |
| `list_os_images` | What's cached on the node, and with `check_upstream`, the latest official versions |

Give an SSH public key, or the tool generates a password and returns it once (the audit log redacts passwords). The seed ISO holds those credentials, so it's deleted as soon as the guest is up, and if a deploy fails partway, the half-made VM and the seed ISO are removed before the error is reported. Without `bridge`, the tools use `vmbr0`, or the node's only bridge; a bridge that doesn't exist is refused before anything is created. Each tool takes the usual sizing and network inputs (`cores`, `memory`, `disk_gb`, `bridge`, `vlan`, a static `ip` or DHCP) and `wait_until_ready` / `ready_timeout`. Windows Setup takes 20 to 40 minutes; with a shorter timeout the tool returns `installing` and says what to clean up after.

**Tested live** on Proxmox VE 9.2.24: Ubuntu was ready in 30 seconds, Kali in 1.5 minutes (download and repack included), and Datacenter Manager in under 3 minutes with its web UI answering. `deploy_windows11_vm` isn't verified yet: in the first live run the VM was created but Setup didn't start ([details](ROADMAP.md#live-testing)).

<a id="pdm"></a>

### 🛰️ Proxmox Datacenter Manager

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/pdm-narrow.svg">
    <img src="docs/pdm.svg" width="100%" alt="proxmox-mcp's pdm toolset connects to Proxmox Datacenter Manager with an API token. One pdm_list_resources call fans out to three remotes and returns their guests, nodes and datastores. pdm_pve_remote_migrate_guest moves web-01 from pve-lab to the pve-prod cluster. pdm_pve_stop_guest on the protected guest pve-lab:104 is refused, and pdm_collect_metrics, which PDM reserves for root@pam, explains the elevated permission it needs.">
  </picture>
</p>

If you run [Proxmox Datacenter Manager](https://pdm.proxmox.com/) (PDM), point the server at it and the `pdm` toolset loads: 89 tools that reach every Proxmox VE cluster and Proxmox Backup Server PDM manages, through one connection. It can run alongside a direct Proxmox VE connection, or on its own.

- **Across everything:** resources, top consumers, tasks, pending updates and subscriptions for all remotes at once.
- **Per remote:** nodes, guests, configs, snapshots, storage, firewall, tasks and metrics on Proxmox VE remotes; datastores, namespaces, snapshots and tasks on Backup Server remotes; SDN and Ceph.
- **Actions:** start, stop, shut down and resume guests; create, delete, roll back and describe snapshots; migrate within a cluster or **to another cluster** (`pdm_pve_remote_migrate_guest`); stop tasks; refresh updates, task caches and metrics. Actions take `wait`.

Tools that cover both VMs and containers take `type` (`qemu` or `lxc`). Every input is checked against PDM's own schema before a request is sent.

**[docs/PDM.md](docs/PDM.md)** has the token roles PDM needs, the seven tools PDM reserves for `root@pam`, certificate settings and `PDM_PROTECTED_GUESTS`.

<a id="web-ui"></a>

### 🖥️ Use it alongside a web UI

The server talks to the Proxmox API directly, so it doesn't replace a web UI or need one: the assistant and the people on your team can work on the same cluster at the same time. Changes made either way show up in the other on the next read.

A dashboard such as [ProxCenter](https://proxcenter.io/) (a Proxmox VE and Backup Server management UI; its Community Edition is AGPL-3.0) is a good companion. People use the dashboard for inventory, charts and day-to-day clicks, and the assistant uses this server for questions, bulk changes and runbooks. We run that pairing in our test lab, both connected to the same Proxmox VE 9.2 node.

To keep the two apart and accountable:

- **Give each one its own API token.** You can then revoke one without touching the other, and the Proxmox task log names the token behind every action, so you can see whether a person or the assistant ran it.
- **Grant each token what it needs.** A dashboard that runs migrations and updates needs broad rights; the assistant can stay on PVEAuditor with `PROXMOX_READ_ONLY=true` until you want it to act.
- **Protect what matters in both.** `PROXMOX_PROTECTED_VMIDS` stops the assistant from changing listed guests whatever the token allows; set the matching permissions in the dashboard too.

This server doesn't call ProxCenter's own API (that API is an Enterprise feature); both talk to Proxmox.

<a id="faq"></a>

## ❓ FAQ

### What is proxmox-mcp-server?
An open-source [Model Context Protocol](https://modelcontextprotocol.io/) server, written in Python under the MIT license, that gives AI assistants such as Claude the Proxmox VE API as 374 tools, and Proxmox Datacenter Manager as 89 more. You ask in plain English; the assistant calls the tools.

### Which AI clients does it work with?
Any MCP client: Claude Desktop (one-click `.mcpb` bundle), Claude Code, and others that speak MCP over stdio or streamable HTTP. It supports MCP protocol versions from 2024-11-05 to 2026-07-28.

### Which Proxmox versions are supported?
Proxmox VE 6.0 and later; it is tested live on 9.2.24 and 9.3.1. A few options need 9.3, and their descriptions say so. The `pdm` toolset targets Proxmox Datacenter Manager 1.1.

### Is it on PyPI?
No. The `proxmox-mcp-server` package on PyPI is a different project. Install this one from a [release](https://github.com/ry-ops/proxmox-mcp-server/releases/latest), a clone with `uv`, or the `ghcr.io/ry-ops/proxmox-mcp-server` image.

### Can the assistant change things without me knowing?
Every tool is labelled read-only or destructive, so your client can ask before each write. On top of that you can run read-only, hide destructive tools, protect guests, switch off whole kinds of action, preview writes with `dry_run`, and log every write. See [Built to be trusted](#read-only).

### How do I give it read-only access?
Set `PROXMOX_READ_ONLY=true` and use an API token with only the PVEAuditor role. The server refuses writes, and Proxmox would refuse them too.

### Does it protect against prompt injection?
It reduces the risk: text written by guests or other admins comes back marked as untrusted, text that reads like instructions to an AI is quoted as a warning, and invisible Unicode is removed. No marking can guarantee a model won't be fooled, so pair it with the limits above, and a token with no more rights than it needs.

### Will 374 tools fill my context window?
All of them cost about 48k tokens. `PROXMOX_TOOLSETS=nodes,qemu,lxc,storage` loads 140 (about 21k tokens), and `qemu` alone loads 48. See [toolsets](docs/CONFIGURATION.md#toolsets).

### Can it manage several clusters?
Yes: run one server per cluster under its own name, or point it at Proxmox Datacenter Manager and reach every cluster through one connection. See [several clusters](docs/CONFIGURATION.md#clusters).

### Can I use it alongside a web UI such as ProxCenter?
Yes. The server and a web UI each talk to the Proxmox API, so people can keep their dashboard while the assistant works on the same cluster. Give each its own API token so the Proxmox task log shows who did what. See [Use it alongside a web UI](#web-ui).

### Can it create VMs from scratch?
Yes. Ask for Ubuntu, Kali or a Datacenter Manager and the server fetches the official image, checks its checksum, installs it unattended and reports how to reach it. Windows 11 is supported but not yet tested live. See [Deploy an OS by asking](#deploy).

### How do I check that the image I run is genuine?
Images are signed keylessly with Sigstore and carry build provenance and an SBOM: `gh attestation verify oci://ghcr.io/ry-ops/proxmox-mcp-server:<tag> --repo ry-ops/proxmox-mcp-server`. See [SECURITY.md](SECURITY.md#verify-what-you-run).

<a id="wait"></a><a id="toolsets"></a><a id="clusters"></a>

## 🔧 Configuration

Set `PROXMOX_HOST`, `PROXMOX_USER`, a token (`PROXMOX_TOKEN_NAME` and `PROXMOX_TOKEN_VALUE`) or `PROXMOX_PASSWORD`, and a TLS setting. Everything else is optional. **[docs/CONFIGURATION.md](docs/CONFIGURATION.md)** lists every setting and covers:

- **Toolsets:** `PROXMOX_TOOLSETS=nodes,qemu,lxc,storage` loads only the areas you use.
- **Several clusters:** one server per cluster, each with its own credentials and limits.
- **Waiting for long tasks:** `wait: true` on clone, migrate, backup and 27 more, or `wait_for_task` for any task.
- **Tool annotations:** read-only and destructive hints for the client.

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/wait-narrow.svg">
    <img src="docs/wait.svg" width="100%" alt="clone_vm with wait: true returns the finished task's outcome in one call. A backup outlasts the timeout and returns status running; wait_for_task then follows it to OK.">
  </picture>
</p>

<a id="http"></a><a id="roles"></a>

## 🌐 Run it over HTTP

`proxmox-mcp-server-http` serves the same tools over MCP streamable HTTP, so one server can serve several clients. It binds to `127.0.0.1` by default and refuses any other address without a token. Give each client its own token and role (read, operator or admin) so you can tell them apart in the audit log and revoke one alone. **[docs/HTTP.md](docs/HTTP.md)** has the setup.

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/http-roles-narrow.svg">
    <img src="docs/http-roles.svg" width="100%" alt="Four clients call the HTTP server: ops with the admin role sees 374 tools, ci with the operator role sees 295, grafana with the read role sees 161, and a client with no token gets 401. The audit log records ci's clone as ok and grafana's stop_vm as refused.">
  </picture>
</p>

<a id="a2a"></a>

## 🤝 Agent-to-agent (A2A)

[`agent-card.json`](agent-card.json) describes the server to other agents: its identity, authentication and all 463 tools, each flagged read-only or destructive. A test fails if it drifts from the code. **[docs/A2A.md](docs/A2A.md)** shows how to discover, call and orchestrate it.

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/a2a-narrow.svg">
    <img src="docs/a2a.svg" width="100%" alt="A slide deck about agent-card.json: the server's identity and capability manifest, with its name, version, protocol, authentication methods (API token or password) and 463 tools; 374 Proxmox VE tools in 14 skill categories (node 50, virtual machine 46, container 28, storage 14, cluster 52, access control 33, firewall 31, disk 17, Ceph 33, certificate 19, SDN 16, notification 23, pool 5, appliances 7) plus 89 datacenter_manager tools; each tool with its name, description, inputs and read_only and destructive flags; a test that fails if the card drifts from the tool registry or the package version; and how to discover, call and orchestrate it.">
  </picture>
</p>

<a id="troubleshooting"></a>

## 🩺 Troubleshooting

Run `./test-connection.sh` first: it checks TLS, the connection, authentication and permissions. Common errors (401s, certificate errors, missing tools, "property is not defined in schema") are in **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)**.

## 🛠️ Development

`uv sync`, then `uv run pytest` and `uv run ruff check .`. The layout, the dependencies and how the README animations are generated are in **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)**.

## 🗺️ Roadmap

- One server for several clusters without Datacenter Manager, chosen per call (today: [one server per cluster](#clusters), or [through PDM](#pdm))
- Progress notifications while waiting for long tasks

What has shipped is in [CHANGELOG.md](CHANGELOG.md).

## 🙌 Contributing

Issues and pull requests are welcome: new tools, better error handling, performance, docs, tests and bug fixes.

## 📚 Learn more

- [Proxmox VE API](https://pve.proxmox.com/wiki/Proxmox_VE_API) · [API viewer](https://pve.proxmox.com/pve-docs/api-viewer/) · [Admin guide](https://pve.proxmox.com/pve-docs/pve-admin-guide.html)
- [Model Context Protocol](https://modelcontextprotocol.io/) · [MCP servers](https://github.com/modelcontextprotocol/servers) · [uv](https://github.com/astral-sh/uv)

## License

MIT. See [LICENSE](LICENSE).

<!-- org-footer -->
---

<p align="center"><sub>Part of <a href="https://github.com/ry-ops">ry-ops</a> · building the pipes between infrastructure, automation, and observability · built by <a href="https://github.com/ry-ops">ry-ops</a></sub></p>
