from typing import Dict, List, Tuple, Optional
from .logger import get_logger

log = get_logger(__name__)


def normalize(text: str) -> str:
    return text.lower().replace("_", " ").strip()


def build_semantic_index(tools: Dict[str, Dict]) -> Dict[str, Dict]:
    """
    Build a semantic index with:
      - tool-level phrases (aliases, methods)
      - method-level phrases (method name + inferred intent/entity tokens)
    """
    index: Dict[str, Dict] = {}

    for tool_name, cfg in tools.items():
        tool_phrases: List[str] = []
        method_index: Dict[str, List[str]] = {}

        # aliases
        for alias in cfg.get("aliases", []):
            tool_phrases.append(normalize(alias))

        # methods
        for method in cfg.get("methods", []):
            m_norm = normalize(method)
            phrases = [m_norm]

            # split tokens like "list vms" → "list", "vms"
            tokens = [t for t in m_norm.split() if len(t) > 2]
            phrases.extend(tokens)

            # add some generic intent/entity hints
            if "list" in m_norm:
                phrases.append("show")
                phrases.append("list")
            if "reboot" in m_norm or "restart" in m_norm:
                phrases.append("reboot")
                phrases.append("restart")
            if "start" in m_norm:
                phrases.append("start")
            if "stop" in m_norm or "shutdown" in m_norm:
                phrases.append("stop")
                phrases.append("shutdown")
            if "delete" in m_norm or "remove" in m_norm:
                phrases.append("delete")
                phrases.append("remove")
            if "create" in m_norm:
                phrases.append("create")
                phrases.append("new")
            if "vm" in m_norm:
                phrases.append("vm")
                phrases.append("virtual machine")
            if "container" in m_norm:
                phrases.append("container")
                phrases.append("lxc")
                phrases.append("ct")
            if "snapshot" in m_norm:
                phrases.append("snapshot")
                phrases.append("snap")
            if "iso" in m_norm:
                phrases.append("iso")
                phrases.append("image")
            if "template" in m_norm:
                phrases.append("template")
            if "backup" in m_norm:
                phrases.append("backup")
                phrases.append("backups")
            if "rollback" in m_norm:
                phrases.append("rollback")
                phrases.append("revert")
                phrases.append("restore")
            if "execute" in m_norm or "command" in m_norm:
                phrases.append("run")
                phrases.append("execute")
                phrases.append("command")
            if "wifi" in m_norm or "ap" in m_norm:
                phrases.append("wifi")
                phrases.append("access point")
            if "dashboard" in m_norm:
                phrases.append("dashboard")
                phrases.append("grafana")

            # de-duplicate
            phrases = sorted(set(normalize(p) for p in phrases))
            method_index[method] = phrases
            tool_phrases.extend(phrases)

        tool_phrases = sorted(set(tool_phrases))

        index[tool_name] = {
            "tool_phrases": tool_phrases,
            "methods": method_index,
        }

    log.info("Semantic index built for %d tools", len(index))
    for tool, data in index.items():
        log.info("  %s → tool_phrases=%s", tool, data["tool_phrases"])
        for m, phrases in data["methods"].items():
            log.info("    method %s → %s", m, phrases)

    return index


def score_text_against_phrases(text: str, phrases: List[str]) -> float:
    t = normalize(text)
    score = 0.0
    for p in phrases:
        if not p:
            continue
        if p in t:
            score += float(len(p))
        for token in p.split():
            if token and token in t:
                score += 1.0
    return score


def semantic_route(
    text: str,
    index: Dict[str, Dict],
    tool_priority: Optional[List[str]] = None,
) -> Tuple[Optional[str], Optional[str], float]:
    """
    Return (tool_name, method_name, score).

    - First pick best tool by tool_phrases
    - Then pick best method within that tool
    - Apply optional tool priority as tie-breaker
    """
    t = normalize(text)
    best_tool = None
    best_tool_score = 0.0

    # tool-level scoring
    for tool_name, data in index.items():
        s = score_text_against_phrases(t, data["tool_phrases"])
        if s > best_tool_score:
            best_tool_score = s
            best_tool = tool_name
        elif s == best_tool_score and s > 0 and tool_priority:
            # tie-breaker by priority list
            if best_tool in tool_priority and tool_name in tool_priority:
                if tool_priority.index(tool_name) < tool_priority.index(best_tool):
                    best_tool = tool_name

    if not best_tool or best_tool_score <= 0:
        return None, None, 0.0

    # method-level scoring within chosen tool
    methods = index[best_tool]["methods"]
    best_method = None
    best_method_score = 0.0

    for method_name, phrases in methods.items():
        s = score_text_against_phrases(t, phrases)
        if s > best_method_score:
            best_method_score = s
            best_method = method_name

    # overall score: combine tool + method
    total_score = best_tool_score + best_method_score
    return best_tool, best_method, total_score