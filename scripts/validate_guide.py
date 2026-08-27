#!/usr/bin/env python3
"""Validate Travel Guide V3 JSON, including cross-reference and route rules."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


ROOT_FIELDS = {
    "schemaVersion", "planId", "status", "title", "subtitle", "destination",
    "trip", "summary", "weather", "places", "days", "hotels", "budget",
    "globalTips", "sources", "editing",
}
PLACE_KINDS = {"sight", "food", "culture", "shop", "night", "stay", "transport"}
ITEM_TYPES = {"place", "meal", "transport", "activity", "stay"}
ROUTE_MODES = {"walking", "bicycling", "ebike", "transit", "driving", "taxi", "train", "flight", "ferry"}
ROUTE_STATES = {"verified", "dirty", "pending"}


def _required(obj: Any, fields: set[str], path: str, errors: list[str]) -> None:
    if not isinstance(obj, dict):
        errors.append(f"{path} 必须是对象")
        return
    for field in sorted(fields):
        if field not in obj:
            errors.append(f"{path}.{field} 缺失")


def _coord(value: Any, path: str, errors: list[str], require_system: bool = False) -> None:
    if not isinstance(value, dict):
        errors.append(f"{path} 必须是坐标对象")
        return
    lat, lng = value.get("lat"), value.get("lng")
    if not isinstance(lat, (int, float)) or not -90 <= lat <= 90:
        errors.append(f"{path}.lat 超出有效范围")
    if not isinstance(lng, (int, float)) or not -180 <= lng <= 180:
        errors.append(f"{path}.lng 超出有效范围")
    if require_system and value.get("coordSystem") != "GCJ-02":
        errors.append(f"{path}.coordSystem 必须是 GCJ-02")


def _distance_m(a: dict[str, float], b: dict[str, float]) -> float:
    radius = 6_371_000
    lat1, lat2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlat = lat2 - lat1
    dlng = math.radians(b["lng"] - a["lng"])
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


def validate_plan(plan: Any) -> list[str]:
    errors: list[str] = []
    _required(plan, ROOT_FIELDS, "$", errors)
    if not isinstance(plan, dict):
        return errors
    if plan.get("schemaVersion") != "3.0.0":
        errors.append("$.schemaVersion 必须是 3.0.0")
    if not isinstance(plan.get("planId"), str) or not plan.get("planId", "").strip():
        errors.append("$.planId 必须是非空字符串")

    destination = plan.get("destination", {})
    _required(destination, {"country", "province", "city", "adcode", "center"}, "$.destination", errors)
    _coord(destination.get("center"), "$.destination.center", errors, True)

    sources = plan.get("sources", [])
    source_ids: set[str] = set()
    for index, source in enumerate(sources if isinstance(sources, list) else []):
        _required(source, {"sourceId", "type", "title", "url", "publisher", "retrievedAt", "validAt", "notes"}, f"$.sources[{index}]", errors)
        source_id = source.get("sourceId") if isinstance(source, dict) else None
        if not source_id or source_id in source_ids:
            errors.append(f"$.sources[{index}].sourceId 必须非空且唯一")
        else:
            source_ids.add(source_id)

    places = plan.get("places", [])
    place_by_id: dict[str, dict[str, Any]] = {}
    place_fields = {"placeId", "poiId", "name", "officialName", "kind", "category", "address", "district", "coordinate", "verifiedAt", "verification", "description", "recommendedDurationMinutes", "visitOrder", "highlights", "experiences", "photoSpots", "images", "openingHours", "tickets", "reservation", "recommendedDishes", "avgPriceFen", "mealTypes", "businessHours", "sourceRefs", "userNotes", "originShareLink", "isUserAdded"}
    for index, place in enumerate(places if isinstance(places, list) else []):
        path = f"$.places[{index}]"
        _required(place, place_fields, path, errors)
        if not isinstance(place, dict):
            continue
        place_id = place.get("placeId")
        if not place_id or place_id in place_by_id:
            errors.append(f"{path}.placeId 必须非空且唯一")
        else:
            place_by_id[place_id] = place
        if place.get("kind") not in PLACE_KINDS:
            errors.append(f"{path}.kind 不在允许范围")
        _coord(place.get("coordinate"), f"{path}.coordinate", errors, True)
        for field in ("poiId", "officialName", "address", "verifiedAt"):
            if not isinstance(place.get(field), str) or not place.get(field, "").strip():
                errors.append(f"{path}.{field} 是地图地点的必填核验字段")
        verification = place.get("verification", {})
        for field in ("search", "detail", "reverseGeocode"):
            if verification.get(field) is not True:
                errors.append(f"{path}.verification.{field} 必须为 true")
        for ref in place.get("sourceRefs", []):
            if ref not in source_ids:
                errors.append(f"{path}.sourceRefs 引用了不存在的来源 {ref}")
        for image_index, image in enumerate(place.get("images", [])):
            ref = image.get("sourceRef") if isinstance(image, dict) else None
            if ref not in source_ids:
                errors.append(f"{path}.images[{image_index}].sourceRef 引用了不存在的来源 {ref}")

    days = plan.get("days", [])
    trip = plan.get("trip", {})
    if isinstance(days, list) and trip.get("dayCount") != len(days):
        errors.append("$.trip.dayCount 必须等于 $.days 的数量")
    all_item_ids: set[str] = set()
    all_leg_ids: set[str] = set()
    for day_index, day in enumerate(days if isinstance(days, list) else []):
        dpath = f"$.days[{day_index}]"
        _required(day, {"dayNumber", "date", "title", "theme", "startStayRef", "endStayRef", "schedule", "routes", "mealPlan", "dailyTips"}, dpath, errors)
        if not isinstance(day, dict):
            continue
        if day.get("dayNumber") != day_index + 1:
            errors.append(f"{dpath}.dayNumber 必须连续且从 1 开始")
        for stay_field in ("startStayRef", "endStayRef"):
            if day.get(stay_field) not in place_by_id:
                errors.append(f"{dpath}.{stay_field} 引用了不存在的地点")
        meal_plan = day.get("mealPlan", {})
        for meal in ("breakfast", "lunch", "dinner"):
            if meal not in meal_plan:
                errors.append(f"{dpath}.mealPlan.{meal} 缺失")
            elif meal_plan[meal].get("placeRef") is not None and meal_plan[meal].get("placeRef") not in place_by_id:
                errors.append(f"{dpath}.mealPlan.{meal}.placeRef 引用了不存在的地点")

        item_by_id: dict[str, dict[str, Any]] = {}
        schedule = day.get("schedule", [])
        for item_index, item in enumerate(schedule if isinstance(schedule, list) else []):
            ipath = f"{dpath}.schedule[{item_index}]"
            _required(item, {"itemId", "sequence", "type", "startTime", "endTime", "placeRef", "title", "description", "experience", "recommendedDurationMinutes", "mustSee", "optional", "costFen", "reservation", "notes", "sourceRefs"}, ipath, errors)
            if not isinstance(item, dict):
                continue
            item_id = item.get("itemId")
            if not item_id or item_id in all_item_ids:
                errors.append(f"{ipath}.itemId 必须在整个计划中非空且唯一")
            else:
                all_item_ids.add(item_id)
                item_by_id[item_id] = item
            if item.get("sequence") != item_index + 1:
                errors.append(f"{ipath}.sequence 必须连续且从 1 开始")
            if item.get("type") not in ITEM_TYPES:
                errors.append(f"{ipath}.type 不在允许范围")
            if item.get("placeRef") is not None and item.get("placeRef") not in place_by_id:
                errors.append(f"{ipath}.placeRef 引用了不存在的地点")
            for ref in item.get("sourceRefs", []):
                if ref not in source_ids:
                    errors.append(f"{ipath}.sourceRefs 引用了不存在的来源 {ref}")

        for route_index, route in enumerate(day.get("routes", [])):
            rpath = f"{dpath}.routes[{route_index}]"
            _required(route, {"legId", "fromItemId", "toItemId", "mode", "distanceM", "durationMin", "priceFen", "taxiFareYuan", "path", "instructions", "sourceRef", "verifiedAt", "status"}, rpath, errors)
            if not isinstance(route, dict):
                continue
            leg_id = route.get("legId")
            if not leg_id or leg_id in all_leg_ids:
                errors.append(f"{rpath}.legId 必须在整个计划中非空且唯一")
            else:
                all_leg_ids.add(leg_id)
            if route.get("fromItemId") not in item_by_id or route.get("toItemId") not in item_by_id:
                errors.append(f"{rpath} 的 fromItemId/toItemId 必须引用当天行程项")
                continue
            if route.get("mode") not in ROUTE_MODES:
                errors.append(f"{rpath}.mode 不在允许范围")
            if route.get("status") not in ROUTE_STATES:
                errors.append(f"{rpath}.status 不在允许范围")
            ref = route.get("sourceRef")
            if ref not in source_ids:
                errors.append(f"{rpath}.sourceRef 引用了不存在的来源 {ref}")
            if route.get("status") == "verified":
                path_points = route.get("path", [])
                if not isinstance(path_points, list) or len(path_points) < 2:
                    errors.append(f"{rpath}.path 在 verified 状态必须至少含两个坐标")
                    continue
                for point_index, point in enumerate(path_points):
                    _coord(point, f"{rpath}.path[{point_index}]", errors)
                from_place = place_by_id.get(item_by_id[route["fromItemId"]].get("placeRef"))
                to_place = place_by_id.get(item_by_id[route["toItemId"]].get("placeRef"))
                if from_place and _distance_m(path_points[0], from_place["coordinate"]) > 1000:
                    errors.append(f"{rpath}.path 起点与出发地点相距超过 1km")
                if to_place and _distance_m(path_points[-1], to_place["coordinate"]) > 1000:
                    errors.append(f"{rpath}.path 终点与到达地点相距超过 1km")

    for hotel_index, hotel in enumerate(plan.get("hotels", [])):
        if hotel.get("placeRef") not in place_by_id:
            errors.append(f"$.hotels[{hotel_index}].placeRef 引用了不存在的地点")
    weather = plan.get("weather", [])
    for index, entry in enumerate(weather if isinstance(weather, list) else []):
        if entry.get("sourceRef") not in source_ids:
            errors.append(f"$.weather[{index}].sourceRef 引用了不存在的来源")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="校验旅行攻略生成 V3 JSON")
    parser.add_argument("plan", type=Path, help="旅行计划 JSON 文件")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"读取失败：{exc}")
        return 2
    errors = validate_plan(plan)
    if errors:
        print("校验失败：")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"校验通过：{args.plan}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
