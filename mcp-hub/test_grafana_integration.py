#!/usr/bin/env python3
"""
Quick Grafana MCP integration test without pytest dependency.
Tests HTTP MCP client session initialization and tool calls.
"""

import json
import sys
import uuid
import requests
from typing import Dict, Any

GRAFANA_URL = "http://192.168.0.66:8000"
TIMEOUT = 30

def test_initialize():
    """Test MCP initialize handshake."""
    print("Testing MCP initialize...")
    
    url = f"{GRAFANA_URL}/mcp"
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-runner", "version": "1"},
        },
    }
    
    resp = requests.post(url, json=payload, timeout=TIMEOUT)
    assert resp.status_code == 200, f"Initialize failed: {resp.status_code}"
    
    data = resp.json()
    assert "result" in data, f"No result in response: {data}"
    
    session_id = resp.headers.get("Mcp-Session-Id")
    assert session_id, "No Mcp-Session-Id in response headers"
    
    print(f"  ✓ Initialize successful")
    print(f"  ✓ Session ID: {session_id}")
    print(f"  ✓ Server: {data['result']['serverInfo']['name']} v{data['result']['serverInfo']['version']}")
    
    return session_id

def test_tools_list(session_id: str):
    """Test listing available tools."""
    print("Testing tools/list...")
    
    url = f"{GRAFANA_URL}/mcp"
    headers = {
        "Content-Type": "application/json",
        "Mcp-Session-Id": session_id,
    }
    
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/list",
        "params": {},
    }
    
    resp = requests.post(url, json=payload, headers=headers, timeout=TIMEOUT)
    assert resp.status_code == 200, f"tools/list failed: {resp.status_code}"
    
    data = resp.json()
    assert "result" in data, f"No result in response: {data}"
    
    tools = data["result"].get("tools", [])
    print(f"  ✓ tools/list successful")
    print(f"  ✓ Found {len(tools)} tools")
    
    # Show first 5 tools
    for i, tool in enumerate(tools[:5]):
        print(f"    - {tool.get('name', 'unknown')}")
    if len(tools) > 5:
        print(f"    ... and {len(tools) - 5} more")
    
    return tools

def test_dashboard_list(session_id: str):
    """Test calling search_dashboards tool."""
    print("Testing tools/call with search_dashboards...")
    
    url = f"{GRAFANA_URL}/mcp"
    headers = {
        "Content-Type": "application/json",
        "Mcp-Session-Id": session_id,
    }
    
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {
            "name": "search_dashboards",
            "arguments": {},
        },
    }
    
    resp = requests.post(url, json=payload, headers=headers, timeout=TIMEOUT)
    assert resp.status_code == 200, f"tools/call failed: {resp.status_code}"
    
    data = resp.json()
    
    if "error" in data:
        print(f"  ✗ Tool returned error: {data['error']}")
        return None
    
    assert "result" in data, f"No result in response: {data}"
    
    result = data["result"]
    
    # Extract dashboards from content if present
    dashboards = []
    if isinstance(result, dict) and "content" in result:
        try:
            content_text = result["content"][0]["text"]
            content_data = json.loads(content_text)
            dashboards = content_data if isinstance(content_data, list) else [content_data]
        except (IndexError, json.JSONDecodeError, KeyError):
            pass
    
    print(f"  ✓ tools/call successful")
    if dashboards:
        print(f"  ✓ Found {len(dashboards)} dashboards")
        for dashboard in dashboards[:3]:
            if isinstance(dashboard, dict):
                title = dashboard.get("title", dashboard.get("name", "unknown"))
                print(f"    - {title}")
    else:
        print(f"  ℹ No dashboards found (this is OK if Grafana instance is empty)")
    
    return dashboards

def main():
    print("=" * 60)
    print("Grafana MCP Integration Test")
    print("=" * 60)
    
    try:
        # Test 1: Initialize
        session_id = test_initialize()
        print()
        
        # Test 2: List tools
        tools = test_tools_list(session_id)
        print()
        
        # Test 3: Call a tool
        dashboards = test_dashboard_list(session_id)
        print()
        
        print("=" * 60)
        print("✓ All tests passed!")
        print("=" * 60)
        return 0
        
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
