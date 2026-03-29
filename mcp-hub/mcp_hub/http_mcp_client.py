import json
import uuid
from typing import Any, Dict

import requests

from .logger import get_logger

log = get_logger(__name__)


class HttpMCPClient:
    """
    MCP client that talks to an MCP server over Streamable HTTP transport.

    The server exposes POST /mcp (or similar) and speaks the MCP JSON-RPC protocol.
    Handles session initialization via the Mcp-Session-Id header.
    """

    def __init__(self, name: str, endpoint: str, timeout: float = 60.0):
        self.name = name
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout
        self.session_id: str | None = None

    def _initialize_session(self) -> None:
        """Initialize MCP session by sending initialize request."""
        if self.session_id:
            return

        log.info("MCP[%s] Initializing session...", self.name)

        init_request = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "mcp-hub", "version": "1"},
            },
        }

        url = f"{self.endpoint}/mcp"

        try:
            resp = requests.post(url, json=init_request, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as e:
            raise RuntimeError(f"MCP[{self.name}] session init failed: {e}") from e

        # Extract session ID from response header
        self.session_id = resp.headers.get("Mcp-Session-Id")
        if not self.session_id:
            log.warning("MCP[%s] No session ID in response header", self.name)

        log.info("MCP[%s] Session initialized: %s", self.name, self.session_id)

    def call_tool(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        # Ensure session is initialized
        self._initialize_session()

        log.info("MCP[%s] HTTP -> method=%s params=%s", self.name, method, params)

        # MCP JSON-RPC 2.0 tools/call request
        rpc_body = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {
                "name": method,
                "arguments": params,
            },
        }

        url = f"{self.endpoint}/mcp"
        headers = {"Content-Type": "application/json"}
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id

        try:
            resp = requests.post(url, json=rpc_body, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as e:
            raise RuntimeError(f"MCP[{self.name}] HTTP request failed: {e}") from e

        try:
            data = resp.json()
        except ValueError:
            raise RuntimeError(f"MCP[{self.name}] invalid JSON response: {resp.text[:500]}")

        log.info("MCP[%s] HTTP <- %s", self.name, json.dumps(data)[:500])

        # Handle JSON-RPC error
        if "error" in data:
            err = data["error"]
            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise RuntimeError(f"MCP[{self.name}] error: {msg}")

        # Extract result
        result = data.get("result", data)

        # MCP tool results come as {"content": [{"type": "text", "text": "..."}]}
        if isinstance(result, dict) and "content" in result:
            content_parts = result["content"]
            if isinstance(content_parts, list):
                texts = [p.get("text", "") for p in content_parts if isinstance(p, dict)]
                combined = "\n".join(texts)
                # Try to parse as JSON
                try:
                    return json.loads(combined)
                except (json.JSONDecodeError, ValueError):
                    return {"result": combined}

        return result if isinstance(result, dict) else {"result": result}