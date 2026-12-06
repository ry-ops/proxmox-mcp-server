# Troubleshooting

Common errors and what fixes them. Start with `./test-connection.sh`, which checks TLS, the connection, authentication and permissions before any client is involved.

<summary><b>Authentication errors</b></summary>

- Double-check the credentials and that the user has the permissions you need.
- For API tokens, make sure the token hasn't expired or been revoked.
- If the token was created with *Privilege Separation* on, give the token its own permissions, or recreate it with that option off.
</details>

<details>
<summary><b>Connection errors</b></summary>

- Check `PROXMOX_HOST` (no scheme, no port) and `PROXMOX_PORT`.
- Check you can reach the host: `curl -k https://YOUR_HOST:8006/api2/json/version`
- "nothing checks the Proxmox VE TLS certificate": set one of the settings the message lists; see [TLS](../README.md#pin).
- If `PROXMOX_VERIFY_SSL=true` or `PROXMOX_CA_BUNDLE` is set, the certificate must be valid for `PROXMOX_HOST`. Proxmox's node certificates name the node's hostname and IP addresses, so use one of those.
</details>

<details>
<summary><b>Permission errors</b></summary>

The user or token needs privileges for each operation. Common ones: `VM.Monitor`, `VM.Audit`, `Datastore.Audit`, `Sys.Audit`, `VM.PowerMgmt`, `VM.Snapshot`.
</details>

<details>
<summary><b>Tools don't show up in Claude</b></summary>

- The path in the config must be **absolute**.
- The config file must be valid JSON.
- Quit Claude Desktop completely and start it again.
- Check Claude Desktop's logs. The server logs its authentication method and connection status to stderr, which shows up there.
</details>

<details>
<summary><b>A tool is missing, or "Unknown or disabled tool"</b></summary>

- `PROXMOX_TOOLSETS` loads only the areas it names. Add the area, or remove the variable to load all of them.
- `PROXMOX_READ_ONLY=true` hides every write tool. Set it to `false` to create, change or delete.
- `PROXMOX_NO_DESTRUCTIVE=true` hides the delete, stop, wipe and rollback tools.
- "guest … is protected" means `PROXMOX_PROTECTED_VMIDS` covers that guest.
</details>

<details>
<summary><b>"property is not defined in schema"</b></summary>

The node's Proxmox VE release doesn't have that option yet, and the error says so. A few options need Proxmox VE 9.3 or later, and their descriptions say so: `sync-time-on-resume` (`start_vm`, `resume_vm`, `rollback_vm_snapshot`), `allow-identity-mismatch` (the restore tools) and `expression` (notification matchers). Leave the option out, or update the node.
- The server logs how many tools it loaded, and from which toolsets, to stderr at startup.
</details>

<details>
<summary><b>HTTP: 401, 421, or the server won't start</b></summary>

- **401 Unauthorized**: the client must send `Authorization: Bearer <token>` with one of the configured tokens.
- **"… is not allowed for NAME (role: read)"**: that client's token has a role that excludes the tool. Use a token with a wider role.
- **421 Misdirected Request**: on `127.0.0.1` the server only accepts local Host headers. Connect to `127.0.0.1` or `localhost`, or bind to another address with a token.
- **"Refusing to serve on 0.0.0.0 without authentication"**: set `MCP_AUTH_TOKEN` or `MCP_AUTH_TOKENS`, or `MCP_HTTP_ALLOW_NO_AUTH=true` if a proxy in front authenticates clients.
</details>

<details>
<summary><b>Check the connection before involving Claude</b></summary>

```bash
./test-connection.sh
```

It checks the connection, the API, authentication, permission to list nodes, and access to cluster resources.
</details>

