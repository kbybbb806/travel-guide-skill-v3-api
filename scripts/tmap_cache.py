#!/usr/bin/env python3
"""Atomic JSON cache and network guard for Tencent Map requests."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


class CacheMissError(RuntimeError):
    pass


class RequestLimitError(RuntimeError):
    pass


class CachedTmapClient:
    METHODS = {"poi_search", "poi_detail", "regeocoder", "direction", "weather"}

    def __init__(self, client: Any, cache_path: str | Path, allow_network: bool = False, limits: dict[str, int] | None = None):
        self.client = client
        self.cache_path = Path(cache_path)
        self.allow_network = allow_network
        self.limits = dict(limits or {})
        self.counts = {method: 0 for method in self.METHODS}
        self.cache = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.cache_path.exists():
            return {"version": 1, "entries": {}}
        return json.loads(self.cache_path.read_text(encoding="utf-8"))

    def _save(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(prefix=self.cache_path.name, suffix=".tmp", dir=self.cache_path.parent)
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(self.cache, stream, ensure_ascii=False, indent=2, sort_keys=True)
                stream.write("\n")
            os.replace(temporary, self.cache_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _key(method: str, params: dict[str, Any]) -> str:
        packed = json.dumps({"method": method, "params": params}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(packed.encode("utf-8")).hexdigest()

    def _call(self, method: str, **params: Any) -> Any:
        if method not in self.METHODS:
            raise ValueError(f"不支持的腾讯地图方法：{method}")
        key = self._key(method, params)
        entries = self.cache.setdefault("entries", {})
        if key in entries:
            return entries[key]["response"]
        if not self.allow_network:
            raise CacheMissError(f"缓存未命中且网络调用未启用：{method}")
        limit = self.limits.get(method)
        if limit is not None and self.counts[method] >= limit:
            raise RequestLimitError(f"{method} 已达到本次运行上限 {limit}")
        self.counts[method] += 1
        response = getattr(self.client, method)(**params)
        entries[key] = {"method": method, "params": params, "response": response}
        self._save()
        return response

    def poi_search(self, **params: Any) -> Any:
        return self._call("poi_search", **params)

    def poi_detail(self, **params: Any) -> Any:
        return self._call("poi_detail", **params)

    def regeocoder(self, **params: Any) -> Any:
        return self._call("regeocoder", **params)

    def direction(self, **params: Any) -> Any:
        return self._call("direction", **params)

    def weather(self, **params: Any) -> Any:
        return self._call("weather", **params)
