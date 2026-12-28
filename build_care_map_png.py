import json
import os
import math
import warnings
from collections import defaultdict
import geopandas as gpd
from shapely.geometry import Point
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib import font_manager

warnings.filterwarnings('ignore')

BASE_DIR = '/home/antigravity/kinokawa_map'
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUT_DIR = os.path.join(BASE_DIR, 'output')
LAYER_DIR = os.path.join(OUT_DIR, 'layers')
os.makedirs(LAYER_DIR, exist_ok=True)

for fn in os.listdir(LAYER_DIR):
    if fn.endswith('.geojson'):
        os.remove(os.path.join(LAYER_DIR, fn))

TARGET_CRS = 'EPSG:6674'
FONT_CANDIDATES = ['Noto Sans CJK JP', 'IPAGothic', 'WenQuanYi Zen Hei']
available_fonts = {f.name for f in font_manager.fontManager.ttflist}
JP_FONT = next((f for f in FONT_CANDIDATES if f in available_fonts), None)
plt.rcParams['font.family'] = [JP_FONT, 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 全26属性定義
CAT_META = [
    ('デイサービス',                       '#e11d48', 'o', 5.6, 'デイサービス'),
    ('通所リハ（デイケア）',               '#f97316', 's', 5.4, '通所リハ(デイケア)'),
    ('特別養護老人ホーム',                 '#2563eb', 's', 6.4, '特養'),
    ('老健・介護医療院',                   '#1e3a8a', 'P', 6.8, '老健・介護医療院'),
    ('グループホーム',                     '#0f766e', 'p', 6.4, 'グループホーム'),
    ('ケアハウス',                         '#059669', 'D', 6.6, 'ケアハウス'),
    ('有料老人ホーム',                     '#7c3aed', 's', 5.8, '有料老人ホーム'),
    ('サービス付き高齢者向け住宅',         '#ea580c', 'D', 5.8, 'サ高住'),
    ('ショートステイ',                     '#0369a1', 'v', 5.8, 'ショートステイ'),
    ('通所型サービスC',                    '#0d9488', '^', 5.8, '通所型サービスC'),
    ('訪問型サービスC',                    '#14b8a6', 'v', 5.8, '訪問型サービスC'),
    ('通所型サービスA',                    '#c026d3', 'o', 5.0, '通所型サービスA'),
    ('訪問型サービスA',                    '#9333ea', 'o', 5.0, '訪問型サービスA'),
    ('居宅介護支援事業所',                 '#4338ca', 'P', 5.8, '居宅介護支援'),
    ('介護予防支援事業所',                 '#4f46e5', 'd', 5.8, '介護予防支援'),
    ('訪問介護',                           '#0284c7', 'o', 5.0, '訪問介護'),
    ('訪問リハビリテーション',             '#15803d', 'v', 6.4, '訪問リハ'),
    ('福祉用具貸与・販売',                 '#854d0e', 'H', 5.8, '福祉用具'),
    ('その他介護サービス',                 '#65a30d', '^', 5.4, 'その他介護'),
    ('訪問看護事業所',                     '#0891b2', 'D', 5.4, '訪問看護'),
    ('病院',                               '#dc2626', 'P', 8.6, '病院'),
    ('クリニック',                         '#f59e0b', 'o', 4.3, 'クリニック'),
    ('てくてく体操活動拠点',               '#16a34a', 'h', 5.6, 'てくてく体操'),
    ('わかやまシニアエクササイズ活動拠点', '#db2777', '*', 7.6, 'シニアエクササイズ'),
    ('サロン活動拠点（R7.9更新）',         '#b45309', 'p', 5.6, 'サロン活動拠点'),
    ('廃止場所',                           '#64748b', 'x', 5.0, '廃止場所'),
]

admin = gpd.read_file(os.path.join(OUT_DIR, 'admin_municipalities.geojson')).to_crs(TARGET_CRS)
towns = gpd.read_file(os.path.join(OUT_DIR, 'kinokawa_former_towns.geojson')).to_crs(TARGET_CRS)
rivers = gpd.read_file(os.path.join(OUT_DIR, 'rivers.geojson')).to_crs(TARGET_CRS)
roads = gpd.read_file(os.path.join(OUT_DIR, 'roads.geojson')).to_crs(TARGET_CRS)
minor_roads = gpd.read_file(os.path.join(OUT_DIR, 'minor_roads.geojson')).to_crs(TARGET_CRS) if os.path.exists(os.path.join(OUT_DIR, 'minor_roads.geojson')) else None
rail_gdf = gpd.read_file(os.path.join(OUT_DIR, 'rail.geojson')).to_crs(TARGET_CRS) if os.path.exists(os.path.join(OUT_DIR, 'rail.geojson')) else None
pub_gdf = gpd.read_file(os.path.join(OUT_DIR, 'public_facilities.geojson')).to_crs(TARGET_CRS) if os.path.exists(os.path.join(OUT_DIR, 'public_facilities.geojson')) else None
extra_svg_meta = json.load(open(os.path.join(OUT_DIR, 'base_extra_svg.json'), encoding='utf-8')) if os.path.exists(os.path.join(OUT_DIR, 'base_extra_svg.json')) else None

with open(os.path.join(DATA_DIR, 'facilities_514.json'), 'r', encoding='utf-8') as f:
    fac_recs = json.load(f)
rec_recs = json.load(open(os.path.join(DATA_DIR, 'recruit_geocoded.json'), encoding='utf-8')) if os.path.exists(os.path.join(DATA_DIR, 'recruit_geocoded.json')) else []
sb_recs = json.load(open(os.path.join(DATA_DIR, 'signboards_wgs84.json'), encoding='utf-8')) if os.path.exists(os.path.join(DATA_DIR, 'signboards_wgs84.json')) else []

fac_gdf = gpd.GeoDataFrame(
    fac_recs,
    geometry=[Point(r['lon'], r['lat']) for r in fac_recs],
    crs='EPSG:4326'
).to_crs(TARGET_CRS)

# 統合 & 26属性別GeoJSON出力
fac_gdf.to_crs('EPSG:4326').to_file(os.path.join(OUT_DIR, 'kinokawa_facilities.geojson'), driver='GeoJSON')
for i, (cat, *_rest) in enumerate(CAT_META, 1):
    sub = fac_gdf[fac_gdf['category'] == cat].to_crs('EPSG:4326')
    sub.to_file(os.path.join(LAYER_DIR, f'{i:02d}_{cat}.geojson'), driver='GeoJSON')

# 同一座標の重なり分散
by_coord = defaultdict(list)
for idx, r in fac_gdf.iterrows():
    by_coord[(round(r['lat'], 5), round(r['lon'], 5))].append(idx)

disp_x = fac_gdf.geometry.x.copy()
disp_y = fac_gdf.geometry.y.copy()
for k, idxs in by_coord.items():
    n = len(idxs)
    if n > 1:
        rad = 135.0 if n <= 4 else (195.0 if n <= 8 else 260.0)
        for j, idx in enumerate(idxs):
            ang = 2 * math.pi * j / n - math.pi / 2
            disp_x.loc[idx] += rad * math.cos(ang)
            disp_y.loc[idx] += rad * math.sin(ang)
fac_gdf['dx'] = disp_x
fac_gdf['dy'] = disp_y

# 表示範囲（紀の川市 + 岩出市）
kino = admin[admin['N03_007'] == '30208']
iwade = admin[admin['N03_007'] == '30209']
both = admin[admin['N03_007'].isin(['30208', '30209'])]
neighbors = admin[~admin['N03_007'].isin(['30208', '30209'])]
minx, miny, maxx, maxy = both.total_bounds
pad_x = (maxx - minx) * 0.14
pad_y = (maxy - miny) * 0.15
view_minx, view_maxx = minx - pad_x, maxx + pad_x * 1.15
view_miny, view_maxy = miny - pad_y * 0.9, maxy + pad_y * 0.95

TOWN_COLORS = {'30321':'#E2EFE0','30322':'#F6F0DC','30323':'#F4E3D7','30324':'#EBE5F3','30325':'#DEECEE'}

fig, ax = plt.subplots(figsize=(15.2, 11.6), dpi=250)
fig.patch.set_facecolor('#FFFFFF')
ax.set_facecolor('#EAF1F5')

neighbors.plot(ax=ax, color='#ECEEEB', edgecolor='#BCC3C7', linewidth=0.7, zorder=1)
iwade.plot(ax=ax, color='#E4ECF4', edgecolor='#4A6078', linewidth=1.35, zorder=2)
for code, col in TOWN_COLORS.items():
    towns[towns['N03_007'] == code].plot(ax=ax, color=col, edgecolor='none', zorder=2)
towns.boundary.plot(ax=ax, color='#5B6B7A', linewidth=0.9, linestyle=(0, (4, 2.5)), zorder=3)

def plot_riv(sub, col, lw, a=0.75, z=3.7):
    if len(sub):
        sub.plot(ax=ax, color=col, linewidth=lw, alpha=a, capstyle='round', joinstyle='round', zorder=z)

plot_riv(rivers[(~rivers['in_kino']) & (rivers['W05_003'] == '1')], '#5A9EC9', 1.7, 0.5, 3.6)
plot_riv(rivers[(~rivers['in_kino']) & (rivers['W05_003'].isin(['2','4']))], '#7EB4D9', 0.6, 0.35, 3.4)
plot_riv(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '0')], '#7BB4DB', 0.45, 0.5, 3.5)
plot_riv(rivers[(rivers['in_kino']) & (rivers['W05_003'].isin(['2','4']))], '#3D8AC2', 0.95, 0.68, 3.7)
plot_riv(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '1')], '#A8D4F0', 4.4, 0.42, 3.8)
plot_riv(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '1')], '#1F6FA8', 2.3, 0.82, 3.9)

