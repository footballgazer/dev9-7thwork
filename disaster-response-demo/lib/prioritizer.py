from __future__ import annotations
from math import radians, sin, cos, asin, sqrt


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * r * asin(sqrt(a))


def priority_score(incident: dict) -> float:
    severity = float(incident.get("severity", 0))
    confidence = float(incident.get("confidence", 0))
    affected = float(incident.get("affected_people", 0))
    affected_norm = min(affected / 100.0, 5.0)
    return severity * 2.0 + confidence * 1.5 + affected_norm * 1.0


CAPABILITY_BY_TYPE = {
    "浸水": ["water_supply", "rescue", "scouting"],
    "停電": ["power_supply", "scouting"],
    "物資不足": ["supply_delivery", "water_supply"],
    "道路寸断": ["road_clearing", "scouting"],
    "避難所混雑": ["scouting", "supply_delivery"],
    "要救助": ["rescue", "first_aid", "scouting"],
}


def required_capabilities(incident_type: str) -> list[str]:
    return CAPABILITY_BY_TYPE.get(incident_type, ["scouting"])


def match_score(incident: dict, asset: dict) -> float:
    if asset.get("status") != "available":
        return -1.0
    need = set(required_capabilities(incident["type"]))
    have = set(asset.get("capability", []))
    overlap = need & have
    if not overlap:
        return -1.0
    distance = haversine_km(incident["lat"], incident["lon"], asset["lat"], asset["lon"])
    capability_bonus = len(overlap) * 2.0
    distance_penalty = distance * 1.0
    severity_bonus = float(incident.get("severity", 0)) * 0.5
    return capability_bonus + severity_bonus - distance_penalty
