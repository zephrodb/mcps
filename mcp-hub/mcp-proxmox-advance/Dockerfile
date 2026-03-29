FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y git curl && rm -rf /var/lib/apt/lists/*

# Clone the published ProxmoxMCP-Plus server (101 stars, official MCP SDK)
# https://github.com/RekklesNA/ProxmoxMCP-Plus
RUN git clone --depth 1 https://github.com/RekklesNA/ProxmoxMCP-Plus.git .

# Install dependencies
RUN pip install --no-cache-dir mcpo uv && \
    uv venv && \
    . .venv/bin/activate && \
    uv pip install -e "."

# Create config directory
RUN mkdir -p /app/proxmox-config

EXPOSE 8811

ENV PROXMOX_MCP_CONFIG="/app/proxmox-config/config.json"
ENV API_HOST="0.0.0.0"
ENV API_PORT="8811"

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8811/health || exit 1

CMD ["/app/.venv/bin/python", "-m", "proxmox_mcp.openapi_proxy", \
     "--host", "0.0.0.0", "--port", "8811", "--", \
     "/bin/bash", "-c", \
     "cd /app && source .venv/bin/activate && python -c 'from proxmox_mcp.server import main; main()'"]
