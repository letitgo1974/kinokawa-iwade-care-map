import html as html_lib
import json
import math
import os
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUT_DIR = os.path.join(BASE_DIR, 'output')

with open(os.path.join(OUT_DIR, 'map_svg_data.json'), 'r', encoding='utf-8') as f:
    D = json.load(f)
with open(os.path.join(OUT_DIR, 'base_extra_svg.json'), 'r', encoding='utf-8') as f:
    EXTRA_BASE = json.load(f)
with open(os.path.join(DATA_DIR, 'facilities_514.json'), 'r', encoding='utf-8') as f:
    FAC_RECS = json.load(f)
with open(os.path.join(DATA_DIR, 'recruit_geocoded.json'), 'r', encoding='utf-8') as f:
    REC_RECS = json.load(f)
with open(os.path.join(DATA_DIR, 'signboards_wgs84.json'), 'r', encoding='utf-8') as f:
    SB_RECS = json.load(f)
with open(os.path.join(DATA_DIR, 'isj_kino_iwade_packed.txt'), 'r', encoding='utf-8') as f:
    OFFLINE_ADDR_PACKED = f.read().strip()

GTFS_JSON_PATH = os.path.join(DATA_DIR, 'gtfs_bus_layers.json')
if os.path.exists(GTFS_JSON_PATH):
    with open(GTFS_JSON_PATH, 'r', encoding='utf-8') as f:
        GTFS_DATA = json.load(f)
else:
    GTFS_DATA = {'feed_info': {}, 'routes': [], 'stops': []}
GTFS_FEED = GTFS_DATA.get('feed_info', {})
GTFS_ROUTES = GTFS_DATA.get('routes', [])
GTFS_STOPS = GTFS_DATA.get('stops', [])

W = D['w']
H = D['h']
WIDTH_M = D['width_m']
KINO_BOX = D.get('kino_box', [170, 175, 830, 755])
PROJ = D['proj']

def project_latlon(lat, lon):
    dl = lon - PROJ['lon0']
    da = lat - PROJ['lat0']
    v = [dl, da, dl * dl, dl * da, da * da, 1.0]
    return sum(v[i] * PROJ['cx'][i] for i in range(6)), sum(v[i] * PROJ['cy'][i] for i in range(6))

# 紀の川市＋岩出市の全体バウンディングボックス
all_xy = [project_latlon(r['lat'], r['lon']) for r in FAC_RECS]
fx0, fx1 = min(p[0] for p in all_xy), max(p[0] for p in all_xy)
fy0, fy1 = min(p[1] for p in all_xy), max(p[1] for p in all_xy)
BOTH_BOX = [round(min(KINO_BOX[0], fx0) - 35, 1), round(min(KINO_BOX[1], fy0) - 35, 1),
            round(max(KINO_BOX[2], fx1) + 25, 1), round(max(KINO_BOX[3], fy1) + 25, 1)]
bcx, bcy = (BOTH_BOX[0] + BOTH_BOX[2]) / 2, (BOTH_BOX[1] + BOTH_BOX[3]) / 2
bw, bh = BOTH_BOX[2] - BOTH_BOX[0], BOTH_BOX[3] - BOTH_BOX[1]
init_w, init_h = round(bw * 1.12, 1), round(bh * 1.12, 1)
init_x, init_y = round(bcx - init_w / 2, 1), round(bcy - init_h / 2, 1)
INIT_VB = f'{init_x} {init_y} {init_w} {init_h}'

def esc(s):
    return html_lib.escape(str(s if s is not None else ''), quote=True)

# 全26属性定義 (id, category, color, shape, short_label, group_kind, base_scale)
CAT_DEFS = [
    ('grp-fac-0',  'デイサービス',                       '#e11d48', 'circle',      'デイサービス',       'care',   0.92),
    ('grp-fac-17', '通所リハ（デイケア）',               '#f97316', 'sqdot',       '通所リハ(デイケア)', 'care',   0.92),
    ('grp-fac-1',  '特別養護老人ホーム',                 '#2563eb', 'square',      '特別養護老人ホーム', 'care',   1.00),
    ('grp-fac-18', '老健・介護医療院',                   '#1e3a8a', 'cross_sq',    '老健・介護医療院',   'care',   1.00),
    ('grp-fac-19', 'グループホーム',                     '#0f766e', 'house',       'グループホーム',     'care',   0.98),
    ('grp-fac-2',  'ケアハウス',                         '#059669', 'diamond',     'ケアハウス',         'care',   1.04),
    ('grp-fac-3',  '有料老人ホーム',                     '#7c3aed', 'square',      '有料老人ホーム',     'care',   0.92),
    ('grp-fac-4',  'サービス付き高齢者向け住宅',         '#ea580c', 'diamond',     'サ高住',             'care',   0.94),
    ('grp-fac-20', 'ショートステイ',                     '#0369a1', 'tri_down',    'ショートステイ',     'care',   0.92),
    ('grp-fac-5',  '通所型サービスC',                    '#0d9488', 'tri',         '通所型サービスC',    'care',   0.92),
    ('grp-fac-24', '訪問型サービスC',                    '#14b8a6', 'tri_down',    '訪問型サービスC',    'care',   0.92),
    ('grp-fac-6',  '通所型サービスA',                    '#c026d3', 'circle',      '通所型サービスA',    'care',   0.80),
    ('grp-fac-25', '訪問型サービスA',                    '#9333ea', 'circle_ring', '訪問型サービスA',    'care',   0.86),
    ('grp-fac-7',  '居宅介護支援事業所',                 '#4338ca', 'plus',        '居宅介護支援',       'care',   0.92),
    ('grp-fac-21', '介護予防支援事業所',                 '#4f46e5', 'ring',        '介護予防支援',       'care',   0.92),
    ('grp-fac-8',  '訪問介護',                           '#0284c7', 'circle',      '訪問介護',           'care',   0.80),
    ('grp-fac-22', '訪問リハビリテーション',             '#15803d', 'tri_down',    '訪問リハビリ',       'care',   1.02),
    ('grp-fac-23', '福祉用具貸与・販売',                 '#854d0e', 'rect_h',      '福祉用具貸与・販売', 'care',   0.92),
    ('grp-fac-9',  'その他介護サービス',                 '#65a30d', 'tri',         'その他介護(3種)',    'care',   0.88),
    ('grp-fac-10', '訪問看護事業所',                     '#0891b2', 'diamond',     '訪問看護',           'med',    0.88),
    ('grp-fac-11', '病院',                               '#dc2626', 'medplus',     '病院',               'med',    1.15),
    ('grp-fac-12', 'クリニック',                         '#f59e0b', 'circle',      'クリニック',         'med',    0.68),
    ('grp-fac-13', 'てくてく体操活動拠点',               '#16a34a', 'hex',         'てくてく体操',       'act',    0.82),
    ('grp-fac-14', 'わかやまシニアエクササイズ活動拠点', '#db2777', 'star',        'シニアエクササイズ', 'act',    0.94),
    ('grp-fac-15', 'サロン活動拠点（R7.9更新）',         '#b45309', 'house',       'サロン活動拠点',     'act',    0.84),
    ('grp-fac-16', '廃止場所',                           '#64748b', 'xcircle',     '廃止場所',           'closed', 0.78),
]
DEFAULT_OFF_IDS = {c[0] for c in CAT_DEFS}
CAT_BY_NAME = {c[1]: c for c in CAT_DEFS}

def shape_svg(shape, color, scale=1.0):
    if shape == 'circle':
        return f'<circle r="{5.5*scale:.1f}" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
    if shape == 'circle_ring':
        return (
            f'<circle r="{5.6*scale:.1f}" fill="#fff" stroke="{color}" stroke-width="{2.4*scale:.1f}"/>'
            f'<circle r="{1.5*scale:.1f}" fill="{color}"/>'
        )
    if shape == 'square':
        s = 4.9 * scale
        return f'<rect x="{-s:.1f}" y="{-s:.1f}" width="{2*s:.1f}" height="{2*s:.1f}" rx="1.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
    if shape == 'sqdot':
        s = 4.9 * scale
        return (
            f'<rect x="{-s:.1f}" y="{-s:.1f}" width="{2*s:.1f}" height="{2*s:.1f}" rx="1.5" fill="{color}" stroke="#fff" stroke-width="1.4"/>'
            f'<circle r="{2.0*scale:.1f}" fill="#fff"/>'
        )
    if shape == 'cross_sq':
        s = 5.4 * scale
        w, l = 1.8 * scale, 3.8 * scale
        return (
            f'<rect x="{-s:.1f}" y="{-s:.1f}" width="{2*s:.1f}" height="{2*s:.1f}" rx="2.0" fill="{color}" stroke="#fff" stroke-width="1.6"/>'
            f'<rect x="{-w/2:.1f}" y="{-l:.1f}" width="{w:.1f}" height="{2*l:.1f}" fill="#fff" rx="0.4"/>'
            f'<rect x="{-l:.1f}" y="{-w/2:.1f}" width="{2*l:.1f}" height="{w:.1f}" fill="#fff" rx="0.4"/>'
        )
    if shape == 'rect_h':
        w, h = 6.2 * scale, 4.2 * scale
        return f'<rect x="{-w:.1f}" y="{-h:.1f}" width="{2*w:.1f}" height="{2*h:.1f}" rx="1.8" fill="{color}" stroke="#fff" stroke-width="1.4"/>'
    if shape == 'diamond':
        r = 6.4 * scale
        return f'<polygon points="0,{-r:.1f} {r:.1f},0 0,{r:.1f} {-r:.1f},0" fill="{color}" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>'
    if shape == 'ring':
        r = 6.2 * scale
        return (
            f'<polygon points="0,{-r:.1f} {r:.1f},0 0,{r:.1f} {-r:.1f},0" fill="{color}" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/>'
            f'<circle r="{2.2*scale:.1f}" fill="#fff"/>'
        )
    if shape == 'tri':
        return f'<polygon points="0,{-6.4*scale:.1f} {6.0*scale:.1f},{4.6*scale:.1f} {-6.0*scale:.1f},{4.6*scale:.1f}" fill="{color}" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>'
    if shape == 'tri_down':
        return f'<polygon points="0,{6.4*scale:.1f} {6.0*scale:.1f},{-4.6*scale:.1f} {-6.0*scale:.1f},{-4.6*scale:.1f}" fill="{color}" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>'
    if shape == 'plus':
        a, b = 5.8 * scale, 2.2 * scale
        pts = f'{-b:.1f},{-a:.1f} {b:.1f},{-a:.1f} {b:.1f},{-b:.1f} {a:.1f},{-b:.1f} {a:.1f},{b:.1f} {b:.1f},{b:.1f} {b:.1f},{a:.1f} {-b:.1f},{a:.1f} {-b:.1f},{b:.1f} {-a:.1f},{b:.1f} {-a:.1f},{-b:.1f} {-b:.1f},{-b:.1f}'
        return f'<polygon points="{pts}" fill="{color}" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/>'
    if shape == 'medplus':
        r = 6.8 * scale
        w, l = 1.9 * scale, 4.3 * scale
        return (
            f'<circle r="{r:.1f}" fill="{color}" stroke="#fff" stroke-width="1.8"/>'
            f'<rect x="{-w/2:.1f}" y="{-l:.1f}" width="{w:.1f}" height="{2*l:.1f}" fill="#fff" rx="0.5"/>'
            f'<rect x="{-l:.1f}" y="{-w/2:.1f}" width="{2*l:.1f}" height="{w:.1f}" fill="#fff" rx="0.5"/>'
        )
    if shape == 'hex':
        r = 6.0 * scale
        pts = ' '.join(f'{r*math.cos(math.radians(60*i-30)):.1f},{r*math.sin(math.radians(60*i-30)):.1f}' for i in range(6))
        return f'<polygon points="{pts}" fill="{color}" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/>'
    if shape == 'star':
        ro, ri = 7.2 * scale, 3.2 * scale
        pts = ' '.join(
            f'{(ro if i%2==0 else ri)*math.cos(math.radians(36*i-90)):.1f},{(ro if i%2==0 else ri)*math.sin(math.radians(36*i-90)):.1f}'
            for i in range(10)
        )
        return f'<polygon points="{pts}" fill="{color}" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/>'
    if shape == 'house':
        s = 5.6 * scale
        pts = f'0,{-s*1.12:.1f} {s:.1f},{-s*0.2:.1f} {s*0.82:.1f},{s*0.92:.1f} {-s*0.82:.1f},{s*0.92:.1f} {-s:.1f},{-s*0.2:.1f}'
        return f'<polygon points="{pts}" fill="{color}" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/>'
    if shape == 'xcircle':
        r = 5.8 * scale
        d = 2.7 * scale
        return (
            f'<circle r="{r:.1f}" fill="{color}" stroke="#fff" stroke-width="1.4" opacity="0.9"/>'
            f'<path d="M{-d:.1f},{-d:.1f} L{d:.1f},{d:.1f} M{d:.1f},{-d:.1f} L{-d:.1f},{d:.1f}" stroke="#fff" stroke-width="1.7" stroke-linecap="round"/>'
        )
    return f'<circle r="5.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>'

def swatch_svg(shape, color):
    return f'<svg width="16" height="16" viewBox="-9 -9 18 18" style="flex-shrink:0;" aria-hidden="true">{shape_svg(shape, color, 1.0)}</svg>'

# 同一座標（小数第5位丸め・約1m以内）分散
by_coord = defaultdict(list)
for idx, r in enumerate(FAC_RECS):
    by_coord[(round(r['lat'], 5), round(r['lon'], 5))].append(idx)

disp_coords = {}
cluster_counts = {}
for k, idxs in by_coord.items():
    ox, oy = project_latlon(k[0], k[1])
    n = len(idxs)
    for j, idx in enumerate(idxs):
        cluster_counts[idx] = n
        if n == 1:
            disp_coords[idx] = (round(ox, 1), round(oy, 1))
        else:
            rad = 5.4 if n <= 4 else (7.6 if n <= 8 else 9.6)
            ang = 2 * math.pi * j / n - math.pi / 2
            disp_coords[idx] = (round(ox + rad * math.cos(ang), 1), round(oy + rad * math.sin(ang), 1))

