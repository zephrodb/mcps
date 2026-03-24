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
