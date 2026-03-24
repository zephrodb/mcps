import yaml
import json
import subprocess
import requests
import re
from flask import Flask, request, jsonify

app = Flask(__name__)

# -----------------------------
# Load router configuration
# -----------------------------
with open("config.yaml", "r") as f:
    cfg = yaml.safe_load(f)["router"]

MODEL_ENDPOINTS = cfg["model_endpoints"]
TOOLS = cfg["tools"]


# -----------------------------
# Model (LLM worker) handling
# -----------------------------
def call_model(prompt: str) -> str:
    worker = MODEL_ENDPOINTS[0]
    url = worker["url"] + "/chat/completions"

    payload = {
        "model": worker.get("model", "lmstudio"),
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    try:
        r = requests.post(url, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]

    except Exception as e:
        return f"[Router Error contacting model worker: {e}]"


# -----------------------------
# MCP server handling
# -----------------------------
def call_mcp_server(server_name: str, method: str, params: dict):
    container = f"mcp-{server_name}"

    cmd = [
        "docker", "exec", "-i", container,
        "python3", "server.py"
    ]

    req = json.dumps({"method": method, "params": params}) + "\n"

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        out, err = proc.communicate(req, timeout=60)

        if err:
            return {"error": err}

        return json.loads(out.strip())

    except Exception as e:
        return {"error": f"MCP server call failed: {e}"}


# -----------------------------
# Argument + router extraction
# -----------------------------
def parse_mcp_call(user_text: str):
    """
    Extract router selection and arguments from natural language.

    Router roles:
      - openwrtadv  = internet router (router 1, main, internet)
      - openwrtadv2 = wifi router (router 2, wifi, access point)
    """

    text = user_text.lower()

    # Router aliases
    router_map = {
        "router 1": "openwrtadv",
        "router one": "openwrtadv",
        "main router": "openwrtadv",
        "internet router": "openwrtadv",
        "wan router": "openwrtadv",

        "router 2": "openwrtadv2",
        "router two": "openwrtadv2",
        "wifi router": "openwrtadv2",
        "wireless router": "openwrtadv2",
        "ap router": "openwrtadv2",
    }

    router = "openwrtadv"  # default to internet router
    for phrase, name in router_map.items():
        if phrase in text:
            router = name
            break

    # Also support "on router X"
    num_map = {
        "1": "openwrtadv",
        "one": "openwrtadv",
        "2": "openwrtadv2",
        "two": "openwrtadv2",
    }
    m = re.search(r"router\s+(one|two|1|2)", text)
    if m:
        router = num_map[m.group(1)]

    # Interface detection
    interfaces = ["lan", "wan", "wlan", "wlan0", "wlan1"]
    interface = None
    for iface in interfaces:
        if re.search(rf"\b{iface}\b", text):
            interface = iface
            break

    # Package detection
    pkg_match = re.search(r"install\s+([a-z0-9\-]+)", text)
    package = pkg_match.group(1) if pkg_match else None

    # Intent → method mapping
    if "restart" in text and interface:
        return router, "restart_interface", {"name": interface}

    if "install" in text and package:
        return router, "install_package", {"name": package}

    if "wifi" in text and ("status" in text or "list" in text or "show" in text):
        return router, "list_wifi", {}

    if "system" in text and "info" in text:
        return router, "get_system_info", {}

    if "uptime" in text:
        return router, "get_uptime", {}

    if "load" in text:
        return router, "get_load", {}

    if "interfaces" in text or "network interfaces" in text:
        return router, "list_interfaces", {}

    # Fallback: no structured match
    return None, None, None


# -----------------------------
# REQUIRED BY OPENWEBUI
# -----------------------------
@app.get("/v1/models")
def models():
    return jsonify({
        "object": "list",
        "data": [
            {"id": "mcp-router", "object": "model"}
        ]
    })


# -----------------------------
# MAIN CHAT COMPLETION ENDPOINT
# -----------------------------
@app.post("/v1/chat/completions")
def chat():
    data = request.json
    messages = data.get("messages", [])
    last = messages[-1]["content"]

    # Build system prompt describing MCP tools
    system_prompt = (
        "You are connected to several MCP servers. "
        "You can call them using the format mcp.<server>.<method>. "
        "Server roles:\n"
        "- proxmoxadv: Proxmox virtualization cluster.\n"
        "- openwrtadv: Internet router (main WAN router).\n"
        "- openwrtadv2: WiFi router (wireless/AP router).\n"
        "Here are the available tools:\n"
    )

    for server, methods in TOOLS.items():
        system_prompt += f"- {server}:\n"
        for m in methods:
            system_prompt += f"    • {m}\n"

    full_prompt = system_prompt + "\nUser: " + last

    # ----------------------------------------
    # SMART TOOL CALL DETECTION (natural language)
    # ----------------------------------------
    router_name, method, params = parse_mcp_call(last)

    if router_name and method:
        result = call_mcp_server(router_name, method, params)
        return jsonify({
            "id": "mcp-call",
            "object": "chat.completion",
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": json.dumps(result)
                }
            }]
        })

    # ----------------------------------------
    # LEGACY DIRECT TOOL CALL (mcp.server.method)
    # ----------------------------------------
    if last.startswith("mcp."):
        try:
            _, server, method = last.split(".", 2)
        except ValueError:
            return jsonify({
                "error": "Invalid MCP tool call format. Use mcp.<server>.<method>"
            })

        params = {}
        result = call_mcp_server(server, method, params)

        return jsonify({
            "id": "mcp-call",
            "object": "chat.completion",
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": json.dumps(result)
                }
            }]
        })

    # ----------------------------------------
    # NORMAL LLM CALL
    # ----------------------------------------
    response = call_model(full_prompt)

    return jsonify({
        "id": "chatcmpl",
        "object": "chat.completion",
        "choices": [{
            "message": {
                "role": "assistant",
                "content": response
            }
        }]
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
