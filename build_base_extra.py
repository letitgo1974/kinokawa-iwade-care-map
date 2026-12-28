import collections
import glob
import json
import os
import warnings

import geopandas as gpd
from shapely.ops import linemerge, unary_union

warnings.filterwarnings('ignore')

BASE_DIR = '/home/antigravity/kinokawa_map'
EXTRA_DIR = os.path.join(BASE_DIR, 'data', 'extra')
OUT_DIR = os.path.join(BASE_DIR, 'output')
TARGET_CRS = 'EPSG:6674'

admin = gpd.read_file(os.path.join(OUT_DIR, 'admin_municipalities.geojson')).to_crs('EPSG:4326')
kino_geom = admin[admin['N03_007'] == '30208'].union_all()
iwade_geom = admin[admin['N03_007'] == '30209'].union_all()
both_geom = admin[admin['N03_007'].isin(['30208', '30209'])].union_all()
both_clip = both_geom.buffer(0.02)  # 鉄道線路は少し周辺自治体まで延伸表示

def load_shp(path, enc='cp932'):
    g = gpd.read_file(path, encoding=enc)
    return g.set_crs('EPSG:4326') if g.crs is None else g.to_crs('EPSG:4326')

def city_of(pt):
    if kino_geom.contains(pt):
        return '紀の川市'
    if iwade_geom.contains(pt):
        return '岩出市'
    return ''

# 1) 鉄道・駅 (N02-24)
rail = load_shp(os.path.join(EXTRA_DIR, 'N02-24_GML/UTF-8/N02-24_RailroadSection.shp'), 'utf-8')
rail = rail[rail.intersects(both_clip)].copy()
rail_lines = []
for (line_nm, op_nm), grp in rail.groupby(['N02_003', 'N02_004']):
    clipped = grp.geometry.intersection(both_clip)
    merged = linemerge(unary_union([g for g in clipped if not g.is_empty]))
    parts = list(merged.geoms) if hasattr(merged, 'geoms') else [merged]
    for p in parts:
        if p.geom_type == 'LineString' and len(p.coords) >= 2:
            rail_lines.append({'line': line_nm, 'operator': op_nm, 'geometry': p})
rail_gdf = gpd.GeoDataFrame(rail_lines, crs='EPSG:4326')
rail_gdf.to_file(os.path.join(OUT_DIR, 'rail.geojson'), driver='GeoJSON')
print('Rail lines:', len(rail_gdf), collections.Counter(rail_gdf['line']))

sta = load_shp(os.path.join(EXTRA_DIR, 'N02-24_GML/UTF-8/N02-24_Station.shp'), 'utf-8')
sta_in = sta[sta.intersects(both_geom.buffer(0.002))].copy()
# 駅ポリラインの代表点（同一駅名は集約）
sta_rows = []
for (st_nm, line_nm, op_nm), grp in sta_in.groupby(['N02_005', 'N02_003', 'N02_004']):
    pt = grp.geometry.union_all().representative_point()
    sta_rows.append({
        'cat': '駅', 'name': f'{st_nm}駅', 'raw_name': st_nm,
        'line': line_nm, 'operator': op_nm, 'city': city_of(pt) or '紀の川市',
        'note': f'{op_nm} {line_nm}（国土数値情報 N02-24・令和6年）',
        'lat': round(pt.y, 6), 'lon': round(pt.x, 6), 'geometry': pt
    })
sta_gdf = gpd.GeoDataFrame(sta_rows, crs='EPSG:4326')
print('Stations:', len(sta_gdf), [r['name'] for r in sta_rows])

# 2) 公共施設
pub_rows = []

def add_pt(cat, name, pt, note='', addr=''):
    c = city_of(pt)
    if not c:
        return
    pub_rows.append({
        'cat': cat, 'name': name, 'city': c, 'address': addr, 'note': note,
        'lat': round(pt.y, 6), 'lon': round(pt.x, 6), 'geometry': pt
    })

