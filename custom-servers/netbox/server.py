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