cluster_lines = []
for k, idxs in by_coord.items():
    if len(idxs) > 1:
        ox, oy = project_latlon(k[0], k[1])
        cluster_lines.append(f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="1.5" fill="#334155" opacity="0.4" pointer-events="none"/>')
        for idx in idxs:
            dx, dy = disp_coords[idx]
            cluster_lines.append(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{dx}" y2="{dy}" stroke="#475569" stroke-width="0.6" opacity="0.4" pointer-events="none"/>')

fac_groups = {gid: [] for gid, *_ in CAT_DEFS}
cat_counts = {cat: 0 for _, cat, *_ in CAT_DEFS}
fac_meta_js = []
for idx, r in enumerate(FAC_RECS):
    cat = r['category']
    gid, _, col, shape, short_lbl, gkind, bsc = CAT_BY_NAME[cat]
    cat_counts[cat] += 1
    dx, dy = disp_coords[idx]
    fac_groups[gid].append(
        f'<g class="dyn-fac" data-idx="{idx}" data-x="{dx}" data-y="{dy}" '
        f'transform="translate({dx},{dy})" data-pick="1" data-fac="1" style="cursor:pointer;">'
        f'<circle r="10" fill="transparent"/>{shape_svg(shape, col, bsc)}</g>'
    )
    fac_meta_js.append({
        'i': idx, 'c': cat, 'g': gid, 'sub': r['subtype'], 'n': r['name'],
        'z': r['zip'], 'a': r['address'], 'p': r['phone'], 't': r['town'],
        'city': r.get('city', '紀の川市'), 'st': r.get('status', ''),
        'm': r['note'], 'lat': r['lat'], 'lon': r['lon'],
        'x': dx, 'y': dy, 'sn': cluster_counts[idx], 'col': col, 'sh': shape,
    })

# ベースマップ静的SVG
TOWN_COLORS = {'30321':'#e2efe0','30322':'#f6f0dc','30323':'#f4e3d7','30324':'#ebe5f3','30325':'#deecee'}
RIV_LABEL = {'1':'一級河川・直轄区間','2':'一級河川・指定区間','4':'準用河川等','0':'その他流路'}
ROAD_STYLE = {
    'highway':         ('hw',    '#1e7a50', '高速・高規格道路'),
    'national':        ('nat',   '#cf4a32', '一般国道'),
    'pref_major':      ('pm',    '#d4941a', '主要地方道'),
    'pref_general':    ('other', '#6d7f8e', '一般県道'),
    'municipal':       ('other', '#7f8c96', '指定市町村道'),
    'national_supp':   ('supp',  '#c84e37', '一般国道（H7補完）'),
    'pref_major_supp': ('supp',  '#c9962b', '主要地方道（H7補完）'),
}

admin_paths = []
kino_path_d, iwade_path_d = '', ''
for a in D['admin']:
    if a['code'] == '30208':
        fill, sw, sc = '#ffffff', '0.9', '#bcc3c7'
        kino_path_d = a['d']
    elif a['code'] == '30209':
        fill, sw, sc = '#e5edf4', '1.3', '#526a82'
        iwade_path_d = a['d']
    else:
        fill, sw, sc = '#eceeeb', '0.9', '#bcc3c7'
    admin_paths.append(
        f'<path d="{a["d"]}" fill="{fill}" stroke="{sc}" stroke-width="{sw}" '
        f'data-pick="1" data-title="{esc(a["pref"] + " " + a["name"])}" data-badge="行政区域" data-color="#475569" '
        f'data-short="行政区域コード: {esc(a["code"])}"/>'
    )

town_paths, town_borders = [], []
for t in D['towns']:
    town_paths.append(
        f'<path d="{t["d"]}" fill="{TOWN_COLORS.get(t["code"], "#e8eef2")}" stroke="none" '
        f'data-pick="1" data-title="紀の川市 {esc(t["name"])}地区" data-badge="旧5町地区" data-color="#334155" '
        f'data-short="約 {t["area"]:.1f} km²（N03-2000）"/>'
    )
    town_borders.append(f'<path d="{t["d"]}" fill="none" stroke="#5b6b7a" stroke-width="1.05" stroke-dasharray="5,3" pointer-events="none"/>')

pref_svg = f'<path d="{D["pref_d"]}" fill="none" stroke="#8b5e6b" stroke-width="1.3" stroke-dasharray="6,2.5,1.5,2.5" opacity="0.82" pointer-events="none"/>' if D.get('pref_d') else ''

riv_groups = {'1': [], '2': [], 'other': []}
for r in D['rivers']:
    t, ik = str(r['t']), int(r['ik'])
    key = '1' if t == '1' else ('2' if t == '2' else 'other')
    if t == '1' and ik:
        riv_groups[key].append(f'<path class="rv-halo" d="{r["d"]}"/>')
    pick_attr = f' data-pick-line="1" data-hit-w="{12 if t=="1" else 8}" data-title="{esc(r["n"])}" data-badge="{esc(RIV_LABEL.get(t,"河川"))}" data-color="#1f6fa8"' if (ik and (t in ('1','2') or r['n'] != '名称不明')) else ''
    riv_groups[key].append(f'<path class="rv-{key}-{"i" if ik else "o"}" d="{r["d"]}"{pick_attr}/>')

road_groups = {'supp': [], 'other': [], 'pm': [], 'nat': [], 'hw': []}
for rd in D['roads']:
    ck = rd['c']
    key, col, cat = ROAD_STYLE.get(ck, ROAD_STYLE['municipal'])
    road_groups[key].append(f'<path class="rc-{ck}" d="{rd["d"]}"/>')
    road_groups[key].append(f'<path class="rd-{ck}" d="{rd["d"]}" data-pick-line="1" data-hit-w="10" data-title="{esc(rd["n"])}" data-badge="{esc(cat)}" data-color="{col}" data-short="{esc(cat)}（{esc(rd["s"])}）"/>')

city_border_svg = ''
if iwade_path_d:
    city_border_svg += f'<path d="{iwade_path_d}" fill="none" stroke="#4a6078" stroke-width="1.6" stroke-dasharray="6,2.5" opacity="0.85" pointer-events="none"/>'
if kino_path_d:
    city_border_svg += f'<path d="{kino_path_d}" fill="none" stroke="#fff" stroke-width="3.6" opacity="0.65" pointer-events="none"/><path d="{kino_path_d}" fill="none" stroke="#22313f" stroke-width="2.1" pointer-events="none"/>'

ic_nodes_svg = []
for ic in D['ics']:
    r0 = 5.0 if 'JCT' in ic['n'] else 4.0
    yr = ic['y'] if ic['y'] else '-'
    ic_nodes_svg.append(
        f'<g class="dyn-pin" data-x="{ic["x"]}" data-y="{ic["ypx"]}" transform="translate({ic["x"]},{ic["ypx"]})" '
        f'data-pick="1" data-title="{esc(ic["n"])}" data-badge="IC・JCT" data-color="#1e7a50" data-short="供用開始: {esc(yr)}年（N06-24）">'
        f'<circle r="{r0+5}" fill="transparent"/><circle r="{r0}" fill="#fff" stroke="#1e7a50" stroke-width="1.9"/><circle r="1.5" fill="#1e7a50" pointer-events="none"/></g>'
    )

def make_label_svg(x, y, text, size, color, weight, halo, halo_w):
    return (
        f'<g class="dyn-lbl" data-x="{x}" data-y="{y}" transform="translate({x},{y})" pointer-events="none">'
        f'<text x="0" y="0" text-anchor="middle" dominant-baseline="central" font-size="{size}" font-weight="{weight}" '
        f'fill="{color}" stroke="{halo}" stroke-width="{halo_w}" paint-order="stroke">{esc(text)}</text></g>'
    )

lbl_town_svg = []
for t in D['towns']:
    lx, ly = t['lx'], t['ly']
    if t['code'] == '30325':
        lx, ly = round(lx - 10, 1), round(ly + 45, 1)
    lbl_town_svg.append(make_label_svg(lx, ly, t['name'], 15.5, '#243447', 700, '#fff', 3.2))
for n in D.get('neighbor_labels', []):
    if n['t'] == '岩出市':
        lbl_town_svg.append(make_label_svg(n['x'] + 45, n['y'] - 56, '岩出市', 14.5, '#1e3a5f', 700, '#fff', 3.2))
    else:
        lbl_town_svg.append(make_label_svg(n['x'], n['y'], n['t'], 12, '#5f6a73', 500, '#eceeeb', 2.6))
lbl_riv_svg = [make_label_svg(r['x'], r['y'], r['t'], 12.5 if r['b'] else 10, '#135584', 700 if r['b'] else 600, '#fff', 2.6) for r in D.get('riv_labels', [])]
IC_OFFSETS = {'紀の川IC':(0,-13),'紀の川東IC':(-10,-14),'かつらぎ西IC':(6,13),'岩出根来IC':(-10,-12),'紀北かつらぎIC':(0,-12),'泉南IC':(0,-12),'阪南IC':(0,12)}
lbl_ic_svg = [make_label_svg(round(ic['x']+IC_OFFSETS[ic['n']][0],1), round(ic['ypx']+IC_OFFSETS[ic['n']][1],1), ic['n'], 10.2, '#145a3b', 700, '#fff', 2.5) for ic in D['ics'] if ic['n'] in IC_OFFSETS]

# 描画順: 廃止場所(最背面・既定OFF) -> ... -> 病院(最前面)
RENDER_ORDER = [
    'grp-fac-16', 'grp-fac-15', 'grp-fac-13',
    'grp-fac-12', 'grp-fac-8', 'grp-fac-23', 'grp-fac-9', 'grp-fac-25', 'grp-fac-6',
    'grp-fac-24', 'grp-fac-5',
    'grp-fac-21', 'grp-fac-7', 'grp-fac-20', 'grp-fac-10', 'grp-fac-17', 'grp-fac-0',
    'grp-fac-22', 'grp-fac-14', 'grp-fac-19', 'grp-fac-3', 'grp-fac-4',
    'grp-fac-2', 'grp-fac-18', 'grp-fac-1', 'grp-fac-11'
]
fac_layer_svgs = ''.join(
    f'<g id="{gid}"{" style=\"display:none;\"" if gid in DEFAULT_OFF_IDS else ""}>{"".join(fac_groups[gid])}</g>'
    for gid in RENDER_ORDER
)

# 小道・鉄道・駅・公共施設（国土地理院 最適化ベクトルタイル＋国土数値情報 N02/P34/P30/P29/P02/P13）
minor_local_svg = f'<path class="rd-local" d="{EXTRA_BASE["local_d"]}"/>' if EXTRA_BASE.get('local_d') else ''
minor_mid_svg = f'<path class="rd-mid" d="{EXTRA_BASE["mid_d"]}"/>' if EXTRA_BASE.get('mid_d') else ''

rail_svg_parts = []
for rl in EXTRA_BASE.get('rail', []):
    rail_svg_parts.append(f'<path class="rail-base" d="{rl["d"]}"/>')
    rail_svg_parts.append(f'<path class="rail-dash" d="{rl["d"]}" data-pick-line="1" data-hit-w="8" data-title="{esc(rl["line"])}" data-badge="鉄道" data-color="#475569" data-short="{esc(rl["op"] + " " + rl["line"])}（N02-24）"/>')

sta_nodes_svg, sta_lbls_svg = [], []
STA_OFFSETS = {
    '岩出駅': (0, 12), '船戸駅': (-14, 10), '下井阪駅': (0, -11), '打田駅': (0, 12),
    '紀伊長田駅': (2, 12), '粉河駅': (0, -12), '名手駅': (0, -12),
    '大池遊園駅': (-22, 10), '西山口駅': (22, 9), '甘露寺前駅': (-22, -8), '貴志駅': (-16, -11),
}
extra_search_items = []
for st in EXTRA_BASE.get('stations', []):
    sx, sy = st['x'], st['y']
    sta_nodes_svg.append(
        f'<g class="dyn-pin" data-x="{sx}" data-y="{sy}" transform="translate({sx},{sy})" '
        f'data-pick="1" data-title="{esc(st["name"])}" data-badge="駅" data-color="#334155" '
        f'data-lat="{st["lat"]}" data-lon="{st["lon"]}" '
        f'data-short="{esc(st["note"])}">'
        f'<circle r="8" fill="transparent"/><rect x="-3.4" y="-3.4" width="6.8" height="6.8" rx="1.2" fill="#fff" stroke="#334155" stroke-width="1.6"/></g>'
    )
    odx, ody = STA_OFFSETS.get(st['name'], (0, -10))
    sta_lbls_svg.append(make_label_svg(round(sx + odx, 1), round(sy + ody, 1), st['name'], 8.2, '#334155', 700, '#fff', 2.2))
    extra_search_items.append({'city': st['city'], 't': st['name'], 'k': '駅', 'lat': st['lat'], 'lon': st['lon'], 'n': st['note']})

PUB_DEFS = [
    ('grp-pub-hall',   '市役所・支所',   '#334155', False),
    ('grp-pub-post',   '郵便局',         '#b91c1c', False),
    ('grp-pub-school', '学校・こども園', '#475569', False),
    ('grp-pub-safety', '警察・消防',     '#1d4ed8', False),
    ('grp-pub-park',   '図書館・公園等', '#15803d', False),
]
pub_groups = {gid: [] for gid, *_ in PUB_DEFS}
pub_counts = {cat: 0 for _, cat, *_ in PUB_DEFS}
pub_gid_by_cat = {cat: gid for gid, cat, *_ in PUB_DEFS}

def pub_icon_svg(cat, col):
    if cat == '市役所・支所':
        return f'<polygon points="0,-5.4 5.2,3.8 -5.2,3.8" fill="{col}" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/><rect x="-2" y="-1" width="4" height="3.2" fill="#fff" rx="0.4"/>'
    if cat == '郵便局':
        return f'<circle r="4.8" fill="#fff" stroke="{col}" stroke-width="1.3"/><path d="M-2.4,-2.1 L2.4,-2.1 M-2.4,-0.5 L2.4,-0.5 M0,-0.5 L0,2.5" stroke="{col}" stroke-width="1.15" stroke-linecap="round"/>'
    if cat == '学校・こども園':
        return f'<circle r="4.5" fill="#fff" stroke="{col}" stroke-width="1.2"/><text x="0" y="0.4" text-anchor="middle" dominant-baseline="central" font-size="6.2" font-weight="700" fill="{col}">文</text>'
    if cat == '警察・消防':
        return f'<rect x="-4.0" y="-4.0" width="8.0" height="8.0" rx="1.6" fill="{col}" stroke="#fff" stroke-width="1.1"/><circle r="1.6" fill="#fff"/>'
    return f'<polygon points="0,-4.8 4.4,0 0,4.8 -4.4,0" fill="#fff" stroke="{col}" stroke-width="1.3" stroke-linejoin="round"/>'

for p in EXTRA_BASE.get('public', []):
    cat = p['cat']
    gid = pub_gid_by_cat.get(cat)
    if not gid:
        continue
    pub_counts[cat] += 1
    col = next(c for g, ct, c, _ in PUB_DEFS if g == gid)
    px, py = p['x'], p['y']
    short_s = ((p['addr'] + '／') if p.get('addr') else '') + p.get('note', '')
    pub_groups[gid].append(
        f'<g class="dyn-pin" data-x="{px}" data-y="{py}" transform="translate({px},{py})" '
        f'data-pick="1" data-title="{esc(p["name"])}" data-badge="{esc(cat)}" data-color="{col}" '
        f'data-lat="{p["lat"]}" data-lon="{p["lon"]}" '
        f'data-short="{esc(short_s)}" style="cursor:pointer;">'
        f'<circle r="8" fill="transparent"/>{pub_icon_svg(cat, col)}</g>'
    )
    extra_search_items.append({'city': p['city'], 't': p['name'], 'k': cat, 'lat': p['lat'], 'lon': p['lon'], 'n': short_s})

pub_layer_svgs = ''.join(
    f'<g id="{gid}"{"" if on else " style=\"display:none;\""}>{"".join(pub_groups[gid])}</g>'
    for gid, _, _, on in PUB_DEFS
)

# オンデマンドバス停留所・看板位置（608件：旧日本測地系→WGS84変換済）
SB_DEFS = [
    ('grp-sb-panel', 'パネル',          '#ca8a04', 'パネル（既設含む）'),
    ('grp-sb-road',  '路面サイン',      '#0f766e', '路面サイン'),
    ('grp-sb-pole',  'ポール・シート直', '#be123c', 'ポール・シート直'),
]
sb_groups = {gid: [] for gid, *_ in SB_DEFS}
sb_counts = {g: 0 for _, g, *_ in SB_DEFS}
sb_area_counts = {}
sb_gid_by_grp = {g: gid for gid, g, *_ in SB_DEFS}
sb_meta_js = []
for idx, r in enumerate(SB_RECS):
    grp = r['group']
    gid = sb_gid_by_grp.get(grp, 'grp-sb-panel')
    sb_counts[grp] = sb_counts.get(grp, 0) + 1
    sb_area_counts[r['area']] = sb_area_counts.get(r['area'], 0) + 1
    sx, sy = project_latlon(r['lat'], r['lon'])
    sx, sy = round(sx, 1), round(sy, 1)
    if grp == 'パネル':
        icon = '<rect x="-2.4" y="-2.4" width="4.8" height="4.8" rx="0.8" fill="#ca8a04" stroke="#fff" stroke-width="0.7" opacity="0.86"/>'
        col = '#ca8a04'
    elif grp == '路面サイン':
        icon = '<polygon points="0,-3.2 3.0,0 0,3.2 -3.0,0" fill="#0f766e" stroke="#fff" stroke-width="0.7" opacity="0.88"/>'
        col = '#0f766e'
    else:
        icon = '<circle r="2.7" fill="#be123c" stroke="#fff" stroke-width="0.7" opacity="0.88"/>'
        col = '#be123c'
    sb_groups[gid].append(
        f'<g class="dyn-sb" data-idx="{idx}" data-x="{sx}" data-y="{sy}" transform="translate({sx},{sy})" '
        f'data-pick="1" data-sb="1" style="cursor:pointer;">'
        f'<circle r="6.5" fill="transparent"/>{icon}</g>'
    )
    sb_meta_js.append({
        'i': idx, 'no': r['no'], 'n': r['name'], 'ar': r['area'],
        'k': r['kind'], 'g': grp, 'm': r['memo'],
        'lat': r['lat'], 'lon': r['lon'], 'rx': r['raw_x'], 'ry': r['raw_y'],
        'x': sx, 'y': sy, 'col': col,
    })

sb_layer_svgs = ''.join(f'<g id="{gid}" style="display:none;">{"".join(sb_groups[gid])}</g>' for gid, *_ in SB_DEFS)

# 求人・ボランティア情報（16件）
REC_DEFS = [
    ('grp-rec-part', 'パート・雇用',  '#eab308', '求人（パート・雇用）'),
    ('grp-rec-vol',  'ボランティア',  '#0284c7', '求人（ボランティア）'),
]
rec_groups = {gid: [] for gid, *_ in REC_DEFS}
rec_counts = {k: 0 for _, k, *_ in REC_DEFS}
rec_by_coord = defaultdict(list)
for idx, r in enumerate(REC_RECS):
    rec_by_coord[(round(r['lat'], 5), round(r['lon'], 5))].append(idx)

rec_disp = {}
for k, idxs in rec_by_coord.items():
    ox, oy = project_latlon(k[0], k[1])
    if len(idxs) == 1:
        rec_disp[idxs[0]] = (round(ox, 1), round(oy - 10, 1))
    else:
        for j, idx in enumerate(idxs):
            off_x = (j - (len(idxs) - 1) / 2.0) * 15.0
            rec_disp[idx] = (round(ox + off_x, 1), round(oy - 12, 1))

rec_meta_js = []
for idx, r in enumerate(REC_RECS):
    kind = r['kind']
    gid = 'grp-rec-vol' if kind == 'ボランティア' else 'grp-rec-part'
    rec_counts[kind] += 1
    rx, ry = rec_disp[idx]
    if kind == 'ボランティア':
        col = '#0284c7'
        badge_svg = '<circle r="7.4" fill="#0284c7" stroke="#fff" stroke-width="1.8"/><text x="0" y="0.5" text-anchor="middle" dominant-baseline="central" font-size="8.2" font-weight="800" fill="#fff">ボ</text>'
    else:
        col = '#b45309'
        badge_svg = '<circle r="7.4" fill="#facc15" stroke="#78350f" stroke-width="1.6"/><text x="0" y="0.5" text-anchor="middle" dominant-baseline="central" font-size="8.2" font-weight="800" fill="#451a03">求</text>'
    rec_groups[gid].append(
        f'<g class="dyn-rec" data-idx="{idx}" data-x="{rx}" data-y="{ry}" transform="translate({rx},{ry})" '
        f'data-pick="1" data-rec="1" style="cursor:pointer;">'
        f'<circle r="11" fill="transparent"/>{badge_svg}</g>'
    )
    rec_meta_js.append({
        'i': idx, 'id': r['id'], 'title': r['title'], 'k': kind, 'n': r['name'],
        'corp': r['corp'], 'a': r['address'], 'an': r['addr_note'], 't': r['town'],
        'pub': r['pub_date'], 'upd': r['upd_date'], 'jt': r['job_type'], 'wk': r['work'],
        'dt': r['detail'], 'pk': r['pickup'], 'pkn': r['pickup_note'], 'cpk': r['commute_pickup'],
        'lic': r['license'], 'emp': r['emp_type'], 'ql': r['qual'], 'pay': r['pay'],
        'cpay': r['commute_pay'], 'wd': r['work_days'], 'wh': r['work_hours'],
        'hol': r['holiday'], 'dl': r['deadline'], 'msg': r['message'], 'url': r['url'],
        'lat': r['lat'], 'lon': r['lon'], 'x': rx, 'y': ry, 'col': col, 'gs': r['geo_src'],
    })

rec_layer_svgs = ''.join(f'<g id="{gid}" style="display:none;">{"".join(rec_groups[gid])}</g>' for gid, *_ in REC_DEFS)

# 紀の川市 GTFS 路線バス・バス停レイヤー（全16路線・277停留所）
gtfs_route_svgs = []
gtfs_route_meta_js = []
gtfs_grp_counts = {'comm': 0, 'circ': 0, 'resv': 0}
gtfs_route_options = []

for ridx, r in enumerate(GTFS_ROUTES):
    grp = r.get('group', 'circ')
    gtfs_grp_counts[grp] = gtfs_grp_counts.get(grp, 0) + 1
    col = r.get('color', '#2563EB')
    dash_attr = ' stroke-dasharray="5,3"' if grp == 'resv' else ''
    path_parts = []
    for line in r.get('polylines', []):
        pts = []
        for lat, lon in line:
            px, py = project_latlon(lat, lon)
            pts.append(f'{px:.1f},{py:.1f}')
        if len(pts) >= 2:
            path_parts.append('M' + ' L'.join(pts))
    d_attr = ' '.join(path_parts)
    if d_attr:
        gtfs_route_svgs.append(
            f'<g class="dyn-gtfs-route" data-idx="{ridx}" data-rid="{esc(r["id"])}" data-grp="{grp}" '
            f'data-pick="1" data-gtfs-route="1" style="cursor:pointer;">'
            f'<path d="{d_attr}" fill="none" stroke="#ffffff" stroke-width="4.0" stroke-linecap="round" stroke-linejoin="round" opacity="0.72" pointer-events="none"/>'
            f'<path d="{d_attr}" fill="none" stroke="{col}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" opacity="0.90"{dash_attr} pointer-events="none"/>'
            f'<path d="{d_attr}" fill="none" stroke="transparent" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</g>'
        )
    gtfs_route_meta_js.append({
        'i': ridx, 'id': r['id'], 'n': r['name'], 'sn': r['short'],
        'g': grp, 'col': col, 'fare': r.get('fare', ''), 'svc': r.get('service', ''),
        'tc': r.get('trip_count', 0), 'sc': r.get('stop_count', 0),
        'via': r.get('via', []),
    })
    gtfs_route_options.append(f'<option value="{esc(r["id"])}">{esc(r["short"])}（{r.get("trip_count", 0)}便）</option>')

gtfs_stop_svgs = []
gtfs_stop_meta_js = []
for sidx, s in enumerate(GTFS_STOPS):
    bx, by = project_latlon(s['lat'], s['lon'])
    bx, by = round(bx, 1), round(by, 1)
    col = s.get('col', '#2563EB')
    pg = s.get('pg', 'circ')
    ring_dash = ' stroke-dasharray="2.4,1.4"' if pg == 'resv' else ''
    gtfs_stop_svgs.append(
        f'<g class="dyn-gtfs-stop" data-idx="{sidx}" data-x="{bx}" data-y="{by}" transform="translate({bx},{by})" '
        f'data-pick="1" data-gtfs-stop="1" style="cursor:pointer;">'
        f'<circle r="6.8" fill="transparent"/>'
        f'<circle r="3.9" fill="#ffffff" stroke="{col}" stroke-width="1.9"{ring_dash}/>'
        f'<circle r="1.4" fill="{col}" pointer-events="none"/>'
        f'</g>'
    )
    gtfs_stop_meta_js.append({
        'i': sidx, 'id': s['id'], 'ids': s.get('ids', [s['id']]), 'n': s['name'],
        'lat': s['lat'], 'lon': s['lon'], 'x': bx, 'y': by,
        'gs': s.get('groups', ['circ']), 'pg': pg, 'col': col,
        'rids': s.get('rids', []), 'sch': s.get('sch', []),
    })

gtfs_routes_layer_svg = f'<g id="grp-gtfs-routes" style="display:none;">{"".join(gtfs_route_svgs)}</g>'
gtfs_stops_layer_svg = f'<g id="grp-gtfs-stops" style="display:none;">{"".join(gtfs_stop_svgs)}</g>'
gtfs_feed_ver = GTFS_FEED.get('version') or '最新'

STATIC_SVG = (
    f'<g id="grp-admin">{"".join(admin_paths)}</g>'
    f'<g id="grp-towns">{"".join(town_paths)}</g>'
    f'<g id="grp-town-border">{"".join(town_borders)}</g>'
    f'<g id="grp-pref-border">{pref_svg}</g>'
    f'<g id="grp-riv-other">{"".join(riv_groups["other"])}</g>'
    f'<g id="grp-riv-2">{"".join(riv_groups["2"])}</g>'
    f'<g id="grp-riv-1">{"".join(riv_groups["1"])}</g>'
    f'<g id="grp-road-local">{minor_local_svg}</g>'
    f'<g id="grp-road-mid">{minor_mid_svg}</g>'
    f'<g id="grp-road-supp">{"".join(road_groups["supp"])}</g>'
    f'<g id="grp-road-other">{"".join(road_groups["other"])}</g>'
    f'<g id="grp-road-pm">{"".join(road_groups["pm"])}</g>'
    f'<g id="grp-road-nat">{"".join(road_groups["nat"])}</g>'
    f'<g id="grp-road-hw">{"".join(road_groups["hw"])}</g>'
    f'<g id="grp-rail">{"".join(rail_svg_parts)}</g>'
    f'<g id="grp-city-border">{city_border_svg}</g>'
    f'{gtfs_routes_layer_svg}'
    f'<g id="grp-ic">{"".join(ic_nodes_svg)}</g>'
    f'<g id="grp-stations">{"".join(sta_nodes_svg)}</g>'
    f'{pub_layer_svgs}'
    f'{sb_layer_svgs}'
    f'{gtfs_stops_layer_svg}'
    f'<g id="grp-labels-town">{"".join(lbl_town_svg)}</g>'
    f'<g id="grp-labels-riv">{"".join(lbl_riv_svg)}</g>'
    f'<g id="grp-labels-ic">{"".join(lbl_ic_svg)}</g>'
    f'<g id="grp-labels-sta">{"".join(sta_lbls_svg)}</g>'
    f'<g id="grp-cluster-lines" style="display:none;">{"".join(cluster_lines)}</g>'
    f'{fac_layer_svgs}'
    f'{rec_layer_svgs}'
    f'<g id="grp-search-pin"></g>'
)

fac_checkbox_care, fac_checkbox_med, fac_checkbox_act = [], [], []
default_on_count = 0
for gid, cat, col, shape, short_lbl, gkind, _ in CAT_DEFS:
    is_off = gid in DEFAULT_OFF_IDS
    if not is_off:
        default_on_count += cat_counts[cat]
    checked_attr = '' if is_off else ' checked'
    row_html = (
        f'<label class="layer fac-layer">'
        f'<input type="checkbox" class="fac-cb" data-cat="{esc(cat)}" data-kind="{gkind}" data-layer="{gid}"{checked_attr}/>'
        f'{swatch_svg(shape, col)}<span>{esc(short_lbl)}</span>'
        f'<span class="layer-count">{cat_counts[cat]}</span></label>'
    )
    if gkind == 'care':
        fac_checkbox_care.append(row_html)
    elif gkind == 'med':
        fac_checkbox_med.append(row_html)
    else:
        fac_checkbox_act.append(row_html)

town_cnt = {}
for r in FAC_RECS:
    town_cnt[r['town']] = town_cnt.get(r['town'], 0) + 1
kino_total = sum(town_cnt.get(k, 0) for k in ('旧打田町', '旧粉河町', '旧那賀町', '旧桃山町', '旧貴志川町'))
iwade_total = town_cnt.get('岩出市', 0)

META_JSON = json.dumps({'w': W, 'h': H, 'width_m': WIDTH_M, 'kino_box': BOTH_BOX, 'proj': PROJ}, ensure_ascii=False, separators=(',', ':'))
FAC_JSON = json.dumps(fac_meta_js, ensure_ascii=False, separators=(',', ':'))
OFFLINE_ADDR_JSON = json.dumps(OFFLINE_ADDR_PACKED, ensure_ascii=False)
EXTRA_SEARCH_JSON = json.dumps(extra_search_items, ensure_ascii=False, separators=(',', ':'))
REC_JSON = json.dumps(rec_meta_js, ensure_ascii=False, separators=(',', ':'))
SB_JSON = json.dumps(sb_meta_js, ensure_ascii=False, separators=(',', ':'))
GTFS_ROUTES_JSON = json.dumps(gtfs_route_meta_js, ensure_ascii=False, separators=(',', ':'))
GTFS_STOPS_JSON = json.dumps(gtfs_stop_meta_js, ensure_ascii=False, separators=(',', ':'))

html = f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<title>紀の川市・岩出市 介護・医療・地域活動拠点マップ（全26属性・{len(FAC_RECS)}件）</title>
<style>
  :root {{
    --bg: #eef2f5; --panel: #ffffff; --border: #d0d7de; --text: #1f2328;
    --muted: #59636e; --accent: #1e7a50; --shadow: 0 4px 16px rgba(15,23,42,0.12);
  }}
  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  html, body {{
    margin: 0; padding: 0; width: 100%; height: 100%; background: #d7e5ee; color: var(--text);
    font-family: "Noto Sans CJK JP", "Hiragino Kaku Gothic ProN", "Yu Gothic", -apple-system, BlinkMacSystemFont, sans-serif;
    -webkit-text-size-adjust: 100%;
  }}
  .app {{
    position: fixed; top: 0; right: 0; bottom: 0; left: 0;
    display: flex; flex-direction: column; width: 100%; overflow: hidden; background: #d7e5ee;
  }}
  header {{
    flex-shrink: 0; background: var(--panel); border-bottom: 1px solid var(--border);
    padding: 8px 12px; padding-top: calc(8px + env(safe-area-inset-top, 0px));
    padding-left: calc(12px + env(safe-area-inset-left, 0px));
    padding-right: calc(12px + env(safe-area-inset-right, 0px));
    display: flex; align-items: center; justify-content: space-between; gap: 8px; z-index: 30;
  }}
  .title-wrap {{ min-width: 0; flex: 1 1 auto; }}
  header h1 {{ margin: 0; font-size: 14.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: 1.25; }}
  header .sub {{ font-size: 11px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .hdr-actions {{ display: flex; gap: 6px; flex-shrink: 0; }}
  button.btn {{
    appearance: none; background: #fff; border: 1px solid var(--border); border-radius: 8px;
    padding: 5px 10px; font-size: 12px; font-weight: 600; color: var(--text); cursor: pointer;
    display: inline-flex; align-items: center; gap: 3px; white-space: nowrap; line-height: 1.2;
  }}
  button.btn-sm {{ padding: 3px 6px; font-size: 10.5px; border-radius: 6px; }}
  button.btn-primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  main {{ flex: 1 1 auto; display: flex; position: relative; min-height: 0; overflow: hidden; background: #d7e5ee; }}
  aside#drawer {{
    width: 288px; flex-shrink: 0; background: var(--panel); border-right: 1px solid var(--border);
    display: flex; flex-direction: column; z-index: 40; min-height: 0;
  }}
  .drawer-head {{ display: none; flex-shrink: 0; align-items: center; justify-content: space-between; padding: 12px 14px; padding-top: calc(12px + env(safe-area-inset-top, 0px)); border-bottom: 1px solid var(--border); font-weight: 700; font-size: 14px; }}
  .drawer-body {{ flex: 1 1 auto; min-height: 0; overflow-y: auto; -webkit-overflow-scrolling: touch; overscroll-behavior: contain; padding: 9px 12px calc(28px + env(safe-area-inset-bottom, 0px)); font-size: 12px; }}
  aside h2 {{
    margin: 9px 0 3px; font-size: 11px; font-weight: 700; color: var(--muted);
    letter-spacing: 0.02em; border-bottom: 1px solid #eaeef2; padding-bottom: 3px;
    display: flex; align-items: center; justify-content: space-between; gap: 4px;
  }}
  aside h2:first-child {{ margin-top: 0; }}
  .quick-btns {{ display: flex; flex-wrap: wrap; gap: 4px; margin: 4px 0 6px; }}
  label.layer {{ display: flex; align-items: center; gap: 6px; padding: 2.5px 2px; cursor: pointer; user-select: none; border-radius: 5px; }}
  label.layer:hover {{ background: #f5f7f9; }}
  label.layer input[type="checkbox"] {{ width: 15px; height: 15px; accent-color: var(--accent); flex-shrink: 0; margin: 0; }}
  .layer-count {{ margin-left: auto; font-size: 10.5px; color: var(--muted); background: #eef2f5; padding: 1px 6px; border-radius: 99px; font-weight: 600; }}
  .swatch {{ display: inline-block; width: 16px; height: 4px; border-radius: 2px; flex-shrink: 0; }}
  .swatch-box {{ display: inline-block; width: 14px; height: 12px; border-radius: 2px; border: 1px solid #8c959f; flex-shrink: 0; }}
  .swatch-dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; border: 2px solid #1e7a50; background: #fff; margin: 0 3px; flex-shrink: 0; }}
  .filter-row {{ display: flex; gap: 6px; margin: 5px 0 4px; }}
  .search-input, select.sel {{ width: 100%; padding: 6px 8px; border: 1px solid var(--border); border-radius: 7px; font-size: 12.5px; background: #fff; color: var(--text); }}
  .fac-list {{ min-height: 96px; max-height: 240px; overflow-y: auto; -webkit-overflow-scrolling: touch; border: 1px solid #eaeef2; border-radius: 8px; padding: 3px; margin-top: 5px; }}
  .fac-item {{ padding: 6px 7px; border-radius: 6px; cursor: pointer; font-size: 11.5px; display: flex; align-items: center; gap: 6px; }}
  .fac-item:hover {{ background: #f0f4f8; }}
  .fac-item .sub-txt {{ font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .backdrop {{ display: none; position: fixed; inset: 0; background: rgba(15,23,42,0.35); z-index: 48; }}
  .backdrop.show {{ display: block; }}
  .map-wrap {{
    flex: 1 1 auto; width: 100%; height: 100%; min-width: 0; min-height: 0;
    position: relative; overflow: hidden; background: #d7e5ee; touch-action: none; cursor: grab;
  }}
  .map-wrap:active {{ cursor: grabbing; }}
  svg#map {{
    position: absolute; top: 0; right: 0; bottom: 0; left: 0;
    display: block; width: 100%; height: 100%; user-select: none; -webkit-user-select: none;
  }}
  svg#map path[class^="rv-"], svg#map path[class^="rc-"], svg#map path[class^="rd-"] {{ fill: none; stroke-linecap: round; stroke-linejoin: round; pointer-events: none; }}
  .rv-halo {{ stroke: #b8dcf2; stroke-width: 6.8; opacity: .5; }}
  .rv-1-i {{ stroke: #1f6fa8; stroke-width: 3.3; opacity: .88; }}
  .rv-1-o {{ stroke: #5a9ec9; stroke-width: 2.0; opacity: .48; }}
  .rv-2-i {{ stroke: #3d8ac2; stroke-width: 1.3; opacity: .84; }}
  .rv-2-o {{ stroke: #7eb4d9; stroke-width: .75; opacity: .42; }}
  .rv-other-i {{ stroke: #7bb4db; stroke-width: .7; opacity: .75; }}
  .rv-other-o {{ stroke: #9ac4df; stroke-width: .4; opacity: .4; }}
  .rc-highway {{ stroke: #fff; stroke-width: 4.8; opacity: .72; }}
  .rc-national {{ stroke: #fff; stroke-width: 3.6; opacity: .72; }}
  .rc-pref_major {{ stroke: #fff; stroke-width: 2.6; opacity: .72; }}
  .rc-pref_general {{ stroke: #fff; stroke-width: 2.0; opacity: .72; }}
  .rc-municipal {{ stroke: #fff; stroke-width: 1.7; opacity: .72; }}
  .rc-national_supp {{ stroke: #fff; stroke-width: 2.4; opacity: .72; }}
  .rc-pref_major_supp {{ stroke: #fff; stroke-width: 1.9; opacity: .72; }}
  .rd-highway {{ stroke: #1e7a50; stroke-width: 3.1; opacity: .88; }}
  .rd-national {{ stroke: #cf4a32; stroke-width: 2.3; opacity: .84; }}
  .rd-pref_major {{ stroke: #d4941a; stroke-width: 1.6; opacity: .82; }}
  .rd-pref_general {{ stroke: #6d7f8e; stroke-width: 1.2; opacity: .78; }}
  .rd-municipal {{ stroke: #7f8c96; stroke-width: .95; opacity: .76; }}
  .rd-national_supp {{ stroke: #c84e37; stroke-width: 1.4; stroke-dasharray: 5,2; opacity: .82; }}
  .rd-pref_major_supp {{ stroke: #c9962b; stroke-width: 1.05; stroke-dasharray: 4,2; opacity: .82; }}
  .rd-local {{ fill: none; stroke: #8d9aa6; stroke-width: 0.42; opacity: .48; stroke-linecap: round; stroke-linejoin: round; pointer-events: none; }}
  .rd-mid {{ fill: none; stroke: #64748b; stroke-width: 0.72; opacity: .58; stroke-linecap: round; stroke-linejoin: round; pointer-events: none; }}
  .rail-base {{ fill: none; stroke: #475569; stroke-width: 2.1; opacity: .86; pointer-events: none; }}
  .rail-dash {{ fill: none; stroke: #fff; stroke-width: 1.1; stroke-dasharray: 4,4; opacity: .95; pointer-events: none; }}
  .zoom-controls {{ position: absolute; right: 12px; bottom: 16px; display: flex; flex-direction: column; gap: 8px; z-index: 20; }}
  .fab {{
    width: 44px; height: 44px; border-radius: 50%; background: rgba(255,255,255,0.96);
    border: 1px solid var(--border); box-shadow: var(--shadow); font-size: 20px; font-weight: 600;
    color: var(--text); display: flex; align-items: center; justify-content: center; cursor: pointer; padding: 0;
  }}
  .fab.small-txt {{ font-size: 13px; }}
  .north-badge {{ position: absolute; right: 14px; top: 12px; background: rgba(255,255,255,0.92); border: 1px solid var(--border); border-radius: 8px; padding: 4px 7px; font-size: 11px; font-weight: 700; display: flex; flex-direction: column; align-items: center; line-height: 1; pointer-events: none; z-index: 15; }}
  .scale-bar {{ position: absolute; left: 12px; bottom: 16px; background: rgba(255,255,255,0.92); border: 1px solid var(--border); border-radius: 6px; padding: 4px 8px; font-size: 11px; pointer-events: none; z-index: 15; }}
  .scale-bar .bar {{ height: 4px; background: #1f2328; border-radius: 1px; margin-top: 2px; }}
  #addrBar {{ position: absolute; top: 10px; left: 10px; right: 62px; max-width: 410px; z-index: 24; display: flex; flex-direction: column; gap: 4px; }}
  #addrForm {{ display: flex; align-items: center; gap: 4px; background: rgba(255,255,255,0.97); border: 1px solid var(--border); border-radius: 10px; padding: 4px 5px 4px 9px; box-shadow: var(--shadow); }}
  #addrInput {{ flex: 1; min-width: 0; border: none; outline: none; background: transparent; font-size: 13px; color: var(--text); padding: 4px 0; }}
  #addrClear {{ display: none; background: none; border: none; color: var(--muted); font-size: 18px; line-height: 1; padding: 2px 5px; cursor: pointer; }}
  #addrClear.show {{ display: inline-flex; align-items: center; }}
  #addrBtn {{ background: var(--accent); color: #fff; border: none; border-radius: 7px; padding: 6px 11px; font-size: 12px; font-weight: 700; cursor: pointer; white-space: nowrap; flex-shrink: 0; }}
  #addrResults {{ display: none; background: rgba(255,255,255,0.98); border: 1px solid var(--border); border-radius: 10px; box-shadow: var(--shadow); overflow-x: hidden; overflow-y: auto; -webkit-overflow-scrolling: touch; max-height: var(--addr-max, 230px); }}
  #addrResults.show {{ display: block; }}
  .addr-opt {{ padding: 8px 11px; font-size: 12.2px; cursor: pointer; border-bottom: 1px solid #f0f3f6; display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .addr-opt:last-child {{ border-bottom: none; }}
  .addr-opt:hover {{ background: #f3f7f5; }}
  .addr-opt .tag {{ font-size: 10px; color: #1e7a50; background: #e6f4ed; padding: 1px 6px; border-radius: 99px; white-space: nowrap; font-weight: 600; }}
  .addr-opt .tag.iwade {{ color: #1e3a5f; background: #e5edf4; }}
  .addr-msg {{ padding: 8px 11px; font-size: 12px; color: var(--muted); }}
  .addr-msg.err {{ color: #b91c1c; }}
  #infoSheet {{
    position: absolute; left: 300px; right: 72px; bottom: 16px; width: auto; max-width: 640px;
    background: #ffffff; border: 1px solid var(--border);
    border-radius: 16px; box-shadow: 0 -4px 28px rgba(15,23,42,0.16), 0 8px 28px rgba(15,23,42,0.18);
    padding: 0; z-index: 45; display: none; overflow: hidden; font-size: 13.5px; line-height: 1.6;
    touch-action: pan-y; cursor: default;
  }}
  #infoSheet.show {{ display: block; }}
  #infoSheet .sheet-grip {{ display: none; width: 100%; padding: 8px 0 3px; cursor: pointer; text-align: center; background: #fff; }}
  #infoSheet .sheet-grip span {{ display: inline-block; width: 42px; height: 4px; border-radius: 99px; background: #cbd5e1; }}
  #infoSheet .sheet-head {{
    display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
    padding: 12px 12px 10px 16px; border-bottom: 1px solid #eef2f5; background: #fff;
  }}
  #infoSheet .sheet-head-actions {{ display: flex; align-items: center; gap: 6px; flex-shrink: 0; }}
  #infoSheet .sheet-body {{
    display: block; min-height: 54px; max-height: var(--sheet-body-max, 320px);
    overflow-y: auto; -webkit-overflow-scrolling: touch;
    overscroll-behavior: contain; touch-action: pan-y; padding: 10px 16px 14px;
    background: #fff;
  }}
  #infoSheet.expanded .sheet-body {{ max-height: var(--sheet-body-exp, 460px); }}
  #infoSheet .sheet-title {{ font-weight: 700; font-size: 16px; line-height: 1.38; word-break: break-word; overflow-wrap: anywhere; }}
  #infoSheet .sheet-badges {{ display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 4px; }}
  #infoSheet .sheet-badge {{ display: inline-block; font-size: 11.5px; padding: 2px 9px; border-radius: 99px; color: #fff; font-weight: 600; }}
  #infoSheet .warn-badge {{ display: inline-block; font-size: 11px; padding: 1.5px 8px; border-radius: 99px; background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; font-weight: 700; }}
  #infoSheet .warn-badge.active {{ background: #dcfce7; color: #166534; border-color: #86efac; }}
  #infoSheet .warn-badge.closed {{ background: #e2e8f0; color: #475569; border-color: #cbd5e1; }}
  #infoSheet .sheet-meta {{ font-size: 13.5px; color: #1f2937; word-break: break-word; overflow-wrap: anywhere; line-height: 1.68; }}
  #infoSheet .sheet-links {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 16px;
    border-top: 1px solid #eef2f5; background: #f8fafc;
  }}
  #infoSheet .sheet-links a {{
    font-size: 13px; color: #1d4ed8; text-decoration: none; background: #eff6ff;
    border: 1px solid #bfdbfe; padding: 8px 14px; border-radius: 9px; font-weight: 700; white-space: nowrap;
  }}
  #infoSheet .expand-btn {{
    appearance: none; flex-shrink: 0; height: 32px; border-radius: 99px; background: #f1f5f9;
    border: 1px solid #e2e8f0; font-size: 11.5px; font-weight: 700; color: #334155;
    cursor: pointer; padding: 0 10px; white-space: nowrap;
  }}
  #infoSheet .close-btn {{
    flex-shrink: 0; width: 32px; height: 32px; border-radius: 50%; background: #f1f5f9;
    border: none; font-size: 20px; color: #475569; cursor: pointer; padding: 0;
    display: inline-flex; align-items: center; justify-content: center; line-height: 1;
  }}
  .near-list {{ margin-top: 10px; border-top: 1px solid #e5e7eb; padding-top: 8px; }}
  .near-title {{ font-size: 12px; font-weight: 700; color: #475569; margin-bottom: 4px; }}
  .near-row {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 7px 6px; border-radius: 7px; cursor: pointer; font-size: 13px; }}
  .near-row:hover {{ background: #f1f5f9; }}
  .near-dist {{ font-size: 12px; color: #1e7a50; font-weight: 700; white-space: nowrap; }}
  .sheet-memo {{ margin-top: 8px; padding-top: 7px; border-top: 1px dashed #e2e8f0; }}
  .sheet-memo-list {{ display: flex; flex-direction: column; gap: 4px; margin-bottom: 6px; }}
  .sheet-memo-item {{ display: flex; align-items: flex-start; gap: 6px; font-size: 11.5px; line-height: 1.45; color: #334155; background: #f8fafc; border-radius: 6px; padding: 4px 6px; }}
  .sheet-memo-time {{ color: #64748b; font-size: 10.5px; white-space: nowrap; flex-shrink: 0; font-variant-numeric: tabular-nums; padding-top: 1px; }}
  .sheet-memo-text {{ flex: 1; min-width: 0; white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere; }}
  .sheet-memo-del {{ appearance: none; border: none; background: transparent; color: #94a3b8; font-size: 13px; line-height: 1; padding: 0 3px; cursor: pointer; flex-shrink: 0; }}
  .sheet-memo-del:hover {{ color: #dc2626; }}
  .sheet-memo-form {{ display: flex; align-items: center; gap: 5px; }}
  .sheet-memo-input {{ flex: 1; min-width: 0; border: 1px solid #cbd5e1; border-radius: 6px; padding: 4px 8px; font-size: 12px; color: #1f2937; background: #f8fafc; outline: none; }}
  .sheet-memo-input:focus {{ border-color: #1e7a50; background: #fff; }}
  .sheet-memo-btn {{ appearance: none; border: 1px solid #1e7a50; background: #1e7a50; color: #fff; border-radius: 6px; padding: 4px 10px; font-size: 11.5px; font-weight: 700; cursor: pointer; white-space: nowrap; flex-shrink: 0; }}
  .sheet-memo-btn:active {{ opacity: 0.85; }}
  @keyframes pinPulse {{ 0% {{ r: 6; opacity: 0.7; }} 100% {{ r: 22; opacity: 0; }} }}
  .pin-pulse {{ animation: pinPulse 1.6s ease-out infinite; }}
  #tooltip {{ position: absolute; pointer-events: none; background: rgba(24,30,39,0.92); color: #fff; padding: 6px 10px; border-radius: 7px; font-size: 12px; line-height: 1.4; display: none; z-index: 26; max-width: 270px; }}
  #tooltip .meta {{ color: #d0d7de; font-size: 11px; }}
  #errBanner {{ display: none; background: #fef2f2; color: #991b1b; border-bottom: 1px solid #fecaca; padding: 6px 12px; font-size: 12px; }}
  footer {{ flex-shrink: 0; background: var(--panel); border-top: 1px solid var(--border); padding: 5px 12px; padding-bottom: calc(5px + env(safe-area-inset-bottom, 0px)); font-size: 10.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  @media (min-width: 900px) {{
    #btnLayer {{ display: none; }}
  }}
  @media (max-width: 899px) {{
    header .sub {{ display: none; }}
    #btnLayer {{ display: inline-flex; }}
    #btnExport {{ display: none; }}
    aside#drawer {{
      position: fixed; top: 0; right: 0; bottom: 0; width: 88vw; max-width: 330px;
      border-right: none; border-left: 1px solid var(--border);
      transform: translateX(100%); transition: transform 0.22s ease;
      box-shadow: -8px 0 24px rgba(0,0,0,0.14); display: none; z-index: 50;
    }}
    aside#drawer.open {{ display: flex; transform: translateX(0); }}
    .drawer-head {{ display: flex; }}
    #addrInput, .search-input, select.sel, .sheet-memo-input {{ font-size: 16px; }}
    #addrForm {{ padding: 3px 4px 3px 9px; }}
    #addrBtn {{ padding: 7px 11px; }}
    #infoSheet {{
      position: fixed; left: 0; right: 0; bottom: 0;
      width: auto; max-width: none; z-index: 45;
      border-radius: 18px 18px 0 0;
      border-left: none; border-right: none; border-bottom: none;
      box-shadow: 0 -6px 28px rgba(15,23,42,0.22);
    }}
    #infoSheet .sheet-grip {{ display: block; }}
    #infoSheet .sheet-head {{ padding: 4px 12px 10px 16px; }}
    #infoSheet .sheet-body {{ padding: 10px 16px 14px; max-height: var(--sheet-body-max, 300px); }}
    #infoSheet.expanded .sheet-body {{ max-height: var(--sheet-body-exp, 460px); }}
    #infoSheet .sheet-links {{
      padding: 10px 16px;
      padding-bottom: calc(12px + env(safe-area-inset-bottom, 0px));
    }}
    #infoSheet .sheet-links a {{ padding: 9px 15px; font-size: 13.5px; }}
    body.sheet-open footer {{ display: none; }}
    body.sheet-open .scale-bar {{ display: none; }}
    body.sheet-open .zoom-controls {{
      position: fixed;
      right: calc(10px + env(safe-area-inset-right, 0px));
      bottom: calc(var(--sheet-h, 240px) + 12px);
      flex-direction: row; gap: 6px; z-index: 44;
    }}
    body.sheet-tall .zoom-controls {{ display: none; }}
    body.sheet-open .fab {{ width: 40px; height: 40px; font-size: 18px; }}
    body.sheet-open .fab.small-txt {{ font-size: 11.5px; }}
  }}
  /* 横向き・低画面はJSで .app の実寸から body.landscape-short を付与（WebViewのvh誤判定を回避） */
  body.landscape-short header {{ padding-top: calc(5px + env(safe-area-inset-top, 0px)); padding-bottom: 5px; }}
  body.landscape-short header .sub {{ display: none; }}
  body.landscape-short header h1 {{ font-size: 13.5px; }}
  body.landscape-short #btnLayer {{ display: inline-flex; }}
  body.landscape-short #btnExport {{ display: none; }}
  body.landscape-short aside#drawer {{
    position: fixed; top: 0; right: 0; bottom: 0; width: 320px; max-width: 82vw;
    border-right: none; border-left: 1px solid var(--border);
    transform: translateX(100%); transition: transform 0.22s ease;
    box-shadow: -8px 0 24px rgba(0,0,0,0.14); display: none; z-index: 50;
  }}
  body.landscape-short aside#drawer.open {{ display: flex; transform: translateX(0); }}
  body.landscape-short .drawer-head {{ display: flex; }}
  body.landscape-short #infoSheet {{
    position: fixed; left: 8px; right: 146px; bottom: 8px;
    width: auto; max-width: 560px; border-radius: 14px;
    border: 1px solid var(--border);
  }}
  body.landscape-short #infoSheet .sheet-grip {{ display: none; }}
  body.landscape-short #infoSheet .sheet-head {{ padding: 8px 10px 6px 14px; }}
  body.landscape-short #infoSheet .sheet-body {{ padding: 8px 14px 10px; max-height: var(--sheet-body-max, 190px); }}
  body.landscape-short #infoSheet.expanded .sheet-body {{ max-height: var(--sheet-body-exp, 260px); }}
  body.landscape-short #infoSheet .sheet-links {{ padding: 8px 14px; }}
  body.landscape-short.sheet-open footer {{ display: none; }}
  body.landscape-short.sheet-open .scale-bar {{ display: none; }}
  body.landscape-short.sheet-open .zoom-controls {{
    position: fixed; bottom: 10px; right: 10px; flex-direction: row; gap: 6px; z-index: 44; display: flex;
  }}
  body.landscape-short.sheet-open .fab {{ width: 38px; height: 38px; font-size: 17px; }}
  body.landscape-short.sheet-open .fab.small-txt {{ font-size: 11px; }}
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="title-wrap">
      <h1>紀の川市・岩出市 介護・医療・活動拠点マップ</h1>
      <div class="sub">全26属性・{len(FAC_RECS)}件（紀の川市 {kino_total}件／岩出市 {iwade_total}件）｜ オフライン住所検索対応</div>
    </div>
    <div class="hdr-actions">
      <button class="btn" id="btnExport" type="button">GeoJSON</button>
      <button class="btn btn-primary" id="btnLayer" type="button">レイヤー・検索</button>
    </div>
  </header>
  <div id="errBanner"></div>

  <main>
    <aside id="drawer" aria-label="レイヤー・検索パネル">
      <div class="drawer-head">
        <span>レイヤー・拠点検索</span>
        <button id="btnCloseDrawer" type="button" style="background:none;border:none;font-size:22px;cursor:pointer;color:#59636e;">×</button>
      </div>
      <div class="drawer-body">
        <h2><span>施設・活動拠点（{len(FAC_RECS)}件）</span></h2>
        <div class="quick-btns">
          <button class="btn btn-sm" id="btnAllOn" type="button">全ON</button>
          <button class="btn btn-sm" id="btnAllOff" type="button">全OFF</button>
          <button class="btn btn-sm" id="btnCareOnly" type="button">介護のみ</button>
          <button class="btn btn-sm" id="btnMedOnly" type="button">医療・訪看</button>
          <button class="btn btn-sm" id="btnActOnly" type="button">活動拠点</button>
          <button class="btn btn-sm" id="btnRecOnly" type="button">求人のみ</button>
          <button class="btn btn-sm" id="btnSbOnly" type="button">バスのみ</button>
          <button class="btn btn-sm" id="btnGtfsOnly" type="button">路線バス</button>
        </div>
        <div style="font-size:10.5px;color:#59636e;font-weight:700;margin:3px 0 1px;">介護サービス（19属性）</div>
        {"".join(fac_checkbox_care)}
        <div style="font-size:10.5px;color:#59636e;font-weight:700;margin:6px 0 1px;">医療・訪問看護（3属性）</div>
        {"".join(fac_checkbox_med)}
        <div style="font-size:10.5px;color:#59636e;font-weight:700;margin:6px 0 1px;">地域活動拠点（4属性）</div>
        {"".join(fac_checkbox_act)}
        <label class="layer" style="margin-top:3px;font-size:11px;color:#59636e;">
          <input type="checkbox" id="cbCluster" data-layer="grp-cluster-lines" />複合施設の誘導線
        </label>

        <h2><span>求人・ボランティア（{len(REC_RECS)}件）</span></h2>
        <label class="layer"><input type="checkbox" class="rec-cb" data-kind="パート・雇用" data-layer="grp-rec-part" /><span style="display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;background:#facc15;border:1.5px solid #78350f;color:#451a03;font-size:9px;font-weight:800;flex-shrink:0;">求</span><span>パート・雇用</span><span class="layer-count">{rec_counts.get("パート・雇用",0)}</span></label>
        <label class="layer"><input type="checkbox" class="rec-cb" data-kind="ボランティア" data-layer="grp-rec-vol" /><span style="display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;background:#0284c7;border:1.5px solid #fff;box-shadow:0 0 0 1px #0284c7;color:#fff;font-size:9px;font-weight:800;flex-shrink:0;">ボ</span><span>ボランティア</span><span class="layer-count">{rec_counts.get("ボランティア",0)}</span></label>

        <h2><span>路線バス・GTFS（{len(GTFS_ROUTES)}路線・{len(GTFS_STOPS)}停）</span><span id="gtfsShownBadge" class="layer-count">0路線</span></h2>
        <label class="layer"><input type="checkbox" class="gtfs-cb" data-grp="comm" /><span class="swatch" style="background:#1A72B2;height:3.5px;"></span><span>紀の川コミュニティバス</span><span class="layer-count">{gtfs_grp_counts.get("comm",0)}</span></label>
        <label class="layer"><input type="checkbox" class="gtfs-cb" data-grp="circ" /><span class="swatch" style="background:#2563EB;height:3.5px;"></span><span>地域巡回バス（定時）</span><span class="layer-count">{gtfs_grp_counts.get("circ",0)}</span></label>
        <label class="layer"><input type="checkbox" class="gtfs-cb" data-grp="resv" /><span class="swatch" style="border-top:2.5px dashed #dc2626;height:0;"></span><span>地域巡回バス（予約制）</span><span class="layer-count">{gtfs_grp_counts.get("resv",0)}</span></label>
        <label class="layer" style="font-size:11px;color:#59636e;"><input type="checkbox" id="cbGtfsStops" checked /><span class="swatch-dot" style="border-color:#2563EB;"></span><span>バス停マーカーを表示</span><span id="gtfsStopBadge" class="layer-count">0停</span></label>
        <div class="filter-row">
          <select id="gtfsRouteFilter" class="sel" aria-label="路線バス コースで絞り込み">
            <option value="">コース：すべて（{len(GTFS_ROUTES)}路線）</option>
            {"".join(gtfs_route_options)}
          </select>
        </div>
        <div style="font-size:10px;color:#64748b;margin-top:2px;">※ 紀の川市公式GTFS（{esc(gtfs_feed_ver)}・CC BY 4.0）</div>

        <h2><span>オンデマンドバス（{len(SB_RECS)}件）</span><span id="sbShownBadge" class="layer-count">0件</span></h2>
        <label class="layer"><input type="checkbox" class="sb-cb" data-grp="パネル" data-layer="grp-sb-panel" /><span style="display:inline-block;width:10px;height:10px;margin:0 3px;background:#ca8a04;border-radius:2px;flex-shrink:0;"></span><span>パネル（既設含む）</span><span class="layer-count">{sb_counts.get("パネル",0)}</span></label>
        <label class="layer"><input type="checkbox" class="sb-cb" data-grp="路面サイン" data-layer="grp-sb-road" /><span style="display:inline-block;width:9px;height:9px;margin:0 3.5px;background:#0f766e;transform:rotate(45deg);flex-shrink:0;"></span><span>路面サイン</span><span class="layer-count">{sb_counts.get("路面サイン",0)}</span></label>
        <label class="layer"><input type="checkbox" class="sb-cb" data-grp="ポール・シート直" data-layer="grp-sb-pole" /><span style="display:inline-block;width:10px;height:10px;margin:0 3px;background:#be123c;border-radius:50%;flex-shrink:0;"></span><span>ポール・シート直</span><span class="layer-count">{sb_counts.get("ポール・シート直",0)}</span></label>
        <div class="filter-row">
          <select id="sbAreaFilter" class="sel" aria-label="オンデマンドバス エリアで絞り込み">
            <option value="">エリア：すべて（{len(SB_RECS)}）</option>
            <option value="西">西（{sb_area_counts.get("西",0)}）</option>
            <option value="南">南（{sb_area_counts.get("南",0)}）</option>
            <option value="東">東（{sb_area_counts.get("東",0)}）</option>
            <option value="西東共通">西東共通（{sb_area_counts.get("西東共通",0)}）</option>
            <option value="西南共通">西南共通（{sb_area_counts.get("西南共通",0)}）</option>
          </select>
        </div>
        <div style="font-size:10px;color:#64748b;margin-top:2px;">※ 旧日本測地系(EPSG:4301)→WGS84へ変換済</div>

        <h2><span>施設・拠点を検索</span><span id="facShownBadge" class="layer-count">0件</span></h2>
        <div class="filter-row">
          <select id="townFilter" class="sel" aria-label="地区で絞り込み">
            <option value="">紀の川市・岩出市 すべて</option>
            <option value="旧打田町">紀の川市 旧打田町（{town_cnt.get("旧打田町",0)}）</option>
            <option value="旧貴志川町">紀の川市 旧貴志川町（{town_cnt.get("旧貴志川町",0)}）</option>
            <option value="旧粉河町">紀の川市 旧粉河町（{town_cnt.get("旧粉河町",0)}）</option>
            <option value="旧桃山町">紀の川市 旧桃山町（{town_cnt.get("旧桃山町",0)}）</option>
            <option value="旧那賀町">紀の川市 旧那賀町（{town_cnt.get("旧那賀町",0)}）</option>
            <option value="岩出市">岩出市（{town_cnt.get("岩出市",0)}）</option>
          </select>
        </div>
        <input type="search" id="facSearch" class="search-input" placeholder="施設名・会場名・住所・種別で検索…" />
        <div id="facList" class="fac-list"></div>

        <h2>基本地図：行政区・道路・鉄道・河川</h2>
        <label class="layer"><input type="checkbox" data-layer="grp-towns" checked /><span class="swatch-box" style="background:#e2efe0;"></span>旧5町地区（色分け）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-town-border" checked /><span class="swatch" style="border-top:2px dashed #5b6b7a;height:0;"></span>旧5町地区界（N03・H12）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-city-border" checked /><span class="swatch" style="background:#22313f;"></span>市境（紀の川市・岩出市）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-hw" checked /><span class="swatch" style="background:#1e7a50;"></span>高速・高規格道路（N06）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-nat" checked /><span class="swatch" style="background:#cf4a32;"></span>一般国道（N10）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-pm" checked /><span class="swatch" style="background:#d4941a;"></span>主要地方道（N10）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-other" checked /><span class="swatch" style="background:#6d7f8e;"></span>一般県道・指定市道</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-supp" checked /><span class="swatch" style="border-top:2px dashed #c84e37;height:0;"></span>補完道路（N01・H7）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-mid" checked /><span class="swatch" style="background:#64748b;height:2px;"></span>市道・中通り（5.5–13m・地理院）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-road-local" checked /><span class="swatch" style="background:#94a3b8;height:1.5px;"></span>生活道路・小道（3–5.5m・地理院）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-rail" checked /><span class="swatch" style="border-top:2.5px dashed #475569;height:0;"></span>鉄道（JR和歌山線・貴志川線）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-ic" checked /><span class="swatch-dot"></span>IC・JCT（N06）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-stations" checked /><span class="swatch-box" style="width:10px;height:10px;margin:0 3px;background:#fff;border:1.8px solid #334155;"></span>駅（11駅・N02）</label>
        <label class="layer"><input type="checkbox" data-layer="grp-riv-1" checked /><span class="swatch" style="background:#1f6fa8;height:4px;"></span>一級河川・直轄区間</label>
        <label class="layer"><input type="checkbox" data-layer="grp-riv-2" checked /><span class="swatch" style="background:#3d8ac2;"></span>一級河川・指定区間</label>
        <label class="layer"><input type="checkbox" data-layer="grp-riv-other" checked /><span class="swatch" style="background:#7bb4db;"></span>準用・その他流路</label>
        <label class="layer"><input type="checkbox" data-layer="grp-labels-town" checked />自治体・旧5町名</label>
        <label class="layer"><input type="checkbox" data-layer="grp-labels-riv" checked />主要河川名</label>
        <label class="layer"><input type="checkbox" data-layer="grp-labels-ic" checked />IC・JCT名</label>
        <label class="layer"><input type="checkbox" data-layer="grp-labels-sta" checked />駅名</label>

        <h2>公共施設（計{sum(pub_counts.values())}件）</h2>
        <label class="layer"><input type="checkbox" class="pub-cb" data-layer="grp-pub-hall" /><span class="swatch-box" style="width:10px;height:10px;margin:0 3px;background:#334155;border-color:#334155;"></span>市役所・支所・出張所<span class="layer-count">{pub_counts["市役所・支所"]}</span></label>
        <label class="layer"><input type="checkbox" class="pub-cb" data-layer="grp-pub-post" /><span class="swatch-dot" style="border-color:#b91c1c;"></span>郵便局<span class="layer-count">{pub_counts["郵便局"]}</span></label>
        <label class="layer"><input type="checkbox" class="pub-cb" data-layer="grp-pub-school" /><span class="swatch-dot" style="border-color:#475569;"></span>学校・こども園<span class="layer-count">{pub_counts["学校・こども園"]}</span></label>
        <label class="layer"><input type="checkbox" class="pub-cb" data-layer="grp-pub-safety" /><span class="swatch-box" style="width:10px;height:10px;margin:0 3px;background:#1d4ed8;border-color:#1d4ed8;"></span>警察・消防<span class="layer-count">{pub_counts["警察・消防"]}</span></label>
        <label class="layer"><input type="checkbox" class="pub-cb" data-layer="grp-pub-park" /><span class="swatch-dot" style="border-color:#15803d;"></span>図書館・公園等<span class="layer-count">{pub_counts["図書館・公園等"]}</span></label>
      </div>
    </aside>
    <div class="backdrop" id="backdrop"></div>

    <div class="map-wrap" id="wrap">
      <svg id="map" xmlns="http://www.w3.org/2000/svg" viewBox="{INIT_VB}" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" role="img" aria-label="紀の川市・岩出市 介護・医療・活動拠点・求人・路線バス・オンデマンドバスマップ">{STATIC_SVG}</svg>
      <div id="addrBar" role="search">
        <form id="addrForm" autocomplete="off">
          <input id="addrInput" type="search" enterkeyhint="search" placeholder="住所・駅・バス停・バスNO検索" aria-label="住所・駅・施設・バス停・オンデマンドバス検索" />
          <button id="addrClear" type="button" aria-label="検索とピンを消す">×</button>
          <button id="addrBtn" type="submit">検索</button>
        </form>
        <div id="addrResults"></div>
      </div>
      <div class="north-badge"><span>▲</span><span>N</span></div>
      <div class="scale-bar" id="scaleBar"><span id="scaleText">5 km</span><div class="bar" id="scaleLine" style="width:60px;"></div></div>
      <div class="zoom-controls">
        <button class="fab" id="zoomIn" type="button" aria-label="拡大">＋</button>
        <button class="fab" id="zoomOut" type="button" aria-label="縮小">－</button>
        <button class="fab small-txt" id="resetView" type="button" aria-label="全体表示">全体</button>
      </div>
      <div id="tooltip"></div>
    </div>
    <div id="infoSheet" role="status" aria-live="polite"></div>
  </main>

  <footer>
    出典：介護施設・活動拠点・パンフ(R8.7)・居宅一覧(R8.1)・求人CSV(16件)・紀の川市GTFS({esc(gtfs_feed_ver)}・CC BY 4.0)・オンデマンドバス(608件)｜ 基図：地理院ベクトルタイル・国交省
  </footer>
</div>

<script>
(function() {{
  function showErr(msg) {{
    var b = document.getElementById("errBanner");
    if (b) {{ b.style.display = "block"; b.textContent = "エラー: " + msg; }}
  }}
  window.addEventListener("error", function(ev) {{ showErr(ev.message || "不明なエラー"); }});

  try {{
    var META = {META_JSON};
    var FACS = {FAC_JSON};
    var OFFLINE_RAW = {OFFLINE_ADDR_JSON};
    var EXTRA_SEARCH = {EXTRA_SEARCH_JSON};
    var RECS = {REC_JSON};
    var SBS = {SB_JSON};
    var GTFS_ROUTES = {GTFS_ROUTES_JSON};
    var GTFS_STOPS = {GTFS_STOPS_JSON};
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.getElementById("map");
    var wrap = document.getElementById("wrap");
    var tooltip = document.getElementById("tooltip");
    var infoSheet = document.getElementById("infoSheet");
    var drawer = document.getElementById("drawer");
    var backdrop = document.getElementById("backdrop");
    var W = META.w, H = META.h, WIDTH_M = META.width_m;

    function esc(s) {{
      return String(s == null ? "" : s).replace(/[&<>"']/g, function(c) {{
        return ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}})[c];
      }});
    }}

    // 道路・河川ヒット領域を動的生成
    var pickLines = svg.querySelectorAll("[data-pick-line]");
    for (var i = 0; i < pickLines.length; i++) {{
      var src = pickLines[i];
      var hit = document.createElementNS(NS, "path");
      hit.setAttribute("d", src.getAttribute("d"));
      hit.setAttribute("fill", "none");
      hit.setAttribute("stroke", "transparent");
      hit.setAttribute("stroke-width", src.getAttribute("data-hit-w") || "10");
      hit.setAttribute("data-pick", "1");
      hit.setAttribute("data-title", src.getAttribute("data-title") || "");
      hit.setAttribute("data-badge", src.getAttribute("data-badge") || "");
      hit.setAttribute("data-color", src.getAttribute("data-color") || "#475569");
      hit.setAttribute("data-short", src.getAttribute("data-short") || "");
      src.parentNode.insertBefore(hit, src.nextSibling);
    }}

    var facNodes = [], facNodeMap = {{}};
    svg.querySelectorAll(".dyn-fac").forEach(function(elF) {{
      var idx = Number(elF.getAttribute("data-idx"));
      var rec = FACS[idx];
      facNodes.push({{ g: elF, x: rec.x, y: rec.y, idx: idx }});
      facNodeMap[idx] = elF;
    }});
    var recNodes = [], recNodeMap = {{}};
    svg.querySelectorAll(".dyn-rec").forEach(function(elR) {{
      var idx = Number(elR.getAttribute("data-idx"));
      var rec = RECS[idx];
      recNodes.push({{ g: elR, x: rec.x, y: rec.y, idx: idx }});
      recNodeMap[idx] = elR;
    }});
    var sbNodes = [], sbNodeMap = {{}};
    svg.querySelectorAll(".dyn-sb").forEach(function(elS) {{
      var idx = Number(elS.getAttribute("data-idx"));
      var rec = SBS[idx];
      sbNodes.push({{ g: elS, x: rec.x, y: rec.y, idx: idx }});
      sbNodeMap[idx] = elS;
    }});
    var gtfsRouteNodes = [], gtfsRouteNodeMap = {{}};
    svg.querySelectorAll(".dyn-gtfs-route").forEach(function(elGr) {{
      var idx = Number(elGr.getAttribute("data-idx"));
      gtfsRouteNodes.push({{ g: elGr, idx: idx }});
      gtfsRouteNodeMap[idx] = elGr;
    }});
    var gtfsStopNodes = [], gtfsStopNodeMap = {{}};
    svg.querySelectorAll(".dyn-gtfs-stop").forEach(function(elGs) {{
      var idx = Number(elGs.getAttribute("data-idx"));
      var rec = GTFS_STOPS[idx];
      gtfsStopNodes.push({{ g: elGs, x: rec.x, y: rec.y, idx: idx }});
      gtfsStopNodeMap[idx] = elGs;
    }});

    function facInfoObj(f) {{
      var lines = [];
      if (f.sub && f.sub !== f.c && f.sub !== "活動中" && f.sub !== "廃止") lines.push("種別: " + esc(f.sub));
      if (f.t) lines.push("地区: " + esc(f.t));
      if (f.a) lines.push("住所: " + (f.z ? "〒" + esc(f.z) + " " : "") + esc(f.a));
      if (f.p) lines.push("電話: " + esc(f.p));
      if (f.sn > 1) lines.push("※ 同一地番の複合施設・拠点（計 " + f.sn + " 件・周辺に分散表示）");
      if (f.m) lines.push("備考: " + esc(f.m));
      var links = "";
      if (f.p) {{
        var tel = String(f.p).replace(/[^0-9+]/g, "");
        if (tel) links += '<a href="tel:' + esc(tel) + '">電話をかける</a>';
      }}
      links += '<a href="https://www.google.com/maps?q=' + f.lat + ',' + f.lon + '" target="_blank" rel="noopener">Googleマップ</a>';
      var wb = "", wc = "";
      if (f.st === "要確認") {{ wb = "要確認"; wc = ""; }}
      else if (f.st === "活動中") {{ wb = "活動中"; wc = " active"; }}
      else if (f.st === "廃止") {{ wb = "廃止"; wc = " closed"; }}
      return {{
        memoKey: "fac|" + f.c + "|" + f.n + "|" + f.lat.toFixed(5) + "," + f.lon.toFixed(5),
        title: f.n, badge: f.c, badgeColor: f.col,
        warnBadge: wb, warnClass: wc,
        short: (f.t ? f.t + " / " : "") + (f.st === "廃止" ? "廃止" : (f.sub && f.sub !== "活動中" ? f.sub : f.c)),
        meta: lines.join("<br/>"), links: links
      }};
    }}

    function recInfoObj(r) {{
      var lines = [];
      lines.push("案件ID: " + esc(r.id) + "（更新: " + esc(r.upd || r.pub) + "）");
      if (r.corp) lines.push("法人名: " + esc(r.corp));
      if (r.t) lines.push("地区: " + esc(r.t));
      if (r.a) lines.push("住所: " + esc(r.a) + (r.an ? "（" + esc(r.an) + "）" : ""));
      if (r.emp) lines.push("雇用形態: " + esc(r.emp));
      if (r.jt) lines.push("職種: " + esc(r.jt).replace(/\\n/g, " / "));
      if (r.wk) lines.push("仕事内容: " + esc(r.wk).replace(/\\n/g, "<br/>"));
      if (r.ql) lines.push("資格・経験: " + esc(r.ql).replace(/\\n/g, " / "));
      if (r.pay) lines.push("報酬等: " + esc(r.pay).replace(/\\n/g, " / "));
      if (r.wh) lines.push("勤務時間: " + esc(r.wh).replace(/\\n/g, " / "));
      if (r.hol) lines.push("定休: " + esc(r.hol));
      if (r.pk && r.pk !== "なし") lines.push("送迎業務: " + esc(r.pk) + (r.pkn ? "（" + esc(r.pkn) + "）" : ""));
      if (r.lic && r.lic !== "記載なし") lines.push("運転免許: " + esc(r.lic));
      if (r.dl) lines.push("締切: " + esc(r.dl));
      if (r.msg) lines.push("メッセージ: " + esc(r.msg).replace(/\\n/g, "<br/>"));
      var links = "";
      if (r.url) links += '<a href="' + esc(r.url) + '" target="_blank" rel="noopener">求人ページを開く</a>';
      links += '<a href="https://www.google.com/maps?q=' + r.lat + ',' + r.lon + '" target="_blank" rel="noopener">Googleマップ</a>';
      return {{
        memoKey: "rec|" + r.id,
        title: r.n, badge: (r.k === "ボランティア" ? "ボランティア募集" : "求人・パート等"),
        badgeColor: r.col, warnBadge: r.dl ? ("締切: " + r.dl) : "", warnClass: "",
        short: r.k + " / " + (r.t || "") + (r.jt ? " / " + r.jt.replace(/\\n/g, " ") : ""),
        meta: lines.join("<br/>"), links: links
      }};
    }}

    function sbInfoObj(s) {{
      var lines = [];
      lines.push("NO: " + esc(s.no) + " ／ エリア: " + esc(s.ar));
      lines.push("標識・看板種類: " + esc(s.k));
      if (s.m) lines.push("メモ: " + esc(s.m));
      lines.push("座標(WGS84): " + s.lat.toFixed(5) + ", " + s.lon.toFixed(5));
      lines.push("元座標(旧日本測地系): " + s.ry.toFixed(5) + ", " + s.rx.toFixed(5));
      var links = '<a href="https://www.google.com/maps?q=' + s.lat + ',' + s.lon + '" target="_blank" rel="noopener">Googleマップ</a>';
      return {{
        memoKey: "sb|" + s.no,
        title: "バスNo." + s.no + " " + s.n,
        badge: "オンデマンドバス：" + s.k, badgeColor: s.col,
        short: s.ar + " / " + s.k + (s.m ? " / " + s.m : ""),
        meta: lines.join("<br/>"), links: links
      }};
    }}

    function gtfsGroupLabel(g) {{
      if (g === "comm") return "紀の川コミュニティバス";
      if (g === "resv") return "地域巡回バス（予約制）";
      return "地域巡回バス";
    }}
    function gtfsRouteInfoObj(r) {{
      var lines = [];
      if (r.svc) lines.push("運行日: " + esc(r.svc));
      if (r.fare) lines.push("運賃: " + esc(r.fare));
      lines.push("便数: 1日 " + r.tc + " 便 ／ 停留所: " + r.sc + " か所");
      if (r.via && r.via.length > 0) {{
        var viaTxt = r.via.length <= 16 ? r.via.join(" → ") : (r.via.slice(0, 14).join(" → ") + " … 他" + (r.via.length - 14) + "停");
        lines.push('<span style="font-size:12px;color:#475569;">主な経由: ' + esc(viaTxt) + '</span>');
      }}
      return {{
        memoKey: "gtfs-route|" + r.id,
        title: r.n,
        badge: gtfsGroupLabel(r.g), badgeColor: r.col,
        warnBadge: r.g === "resv" ? "要予約" : "", warnClass: "",
        short: (r.fare ? r.fare + " / " : "") + "1日" + r.tc + "便",
        meta: lines.join("<br/>"), links: ""
      }};
    }}
    function gtfsStopInfoObj(s) {{
      var lines = [];
      lines.push("停留所ID: " + esc((s.ids || [s.id]).join(", ")));
      if (s.sch && s.sch.length > 0) {{
        for (var i = 0; i < s.sch.length; i++) {{
          var sc = s.sch[i];
          var tmTxt = sc.times && sc.times.length > 0 ? sc.times.join(", ") : "-";
          lines.push(
            '<div style="margin-top:4px;padding:4px 6px;background:#f8fafc;border-left:3px solid ' + esc(sc.col) + ';border-radius:4px;font-size:12px;line-height:1.45;">' +
            '<div style="font-weight:700;color:#1e293b;">' + esc(sc.rn) + '（' + (sc.times ? sc.times.length : 0) + '便）</div>' +
            '<div style="color:#475569;font-size:11.5px;font-variant-numeric:tabular-nums;">' + esc(tmTxt) + '</div></div>'
          );
        }}
      }}
      lines.push('<div style="margin-top:4px;font-size:12px;color:#64748b;">座標: ' + s.lat.toFixed(5) + ", " + s.lon.toFixed(5) + '</div>');
      var links = '<a href="https://www.google.com/maps?q=' + s.lat + ',' + s.lon + '" target="_blank" rel="noopener">Googleマップ</a>';
      var rNames = (s.sch || []).map(function(x) {{ return x.rn; }}).join(" / ");
      return {{
        memoKey: "gtfs-stop|" + s.id,
        title: s.n + "（バス停）",
        badge: gtfsGroupLabel(s.pg), badgeColor: s.col,
        warnBadge: (s.gs && s.gs.length === 1 && s.gs[0] === "resv") ? "要予約" : "", warnClass: "",
        short: rNames || gtfsGroupLabel(s.pg),
        meta: lines.join(""), links: links
      }};
    }}

    function readInfo(node) {{
      if (node._featureInfo) return node._featureInfo;
      if (node.getAttribute && node.getAttribute("data-rec") === "1") return recInfoObj(RECS[Number(node.getAttribute("data-idx"))]);
      if (node.getAttribute && node.getAttribute("data-sb") === "1") return sbInfoObj(SBS[Number(node.getAttribute("data-idx"))]);
      if (node.getAttribute && node.getAttribute("data-gtfs-stop") === "1") return gtfsStopInfoObj(GTFS_STOPS[Number(node.getAttribute("data-idx"))]);
      if (node.getAttribute && node.getAttribute("data-gtfs-route") === "1") return gtfsRouteInfoObj(GTFS_ROUTES[Number(node.getAttribute("data-idx"))]);
      if (node.getAttribute && node.getAttribute("data-fac") === "1") return facInfoObj(FACS[Number(node.getAttribute("data-idx"))]);
      if (node.getAttribute && node.getAttribute("data-title")) {{
        var badge = node.getAttribute("data-badge") || "";
        var title = node.getAttribute("data-title");
        var sh = node.getAttribute("data-short") || badge;
        var lat = node.getAttribute("data-lat"), lon = node.getAttribute("data-lon");
        var lk = (lat && lon) ? '<a href="https://www.google.com/maps?q=' + esc(lat) + ',' + esc(lon) + '" target="_blank" rel="noopener">Googleマップ</a>' : "";
        return {{
          memoKey: "pt|" + badge + "|" + title + (lat && lon ? "|" + lat + "," + lon : ""),
          title: title, badge: badge, badgeColor: node.getAttribute("data-color") || "#475569",
          short: sh, meta: esc(sh).replace(/／/g, "<br/>"), links: lk
        }};
      }}
      return null;
    }}

    // ポイントごとのローカルメモ（localStorage保存）
    var MEMO_STORAGE_KEY = "kinokawa_iwade_point_memos_v1";
    var memoCache = null;
    function loadMemoStore() {{
      if (memoCache) return memoCache;
      try {{
        var raw = window.localStorage ? window.localStorage.getItem(MEMO_STORAGE_KEY) : null;
        var parsed = raw ? JSON.parse(raw) : {{}};
        memoCache = (parsed && typeof parsed === "object" && !Array.isArray(parsed)) ? parsed : {{}};
      }} catch (_) {{
        memoCache = {{}};
      }}
      return memoCache;
    }}
    function saveMemoStore() {{
      try {{
        if (window.localStorage) window.localStorage.setItem(MEMO_STORAGE_KEY, JSON.stringify(memoCache || {{}}));
      }} catch (_) {{}}
    }}
    function fmtMemoTime(d) {{
      function p2(n) {{ return (n < 10 ? "0" : "") + n; }}
      return d.getFullYear() + "/" + p2(d.getMonth() + 1) + "/" + p2(d.getDate()) + " " + p2(d.getHours()) + ":" + p2(d.getMinutes());
    }}
    function getPointMemos(key) {{
      if (!key) return [];
      var st = loadMemoStore();
      return Array.isArray(st[key]) ? st[key] : [];
    }}
    function addPointMemo(key, text) {{
      var t = String(text || "").trim();
      if (!key || !t) return false;
      var st = loadMemoStore();
      if (!Array.isArray(st[key])) st[key] = [];
      st[key].unshift({{ t: fmtMemoTime(new Date()), text: t }});
      saveMemoStore();
      return true;
    }}
    function delPointMemo(key, idx) {{
      var st = loadMemoStore();
      if (!Array.isArray(st[key])) return;
      st[key].splice(idx, 1);
      if (st[key].length === 0) delete st[key];
      saveMemoStore();
    }}

    function getRealBox() {{
      var appEl = document.querySelector(".app");
      var br = appEl ? appEl.getBoundingClientRect() : null;
      var rw = (br && br.width > 100) ? br.width : (window.innerWidth || 390);
      var rh = (br && br.height > 100) ? br.height : (window.innerHeight || 664);
      return {{ w: rw, h: rh }};
    }}
    function syncViewportMetrics() {{
      var b = getRealBox();
      var isLandShort = (b.w > b.h && b.h <= 520 && b.w >= 560);
      document.body.classList.toggle("landscape-short", isLandShort);
      var root = document.documentElement.style;
      var addrMax = Math.max(120, Math.min(240, Math.round(b.h * 0.42)));
      root.setProperty("--addr-max", addrMax + "px");
      if (isLandShort) {{
        root.setProperty("--sheet-body-max", Math.max(120, Math.round(b.h * 0.48)) + "px");
        root.setProperty("--sheet-body-exp", Math.max(160, Math.round(b.h * 0.64)) + "px");
      }} else if (b.w < 900) {{
        root.setProperty("--sheet-body-max", Math.max(170, Math.min(420, Math.round(b.h * 0.42))) + "px");
        root.setProperty("--sheet-body-exp", Math.max(250, Math.min(580, Math.round(b.h * 0.64))) + "px");
      }} else {{
        root.setProperty("--sheet-body-max", Math.max(200, Math.min(400, Math.round(b.h * 0.42))) + "px");
        root.setProperty("--sheet-body-exp", Math.max(280, Math.min(580, Math.round(b.h * 0.64))) + "px");
      }}
    }}
    function updateSheetOffset() {{
      if (!infoSheet.classList.contains("show")) {{
        document.documentElement.style.removeProperty("--sheet-h");
        document.body.classList.remove("sheet-tall");
        return;
      }}
      var h = Math.round(infoSheet.getBoundingClientRect().height || infoSheet.offsetHeight || 220);
      document.documentElement.style.setProperty("--sheet-h", h + "px");
      var b = getRealBox();
      document.body.classList.toggle("sheet-tall", h > b.h - 155);
    }}
    ["pointerdown", "pointermove", "pointerup", "wheel", "mousedown", "touchstart", "touchmove"].forEach(function(ev) {{
      infoSheet.addEventListener(ev, function(e) {{ e.stopPropagation(); }}, {{ passive: true }});
    }});
    function closeSheet() {{
      infoSheet.classList.remove("show");
      infoSheet.classList.remove("expanded");
      document.body.classList.remove("sheet-open");
      document.body.classList.remove("sheet-tall");
      document.documentElement.style.removeProperty("--sheet-h");
    }}

    function showSheet(info) {{
      syncViewportMetrics();
      infoSheet.classList.remove("expanded");
      var memoKey = info.memoKey || ("pt|" + (info.badge || "") + "|" + (info.title || ""));
      var b = info.badge ? '<span class="sheet-badge" style="background:' + esc(info.badgeColor) + '">' + esc(info.badge) + '</span>' : "";
      var w = info.warnBadge ? '<span class="warn-badge' + esc(info.warnClass || "") + '">' + esc(info.warnBadge) + '</span>' : "";
      var bd = (b || w) ? '<div class="sheet-badges">' + b + w + '</div>' : "";
      var body = (info.meta ? '<div class="sheet-meta">' + info.meta + '</div>' : '') + (info.extraHtml || '') + '<div class="sheet-memo"></div>';
      var lk = info.links ? '<div class="sheet-links">' + info.links + '</div>' : "";
      infoSheet.innerHTML =
        '<div class="sheet-grip" role="button" aria-label="詳細の高さを切り替え"><span></span></div>' +
        '<div class="sheet-head"><div style="min-width:0;flex:1;">' + bd +
        '<div class="sheet-title">' + esc(info.title) + '</div></div>' +
        '<div class="sheet-head-actions">' +
        '<button class="expand-btn" type="button" aria-label="詳細を拡大">拡大</button>' +
        '<button class="close-btn" type="button" aria-label="閉じる">×</button></div></div>' +
        (body ? '<div class="sheet-body">' + body + '</div>' : '') + lk;
      infoSheet.querySelector(".close-btn").onclick = closeSheet;
      var expBtn = infoSheet.querySelector(".expand-btn");
      var grip = infoSheet.querySelector(".sheet-grip");
      var sb = infoSheet.querySelector(".sheet-body");
      function refreshSheetLayout() {{
        if (expBtn && sb) expBtn.style.display = (sb.scrollHeight > sb.clientHeight + 4 || infoSheet.classList.contains("expanded")) ? "" : "none";
        updateSheetOffset();
      }}
      function renderMemoBox() {{
        var box = infoSheet.querySelector(".sheet-memo");
        if (!box) return;
        var list = getPointMemos(memoKey);
        var listHtml = "";
        if (list.length > 0) {{
          listHtml = '<div class="sheet-memo-list">';
          for (var mi = 0; mi < list.length; mi++) {{
            listHtml += '<div class="sheet-memo-item">' +
              '<span class="sheet-memo-time">' + esc(list[mi].t) + '</span>' +
              '<span class="sheet-memo-text">' + esc(list[mi].text) + '</span>' +
              '<button class="sheet-memo-del" type="button" data-del-memo="' + mi + '" aria-label="メモを削除">×</button>' +
              '</div>';
          }}
          listHtml += '</div>';
        }}
        box.innerHTML = listHtml +
          '<form class="sheet-memo-form">' +
          '<input class="sheet-memo-input" type="text" placeholder="メモを書く..." autocomplete="off" />' +
          '<button class="sheet-memo-btn" type="submit">保存</button>' +
          '</form>';
        box.querySelectorAll("[data-del-memo]").forEach(function(btn) {{
          btn.onclick = function() {{
            delPointMemo(memoKey, Number(btn.getAttribute("data-del-memo")));
            renderMemoBox();
            requestAnimationFrame(refreshSheetLayout);
          }};
        }});
        var form = box.querySelector(".sheet-memo-form");
        var inp = box.querySelector(".sheet-memo-input");
        form.onsubmit = function(ev) {{
          ev.preventDefault();
          if (addPointMemo(memoKey, inp.value)) {{
            renderMemoBox();
            requestAnimationFrame(refreshSheetLayout);
          }}
        }};
      }}
      renderMemoBox();
      function toggleExpand() {{
        var isExp = infoSheet.classList.toggle("expanded");
        if (expBtn) expBtn.textContent = isExp ? "戻す" : "拡大";
        updateSheetOffset();
        requestAnimationFrame(updateSheetOffset);
        setTimeout(updateSheetOffset, 60);
      }}
      if (expBtn) expBtn.onclick = toggleExpand;
      if (grip) grip.onclick = toggleExpand;
      if (info.onMount) info.onMount(infoSheet);
      infoSheet.classList.add("show");
      document.body.classList.add("sheet-open");
      if (sb) sb.scrollTop = 0;
      refreshSheetLayout();
      requestAnimationFrame(refreshSheetLayout);
      setTimeout(updateSheetOffset, 90);
    }}

    var isFine = false;
    try {{ isFine = !!(window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches); }} catch (_) {{}}
    var dragging = false;
    if (isFine) {{
      svg.addEventListener("pointermove", function(e) {{
        if (e.pointerType !== "mouse" || dragging) {{ tooltip.style.display = "none"; return; }}
        var hit = document.elementFromPoint(e.clientX, e.clientY);
        var pick = hit && hit.closest ? hit.closest("[data-pick]") : null;
        var info = pick ? readInfo(pick) : null;
        if (!info) {{ tooltip.style.display = "none"; return; }}
        tooltip.innerHTML = "<strong>" + esc(info.title) + '</strong><div class="meta">' + esc(info.short || info.badge) + "</div>";
        var r = wrap.getBoundingClientRect();
        var x = e.clientX - r.left + 12, y = e.clientY - r.top + 12;
        if (x + 260 > r.width) x = e.clientX - r.left - 260;
        if (y + 80 > r.height) y = e.clientY - r.top - 72;
        tooltip.style.left = x + "px"; tooltip.style.top = y + "px"; tooltip.style.display = "block";
      }});
      svg.addEventListener("pointerleave", function() {{ tooltip.style.display = "none"; }});
    }}

    var dynLabels = [], dynPins = [];
    svg.querySelectorAll(".dyn-lbl").forEach(function(n) {{ dynLabels.push({{ g: n, x: Number(n.getAttribute("data-x")), y: Number(n.getAttribute("data-y")) }}); }});
    svg.querySelectorAll(".dyn-pin").forEach(function(n) {{ dynPins.push({{ g: n, x: Number(n.getAttribute("data-x")), y: Number(n.getAttribute("data-y")) }}); }});

    var vb = {{ x: {init_x}, y: {init_y}, w: {init_w}, h: {init_h} }};
    var searchPinState = null;

    function applyVB() {{
      svg.setAttribute("viewBox", vb.x + " " + vb.y + " " + vb.w + " " + vb.h);
      updateScale(); updateScaleBar();
    }}
    function fitToBoth() {{
      var rect = wrap.getBoundingClientRect();
      var rw = Math.max(1, rect.width || window.innerWidth || 390);
      var rh = Math.max(1, rect.height || 520);
      var aspect = rw / rh;
      var kb = META.kino_box;
      var kw = kb[2] - kb[0], kh = kb[3] - kb[1];
      var kcx = (kb[0] + kb[2]) / 2, kcy = (kb[1] + kb[3]) / 2;
      var pad = aspect < 0.9 ? 1.08 : 1.18;
      var w = kw * pad, h = w / aspect;
      if (h < kh * pad) {{ h = kh * pad; w = h * aspect; }}
      vb = {{ x: kcx - w / 2, y: kcy - h / 2, w: w, h: h }};
      applyVB();
    }}
    function updateScale() {{
      var rect = wrap.getBoundingClientRect();
      var pxPerSvg = rect.width > 0 ? rect.width / vb.w : 1;
      var ls = Math.max(0.28, Math.min(1.42, 1.0 / Math.pow(pxPerSvg, 0.58))).toFixed(3);
      var ps = Math.max(0.28, Math.min(1.25, 1.05 / Math.pow(pxPerSvg, 0.62))).toFixed(3);
      var fs = Math.max(0.30, Math.min(1.22, 1.06 / Math.pow(pxPerSvg, 0.60))).toFixed(3);
      var rs = Math.max(0.36, Math.min(1.26, 1.08 / Math.pow(pxPerSvg, 0.58))).toFixed(3);
      var ss = Math.max(0.26, Math.min(1.18, 0.96 / Math.pow(pxPerSvg, 0.55))).toFixed(3);
      var gs = Math.max(0.30, Math.min(1.20, 1.00 / Math.pow(pxPerSvg, 0.56))).toFixed(3);
      var sp = Math.max(0.35, Math.min(1.35, 1.05 / Math.pow(pxPerSvg, 0.62))).toFixed(3);
      for (var i = 0; i < dynLabels.length; i++) dynLabels[i].g.setAttribute("transform", "translate(" + dynLabels[i].x + "," + dynLabels[i].y + ") scale(" + ls + ")");
      for (var j = 0; j < dynPins.length; j++) dynPins[j].g.setAttribute("transform", "translate(" + dynPins[j].x + "," + dynPins[j].y + ") scale(" + ps + ")");
      for (var k = 0; k < facNodes.length; k++) facNodes[k].g.setAttribute("transform", "translate(" + facNodes[k].x + "," + facNodes[k].y + ") scale(" + fs + ")");
      for (var ri = 0; ri < recNodes.length; ri++) recNodes[ri].g.setAttribute("transform", "translate(" + recNodes[ri].x + "," + recNodes[ri].y + ") scale(" + rs + ")");
      for (var si = 0; si < sbNodes.length; si++) sbNodes[si].g.setAttribute("transform", "translate(" + sbNodes[si].x + "," + sbNodes[si].y + ") scale(" + ss + ")");
      for (var gi = 0; gi < gtfsStopNodes.length; gi++) gtfsStopNodes[gi].g.setAttribute("transform", "translate(" + gtfsStopNodes[gi].x + "," + gtfsStopNodes[gi].y + ") scale(" + gs + ")");
      if (searchPinState && searchPinState.g) searchPinState.g.setAttribute("transform", "translate(" + searchPinState.x + "," + searchPinState.y + ") scale(" + sp + ")");
    }}
    function updateScaleBar() {{
      var rect = wrap.getBoundingClientRect();
      if (!rect.width) return;
      var mPerPx = (vb.w / W) * WIDTH_M / rect.width;
      var cands = [100, 200, 500, 1000, 2000, 5000, 10000];
      var best = 5000;
      for (var i = 0; i < cands.length; i++) {{
        var px = cands[i] / mPerPx;
        if (px >= 46 && px <= 130) {{ best = cands[i]; break; }}
        best = cands[i];
      }}
      document.getElementById("scaleLine").style.width = Math.max(24, Math.min(140, best / mPerPx)).toFixed(0) + "px";
      document.getElementById("scaleText").textContent = best >= 1000 ? (best / 1000) + " km" : best + " m";
    }}
    function zoomAt(factor, cxR, cyR) {{
      if (cxR == null) cxR = 0.5;
      if (cyR == null) cyR = 0.5;
      var nw = Math.max(W * 0.05, Math.min(W * 1.65, vb.w * factor));
      var nh = nw * (vb.h / vb.w);
      var cx = vb.x + vb.w * cxR, cy = vb.y + vb.h * cyR;
      vb.x = cx - nw * cxR; vb.y = cy - nh * cyR; vb.w = nw; vb.h = nh;
      applyVB();
    }}
    document.getElementById("zoomIn").onclick = function() {{ zoomAt(0.72); }};
    document.getElementById("zoomOut").onclick = function() {{ zoomAt(1.38); }};
    document.getElementById("resetView").onclick = fitToBoth;

    // タッチ・マウス操作
    var ptrs = {{}}, pCnt = 0, down = null, lastTap = {{ time: 0, x: 0, y: 0 }}, prevDist = null, prevC = null;
    function getPinch() {{
      var ks = Object.keys(ptrs), a = ptrs[ks[0]], b = ptrs[ks[1]];
      return {{ dist: Math.hypot(b.clientX - a.clientX, b.clientY - a.clientY), cx: (a.clientX + b.clientX) / 2, cy: (a.clientY + b.clientY) / 2 }};
    }}
    wrap.addEventListener("pointerdown", function(e) {{
      if (e.pointerType === "mouse" && e.button !== 0) return;
      try {{ wrap.setPointerCapture(e.pointerId); }} catch (_) {{}}
      ptrs[e.pointerId] = {{ clientX: e.clientX, clientY: e.clientY }};
      pCnt = Object.keys(ptrs).length; tooltip.style.display = "none";
      if (pCnt === 1) {{ dragging = false; down = {{ x: e.clientX, y: e.clientY, vb: {{ x: vb.x, y: vb.y, w: vb.w, h: vb.h }} }}; }}
      else if (pCnt === 2) {{ dragging = true; var p = getPinch(); prevDist = p.dist; prevC = {{ x: p.cx, y: p.cy }}; }}
    }});
    wrap.addEventListener("pointermove", function(e) {{
      if (!ptrs[e.pointerId]) return;
      ptrs[e.pointerId] = {{ clientX: e.clientX, clientY: e.clientY }};
      var r = wrap.getBoundingClientRect();
      if (pCnt === 1 && down) {{
        var dx = e.clientX - down.x, dy = e.clientY - down.y;
        if (Math.hypot(dx, dy) > 5) dragging = true;
        if (dragging) {{ vb.x = down.vb.x - dx * (down.vb.w / r.width); vb.y = down.vb.y - dy * (down.vb.h / r.height); applyVB(); }}
      }} else if (pCnt === 2 && prevDist) {{
        var p = getPinch();
        vb.x -= (p.cx - prevC.x) * (vb.w / r.width); vb.y -= (p.cy - prevC.y) * (vb.h / r.height);
        zoomAt(prevDist / Math.max(10, p.dist), (p.cx - r.left) / r.width, (p.cy - r.top) / r.height);
        prevDist = p.dist; prevC = {{ x: p.cx, y: p.cy }};
      }}
    }});
    function endPtr(e) {{
      var wasSingle = (pCnt === 1 && down && !dragging);
      delete ptrs[e.pointerId]; pCnt = Object.keys(ptrs).length;
      if (pCnt < 2) {{ prevDist = null; prevC = null; }}
      if (wasSingle) {{
        var now = Date.now(), r = wrap.getBoundingClientRect();
        if (now - lastTap.time < 300 && Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < 24) {{
          zoomAt(0.55, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height);
          lastTap = {{ time: 0, x: 0, y: 0 }};
        }} else {{
          lastTap = {{ time: now, x: e.clientX, y: e.clientY }};
          var hit = document.elementFromPoint(e.clientX, e.clientY);
          var pick = hit && hit.closest ? hit.closest("[data-pick]") : null;
          var info = pick ? readInfo(pick) : null;
          if (info) showSheet(info);
        }}
      }}
      if (pCnt === 0) {{ down = null; dragging = false; }}
    }}
    wrap.addEventListener("pointerup", endPtr);
    wrap.addEventListener("pointercancel", endPtr);
    wrap.addEventListener("wheel", function(e) {{
      e.preventDefault();
      var r = wrap.getBoundingClientRect();
      zoomAt(e.deltaY < 0 ? 0.84 : 1.19, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height);
    }}, {{ passive: false }});

    // ドロワー
    function openDrawer() {{ drawer.classList.add("open"); backdrop.classList.add("show"); }}
    function closeDrawer() {{ drawer.classList.remove("open"); backdrop.classList.remove("show"); }}
    document.getElementById("btnLayer").onclick = openDrawer;
    document.getElementById("btnCloseDrawer").onclick = closeDrawer;
    backdrop.onclick = closeDrawer;

    // ベースレイヤー切替
    document.querySelectorAll("input[data-layer]:not(.fac-cb)").forEach(function(cb) {{
      cb.addEventListener("change", function() {{
        var g = document.getElementById(this.getAttribute("data-layer"));
        if (g) g.style.display = this.checked ? "" : "none";
      }});
    }});

    // 26属性レイヤー・クイック切替・地区・検索
    function getActiveCats() {{
      var act = {{}};
      document.querySelectorAll(".fac-cb").forEach(function(cb) {{ if (cb.checked) act[cb.getAttribute("data-cat")] = true; }});
      return act;
    }}
    function ensureFacLayerOn(rec) {{
      if (!rec || !rec.g) return;
      var cb = document.querySelector('.fac-cb[data-layer="' + rec.g + '"]');
      if (cb && !cb.checked) {{
        cb.checked = true;
        applyFilters();
      }}
    }}
    function applyFilters() {{
      var act = getActiveCats();
      var hasActiveCat = Object.keys(act).length > 0;
      var town = document.getElementById("townFilter").value;
      var q = (document.getElementById("facSearch").value || "").trim().toLowerCase();
      document.querySelectorAll(".fac-cb").forEach(function(cb) {{
        var g = document.getElementById(cb.getAttribute("data-layer"));
        if (g) g.style.display = cb.checked ? "" : "none";
      }});
      var listEl = document.getElementById("facList");
      listEl.innerHTML = "";
      var activeMatches = [], allMatches = [];
      for (var i = 0; i < FACS.length; i++) {{
        var f = FACS[i];
        var matchTQ = (!town || f.t === town) && (!q || (f.n + " " + f.c + " " + f.sub + " " + f.a + " " + f.t + " " + f.m).toLowerCase().indexOf(q) >= 0);
        var mapVis = !!act[f.c] && matchTQ;
        if (facNodeMap[i]) facNodeMap[i].style.display = mapVis ? "" : "none";
        if (matchTQ) {{
          allMatches.push(f);
          if (act[f.c]) activeMatches.push(f);
        }}
      }}
      var useFallback = false;
      var listSrc;
      if (!hasActiveCat) {{
        listSrc = allMatches;
      }} else if (activeMatches.length === 0 && q && allMatches.length > 0) {{
        listSrc = allMatches;
        useFallback = true;
      }} else {{
        listSrc = activeMatches;
      }}
      if (useFallback) {{
        var hint = document.createElement("div");
        hint.style.cssText = "font-size:10px;color:#b45309;background:#fffbeb;border-radius:5px;padding:4px 6px;margin-bottom:3px;";
        hint.textContent = "※ OFF中の属性から一致（タップで表示ON）";
        listEl.appendChild(hint);
      }}
      var shown = listSrc.length, rendered = 0;
      for (var li = 0; li < listSrc.length && rendered < 120; li++) {{
        var item = listSrc[li];
        rendered++;
        var row = document.createElement("div");
        row.className = "fac-item";
        var stTag = (item.st === "要確認") ? " ・ 要確認" : (item.st === "廃止" ? " ・ 廃止" : "");
        row.innerHTML = '<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:' + item.col + ';flex-shrink:0;"></span>' +
          '<div style="min-width:0;flex:1;"><div style="font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + esc(item.n) + '</div>' +
          '<div class="sub-txt">' + esc(item.c) + ' ・ ' + esc(item.t) + stTag + '</div></div>';
        (function(rec) {{
          row.onclick = function() {{
            ensureFacLayerOn(rec);
            flyTo(rec.x, rec.y, 130);
            showSheet(facInfoObj(rec));
            if (window.innerWidth < 900 || document.body.classList.contains("landscape-short")) closeDrawer();
          }};
        }})(item);
        listEl.appendChild(row);
      }}
      if (shown === 0) {{
        var empty = document.createElement("div");
        empty.style.cssText = "font-size:11px;color:#64748b;text-align:center;padding:12px 6px;";
        empty.textContent = "該当する施設・拠点がありません";
        listEl.appendChild(empty);
      }} else if (shown > rendered) {{
        var more = document.createElement("div");
        more.style.cssText = "font-size:10.5px;color:#59636e;text-align:center;padding:5px;";
        more.textContent = "他 " + (shown - rendered) + " 件（検索・地区で絞り込めます）";
        listEl.appendChild(more);
      }}
      document.getElementById("facShownBadge").textContent = shown + "件";
    }}
    document.querySelectorAll(".fac-cb").forEach(function(cb) {{ cb.addEventListener("change", applyFilters); }});
    document.getElementById("townFilter").addEventListener("change", applyFilters);
    document.getElementById("facSearch").addEventListener("input", applyFilters);
    function applyExtraFilters() {{
      var rAct = {{}};
      document.querySelectorAll(".rec-cb").forEach(function(cb) {{
        if (cb.checked) rAct[cb.getAttribute("data-kind")] = true;
        var g = document.getElementById(cb.getAttribute("data-layer"));
        if (g) g.style.display = cb.checked ? "" : "none";
      }});
      var sAct = {{}};
      document.querySelectorAll(".sb-cb").forEach(function(cb) {{
        if (cb.checked) sAct[cb.getAttribute("data-grp")] = true;
        var g = document.getElementById(cb.getAttribute("data-layer"));
        if (g) g.style.display = cb.checked ? "" : "none";
      }});
      var sbArea = document.getElementById("sbAreaFilter").value;
      var sbShown = 0;
      for (var si = 0; si < SBS.length; si++) {{
        var s = SBS[si];
        var svis = !!sAct[s.g] && (!sbArea || s.ar === sbArea);
        if (sbNodeMap[si]) sbNodeMap[si].style.display = svis ? "" : "none";
        if (svis) sbShown++;
      }}
      document.getElementById("sbShownBadge").textContent = sbShown + "件";
    }}
    document.querySelectorAll(".rec-cb").forEach(function(cb) {{ cb.addEventListener("change", applyExtraFilters); }});
    document.querySelectorAll(".sb-cb").forEach(function(cb) {{ cb.addEventListener("change", applyExtraFilters); }});
    document.getElementById("sbAreaFilter").addEventListener("change", applyExtraFilters);

    function applyGtfsFilters() {{
      var gAct = {{}};
      document.querySelectorAll(".gtfs-cb").forEach(function(cb) {{
        if (cb.checked) gAct[cb.getAttribute("data-grp")] = true;
      }});
      var routeSel = document.getElementById("gtfsRouteFilter");
      var selRid = routeSel ? routeSel.value : "";
      var showStopsCb = document.getElementById("cbGtfsStops");
      var showStops = !showStopsCb || showStopsCb.checked;

      var visRouteIds = {{}};
      var shownRoutes = 0;
      for (var ri = 0; ri < GTFS_ROUTES.length; ri++) {{
        var r = GTFS_ROUTES[ri];
        var rvis = !!gAct[r.g] && (!selRid || r.id === selRid);
        if (gtfsRouteNodeMap[ri]) gtfsRouteNodeMap[ri].style.display = rvis ? "" : "none";
        if (rvis) {{ shownRoutes++; visRouteIds[r.id] = true; }}
      }}
      var grpR = document.getElementById("grp-gtfs-routes");
      if (grpR) grpR.style.display = shownRoutes > 0 ? "" : "none";

      var shownStops = 0;
      for (var si = 0; si < GTFS_STOPS.length; si++) {{
        var s = GTFS_STOPS[si];
        var hit = false;
        if (showStops && shownRoutes > 0 && s.rids) {{
          for (var j = 0; j < s.rids.length; j++) {{
            if (visRouteIds[s.rids[j]]) {{ hit = true; break; }}
          }}
        }}
        if (gtfsStopNodeMap[si]) gtfsStopNodeMap[si].style.display = hit ? "" : "none";
        if (hit) shownStops++;
      }}
      var grpS = document.getElementById("grp-gtfs-stops");
      if (grpS) grpS.style.display = shownStops > 0 ? "" : "none";

      var rb = document.getElementById("gtfsShownBadge");
      if (rb) rb.textContent = shownRoutes + "路線";
      var sb = document.getElementById("gtfsStopBadge");
      if (sb) sb.textContent = shownStops + "停";
    }}
    document.querySelectorAll(".gtfs-cb").forEach(function(cb) {{ cb.addEventListener("change", applyGtfsFilters); }});
    var cbGtfsStopsEl = document.getElementById("cbGtfsStops");
    if (cbGtfsStopsEl) cbGtfsStopsEl.addEventListener("change", applyGtfsFilters);
    var gtfsRouteFilterEl = document.getElementById("gtfsRouteFilter");
    if (gtfsRouteFilterEl) gtfsRouteFilterEl.addEventListener("change", function() {{
      var rid = this.value;
      if (rid) {{
        for (var i = 0; i < GTFS_ROUTES.length; i++) {{
          if (GTFS_ROUTES[i].id === rid) {{
            var grp = GTFS_ROUTES[i].g;
            document.querySelectorAll(".gtfs-cb").forEach(function(cb) {{
              if (cb.getAttribute("data-grp") === grp) cb.checked = true;
            }});
            break;
          }}
        }}
      }}
      applyGtfsFilters();
    }});

    document.getElementById("btnAllOn").onclick = function() {{
      document.querySelectorAll(".fac-cb,.rec-cb,.sb-cb,.pub-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = true; var g = document.getElementById(cb.getAttribute("data-layer")); if (g) g.style.display = ""; }});
      if (cbGtfsStopsEl) cbGtfsStopsEl.checked = true;
      if (gtfsRouteFilterEl) gtfsRouteFilterEl.value = "";
      var cl = document.getElementById("cbCluster"); if (cl) {{ cl.checked = true; var gl = document.getElementById("grp-cluster-lines"); if (gl) gl.style.display = ""; }}
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnAllOff").onclick = function() {{
      document.querySelectorAll(".fac-cb,.rec-cb,.sb-cb,.pub-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = false; var g = document.getElementById(cb.getAttribute("data-layer")); if (g) g.style.display = "none"; }});
      if (gtfsRouteFilterEl) gtfsRouteFilterEl.value = "";
      var cl = document.getElementById("cbCluster"); if (cl) {{ cl.checked = false; var gl = document.getElementById("grp-cluster-lines"); if (gl) gl.style.display = "none"; }}
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnCareOnly").onclick = function() {{
      document.querySelectorAll(".fac-cb").forEach(function(cb) {{ cb.checked = (cb.getAttribute("data-kind") === "care"); }});
      document.querySelectorAll(".rec-cb,.sb-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = false; }});
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnMedOnly").onclick = function() {{
      document.querySelectorAll(".fac-cb").forEach(function(cb) {{ cb.checked = (cb.getAttribute("data-kind") === "med"); }});
      document.querySelectorAll(".rec-cb,.sb-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = false; }});
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnActOnly").onclick = function() {{
      document.querySelectorAll(".fac-cb").forEach(function(cb) {{ cb.checked = (cb.getAttribute("data-kind") === "act"); }});
      document.querySelectorAll(".rec-cb,.sb-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = false; }});
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnRecOnly").onclick = function() {{
      document.querySelectorAll(".fac-cb,.sb-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = false; }});
      document.querySelectorAll(".rec-cb").forEach(function(cb) {{ cb.checked = true; }});
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnSbOnly").onclick = function() {{
      document.querySelectorAll(".fac-cb,.rec-cb,.gtfs-cb").forEach(function(cb) {{ cb.checked = false; }});
      document.querySelectorAll(".sb-cb").forEach(function(cb) {{ cb.checked = true; }});
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};
    document.getElementById("btnGtfsOnly").onclick = function() {{
      document.querySelectorAll(".fac-cb,.rec-cb,.sb-cb").forEach(function(cb) {{ cb.checked = false; }});
      document.querySelectorAll(".gtfs-cb").forEach(function(cb) {{ cb.checked = true; }});
      if (cbGtfsStopsEl) cbGtfsStopsEl.checked = true;
      if (gtfsRouteFilterEl) gtfsRouteFilterEl.value = "";
      applyFilters(); applyExtraFilters(); applyGtfsFilters();
    }};

    document.getElementById("btnExport").onclick = function() {{
      var act = getActiveCats(), town = document.getElementById("townFilter").value;
      var q = (document.getElementById("facSearch").value || "").trim().toLowerCase();
      var feats = [];
      for (var i = 0; i < FACS.length; i++) {{
        var f = FACS[i];
        if (!act[f.c] || (town && f.t !== town)) continue;
        if (q && (f.n + " " + f.c + " " + f.sub + " " + f.a + " " + f.t + " " + f.m).toLowerCase().indexOf(q) < 0) continue;
        feats.push({{ type: "Feature", geometry: {{ type: "Point", coordinates: [f.lon, f.lat] }}, properties: {{ city: f.city, category: f.c, subtype: f.sub, name: f.n, zip: f.z, address: f.a, phone: f.p, town: f.t, status: f.st, note: f.m }} }});
      }}
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify({{ type: "FeatureCollection", features: feats }}, null, 2)], {{ type: "application/geo+json" }}));
      a.download = "kinokawa_iwade_facilities.geojson";
      a.click();
    }};

    // ===== 完全オフライン住所検索（紀の川市・岩出市 164大字・地番収録） =====
    var gSearchPin = document.getElementById("grp-search-pin");
    var addrBar = document.getElementById("addrBar");
    var addrForm = document.getElementById("addrForm");
    var addrInput = document.getElementById("addrInput");
    var addrClear = document.getElementById("addrClear");
    var addrResults = document.getElementById("addrResults");
    ["pointerdown", "pointermove", "pointerup", "wheel", "mousedown", "touchstart"].forEach(function(ev) {{
      addrBar.addEventListener(ev, function(e) {{ e.stopPropagation(); }}, {{ passive: ev !== "wheel" }});
    }});

    function projectLatLon(lat, lon) {{
      var p = META.proj, dl = lon - p.lon0, da = lat - p.lat0;
      var v = [dl, da, dl * dl, dl * da, da * da, 1], x = 0, y = 0;
      for (var i = 0; i < 6; i++) {{ x += v[i] * p.cx[i]; y += v[i] * p.cy[i]; }}
      return [x, y];
    }}
    function haversineM(la1, lo1, la2, lo2) {{
      var R = 6371000, r = Math.PI / 180;
      var s1 = Math.sin((la2 - la1) * r / 2), s2 = Math.sin((lo2 - lo1) * r / 2);
      var a = s1 * s1 + Math.cos(la1 * r) * Math.cos(la2 * r) * s2 * s2;
      return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }}
    function fmtDist(m) {{ return m >= 1000 ? (m / 1000).toFixed(2) + " km" : Math.round(m) + " m"; }}

    var flyAnimId = null;
    function flyTo(cx, cy, targetW) {{
      if (flyAnimId) {{ cancelAnimationFrame(flyAnimId); flyAnimId = null; }}
      var rect = wrap.getBoundingClientRect();
      var asp = (rect.width > 0 && rect.height > 0) ? (rect.width / rect.height) : (vb.w / vb.h);
      var tw = Math.max(W * 0.05, Math.min(W * 1.4, targetW || 130)), th = tw / asp;
      var from = {{ x: vb.x, y: vb.y, w: vb.w, h: vb.h }}, to = {{ x: cx - tw / 2, y: cy - th / 2, w: tw, h: th }};
      var start = Date.now(), dur = 340;
      function step() {{
        var t = Math.min(1, (Date.now() - start) / dur), e = 1 - Math.pow(1 - t, 3);
        vb = {{ x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e, w: from.w + (to.w - from.w) * e, h: from.h + (to.h - from.h) * e }};
        applyVB();
        if (t < 1) flyAnimId = requestAnimationFrame(step); else flyAnimId = null;
      }}
      flyAnimId = requestAnimationFrame(step);
    }}

    function hideAddrResults() {{ addrResults.classList.remove("show"); addrResults.innerHTML = ""; }}
    function clearSearchPin() {{
      gSearchPin.innerHTML = ""; searchPinState = null; addrInput.value = "";
      addrClear.classList.remove("show"); hideAddrResults();
      closeSheet();
    }}

    function setSearchPin(lat, lon, label, note) {{
      var pt = projectLatLon(lat, lon), sx = pt[0], sy = pt[1];
      var outOfMap = (sx < -420 || sx > W + 420 || sy < -520 || sy > H + 520);
      gSearchPin.innerHTML = "";
      var g = document.createElementNS(NS, "g");
      g.setAttribute("data-pick", "1"); g.setAttribute("transform", "translate(" + sx + "," + sy + ")");
      g.innerHTML = '<circle class="pin-pulse" cx="0" cy="0" r="8" fill="#ef4444" opacity="0.55" pointer-events="none"/>' +
        '<ellipse cx="0" cy="0" rx="6" ry="2.6" fill="rgba(15,23,42,0.28)" pointer-events="none"/>' +
        '<path d="M0,0 C-2,-5 -11,-13 -11,-21 A11,11 0 1,1 11,-21 C11,-13 2,-5 0,0 Z" fill="#ef4444" stroke="#ffffff" stroke-width="2.2" stroke-linejoin="round"/>' +
        '<circle cx="0" cy="-21" r="4.3" fill="#ffffff"/>';
      gSearchPin.appendChild(g);
      searchPinState = {{ g: g, x: sx, y: sy, lat: lat, lon: lon, label: label }};
      addrClear.classList.add("show"); hideAddrResults();

      var ranked = FACS.filter(function(f) {{ return f.st !== "廃止"; }})
        .map(function(f) {{ return {{ f: f, d: haversineM(lat, lon, f.lat, f.lon) }}; }})
        .sort(function(a, b) {{ return a.d - b.d; }}).slice(0, 3);
      var nearHtml = "";
      if (!outOfMap && ranked.length > 0) {{
        nearHtml = '<div class="near-list"><div class="near-title">近くの施設・活動拠点（直線距離・廃止除く）</div>';
        ranked.forEach(function(item) {{
          nearHtml += '<div class="near-row" data-near-idx="' + item.f.i + '">' +
            '<span style="display:inline-flex;align-items:center;gap:5px;min-width:0;flex:1;">' +
            '<span style="width:8px;height:8px;border-radius:50%;background:' + item.f.col + ';flex-shrink:0;"></span>' +
            '<span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + esc(item.f.n) + '</span></span>' +
            '<span class="near-dist">' + fmtDist(item.d) + '</span></div>';
        }});
        nearHtml += '</div>';
      }}
      var metaLines = [];
      if (outOfMap) metaLines.push('<span style="color:#b91c1c;font-weight:600;">※ 地図の表示範囲外です。</span>');
      metaLines.push("座標: " + lat.toFixed(5) + ", " + lon.toFixed(5));
      if (note) metaLines.push(esc(note));
      var info = {{
        memoKey: "search|" + label + "|" + lat.toFixed(5) + "," + lon.toFixed(5),
        title: label, badge: "検索地点", badgeColor: "#ef4444",
        short: "座標: " + lat.toFixed(5) + ", " + lon.toFixed(5),
        meta: metaLines.join("<br/>"),
        links: '<a href="https://www.google.com/maps?q=' + lat + ',' + lon + '" target="_blank" rel="noopener">Googleマップ</a><a href="#" data-clear-pin="1" style="background:#fef2f2;border-color:#fecaca;color:#b91c1c;">ピンを消す</a>',
        extraHtml: nearHtml,
        onMount: function(elS) {{
          var clr = elS.querySelector("[data-clear-pin]");
          if (clr) clr.onclick = function(ev) {{ ev.preventDefault(); clearSearchPin(); }};
          elS.querySelectorAll("[data-near-idx]").forEach(function(row) {{
            row.onclick = function() {{ var f = FACS[Number(row.getAttribute("data-near-idx"))]; if (f) {{ ensureFacLayerOn(f); flyTo(f.x, f.y, 120); showSheet(facInfoObj(f)); }} }};
          }});
        }}
      }};
      g._featureInfo = info;
      showSheet(info);
      if (!outOfMap) flyTo(sx, sy, 125); else updateScale();
    }}

    // 紀の川市・岩出市 オフライン住所DB構築
    var ADDR_LIST = [];
    (function() {{
      var lines = OFFLINE_RAW.split("\\n");
      for (var i = 0; i < lines.length; i++) {{
        var ln = lines[i]; if (!ln) continue;
        var p1 = ln.indexOf("|"), p2 = ln.indexOf("|", p1 + 1);
        if (p1 < 0 || p2 < 0) continue;
        var ck = ln.substring(0, p1), cp = ck.indexOf(":");
        var city = ck.substring(0, cp), nm = ck.substring(cp + 1);
        var oc = ln.substring(p1 + 1, p2).split(",");
        ADDR_LIST.push({{ city: city, nm: nm, ola: Number(oc[0]), olo: Number(oc[1]), rest: ln.substring(p2 + 1), parsed: null }});
      }}
      ADDR_LIST.sort(function(a, b) {{ return b.nm.length - a.nm.length; }});
    }})();

    function getEntries(obj) {{
      if (obj.parsed) return obj.parsed;
      var es = [];
      if (obj.rest) {{
        var segs = obj.rest.split(";");
        for (var i = 0; i < segs.length; i++) {{
          var cp = segs[i].indexOf(":"); if (cp < 0) continue;
          var co = segs[i].substring(0, cp).split(","), la = Number(co[0]), lo = Number(co[1]);
          var toks = segs[i].substring(cp + 1).split(",");
          for (var j = 0; j < toks.length; j++) {{
            var tk = toks[j]; if (!tk) continue;
            var tl = tk.indexOf("~");
            if (tl > 0) es.push([0, Number(tk.substring(0, tl)), Number(tk.substring(tl + 1)), la, lo]);
            else if (/^[0-9]+$/.test(tk)) {{ var n = Number(tk); es.push([0, n, n, la, lo]); }}
            else es.push([1, tk, tk, la, lo]);
          }}
        }}
      }}
      obj.parsed = es; return es;
    }}
    function normQ(raw) {{
      return String(raw || "").trim().replace(/[０-９]/g, function(c) {{ return String.fromCharCode(c.charCodeAt(0) - 0xFEE0); }}).replace(/[ー−－―‐]/g, "-").replace(/　/g, " ");
    }}
    function stripQ(q) {{
      return q.replace(/和歌山県/g, "").replace(/紀の川市/g, "").replace(/岩出市/g, "")
        .replace(/〒?[0-9]{{3}}-?[0-9]{{4}}/g, "").replace(/[（(][^）)]*[）)]/g, "").replace(/\\s+/g, "").replace(/番地.*$/, "");
    }}
    function findBanchi(obj, numStr) {{
      var pref = "和歌山県" + obj.city + obj.nm;
      if (!numStr) return {{ city: obj.city, lat: 34.17 + obj.ola / 10000, lon: 135.27 + obj.olo / 10000, title: pref, exact: true, note: "オフライン収録（国交省 位置参照情報 19.0b・大字代表点）" }};
      var es = getEntries(obj);
      for (var i = 0; i < es.length; i++) if (es[i][0] === 1 && es[i][1] === numStr)
        return {{ city: obj.city, lat: 34.17 + es[i][3] / 10000, lon: 135.27 + es[i][4] / 10000, title: pref + numStr + "番地", exact: true, note: "オフライン収録（国交省 位置参照情報 24.0a・地番一致）" }};
      if (/^[0-9]+$/.test(numStr)) {{
        var n = Number(numStr), best = null;
        for (var j = 0; j < es.length; j++) {{
          var e = es[j]; if (e[0] !== 0) continue;
          if (e[1] <= n && n <= e[2]) return {{ city: obj.city, lat: 34.17 + e[3] / 10000, lon: 135.27 + e[4] / 10000, title: pref + n + "番地", exact: true, note: "オフライン収録（国交省 位置参照情報 24.0a・地番一致）" }};
          var d1 = Math.abs(n - e[1]), d2 = Math.abs(n - e[2]), d = d1 <= d2 ? d1 : d2, nearN = d1 <= d2 ? e[1] : e[2];
          if (!best || d < best.d) best = {{ d: d, la: e[3], lo: e[4], n: nearN }};
        }}
        if (best && best.d <= 250) return {{ city: obj.city, lat: 34.17 + best.la / 10000, lon: 135.27 + best.lo / 10000, title: pref + n + "番地（付近）", exact: false, note: "オフライン近傍地番（" + best.n + "番地・国交省 位置参照情報 24.0a）" }};
      }}
      return {{ city: obj.city, lat: 34.17 + obj.ola / 10000, lon: 135.27 + obj.olo / 10000, title: pref + "（代表点）", exact: false, note: "オフライン大字代表点（国交省 位置参照情報 19.0b）" }};
    }}
    function searchOfflineDB(raw) {{
      var q = normQ(raw), wantIwade = q.indexOf("岩出市") >= 0, wantKino = q.indexOf("紀の川市") >= 0;
      var s = stripQ(q); if (!s) return [];
      var m = s.match(/^([^0-9]+)([0-9]+)/), op = m ? m[1] : s, np = m ? m[2] : "";
      var out = [], seen = {{}}, lq = s.toLowerCase();
      // 1) 登録施設・活動拠点514件の住所・名称から一致
      for (var fi = 0; fi < FACS.length && out.length < 4; fi++) {{
        var f = FACS[fi], fa = stripQ(normQ(f.a));
        if (fa === s || (lq.length >= 2 && (fa.indexOf(lq) === 0 || (f.n || "").toLowerCase().indexOf(lq) >= 0))) {{
          if (!seen["F:" + f.a]) {{
            seen["F:" + f.a] = true;
            out.push({{ city: f.city, title: f.a + "（" + f.n + "）", lat: f.lat, lon: f.lon, exact: (fa === s), note: "登録施設・拠点住所から一致（オフライン）" }});
          }}
        }}
      }}
      // 1.5) 駅（11駅）・公共施設（116件）から一致
      if (lq.length >= 2) {{
        for (var ei = 0; ei < EXTRA_SEARCH.length && out.length < 6; ei++) {{
          var ex = EXTRA_SEARCH[ei];
          if (wantIwade && ex.city !== "岩出市") continue;
          if (wantKino && ex.city !== "紀の川市") continue;
          var en = (ex.t || "").toLowerCase();
          if (en === lq || en.indexOf(lq) >= 0) {{
            var ek = "E:" + ex.k + ":" + ex.t;
            if (!seen[ek]) {{
              seen[ek] = true;
              out.push({{ city: ex.city, title: ex.t + "（" + ex.k + "）", lat: ex.lat, lon: ex.lon, exact: (en === lq), note: ex.n }});
            }}
          }}
        }}
      }}
      // 1.7) 求人・ボランティア（16件）から一致
      if (lq.length >= 2 && !wantIwade) {{
        for (var rci = 0; rci < RECS.length && out.length < 7; rci++) {{
          var rc = RECS[rci];
          var rtxt = (rc.n + " " + rc.corp + " " + rc.title).toLowerCase();
          if (rtxt.indexOf(lq) >= 0) {{
            var rk = "R:" + rc.id;
            if (!seen[rk]) {{
              seen[rk] = true;
              out.push({{ city: "紀の川市", title: "【" + rc.k + "】" + rc.n + "（ID:" + rc.id + "）", lat: rc.lat, lon: rc.lon, exact: false, note: (rc.emp || rc.k) + "／更新: " + (rc.upd || rc.pub) }});
            }}
          }}
        }}
      }}
      // 1.8) オンデマンドバス停留所・看板（608件）からNO・名称一致
      var sbNum = q.replace(/^(オンデマンドバス|オンデマンド|バス停|バス|看板|no\\.?|＃|#)\\s*/i, "");
      if (!wantIwade && (/^[0-9]+$/.test(sbNum) || lq.length >= 2)) {{
        var isSbNo = /^[0-9]+$/.test(sbNum);
        for (var sbi = 0; sbi < SBS.length && out.length < 8; sbi++) {{
          var sb = SBS[sbi];
          var hitSb = isSbNo ? (sb.no === sbNum) : ((sb.n || "").toLowerCase().indexOf(lq) >= 0);
          if (hitSb) {{
            var sk = "S:" + sb.no;
            if (!seen[sk]) {{
              seen[sk] = true;
              out.push({{ city: "紀の川市", title: "オンデマンドバス No." + sb.no + " " + sb.n, lat: sb.lat, lon: sb.lon, exact: isSbNo, note: sb.ar + "／" + sb.k + (sb.m ? "／" + sb.m : "") }});
            }}
          }}
        }}
      }}
      // 1.85) 路線バス停（GTFS 277停留所）から名称一致
      if (lq.length >= 2) {{
        for (var gsi = 0; gsi < GTFS_STOPS.length && out.length < 8; gsi++) {{
          var gsItem = GTFS_STOPS[gsi];
          var gsn = (gsItem.n || "").toLowerCase();
          if (gsn === lq || gsn.indexOf(lq) >= 0) {{
            var gk = "GS:" + gsItem.id;
            if (!seen[gk]) {{
              seen[gk] = true;
              var grNames = (gsItem.sch || []).map(function(x) {{ return x.rn; }}).join("／");
              out.push({{ city: "紀の川市", title: gsItem.n + "（路線バス停）", lat: gsItem.lat, lon: gsItem.lon, exact: (gsn === lq), note: grNames || "紀の川市GTFSバス停" }});
            }}
          }}
        }}
      }}
      // 2) 紀の川市・岩出市 164大字・地番
      var exact = [], part = [];
      for (var i = 0; i < ADDR_LIST.length; i++) {{
        var o = ADDR_LIST[i];
        if (wantIwade && o.city !== "岩出市") continue;
        if (wantKino && o.city !== "紀の川市") continue;
        if (o.nm === op || (op.length > 0 && o.nm.slice(-op.length) === op)) exact.push(o);
        else if (o.nm.indexOf(op) >= 0) part.push(o);
      }}
      var list = (exact.length > 0 && np) ? exact : exact.concat(part);
      for (var j = 0; j < list.length && out.length < 8; j++) {{
        var o2 = list[j], key = o2.city + ":" + o2.nm;
        if (!seen[key]) {{ seen[key] = true; out.push(findBanchi(o2, np)); }}
      }}
      return out;
    }}
    function renderCandidates(list) {{
      if (!list || !list.length) {{
        addrResults.innerHTML = '<div class="addr-msg err">該当住所が見つかりませんでした（例: 打田1363 / 粉河756 / 根来1557）。</div>';
        addrResults.classList.add("show"); return;
      }}
      addrResults.innerHTML = "";
      list.slice(0, 7).forEach(function(item) {{
        var row = document.createElement("div"); row.className = "addr-opt";
        var isIw = (item.city === "岩出市") || item.title.indexOf("岩出市") >= 0;
        var tag = item.exact === false ? "付近" : (isIw ? "岩出市" : "紀の川市");
        row.innerHTML = '<span style="min-width:0;flex:1;">' + esc(item.title) + '</span><span class="tag' + (isIw && item.exact !== false ? ' iwade' : '') + '">' + tag + '</span>';
        row.onclick = function() {{ addrInput.value = item.title; setSearchPin(item.lat, item.lon, item.title, item.note || ""); }};
        addrResults.appendChild(row);
      }});
      addrResults.classList.add("show");
    }}
    function searchAddress(raw) {{
      var q = normQ(raw); if (!q) return;
      addrClear.classList.add("show");
      var cm = q.match(/^([0-9]+\\.[0-9]+)\\s*[,\\s]\\s*([0-9]+\\.[0-9]+)$/);
      if (cm) {{
        var la = Number(cm[1]), lo = Number(cm[2]);
        if (la >= 20 && la <= 46 && lo >= 122 && lo <= 154) {{ setSearchPin(la, lo, "指定座標 (" + la.toFixed(5) + ", " + lo.toFixed(5) + ")", "緯度・経度から配置"); return; }}
      }}
      var items = searchOfflineDB(q);
      if (items.length === 1) {{ setSearchPin(items[0].lat, items[0].lon, items[0].title, items[0].note); return; }}
      if (items.length > 1) {{
        if (items[0].exact) setSearchPin(items[0].lat, items[0].lon, items[0].title, items[0].note);
        else renderCandidates(items);
        return;
      }}
      renderCandidates([]);
    }}

    addrForm.addEventListener("submit", function(e) {{ e.preventDefault(); if (addrInput.blur) addrInput.blur(); searchAddress(addrInput.value); }});
    addrInput.addEventListener("input", function() {{
      var v = addrInput.value.trim();
      if (v) addrClear.classList.add("show"); else if (!searchPinState) addrClear.classList.remove("show");
      if (!v) {{ hideAddrResults(); return; }}
      var s = searchOfflineDB(v); if (s.length > 0) renderCandidates(s); else hideAddrResults();
    }});
    addrClear.onclick = clearSearchPin;

    function onViewportChange() {{ syncViewportMetrics(); updateScale(); updateScaleBar(); updateSheetOffset(); }}
    window.addEventListener("resize", onViewportChange);
    if (window.visualViewport) {{
      window.visualViewport.addEventListener("resize", onViewportChange);
    }}
    syncViewportMetrics();
    fitToBoth();
    requestAnimationFrame(function() {{ syncViewportMetrics(); fitToBoth(); }});
    applyFilters();
    applyExtraFilters();
    applyGtfsFilters();
  }} catch (err) {{ showErr(err && err.message ? err.message : String(err)); }}
}})();
</script>
</body>
</html>
'''

out_main = os.path.join(OUT_DIR, 'kinokawa_map.html')
with open(out_main, 'w', encoding='utf-8') as f:
    f.write(html)
print('Saved:', out_main, os.path.getsize(out_main), 'bytes')

out_pages = os.path.join(BASE_DIR, 'index.html')
with open(out_pages, 'w', encoding='utf-8') as f:
    f.write(html)
print('Saved:', out_pages, os.path.getsize(out_pages), 'bytes')

