#!/usr/bin/env python3
"""紀の川市 GTFS-JP オープンデータ取得・SQLite DB & 地図レイヤー生成スクリプト

出典: 紀の川市（GTFSデータリポジトリ kinokawacity/kinokawa_bus, CC BY 4.0）
"""
import argparse
import csv
import io
import json
import math
import os
import sqlite3
import urllib.request
import zipfile
from collections import defaultdict

GTFS_FEED_URL = (
    "https://api.gtfs-data.jp/v2/organizations/kinokawacity/"
    "feeds/kinokawa_bus/files/feed.zip"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
GTFS_DIR = os.path.join(DATA_DIR, "gtfs")
OUT_DIR = os.path.join(BASE_DIR, "output")

ZIP_PATH = os.path.join(GTFS_DIR, "kinokawa_bus_feed.zip")
DB_PATH = os.path.join(GTFS_DIR, "kinokawa_gtfs.db")
LAYER_JSON_PATH = os.path.join(DATA_DIR, "gtfs_bus_layers.json")
ROUTES_GEOJSON_PATH = os.path.join(OUT_DIR, "gtfs_bus_routes.geojson")
STOPS_GEOJSON_PATH = os.path.join(OUT_DIR, "gtfs_bus_stops.geojson")


def download_gtfs(url: str, dest: str, force: bool = False) -> str:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and not force:
        print(f"Using cached GTFS zip: {dest}")
        return dest
    print(f"Downloading GTFS zip from {url} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "kinokawa-iwade-care-map/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    with open(dest, "wb") as f:
        f.write(data)
    print(f"Saved GTFS zip: {dest} ({len(data)} bytes)")
    return dest


def read_gtfs_csv(zf: zipfile.ZipFile, filename: str):
    if filename not in zf.namelist():
        return []
    with zf.open(filename) as raw:
        return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig")))


def build_sqlite_db(zf: zipfile.ZipFile, db_path: str) -> dict:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    if os.path.exists(db_path):
        os.remove(db_path)

    tables = [
        "feed_info",
        "agency",
        "routes",
        "stops",
        "calendar",
        "calendar_dates",
        "trips",
        "stop_times",
        "fare_attributes",
        "fare_rules",
        "transfers",
        "translations",
    ]

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    loaded = {}

    for tbl in tables:
        rows = read_gtfs_csv(zf, f"{tbl}.txt")
        loaded[tbl] = rows
        if not rows:
            continue
        cols = list(rows[0].keys())
        col_defs = ", ".join(f'"{c}" TEXT' for c in cols)
        cur.execute(f'CREATE TABLE "{tbl}" ({col_defs})')
        placeholders = ", ".join("?" for _ in cols)
        col_names = ", ".join(f'"{c}"' for c in cols)
        cur.executemany(
            f'INSERT INTO "{tbl}" ({col_names}) VALUES ({placeholders})',
            ([r.get(c, "") for c in cols] for r in rows),
        )

    # よく使う結合キーにインデックスを付与
    index_sqls = [
        'CREATE INDEX IF NOT EXISTS idx_trips_route ON trips(route_id)',
        'CREATE INDEX IF NOT EXISTS idx_stop_times_trip ON stop_times(trip_id)',
        'CREATE INDEX IF NOT EXISTS idx_stop_times_stop ON stop_times(stop_id)',
        'CREATE INDEX IF NOT EXISTS idx_stops_id ON stops(stop_id)',
    ]
    for sql in index_sqls:
        try:
            cur.execute(sql)
        except sqlite3.OperationalError:
            pass

    conn.commit()
    conn.close()
    print(f"Built SQLite DB: {db_path} ({os.path.getsize(db_path)} bytes)")
    return loaded


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def classify_route(route_long_name: str) -> str:
    if "コミュニティバス" in route_long_name:
        return "comm"
    if "予約制" in route_long_name:
        return "resv"
    return "circ"


def normalize_route_color(hex_color: str, group: str) -> str:
    c = (hex_color or "").strip().lstrip("#").upper()
    if len(c) != 6:
        return "#1A72B2" if group == "comm" else "#2563EB"
    # 白背景で見づらい極端に明るい黄色/桃色を視認しやすい色味に補正
    adjust_map = {
        "FFFF00": "#CA8A04",
        "82F52B": "#4D9E0F",
        "FFCCFF": "#C026D3",
    }
    return adjust_map.get(c, f"#{c}")


def shorten_route_name(route_long_name: str) -> str:
    s = route_long_name.replace("\u3000", " ").strip()
    s = s.replace("【予約制】地域巡回バス ", "【予約】")
    s = s.replace("地域巡回バス ", "")
    s = s.replace("紀の川コミュニティバス ", "コミバス ")
    return s


def fmt_hhmm(gtfs_time: str) -> str:
    parts = (gtfs_time or "").split(":")
    if len(parts) >= 2:
        return f"{parts[0].zfill(2)}:{parts[1].zfill(2)}"
    return gtfs_time or ""


def build_layer_data(loaded: dict):
    feed_info = loaded.get("feed_info", [{}])[0] if loaded.get("feed_info") else {}
    routes_raw = loaded.get("routes", [])
    stops_raw = loaded.get("stops", [])
    trips_raw = loaded.get("trips", [])
    stop_times_raw = loaded.get("stop_times", [])
    fares_raw = loaded.get("fare_attributes", [])
    fare_rules_raw = loaded.get("fare_rules", [])
    cal_raw = loaded.get("calendar", [])

    fare_by_id = {f["fare_id"]: f"{f['price']}円" for f in fares_raw if f.get("fare_id")}
    route_fare = {}
    for fr in fare_rules_raw:
        rid = fr.get("route_id", "")
        fid = fr.get("fare_id", "")
        if rid and fid in fare_by_id:
            route_fare[rid] = fare_by_id[fid]

    cal_label = {}
    for c in cal_raw:
        sid = c.get("service_id", "")
        days = [c.get(d) == "1" for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")]
        if all(days):
            cal_label[sid] = "毎日運行"
        elif all(days[:5]) and not any(days[5:]):
            cal_label[sid] = "平日運行（土日祝運休）"
        else:
            cal_label[sid] = sid

    stops_by_id = {}
    for s in stops_raw:
        try:
            lat = float(s["stop_lat"])
            lon = float(s["stop_lon"])
        except (KeyError, ValueError):
            continue
        stops_by_id[s["stop_id"]] = {
            "stop_id": s["stop_id"],
            "stop_name": s.get("stop_name", "").strip(),
            "lat": lat,
            "lon": lon,
        }

    # tripごとのstop_timesを時刻順に整理
    trip_stops = defaultdict(list)
    for st in stop_times_raw:
        try:
            seq = int(st.get("stop_sequence", "0"))
        except ValueError:
            seq = 0
        trip_stops[st["trip_id"]].append(
            (seq, st["stop_id"], fmt_hhmm(st.get("departure_time") or st.get("arrival_time", "")))
        )
    for tid in trip_stops:
        trip_stops[tid].sort(key=lambda x: x[0])

    trips_by_route = defaultdict(list)
    trip_meta = {}
    for tr in trips_raw:
        rid = tr["route_id"]
        trips_by_route[rid].append(tr)
        trip_meta[tr["trip_id"]] = tr

    # 1. 路線データ生成（各路線の代表ポリライン＋統計）
    routes_out = []
    route_by_id = {}
    routes_geojson_feats = []

    for r in routes_raw:
        rid = r["route_id"]
        long_name = r.get("route_long_name", "").replace("\u3000", " ").strip()
        group = classify_route(long_name)
        color = normalize_route_color(r.get("route_color", ""), group)
        short_name = shorten_route_name(long_name)
        r_trips = trips_by_route.get(rid, [])

        # サービス種別・便数
        svc_ids = sorted({t.get("service_id", "") for t in r_trips if t.get("service_id")})
        svc_desc = " / ".join(cal_label.get(sid, sid) for sid in svc_ids) if svc_ids else ""

        # ユニークな停留所並びパターンから代表ポリラインを抽出
        # 同一方向で最も停留所が多いパターン＋別ルート分岐（部分列でないパターン）を残す
        patterns = []
        seen_pat = set()
        for t in r_trips:
            seq_list = trip_stops.get(t["trip_id"], [])
            sid_tuple = tuple(x[1] for x in seq_list if x[1] in stops_by_id)
            if len(sid_tuple) >= 2 and sid_tuple not in seen_pat:
                seen_pat.add(sid_tuple)
                patterns.append(sid_tuple)

        # 長い順に並べ、既存の長いパターンに完全包含される短いパターンは重複描画を避ける
        patterns.sort(key=len, reverse=True)
        selected_patterns = []
        for pat in patterns:
            pat_set = set(pat)
            is_subset = False
            for existing in selected_patterns:
                ex_set = set(existing)
                if len(pat_set - ex_set) == 0:
                    is_subset = True
                    break
            if not is_subset:
                selected_patterns.append(pat)

        polylines_latlon = []
        for pat in selected_patterns:
            coords = [[round(stops_by_id[sid]["lat"], 6), round(stops_by_id[sid]["lon"], 6)] for sid in pat]
            polylines_latlon.append(coords)

        # 路線内の主要経由停留所名（代表パターンから重複除去）
        rep_names = []
        if selected_patterns:
            for sid in selected_patterns[0]:
                nm = stops_by_id[sid]["stop_name"]
                if not rep_names or rep_names[-1] != nm:
                    rep_names.append(nm)

        route_rec = {
            "id": rid,
            "name": long_name,
            "short": short_name,
            "group": group,
            "color": color,
            "fare": route_fare.get(rid, ""),
            "service": svc_desc,
            "trip_count": len(r_trips),
            "stop_count": len({sid for pat in patterns for sid in pat}),
            "via": rep_names,
            "polylines": polylines_latlon,
        }
        routes_out.append(route_rec)
        route_by_id[rid] = route_rec

        if polylines_latlon:
            routes_geojson_feats.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "MultiLineString",
                        "coordinates": [[[lon, lat] for lat, lon in line] for line in polylines_latlon],
                    },
                    "properties": {
                        "route_id": rid,
                        "route_name": long_name,
                        "short_name": short_name,
                        "group": group,
                        "color": color,
                        "fare": route_rec["fare"],
                        "service": svc_desc,
                        "trip_count": len(r_trips),
                    },
                }
            )

    # 2. 同名かつ近接（150m以内）の上下のりばを1つの停留所ポイントに統合
    stop_clusters = []
    by_name = defaultdict(list)
    for s in stops_by_id.values():
        by_name[s["stop_name"]].append(s)

    for sname, slist in sorted(by_name.items(), key=lambda kv: kv[0]):
        clusters = []
        for s in sorted(slist, key=lambda x: x["stop_id"]):
            placed = False
            for cl in clusters:
                if haversine_m(cl["lat"], cl["lon"], s["lat"], s["lon"]) <= 150.0:
                    cl["members"].append(s)
                    cl["lat"] = sum(m["lat"] for m in cl["members"]) / len(cl["members"])
                    cl["lon"] = sum(m["lon"] for m in cl["members"]) / len(cl["members"])
                    placed = True
                    break
            if not placed:
                clusters.append({"stop_name": sname, "lat": s["lat"], "lon": s["lon"], "members": [s]})
        stop_clusters.extend(clusters)

    # stop_id -> cluster index
    sid_to_cidx = {}
    for cidx, cl in enumerate(stop_clusters):
        for m in cl["members"]:
            sid_to_cidx[m["stop_id"]] = cidx

    # 各停留所の発着路線・発車時刻を集計
    cluster_route_times = defaultdict(lambda: defaultdict(set))
    for st in stop_times_raw:
        sid = st["stop_id"]
        if sid not in sid_to_cidx:
            continue
        cidx = sid_to_cidx[sid]
        tr = trip_meta.get(st["trip_id"])
        if not tr:
            continue
        rid = tr["route_id"]
        tm = fmt_hhmm(st.get("departure_time") or st.get("arrival_time", ""))
        if tm:
            cluster_route_times[cidx][rid].add(tm)

    stops_out = []
    stops_geojson_feats = []
    group_priority = {"comm": 0, "circ": 1, "resv": 2}

    for cidx, cl in enumerate(stop_clusters):
        rt_map = cluster_route_times.get(cidx, {})
        if not rt_map:
            continue
        rids = sorted(rt_map.keys(), key=lambda x: (group_priority.get(route_by_id[x]["group"], 9), x))
        groups = sorted({route_by_id[x]["group"] for x in rids}, key=lambda g: group_priority.get(g, 9))
        primary_group = groups[0]
        primary_color = route_by_id[rids[0]]["color"]

        schedules = []
        for rid in rids:
            times_sorted = sorted(rt_map[rid])
            schedules.append(
                {
                    "rid": rid,
                    "rn": route_by_id[rid]["short"],
                    "col": route_by_id[rid]["color"],
                    "g": route_by_id[rid]["group"],
                    "times": times_sorted,
                }
            )

        stop_ids = sorted(m["stop_id"] for m in cl["members"])
        stop_rec = {
            "id": stop_ids[0],
            "ids": stop_ids,
            "name": cl["stop_name"],
            "lat": round(cl["lat"], 6),
            "lon": round(cl["lon"], 6),
            "groups": groups,
            "pg": primary_group,
            "col": primary_color,
            "rids": rids,
            "sch": schedules,
        }
        stops_out.append(stop_rec)

        stops_geojson_feats.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [stop_rec["lon"], stop_rec["lat"]]},
                "properties": {
                    "stop_id": stop_rec["id"],
                    "stop_ids": stop_ids,
                    "stop_name": stop_rec["name"],
                    "primary_group": primary_group,
                    "groups": groups,
                    "route_ids": rids,
                    "route_names": [route_by_id[x]["short"] for x in rids],
                },
            }
        )

    payload = {
        "feed_info": {
            "publisher": feed_info.get("feed_publisher_name", "紀の川市"),
            "version": feed_info.get("feed_version", ""),
            "start_date": feed_info.get("feed_start_date", ""),
            "end_date": feed_info.get("feed_end_date", ""),
            "license": "CC BY 4.0",
            "source_url": GTFS_FEED_URL,
        },
        "routes": routes_out,
        "stops": stops_out,
    }

    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    with open(LAYER_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Saved layer JSON: {LAYER_JSON_PATH} ({len(routes_out)} routes, {len(stops_out)} stops)")

    with open(ROUTES_GEOJSON_PATH, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": routes_geojson_feats}, f, ensure_ascii=False, indent=2)
    print(f"Saved GeoJSON: {ROUTES_GEOJSON_PATH} ({len(routes_geojson_feats)} features)")

    with open(STOPS_GEOJSON_PATH, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": stops_geojson_feats}, f, ensure_ascii=False, indent=2)
    print(f"Saved GeoJSON: {STOPS_GEOJSON_PATH} ({len(stops_geojson_feats)} features)")


def main():
    parser = argparse.ArgumentParser(description="紀の川市 GTFS DB・地図レイヤー生成")
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="キャッシュがあっても公式GTFSデータを再ダウンロードする",
    )
    parser.add_argument("--url", default=GTFS_FEED_URL, help="GTFS zipの取得元URL")
    args = parser.parse_args()

    zip_path = download_gtfs(args.url, ZIP_PATH, force=args.force_download)
    with zipfile.ZipFile(zip_path, "r") as zf:
        loaded = build_sqlite_db(zf, DB_PATH)
    build_layer_data(loaded)


if __name__ == "__main__":
    main()
