# 災害対応AI意思決定支援デモ

地図上に災害事案・対応アセット・避難所を統合表示し、AIが対応案A/B/Cを提示、人間が承認するワークフローのMVPです。データは全て架空、軍事用途は扱いません。

## 構成

```
disaster-response-demo/
├── app.py                Streamlitエントリ
├── lib/
│   ├── prioritizer.py    優先度スコアとアセット適合度スコア
│   ├── ai_planner.py     対応案A/B/C生成と状況要約
│   └── audit_log.py      承認の監査ログ(JSONL)
├── data/
│   ├── incidents.json    架空事案
│   ├── assets.json       架空アセット
│   └── shelters.json     架空避難所
├── audit_logs/           実行時に作成
└── requirements.txt
```

## セットアップと起動

```bash
cd disaster-response-demo
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

ブラウザで http://localhost:8501 が開きます。

## 使い方

1. サイドバーで自分の氏名と権限、表示フィルタを設定する
2. 共通状況図と優先事案リストから対象を選ぶ
3. AIが生成した対応案A/B/Cを比較する
4. 承認 / 保留 / 差戻し のいずれかを記録する
5. 画面下部の監査ログで履歴を確認する

## 設計の要点

- AIは「決める」のではなく「候補と根拠を提示する」だけにしている
- 全ての判断は人間がボタンで実行する
- 全ての判断は `audit_logs/decisions.jsonl` に追記される（誰が、いつ、どの事案に、どの案を、なぜ）
- データソースは差し替え可能（`data/*.json` を本物のデータパイプラインに置き換え）

## 対応案ロジック

- **案A 即時派遣**: 能力適合かつ最短距離のアセットを派遣する
- **案B 先行偵察 → 本隊投入**: 信頼度が0.85未満なら偵察を先行
- **案C 周辺事案と統合巡回**: 3km圏内に他事案があれば統合提案

スコア式は `lib/prioritizer.py` の `priority_score`, `match_score` を参照。

## データを差し替える場合

- `data/incidents.json` を防災科研のAPI / xView2 / FIRMS等から取得した結果に置き換え
- `data/assets.json` を組織のリソース管理DBから取得
- `data/shelters.json` を自治体オープンデータから取得

## 拡張アイデア

- LLM (Claude API) を統合して、自然言語の状況要約・案生成を行わせる
- ルート最適化に OSRM / Valhalla を接続
- 衛星画像から事案を自動抽出するパイプラインを追加
- WebSocketで複数オペレーターの同時操作に対応

## 非対応(意図的に除外)

- 標的探索、攻撃手段選定、攻撃承認などの軍事的意思決定
- 個人追跡、監視
- AIによる自律実行(人間の承認なしで現場へ指示を飛ばす機能)
