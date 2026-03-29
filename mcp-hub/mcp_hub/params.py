import re
from typing import Dict, Any


def extract_proxmox_params(text: str, method: str) -> Dict[str, Any]:
    """Extract params for ProxmoxMCP-Plus REST API.

    Tool params use 'node' (str) and 'vmid' (str).
    """
    t = text.lower()
    params: Dict[str, Any] = {}

    # vmid (string, not int)
    m = re.search(r"\bvm\s*(\d+)\b", t)
    if not m:
        m = re.search(r"\b(?:ct|container)\s*(\d+)\b", t)
    if not m:
        m = re.search(r"\b(\d{3,})\b", t)
    if m:
        params["vmid"] = m.group(1)

    # node
    m = re.search(r"\bon\s+([a-z0-9_-]+)\b", t)
    if m:
        params["node"] = m.group(1)

    # snapshot name
    if method in ("create_snapshot", "delete_snapshot", "rollback_snapshot"):
        m = re.search(r"snapshot\s+['\"]?([a-z0-9_-]+)['\"]?", t)
        if m and m.group(1) not in ("of", "on", "for"):
            params["snapname"] = m.group(1)

    # container resources
    if method == "update_container_resources":
        m = re.search(r"(\d+)\s*(?:mb|megabytes?)\s*(?:memory|ram)", t)
        if m:
            params["memory"] = int(m.group(1))
        m = re.search(r"(\d+)\s*(?:cores?|cpus?)", t)
        if m:
            params["cores"] = int(m.group(1))

    # ISO / template
    if method in ("download_iso", "delete_iso"):
        m = re.search(r"([a-z0-9_.-]+\.iso)\b", t)
        if m:
            params["filename"] = m.group(1)

    # execute_vm_command
    if method == "execute_vm_command":
        m = re.search(r"(?:run|execute|command)\s+['\"]?(.+?)['\"]?\s*$", t)
        if m:
            params["command"] = m.group(1)

    return params


def extract_openwrt_params(text: str, method: str) -> Dict[str, Any]:
    """Extract params for yarninisrael/OpenWRT-MCP tools."""
    t = text.lower()
    params: Dict[str, Any] = {}

    if method == "openwrt_execute_command":
        # Try to extract a command after "run" or "execute"
        m = re.search(r"(?:run|execute)\s+['\"]?(.+?)['\"]?\s*$", t)
        if m:
            params["command"] = m.group(1)

    if method == "openwrt_restart_interface":
        m = re.search(r"\b(wan|lan|wlan\d*|eth\d+|br-\w+)\b", t)
        if m:
            params["interface"] = m.group(1)

    if method == "openwrt_read_config":
        for cfg in ("network", "wireless", "dhcp", "firewall", "system"):
            if cfg in t:
                params["config_name"] = cfg
                break

    if method == "openwrt_opkg_install" or method == "openwrt_opkg_remove":
        m = re.search(r"(?:install|remove|uninstall)\s+(\S+)", t)
        if m:
            params["package_name"] = m.group(1)

    if method == "openwrt_wifi_scan":
        m = re.search(r"\b(wlan\d+|phy\d+-\w+|radio\d+)\b", t)
        if m:
            params["interface"] = m.group(1)

    return params


def extract_unifi_params(text: str, method: str) -> Dict[str, Any]:
    t = text.lower()
    params: Dict[str, Any] = {}

    m = re.search(r"\bport\s*(\d+)\b", t)
    if m:
        params["port"] = int(m.group(1))

    if "clients" in t:
        params["target"] = "clients"
    if "aps" in t or "access points" in t:
        params["target"] = "aps"

    return params


def extract_grafana_params(text: str, method: str) -> Dict[str, Any]:
    t = text.lower()
    params: Dict[str, Any] = {}

    m = re.search(r"\bdashboard\s*(\d+)\b", t)
    if m:
        params["dashboard_id"] = int(m.group(1))

    return params


def extract_params(tool: str, method: str, text: str) -> Dict[str, Any]:
    if tool == "proxmoxadv":
        return extract_proxmox_params(text, method)
    if tool == "openwrtadv":
        return extract_openwrt_params(text, method)
    if tool == "unifi":
        return extract_unifi_params(text, method)
    if tool == "grafana":
        return extract_grafana_params(text, method)
    return {}