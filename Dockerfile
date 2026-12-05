# Proxmox MCP Server Dockerfile
# Base images are pinned by digest; Dependabot (docker) keeps them current.

# --- build: install the exact versions in uv.lock into /opt/venv ---
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build

COPY --from=ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af /uv /bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY proxmox_mcp ./proxmox_mcp

# --locked fails the build if uv.lock is out of date with pyproject.toml.
RUN uv sync --locked --no-dev --no-editable

# --- runtime ---
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

LABEL org.opencontainers.image.title="Proxmox MCP Server"
LABEL org.opencontainers.image.description="MCP server for Proxmox VE management"
LABEL org.opencontainers.image.source="https://github.com/ry-ops/proxmox-mcp-server"
LABEL org.opencontainers.image.vendor="ry-ops"

# Pull in Debian security fixes newer than the pinned base. curl isn't needed at runtime, and the
# base image's own pip isn't either (the app runs from /opt/venv), so neither ships.
RUN apt-get update && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall -y pip

RUN groupadd -g 1001 proxmox && \
    useradd -u 1001 -g proxmox -s /bin/sh proxmox

COPY --from=build /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
USER proxmox

ENV MCP_SERVER_TYPE=proxmox

CMD ["proxmox-mcp-server"]
