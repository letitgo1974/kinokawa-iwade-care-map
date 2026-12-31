# 紀の川市・岩出市 介護・医療・活動拠点マップ

国土交通省（国土数値情報）・国土地理院（最適化ベクトルタイル）・自治体公表資料をもとに作成した、**完全オフライン動作・スマホ対応**のインタラクティブ地図です。

## 公開URL（GitHub Pages）
- https://letitgo1974.github.io/kinokawa-iwade-care-map/ （スマホのブラウザから直接開いて利用・共有できます）

## 成果物
- [index.html](index.html) — GitHub Pages公開用ルートHTML（`output/kinokawa_map.html` と同一内容・自動同期）
- [output/kinokawa_map.html](output/kinokawa_map.html) — 単体完結・オフライン対応インタラクティブ地図（JS無効時も静的SVG地図を表示）
- [output/kinokawa_care_map.png](output/kinokawa_care_map.png) — 静的PNG版
- [output/kinokawa_map.png](output/kinokawa_map.png) / [output/kinokawa_map.svg](output/kinokawa_map.svg) — 基本地図画像
- `output/*.geojson`・`output/layers/`・`output/layers_extra/` — 属性別 GeoJSON データ

## 収録データ（既定は基本地図のみON・各種オーバーレイはすべてOFF）
- **基本地図**：行政区域・旧5町地区・市境・高速/国道/県道/市道・小道（地理院ベクトルタイル z=14）・鉄道（JR和歌山線・貴志川線・11駅）・河川・ラベル
- **公共施設（116件・5レイヤー）**：市役所・支所、郵便局、学校・こども園、警察・消防、図書館・公園等
- **介護・医療・地域活動拠点（514件・26レイヤー）**：介護サービス19属性（サービスA・Cは訪問/通所に分割）、医療・訪問看護3属性、地域活動拠点4属性
- **求人・ボランティア（16件・2レイヤー）**：パート・雇用、ボランティア
- **路線バス・GTFS（16路線・277停留所・3カテゴリ）**：紀の川コミュニティバス（2路線）、地域巡回バス定時（12路線）、地域巡回バス予約制（2路線）（紀の川市公式GTFS 2026/06/29改正・CC BY 4.0、停留所ごとの発車時刻表付き）
- **オンデマンドバス（608件・3レイヤー）**：パネル（既設含む）、路面サイン、ポール・シート直（旧日本測地系 EPSG:4301 → WGS84 変換済）
- **ポイントメモ機能**：事業所・バス停・公共施設など詳細シートが開く全ポイントに、日時付きメモを端末ローカル（`localStorage`）で保存・削除可能
- **オフライン住所検索**：紀の川市・岩出市 164大字・地番、施設名、駅、路線バス停、公共施設、求人、オンデマンドバスNO検索に対応

## 主なスクリプト
| ファイル | 役割 |
| --- | --- |
| `build_data_and_map.py` | 基本地図（国交省シェイプファイル）の加工・SVG/GeoJSON生成 |
| `merge_pdf_updates.py` | 紀の川市パンフ(R8.7)・居宅一覧(R8.1)の反映・施設カテゴリ分割 |
| `fetch_minor_roads.py` | 国土地理院ベクトルタイル（小道・生活道路）の取得 |
| `build_base_extra.py` | 小道・鉄道・駅・公共施設データの生成 |
| `build_recruit_and_signboards.py` | 求人CSV・オンデマンドバス看板データの座標変換とGeoJSON生成 |
| `build_kinokawa_gtfs_db.py` | 紀の川市公式GTFSの取得・SQLite DBおよび路線/バス停レイヤー生成（`--force-download`対応） |
| `build_care_map_png.py` | 静的PNG地図の生成 |
| `build_interactive_html.py` | 単体完結HTML (`output/kinokawa_map.html` / `index.html`) のビルド |

## HTMLの再ビルド方法
```bash
python3 build_kinokawa_gtfs_db.py --force-download   # GTFS最新化が必要な場合
python3 build_interactive_html.py
```

## Git管理方針
- **追跡対象**：ビルドスクリプト（`*.py`）、加工済み軽量データ（`data/*.json`, `data/*.txt`）、出力成果物（`output/`）、`index.html`、`README.md`
- **除外対象**（`.gitignore`）：国交省の元ZIP/GML/Shapefile、PDF・展開画像、地理院ベクトルタイルキャッシュ（`data/extra/`）、GTFS生ZIP・SQLiteキャッシュ（`data/gtfs/`）、検証用スクリーンショット（`shots/`）

## バージョン履歴
- **v1.1.1**（2026-12-31）
  - 介護サービス全174件を一斉監査し、`BLGきのかわ（栄寿苑ファミリーデイサービス）`（名称・電話・打田1481-2への移転座標）および `すみれ訪問介護事業所`（旧座標4.4kmズレ）を含む計34拠点・75レコードのピン位置・同一住所ピン割れを修正
  - `デイサービスUUGO`（通所型サービスC）の電話番号統一、事業所名のスペース表記揺れ解消、備考に【要確認】のある7件のステータス整合を実施し、関連GeoJSON・HTMLを再同期
- **v1.1.0**（2026-12-31）
  - 各事業所・ポイントの詳細シートに日時付きローカルメモ機能（`localStorage` 保存・個別削除）を追加
  - 紀の川市公式GTFS（2026/06/29改正・CC BY 4.0）を取得・DB化する `build_kinokawa_gtfs_db.py` を追加し、路線バス（16路線・277停留所・発車時刻表付き）レイヤーを地図へ統合
  - 施設レイヤーが全OFFの初期状態でも「施設・拠点を検索」一覧が表示・検索でき、タップ時に該当属性レイヤーを自動ONにするよう修正
  - `build_interactive_html.py` の `BASE_DIR` をスクリプト相対パス化し、どのクローン先でもそのまま再ビルドできるよう改善
- **v1.0.0**（2026-12-28）
  - 紀の川市・岩出市 26属性514施設＋公共施設116件＋求人16件＋オンデマンドバス608件（旧測地系→WGS84変換済）を統合
  - 既定で全オーバーレイOFF、看板メニューを「オンデマンドバス」に統一
  - スマホのアプリ内プレビュー等で `vh` / `max-height: 520px` が誤判定され、地図下の空白や詳細カードの縮小・真っ白表示が起きる問題を解消（`position: fixed` 全画面＋JS実寸計算＋大型ボトムシート化＋`拡大`/`戻す`ボタン実装）