# 生活道路・小道（国土地理院 最適化ベクトルタイル）
if minor_roads is not None:
    ml = minor_roads[minor_roads['cls'] == 'local']
    mm = minor_roads[minor_roads['cls'] == 'mid']
    if len(ml):
        ml.plot(ax=ax, color='#94A3B8', linewidth=0.28, alpha=0.45, zorder=4.05)
    if len(mm):
        mm.plot(ax=ax, color='#64748B', linewidth=0.52, alpha=0.55, zorder=4.15)

def plot_rd(sub, col, lw, cw=None, ls='-', a=0.68, z=4.5):
    if len(sub) == 0:
        return
    if cw:
        sub.plot(ax=ax, color='#FFFFFF', linewidth=cw, alpha=0.55 * a, capstyle='round', joinstyle='round', zorder=z - 0.05)
    sub.plot(ax=ax, color=col, linewidth=lw, linestyle=ls, alpha=a, capstyle='round', joinstyle='round', zorder=z)

plot_rd(roads[roads['road_cat'] == 'pref_major_supp'], '#C9962B', 0.8, 1.3, (0, (3, 1.5)), 0.6, 4.3)
plot_rd(roads[roads['road_cat'] == 'national_supp'], '#C84E37', 1.2, 1.9, (0, (4, 1.5)), 0.65, 4.4)
plot_rd(roads[roads['road_cat'].isin(['municipal','pref_general'])], '#7F8C96', 0.85, 1.3, '-', 0.6, 4.5)
plot_rd(roads[roads['road_cat'] == 'pref_major'], '#D4941A', 1.35, 2.1, '-', 0.7, 4.7)
plot_rd(roads[roads['road_cat'] == 'national'], '#CF4A32', 1.9, 2.8, '-', 0.74, 4.8)
plot_rd(roads[roads['road_cat'] == 'highway'], '#1E7A50', 2.4, 3.6, '-', 0.78, 5.0)

