import os
import requests
from typing import List, Dict

BRAVE_API_KEY = os.getenv("BRAVE_API_KEY")
BRAVE_URL = "https://api.search.brave.com/res/v1/web/search"

def brave_search(query: str, count: int = 5) -> List[Dict]:
    if not BRAVE_API_KEY:
        return []

    headers = {
        "X-Subscription-Token": BRAVE_API_KEY,
        "Accept": "application/json",
    }
    params = {
        "q": query,
        "count": count,
    }

    try:
        r = requests.get(BRAVE_URL, headers=headers, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    results = []
    for item in data.get("web", {}).get("results", []):
        results.append({
            "engine": "brave",
            "title": item.get("title"),
            "url": item.get("url"),
            "snippet": item.get("description"),
        })
    return results

