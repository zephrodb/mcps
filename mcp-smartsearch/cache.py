import time
from typing import Any, Dict, Tuple

TTL_SECONDS = 24 * 60 * 60

_cache: Dict[str, Tuple[float, Any]] = {}

def get(key: str):
    now = time.time()
    entry = _cache.get(key)
    if not entry:
        return None
    ts, value = entry
    if now - ts > TTL_SECONDS:
        _cache.pop(key, None)
        return None
    return value

def set(key: str, value: Any):
    _cache[key] = (time.time(), value)
