from __future__ import annotations
from .prioritizer import haversine_km, match_score, required_capabilities


def _format_asset(asset: dict, distance_km: float) -> str:
    return f"{asset['id']} ({asset['type']}) 距離 {distance_km:.1f}km"


def _rank_assets(incident: dict, assets: list[dict]) -> list[tuple[dict, float, float]]:
    ranked = []
    for a in assets:
        score = match_score(incident, a)
        if score < 0:
            continue
        dist = haversine_km(incident["lat"], incident["lon"], a["lat"], a["lon"])
        ranked.append((a, score, dist))
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def generate_courses_of_action(incident: dict, assets: list[dict], other_incidents: list[dict] | None = None) -> list[dict]:
    ranked = _rank_assets(incident, assets)
    need = required_capabilities(incident["type"])
    other_incidents = other_incidents or []

    coas: list[dict] = []

    if ranked:
        top_asset, _, top_dist = ranked[0]
        coas.append({
            "label": "案A：即時派遣（速度優先）",
            "summary": f"最寄りの利用可能アセット {_format_asset(top_asset, top_dist)} を即時派遣する。",
            "assets": [top_asset["id"]],
            "pros": [
                "到着時間が最短(推定 {:.0f} 分)".format(top_dist / 30.0 * 60),
                "対応能力が要件を満たす",
            ],
            "cons": [
                "信頼度 {:.0%} のため、現地状況が想定と異なるリスクあり".format(incident.get("confidence", 0)),
                "他事案発生時に追加アセットを再配置する必要",
            ],
            "uncertainty": "現地到達後の被害規模が報告と乖離する可能性",
        })

    scout = next((a for a in assets if "scouting" in a.get("capability", []) and a.get("status") == "available"), None)
    if scout and incident.get("confidence", 1.0) < 0.85:
        scout_dist = haversine_km(incident["lat"], incident["lon"], scout["lat"], scout["lon"])
        followup_ids = [a["id"] for a, _, _ in ranked[:1] if a["id"] != scout["id"]]
        coas.append({
            "label": "案B：先行偵察 → 本隊投入（誤検知リスク低減）",
            "summary": f"先に {_format_asset(scout, scout_dist)} を派遣して現地確認、その後 {', '.join(followup_ids) or '本隊'} を投入する。",
            "assets": [scout["id"]] + followup_ids,
            "pros": [
                "誤検知や状況誤認のリスクを下げられる",
                "本隊投入前に必要装備の見直しが可能",
            ],
            "cons": [
                "対応開始までの所要時間が長くなる",
                "重大事案では人命リスクが上がる",
            ],
            "uncertainty": "偵察結果次第で投入アセット数が変動",
        })

    nearby = [oi for oi in other_incidents if oi["id"] != incident["id"]
              and haversine_km(incident["lat"], incident["lon"], oi["lat"], oi["lon"]) < 3.0]
    if ranked and nearby:
        ids = [incident["id"]] + [oi["id"] for oi in nearby[:2]]
        coas.append({
            "label": "案C：周辺事案と統合巡回（負荷最小化）",
            "summary": f"{ranked[0][0]['id']} を {', '.join(ids)} の順に巡回派遣し、燃料・人員負荷を最小化する。",
            "assets": [ranked[0][0]["id"]],
            "pros": [
                "アセット稼働効率が高い",
                "周辺事案も同時に処理できる",
            ],
            "cons": [
                "個別事案あたりの到着時間が長くなる",
                "1台で複数事案を捌くため対応品質が低下する可能性",
            ],
            "uncertainty": "巡回中に新規高優先度事案が発生した場合の再計画コスト",
        })

    if not coas:
        coas.append({
            "label": "案X：対応可能アセットなし",
            "summary": f"事案 {incident['id']} に投入できる能力({', '.join(need)})を持つ利用可能アセットがありません。",
            "assets": [],
            "pros": ["無理な投入による二次被害を回避"],
            "cons": ["対応開始が遅延", "外部支援要請が必要"],
            "uncertainty": "外部応援部隊の到着見込み",
        })

    return coas


def summarize_situation(incidents: list[dict], assets: list[dict]) -> str:
    if not incidents:
        return "現在、登録された事案はありません。"
    total_affected = sum(i.get("affected_people", 0) for i in incidents)
    by_type: dict[str, int] = {}
    for i in incidents:
        by_type[i["type"]] = by_type.get(i["type"], 0) + 1
    type_text = "、".join(f"{k} {v}件" for k, v in by_type.items())
    available = sum(1 for a in assets if a.get("status") == "available")
    high_priority = [i for i in incidents if i.get("severity", 0) >= 4]
    return (
        f"現在 {len(incidents)} 件の事案を把握中（{type_text}）。"
        f"影響人数 推定 {total_affected} 名。"
        f"利用可能アセット {available} / {len(assets)}。"
        f"重大度4以上の優先事案は {len(high_priority)} 件。"
    )
