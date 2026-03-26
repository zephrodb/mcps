import os
import sys
import json
import requests

BRAVE_KEY_ID = os.getenv("BRAVE_KEY_ID")
BRAVE_API_KEY = os.getenv("BRAVE_API_KEY")

BRAVE_URL = "https://api.search.brave.com/res/v1/web/search"

def search_web(query: str):
    try:
        headers = {
            "X-Subscription-Token": BRAVE_API_KEY,
            "Accept": "application/json"
        }
        params = {
            "q": query,
            "count": 5
        }
        r = requests.get(BRAVE_URL, headers=headers, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()

        results = []
        for item in data.get("web", {}).get("results", []):
            results.append({
                "title": item.get("title"),
                "url": item.get("url"),
                "description": item.get("description")
            })

        return {"results": results}

    except Exception as e:
        return {"error": str(e)}

METHODS = {
    "search_web": search_web
}

def main():
    while True:
        line = sys.stdin.readline()
        if not line:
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
