import collections
import csv
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
import warnings

import geopandas as gpd
from pyproj import Transformer
from shapely.geometry import Point

warnings.filterwarnings('ignore')

BASE_DIR = '/home/antigravity/kinokawa_map'
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUT_DIR = os.path.join(BASE_DIR, 'output')

RECRUIT_CSV = '/home/antigravity/upload/a3cf6987-eac2-4298-b4dc-094d59549f77/kinokawa_recruit-cmrkkz.csv'
SIGNBOARD_MD = '/home/antigravity/upload/a3cf6987-eac2-4298-b4dc-094d59549f77/signboards_csv-s97hk3.md'

# 既存514件＆旧5町ポリゴン
with open(os.path.join(DATA_DIR, 'facilities_514.json'), 'r', encoding='utf-8') as f:
    facs = json.load(f)

towns = gpd.read_file(os.path.join(OUT_DIR, 'kinokawa_former_towns.geojson')).to_crs('EPSG:4326')
def find_town(lat, lon):
    pt = Point(lon, lat)
    for _, r in towns.iterrows():
        if r.geometry.contains(pt):
            return r['label']
    # nearest fallback
    d_min, lbl = 1e9, '紀の川市'
    for _, r in towns.iterrows():
        d = r.geometry.distance(pt)
        if d < d_min:
            d_min, lbl = d, r['label']
    return lbl

def norm_addr(s):
    s = str(s or '').strip()
    s = s.translate(str.maketrans('０１２３４５６７８９ー－−―‐　', '0123456789----- '))
    s = re.sub(r'^和歌山県', '', s)
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'番地', '-', s)
    s = re.sub(r'-+$', '', s)
    return s

# 住所キャッシュ（既存514件から構築）
addr_cache = {}
name_cache = {}
for r in facs:
    if r.get('city', '紀の川市') != '紀の川市':
        continue
    base_a = re.sub(r'(特別養護老人ホーム|ケアハウス|GrandHome|岡ビル|クルーセ|ロクイチビル|瑞穂ビル|百式楼|貴志川リハビリテーション病院).*$', '', norm_addr(r['address']))
    if base_a:
        addr_cache[base_a] = (r['lat'], r['lon'], r['town'])
    nm_k = re.sub(r'\s+', '', r['name'])
    name_cache[nm_k] = (r['lat'], r['lon'], r['town'])

def gsi_geocode(addr):
    q = urllib.parse.quote(addr)
    url = f'https://msearch.gsi.go.jp/address-search/AddressSearch?q={q}'
    req = urllib.request.Request(url, headers={'User-Agent': 'kinokawa-map-builder/1.0'})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    if not data:
        return None
    lon, lat = data[0]['geometry']['coordinates']
    title = data[0]['properties'].get('title', '')
    return lat, lon, title

# ===== 1) 求人情報 (16件) =====
with open(RECRUIT_CSV, 'r', encoding='utf-8-sig') as f:
    rec_rows = list(csv.DictReader(f))

recruit_out = []
for r in rec_rows:
    rid = r['案件ID'].strip()
    fac_name = (r['事業所名'] or '').strip()
    fac_addr = (r['事業所住所'] or '').strip()
    corp_name = (r['法人名'] or '').strip()
    corp_addr = (r['法人住所'] or '').strip()
    emp = (r['雇用形態'] or '').strip()
    kind = 'ボランティア' if 'ボランティア' in emp else 'パート・雇用'

    use_addr = fac_addr if fac_addr else corp_addr
    addr_note = '' if fac_addr else '事業所住所空欄のため法人住所を使用'
    if use_addr and not use_addr.startswith('和歌山県'):
        full_addr = '和歌山県' + use_addr
    else:
        full_addr = use_addr

    na = norm_addr(full_addr)
    lat = lon = town = geo_src = None
    # 1) 既存施設住所一致
    if na in addr_cache:
        lat, lon, town = addr_cache[na]
        geo_src = '既存施設座標一致'
    # 2) 既存施設名一致
    if lat is None and fac_name:
        nk = re.sub(r'\s+', '', fac_name)
        if nk in name_cache:
            lat, lon, town = name_cache[nk]
            geo_src = '既存施設名一致'
    # 3) 国土地理院API
    if lat is None and full_addr:
        g = gsi_geocode(full_addr)
        time.sleep(0.15)
        if g:
            lat, lon, gtitle = g
            town = find_town(lat, lon)
            geo_src = f'国土地理院API ({gtitle})'
    if lat is None:
        raise RuntimeError(f'Failed to geocode recruit {rid}: {full_addr}')

    recruit_out.append({
        'id': rid,
        'title': r['タイトル'].strip(),
        'kind': kind,
        'name': fac_name if fac_name else corp_name,
        'corp': corp_name,
        'address': full_addr,
        'addr_note': addr_note,
        'town': town,
        'pub_date': r['公開日'].strip(),
        'upd_date': r['更新日'].strip(),
        'job_type': r['職種'].strip(),
        'work': r['仕事内容'].strip(),
        'detail': r['詳細'].strip(),
        'pickup': r['送迎業務の有無'].strip(),
        'pickup_note': r['送迎に関する記載'].strip(),
        'commute_pickup': r['通勤送迎の記載'].strip(),
        'license': r['運転免許の要否'].strip(),
        'emp_type': emp,
        'qual': r['必要な資格・経験など'].strip(),
        'pay': r['報酬等'].strip(),
        'commute_pay': r['通勤手当'].strip(),
        'work_days': r['勤務日'].strip(),
        'work_hours': r['勤務時間'].strip(),
        'holiday': r['定休'].strip(),
        'deadline': r['締め切り'].strip(),
        'message': r['企業からのメッセージ'].strip(),
        'url': r['URL'].strip(),
        'lat': round(lat, 6),
        'lon': round(lon, 6),
        'geo_src': geo_src,
    })

