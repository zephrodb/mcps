import requests
from typing import List, Dict

SO_API = "https://api.stackexchange.com/2.3/search/advanced"

def stackoverflow_search(query: str, limit: int = 3) -> List[Dict]:
    try:
        params = {
            "order": "desc",
            "sort": "relevance",
            "q": query,
            "site": "stackoverflow",
            "pagesize": limit,
        }
        r = requests.get(SO_API, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    results = []
    for item in data.get("items", []):
        results.append({
            "engine": "stackoverflow",
            "title": item.get("title"),
            "url": item.get("link"),
            "snippet": f"Score: {item.get('score')} | Answers: {item.get('answer_count')}",
        })
    return results
