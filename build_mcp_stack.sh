#!/usr/bin/env bash
set -e

BASE="/opt/mcp-stack"

echo ">>> Creating directory structure at $BASE"
mkdir -p "$BASE"/custom-servers/{proxmox,netbox,grafana,openwrt}
mkdir -p "$BASE"/config/{proxmox,netbox,grafana,openwrt}
mkdir -p "$BASE"

cd "$BASE"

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

networks:
  mcp-net:
    driver: bridge
EOF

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

echo ">>> Writing Dockerfiles and requirements"

cat > custom-servers/proxmox/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests pyyaml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY tools.yaml .
CMD ["python", "server.py"]
EOF

cat > custom-servers/proxmox/requirements.txt << 'EOF'
requests
PyYAML
EOF

cat > custom-servers/netbox/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests pyyaml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY tools.yaml .
CMD ["python", "server.py"]
EOF

cat > custom-servers/netbox/requirements.txt << 'EOF'
requests
PyYAML
EOF

cat > custom-servers/grafana/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests pyyaml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY tools.yaml .
CMD ["python", "server.py"]
EOF

cat > custom-servers/grafana/requirements.txt << 'EOF'
requests
PyYAML
EOF

cat > custom-servers/openwrt/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests pyyaml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY tools.yaml .
CMD ["python", "server.py"]
EOF

cat > custom-servers/openwrt/requirements.txt << 'EOF'
requests
PyYAML
EOF

echo ">>> Writing server.py files"

cat > custom-servers/proxmox/server.py << 'EOF'
import sys, json, yaml, requests
from typing import Any, Dict

def load_config():
  with open("config.yaml","r") as f:
    cfg = yaml.safe_load(f)
  with open("tools.yaml","r") as f:
    tools_cfg = yaml.safe_load(f)
  return cfg["proxmox"], tools_cfg.get("tools",{})

config, tools_enabled = load_config()
BASE_URL = config["host"].rstrip("/")
TOKEN_ID = config["token_id"]
TOKEN_SECRET = config["token_secret"]
VERIFY_SSL = config.get("verify_ssl", True)
HEADERS = {"Authorization": f"PVEAPIToken={TOKEN_ID}={TOKEN_SECRET}"}

def tool_enabled(name:str)->bool:
  return tools_enabled.get(name, False)

def api_get(path:str)->Any:
  url = f"{BASE_URL}/api2/json{path}"
  r = requests.get(url, headers=HEADERS, verify=VERIFY_SSL, timeout=10)
  r.raise_for_status()
  return r.json()["data"]

def api_post(path:str, data:Dict[str,Any])->Any:
  url = f"{BASE_URL}/api2/json{path}"
  r = requests.post(url, headers=HEADERS, data=data, verify=VERIFY_SSL, timeout=10)
  r.raise_for_status()
  return r.json().get("data")

def list_vms(params):
  if not tool_enabled("list_vms"): return {"error":"tool disabled"}
  nodes = api_get("/nodes")
  vms = []
  for node in nodes:
    qemu = api_get(f"/nodes/{node['node']}/qemu")
    for vm in qemu:
      vm["node"] = node["node"]
      vms.append(vm)
  return {"vms": vms}

def get_vm_status(params):
  if not tool_enabled("get_vm_status"): return {"error":"tool disabled"}
  node = params["node"]; vmid = params["vmid"]
  status = api_get(f"/nodes/{node}/qemu/{vmid}/status/current")
  return {"status": status}

def start_vm(params):
  if not tool_enabled("start_vm"): return {"error":"tool disabled"}
  node = params["node"]; vmid = params["vmid"]
  api_post(f"/nodes/{node}/qemu/{vmid}/status/start", {})
  return {"result":"started"}

def stop_vm(params):
  if not tool_enabled("stop_vm"): return {"error":"tool disabled"}
  node = params["node"]; vmid = params["vmid"]
  api_post(f"/nodes/{node}/qemu/{vmid}/status/stop", {})
  return {"result":"stopped"}

