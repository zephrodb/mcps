import requests
from typing import List, Dict

GH_API = "https://api.github.com/search/code"

def github_search(query: str, limit: int = 3) -> List[Dict]:
    try:
        params = {
            "q": query,
            "per_page": limit,
        }
        r = requests.get(GH_API, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    results = []
    for item in data.get("items", []):
        repo = item.get("repository", {}).get("full_name")
        path = item.get("path")
        html_url = item.get("html_url")
        results.append({
            "engine": "github",
            "title": f"{repo}/{path}",
            "url": html_url,
            "snippet": f"GitHub code search match in {repo}/{path}",
        })
    return results