# 鉄道（N02-24）
if rail_gdf is not None and len(rail_gdf):
    rail_gdf.plot(ax=ax, color='#475569', linewidth=1.6, alpha=0.82, zorder=5.15)
    rail_gdf.plot(ax=ax, color='#FFFFFF', linewidth=0.8, linestyle=(0, (3, 3)), alpha=0.95, zorder=5.2)

kino.boundary.plot(ax=ax, color='#FFFFFF', linewidth=2.9, alpha=0.55, zorder=5.4)
kino.boundary.plot(ax=ax, color='#22313F', linewidth=1.75, zorder=5.5)

# 駅・市役所/支所（控えめ表示）
if extra_svg_meta and extra_svg_meta.get('stations'):
    sta_pts = gpd.GeoDataFrame(
        extra_svg_meta['stations'],
        geometry=[Point(s['lon'], s['lat']) for s in extra_svg_meta['stations']],
        crs='EPSG:4326'
    ).to_crs(TARGET_CRS)
    ax.scatter(sta_pts.geometry.x, sta_pts.geometry.y, s=26, marker='s', facecolor='#FFFFFF', edgecolor='#334155', linewidth=1.2, zorder=5.8)

if pub_gdf is not None and len(pub_gdf):
    halls = pub_gdf[pub_gdf['cat'] == '市役所・支所']
    if len(halls):
        ax.scatter(halls.geometry.x, halls.geometry.y, s=34, marker='^', facecolor='#334155', edgecolor='#FFFFFF', linewidth=0.8, zorder=5.9)