def reboot_vm(params):
  if not tool_enabled("reboot_vm"): return {"error":"tool disabled"}
  node = params["node"]; vmid = params["vmid"]
  api_post(f"/nodes/{node}/qemu/{vmid}/status/reboot", {})
  return {"result":"rebooted"}

def list_nodes(params):
  if not tool_enabled("list_nodes"): return {"error":"tool disabled"}
  return {"nodes": api_get("/nodes")}

def node_status(params):
  if not tool_enabled("node_status"): return {"error":"tool disabled"}
  node = params["node"]
  return {"status": api_get(f"/nodes/{node}/status")}

def list_storage(params):
  if not tool_enabled("list_storage"): return {"error":"tool disabled"}
  node = params["node"]
  return {"storage": api_get(f"/nodes/{node}/storage")}

def list_snapshots(params):
  if not tool_enabled("list_snapshots"): return {"error":"tool disabled"}
  node = params["node"]; vmid = params["vmid"]
  return {"snapshots": api_get(f"/nodes/{node}/qemu/{vmid}/snapshot")}

def create_snapshot(params):
  if not tool_enabled("create_snapshot"): return {"error":"tool disabled"}
  node = params["node"]; vmid = params["vmid"]; name = params["name"]
  api_post(f"/nodes/{node}/qemu/{vmid}/snapshot", {"snapname": name})
  return {"result":"snapshot_created"}

TOOLS = {
  "list_vms": list_vms,
  "get_vm_status": get_vm_status,
  "start_vm": start_vm,
  "stop_vm": stop_vm,
  "reboot_vm": reboot_vm,
  "list_nodes": list_nodes,
  "node_status": node_status,
  "list_storage": list_storage,
  "list_snapshots": list_snapshots,
  "create_snapshot": create_snapshot,
}

def handle_request(req:Dict[str,Any])->Dict[str,Any]:
  method = req.get("method"); params = req.get("params",{})
  if method not in TOOLS: return {"error":f"unknown method {method}"}
  try: return TOOLS[method](params)
  except Exception as e: return {"error":str(e)}

def main():
  for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
      req = json.loads(line)
      resp = handle_request(req)
    except Exception as e:
      resp = {"error":str(e)}
    sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()

if __name__=="__main__":
  main()
EOF

cat > custom-servers/netbox/server.py << 'EOF'
import sys, json, yaml, requests
from typing import Any, Dict

def load_config():
  with open("config.yaml","r") as f:
    cfg = yaml.safe_load(f)
  with open("tools.yaml","r") as f:
    tools_cfg = yaml.safe_load(f)
  return cfg["netbox"], tools_cfg.get("tools",{})

config, tools_enabled = load_config()
BASE_URL = config["url"].rstrip("/")
TOKEN = config["token"]
HEADERS = {
  "Authorization": f"Token {TOKEN}",
  "Content-Type": "application/json",
  "Accept": "application/json",
}

def tool_enabled(name:str)->bool:
  return tools_enabled.get(name, False)

def api_get(path:str, params:Dict[str,Any]=None)->Any:
  url = f"{BASE_URL}/api{path}"
  r = requests.get(url, headers=HEADERS, params=params, timeout=10)
  r.raise_for_status()
  return r.json()

def api_post(path:str, data:Dict[str,Any])->Any:
  url = f"{BASE_URL}/api{path}"
  r = requests.post(url, headers=HEADERS, json=data, timeout=10)
  r.raise_for_status()
  return r.json()

def list_devices(params):
  if not tool_enabled("list_devices"): return {"error":"tool disabled"}
  data = api_get("/dcim/devices/")
  return {"devices": data.get("results", data)}

def get_device(params):
  if not tool_enabled("get_device"): return {"error":"tool disabled"}
  device_id = params.get("id"); name = params.get("name")
  if device_id:
    data = api_get(f"/dcim/devices/{device_id}/")
    return {"device": data}
  if name:
    data = api_get("/dcim/devices/", params={"name": name})
    return {"devices": data.get("results", data)}
  return {"error":"id or name required"}

