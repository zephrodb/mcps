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

# Global timeouts
MCP_TIMEOUT = 120
LLM_TIMEOUT = 120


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
        r = requests.post(url, json=payload, timeout=LLM_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]

    except Exception as e:
        return f"[Router Error contacting model worker: {e}]"


# -----------------------------
# MCP server handling
# -----------------------------
def call_mcp_server(server_name: str, method: str, params: dict):
    """
    Executes MCP servers.
    Python MCP servers → python3 server.py
    Rust MCP servers → compiled binary
    Remote MCP servers → HTTP POST
    """

    # -----------------------------
    # Remote HTTP MCP servers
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
    # Rust MCP servers (binaries)
    # -----------------------------
    BINARY_MAP = {
        "unifi": "/app/.venv/bin/unifi-network-mcp",
        "hass": "/app/hass-mcp",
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
    # Python MCP servers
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


    # -----------------------------
    # Python MCP servers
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


# -----------------------------
# Natural-language routing
# -----------------------------
def parse_mcp_call(user_text: str):
    text = user_text.lower()

    # -----------------------------
    # UniFi routing
    # -----------------------------
    if any(w in text for w in ["unifi", "ap", "switch", "poe", "wifi clients"]):

        # PoE control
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

        if "aps" in text or "access points" in text:
            return "unifi", "list_aps", {}

        if "networks" in text or "vlans" in text:
            return "unifi", "list_networks", {}

    # -----------------------------
    # Grafana routing (ultra‑expanded)
    # -----------------------------
    if "grafana" in text or "dashboard" in text or "panel" in text or "metric" in text:

        # -----------------------------------
        # LIST DASHBOARDS
        # -----------------------------------
        if any(w in text for w in ["list", "show", "display", "what are", "available"]) and \
           any(w in text for w in ["dashboards", "boards", "views"]):
            return "grafana", "list_dashboards", {}

        # -----------------------------------
        # SEARCH (dashboards, panels, metrics)
        # -----------------------------------
        if "search" in text or "find" in text or "look for" in text:
            m = re.search(r"(search|find|look for)\s+(.+)", text)
            if m:
                query = m.group(2).strip()
                return "grafana", "search", {"query": query}

        # -----------------------------------
        # GET DASHBOARD BY UID OR NAME
        # -----------------------------------
        # e.g. "open the system-overview dashboard"
        m = re.search(r"(dashboard|board|view)\s+([a-zA-Z0-9\-_]+)", text)
        if m:
            uid = m.group(2).strip()
            return "grafana", "get_dashboard", {"uid": uid}

        # -----------------------------------
        # GET DASHBOARD BY NATURAL LANGUAGE NAME
        # e.g. "open the CPU dashboard"
        m = re.search(r"open\s+the\s+(.+?)\s+dashboard", text)
        if m:
            name = m.group(1).strip()
            return "grafana", "search", {"query": name}

        # -----------------------------------
        # PANEL QUERIES
        # -----------------------------------
        # e.g. "show me the CPU panel"
        m = re.search(r"(panel|chart|graph)\s+(.+)", text)
        if m:
            panel_query = m.group(2).strip()
            return "grafana", "search", {"query": panel_query}

        # -----------------------------------
        # DIRECT METRIC QUERY
        # -----------------------------------
        # e.g. "query node_cpu_seconds_total"
        m = re.search(r"(query|metric)\s+([a-zA-Z0-9_:\-]+)", text)
        if m:
            expr = m.group(2).strip()
            return "grafana", "query", {"expr": expr}

        # -----------------------------------
        # NATURAL LANGUAGE TIME RANGE QUERIES
        # -----------------------------------
        # e.g. "show CPU usage from yesterday"
        time_map = {
            "yesterday": "now-1d",
            "last week": "now-7d",
            "last month": "now-30d",
            "today": "now-24h",
            "past hour": "now-1h",
            "past 5 minutes": "now-5m",
        }

        for phrase, range_expr in time_map.items():
            if phrase in text:
                # extract metric or panel name
                m = re.search(r"(cpu|memory|disk|network|latency|load|usage|traffic|requests)", text)
                if m:
                    metric = m.group(1)
                    return "grafana", "query", {
                        "expr": metric,
                        "range": range_expr
                    }

        # -----------------------------------
        # ANNOTATIONS
        # -----------------------------------
        if "annotations" in text or "notes" in text or "events" in text:
            return "grafana", "annotations", {}

        # -----------------------------------
        # FALLBACK: treat entire sentence as search
        # -----------------------------------
        return "grafana", "search", {"query": text}


    # -----------------------------
    # Home Assistant routing
    # -----------------------------
    if any(w in text for w in ["home assistant", "ha", "light", "switch", "scene", "automation"]):

        # Turn on/off lights
        m = re.search(r"(turn|switch)\s+(on|off)\s+(.+)", text)
        if m:
            action = m.group(2)
            entity = m.group(3).replace(" ", "_")
            return "hass", "call_service", {
                "domain": "light",
                "service": "turn_on" if action == "on" else "turn_off",
                "entity_id": f"light.{entity}"
            }

        if "list entities" in text:
            return "hass", "list_entities", {}

        m = re.search(r"state of (.+)", text)
        if m:
            entity = m.group(1).replace(" ", "_")
            return "hass", "get_state", {"entity_id": entity}

    # -----------------------------
    # OpenWrt routing
    # -----------------------------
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

    router = "openwrtadv"
    for phrase, name in router_map.items():
        if phrase in text:
            router = name
            break

    num_map = {
        "1": "openwrtadv",
        "one": "openwrtadv",
        "2": "openwrtadv2",
        "two": "openwrtadv2",
    }
    m = re.search(r"router\s+(one|two|1|2)", text)
    if m:
        router = num_map[m.group(1)]

    interfaces = ["lan", "wan", "wlan", "wlan0", "wlan1"]
    interface = next((i for i in interfaces if i in text), None)

    pkg_match = re.search(r"install\s+([a-z0-9\-]+)", text)
    package = pkg_match.group(1) if pkg_match else None

    if "restart" in text and interface:
        return router, "restart_interface", {"name": interface}

    if "install" in text and package:
        return router, "install_package", {"name": package}

    if "wifi" in text and any(w in text for w in ["status", "list", "show"]):
        return router, "list_wifi", {}

    if "system info" in text:
        return router, "get_system_info", {}

    if "uptime" in text:
        return router, "get_uptime", {}

    if "load" in text:
        return router, "get_load", {}

    if "interfaces" in text:
        return router, "list_interfaces", {}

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

    system_prompt = (
        "You are connected to several MCP servers. "
        "You can call them using mcp.<server>.<method>. "
        "Servers: proxmoxadv, openwrtadv, openwrtadv2, unifi, grafana, hass.\n"
        "Available tools:\n"
    )

    for server, methods in TOOLS.items():
        system_prompt += f"- {server}:\n"
        for m in methods:
            system_prompt += f"    • {m}\n"

    full_prompt = system_prompt + "\nUser: " + last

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

    response = call_model(full_prompt)

    return jsonify({
        "id": "chatcmpl",
        "object": "chat.completion",
        "choices": [{
            "message": {"role": "assistant", "content": response}
        }]
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)

