# Proxmox Datacenter Manager

One connection to every Proxmox VE cluster and Backup Server that Datacenter Manager manages.


If you run [Proxmox Datacenter Manager](https://pdm.proxmox.com/) (PDM), point the server at it and the `pdm` toolset loads: 89 tools that reach every Proxmox VE cluster and Proxmox Backup Server PDM manages, through one connection. It can run alongside a direct Proxmox VE connection, or on its own.

- **Across everything:** resources, top consumers, tasks, pending updates and subscriptions for all remotes at once.
- **Per remote:** nodes, guests, configs, snapshots, storage, firewall, tasks and metrics on Proxmox VE remotes; datastores, namespaces, snapshots and tasks on Backup Server remotes; SDN and Ceph.
- **Actions:** start, stop, shut down and resume guests; create, delete, roll back and describe snapshots; migrate within a cluster or **to another cluster** (`pdm_pve_remote_migrate_guest`); stop tasks; refresh updates, task caches and metrics. Actions take `wait`.

Tools that cover both VMs and containers take `type` (`qemu` or `lxc`). Every input is checked against PDM's own schema before a request is sent.

```json
"env": {
  "PDM_HOST": "10.0.0.20",
  "PDM_TOKEN_ID": "root@pam!proxmox-mcp",
  "PDM_TOKEN_SECRET": "…",
  "PDM_CA_BUNDLE": "/path/to/pdm-api.pem",
  "PDM_TLS_NAME": "pdm",
  "PDM_PROTECTED_GUESTS": "pve01:104,pve01:105"
}
```

Create the token in PDM under **Configuration → Access Control → API Tokens**, then give it roles under **Permissions**. PDM tokens start with no permissions, and never get more than their user:

| Path | Role | Covers |
|---|---|---|
| `/resource` | **Auditor** for read-only, **Administrator** for actions | Every remote: reads need `Resource.Audit`; actions need `Resource.Manage` (power, snapshots, stopping tasks), `Resource.Modify` (refreshing package lists) and `Resource.Migrate` |
| `/system` | **Auditor** | `pdm_node_status` (the PDM host's own usage) |

Seven tools reach endpoints PDM 1.1 allows only for `root@pam` logged in with a password, so with an API token they return 403 whatever its roles: `pdm_pve_list_remotes` and `pdm_pbs_list_remotes` (use `pdm_list_remotes` instead), `pdm_metric_collection_status`, `pdm_collect_metrics`, `pdm_get_remote_rrddata`, and the two EVPN lookups. Their descriptions say so, and when PDM refuses one, the error explains the elevated permissions it needs and what to use instead.

PDM can also protect a guest itself: a **NoAccess** entry for the token on `/resource/<remote>/guest/<vmid>` (for example `/resource/pve01/guest/104`) makes PDM refuse every call about that guest, whatever this server does. For `PDM_CA_BUNDLE`, copy `/etc/proxmox-datacenter-manager/auth/api.pem` from the PDM host. Its self-signed certificate names `pdm` and `localhost`, not the host's IP, so when `PDM_HOST` is an IP also set `PDM_TLS_NAME=pdm`: the certificate is checked against that name while the server connects to the IP.

**Protected guests.** VMIDs are only unique within a cluster, so PDM tools use `PDM_PROTECTED_GUESTS`, with the remote in each entry: `pve01:104`, or `*:9000-9010` for every remote. A migration is refused when its source or its target is protected. `PROXMOX_PROTECTED_VMIDS` doesn't apply to PDM tools. `PROXMOX_READ_ONLY`, `PROXMOX_NO_DESTRUCTIVE`, HTTP roles and the audit log apply as usual.

The tools are generated from PDM's published API schema; [ROADMAP.md](../ROADMAP.md) maps all 327 PDM endpoints and what's planned next.

