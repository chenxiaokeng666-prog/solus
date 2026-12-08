"""Model-blind secrets. The model only ever sees a name, written in a tool
argument as {{secret:NAME}}. The code swaps in the value at the last moment,
and only on a host the secret is allowed for. Values never go into prompts,
tool results, traces or logs: results are scrubbed of them.

data/secrets.json (mode 0600): {"NAME": {"value": "...", "hosts": ["example.com"]}}
"""
from __future__ import annotations

import json
import os
import re

from . import netpolicy

_PH = re.compile(r"\{\{\s*secret:([A-Za-z0-9_.-]+)\s*\}\}")
_path = ""
_cache: dict = {}


def configure(data_dir: str) -> None:
    global _path, _cache
    _path = os.path.join(data_dir, "secrets.json")
    _cache = {}


def _load() -> dict:
    global _cache
    if not _cache and _path and os.path.exists(_path):
        try:
            _cache = json.load(open(_path)) or {}
        except (OSError, ValueError):
            _cache = {}
    return _cache


def names() -> list[str]:
    return sorted(_load())


class SecretError(Exception):
    pass


def has_placeholder(text) -> bool:
    return isinstance(text, str) and bool(_PH.search(text))


def resolve(text, url: str):
    """Replace placeholders with values for this page. Raises SecretError
    (a message safe to show the model) when unknown or not allowed here."""
    if not isinstance(text, str) or not _PH.search(text):
        return text
    host = netpolicy.host_of(url)
    store = _load()

    def sub(m):
        name = m.group(1)
        ent = store.get(name)
        if not isinstance(ent, dict) or "value" not in ent:
            raise SecretError(f"no secret named {name}")
        hosts = [h.lower().lstrip("*.") for h in ent.get("hosts") or []]
        if not hosts or not any(host == h or host.endswith("." + h)
                                for h in hosts):
            raise SecretError(f"secret {name} is not allowed on this site")
        return str(ent["value"])
    return _PH.sub(sub, text)


def scrub(text: str) -> str:
    """Remove any stored secret value from text."""
    if not isinstance(text, str):
        return text
    for ent in _load().values():
        v = str(ent.get("value", "")) if isinstance(ent, dict) else ""
        if len(v) >= 4 and v in text:
            text = text.replace(v, "[secret]")
    return text


def _write(store: dict) -> None:
    global _cache
    if not _path:
        raise SecretError("no data directory")
    os.makedirs(os.path.dirname(_path) or ".", exist_ok=True)
    tmp = _path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(store, f)
    os.replace(tmp, _path)
    os.chmod(_path, 0o600)
    _cache = store


def save(name: str, value: str, hosts: list) -> None:
    """Write-only: the value is stored, never returned by any call."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", name or ""):
        raise SecretError("bad name")
    hosts = [str(h).strip().lower().lstrip("*.") for h in hosts or []
             if str(h).strip()]
    if not hosts:
        raise SecretError("list at least one host")
    if not isinstance(value, str) or not value:
        raise SecretError("empty value")
    store = dict(_load())
    store[name] = {"value": value, "hosts": hosts}
    _write(store)


def delete(name: str) -> bool:
    store = dict(_load())
    if name not in store:
        return False
    del store[name]
    _write(store)
    return True


def listing() -> list[dict]:
    """Names and hosts only."""
    return [{"name": n, "hosts": list(e.get("hosts") or [])}
            for n, e in sorted(_load().items()) if isinstance(e, dict)]