def halo_text(x, y, txt, fs=9, col='#22313F', wt='normal', hc='#FFFFFF', hw=2.8, z=6.2):
    t = ax.text(x, y, txt, fontsize=fs, color=col, fontweight=wt, ha='center', va='center', zorder=z)
    t.set_path_effects([pe.withStroke(linewidth=hw, foreground=hc, alpha=0.92)])

town_offsets = {'30321':(-1000,3400),'30322':(-200,5600),'30323':(250,2700),'30324':(-250,-1000),'30325':(-1200,-1750)}
for _, r in towns.iterrows():
    cx, cy = r.geometry.representative_point().x, r.geometry.representative_point().y
    dx, dy = town_offsets.get(r['N03_007'], (0, 0))
    cnt = int((fac_gdf['town'] == r['label']).sum())
    halo_text(cx + dx, cy + dy, r['label'], fs=10.6, col='#243447', wt='bold', hw=3.5, z=6.5)
    halo_text(cx + dx, cy + dy - 750, f'{cnt}件', fs=7.8, col='#334155', wt='bold', hw=2.7, z=6.4)

irp = iwade.geometry.representative_point().iloc[0]
icnt = int((fac_gdf['town'] == '岩出市').sum())
kino_cnt = len(fac_gdf) - icnt
halo_text(irp.x - 100, irp.y + 3000, '岩出市', fs=11.2, col='#1E3A5F', wt='bold', hw=3.5, z=6.5)
halo_text(irp.x - 100, irp.y + 2200, f'{icnt}件', fs=8.0, col='#334155', wt='bold', hw=2.7, z=6.4)

kminx, kminy, kmaxx, kmaxy = kino.total_bounds
for lbl, lx, ly in [
    ('和歌山市', minx - 200, kminy + 7400),
    ('海南市', kminx - 2600, kminy + 1100),
    ('紀美野町', (kminx + kmaxx) * 0.50, kminy - 1700),
    ('かつらぎ町', kmaxx + 2300, kminy + (kmaxy - kminy) * 0.40),
    ('泉佐野市', kminx + 3600, kmaxy + 1850),
    ('貝塚市', (kminx + kmaxx) * 0.52, kmaxy + 1850),
    ('岸和田市', kmaxx - 1600, kmaxy + 1850),
]:
    if view_minx + 400 < lx < view_maxx - 400 and view_miny + 400 < ly < view_maxy - 400:
        halo_text(lx, ly, lbl, fs=9.0, col='#5F6A73', hc='#ECEEEB', hw=2.5, z=6.0)

