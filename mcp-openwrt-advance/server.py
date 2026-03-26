import os
import sys
import json
import paramiko
import requests

# ---------------------------------------------------------
# Load environment variables
# ---------------------------------------------------------
OPENWRT_HOST = os.getenv("OPENWRT_HOST")
SSH_USER = os.getenv("OPENWRT_SSH_USER", "root")
SSH_PASSWORD = os.getenv("OPENWRT_SSH_PASSWORD")
RPC_USER = os.getenv("OPENWRT_RPC_USERNAME", "root")
RPC_PASSWORD = os.getenv("OPENWRT_RPC_PASSWORD")

RPC_URL = f"http://{OPENWRT_HOST}/cgi-bin/luci/rpc"


# ---------------------------------------------------------
# SSH helper
# ---------------------------------------------------------
def ssh_run(cmd: str):
    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            OPENWRT_HOST,
            username=SSH_USER,
            password=SSH_PASSWORD,
            timeout=10
        )
        stdin, stdout, stderr = client.exec_command(cmd)
        out = stdout.read().decode()
        err = stderr.read().decode()
        client.close()
        return {"stdout": out, "stderr": err}
    except Exception as e:
        return {"error": f"SSH error: {e}"}


# ---------------------------------------------------------
# RPCD helper
# ---------------------------------------------------------
def rpc_call(namespace: str, method: str, params=None):
    if params is None:
        params = []

    try:
        payload = {
            "id": 1,
            "method": method,
            "params": params
        }
        url = f"{RPC_URL}/{namespace}"
        r = requests.post(url, auth=(RPC_USER, RPC_PASSWORD), json=payload, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": f"RPC error: {e}"}


# ---------------------------------------------------------
# System
# ---------------------------------------------------------
def get_system_info():
    return rpc_call("system", "info")

def get_uptime():
    return rpc_call("system", "uptime")

def get_load():
    return rpc_call("system", "load")


# ---------------------------------------------------------
# Network
# ---------------------------------------------------------
def list_interfaces():
    return rpc_call("network", "get_interfaces")

def get_interface(name: str):
    return rpc_call("network", "get_interface", [name])

def restart_interface(name: str):
    return ssh_run(f"/etc/init.d/network restart {name}")


# ---------------------------------------------------------
# WiFi
# ---------------------------------------------------------
def list_wifi():
    return ssh_run("wifi status")

def enable_wifi():
    return ssh_run("wifi up")

def disable_wifi():
    return ssh_run("wifi down")


# ---------------------------------------------------------
# Firewall
# ---------------------------------------------------------
def list_firewall_rules():
    return ssh_run("iptables -L -v -n")


# ---------------------------------------------------------
# Packages
# ---------------------------------------------------------
def list_installed_packages():
    return ssh_run("opkg list-installed")

def install_package(name: str):
    return ssh_run(f"opkg update && opkg install {name}")

def remove_package(name: str):
    return ssh_run(f"opkg remove {name}")


# ---------------------------------------------------------
# UCI
# ---------------------------------------------------------
def uci_get(path: str):
    return ssh_run(f"uci get {path}")

def uci_set(path: str, value: str):
    return ssh_run(f"uci set {path}='{value}'")

def uci_commit():
    return ssh_run("uci commit")


# ---------------------------------------------------------
# Raw command passthrough
# ---------------------------------------------------------
def run_command(cmd: str):
    return ssh_run(cmd)


# ---------------------------------------------------------
# Method map
# ---------------------------------------------------------
METHODS = {
    "get_system_info": get_system_info,
    "get_uptime": get_uptime,
    "get_load": get_load,
    "list_interfaces": list_interfaces,
    "get_interface": get_interface,
    "restart_interface": restart_interface,
    "list_wifi": list_wifi,
    "enable_wifi": enable_wifi,
    "disable_wifi": disable_wifi,
    "list_firewall_rules": list_firewall_rules,
    "list_installed_packages": list_installed_packages,
    "install_package": install_package,
    "remove_package": remove_package,
    "uci_get": uci_get,
    "uci_set": uci_set,
    "uci_commit": uci_commit,
    "run_command": run_command,
}


# ---------------------------------------------------------
# Persistent MCP loop
# ---------------------------------------------------------
def main():
    while True:
        line = sys.stdin.readline()
        if not line:
            # stdin closed — keep waiting instead of exiting
            continue

        try:
            req = json.loads(line)
            method = req.get("method")
            params = req.get("params", {})

            if method not in METHODS:
                print(json.dumps({"error": f"Unknown method: {method}"}), flush=True)
                continue

            result = METHODS[method](**params)
            print(json.dumps(result), flush=True)

        except Exception as e:
            print(json.dumps({"error": str(e)}), flush=True)


if __name__ == "__main__":
    main()
