# pvelab: a 3-node Proxmox VE cluster in LXC containers

A throwaway cluster for testing proxmox-mcp-server against real cluster APIs without spare
hardware or nested VMs. Three privileged containers on one Proxmox VE host each run Proxmox VE
and join one corosync cluster. Each node uses about 600 MB of RAM. After the first build,
`pvelab reset` puts the whole cluster back to a clean state in seconds.

Two backends, same cluster:

| | `pvelab` | `pvelab-docker` |
|---|---|---|
| Runs on | a Proxmox VE host (`pct`) | any Linux machine with Docker, and GitHub Actions |
| Nodes are | privileged LXC containers | privileged systemd containers |
| Reset | snapshot rollback, seconds | delete and start again from the image, about 1.5 minutes |
| Status | **not yet run on a real host** | **runs in CI**: Proxmox VE 9.3.1, 3 nodes, smoke test green |

This directory doesn't depend on the server code and nothing in the server depends on it. To
move it to its own repository:
`git subtree split -P lab/pve-lxc-cluster -b pvelab`, then push that branch to a new repository.

## Quick start (on a Proxmox VE 8 or 9 host, as root)

```bash
cp lab.conf.example lab.conf     # set LAB_IP_BASE, LAB_GW, LAB_BRIDGE, LAB_STORAGE
./pvelab up                      # first run builds the golden image (~5–10 min), then ~2 min
./pvelab env > ~/mcplab.env      # point proxmox-mcp-server at the lab
./pvelab status
# ... run your tests ...
./pvelab reset                   # back to the freshly built cluster
./pvelab down                    # or: purge, to delete the golden image too
```

`pvelab env` prints a ready `.env`: node 1's address, an `mcp-admin` token, the node's TLS
fingerprint for `PROXMOX_TLS_FINGERPRINT`, and the audit log on. It also creates an `mcp-audit`
token with PVEAuditor, for testing read-only behavior. Both are commented in the file.

If the MCP server you point at the *host* can also write, add the lab's VMID range (default
9900–9909) to that server's `PROXMOX_PROTECTED_VMIDS`. Otherwise a test run on the host could
delete the lab itself.

## Docker backend and CI

```bash
./pvelab-docker up                       # builds the image the first time (~2 min), then ~1.5 min
./pvelab-docker env > ~/mcplab.env       # node 1 is 10.99.0.11 on a Docker network
uv run --locked python lab/pve-lxc-cluster/smoke.py ~/.local/state/pvelab/mcplab/mcp.env
./pvelab-docker remove 3 && ./pvelab-docker add 3
./pvelab-docker down
```

The node image (`docker/Dockerfile`) is Debian trixie with `pve-manager` and systemd as PID 1.
It has no kernel, masks `watchdog-mux` and `networking`, and runs a boot unit that deletes any
`/dev/watchdog*` a privileged container inherits and gives each node its own SSH host keys.
Things the first CI runs taught us:

- **corosync needs more than Docker's 64 MB `/dev/shm`.** Its IPC rings with pmxcfs fail with
  `No space left on device`, and the cluster never reports quorum. Nodes get 256 MB.
- **Ask the cluster filesystem about quorum, not corosync.** `pvecm status` says "Quorate" a
  few seconds before `/cluster/status` does, and a join in that gap is refused with
  `cluster not ready - no quorum?`. pvelab-docker waits on the API, and retries a join that
  is refused anyway.
- The Proxmox keyring is downloaded from `enterprise.proxmox.com` and checked against a pinned
  sha512 (`PVELAB_KEYRING_SHA512`). The pin is what the first CI build fetched over HTTPS, and
  it was checked against a second source on 2026-12-05: the same file's sha256
  (`136673be…08db6e45`) matches the one on Proxmox's "Install Proxmox VE on Debian 13 Trixie"
  wiki page.

`.github/workflows/lab-cluster.yml` runs all of this on every pull request that touches
`proxmox_mcp/` or the lab, weekly (to catch Proxmox package updates), and by hand with a
choice of `pve-no-subscription` or `pve-test`. It builds the image, starts the cluster, runs
`smoke.py` (through the MCP server over stdio, with the admin token and then the PVEAuditor
token, which must get a 403 on writes), takes node 3 out and back in, runs the smoke test
again, and dumps the node journals if anything fails. A full run takes under 5 minutes.

What the HA checks found about Proxmox VE 9.3.1 itself, and what the server's tools pass through:
a rule for a guest HA doesn't manage is refused (`cannot use unmanaged resource(s)`); a negative
resource-affinity rule may not include a guest that a node-affinity rule gives several
priorities; deleting a rule that doesn't exist reports success; and Proxmox's 400s for invalid
rules arrive wrapped in a 500 (`500 create ha rule failed: 400 Rule ... is invalid`), which the
HA tools now unwrap and report as the 400.

From the migrate, relocate and maintenance checks: a guest in the `ignored` HA state counts as
"not HA managed" and can't be migrated through HA; Proxmox accepts an HA migrate to a node that
isn't in the cluster (`requested-node: mcplab-9`) without an error, so
`migrate_ha_resource` and `relocate_ha_resource` now check the target themselves; and arm/disarm are accepted even with the HA manager in standby.

`smoke.py` is where live tests go: add a check there and every pull request runs it against
a real cluster.

## How it works (LXC backend)

