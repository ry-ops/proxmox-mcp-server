# Security policy

This server can create, change and delete virtual machines, containers, storage and cluster
settings. We treat security reports as the highest priority.

## Supported versions

Fixes go into the latest release. The `:latest` container image is rebuilt every week so Debian
security updates reach it without a code change.

| Version | Supported |
| ------- | --------- |
| 2.18.x (latest) | Yes |
| Older | No: upgrade to the latest release |

## Reporting a vulnerability

**Please do not open a public issue.** Report it privately through
[GitHub private vulnerability reporting](https://github.com/ry-ops/proxmox-mcp-server/security/advisories/new).

Include what you can:

- the version or image digest, and how you run it (stdio, HTTP, Docker)
- the steps or the MCP tool call that shows the problem
- what an attacker gains: for example a tool that ignores `PROXMOX_READ_ONLY`, a role that reaches
  a tool it should not, a token or secret in logs or tool output, or a guard that a crafted argument
  gets around

What to expect:

- an acknowledgement within 3 days
- an assessment and a plan within 7 days
- a fix, a GitHub security advisory and a CVE where one applies, with credit to you unless you ask
  otherwise

## In scope

- The safety controls: `PROXMOX_READ_ONLY`, `PROXMOX_NO_DESTRUCTIVE`, protected guests,
  `PROXMOX_DENY_TOOLS`, `dry_run`, HTTP roles and token checks
- Leaks of Proxmox credentials, API tokens or HTTP bearer tokens
- TLS checks, including certificate pinning (`PROXMOX_TLS_FINGERPRINT`, `PDM_TLS_FINGERPRINT`)
- The container image and the release pipeline

Bugs in Proxmox VE or Proxmox Datacenter Manager themselves belong with
[Proxmox](https://www.proxmox.com/en/security).

## Verify what you run

Every image pushed to `ghcr.io/ry-ops/proxmox-mcp-server` from `main` or a release tag is signed
with Sigstore (keyless) and carries a GitHub build-provenance attestation and an SBOM.

```sh
# Signature: made by this repository's workflow
cosign verify ghcr.io/ry-ops/proxmox-mcp-server:latest \
  --certificate-identity-regexp '^https://github.com/ry-ops/proxmox-mcp-server/\.github/workflows/docker-build\.yaml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com

# Provenance: built from this repository by GitHub Actions
gh attestation verify oci://ghcr.io/ry-ops/proxmox-mcp-server:latest --repo ry-ops/proxmox-mcp-server
```
