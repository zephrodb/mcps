import requests
from typing import List, Dict

WIKI_API = "https://en.wikipedia.org/w/api.php"

def wikipedia_search(query: str, limit: int = 3) -> List[Dict]:
    try:
        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": limit,
        }
        r = requests.get(WIKI_API, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    results = []
    for item in data.get("query", {}).get("search", []):
        title = item.get("title")
        snippet = item.get("snippet", "").replace("<span class=\"searchmatch\">", "").replace("</span>", "")
        url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
        results.append({
            "engine": "wikipedia",
            "title": title,
            "url": url,
            "snippet": snippet,
        })
    return results
