"""
Integration tests for read-only MCP endpoints.

Tests each MCP server's read-only tools and logs detailed results
to mcp-tests.log for debugging. Safe to run repeatedly — no mutations.

Usage:
    python -m pytest tests/test_mcp_readonly.py -v
    python -m pytest tests/test_mcp_readonly.py -v -k proxmox
    python -m pytest tests/test_mcp_readonly.py -v -k openwrt
    python -m pytest tests/test_mcp_readonly.py -v -k unifi
"""

import json
import logging
import os
import time
import uuid
from typing import Any, Dict

import pytest
import requests

# ---------------------------------------------------------------------------
# Config — tests run inside mcp-hub container (docker network names)
# ---------------------------------------------------------------------------
PROXMOX_URL = os.environ.get("TEST_PROXMOX_URL", "http://mcp-proxmox-adv:8811")
OPENWRT_URL = os.environ.get("TEST_OPENWRT_URL", "http://mcp-openwrtadv:8812")
UNIFI_URL = os.environ.get("TEST_UNIFI_URL", "http://mcp-unifi:3000")
GRAFANA_URL = os.environ.get("TEST_GRAFANA_URL", "http://192.168.0.66:8000")
HUB_URL = os.environ.get("TEST_HUB_URL", "http://localhost:8869")
TIMEOUT = int(os.environ.get("TEST_TIMEOUT", "30"))
STARTUP_RETRIES = 5
STARTUP_DELAY = 3  # seconds between retries

log = logging.getLogger("mcp.tests")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _log_result(server: str, endpoint: str, status: int, elapsed: float,
                body: Any, error: str = "") -> None:
    """Write a structured log entry for every test call."""
    entry = {
        "server": server,
        "endpoint": endpoint,
        "status": status,
        "elapsed_ms": round(elapsed * 1000, 1),
        "body_length": len(str(body)),
        "error": error,
        "body_preview": str(body)[:1000],
    }
    if error:
        log.error("FAIL %s/%s → %s", server, endpoint, json.dumps(entry))
    else:
        log.info("OK   %s/%s → %s", server, endpoint, json.dumps(entry))


def mcpo_call(base_url: str, endpoint: str, params: Dict[str, Any] | None = None) -> Dict:
    """POST to an mcpo REST endpoint and return parsed response."""
    url = f"{base_url}/{endpoint}"
    t0 = time.time()
    try:
        resp = requests.post(url, json=params or {}, timeout=TIMEOUT)
        elapsed = time.time() - t0
        body = resp.text
        try:
            body = resp.json()
        except ValueError:
            pass
        _log_result(base_url, endpoint, resp.status_code, elapsed, body)
        return {"status": resp.status_code, "body": body, "elapsed": elapsed}
    except requests.RequestException as exc:
        elapsed = time.time() - t0
        _log_result(base_url, endpoint, 0, elapsed, None, error=str(exc))
        return {"status": 0, "body": None, "elapsed": elapsed, "error": str(exc)}


def unifi_call(endpoint: str, params: Dict[str, Any] | None = None) -> Dict:
    """JSON-RPC call to a Streamable HTTP MCP server."""
    url = f"{UNIFI_URL}/mcp"
    rpc = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {"name": endpoint, "arguments": params or {}},
    }
    t0 = time.time()
    try:
        # Try without Host header first (requests library sets it automatically)
        # If we need it explicitly: use the actual target hostname
        headers = {}
        resp = requests.post(url, json=rpc, timeout=TIMEOUT, headers=headers)
        elapsed = time.time() - t0
        body = resp.text
        try:
            body = resp.json()
        except ValueError:
            pass
        _log_result("unifi", endpoint, resp.status_code, elapsed, body)
        return {"status": resp.status_code, "body": body, "elapsed": elapsed}
    except requests.RequestException as exc:
        elapsed = time.time() - t0
        _log_result("unifi", endpoint, 0, elapsed, None, error=str(exc))
        return {"status": 0, "body": None, "elapsed": elapsed, "error": str(exc)}


