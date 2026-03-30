import json
from typing import List, Dict, Any
import requests
from requests.exceptions import RequestException, Timeout, ConnectionError

from .logger import get_logger

log = get_logger(__name__)


class LLMClient:
    def __init__(self, endpoint: str, model: str, timeout: int = 180):
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._resolved_model: str | None = None
        log.info(f"LLMClient initialized with endpoint: {self.endpoint}, model: {self.model}, timeout: {self.timeout}s")

    def _resolve_model(self) -> str:
        configured = (self.model or "").strip()
        if configured and configured.lower() not in {"lmstudio", "auto", "default"}:
            return configured

        if self._resolved_model:
            return self._resolved_model

        models_url = f"{self.endpoint}/v1/models"
        try:
            resp = requests.get(models_url, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            model_list = data.get("data", []) if isinstance(data, dict) else []
            first_id = next((m.get("id") for m in model_list if isinstance(m, dict) and m.get("id")), None)
            if first_id:
                self._resolved_model = str(first_id)
                log.info("Resolved LLM model '%s' -> '%s' via %s", configured or "<empty>", self._resolved_model, models_url)
                return self._resolved_model
        except Exception as e:
            log.warning("Could not auto-resolve model from %s: %s", models_url, e)

        return configured or "lmstudio"

    def chat(self, messages: List[Dict[str, Any]]) -> str:
        url = f"{self.endpoint}/v1/chat/completions"
        model = self._resolve_model()
        payload = {
            "model": model,
            "messages": messages,
        }
        log.info("LLM CALL → %s", url)
        
        try:
            r = requests.post(url, json=payload, timeout=self.timeout)
            log.debug(f"LLM Response status: {r.status_code}")
            r.raise_for_status()
            data = r.json()
            log.debug(f"LLM Response data: {data}")

            try:
                return data["choices"][0]["message"]["content"]
            except Exception:
                pass

            try:
                return data["choices"][0]["text"]
            except Exception:
                pass

            return json.dumps(data)
        except ConnectionError as e:
            log.error(f"Connection error to LLM at {url}: {e}")
            raise
        except Timeout as e:
            log.error(f"Timeout connecting to LLM at {url}: {e}")
            raise
        except RequestException as e:
            log.error(f"Request error to LLM at {url}: {e}")
            raise