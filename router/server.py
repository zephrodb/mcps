import json
import subprocess
import requests
from flask import Flask, request, jsonify
import yaml
def log(msg: str):
    print(f"[ROUTER] {msg}", flush=True)

app = Flask(__name__)

# ---------------------------------------------------------
# Load config
# ---------------------------------------------------------
CONFIG_PATH = "/app/config.yaml"
with open(CONFIG_PATH, "r") as f:
    cfg = yaml.safe_load(f)["router"]

MODEL_ENDPOINTS = cfg["model_endpoints"]
TOOLS = cfg["tools"]
system_prompt = cfg.get("system_prompt", "")
LLM_TIMEOUT = 600
MCP_TIMEOUT = 60

log(f"Loaded MODEL_ENDPOINTS: {MODEL_ENDPOINTS}")
log(f"Loaded TOOLS: {TOOLS}")

# ---------------------------------------------------------
# Robust LLM call with fallback parsing
# ---------------------------------------------------------
def call_model(prompt: str) -> str:
    worker = MODEL_ENDPOINTS[0]
    url = worker["url"] + "/v1/chat/completions"

    # Load system prompt from config
    system_prompt = cfg.get("system_prompt", "")

    payload = {
        "model": worker.get("model", "lmstudio"),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
    }

    try:
        log(f"LLM CALL → {url}")
        log(f"Payload: {json.dumps(payload)}")

        r = requests.post(url, json=payload, timeout=LLM_TIMEOUT)
        r.raise_for_status()
        data = r.json()

        # 1. ChatML format (ideal)
        try:
            return data["choices"][0]["message"]["content"]
        except Exception:
            pass

        # 2. Text completion fallback
        try:
            return data["choices"][0]["text"]
        except Exception:
            pass

        # 3. Raw message
        if "message" in data and isinstance(data["message"], str):
            return data["message"]

        # 4. Reasoning model format
        try:
            msg = data["choices"][0].get("message", {})
            if "content" in msg:
                return msg["content"]
        except Exception:
            pass

        # 5. Last resort: return entire JSON
        return f"[Unexpected LLM response: {json.dumps(data)}]"

    except Exception as e:
        log(f"LLM ERROR: {e}")
        return f"[Router Error contacting model worker: {e}]"


# ---------------------------------------------------------
# MCP tool execution
# ---------------------------------------------------------
def call_mcp(server: str, method: str, params: dict):
    try:
        req = json.dumps({"method": method, "params": params})
        proc = subprocess.Popen(
	    log(f"MCP CALL → server={server}, method={method}, params={params}")
            ["docker", "exec", "-i", server, "python3", "server.py"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        out, err = proc.communicate(req, timeout=MCP_TIMEOUT)
        if err:
            return f"[MCP Error: {err}]"
            log(f"MCP ERROR: {e}")
	    
        return out
    except Exception as e:
        return f"[Router MCP Error: {e}]"


# ---------------------------------------------------------
# SmartSearch MCP
# ---------------------------------------------------------
def call_smartsearch(query: str):
    log(f"SMARTSEARCH CALL → {query}")  
    try:
        r = requests.post(
            "http://mcp-smartsearch:9000/mcp",
            json={"method": "smart_search", "params": {"query": query}},
            timeout=MCP_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


# ---------------------------------------------------------
# NLP routing
# ---------------------------------------------------------
def route_message(text: str):
    t = text.lower().strip()
    log(f"Routing message: {text}")

    # SmartSearch triggers
    if (
        t.startswith("search ")
        or t.startswith("research ")
        or t.startswith("look up ")
        or t.startswith("find information about ")
        or t.startswith("diagnose ")
        or t.startswith("compare ")
    ):
        log("Route selected: smartsearch")
        return "smartsearch"

    log("Route selected: llm")
    return "llm"
    # MCP tool triggers (fuzzy matching)
    for tool_name, methods in TOOLS.items():
        for m in methods:
            # allow "list_vms" OR "list vms"
            if m in t or m.replace("_", " ") in t:
                log(f"Route selected: {tool_name}")
                return tool_name

    log("Route selected: llm")
    return "llm"


# ---------------------------------------------------------
# API endpoints
# ---------------------------------------------------------
@app.route("/v1/models", methods=["GET"])
def list_models():
    return jsonify(
        {
            "object": "list",
            "data": [{"id": "mcp-router", "object": "model"}],
        }
    )


@app.route("/v1/chat/completions", methods=["POST"])
def chat():
    body = request.json
    user_msg = body["messages"][0]["content"]

    route = route_message(user_msg)

    if route == "llm":
        reply = call_model(user_msg)
        return jsonify(
            {
                "id": "chatcmpl",
                "object": "chat.completion",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": reply,
                        }
                    }
                ],
            }
        )

    elif route == "smartsearch":
        result = call_smartsearch(user_msg)
        return jsonify(
            {
                "id": "chatcmpl",
                "object": "chat.completion",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(result),
                        }
                    }
                ],
            }
        )

    else:
        # MCP tool
        tool_methods = TOOLS.get(route, [])
        for m in tool_methods:
            if m in user_msg:
                result = call_mcp(f"mcp-{route}", m, {"query": user_msg})
                return jsonify(
                    {
                        "id": "chatcmpl",
                        "object": "chat.completion",
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "content": result,
                                }
                            }
                        ],
                    }
                )

        # Unknown method for a known tool
        return jsonify(
            {
                "id": "chatcmpl",
                "object": "chat.completion",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": f"[Unknown tool method in: {user_msg}]",
                        }
                    }
                ],
            }
        )


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
