import hashlib
import json


def hash_input(data: str | dict, algorithm: str = "sha256") -> str:
    if isinstance(data, dict):
        data = json.dumps(data, sort_keys=True)
    digest = hashlib.new(algorithm, data.encode()).hexdigest()
    return f"{algorithm}:{digest}"


def hash_event(event: dict) -> str:
    filtered = {k: v for k, v in event.items() if k != "event_hash"}
    serialized = json.dumps(filtered, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode()).hexdigest()