def create_device(params):
  if not tool_enabled("create_device"): return {"error":"tool disabled"}
  payload = {
    "name": params["name"],
    "device_type": params["device_type"],
    "device_role": params["device_role"],
    "site": params["site"],
  }
  data = api_post("/dcim/devices/", payload)
  return {"device": data}

def list_sites(params):
  if not tool_enabled("list_sites"): return {"error":"tool disabled"}
  data = api_get("/dcim/sites/")
  return {"sites": data.get("results", data)}

def list_prefixes(params):
  if not tool_enabled("list_prefixes"): return {"error":"tool disabled"}
  data = api_get("/ipam/prefixes/")
  return {"prefixes": data.get("results", data)}

def list_ip_addresses(params):
  if not tool_enabled("list_ip_addresses"): return {"error":"tool disabled"}
  data = api_get("/ipam/ip-addresses/")
  return {"ip_addresses": data.get("results", data)}

TOOLS = {
  "list_devices": list_devices,
  "get_device": get_device,
  "create_device": create_device,
  "list_sites": list_sites,
  "list_prefixes": list_prefixes,
  "list_ip_addresses": list_ip_addresses,
}

def handle_request(req:Dict[str,Any])->Dict[str,Any]:
  method = req.get("method"); params = req.get("params",{})
  if method not in TOOLS: return {"error":f"unknown method {method}"}
  try: return TOOLS[method](params)
  except Exception as e: return {"error":str(e)}

def main():
  for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
      req = json.loads(line)
      resp = handle_request(req)
    except Exception as e:
      resp = {"error":str(e)}
    sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()

if __name__=="__main__":
  main()
EOF

cat > custom-servers/grafana/server.py << 'EOF'
import sys, json, yaml, requests
from typing import Any, Dict

def load_config():
  with open("config.yaml","r") as f:
    cfg = yaml.safe_load(f)
  with open("tools.yaml","r") as f:
    tools_cfg = yaml.safe_load(f)
  return cfg["grafana"], tools_cfg.get("tools",{})

config, tools_enabled = load_config()
BASE_URL = config["url"].rstrip("/")
TOKEN = config["token"]
HEADERS = {
  "Authorization": f"Bearer {TOKEN}",
  "Content-Type": "application/json",
  "Accept": "application/json",
}

def tool_enabled(name:str)->bool:
  return tools_enabled.get(name, False)

def api_get(path:str, params:Dict[str,Any]=None)->Any:
  url = f"{BASE_URL}{path}"
  r = requests.get(url, headers=HEADERS, params=params, timeout=10)
  r.raise_for_status()
  return r.json()

def api_post(path:str, data:Dict[str,Any])->Any:
  url = f"{BASE_URL}{path}"
  r = requests.post(url, headers=HEADERS, json=data, timeout=10)
  r.raise_for_status()
  return r.json()

def list_dashboards(params):
  if not tool_enabled("list_dashboards"): return {"error":"tool disabled"}
  data = api_get("/api/search", params={"type":"dash-db"})
  return {"dashboards": data}

def get_dashboard(params):
  if not tool_enabled("get_dashboard"): return {"error":"tool disabled"}
  uid = params["uid"]
  data = api_get(f"/api/dashboards/uid/{uid}")
  return {"dashboard": data}

def search_dashboards(params):
  if not tool_enabled("search_dashboards"): return {"error":"tool disabled"}
  query = params.get("query","")
  data = api_get("/api/search", params={"query": query})
  return {"results": data}

def list_folders(params):
  if not tool_enabled("list_folders"): return {"error":"tool disabled"}
  data = api_get("/api/folders")
  return {"folders": data}

def list_datasources(params):
  if not tool_enabled("list_datasources"): return {"error":"tool disabled"}
  data = api_get("/api/datasources")
  return {"datasources": data}