# 2-a) 市役所・支所・出張所 (P34-14)
p34 = load_shp(glob.glob(os.path.join(EXTRA_DIR, 'P34-14_30_GML/**/*.shp'), recursive=True)[0], 'cp932')
for _, r in p34[p34.intersects(both_geom.buffer(0.001))].iterrows():
    kind = '市役所' if str(r['P34_002']) == '1' else '支所・出張所'
    add_pt('市役所・支所', str(r['P34_003']), r.geometry.representative_point(),
           note=f'{kind}（国土数値情報 P34-14）', addr=str(r['P34_004'] or ''))

# 2-b) 郵便局 (P30-13)
p30 = load_shp(glob.glob(os.path.join(EXTRA_DIR, 'P30-13_30/**/*.shp'), recursive=True)[0], 'cp932')
for _, r in p30[p30.intersects(both_geom.buffer(0.001))].iterrows():
    nm = str(r['P30_005'] or '').strip()
    ad = str(r['P30_006'] or '').strip()
    add_pt('郵便局', nm, r.geometry.representative_point(),
           note='郵便局（国土数値情報 P30-13）', addr=ad)

# 2-c) 学校・こども園・幼稚園 (P29-23 令和5年最新・UTF-8)
P29_TYPE = {
    '16001': '小学校', '16002': '中学校', '16003': '中等教育学校', '16004': '高等学校',
    '16005': '高等専門学校', '16006': '短期大学', '16007': '大学', '16011': '幼稚園',
    '16012': '特別支援学校', '16013': '認定こども園', '16015': '専修学校', '16016': '各種学校',
}
p29 = load_shp(glob.glob(os.path.join(EXTRA_DIR, 'P29-23_30_GML/**/*.shp'), recursive=True)[0], 'utf-8')
for _, r in p29[p29.intersects(both_geom.buffer(0.001))].iterrows():
    nm = str(r['P29_004'] or '').strip()
    ad = str(r['P29_005'] or '').strip()
    tp = P29_TYPE.get(str(r['P29_003']), '学校')
    add_pt('学校・こども園', nm, r.geometry.representative_point(),
           note=f'{tp}（国土数値情報 P29-23・令和5年）', addr=ad)

# 2-d) 警察・消防・図書館・資料館 (P02-06 平成18年データ)
P02_KEEP = {
    '03002': ('図書館・公園等', '資料館'),
    '03003': ('図書館・公園等', '図書館'),
    '14002': ('警察・消防', '警察署'),
    '14003': ('警察・消防', '交番'),
    '14004': ('警察・消防', '駐在所'),
    '15001': ('警察・消防', '消防本部'),
    '15002': ('警察・消防', '消防署'),
}
p02 = load_shp(glob.glob(os.path.join(EXTRA_DIR, 'P02-06_30_GML/**/*.shp'), recursive=True)[0], 'cp932')
for _, r in p02[p02.intersects(both_geom.buffer(0.001))].iterrows():
    cd = str(r['P02_003'])
    if cd not in P02_KEEP:
        continue
    cat, tp = P02_KEEP[cd]
    nm = str(r['P02_004'] or '').strip()
    ad = str(r['P02_005'] or '').strip()
    # 名称に旧町表記がある可能性があるため注記
    add_pt(cat, nm, r.geometry.representative_point(),
           note=f'{tp}（国土数値情報 P02-06・平成18年 ※旧町名表記あり）', addr=ad)

# 2-e) 都市公園 (P13-11)
p13 = load_shp(glob.glob(os.path.join(EXTRA_DIR, 'P13-11_30_GML/**/*.shp'), recursive=True)[0], 'cp932')
for _, r in p13[p13.intersects(both_geom.buffer(0.001))].iterrows():
    nm = str(r['P13_003'] or '').strip()
    area = r.get('P13_008')
    area_s = f'・面積約{float(area)/10000:.1f}ha' if area and str(area).replace('.','').isdigit() else ''
    add_pt('図書館・公園等', nm, r.geometry.representative_point(),
           note=f'都市公園{area_s}（国土数値情報 P13-11）', addr='')

