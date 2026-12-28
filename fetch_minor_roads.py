import collections
import concurrent.futures
import json
import math
import os
import urllib.request
import warnings

import geopandas as gpd
import mapbox_vector_tile
from shapely.geometry import LineString, MultiLineString, box
from shapely.ops import linemerge, unary_union

warnings.filterwarnings('ignore')

BASE_DIR = '/home/antigravity/kinokawa_map'
EXTRA_DIR = os.path.join(BASE_DIR, 'data', 'extra')
TILE_DIR = os.path.join(EXTRA_DIR, 'gsi_opt14')
OUT_DIR = os.path.join(BASE_DIR, 'output')
os.makedirs(TILE_DIR, exist_ok=True)

TARGET_CRS = 'EPSG:6674'

admin = gpd.read_file(os.path.join(OUT_DIR, 'admin_municipalities.geojson')).to_crs('EPSG:4326')
both_geom = admin[admin['N03_007'].isin(['30208', '30209'])].union_all()
both_clip = both_geom.buffer(0.004)  # 市境から約400m余白

def tile_bounds(x, y, z):
    n = 2.0 ** z
    def x2lon(tx): return tx / n * 360.0 - 180.0
    def y2lat(ty): return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ty / n))))
    return (x2lon(x), y2lat(y + 1), x2lon(x + 1), y2lat(y))

def tile_xy_to_latlon(px, py, tx, ty, z, extent=4096.0):
    n = 2.0 ** z
    fx = tx + px / extent
    fy = ty + (extent - py) / extent  # mvt default y-origin is bottom-left unless flipped
    lon = fx / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * fy / n))))
    return (lon, lat)

z = 14
tiles = []
for tx in range(14347, 14359):
    for ty in range(6525, 6537):
        if both_clip.intersects(box(*tile_bounds(tx, ty, z))):
            tiles.append((tx, ty))
print(f'Target z=14 tiles: {len(tiles)}')

def fetch_tile(t):
    tx, ty = t
    fp = os.path.join(TILE_DIR, f'{tx}_{ty}.pbf')
    if os.path.exists(fp) and os.path.getsize(fp) > 0:
        return fp, 0
    url = f'https://cyberjapandata.gsi.go.jp/xyz/optimal_bvmap-v1/{z}/{tx}/{ty}.pbf'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'kinokawa-map-builder/1.0'})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = r.read()
        with open(fp, 'wb') as f:
            f.write(data)
        return fp, len(data)
    except Exception as e:
        return fp, -1

with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    results = list(ex.map(fetch_tile, tiles))

ok = sum(1 for _, sz in results if sz >= 0)
fail = sum(1 for _, sz in results if sz < 0)
print(f'Downloaded/cached: ok={ok}, fail={fail}')

# Parse RdCL (市区町村道等・その他道路) -> mid (5.5m+) and local (3-5.5m)
# Note: mapbox_vector_tile decodes with y=0 at bottom by default (flip=False)
mid_lines = []
local_lines = []
other_lines = []
ctg_counts = collections.Counter()

for tx, ty in tiles:
    fp = os.path.join(TILE_DIR, f'{tx}_{ty}.pbf')
    if not os.path.exists(fp):
        continue
    raw = open(fp, 'rb').read()
    if not raw:
        continue
    dec = mapbox_vector_tile.decode(raw, default_options={'y_coord_down': False})
    layer = dec.get('RdCL')
    if not layer:
        continue
    ext = float(layer.get('extent', 4096))
    for feat in layer['features']:
        props = feat.get('properties') or {}
        rdctg = str(props.get('vt_rdctg') or '')
        rnk = str(props.get('vt_rnkwidth') or '')
        motor = props.get('vt_motorway')
        ctg_counts[(rdctg, rnk, motor)] += 1
        # 高速・国道・都道府県道は既存MLITレイヤー(N06/N10/N01)に収録済みなので、生活道路・小道のみ抽出！
        if rdctg in ('高速自動車国道等', '国道', '都道府県道'):
            continue
        geom = feat.get('geometry') or {}
        gtype = geom.get('type')
        coords_list = []
        if gtype == 'LineString':
            coords_list = [geom['coordinates']]
        elif gtype == 'MultiLineString':
            coords_list = geom['coordinates']
        for part in coords_list:
            if len(part) < 2:
                continue
            pts = [tile_xy_to_latlon(px, py, tx, ty, z, ext) for px, py in part]
            ls = LineString(pts)
            if not ls.intersects(both_clip):
                continue
            clipped = ls.intersection(both_clip)
            if clipped.is_empty:
                continue
            sub_geoms = list(clipped.geoms) if isinstance(clipped, MultiLineString) else ([clipped] if isinstance(clipped, LineString) else [])
            for sg in sub_geoms:
                if len(sg.coords) < 2:
                    continue
                if '13m' in rnk or '19.5m' in rnk or '5.5m-13m' in rnk:
                    mid_lines.append(sg)
                else:
                    local_lines.append(sg)

print('Top RdCL categories:')
for k, v in ctg_counts.most_common(12):
    print(' ', k, v)
print(f'Raw extracted: mid={len(mid_lines)}, local={len(local_lines)}')

# Merge contiguous segments in metric CRS and simplify cleanly
def merge_and_save(lines, road_class, tol_m, min_len_m):
    gdf = gpd.GeoDataFrame(geometry=lines, crs='EPSG:4326').to_crs(TARGET_CRS)
    # Use linemerge on union to collapse tile boundaries!
    merged = linemerge(unary_union(gdf.geometry.tolist()))
    parts = list(merged.geoms) if hasattr(merged, 'geoms') else [merged]
    clean = []
    for p in parts:
        if not isinstance(p, LineString):
            continue
        sp = p.simplify(tol_m, preserve_topology=False)
        if sp.length >= min_len_m and len(sp.coords) >= 2:
            clean.append(sp)
    out_gdf = gpd.GeoDataFrame({'cls': [road_class] * len(clean)}, geometry=clean, crs=TARGET_CRS).to_crs('EPSG:4326')
    return out_gdf, len(parts), len(clean)

g_mid, mid_m, mid_c = merge_and_save(mid_lines, 'mid', tol_m=10.0, min_len_m=45.0)
g_loc, loc_m, loc_c = merge_and_save(local_lines, 'local', tol_m=14.0, min_len_m=60.0)
print(f'Merged mid: {mid_m} -> {mid_c} lines (total pts={sum(len(g.coords) for g in g_mid.geometry)})')
print(f'Merged local: {loc_m} -> {loc_c} lines (total pts={sum(len(g.coords) for g in g_loc.geometry)})')

both_minor = gpd.pd.concat([g_mid, g_loc], ignore_index=True)
out_gj = os.path.join(OUT_DIR, 'minor_roads.geojson')
both_minor.to_file(out_gj, driver='GeoJSON')
print('Saved:', out_gj, os.path.getsize(out_gj), 'bytes')
