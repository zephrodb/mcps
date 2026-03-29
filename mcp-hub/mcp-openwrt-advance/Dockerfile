FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    git openssh-client \
    && rm -rf /var/lib/apt/lists/*

# Clone the published OpenWRT MCP server (proper MCP SDK, 19+ tools, SSH-based)
# https://github.com/yarninisrael/OpenWRT-MCP
RUN git clone --depth 1 https://github.com/yarninisrael/OpenWRT-MCP.git .

# Install MCP server + mcpo (MCP-to-OpenAPI proxy)
RUN pip install --no-cache-dir mcpo mcp asyncssh pydantic pydantic-settings python-dotenv && \
    pip install --no-cache-dir -e .

# SSH setup
RUN mkdir -p /root/.ssh && chmod 700 /root/.ssh

EXPOSE 8812

ENV OPENWRT_HOST=192.168.0.1
ENV OPENWRT_PORT=22
ENV OPENWRT_USER=root
ENV ENABLE_COMMAND_VALIDATION=false
ENV ENABLE_AUDIT_LOGGING=true

ENTRYPOINT ["mcpo", "--port", "8812", "--host", "0.0.0.0", "--"]
CMD ["python", "-m", "openwrt_ssh_mcp.server"]
