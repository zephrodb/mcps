import json
from typing import List, Dict, Any
import requests

from .logger import get_logger

log = get_logger(__name__)


class LLMClient:
    def __init__(self, endpoint: str, model: str):
        self.endpoint = endpoint.rstrip("/")
        self.model = model

    def chat(self, messages: List[Dict[str, Any]]) -> str:
        url = f"{self.endpoint}/v1/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
        }
        log.info("LLM CALL → %s", url)
        r = requests.post(url, json=payload, timeout=600)
        r.raise_for_status()
        data = r.json()

        try:
            return data["choices"][0]["message"]["content"]
        except Exception:
            pass

        try:
            return data["choices"][0]["text"]
        except Exception:
            pass

        return json.dumps(data)