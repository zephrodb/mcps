from typing import Dict, Any
import requests

from .logger import get_logger

log = get_logger(__name__)


class SmartSearchClient:
    def __init__(self, cfg: Dict[str, Any]):
        self.enabled = cfg.get("enabled", False)
        self.endpoint = cfg.get("endpoint", "http://mcp-smartsearch:9000/mcp")

    def search(self, query: str) -> Dict[str, Any]:
        if not self.enabled:
            return {"error": "SmartSearch disabled"}
        try:
            r = requests.post(
                self.endpoint,
                json={"method": "smart_search", "params": {"query": query}},
                timeout=60,
            )
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.error("SmartSearch error: %s", e)
            return {"error": str(e)}