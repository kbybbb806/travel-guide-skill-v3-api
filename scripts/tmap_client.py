#!/usr/bin/env python3
"""Minimal Tencent Location Service WebService client without embedded credentials."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen


class TmapClient:
    BASE_URL = "https://apis.map.qq.com"

    def __init__(self, key: str | None = None, timeout: int = 20):
        self.key = key or os.environ.get("TMAP_KEY")
        if not self.key:
            raise ValueError("必须通过 key 参数或 TMAP_KEY 环境变量提供腾讯地图 WebService Key")
        self.timeout = timeout

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        query = dict(params)
        query["key"] = self.key
        url = f"{self.BASE_URL}{path}?{urlencode(query)}"
        with urlopen(url, timeout=self.timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if payload.get("status") != 0:
            raise RuntimeError(f"腾讯地图接口失败：status={payload.get('status')} message={payload.get('message', '')}")
        return payload

    def poi_search(self, keyword: str, boundary: str, page_size: int = 20, page_index: int = 1) -> dict[str, Any]:
        return self._get("/ws/place/v1/search", {"keyword": keyword, "boundary": boundary, "page_size": page_size, "page_index": page_index})

    def poi_detail(self, poi_id: str) -> dict[str, Any]:
        return self._get("/ws/place/v1/detail", {"id": poi_id})

    def regeocoder(self, location: str) -> dict[str, Any]:
        return self._get("/ws/geocoder/v1/", {"location": location, "get_poi": 1})

    def direction(self, mode: str, from_coord: str, to_coord: str, **options: Any) -> dict[str, Any]:
        allowed = {"walking", "bicycling", "transit", "driving"}
        if mode not in allowed:
            raise ValueError(f"路线 mode 必须是 {sorted(allowed)} 之一")
        params = {"from": from_coord, "to": to_coord, **options}
        return self._get(f"/ws/direction/v1/{mode}/", params)

    def weather(self, adcode: str, weather_type: str = "forecast_24h") -> dict[str, Any]:
        return self._get("/ws/weather/v1/", {"adcode": adcode, "type": weather_type})
