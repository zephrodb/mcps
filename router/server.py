import yaml
import json
import subprocess
import requests
import re
from flask import Flask, request, jsonify

app = Flask(__name__)

# ---------------------------------------------------------
# Load router config
# ---------------------------------------------------------
with open("config.yaml", "r") as f:
    cfg = yaml.safe_load(f)["router"]

MODEL_ENDPOINTS = cfg["model_endpoints"]
TOOLS = cfg["tools"]

MCP_TIMEOUT = 120
LLM_TIMEOUT = 120


# ---------------------------------------------------------
# LLM Worker Call
# ---------------------------------------------------------
def call_model(prompt: str) -> str:
    worker = MODEL_ENDPOINTS[0]
    url = worker["url"] + "/chat/completions"

    payload = {
        "model": worker.get("model", "llama3.1"),
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    try:
        r = requests.post(url, json=payload, timeout=LLM_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"[Router Error contacting model worker: {e}]"


# ---------------------------------------------------------
# MCP Server Call Logic
# ---------------------------------------------------------
def call_mcp_server(server_name: str, method: str, params: dict):
    """
    Executes MCP servers:
    - SmartSearch MCP (HTTP)
    - Grafana MCP (HTTP)
    - UniFi MCP (binary)
    - Python MCP servers (Proxmox, OpenWrt, OpenWrt2)
    """

    # -----------------------------
    # SmartSearch MCP (HTTP)
    # -----------------------------
    if server_name == "smartsearch":
        try:
            r = requests.post(
                "http://mcp-smartsearch:9000/mcp",
                json={"method": method, "params": params},
                timeout=MCP_TIMEOUT
            )
            r.raise_for_status()
            return r.json()
        except Exception as e:
            return {"error": f"SmartSearch MCP HTTP call failed: {e}"}

    # -----------------------------
    # Grafana MCP (HTTP)
    # -----------------------------
    if server_name == "grafana":
        try:
            r = requests.post(
                "http://192.168.0.66:8000/mcp",
                json={"method": method, "params": params},
                timeout=MCP_TIMEOUT
            )
            r.raise_for_status()
            return r.json()
        except Exception as e:
            return {"error": f"Grafana MCP HTTP call failed: {e}"}

    # -----------------------------
    # UniFi MCP (binary)
    # -----------------------------
    BINARY_MAP = {
        "unifi": "/app/.venv/bin/unifi-network-mcp",
    }

    if server_name in BINARY_MAP:
        cmd = [
            "docker", "exec", "-i", f"mcp-{server_name}",
            BINARY_MAP[server_name]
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
            out, err = proc.communicate(req, timeout=MCP_TIMEOUT)

            if err:
                return {"error": err}

            return json.loads(out.strip())
        except Exception as e:
            return {"error": f"{server_name} MCP call failed: {e}"}

    # -----------------------------
    # Python MCP servers (Proxmox, OpenWrt, OpenWrt2)
    # -----------------------------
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
        out, err = proc.communicate(req, timeout=MCP_TIMEOUT)

        if err:
            return {"error": err}

        return json.loads(out.strip())
    except Exception as e:
        return {"error": f"MCP server call failed: {e}"}


# ---------------------------------------------------------
# Natural Language Routing
# ---------------------------------------------------------
def parse_mcp_call(user_text: str):
    text = user_text.lower()

    # -----------------------------
    # SmartSearch NLP
    # -----------------------------
    if any(w in text for w in [
        "search the internet",
        "research",
        "look up",
        "find information about",
        "diagnose",
        "compare"
    ]):
        m = re.search(
            r"(search the internet for|research|look up|find information about|diagnose|compare)\s+(.*)",
            text
        )
        if m:
            query = m.group(2).strip()
            return "smartsearch", "smart_search", {"query": query}

    # -----------------------------
    # UniFi NLP
    # -----------------------------
    if any(w in text for w in ["unifi", "ap", "switch", "poe"]):
        m = re.search(r"port\s+(\d+)", text)
        if m:
            port = int(m.group(1))
            if "off" in text:
                return "unifi", "poe_off", {"port": port}
            if "on" in text:
                return "unifi", "poe_on", {"port": port}
            if "toggle" in text:
                return "unifi", "poe_toggle", {"port": port}

        if "devices" in text:
            return "unifi", "list_devices", {}
        if "clients" in text:
            return "unifi", "list_clients", {}
        if "aps" in text:
            return "unifi", "list_aps", {}
        if "networks" in text:
            return "unifi", "list_networks", {}

    # -----------------------------
    # Grafana NLP
    # -----------------------------
    if any(w in text for w in ["grafana", "dashboard", "panel", "metric"]):
        if "list" in text and "dashboards" in text:
            return "grafana", "list_dashboards", {}

        if "search" in text:
            m = re.search(r"search\s+(.+)", text)
            if m:
                return "grafana", "search", {"query": m.group(1)}

        m = re.search(r"dashboard\s+([a-zA-Z0-9\-_]+)", text)
        if m:
            return "grafana", "get_dashboard", {"uid": m.group(1)}

        m = re.search(r"(query|metric)\s+([a-zA-Z0-9_:\-]+)", text)
        if m:
            return "grafana", "query", {"expr": m.group(2)}

        if "annotations" in text:
            return "grafana", "annotations", {}

    # -----------------------------
    # OpenWrt NLP
    # -----------------------------
    router_map = {
        "router 1": "openwrtadv",
        "router one": "openwrtadv",
        "router 2": "openwrtadv2",
        "router two": "openwrtadv2",
    }

    router = "openwrtadv"
    for phrase, name in router_map.items():
        if phrase in text:
            router = name

    interfaces = ["lan", "wan", "wlan", "wlan0", "wlan1"]
    interface = next((i for i in interfaces if i in text), None)

    pkg_match = re.search(r"install\s+([a-z0-9\-]+)", text)
    package = pkg_match.group(1) if pkg_match else None

    if "restart" in text and interface:
        return router, "restart_interface", {"name": interface}
    if "install" in text and package:
        return router, "install_package", {"name": package}
    if "wifi" in text and "status" in text:
        return router, "list_wifi", {}
    if "system info" in text:
        return router, "get_system_info", {}
    if "uptime" in text:
        return router, "get_uptime", {}
    if "load" in text:
        return router, "get_load", {}
    if "interfaces" in text:
        return router, "list_interfaces", {}

    # -----------------------------
    # No NLP match
    # -----------------------------
    return None, None, None


# ---------------------------------------------------------
# OpenAI-Compatible Endpoints
# ---------------------------------------------------------
@app.get("/v1/models")
def models():
    return jsonify({
        "object": "list",
        "data": [
            {"id": "mcp-router", "object": "model"}
        ]
    })


@app.post("/v1/chat/completions")
def chat():
    data = request.json
    messages = data.get("messages", [])
    last = messages[-1]["content"]

    # Build system prompt
    system_prompt = (
        "You are connected to several MCP servers. "
        "You can call them using mcp.<server>.<method>. "
        "Servers: proxmoxadv, openwrtadv, openwrtadv2, unifi, grafana, smartsearch.\n"
        "Available tools:\n"
    )

    for server, methods in TOOLS.items():
        system_prompt += f"- {server}:\n"
        for m in methods:
            system_prompt += f"    • {m}\n"

    full_prompt = system_prompt + "\nUser: " + last

    # NLP routing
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

    # Direct MCP call: mcp.<server>.<method>
    if last.startswith("mcp."):
        try:
            _, server, method = last.split(".", 2)
        except ValueError:
            return jsonify({"error": "Invalid MCP tool call format."})

        result = call_mcp_server(server, method, {})
        return jsonify({
            "id": "mcp-call",
            "object": "chat.completion",
            "choices": [{
                "message": {"role": "assistant", "content": json.dumps(result)}
            }]
        })

    # Otherwise, send to LLM
    response = call_model(full_prompt)

    return jsonify({
        "id": "chatcmpl",
        "object": "chat.completion",
        "choices": [{
            "message": {"role": "assistant", "content": response}
        }]
    })


# ---------------------------------------------------------
# Run Router
# ---------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)