draw_order = [
    '廃止場所', 'クリニック', 'てくてく体操活動拠点', 'サロン活動拠点（R7.9更新）',
    '訪問介護', '福祉用具貸与・販売', 'その他介護サービス', '訪問型サービスA', '通所型サービスA',
    '訪問型サービスC', '通所型サービスC',
    '介護予防支援事業所', '居宅介護支援事業所', 'ショートステイ', '訪問看護事業所',
    '通所リハ（デイケア）', 'デイサービス', '訪問リハビリテーション',
    'わかやまシニアエクササイズ活動拠点', 'グループホーム', '有料老人ホーム',
    'サービス付き高齢者向け住宅', 'ケアハウス', '老健・介護医療院', '特別養護老人ホーム', '病院'
]
meta_by_cat = {c[0]: c for c in CAT_META}
for cat in draw_order:
    _, col, mk, sz, _ = meta_by_cat[cat]
    sub = fac_gdf[fac_gdf['category'] == cat]
    if len(sub) == 0:
        continue
    if mk == 'x':
        ax.scatter(sub['dx'], sub['dy'], s=(sz ** 2) * 1.15, marker=mk, color=col, linewidth=1.35, alpha=0.65, zorder=6.9)
    elif cat == '訪問型サービスA':
        ax.scatter(sub['dx'], sub['dy'], s=(sz ** 2) * 1.25, marker=mk, facecolor='#FFFFFF', edgecolor=col,
                   linewidth=1.55, alpha=0.95, zorder=7.2)
    else:
        ax.scatter(sub['dx'], sub['dy'], s=(sz ** 2) * 1.2, marker=mk, facecolor=col, edgecolor='#FFFFFF',
                   linewidth=0.85 if cat != 'クリニック' else 0.65, alpha=0.92 if cat != 'クリニック' else 0.85,
                   zorder=7.2 + (0.6 if cat == '病院' else 0.0))

# オンデマンドバス停留所・看板位置（608件・旧日本測地系→WGS84変換済）: 極小・繊細表示
sb_leg = []
if sb_recs:
    sb_gdf = gpd.GeoDataFrame(sb_recs, geometry=[Point(r['lon'], r['lat']) for r in sb_recs], crs='EPSG:4326').to_crs(TARGET_CRS)
    for grp, col, mk, sz in [('パネル', '#ca8a04', 's', 12), ('路面サイン', '#0f766e', 'D', 13), ('ポール・シート直', '#be123c', 'o', 12)]:
        sub = sb_gdf[sb_gdf['group'] == grp]
        if len(sub):
            ax.scatter(sub.geometry.x, sub.geometry.y, s=sz, marker=mk, facecolor=col, edgecolor='#FFFFFF', linewidth=0.35, alpha=0.82, zorder=6.1)
            sb_leg.append(Line2D([0], [0], marker=mk, color='none', markerfacecolor=col, markeredgecolor='#FFFFFF', markeredgewidth=0.4, markersize=5.0, label=f'バス:{grp}（{len(sub)}）'))

# 求人・ボランティア（16件）: 施設ピンの少し上側に強調バッジ
rec_leg = []
if rec_recs:
    rec_gdf = gpd.GeoDataFrame(rec_recs, geometry=[Point(r['lon'], r['lat']) for r in rec_recs], crs='EPSG:4326').to_crs(TARGET_CRS)
    for kind, fc, ec, lbl in [('パート・雇用', '#facc15', '#78350f', '求人:パート等'), ('ボランティア', '#0284c7', '#FFFFFF', '求人:ボランティア')]:
        sub = rec_gdf[rec_gdf['kind'] == kind]
        if len(sub):
            ax.scatter(sub.geometry.x, sub.geometry.y + 180, s=62, marker='o', facecolor=fc, edgecolor=ec, linewidth=1.3, alpha=0.96, zorder=8.6)
            rec_leg.append(Line2D([0], [0], marker='o', color='none', markerfacecolor=fc, markeredgecolor=ec, markeredgewidth=1.2, markersize=6.8, label=f'{lbl}（{len(sub)}）'))

legend_handles = []
for cat, col, mk, sz, short_lbl in CAT_META:
    n = int((fac_gdf['category'] == cat).sum())
    if mk == 'x':
        legend_handles.append(Line2D([0], [0], marker=mk, color='none', markeredgecolor=col, markeredgewidth=1.4, markersize=6.4, label=f'{short_lbl}（{n}）'))
    elif cat == '訪問型サービスA':
        legend_handles.append(Line2D([0], [0], marker=mk, color='none', markerfacecolor='#FFFFFF', markeredgecolor=col, markeredgewidth=1.4, markersize=6.4, label=f'{short_lbl}（{n}）'))
    else:
        legend_handles.append(Line2D([0], [0], marker=mk, color='none', markerfacecolor=col, markeredgecolor='#FFFFFF', markeredgewidth=0.65, markersize=6.8, label=f'{short_lbl}（{n}）'))
