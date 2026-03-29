import json
from typing import Any, Dict

import requests

from .logger import get_logger

log = get_logger(__name__)


class McpoMCPClient:
    """
    MCP client that talks to an MCP server exposed via mcpo (MCP-to-OpenAPI proxy).

    mcpo wraps any MCP stdio server as a REST API where each tool is a POST endpoint:
        POST /{tool_name}  with body = tool arguments as JSON
    """

    def __init__(self, name: str, endpoint: str, timeout: float = 60.0):
        self.name = name
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout

    def call_tool(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.endpoint}/{method}"
        log.info("MCP[%s] mcpo POST %s params=%s", self.name, url, params)

        try:
            resp = requests.post(url, json=params or {}, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as e:
            raise RuntimeError(f"MCP[{self.name}] mcpo request failed: {e}") from e

        log.info("MCP[%s] mcpo response (%d bytes): %s", self.name, len(resp.content), resp.text[:500])

        try:
            data = resp.json()
        except ValueError:
            # Some tools return plain text
            return {"result": resp.text}

        # mcpo may return content array or raw result
        if isinstance(data, dict) and "content" in data:
            content = data["content"]
            if isinstance(content, list) and content:
                text = content[0].get("text", "")
                try:
                    return json.loads(text)
                except (json.JSONDecodeError, TypeError):
                    return {"result": text}

        return data if isinstance(data, dict) else {"result": data}