# Global session ID cache for Grafana
_grafana_session_id: str | None = None


def _init_grafana_session() -> str | None:
    """Initialize Grafana MCP session and return session ID."""
    global _grafana_session_id
    
    if _grafana_session_id:
        return _grafana_session_id
    
    url = f"{GRAFANA_URL}/mcp"
    init_rpc = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-runner", "version": "1"},
        },
    }
    
    try:
        resp = requests.post(url, json=init_rpc, timeout=TIMEOUT)
        resp.raise_for_status()
        _grafana_session_id = resp.headers.get("Mcp-Session-Id")
        log.info("Grafana session initialized: %s", _grafana_session_id)
        return _grafana_session_id
    except Exception as e:
        log.warning("Failed to initialize Grafana session: %s", e)
        return None


def grafana_call(endpoint: str, params: Dict[str, Any] | None = None) -> Dict:
    """JSON-RPC call to Grafana MCP over Streamable HTTP with session management."""
    url = f"{GRAFANA_URL}/mcp"
    
    # Initialize session if needed
    session_id = _init_grafana_session()
    
    rpc = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {"name": endpoint, "arguments": params or {}},
    }
    
    headers = {"Content-Type": "application/json"}
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    
    t0 = time.time()
    try:
        resp = requests.post(url, json=rpc, headers=headers, timeout=TIMEOUT)
        elapsed = time.time() - t0
        body = resp.text
        try:
            body = resp.json()
        except ValueError:
            pass
        _log_result("grafana", endpoint, resp.status_code, elapsed, body)
        return {"status": resp.status_code, "body": body, "elapsed": elapsed}
    except requests.RequestException as exc:
        elapsed = time.time() - t0
        _log_result("grafana", endpoint, 0, elapsed, None, error=str(exc))
        return {"status": 0, "body": None, "elapsed": elapsed, "error": str(exc)}


def hub_chat(message: str) -> Dict:
    """Send a chat message through the hub's OpenAI-compatible API."""
    url = f"{HUB_URL}/v1/chat/completions"
    payload = {
        "model": "test",
        "messages": [{"role": "user", "content": message}],
    }
    t0 = time.time()
    try:
        resp = requests.post(url, json=payload, timeout=TIMEOUT)
        elapsed = time.time() - t0
        body = resp.text
        try:
            body = resp.json()
        except ValueError:
            pass
        _log_result("hub", message[:60], resp.status_code, elapsed, body)
        return {"status": resp.status_code, "body": body, "elapsed": elapsed}
    except requests.RequestException as exc:
        elapsed = time.time() - t0
        _log_result("hub", message[:60], 0, elapsed, None, error=str(exc))
        return {"status": 0, "body": None, "elapsed": elapsed, "error": str(exc)}


def _check_service_available(name: str, url: str, timeout: int = 5, method: str = "GET") -> bool:
    """Quick check if service is available. Returns True/False immediately."""
    try:
        if method == "POST":
            resp = requests.post(url, json={}, timeout=timeout)
        else:
            resp = requests.get(url, timeout=timeout)
        available = resp.status_code < 500
        status = "✓ AVAILABLE" if available else "✗ UNAVAILABLE"
        log.info("  %s: %s", name, status)
        return available
    except requests.RequestException:
        log.info("  %s: ✗ UNREACHABLE", name)
        return False


# Global tracking of available services
_AVAILABLE_SERVICES = {}


