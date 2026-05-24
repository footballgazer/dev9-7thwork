from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

from lib.ai_planner import generate_courses_of_action, summarize_situation
from lib.audit_log import log_decision, read_recent
from lib.prioritizer import priority_score


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "audit_logs"


@st.cache_data
def load_data() -> tuple[list[dict], list[dict], list[dict]]:
    incidents = json.loads((DATA_DIR / "incidents.json").read_text(encoding="utf-8"))
    assets = json.loads((DATA_DIR / "assets.json").read_text(encoding="utf-8"))
    shelters = json.loads((DATA_DIR / "shelters.json").read_text(encoding="utf-8"))
    return incidents, assets, shelters


def severity_color(severity: int) -> list[int]:
    palette = {
        5: [200, 30, 30, 200],
        4: [230, 110, 40, 200],
        3: [230, 190, 60, 200],
        2: [120, 180, 80, 200],
        1: [80, 140, 200, 200],
    }
    return palette.get(int(severity), [120, 120, 120, 200])


def build_map(incidents: list[dict], assets: list[dict], shelters: list[dict], selected_id: str | None) -> pdk.Deck:
    inc_df = pd.DataFrame(incidents)
    inc_df["color"] = inc_df["severity"].apply(severity_color)
    inc_df["radius"] = inc_df["severity"].apply(lambda s: 80 + int(s) * 60)
    inc_df["selected"] = inc_df["id"].apply(lambda i: i == selected_id)
    inc_df["label"] = inc_df.apply(lambda r: f"{r['id']} / {r['type']} (Sev {r['severity']})", axis=1)

    incident_layer = pdk.Layer(
        "ScatterplotLayer",
        inc_df,
        get_position="[lon, lat]",
        get_radius="radius",
        get_fill_color="color",
        get_line_color=[20, 20, 20],
        line_width_min_pixels=1,
        pickable=True,
        stroked=True,
    )

    selected_df = inc_df[inc_df["selected"]]
    selection_layer = pdk.Layer(
        "ScatterplotLayer",
        selected_df,
        get_position="[lon, lat]",
        get_radius="radius * 1.6",
        get_fill_color=[0, 0, 0, 0],
        get_line_color=[30, 144, 255],
        line_width_min_pixels=3,
        stroked=True,
        filled=False,
    )

    asset_df = pd.DataFrame(assets)
    asset_df["label"] = asset_df.apply(lambda r: f"{r['id']} / {r['type']}", axis=1)
    asset_layer = pdk.Layer(
        "ScatterplotLayer",
        asset_df,
        get_position="[lon, lat]",
        get_radius=140,
        get_fill_color=[60, 110, 220, 200],
        get_line_color=[20, 20, 20],
        line_width_min_pixels=1,
        stroked=True,
        pickable=True,
    )

    shelter_df = pd.DataFrame(shelters)
    shelter_df["label"] = shelter_df.apply(
        lambda r: f"{r['name']} ({r['current']}/{r['capacity']})", axis=1
    )
    shelter_layer = pdk.Layer(
        "ScatterplotLayer",
        shelter_df,
        get_position="[lon, lat]",
        get_radius=180,
        get_fill_color=[60, 180, 130, 160],
        get_line_color=[20, 20, 20],
        line_width_min_pixels=1,
        stroked=True,
        pickable=True,
    )

    view = pdk.ViewState(latitude=35.6810, longitude=139.7530, zoom=11.2, pitch=0)
    return pdk.Deck(
        map_style=None,
        initial_view_state=view,
        layers=[shelter_layer, asset_layer, incident_layer, selection_layer],
        tooltip={"text": "{label}"},
    )


