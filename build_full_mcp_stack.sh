#!/usr/bin/env bash
set -e

BASE="/opt/mcp-stack"

echo ">>> Creating directory structure at $BASE"
mkdir -p "$BASE"/custom-servers/{proxmox,netbox,grafana,openwrt}
mkdir -p "$BASE"/router
mkdir -p "$BASE"/config/{proxmox,netbox,grafana,openwrt,router}

cd "$BASE"

###############################################
# DOCKER COMPOSE
###############################################
echo ">>> Writing docker-compose.yml"
cat > docker-compose.yml << 'EOF'
version: "3.9"

services:
  mcp-proxmox:
    build: ./custom-servers/proxmox
    container_name: mcp-proxmox
    restart: unless-stopped
    volumes:
      - ./config/proxmox/config.yaml:/app/config.yaml:ro
      - ./custom-servers/proxmox/tools.yaml:/app/tools.yaml:ro
    networks:
      - mcp-net

  mcp-netbox:
    build: ./custom-servers/netbox
    container_name: mcp-netbox
    restart: unless-stopped
    volumes:
      - ./config/netbox/config.yaml:/app/config.yaml:ro
      - ./custom-servers/netbox/tools.yaml:/app/tools.yaml:ro
    networks:
      - mcp-net

  mcp-grafana:
    build: ./custom-servers/grafana
    container_name: mcp-grafana
    restart: unless-stopped
    volumes:
      - ./config/grafana/config.yaml:/app/config.yaml:ro
      - ./custom-servers/grafana/tools.yaml:/app/tools.yaml:ro
    networks:
      - mcp-net

  mcp-openwrt:
    build: ./custom-servers/openwrt
    container_name: mcp-openwrt
    restart: unless-stopped
    volumes:
      - ./config/openwrt/config.yaml:/app/config.yaml:ro
      - ./custom-servers/openwrt/tools.yaml:/app/tools.yaml:ro
    networks:
      - mcp-net

  mcp-router:
    build: ./router
    container_name: mcp-router
    restart: unless-stopped
    volumes:
      - ./config/router/config.yaml:/app/config.yaml:ro
    ports:
      - "8000:8000"
    networks:
      - mcp-net
    depends_on:
      - mcp-proxmox
      - mcp-netbox
      - mcp-grafana
      - mcp-openwrt

  openwebui:
    image: ghcr.io/open-webui/open-webui:latest
    container_name: openwebui
    restart: unless-stopped
    ports:
      - "3000:8080"
    environment:
      - OPENAI_API_BASE=http://mcp-router:8000
      - OPENAI_API_KEY=dummy
    networks:
      - mcp-net
    depends_on:
      - mcp-router

networks:
  mcp-net:
    driver: bridge
EOF

###############################################
# CONFIG FILES
###############################################
echo ">>> Writing config files"

cat > config/proxmox/config.yaml << 'EOF'
proxmox:
  host: "https://192.168.0.222:8006"
  token_id: "nbpxsync@pve!mcp"
  token_secret: "b2682ad9-9b4b-4667-aa72-1f5e6304d5d4"
  verify_ssl: false
EOF

cat > config/netbox/config.yaml << 'EOF'
netbox:
  url: "http://192.168.0.91:8085"
  token: "LwGVhYZNJ56UPuTjSwp3sPKftaeja4ISJkjw9omq"
EOF

cat > config/grafana/config.yaml << 'EOF'
grafana:
  url: "http://grafana.rosebuds.link:3000"
  token: "glsa_WcZtblmB02kQHIr7Uz1acNZ9dCj1ZBML_0fd5f493"
EOF

cat > config/openwrt/config.yaml << 'EOF'
openwrt:
  host: "192.168.0.1"
  username: "root"
  password: "PASSWORD"
EOF

cat > config/router/config.yaml << 'EOF'
router:
  model_endpoints:
    - name: primary
      url: "http://fasto.rosebuds.link:11434"
    - name: node1
      url: "http://r75600x.rosebuds.link:11434"
    - name: node2
      url: "http://troys-pc.rosebuds.link:11434"

  tools:
    - mcp-proxmox
    - mcp-netbox
    - mcp-grafana
    - mcp-openwrt
EOF

###############################################
# TOOL CONTROL FILES
###############################################
echo ">>> Writing tools.yaml files"

cat > custom-servers/proxmox/tools.yaml << 'EOF'
tools:
  list_vms: true
  get_vm_status: true
  start_vm: true
  stop_vm: true
  reboot_vm: true
  delete_vm: false
  list_nodes: true
  node_status: true
  list_storage: true
  list_snapshots: true
  create_snapshot: true
  delete_snapshot: false
EOF

cat > custom-servers/netbox/tools.yaml << 'EOF'
tools:
  list_devices: true
  get_device: true
  create_device: true
  list_sites: true
  list_prefixes: true
  create_prefix: false
  list_ip_addresses: true
  create_ip_address: false
EOF

cat > custom-servers/grafana/tools.yaml << 'EOF'
tools:
  list_dashboards: true
  get_dashboard: true
  search_dashboards: true
  list_folders: true
  list_datasources: true
  query_dashboard: true
  query_panel: true
  create_annotation: true
  create_dashboard: false
  delete_dashboard: false
EOF

cat > custom-servers/openwrt/tools.yaml << 'EOF'
tools:
  uci_get: true
  uci_set: true
  uci_commit: true
  list_firewall_rules: true
  list_dhcp_leases: true
  list_wifi_interfaces: true
  system_info: true
  install_package: false
  remove_package: false
EOF

###############################################
# DOCKERFILES + REQUIREMENTS
###############################################
echo ">>> Writing Dockerfiles"

for svc in proxmox netbox grafana openwrt; do
cat > custom-servers/$svc/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests pyyaml flask
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY tools.yaml .
CMD ["python", "server.py"]
EOF

cat > custom-servers/$svc/requirements.txt << 'EOF'
requests
PyYAML
EOF
done

###############################################
# SERVER IMPLEMENTATIONS
###############################################
echo ">>> Writing server.py for all MCP servers"

###############################################
# PROXMOX SERVER
###############################################
cat > custom-servers/proxmox/server.py << 'EOF'
<PROXMOX SERVER CODE HERE>
EOF

###############################################
# NETBOX SERVER
###############################################
cat > custom-servers/netbox/server.py << 'EOF'
<NETBOX SERVER CODE HERE>
EOF

###############################################
# GRAFANA SERVER
###############################################
cat > custom-servers/grafana/server.py << 'EOF'
<GRAFANA SERVER CODE HERE>
EOF

###############################################
# OPENWRT SERVER
###############################################
cat > custom-servers/openwrt/server.py << 'EOF'
<OPENWRT SERVER CODE HERE>
EOF

###############################################
# ROUTER SERVICE
###############################################
echo ">>> Writing router service"

cat > router/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir flask requests pyyaml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY config.yaml .
CMD ["python", "server.py"]
EOF

cat > router/requirements.txt << 'EOF'
flask
requests
PyYAML
EOF

cat > router/server.py << 'EOF'
<ROUTER SERVER CODE HERE>
EOF

###############################################
# GIT INIT
###############################################
echo ">>> Initializing git repo"
git init >/dev/null 2>&1 || true
git add .
git commit -m "Full MCP stack with router + OpenWebUI" >/dev/null 2>&1 || true

echo ">>> Done!"
echo "Run the stack with:"
echo "  cd /opt/mcp-stack"
echo "  docker compose build"
echo "  docker compose up -d"