legend_handles.extend(rec_leg)
legend_handles.extend(sb_leg)

leg = ax.legend(
    handles=legend_handles, loc='lower right', bbox_to_anchor=(0.986, 0.018),
    fontsize=6.0, frameon=True, facecolor='#FFFFFF', edgecolor='#CBD5E0',
    framealpha=0.96, title=f'施設・活動拠点({len(fac_gdf)})＋求人({len(rec_recs)})＋オンデマンドバス({len(sb_recs)})',
    title_fontsize=7.1, labelspacing=0.30, borderpad=0.5, handletextpad=0.38, ncol=3, columnspacing=0.6
)
leg.get_title().set_fontweight('bold')
leg.set_zorder(10)

sb_x0 = view_minx + (view_maxx - view_minx) * 0.022
sb_y0 = view_miny + (view_maxy - view_miny) * 0.025
sb_len = 5000.0
sb_h = (view_maxy - view_miny) * 0.011
ax.add_patch(Rectangle((sb_x0 - 420, sb_y0 - 350), sb_len + 1300, sb_h + 1200,
                       facecolor='#FFFFFF', edgecolor='#CBD5E0', linewidth=0.8, alpha=0.94, zorder=9.2))
for i in range(5):
    ax.add_patch(Rectangle((sb_x0 + i * 1000, sb_y0), 1000, sb_h,
                           facecolor='#1A202C' if i % 2 == 0 else '#FFFFFF', edgecolor='#1A202C', linewidth=0.8, zorder=9.5))
for km in [0, 1, 2, 3, 4, 5]:
    ax.text(sb_x0 + km * 1000, sb_y0 + sb_h + 120, f'{km} km' if km == 5 else f'{km}',
            fontsize=7.4, color='#1A202C', ha='center', va='bottom', zorder=9.6)

nx, ny = 0.96, 0.90
ax.annotate('', xy=(nx, ny + 0.058), xytext=(nx, ny - 0.008),
            xycoords='axes fraction', textcoords='axes fraction',
            arrowprops=dict(arrowstyle='-|>,head_width=0.42,head_length=0.65', color='#1A202C', lw=1.8), zorder=10)
ax.text(nx, ny + 0.064, 'N', transform=ax.transAxes, fontsize=11, fontweight='bold', color='#1A202C', ha='center', va='bottom', zorder=10)

ax.set_xlim(view_minx, view_maxx)
ax.set_ylim(view_miny, view_maxy)
ax.set_aspect('equal')
ax.set_xticks([]); ax.set_yticks([]); ax.set_xlabel(''); ax.set_ylabel('')
for sp in ax.spines.values():
    sp.set_edgecolor('#4A5568'); sp.set_linewidth(1.1)

fig.text(0.015, 0.968, '紀の川市・岩出市 介護・医療・活動拠点・求人・オンデマンドバスマップ', fontsize=17.4, fontweight='bold', color='#1A202C', va='top')
fig.text(0.016, 0.928, f'施設・活動拠点 {len(fac_gdf)}件（26属性）＋求人 {len(rec_recs)}件＋オンデマンドバス {len(sb_recs)}件（旧測地系変換済）｜ 生活道路・鉄道・駅・市役所入り',
         fontsize=8.8, color='#4A5568', va='top')
fig.text(0.985, 0.930, '投影法：平面直角座標系 第VI系（EPSG:6674）', fontsize=8.1, color='#718096', va='top', ha='right')
fig.text(0.015, 0.011,
         '出典：介護施設・活動拠点・パンフ(R8.7)・居宅一覧(R8.1)・求人CSV・オンデマンドバス(EPSG:4301→WGS84)／基図：国交省(N03・N06・N10・N01・W05・N02・P34)・地理院 最適化ベクトルタイル。',
         fontsize=6.3, color='#4A5568', va='bottom')

plt.subplots_adjust(left=0.015, right=0.985, top=0.902, bottom=0.036)
png_out = os.path.join(OUT_DIR, 'kinokawa_care_map.png')
fig.savefig(png_out, dpi=250)
plt.close(fig)
print('Saved:', png_out, os.path.getsize(png_out))
print(f'Saved {len(CAT_META)} layer GeoJSON files in:', LAYER_DIR)