pub_gdf = gpd.GeoDataFrame(pub_rows, crs='EPSG:4326')
pub_gdf.to_file(os.path.join(OUT_DIR, 'public_facilities.geojson'), driver='GeoJSON')
print('Public facilities total:', len(pub_gdf))
print('By cat:', collections.Counter(pub_gdf['cat']))
print('By city:', collections.Counter(pub_gdf['city']))

# 3) SVG座標データとして保存 (map_svg_data.json の投影関数を使用)
with open(os.path.join(OUT_DIR, 'map_svg_data.json'), 'r', encoding='utf-8') as f:
    D = json.load(f)
PROJ = D['proj']

def proj(lat, lon):
    dl = lon - PROJ['lon0']
    da = lat - PROJ['lat0']
    v = [dl, da, dl * dl, dl * da, da * da, 1.0]
    return round(sum(v[i] * PROJ['cx'][i] for i in range(6)), 1), round(sum(v[i] * PROJ['cy'][i] for i in range(6)), 1)

def geom_to_d(geom, dec=1):
    coords = list(geom.coords)
    if len(coords) < 2:
        return ''
    pts = [proj(lat, lon) for lon, lat in coords]
    fmt = f'{{:.{dec}f}}'
    s = [f'M{fmt.format(pts[0][0])},{fmt.format(pts[0][1])}']
    px, py = pts[0]
    for x, y in pts[1:]:
        dx, dy = round(x - px, dec), round(y - py, dec)
        if dx == 0 and dy == 0:
            continue
        s.append(f'l{dx:g},{dy:g}')
        px, py = round(px + dx, dec), round(py + dy, dec)
    return ''.join(s) if len(s) >= 2 else ''

# Check minor_roads alignment! (compare mean lat/lon of minor_roads vs Uchita center)
mr = gpd.read_file(os.path.join(OUT_DIR, 'minor_roads.geojson')).to_crs('EPSG:4326')
mid_d_parts, loc_d_parts = [], []
for _, r in mr.iterrows():
    if r.geometry.geom_type == 'LineString':
        d_str = geom_to_d(r.geometry, dec=1)
        if d_str:
            if r['cls'] == 'mid':
                mid_d_parts.append(d_str)
            else:
                loc_d_parts.append(d_str)
mid_d = ''.join(mid_d_parts)
loc_d = ''.join(loc_d_parts)
print(f'SVG minor road path lengths: mid={len(mid_d)} bytes, local={len(loc_d)} bytes')

# Check minor_roads y-bounds vs kino bounds
mr_b = mr.total_bounds
ki_b = gpd.GeoSeries([both_geom], crs='EPSG:4326').total_bounds
print('Both bounds:       ', [round(v, 4) for v in ki_b])
print('Minor roads bounds:', [round(v, 4) for v in mr_b])

rail_svg = []
for _, r in rail_gdf.iterrows():
    d_str = geom_to_d(r.geometry, dec=1)
    if d_str:
        rail_svg.append({'line': r['line'], 'op': r['operator'], 'd': d_str})

stations_svg = []
for r in sta_rows:
    x, y = proj(r['lat'], r['lon'])
    stations_svg.append({
        'name': r['name'], 'raw': r['raw_name'], 'line': r['line'], 'op': r['operator'],
        'city': r['city'], 'note': r['note'], 'lat': r['lat'], 'lon': r['lon'], 'x': x, 'y': y
    })

pub_svg = []
for r in pub_rows:
    x, y = proj(r['lat'], r['lon'])
    pub_svg.append({
        'cat': r['cat'], 'name': r['name'], 'city': r['city'], 'addr': r['address'],
        'note': r['note'], 'lat': r['lat'], 'lon': r['lon'], 'x': x, 'y': y
    })

out_json = os.path.join(OUT_DIR, 'base_extra_svg.json')
with open(out_json, 'w', encoding='utf-8') as f:
    json.dump({
        'mid_d': mid_d, 'local_d': loc_d,
        'rail': rail_svg, 'stations': stations_svg, 'public': pub_svg
    }, f, ensure_ascii=False, separators=(',', ':'))
print('Saved:', out_json, os.path.getsize(out_json), 'bytes')
