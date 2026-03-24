import os
import sys
import json
from proxmoxer import ProxmoxAPI

# Load environment variables
HOST = os.getenv("PROXMOX_HOST")
USER = os.getenv("PROXMOX_USER")
TOKEN_ID = os.getenv("PROXMOX_TOKEN_ID")
TOKEN_SECRET = os.getenv("PROXMOX_TOKEN_SECRET")

proxmox = ProxmoxAPI(
    HOST,
    user=USER,
    token_name=TOKEN_ID,
    token_value=TOKEN_SECRET,
    verify_ssl=False
)

def list_vms():
    return proxmox.cluster.resources.get(type="vm")

def get_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.current.get()

def start_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.start.post()

def stop_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.stop.post()

def reboot_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.reboot.post()

def list_nodes():
    return proxmox.nodes.get()

def get_node_status(node):
    return proxmox.nodes(node).status.get()

def list_storage():
    return proxmox.storage.get()

def get_storage(storage):
    return proxmox.storage(storage).get()

def list_pools():
    return proxmox.pools.get()

def get_pool(pool):
    return proxmox.pools(pool).get()

def list_templates():
    return proxmox.cluster.resources.get(type="template")

def get_cluster_status():
    return proxmox.cluster.status.get()

METHODS = {
    "list_vms": list_vms,
    "get_vm": get_vm,
    "start_vm": start_vm,
    "stop_vm": stop_vm,
    "reboot_vm": reboot_vm,
    "list_nodes": list_nodes,
    "get_node_status": get_node_status,
    "list_storage": list_storage,
    "get_storage": get_storage,
    "list_pools": list_pools,
    "get_pool": get_pool,
    "list_templates": list_templates,
    "get_cluster_status": get_cluster_status,
}

# Main loop for router → MCP communication
for line in sys.stdin:
    try:
        req = json.loads(line)
        method = req["method"]
        params = req.get("params", {})

        if method not in METHODS:
            print(json.dumps({"error": f"Unknown method: {method}"}))
            continue

        result = METHODS[method](**params)
        print(json.dumps(result))

    except Exception as e:
        print(json.dumps({"error": str(e)}))
import os
import sys
import json
from proxmoxer import ProxmoxAPI

# Load environment variables
HOST = os.getenv("PROXMOX_HOST")
USER = os.getenv("PROXMOX_USER")
TOKEN_ID = os.getenv("PROXMOX_TOKEN_ID")
TOKEN_SECRET = os.getenv("PROXMOX_TOKEN_SECRET")

proxmox = ProxmoxAPI(
    HOST,
    user=USER,
    token_name=TOKEN_ID,
    token_value=TOKEN_SECRET,
    verify_ssl=False
)

def list_vms():
    return proxmox.cluster.resources.get(type="vm")

def get_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.current.get()

def start_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.start.post()

def stop_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.stop.post()

def reboot_vm(vm_id):
    node, vm = vm_id.split("/")
    return proxmox.nodes(node).qemu(vm).status.reboot.post()

def list_nodes():
    return proxmox.nodes.get()

def get_node_status(node):
    return proxmox.nodes(node).status.get()

def list_storage():
    return proxmox.storage.get()

def get_storage(storage):
    return proxmox.storage(storage).get()

def list_pools():
    return proxmox.pools.get()

def get_pool(pool):
    return proxmox.pools(pool).get()

def list_templates():
    return proxmox.cluster.resources.get(type="template")

def get_cluster_status():
    return proxmox.cluster.status.get()

METHODS = {
    "list_vms": list_vms,
    "get_vm": get_vm,
    "start_vm": start_vm,
    "stop_vm": stop_vm,
    "reboot_vm": reboot_vm,
    "list_nodes": list_nodes,
    "get_node_status": get_node_status,
    "list_storage": list_storage,
    "get_storage": get_storage,
    "list_pools": list_pools,
    "get_pool": get_pool,
    "list_templates": list_templates,
    "get_cluster_status": get_cluster_status,
}

# Main loop for router → MCP communication
for line in sys.stdin:
    try:
        req = json.loads(line)
        method = req["method"]
        params = req.get("params", {})

        if method not in METHODS:
            print(json.dumps({"error": f"Unknown method: {method}"}))
            continue

        result = METHODS[method](**params)
        print(json.dumps(result))

    except Exception as e:
        print(json.dumps({"error": str(e)}))
