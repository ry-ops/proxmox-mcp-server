# Agent-to-agent (A2A)

[`agent-card.json`](../agent-card.json) describes the server for other agents: its identity, authentication and every tool, with read-only and destructive flags. A test fails if it drifts from the tool registry or the package version.


<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="a2a-narrow.svg">
    <img src="a2a.svg" width="100%" alt="A slide deck about agent-card.json: the server's identity and capability manifest, with its name, version, protocol, authentication methods (API token or password) and 463 tools; 374 Proxmox VE tools in 14 skill categories (node 50, virtual machine 46, container 28, storage 14, cluster 52, access control 33, firewall 31, disk 17, Ceph 33, certificate 19, SDN 16, notification 23, pool 5, appliances 7) plus 89 datacenter_manager tools; each tool with its name, description, inputs and read_only and destructive flags; a test that fails if the card drifts from the tool registry or the package version; and how to discover, call and orchestrate it.">
  </picture>
</p>

<details>
<summary><b>Discover the agent's skills</b></summary>

```python
import json

with open('agent-card.json') as f:
    agent_card = json.load(f)

print(f"Agent: {agent_card['name']}  Version: {agent_card['version']}")
for skill in agent_card['skills']:
    print(f"\n{skill['category']}:")
    for capability in skill['capabilities']:
        print(f"  - {capability['name']}: {capability['description']}")
```
</details>

<details>
<summary><b>Call its tools over MCP</b></summary>

```python
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

server_params = StdioServerParameters(
    command="uv",
    args=["--directory", "/path/to/proxmox-mcp-server", "run", "proxmox-mcp-server"],
    env={
        "PROXMOX_HOST": "192.168.1.100",
        "PROXMOX_USER": "root@pam",
        "PROXMOX_TOKEN_NAME": "automation",
        "PROXMOX_TOKEN_VALUE": "your-token-value",
    },
)

async with stdio_client(server_params) as (read, write):
    async with ClientSession(read, write) as session:
        await session.initialize()
        tools = await session.list_tools()
        result = await session.call_tool("list_vms", arguments={})
        print(result.content)
```
</details>

<details>
<summary><b>Orchestrate it with other agents</b></summary>

```python
# Snapshot every VM, then hand off to other agents
async def backup_workflow():
    vms = await proxmox_agent.call_tool("list_vms", {})
    for vm in vms['data']:
        await proxmox_agent.call_tool("create_vm_snapshot", {
            "node": vm['node'],
            "vmid": vm['vmid'],
            "snapname": f"backup-{datetime.now():%Y%m%d-%H%M%S}",
        })
    await storage_agent.call_tool("check_capacity", {})
    await notification_agent.call_tool("send_alert", {"message": f"Backup completed: {len(vms['data'])} VMs"})
```
</details>

<a id="troubleshooting"></a>

