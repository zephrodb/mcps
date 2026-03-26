from typing import List, Dict

def summarize(results: List[Dict], original_query: str) -> Dict:
    if not results:
        return {
            "summary": "No relevant results were found.",
            "key_points": [],
            "recommended_actions": [],
            "sources": [],
            "confidence": 0.0,
        }

    sources = []
    key_points = []
    vendor_hits = []
    generic_hits = []

    for r in results:
        url = r.get("url")
        title = r.get("title") or ""
        snippet = r.get("snippet") or r.get("description") or ""
        engine = r.get("engine", "unknown")

        if not url:
            continue

        sources.append({
            "title": title,
            "url": url,
            "engine": engine,
        })

        point = f"[{engine}] {title} — {snippet[:200]}"
        key_points.append(point)

        if any(s in url for s in ["openwrt.org", "pve.proxmox.com", "ui.com", "grafana.com"]):
            vendor_hits.append(r)
        else:
            generic_hits.append(r)

    summary_parts = []
    summary_parts.append(
        f"This is a technical summary for the query: '{original_query}'. "
        f"{len(results)} relevant results were aggregated from multiple engines."
    )

    if vendor_hits:
        summary_parts.append(
            f"{len(vendor_hits)} results came from official vendor documentation "
            f"(OpenWrt, Proxmox, UniFi, Grafana)."
        )
    if generic_hits:
        summary_parts.append(
            f"{len(generic_hits)} results came from community or general sources "
            f"(StackOverflow, GitHub, general web)."
        )

    recommended_actions = []

    q_lower = original_query.lower()
    if any(k in q_lower for k in ["latency", "bufferbloat", "sqm", "wan"]):
        recommended_actions.extend([
            "Enable SQM (Smart Queue Management) on the WAN interface if not already enabled.",
            "Set SQM bandwidth to approximately 90–95% of your measured upload/download speeds.",
            "Use the 'cake' qdisc with a 'piece_of_cake' or 'layer_cake' preset for typical home links.",
            "Capture 24h latency metrics in Grafana to confirm the pattern and validate improvements.",
        ])

    if "qm agent timeout" in q_lower or "proxmox" in q_lower:
        recommended_actions.extend([
            "Verify that the QEMU guest agent is installed and running inside the VM.",
            "Ensure the Proxmox guest agent option is enabled for the VM in the Proxmox UI.",
            "Check Proxmox logs for repeated agent timeout messages and correlate with VM load.",
        ])

    if "unifi" in q_lower or "ap" in q_lower:
        recommended_actions.extend([
            "Check UniFi controller logs for adoption loops or disconnect reasons.",
            "Verify AP firmware is up to date and consistent across the site.",
            "Inspect channel utilization and interference using UniFi RF metrics.",
        ])

    if "grafana" in q_lower or "loki" in q_lower:
        recommended_actions.extend([
            "Review Grafana and Loki release notes for breaking changes or known issues.",
            "Validate datasource configuration and query syntax in Grafana.",
            "Check Loki ingestion and retention settings for performance bottlenecks.",
        ])

    if not recommended_actions:
        recommended_actions.append(
            "Review the linked sources below and apply the most relevant configuration or troubleshooting steps to your environment."
        )

    confidence = 0.7
    if vendor_hits:
        confidence += 0.15
    if len(results) > 10:
        confidence += 0.05
    confidence = min(confidence, 0.95)

    return {
        "summary": " ".join(summary_parts),
        "key_points": key_points[:15],
        "recommended_actions": recommended_actions[:10],
        "sources": sources[:20],
        "confidence": confidence,
    }