print('Recruit records:', len(recruit_out))
print('Recruit by kind:', collections.Counter(r['kind'] for r in recruit_out))
print('Recruit by town:', collections.Counter(r['town'] for r in recruit_out))
for r in recruit_out:
    print(f"  [{r['id']}] {r['kind']} | {r['name']} | {r['town']} | {r['lat']},{r['lon']} | {r['geo_src']}")

with open(os.path.join(DATA_DIR, 'recruit_geocoded.json'), 'w', encoding='utf-8') as f:
    json.dump(recruit_out, f, ensure_ascii=False, indent=2)

rec_gdf = gpd.GeoDataFrame(recruit_out, geometry=[Point(r['lon'], r['lat']) for r in recruit_out], crs='EPSG:4326')
rec_gdf.to_file(os.path.join(OUT_DIR, 'recruit.geojson'), driver='GeoJSON')

# ===== 2) 看板位置データ (608件: EPSG:4301 -> EPSG:4326) =====
md_txt = open(SIGNBOARD_MD, 'r', encoding='utf-8').read()
m = re.search(r'```csv\n(.*?)\n```', md_txt, re.S)
assert m, 'No CSV block in signboards markdown'
sb_rows = list(csv.DictReader(io.StringIO(m.group(1))))

tr = Transformer.from_crs('EPSG:4301', 'EPSG:4326', always_xy=True)

def sb_group(kind):
    k = kind.strip()
    if k in ('パネル', '既設パネル'):
        return 'パネル'
    if k == '路面サイン':
        return '路面サイン'
    if k in ('既設ポール', 'ポール', 'シート直'):
        return 'ポール・シート直'
    return 'その他'

sb_out = []
for r in sb_rows:
    rx = float(r['X'].strip())
    ry = float(r['Y'].strip())
    wlon, wlat = tr.transform(rx, ry)
    kind = r['看板種類'].strip()
    sb_out.append({
        'no': r['NO'].strip(),
        'name': r['名称'].strip(),
        'area': r['エリア'].strip(),
        'kind': kind,
        'group': sb_group(kind),
        'memo': r['メモ'].strip(),
        'raw_x': rx,
        'raw_y': ry,
        'lat': round(wlat, 6),
        'lon': round(wlon, 6),
    })

print('\nSignboards:', len(sb_out))
print('Signboards by group:', collections.Counter(r['group'] for r in sb_out))
print('Signboards by kind:', collections.Counter(r['kind'] for r in sb_out))
print('Signboards by area:', collections.Counter(r['area'] for r in sb_out))

with open(os.path.join(DATA_DIR, 'signboards_wgs84.json'), 'w', encoding='utf-8') as f:
    json.dump(sb_out, f, ensure_ascii=False, indent=2)

sb_gdf = gpd.GeoDataFrame(sb_out, geometry=[Point(r['lon'], r['lat']) for r in sb_out], crs='EPSG:4326')
sb_gdf.to_file(os.path.join(OUT_DIR, 'signboards.geojson'), driver='GeoJSON')

# Save per-group GeoJSON under output/layers_extra/
extra_layer_dir = os.path.join(OUT_DIR, 'layers_extra')
os.makedirs(extra_layer_dir, exist_ok=True)
for k, g in rec_gdf.groupby('kind'):
    g.to_file(os.path.join(extra_layer_dir, f'求人_{k}.geojson'), driver='GeoJSON')
for k, g in sb_gdf.groupby('group'):
    g.to_file(os.path.join(extra_layer_dir, f'看板_{k}.geojson'), driver='GeoJSON')

print('\nSaved GeoJSONs in output/ and output/layers_extra/')