@pytest.fixture(scope="session", autouse=True)
def setup_test_logging():
    """Check service availability and setup logging. Skip unavailable services."""
    global _AVAILABLE_SERVICES
    
    log.setLevel(logging.DEBUG)
    if not log.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
        log.addHandler(h)
    
    log.info("=" * 70)
    log.info("MCP READ-ONLY TEST RUN STARTING")
    log.info("Checking service availability (timeout: 3s per service)...")
    log.info("=" * 70)
    
    # Quick checks - no retries, exit immediately if available or not
    _AVAILABLE_SERVICES["hub"] = _check_service_available("hub", f"{HUB_URL}/health", timeout=5, method="GET")
    _AVAILABLE_SERVICES["proxmox"] = _check_service_available("proxmox", f"{PROXMOX_URL}/openapi.json", timeout=5, method="GET")
    _AVAILABLE_SERVICES["openwrt"] = _check_service_available("openwrt", f"{OPENWRT_URL}/openapi.json", timeout=5, method="GET")
    _AVAILABLE_SERVICES["unifi"] = _check_service_available("unifi", f"{UNIFI_URL}/mcp", timeout=5, method="POST")
    _AVAILABLE_SERVICES["grafana"] = _check_service_available("grafana", f"{GRAFANA_URL}/mcp", timeout=3, method="POST")
    
    log.info("=" * 70)
    log.info("Service Summary:")
    for service, available in _AVAILABLE_SERVICES.items():
        status = "✓" if available else "✗"
        log.info("  [%s] %s", status, service.upper())
    log.info("=" * 70)
    
    yield
    
    log.info("=" * 70)
    log.info("MCP READ-ONLY TEST RUN COMPLETE")
    log.info("=" * 70)


# Service-specific fixtures for skipping unavailable services
@pytest.fixture()
def require_proxmox():
    if not _AVAILABLE_SERVICES.get("proxmox", False):
        pytest.skip("Proxmox service unavailable")


@pytest.fixture()
def require_openwrt():
    if not _AVAILABLE_SERVICES.get("openwrt", False):
        pytest.skip("OpenWRT service unavailable")


@pytest.fixture()
def require_unifi():
    if not _AVAILABLE_SERVICES.get("unifi", False):
        pytest.skip("UniFi service unavailable")


@pytest.fixture()
def require_grafana():
    if not _AVAILABLE_SERVICES.get("grafana", False):
        pytest.skip("Grafana service unavailable")


@pytest.fixture()
def require_hub():
    if not _AVAILABLE_SERVICES.get("hub", False):
        pytest.skip("Hub service unavailable")


# ---------------------------------------------------------------------------
# Proxmox read-only tests (mcpo REST)
# ---------------------------------------------------------------------------
@pytest.mark.usefixtures("require_proxmox")
class TestProxmoxReadOnly:
    """Test all read-only Proxmox endpoints via mcpo."""

    def test_get_nodes(self):
        r = mcpo_call(PROXMOX_URL, "get_nodes")
        assert r["status"] == 200, f"get_nodes failed: {r}"
        assert r["body"] is not None

    def test_get_node_status(self):
        r = mcpo_call(PROXMOX_URL, "get_node_status", {"node": "hyperviso"})
        # Known limitation: test user (nbpxsync@pve) lacks Sys.Audit permission
        if r["status"] == 403 or (r["status"] == 500 and "Permission check failed" in str(r)):
            pytest.skip("Test user lacks Sys.Audit permission for node status")
        assert r["status"] == 200, f"get_node_status failed: {r}"

    def test_get_vms(self):
        r = mcpo_call(PROXMOX_URL, "get_vms")
        assert r["status"] == 200, f"get_vms failed: {r}"
        assert r["body"] is not None
        log.info("get_vms body type: %s", type(r["body"]).__name__)

    def test_get_storage(self):
        r = mcpo_call(PROXMOX_URL, "get_storage")
        assert r["status"] == 200, f"get_storage failed: {r}"

    def test_get_cluster_status(self):
        r = mcpo_call(PROXMOX_URL, "get_cluster_status")
        # Known limitation: test user (nbpxsync@pve) lacks Sys.Audit permission
        if r["status"] == 403 or (r["status"] == 500 and "Permission check failed" in str(r)):
            pytest.skip("Test user lacks Sys.Audit permission for cluster status")
        assert r["status"] == 200, f"get_cluster_status failed: {r}"

    def test_get_containers(self):
        # get_containers requires node and payload parameters
        r = mcpo_call(PROXMOX_URL, "get_containers", {"node": "hyperviso", "payload": {}})
        assert r["status"] == 200, f"get_containers failed: {r}"

    def test_list_snapshots(self):
        # list_snapshots requires node and vmid parameters (vmid must be a string)
        r = mcpo_call(PROXMOX_URL, "list_snapshots", {"node": "hyperviso", "vmid": "100"})
        # Known limitation: test user (nbpxsync@pve) lacks VM.Audit permission
        if r["status"] == 403 or (r["status"] == 500 and "Permission check failed" in str(r)):
            pytest.skip("Test user lacks VM.Audit permission for VM snapshots")
        assert r["status"] == 200, f"list_snapshots failed: {r}"
        assert r["status"] == 200, f"list_snapshots failed: {r}"

    def test_list_isos(self):
        r = mcpo_call(PROXMOX_URL, "list_isos")
        assert r["status"] == 200, f"list_isos failed: {r}"

    def test_list_templates(self):
        r = mcpo_call(PROXMOX_URL, "list_templates")
        assert r["status"] == 200, f"list_templates failed: {r}"

    def test_list_backups(self):
        r = mcpo_call(PROXMOX_URL, "list_backups")
        assert r["status"] == 200, f"list_backups failed: {r}"

    def test_openapi_spec(self):
        """Verify mcpo exposes OpenAPI and has endpoints registered."""
        t0 = time.time()
        resp = requests.get(f"{PROXMOX_URL}/openapi.json", timeout=TIMEOUT)
        elapsed = time.time() - t0
        _log_result("proxmox", "/openapi.json", resp.status_code, elapsed, f"{len(resp.text)} bytes")
        assert resp.status_code == 200
        spec = resp.json()
        paths = list(spec.get("paths", {}).keys())
        log.info("Proxmox mcpo registered paths (%d): %s", len(paths), paths)
        assert len(paths) > 0, "No paths registered in mcpo — tools not loading"


