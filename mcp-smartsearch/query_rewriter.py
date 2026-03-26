import re

def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())

def generate_variants(query: str) -> list[dict]:
    q = normalize(query).lower()
    variants: list[dict] = []

    variants.append({"query": q, "tag": "original"})

    if "latency" in q or "ping" in q:
        variants.append({"query": f"{q} bufferbloat", "tag": "bufferbloat"})
        variants.append({"query": f"{q} sqm openwrt", "tag": "sqm_openwrt"})

    if "proxmox" in q or "vm" in q or "qemu" in q:
        variants.append({"query": f"{q} proxmox", "tag": "proxmox"})
        variants.append({"query": f"{q} qm agent timeout", "tag": "qm_agent"})

    if "unifi" in q or "ap" in q or "wifi" in q:
        variants.append({"query": f"{q} unifi", "tag": "unifi"})
        variants.append({"query": f"{q} adoption loop", "tag": "unifi_adoption"})

    if "grafana" in q or "loki" in q or "prometheus" in q:
        variants.append({"query": f"{q} grafana docs", "tag": "grafana_docs"})
        variants.append({"query": f"{q} loki troubleshooting", "tag": "loki_troubleshooting"})

    if "openwrt" in q or "router" in q or "sqm" in q:
        variants.append({"query": f"{q} site:openwrt.org", "tag": "openwrt_docs"})

    if "proxmox" in q:
        variants.append({"query": f"{q} site:pve.proxmox.com", "tag": "proxmox_docs"})

    if "unifi" in q:
        variants.append({"query": f"{q} site:ui.com", "tag": "unifi_docs"})

    if "grafana" in q or "loki" in q:
        variants.append({"query": f"{q} site:grafana.com", "tag": "grafana_docs"})

    seen = set()
    deduped = []
    for v in variants:
        key = v["query"]
        if key not in seen:
            seen.add(key)
            deduped.append(v)

    return deduped
