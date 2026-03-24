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