def create_annotation(params):
  if not tool_enabled("create_annotation"): return {"error":"tool disabled"}
  payload = {
    "time": params["time"],
    "tags": params.get("tags", []),
    "text": params.get("text", ""),
  }
  data = api_post("/api/annotations", payload)
  return {"annotation": data}

TOOLS = {
  "list_dashboards": list_dashboards,
  "get_dashboard": get_dashboard,
  "search_dashboards": search_dashboards,
  "list_folders": list_folders,
  "list_datasources": list_datasources,
  "create_annotation": create_annotation,
}

def handle_request(req:Dict[str,Any])->Dict[str,Any]:
  method = req.get("method"); params = req.get("params",{})
  if method not in TOOLS: return {"error":f"unknown method {method}"}
  try: return TOOLS[method](params)
  except Exception as e: return {"error":str(e)}

def main():
  for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
      req = json.loads(line)
      resp = handle_request(req)
    except Exception as e:
      resp = {"error":str(e)}
    sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()

if __name__=="__main__":
  main()
EOF

cat > custom-servers/openwrt/server.py << 'EOF'
import sys, json, yaml, requests
from typing import Any, Dict

def load_config():
  with open("config.yaml","r") as f:
    cfg = yaml.safe_load(f)
  with open("tools.yaml","r") as f:
    tools_cfg = yaml.safe_load(f)
  return cfg["openwrt"], tools_cfg.get("tools",{})

config, tools_enabled = load_config()
HOST = config["host"]
USERNAME = config["username"]
PASSWORD = config["password"]
BASE_URL = f"http://{HOST}"

def tool_enabled(name:str)->bool:
  return tools_enabled.get(name, False)

def rpc_call(payload:Dict[str,Any])->Any:
  url = f"{BASE_URL}/ubus"
  r = requests.post(url, json=payload, auth=(USERNAME, PASSWORD), timeout=10)
  r.raise_for_status()
  return r.json()

def uci_get(params):
  if not tool_enabled("uci_get"): return {"error":"tool disabled"}
  payload = {
    "jsonrpc":"2.0","id":1,"method":"uci.get",
    "params":{"config":params["config"],"section":params.get("section"),"option":params.get("option")}
  }
  return {"result": rpc_call(payload)}

def uci_set(params):
  if not tool_enabled("uci_set"): return {"error":"tool disabled"}
  payload = {
    "jsonrpc":"2.0","id":1,"method":"uci.set",
    "params":{"config":params["config"],"section":params["section"],"values":{params["option"]:params["value"]}}
  }
  return {"result": rpc_call(payload)}

def uci_commit(params):
  if not tool_enabled("uci_commit"): return {"error":"tool disabled"}
  payload = {
    "jsonrpc":"2.0","id":1,"method":"uci.commit",
    "params":{"config":params["config"]}
  }
  return {"result": rpc_call(payload)}

TOOLS = {
  "uci_get": uci_get,
  "uci_set": uci_set,
  "uci_commit": uci_commit,
}

def handle_request(req:Dict[str,Any])->Dict[str,Any]:
  method = req.get("method"); params = req.get("params",{})
  if method not in TOOLS: return {"error":f"unknown method {method}"}
  try: return TOOLS[method](params)
  except Exception as e: return {"error":str(e)}

def main():
  for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
      req = json.loads(line)
      resp = handle_request(req)
    except Exception as e:
      resp = {"error":str(e)}
    sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()

if __name__=="__main__":
  main()
EOF

echo ">>> Writing .gitignore"
cat > .gitignore << 'EOF'
__pycache__/
*.pyc
.env
EOF

echo ">>> Initializing git repo"
git init >/dev/null 2>&1 || true
git add .
git commit -m "Initial MCP custom servers stack" >/dev/null 2>&1 || true

echo ">>> Done."
echo "Build and run with:"
echo "  cd /opt/mcp-stack"
echo "  docker compose build"
echo "  docker compose up -d"