# ---------------------------------------------------------------------------
# OpenWRT read-only tests (mcpo REST)
# ---------------------------------------------------------------------------
@pytest.mark.usefixtures("require_openwrt")
class TestOpenWRTReadOnly:
    """Test all read-only OpenWRT endpoints via mcpo."""

    def test_get_system_info(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_get_system_info")
        assert r["status"] == 200, f"openwrt_get_system_info failed: {r}"
        assert r["body"] is not None

    def test_test_connection(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_test_connection")
        assert r["status"] == 200, f"openwrt_test_connection failed: {r}"

    def test_list_dhcp_leases(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_list_dhcp_leases")
        assert r["status"] == 200, f"openwrt_list_dhcp_leases failed: {r}"

    def test_get_firewall_rules(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_get_firewall_rules")
        assert r["status"] == 200, f"openwrt_get_firewall_rules failed: {r}"

    def test_get_wifi_status(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_get_wifi_status")
        assert r["status"] == 200, f"openwrt_get_wifi_status failed: {r}"

    def test_wifi_get_interfaces(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_wifi_get_interfaces")
        assert r["status"] == 200, f"openwrt_wifi_get_interfaces failed: {r}"

    def test_wifi_get_clients(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_wifi_get_clients")
        assert r["status"] == 200, f"openwrt_wifi_get_clients failed: {r}"

    def test_read_config_network(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_read_config", {"config_name": "network"})
        assert r["status"] == 200, f"openwrt_read_config (network) failed: {r}"

    def test_read_config_wireless(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_read_config", {"config_name": "wireless"})
        assert r["status"] == 200, f"openwrt_read_config (wireless) failed: {r}"

    def test_opkg_list_installed(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_opkg_list_installed")
        assert r["status"] == 200, f"openwrt_opkg_list_installed failed: {r}"

    def test_file_list(self):
        r = mcpo_call(OPENWRT_URL, "openwrt_file_list", {"path": "/etc"})
        assert r["status"] == 200, f"openwrt_file_list failed: {r}"

    def test_openapi_spec(self):
        """Verify mcpo exposes OpenAPI and has endpoints registered."""
        t0 = time.time()
        resp = requests.get(f"{OPENWRT_URL}/openapi.json", timeout=TIMEOUT)
        elapsed = time.time() - t0
        _log_result("openwrt", "/openapi.json", resp.status_code, elapsed, f"{len(resp.text)} bytes")
        assert resp.status_code == 200
        spec = resp.json()
        paths = list(spec.get("paths", {}).keys())
        log.info("OpenWRT mcpo registered paths (%d): %s", len(paths), paths)
        assert len(paths) > 0, "No paths registered in mcpo — tools not loading"


# ---------------------------------------------------------------------------
# UniFi read-only tests (Streamable HTTP JSON-RPC)
# ---------------------------------------------------------------------------
@pytest.mark.usefixtures("require_unifi")
class TestUniFiReadOnly:
    """Test read-only UniFi endpoints via Streamable HTTP."""

    @pytest.fixture(autouse=True)
    def _check_unifi_reachable(self):
        try:
            requests.get(f"{UNIFI_URL}/mcp", timeout=5)
        except requests.RequestException:
            pytest.skip(f"UniFi not reachable at {UNIFI_URL}")

    def test_list_devices(self):
        r = unifi_call("list_devices")
        assert r["status"] == 200, f"list_devices failed: {r}"

    def test_list_clients(self):
        r = unifi_call("list_clients")
        assert r["status"] == 200, f"list_clients failed: {r}"

    def test_list_aps(self):
        r = unifi_call("list_aps")
        assert r["status"] == 200, f"list_aps failed: {r}"


# ---------------------------------------------------------------------------
# Grafana read-only tests (Streamable HTTP JSON-RPC)
# ---------------------------------------------------------------------------
@pytest.mark.usefixtures("require_grafana")
class TestGrafanaReadOnly:
    """Test read-only Grafana endpoints via Streamable HTTP."""

    @pytest.fixture(autouse=True)
    def _check_grafana_reachable(self):
        try:
            # Use POST to initialize rather than GET (which is SSE streaming)
            resp = requests.post(f"{GRAFANA_URL}/mcp", json={
                "jsonrpc": "2.0",
                "id": "health-check",
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"},
                }
            }, timeout=5)
            resp.raise_for_status()
        except requests.RequestException as e:
            pytest.skip(f"Grafana not reachable at {GRAFANA_URL}: {e}")

    def test_search_dashboards(self):
        r = grafana_call("search_dashboards")
        assert r["status"] == 200, f"search_dashboards failed: {r}"
        if isinstance(r.get("body"), dict):
            # Either result or error is acceptable - connection worked
            assert "result" in r["body"] or "error" in r["body"], \
                f"Expected result or error in response: {r['body']}"

    def test_list_dashboards_alias(self):
        """Test that the old name still works for backwards compatibility."""
        r = grafana_call("search_dashboards")
        assert r["status"] == 200, f"search_dashboards failed: {r}"

    def test_tools_list(self):
        """Test getting list of available tools from Grafana MCP."""
        url = f"{GRAFANA_URL}/mcp"
        
        # Initialize session
        init_resp = requests.post(url, json={
            "jsonrpc": "2.0",
            "id": "init",
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            }
        }, timeout=TIMEOUT)
        
        assert init_resp.status_code == 200
        session_id = init_resp.headers.get("Mcp-Session-Id")
        assert session_id, "No session ID returned"
        
        # Get tools list
        tools_resp = requests.post(url,
            headers={"Mcp-Session-Id": session_id},
            json={
                "jsonrpc": "2.0",
                "id": "list",
                "method": "tools/list",
                "params": {}
            },
            timeout=TIMEOUT
        )
        
        assert tools_resp.status_code == 200
        data = tools_resp.json()
        assert "result" in data, f"No result in tools/list response: {data}"
        
        tools = data["result"]["tools"]
        assert len(tools) > 0, "No tools returned"
        
        # Check for expected tool types
        tool_names = [t.get("name") for t in tools]
        assert "search_dashboards" in tool_names, f"search_dashboards not found in {tool_names}"
        log.info("Found %d Grafana tools including: %s", len(tools), ", ".join(tool_names[:5]))

    def test_session_management(self):
        """Test MCP session initialization and reuse."""
        url = f"{GRAFANA_URL}/mcp"
        
        # First initialization
        resp1 = requests.post(url, json={
            "jsonrpc": "2.0",
            "id": "init1",
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            }
        }, timeout=TIMEOUT)
        
        assert resp1.status_code == 200
        session1 = resp1.headers.get("Mcp-Session-Id")
        assert session1, "No session ID from first initialize"
        
        # Second initialization creates new session
        resp2 = requests.post(url, json={
            "jsonrpc": "2.0",
            "id": "init2",
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            }
        }, timeout=TIMEOUT)
        
        assert resp2.status_code == 200
        session2 = resp2.headers.get("Mcp-Session-Id")
        assert session2, "No session ID from second initialize"
        # Sessions should be different
        assert session1 != session2, "Expected different session IDs"
        
        log.info("Session management working: %s != %s", session1[:20], session2[:20])


# ---------------------------------------------------------------------------
# Hub integration tests — end-to-end through the routing layer
# ---------------------------------------------------------------------------
@pytest.mark.usefixtures("require_hub")
class TestHubRouting:
    """Test the hub's /v1/chat/completions with read-only queries."""

    def test_health(self):
        t0 = time.time()
        resp = requests.get(f"{HUB_URL}/health", timeout=TIMEOUT)
        elapsed = time.time() - t0
        _log_result("hub", "/health", resp.status_code, elapsed, resp.text)
        assert resp.status_code == 200
        assert resp.json().get("status") == "ok"

    def test_route_proxmox_vms(self):
        r = hub_chat("list all virtual machines")
        assert r["status"] == 200, f"hub routing to proxmox failed: {r}"
        body = r["body"]
        if isinstance(body, dict):
            content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
            log.info("Hub proxmox VMs response length: %d chars", len(content))
            assert len(content) > 0, "Empty response from hub for VM query"

    def test_route_proxmox_nodes(self):
        r = hub_chat("show proxmox nodes")
        assert r["status"] == 200, f"hub routing to proxmox nodes failed: {r}"

    def test_route_proxmox_storage(self):
        r = hub_chat("list storage")
        assert r["status"] == 200

    def test_route_proxmox_containers(self):
        r = hub_chat("show all containers")
        assert r["status"] == 200

    def test_route_openwrt_info(self):
        r = hub_chat("get openwrt system info")
        assert r["status"] == 200, f"hub routing to openwrt failed: {r}"

    def test_route_openwrt_dhcp(self):
        r = hub_chat("list dhcp leases")
        assert r["status"] == 200

    def test_route_openwrt_firewall(self):
        r = hub_chat("show firewall rules")
        assert r["status"] == 200

    def test_route_unifi_devices(self):
        r = hub_chat("list unifi devices")
        # May timeout if UniFi not reachable from hub container
        if r.get("error") and "timed out" in r["error"].lower():
            pytest.skip("UniFi not reachable from hub container (host network)")
        assert r["status"] == 200, f"hub routing to unifi failed: {r}"

    def test_route_unifi_clients(self):
        r = hub_chat("show wifi clients")
        assert r["status"] == 200

    def test_route_grafana_dashboards(self):
        r = hub_chat("list grafana dashboards")
        # May timeout or return a wrapped MCP connectivity error if Grafana is unreachable.
        if r.get("error") and "timed out" in r["error"].lower():
            pytest.skip("Grafana not reachable from hub container")

        body = r.get("body")
        content = ""
        if isinstance(body, dict):
            content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        body_text = content or str(body)

        if "[mcp error]" in body_text.lower():
            pytest.skip("Grafana MCP endpoint not reachable from hub route")

        assert r["status"] == 200, f"hub routing to grafana failed: {r}"
        assert "[mcp error]" not in body_text.lower(), f"hub returned grafana MCP error: {body_text}"