def main() -> None:
    st.set_page_config(page_title="災害対応AI意思決定支援デモ", layout="wide")
    st.title("災害対応AI意思決定支援デモ")
    st.caption(
        "AIは候補と根拠を提示し、最終判断は必ず人間が承認します。"
        "本デモのデータは全て架空です。"
    )

    incidents, assets, shelters = load_data()
    incidents_sorted = sorted(incidents, key=priority_score, reverse=True)

    with st.sidebar:
        st.header("オペレーター")
        operator = st.text_input("氏名", value="本部当直")
        role = st.selectbox("権限", ["指揮官", "副指揮官", "オペレーター"], index=0)
        st.divider()
        st.header("表示フィルタ")
        min_sev = st.slider("重大度の下限", 1, 5, 1)
        only_high_conf = st.checkbox("信頼度0.7以上のみ", value=False)

    visible = [
        i for i in incidents_sorted
        if i["severity"] >= min_sev and (not only_high_conf or i.get("confidence", 0) >= 0.7)
    ]

    st.subheader("AI 状況要約")
    st.info(summarize_situation(visible, assets))

    left, right = st.columns([1.7, 1.0])

    with left:
        st.subheader("共通状況図")
        selected_id = st.session_state.get("selected_id", visible[0]["id"] if visible else None)
        st.pydeck_chart(build_map(visible, assets, shelters, selected_id))
        with st.expander("凡例"):
            st.markdown(
                "- 赤〜橙〜黄：事案（色=重大度）  \n"
                "- 青：対応アセット  \n"
                "- 緑：避難所  \n"
                "- 青枠：選択中の事案"
            )

    with right:
        st.subheader("優先事案")
        if not visible:
            st.warning("表示条件に合う事案がありません。")
            return

        options = {f"{i['id']} / {i['type']} / Sev{i['severity']}": i["id"] for i in visible}
        chosen_label = st.radio("対象を選択", list(options.keys()), key="incident_radio")
        st.session_state["selected_id"] = options[chosen_label]
        selected = next(i for i in visible if i["id"] == st.session_state["selected_id"])

        st.markdown(f"### 事案 {selected['id']} の詳細")
        st.write({
            "種別": selected["type"],
            "重大度": selected["severity"],
            "信頼度": f"{selected['confidence']:.0%}",
            "情報源": selected["source"],
            "影響人数": selected["affected_people"],
            "報告時刻": selected["reported_at"],
            "優先度スコア": round(priority_score(selected), 2),
        })
        st.caption(selected["note"])

        st.markdown("### AI 対応案")
        coas = generate_courses_of_action(selected, assets, other_incidents=incidents)
        coa_label = st.radio(
            "案を選択",
            [c["label"] for c in coas],
            key="coa_radio",
        )
        coa = next(c for c in coas if c["label"] == coa_label)

        st.write(coa["summary"])
        if coa["assets"]:
            st.write("**投入アセット:** " + ", ".join(coa["assets"]))
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**メリット**")
            for p in coa["pros"]:
                st.write(f"- {p}")
        with c2:
            st.markdown("**リスク**")
            for n in coa["cons"]:
                st.write(f"- {n}")
        st.warning(f"不確実性: {coa['uncertainty']}")

        st.markdown("### 承認")
        note = st.text_area("承認メモ（任意）", value="", height=80)
        action_col1, action_col2, action_col3 = st.columns(3)
        with action_col1:
            approve = st.button("承認", type="primary", use_container_width=True)
        with action_col2:
            hold = st.button("保留", use_container_width=True)
        with action_col3:
            reject = st.button("差戻し", use_container_width=True)

        if approve or hold or reject:
            decision_type = "approved" if approve else "hold" if hold else "rejected"
            entry = {
                "operator": operator,
                "role": role,
                "incident_id": selected["id"],
                "incident_type": selected["type"],
                "coa_label": coa["label"],
                "coa_assets": coa["assets"],
                "decision": decision_type,
                "note": note,
            }
            path = log_decision(LOG_DIR, entry)
            st.success(
                f"{decision_type} を記録しました。ログ: {path.relative_to(BASE_DIR)} / "
                f"時刻: {datetime.now().isoformat(timespec='seconds')}"
            )

    st.divider()
    st.subheader("監査ログ（直近20件）")
    recent = read_recent(LOG_DIR, limit=20)
    if recent:
        st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)
    else:
        st.caption("まだ承認・保留・差戻しの記録はありません。")


if __name__ == "__main__":
    main()
