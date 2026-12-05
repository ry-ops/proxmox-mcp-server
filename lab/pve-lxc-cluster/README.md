# pvelab: a 3-node Proxmox VE cluster in LXC containers

A throwaway cluster for testing proxmox-mcp-server against real cluster APIs without spare
hardware or nested VMs. Three privileged containers on one Proxmox VE host each run Proxmox VE
and join one corosync cluster. Each node uses about 600 MB of RAM. After the first build,
`pvelab reset` puts the whole cluster back to a clean state in seconds.

> **Status: not run on a real host yet.** It was written and linted without a Proxmox host
> (`tests/safety.sh` checks the ownership guard and config parsing against a fake `pct`). The
> first `pvelab up` is its first live run. Expect to fix a line or two in the provisioning, and
> watch the first run.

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

## How it works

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
| HA rules and resources: create, update, delete, status, arm/disarm | ✅ (API) | Step 4 in ROADMAP.md's live testing. |
| HA failover, fencing, `set_node_maintenance` doing anything | ❌ | **Deliberately.** Fencing needs a watchdog, and the only one a container could reach is the *host's*. If a lab node armed it, the host would reboot when that node stopped. pvelab masks `watchdog-mux` and refuses to run a node that can see `/dev/watchdog`. Use nested VMs for this (ROADMAP-KERNEL.md). |
| VM configs: create, configure, snapshot config, delete | ✅ | |
| Starting VMs | ⚠️ | No `/dev/kvm`. A VM with `kvm: 0` (software emulation), no disk and no NIC should start, so start, stop and migrate *flows* can be tested slowly. Not checked yet. |
| Containers inside the lab | ⚠️ | Create, configure and delete should work on `dir` storage. Starting them needs `LAB_NESTED_GUESTS=1` (AppArmor unconfined, experimental). |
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
- **Next: a Docker backend for CI.** The same golden-image idea works in privileged Docker
  containers with systemd. A GitHub Actions job could then start a 3-node cluster and run the
  live tests in ROADMAP.md on every pull request, with no lab hardware at all. Today the tests
  only mock the API. The fuse and systemd-in-Docker details are the open question. This lab
  answers the Proxmox-side questions first.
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
