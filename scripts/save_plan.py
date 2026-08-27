#!/usr/bin/env python3
"""Validate and explicitly save a V3 travel plan to a caller-supplied API."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from validate_guide import validate_plan


def build_request(plan: dict[str, Any], endpoint: str, token: str) -> Request:
    parsed = urlparse(endpoint)
    if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("数据库接口必须使用 HTTPS；仅本机调试地址可使用 HTTP")
    body = json.dumps(plan, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
            "Idempotency-Key": plan["planId"],
        },
    )


def save_plan(plan: dict[str, Any], endpoint: str | None, token: str | None, commit: bool = False) -> dict[str, Any]:
    errors = validate_plan(plan)
    if errors:
        raise ValueError("旅行计划校验失败：\n- " + "\n- ".join(errors))
    if not commit:
        return {"status": "validated", "planId": plan["planId"]}
    if not endpoint:
        raise ValueError("写入数据库前必须提供完整接口地址：--endpoint 或 TRAVEL_PLAN_API_URL")
    if not token:
        raise ValueError("写入数据库前必须在指定环境变量中提供访问令牌")
    request = build_request(plan, endpoint, token)
    try:
        with urlopen(request, timeout=30) as response:
            status = response.status
            payload = response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        payload = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"服务器返回 HTTP {exc.code}：{payload}") from exc
    if not 200 <= status < 300:
        raise RuntimeError(f"服务器返回 HTTP {status}：{payload}")
    return {"status": "saved", "httpStatus": status, "planId": plan["planId"], "response": payload}


def main() -> int:
    parser = argparse.ArgumentParser(description="校验并保存 V3 旅行计划")
    parser.add_argument("plan", type=Path, help="旅行计划 JSON 文件")
    parser.add_argument("--endpoint", help="完整的旅行计划写入接口地址；也可使用 TRAVEL_PLAN_API_URL")
    parser.add_argument("--token-env", default="TRAVEL_PLAN_API_TOKEN", help="保存访问令牌的环境变量名")
    parser.add_argument("--commit", action="store_true", help="显式执行服务器写入；不传时仅校验")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        endpoint = args.endpoint or os.environ.get("TRAVEL_PLAN_API_URL")
        token = os.environ.get(args.token_env)
        result = save_plan(plan, endpoint, token, args.commit)
    except (OSError, json.JSONDecodeError, ValueError, RuntimeError) as exc:
        print(f"操作失败：{exc}")
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