1. **Golden image (once).** A privileged Debian container (`nesting=1,fuse=1`). It uses the
   Debian release that matches the host and gets the host's Proxmox keyring, so no key is
   downloaded on trust. It installs `pve-manager` but no kernel, then is sealed: the cluster
   filesystem database, SSH host keys and machine-id are wiped. Then it becomes a template.
2. **Nodes.** Full clones with their own hostname, static IP and MAC. On first boot, each node
   generates its own keys and certificates.
3. **Cluster.** Node 1 runs `pvecm create`. The other nodes join through
   `POST /cluster/config/join`, the same API call the web UI uses, which doesn't prompt like
   `pvecm add` does. pvelab waits for quorum after each join.
4. **Snapshot.** pvelab stops all nodes and snapshots them as `clean` together, so a rollback
   gives a cluster whose members agree. This needs snapshot-capable storage (lvmthin, ZFS,
   btrfs, RBD). On other storage, `reset` re-clones instead, which is slower but still has no
   downloads.

You can take the cluster apart and put it back together: `pvelab remove 3` follows Proxmox's
documented order (power off, then `pvecm delnode` from a node that stays), and `pvelab add 3`
clones and joins the node again. Both drop the `clean` snapshots, because membership changed.
Run `pvelab snapshot` to take new ones.

## What it can and can't test

Containers share the host's kernel and can't reach KVM or hardware. That limits what the lab
can test:

| Area | In the LXC lab | Notes |
|---|---|---|
| Cluster status, quorum, membership, `/cluster/config/*` (join info, totem, nodes) | ✅ | The main reason for the lab. Real corosync, real pmxcfs. |
| Join and remove nodes through the API | ✅ | `pvelab remove`/`add` reset the membership between runs. |
| Users, groups, tokens, ACLs, realms, pools | ✅ | |
| Storage definitions, `dir` storage, backup jobs, vzdump of containers | ✅ | No block devices, so no LVM, ZFS or Ceph *inside* the lab. |
| Cluster options, notifications, firewall config, SDN config | ✅ | SDN *apply* may need ifupdown2/FRR inside the node. Not checked yet. |
| HA rules and resources: create, update, delete, status, arm/disarm | ✅ (API) | Rules are covered by `smoke.py` in CI. One exception: **negative resource-affinity rules (keep apart) are always refused in the lab.** Proxmox counts "available nodes" from the HA manager, which reports `standby (CRM watchdog standby)` without a watchdog. |
| HA failover, fencing, maintenance mode doing anything | ❌ | **Deliberately.** Fencing needs a watchdog, and the only one a container could reach is the *host's*. If a lab node armed it, the host would reboot when that node stopped. pvelab masks `watchdog-mux` and refuses to run a node that can see `/dev/watchdog`. So the HA manager never runs: HA migrate and relocate are accepted but only queued, and `set_node_maintenance` is refused with `not tracked by HA yet`. `smoke.py` checks exactly that. Use nested VMs for the real thing (ROADMAP-KERNEL.md). |
| VM configs: create, configure, snapshot config, delete | ✅ | |
| Starting VMs | ⚠️ | No `/dev/kvm`. A VM with `kvm: 0` (software emulation), no disk and no NIC should start, so start, stop and migrate *flows* can be tested slowly. Not checked yet. |
| Offline VM migration (`migrate_vm`) | ✅ | A diskless, stopped VM to another node and back, in CI. |
| Containers inside the lab | ✅ / ⚠️ | Create, offline migration between nodes, and delete are covered by `smoke.py` in CI: an Alpine template and a directory root disk (`local:0`). Starting them needs `LAB_NESTED_GUESTS=1` on the LXC backend (experimental); not tried in Docker. |
| Kernel tools (`get_node_kernel`, the 7.3 comparison) | ❌ | Every node reports the **host's** kernel. That is a useful check of the tool, but not a test of 7.3. |
| Ceph, disks/SMART, ZFS pools, subscriptions, apt kernel upgrades | ❌ | Need real or virtual block devices and a bootable node. |

## Feedback on the plan

- **Use two tiers, not one.** This LXC lab is the fast tier, for API and cluster-membership
  tests that you can run often and reset in seconds. The nested-VM node in ROADMAP-KERNEL.md is
  the slow tier, for HA failover, Ceph, kernels and real VM boots. Trying to make LXC cover the
  slow tier is where it gets dangerous (see the watchdog row above).
- **Keeping it out of band is right.** It needs root on a Proxmox host and creates privileged
  containers. That is a different trust level from an MCP server that refuses writes by default.
  It also shouldn't ship in the wheel or the image, and it doesn't. Splitting it into its own
  repository costs one command.
- **Dogfooding later.** Once the server has the cluster-join tools from ROADMAP.md, `pvelab`
  could build the nodes and leave the joins to the MCP server. The lab would then test the
  tools that create it.

## Safety

- Every container pvelab creates gets the tag `pvelab-<LAB_NAME>`. pvelab won't destroy, roll
  back or reuse a VMID without that tag. It stops if a VMID in its range belongs to something
  else.
- Root password and tokens are kept in `/var/lib/pvelab/<name>/` with mode 0700. The lab is
  for testing: the tokens have full rights on the lab cluster, so don't reuse them anywhere.
- The nodes are privileged containers (pmxcfs and corosync need it). Treat a lab node like root
  on the host, and don't run untrusted workloads in it.
