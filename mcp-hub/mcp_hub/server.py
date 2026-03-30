from typing import Dict, Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import os

from .config_loader import load_config
from .routing import Router
from .llm_client import LLMClient
from .http_mcp_client import HttpMCPClient
from .mcpo_client import McpoMCPClient
from .smartsearch_client import SmartSearchClient
from .utils import build_openai_response
from .logger import get_logger

log = get_logger(__name__)

app = FastAPI(title="mcp-hub")

app.mount("/static", StaticFiles(directory="ui/static"), name="static")
templates = Jinja2Templates(directory="ui/templates")

config = load_config()
router = Router(config)

llm_cfg = config.get("llm", {})
env_llm_endpoint = os.environ.get("LLM_ENDPOINT")
cfg_llm_endpoint = llm_cfg.get("endpoint", "http://localhost:1234")
if env_llm_endpoint and env_llm_endpoint != cfg_llm_endpoint:
    log.warning("LLM endpoint overridden by env: %s (config has %s)", env_llm_endpoint, cfg_llm_endpoint)

llm_timeout = int(os.environ.get("LLM_TIMEOUT") or llm_cfg.get("timeout", 180))
llm_client = LLMClient(
    endpoint=env_llm_endpoint or cfg_llm_endpoint,
    model=os.environ.get("LLM_MODEL") or llm_cfg.get("model", "lmstudio"),
    timeout=llm_timeout,
)

smartsearch_client = SmartSearchClient(config.get("smartsearch", {}))

mcp_clients: Dict[str, Any] = {}
for name, cfg in config.get("mcp_servers", {}).items():
    if cfg.get("type") == "http":
        mcp_clients[name] = HttpMCPClient(
            name=name,
            endpoint=cfg["endpoint"],
            timeout=cfg.get("timeout", 60),
        )
    elif cfg.get("type") == "mcpo":
        mcp_clients[name] = McpoMCPClient(
            name=name,
            endpoint=cfg["endpoint"],
            timeout=cfg.get("timeout", 60),
        )


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[ChatMessage]


@app.get("/", response_class=HTMLResponse)
async def ui_index(request: Request):
    tools = list(config.get("tools", {}).keys())
    mcp_servers = list(config.get("mcp_servers", {}).keys())
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"tools": tools, "mcp_servers": mcp_servers},
    )


@app.post("/v1/chat/completions")
def chat_completions(req: ChatRequest) -> Dict[str, Any]:
    if not req.messages:
        raise HTTPException(status_code=400, detail="No messages provided")

    user_msg = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    if not user_msg:
        raise HTTPException(status_code=400, detail="No user message found")

    decision = router.route_message(user_msg)

    if decision["route"] == "llm":
        try:
            content = llm_client.chat([m.dict() for m in req.messages])
        except Exception as e:
            log.error("LLM chat failed: %s", e)
            return build_openai_response(f"[LLM error] {e}")
        return build_openai_response(content)

    if decision["route"] == "smartsearch":
        result = smartsearch_client.search(user_msg)
        return build_openai_response(str(result))

    if decision["route"] == "mcp":
        tool = decision["tool"]
        method = decision["method"]
        params = decision["params"]

        tool_cfg = config["tools"].get(tool)
        if not tool_cfg:
            raise HTTPException(status_code=500, detail=f"Unknown tool route: {tool}")

        mcp_name = tool_cfg.get("mcp_server")
        mcp = mcp_clients.get(mcp_name)
        if not mcp:
            raise HTTPException(status_code=500, detail=f"MCP server not configured: {mcp_name}")

        try:
            result = mcp.call_tool(method, params)
        except Exception as e:
            log.error("MCP tool call failed: %s", e)
            return build_openai_response(f"[MCP error] {e}")
        return build_openai_response(str(result))

    raise HTTPException(status_code=500, detail="Invalid routing decision")


@app.get("/v1/models")
def list_models():
    """OpenAI-compatible models endpoint for OpenWebUI discovery."""
    return {
        "object": "list",
        "data": [
            {
                "id": "mcp-hub",
                "object": "model",
                "created": 0,
                "owned_by": "mcp-hub",
            }
        ],
    }


@app.get("/health")
def health():
    return {"status": "ok"}