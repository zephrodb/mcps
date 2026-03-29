from typing import Dict, Any, Optional, Callable, Tuple
from .logger import get_logger
from .semantic import build_semantic_index, semantic_route
from .params import extract_params

log = get_logger(__name__)

HIGH_CONFIDENCE = 25.0
MEDIUM_CONFIDENCE = 10.0

TOOL_PRIORITY = [
    "proxmoxadv",
    "openwrtadv",
    "unifi",
    "grafana",
]


class Router:
    def __init__(
        self,
        config: Dict[str, Any],
        llm_route_helper: Optional[Callable[[str, Dict[str, Any]], Tuple[Optional[str], Optional[str]]]] = None,
    ):
        self.config = config
        self.tools = config.get("tools", {})
        self.semantic_index = build_semantic_index(self.tools)
        self.llm_route_helper = llm_route_helper

    def _is_smartsearch(self, text: str) -> bool:
        t = text.lower().strip()
        return (
            t.startswith("search ")
            or t.startswith("research ")
            or t.startswith("look up ")
            or t.startswith("find information about ")
            or t.startswith("diagnose ")
            or t.startswith("compare ")
        )

    def route_message(self, text: str) -> Dict[str, Any]:
        log.info("Routing message: %s", text)

        # 1) SmartSearch
        if self._is_smartsearch(text):
            log.info("Route selected: smartsearch")
            return {
                "route": "smartsearch",
                "tool": None,
                "method": None,
                "params": {"query": text},
                "confidence": 1.0,
                "reason": "SmartSearch trigger phrase",
            }

        # 2) Semantic routing
        tool_name, method_name, score = semantic_route(text, self.semantic_index, TOOL_PRIORITY)

        if not tool_name or score <= 0:
            log.info("Route selected: llm (no semantic match)")
            return {
                "route": "llm",
                "tool": None,
                "method": None,
                "params": {},
                "confidence": 0.0,
                "reason": "No semantic match",
            }

        if score >= HIGH_CONFIDENCE:
            confidence_level = "high"
        elif score >= MEDIUM_CONFIDENCE:
            confidence_level = "medium"
        else:
            confidence_level = "low"

        log.info(
            "Semantic route: tool=%s method=%s score=%.2f (%s confidence)",
            tool_name,
            method_name,
            score,
            confidence_level,
        )

        # 3) Optional LLM-assisted routing when confidence is low
        if confidence_level == "low" and self.llm_route_helper:
            llm_tool, llm_method = self.llm_route_helper(text, self.tools)
            if llm_tool:
                log.info("LLM-assisted route override: %s.%s", llm_tool, llm_method)
                tool_name = llm_tool
                method_name = llm_method or self.tools[llm_tool].get("default_method")

        if not method_name:
            method_name = self.tools[tool_name].get("default_method")

        params = extract_params(tool_name, method_name, text)

        return {
            "route": "mcp",
            "tool": tool_name,
            "method": method_name,
            "params": params,
            "confidence": score,
            "reason": f"Semantic routing ({confidence_level} confidence)",
        }