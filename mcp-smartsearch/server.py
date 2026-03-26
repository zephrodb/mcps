from flask import Flask, request, jsonify
from typing import Dict, Any, List

from query_rewriter import generate_variants
from summarizer import summarize
from cache import get as cache_get, set as cache_set
from engines import brave_search, wikipedia_search, stackoverflow_search, github_search

app = Flask(__name__)

def run_engines(variants: List[Dict]) -> List[Dict]:
    all_results: List[Dict] = []

    for v in variants:
        q = v["query"]
        tag = v["tag"]

        # Brave primary
        all_results.extend(brave_search(q, count=5))

        # Vendor-doc biased queries via Brave
        if tag in ["openwrt_docs", "proxmox_docs", "unifi_docs", "grafana_docs"]:
            all_results.extend(brave_search(q, count=5))

        # Wikipedia for conceptual queries
        all_results.extend(wikipedia_search(q, limit=2))

        # StackOverflow for troubleshooting
        all_results.extend(stackoverflow_search(q, limit=2))

        # GitHub for code/config examples
        all_results.extend(github_search(q, limit=2))

    seen_urls = set()
    deduped = []
    for r in all_results:
        url = r.get("url")
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        deduped.append(r)

    return deduped

@app.route("/mcp", methods=["POST"])
def mcp():
    """
    MCP-style endpoint:
    {
      "method": "smart_search",
      "params": { "query": "..." }
    }
    """
    data = request.get_json(force=True, silent=True) or {}
    method = data.get("method")
    params = data.get("params", {})

    if method != "smart_search":
        return jsonify({"error": f"Unknown method: {method}"}), 400

    query = params.get("query")
    if not query or not isinstance(query, str):
        return jsonify({"error": "Missing or invalid 'query' parameter"}), 400

    cache_key = f"smart_search::{query.strip().lower()}"
    cached = cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)

    variants = generate_variants(query)
    results = run_engines(variants)
    summary = summarize(results, query)

    response = {
        "query": query,
        "variants": variants,
        "summary": summary["summary"],
        "key_points": summary["key_points"],
        "recommended_actions": summary["recommended_actions"],
        "sources": summary["sources"],
        "confidence": summary["confidence"],
    }

    cache_set(cache_key, response)
    return jsonify(response)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9000)
