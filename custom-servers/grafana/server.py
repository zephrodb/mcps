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
