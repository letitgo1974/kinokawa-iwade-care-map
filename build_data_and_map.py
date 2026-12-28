import os
import json
import warnings
import numpy as np
import geopandas as gpd
import pandas as pd
from shapely.geometry import box, Point, LineString, MultiLineString
from shapely.ops import unary_union, linemerge
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, FancyArrowPatch, Rectangle
from matplotlib import font_manager

warnings.filterwarnings('ignore')

BASE_DIR = '/home/antigravity/kinokawa_map'
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUT_DIR = os.path.join(BASE_DIR, 'output')
os.makedirs(OUT_DIR, exist_ok=True)

# 平面直角座標系 第VI系 (和歌山・大阪)
TARGET_CRS = 'EPSG:6674'

# 日本語フォント設定
FONT_CANDIDATES = ['Noto Sans CJK JP', 'IPAGothic', 'WenQuanYi Zen Hei']
available_fonts = {f.name for f in font_manager.fontManager.ttflist}
JP_FONT = next((f for f in FONT_CANDIDATES if f in available_fonts), None)
if JP_FONT is None:
    font_path = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(font_path):
        font_manager.fontManager.addfont(font_path)
        JP_FONT = font_manager.FontProperties(fname=font_path).get_name()
print('Using font:', JP_FONT)

plt.rcParams['font.family'] = [JP_FONT, 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# ==============================================================================
# 1. データ読み込み・前処理
# ==============================================================================
n03_30 = gpd.read_file(os.path.join(DATA_DIR, 'N03-20260101_30_GML/N03-20260101_30.shp'))
n03_27 = gpd.read_file(os.path.join(DATA_DIR, 'N03-20260101_27_GML/N03-20260101_27.shp'))

# 市区町村単位に統合
n03_30_d = n03_30.dissolve(by='N03_007', as_index=False)[['N03_007', 'N03_001', 'N03_004', 'geometry']]
n03_27_d = n03_27.dissolve(by='N03_007', as_index=False)[['N03_007', 'N03_001', 'N03_004', 'geometry']]
# 所属未定地除外
n03_30_d = n03_30_d[n03_30_d['N03_007'] != '30000']
admin_all = pd.concat([n03_30_d, n03_27_d], ignore_index=True).to_crs(TARGET_CRS)

kino = admin_all[admin_all['N03_007'] == '30208'].copy()
kino_geom = kino.geometry.union_all()

# 表示範囲 (EPSG:6674, m)
minx, miny, maxx, maxy = kino.total_bounds
pad_x = (maxx - minx) * 0.24
pad_y = (maxy - miny) * 0.18
view_minx, view_maxx = minx - pad_x, maxx + pad_x * 1.1
view_miny, view_maxy = miny - pad_y * 0.95, maxy + pad_y * 0.95
view_box = box(view_minx, view_miny, view_maxx, view_maxy)

admin_view = gpd.clip(admin_all, view_box)
neighbors = admin_view[admin_view['N03_007'] != '30208'].copy()

# 県境線（和歌山県 vs 大阪府）
wakayama_union = n03_30_d.to_crs(TARGET_CRS).geometry.union_all()
osaka_union = n03_27_d.to_crs(TARGET_CRS).geometry.union_all()
pref_border = gpd.clip(gpd.GeoSeries([wakayama_union.boundary.intersection(osaka_union.buffer(5))], crs=TARGET_CRS), view_box)

# 旧5町 (N03-2000: 打田町・粉河町・那賀町・桃山町・貴志川町)
n03_00 = gpd.read_file(
    os.path.join(DATA_DIR, 'N03-001001_30_GML/N03-001001_30-g_AdministrativeBoundary.shp'),
    encoding='cp932'
).set_crs('EPSG:4612').to_crs(TARGET_CRS)
town_codes = ['30321', '30322', '30323', '30324', '30325']
towns = n03_00[n03_00['N03_007'].isin(town_codes)].dissolve(by='N03_007', as_index=False)[['N03_007', 'N03_004', 'geometry']]
towns['geometry'] = towns.geometry.intersection(kino_geom)
towns['area_km2'] = (towns.geometry.area / 1e6).round(1)
towns['label'] = towns['N03_004'].map({
    '打田町': '旧打田町',
    '粉河町': '旧粉河町',
    '那賀町': '旧那賀町',
    '桃山町': '旧桃山町',
    '貴志川町': '旧貴志川町',
})

# 河川 (W05-09)
w05 = gpd.read_file(
    os.path.join(DATA_DIR, 'W05-09_30_GML/W05-09_30-g_Stream.shp'),
    encoding='cp932'
).set_crs('EPSG:4612').to_crs(TARGET_CRS)
rivers = gpd.clip(w05, view_box).copy()
rivers['in_kino'] = rivers.intersects(kino_geom)
rivers['W05_004'] = rivers['W05_004'].fillna('名称不明')

# 高速道路・自動車専用道路 (N06-24)
n06_line = gpd.read_file(
    os.path.join(DATA_DIR, 'N06-24_GML/UTF-8/N06-24_HighwaySection.shp'),
    encoding='utf-8'
).to_crs(TARGET_CRS)
highways = gpd.clip(n06_line, view_box).copy()
highways['name'] = highways['N06_007'].replace({
    '紀北東道路': '京奈和自動車道（紀北東道路）',
    '紀北西道路': '京奈和自動車道（紀北西道路）',
    '近畿自動車道紀勢線': '阪和自動車道',
})
highways['road_cat'] = 'highway'
highways['source'] = 'N06-24'

# 高速道路IC/JCT (N06-24 Joint)
n06_jnt = gpd.read_file(
    os.path.join(DATA_DIR, 'N06-24_GML/UTF-8/N06-24_Joint.shp'),
    encoding='utf-8'
).to_crs(TARGET_CRS)
joints = n06_jnt[n06_jnt.intersects(view_box.buffer(-500))].copy()
joints['in_kino'] = joints.intersects(kino_geom)
joints['label'] = joints['N06_018'].apply(lambda s: s if ('JCT' in str(s) or 'IC' in str(s)) else f'{s}IC')

# 緊急輸送道路 (N10-24)
n10 = gpd.read_file(
    os.path.join(DATA_DIR, 'N10-24_30_GML/N10-24_30_GML/N10-24_30.shp')
).to_crs(TARGET_CRS)
n10_v = gpd.clip(n10, view_box).copy()
# 高規格道路はN06-24で最新形状を描画するため重複を除去
n10_v = n10_v[~n10_v['N10_004'].isin(['京奈和自動車道', '阪和自動車道'])].copy()

def classify_n10(code):
    if code == 3:
        return 'national'
    elif code == 4:
        return 'pref_major'
    elif code == 6:
        return 'pref_general'
    else:
        return 'municipal'

n10_v['road_cat'] = n10_v['N10_003'].apply(classify_n10)
n10_v['name'] = n10_v['N10_004'].fillna('指定路線').replace('-', '指定路線')
n10_v['source'] = 'N10-24'

# 道路補完 (N01-07L: 1995年基準の国道・主要地方道のうちN10/N06未収録区間)
n01 = gpd.read_file(
    os.path.join(DATA_DIR, 'N01-07L-30-01.0a_GML/N01-07L-2K-30_Road.shp'),
    encoding='cp932'
).set_crs('EPSG:4612').to_crs(TARGET_CRS)
n01['N01_001'] = n01['N01_001'].astype(str).str.strip()
# 誤属性(東関東自動車道)と高速(type 1)を除外し、国道('2')・主要地方道('3')のみ対象
n01_v = gpd.clip(n01[n01['N01_001'].isin(['2', '3'])], view_box).copy()
existing_buf = unary_union(list(n10_v.geometry.buffer(160)) + list(highways.geometry.buffer(180)))
n01_supp_rows = []
for _, r in n01_v.iterrows():
    diff = r.geometry.difference(existing_buf)
    if diff.is_empty or diff.length < 150:
        continue
    cat = 'national_supp' if r['N01_001'] == '2' else 'pref_major_supp'
    nm = str(r['N01_002']) if pd.notna(r['N01_002']) else '補完路線'
    nm = nm.replace('０','0').replace('１','1').replace('２','2').replace('３','3').replace('４','4').replace('５','5').replace('６','6').replace('７','7').replace('８','8').replace('９','9')
    if nm.endswith('線') and nm.startswith('国道'):
        nm = nm[:-1]
    elif nm and not nm.startswith('国道') and not nm.startswith('県道'):
        nm = '県道' + nm
    n01_supp_rows.append({'road_cat': cat, 'name': nm, 'source': 'N01-07L', 'geometry': diff})
roads_supp = gpd.GeoDataFrame(n01_supp_rows, crs=TARGET_CRS) if n01_supp_rows else gpd.GeoDataFrame(columns=['road_cat','name','source','geometry'], crs=TARGET_CRS)

# 道路を統合 (GeoJSON書き出し用)
roads_export = pd.concat([
    roads_supp[['road_cat', 'name', 'source', 'geometry']],
    n10_v[['road_cat', 'name', 'source', 'geometry']],
    highways[['road_cat', 'name', 'source', 'geometry']],
], ignore_index=True)

# 紀の川市内の道路集計
roads_kino_clip = gpd.clip(roads_export, kino_geom)
print('--- Roads inside Kinokawa (km) ---')
print((roads_kino_clip.groupby('road_cat')['geometry'].apply(lambda s: s.length.sum() / 1000)).round(2))
print('--- Rivers inside Kinokawa (km) ---')
rivers_kino_clip = gpd.clip(rivers, kino_geom)
print((rivers_kino_clip.groupby('W05_003')['geometry'].apply(lambda s: s.length.sum() / 1000)).round(2))

# ==============================================================================
# 2. GeoJSON 保存 (EPSG:4326)
# ==============================================================================
def save_geojson(gdf, filename):
    g = gdf.to_crs('EPSG:4326').copy()
    g.to_file(os.path.join(OUT_DIR, filename), driver='GeoJSON')

save_geojson(admin_view, 'admin_municipalities.geojson')
save_geojson(towns, 'kinokawa_former_towns.geojson')
save_geojson(rivers[['W05_003', 'W05_004', 'in_kino', 'geometry']], 'rivers.geojson')
save_geojson(roads_export, 'roads.geojson')
save_geojson(joints[['label', 'N06_012', 'in_kino', 'geometry']], 'highway_ic.geojson')

# ==============================================================================
# 3. 静止地図描画 (PNG & SVG)
# ==============================================================================
TOWN_COLORS = {
    '30321': '#E2EFE0',  # 旧打田町: セージグリーン
    '30322': '#F6F0DC',  # 旧粉河町: クリームイエロー
    '30323': '#F4E3D7',  # 旧那賀町: ソフトアプリコット
    '30324': '#EBE5F3',  # 旧桃山町: ソフトラベンダー
    '30325': '#DEECEE',  # 旧貴志川町: ミントブルー
}

fig, ax = plt.subplots(figsize=(14, 11.2), dpi=250)
fig.patch.set_facecolor('#FFFFFF')
ax.set_facecolor('#EAF1F5')

# 周辺自治体
neighbors.plot(ax=ax, color='#ECEEEB', edgecolor='#BCC3C7', linewidth=0.8, zorder=1)

# 紀の川市・旧5町
for code, col in TOWN_COLORS.items():
    sub = towns[towns['N03_007'] == code]
    sub.plot(ax=ax, color=col, edgecolor='none', zorder=2)

# 旧5町境界線（破線）
towns.boundary.plot(ax=ax, color='#5B6B7A', linewidth=1.0, linestyle=(0, (4, 2.5)), zorder=3)

# 県境（和歌山・大阪）
if len(pref_border) > 0 and not pref_border.is_empty.all():
    pref_border.plot(ax=ax, color='#8B5E6B', linewidth=1.3, linestyle=(0, (6, 2, 1.5, 2)), alpha=0.8, zorder=3.2)

# 河川 (市外は薄く、市内はくっきり)
def plot_rivers(sub, color, lw, alpha=1.0, halo=False, z=4):
    if len(sub) == 0:
        return
    if halo:
        sub.plot(ax=ax, color='#B8DCF2', linewidth=lw * 1.9, alpha=0.55 * alpha, capstyle='round', joinstyle='round', zorder=z - 0.1)
    sub.plot(ax=ax, color=color, linewidth=lw, alpha=alpha, capstyle='round', joinstyle='round', zorder=z)

# 市外の河川
plot_rivers(rivers[(~rivers['in_kino']) & (rivers['W05_003'] == '0')], '#9AC4DF', 0.45, alpha=0.45, z=3.5)
plot_rivers(rivers[(~rivers['in_kino']) & (rivers['W05_003'].isin(['2', '4']))], '#7EB4D9', 0.7, alpha=0.5, z=3.6)
plot_rivers(rivers[(~rivers['in_kino']) & (rivers['W05_003'] == '1')], '#5A9EC9', 1.8, alpha=0.55, halo=True, z=3.7)

# 市内の河川
plot_rivers(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '0')], '#7BB4DB', 0.65, alpha=0.85, z=4.0)
plot_rivers(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '4')], '#5EA1CE', 0.85, alpha=0.9, z=4.1)
plot_rivers(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '2')], '#3D8AC2', 1.25, alpha=0.95, z=4.2)
plot_rivers(rivers[(rivers['in_kino']) & (rivers['W05_003'] == '1')], '#1F6FA8', 3.0, alpha=1.0, halo=True, z=4.3)

# 道路の描画（下から順にレイヤー）
def plot_road(sub, color, lw, casing_w=None, casing_color='#FFFFFF', ls='-', alpha=1.0, z=5):
    if len(sub) == 0:
        return
    if casing_w:
        sub.plot(ax=ax, color=casing_color, linewidth=casing_w, alpha=0.88 * alpha, capstyle='round', joinstyle='round', zorder=z - 0.05)
    sub.plot(ax=ax, color=color, linewidth=lw, linestyle=ls, alpha=alpha, capstyle='round', joinstyle='round', zorder=z)

# H7補完道路（主要地方道・国道）
plot_road(roads_supp[roads_supp['road_cat'] == 'pref_major_supp'], '#C9962B', 1.0, casing_w=1.8, ls=(0, (3, 1.5)), alpha=0.88, z=5.0)
plot_road(roads_supp[roads_supp['road_cat'] == 'national_supp'], '#C84E37', 1.5, casing_w=2.6, ls=(0, (4, 1.5)), alpha=0.9, z=5.2)

# N10-24 市町村道・一般県道・主要地方道・一般国道
plot_road(n10_v[n10_v['road_cat'] == 'municipal'], '#7F8C96', 1.0, casing_w=1.8, alpha=0.9, z=5.3)
plot_road(n10_v[n10_v['road_cat'] == 'pref_general'], '#6D7F8E', 1.25, casing_w=2.1, alpha=0.95, z=5.4)
plot_road(n10_v[n10_v['road_cat'] == 'pref_major'], '#D4941A', 1.7, casing_w=2.8, alpha=0.98, z=5.6)
plot_road(n10_v[n10_v['road_cat'] == 'national'], '#CF4A32', 2.4, casing_w=3.7, alpha=1.0, z=5.8)

# 高規格幹線道路・高速道路 (N06-24)
plot_road(highways, '#1E7A50', 3.1, casing_w=4.8, casing_color='#FFFFFF', alpha=1.0, z=6.2)
highways.plot(ax=ax, color='#DCEFE5', linewidth=0.55, linestyle=(0, (5, 4)), alpha=0.9, zorder=6.3)

# 紀の川市 外周境界線（道路・河川の上にうっすら重ねて市域を明確に）
kino.boundary.plot(ax=ax, color='#FFFFFF', linewidth=3.4, alpha=0.6, zorder=6.5)
kino.boundary.plot(ax=ax, color='#22313F', linewidth=2.0, zorder=6.6)

# 高速道路 IC / JCT ポイント
for _, r in joints.iterrows():
    x, y = r.geometry.x, r.geometry.y
    is_jct = 'JCT' in r['label']
    ax.scatter([x], [y], s=58 if is_jct else 46, facecolor='#FFFFFF', edgecolor='#1E7A50', linewidth=1.9, zorder=7.5)
    ax.scatter([x], [y], s=14 if is_jct else 10, facecolor='#1E7A50', edgecolor='none', zorder=7.6)

# ==============================================================================
# 4. ラベル配置
# ==============================================================================
def halo_text(x, y, text, fontsize=9, color='#22313F', weight='normal', alpha=1.0,
              ha='center', va='center', rotation=0, halo_color='#FFFFFF', halo_w=2.8, z=8, style='normal'):
    t = ax.text(x, y, text, fontsize=fontsize, color=color, fontweight=weight, alpha=alpha,
                ha=ha, va=va, rotation=rotation, zorder=z, fontstyle=style)
    t.set_path_effects([pe.withStroke(linewidth=halo_w, foreground=halo_color, alpha=0.92)])
    return t

# 旧5町ラベル (重なりを避けた調整オフセット [dx, dy] m)
town_offsets = {
    '30321': (-1000, 3200),   # 旧打田町: 北側広域
    '30322': (-200, 5600),    # 旧粉河町: 北側広域（京奈和道から離す）
    '30323': (250, 2700),     # 旧那賀町: 北側広域
    '30324': (-250, -1000),   # 旧桃山町: 南側中央（境界線から離す）
    '30325': (-950, -350),    # 旧貴志川町: 西南側
}
for _, r in towns.iterrows():
    cx, cy = r.geometry.representative_point().x, r.geometry.representative_point().y
    dx, dy = town_offsets.get(r['N03_007'], (0, 0))
    halo_text(cx + dx, cy + dy, r['label'], fontsize=11.5, color='#243447', weight='bold',
              halo_color='#FFFFFF', halo_w=3.8, z=8.2)
    halo_text(cx + dx, cy + dy - 780, f"({r['area_km2']:.1f} km²)", fontsize=7.6, color='#4A5B6B',
              halo_color='#FFFFFF', halo_w=2.6, z=8.1)

# 隣接自治体ラベル (各ポリゴンの表示領域内での代表点を基準に配置)
fixed_neighbor_pos = {
    '30201': ('和歌山市', view_minx + 2100, miny + 7200),
    '30209': ('岩出市', minx - 2400, maxy - 5200),
    '30202': ('海南市', minx - 2200, miny + 700),
    '30304': ('紀美野町', (minx + maxx) * 0.50, miny - 1750),
    '30341': ('かつらぎ町', maxx + 2600, miny + (maxy - miny) * 0.40),
    '27228': ('泉南市', minx - 1650, maxy + 1350),
    '27213': ('泉佐野市', minx + 3900, maxy + 1950),
    '27208': ('貝塚市', (minx + maxx) * 0.52, maxy + 1950),
    '27202': ('岸和田市', maxx - 1500, maxy + 1950),
    '27219': ('和泉市', maxx + 2900, maxy + 1250),
}
for code, (lbl, lx, ly) in fixed_neighbor_pos.items():
    if view_minx + 400 < lx < view_maxx - 400 and view_miny + 400 < ly < view_maxy - 400:
        halo_text(lx, ly, lbl, fontsize=9.8, color='#5F6A73', weight='normal',
                  halo_color='#ECEEEB', halo_w=2.6, z=7.0)

# 都道府県名（府県境のそば・西端付近）
halo_text(view_minx + 1500, maxy + 1900, '大阪府', fontsize=9.8, color='#8B5E6B', weight='bold',
          halo_color='#ECEEEB', halo_w=2.6, z=7.1)
halo_text(view_minx + 1500, maxy + 650, '和歌山県', fontsize=9.8, color='#8B5E6B', weight='bold',
          halo_color='#ECEEEB', halo_w=2.6, z=7.1)

# IC ラベル
ic_offsets = {
    '紀の川IC': (-150, 820),
    '紀の川東IC': (250, 820),
    'かつらぎ西IC': (520, 860),
    '岩出根来IC': (-950, 720),
    '紀北かつらぎIC': (100, -780),
    '阪南IC': (-100, -780),
    '泉南IC': (300, -780),
}
for _, r in joints.iterrows():
    lbl = r['label']
    if lbl in ic_offsets:
        dx, dy = ic_offsets[lbl]
        halo_text(r.geometry.x + dx, r.geometry.y + dy, lbl, fontsize=7.6, color='#145A3B', weight='bold',
                  halo_color='#FFFFFF', halo_w=2.6, z=8.6)

# 主要河川ラベル (実データの中点から自動取得しつつ微調整)
def label_river(river_name, wtype=None, frac=0.5, dx=0, dy=0, fontsize=8.5, rot=0, inside=True):
    sub = rivers[rivers['W05_004'] == river_name]
    if wtype is not None:
        sub = sub[sub['W05_003'] == wtype]
    if inside:
        sub = sub[sub['in_kino']]
    if len(sub) == 0:
        return
    geom = unary_union(sub.geometry)
    if isinstance(geom, MultiLineString):
        geom = linemerge(geom)
    if isinstance(geom, MultiLineString):
        geom = max(geom.geoms, key=lambda g: g.length)
    pt = geom.interpolate(frac, normalized=True)
    halo_text(pt.x + dx, pt.y + dy, river_name, fontsize=fontsize, color='#135584',
              weight='bold' if wtype == '1' else 'normal', rotation=rot, halo_color='#FFFFFF', halo_w=2.6, z=8.0)

label_river('紀の川', wtype='1', frac=0.30, dx=0, dy=-600, fontsize=10.5, rot=-2)
label_river('紀の川', wtype='1', frac=0.77, dx=0, dy=-620, fontsize=9.8, rot=4)
label_river('貴志川', wtype='1', frac=0.45, dx=-920, dy=-250, fontsize=8.8, rot=55)
label_river('真国川', wtype='2', frac=0.42, dx=400, dy=-650, fontsize=7.8, rot=-18)
label_river('名手川', wtype='2', frac=0.52, dx=750, dy=0, fontsize=7.4, rot=65)
label_river('柘榴川', wtype='2', frac=0.52, dx=780, dy=0, fontsize=7.4, rot=65)
label_river('野田原川', wtype='2', frac=0.48, dx=900, dy=-100, fontsize=7.4, rot=50)
label_river('竜門川', wtype='2', frac=0.50, dx=-720, dy=0, fontsize=7.1, rot=75)

# 主要道路ラベル (路線バッジ風)
def road_badge(sub, match_col, match_val, label, frac=0.5, dx=0, dy=0, bg='#CF4A32', fg='#FFFFFF', fontsize=7.2):
    s = sub[sub[match_col].astype(str).str.contains(match_val, na=False)]
    if len(s) == 0:
        return
    g = unary_union(gpd.clip(s, kino_geom.buffer(300)).geometry)
    if g.is_empty:
        return
    if isinstance(g, MultiLineString):
        g = linemerge(g)
    if isinstance(g, MultiLineString):
        g = max(g.geoms, key=lambda l: l.length)
    pt = g.interpolate(frac, normalized=True)
    ax.text(pt.x + dx, pt.y + dy, label, fontsize=fontsize, color=fg, fontweight='bold',
            ha='center', va='center', zorder=8.8,
            bbox=dict(boxstyle='round,pad=0.22,rounding_size=0.18', facecolor=bg, edgecolor='#FFFFFF', linewidth=0.9))

road_badge(highways, 'name', '京奈和', '京奈和自動車道', frac=0.51, dx=-350, dy=780, bg='#1E7A50', fontsize=6.8)
road_badge(n10_v, 'name', '国道24号', 'R24', frac=0.22, dx=-550, dy=-580, bg='#CF4A32')
road_badge(n10_v, 'name', '国道24号', 'R24', frac=0.80, dx=0, dy=-580, bg='#CF4A32')
road_badge(n10_v, 'name', '国道424号', 'R424', frac=0.45, dx=820, dy=0, bg='#CF4A32')
road_badge(roads_supp, 'name', '国道480号', 'R480', frac=0.35, dx=-300, dy=-250, bg='#C84E37')
road_badge(n10_v, 'name', 'かつらぎ桃山', '県道かつらぎ桃山線', frac=0.72, dx=1100, dy=-480, bg='#D4941A', fontsize=6.2)
road_badge(n10_v, 'name', '和歌山橋本', '県道和歌山橋本線', frac=0.38, dx=-1000, dy=520, bg='#D4941A', fontsize=6.2)
road_badge(roads_supp, 'name', '泉佐野打田', '県道泉佐野打田線', frac=0.50, dx=-1350, dy=150, bg='#C9962B', fontsize=6.2)
road_badge(roads_supp, 'name', '粉河加太', '県道粉河加太線', frac=0.52, dx=1200, dy=200, bg='#C9962B', fontsize=6.2)

# ==============================================================================
# 5. タイトル・凡例・方位記号・縮尺バー・出典
# ==============================================================================
ax.set_xlim(view_minx, view_maxx)
ax.set_ylim(view_miny, view_maxy)
ax.set_aspect('equal')
ax.set_xticks([])
ax.set_yticks([])
ax.set_xlabel('')
ax.set_ylabel('')
for spine in ax.spines.values():
    spine.set_edgecolor('#4A5568')
    spine.set_linewidth(1.1)

# 上部ヘッダー帯（地図領域を隠さない）
fig.text(0.015, 0.968, '和歌山県 紀の川市 地図', fontsize=20, fontweight='bold', color='#1A202C', va='top', ha='left')
fig.text(0.016, 0.928, '道路・河川・行政区（市町村界／旧5町地区界）  |  行政区域コード: 30208（面積 228.2 km²）',
         fontsize=9.5, color='#4A5568', va='top', ha='left')
fig.text(0.985, 0.930, '投影法：平面直角座標系 第VI系（EPSG:6674）',
         fontsize=8.2, color='#718096', va='top', ha='right')

# 方位記号 (右上)
nx, ny = 0.958, 0.90
ax.annotate('', xy=(nx, ny + 0.058), xytext=(nx, ny - 0.008),
            xycoords='axes fraction', textcoords='axes fraction',
            arrowprops=dict(arrowstyle='-|>,head_width=0.42,head_length=0.65', color='#1A202C', lw=1.8), zorder=10)
ax.text(nx, ny + 0.064, 'N', transform=ax.transAxes, fontsize=11, fontweight='bold',
        color='#1A202C', ha='center', va='bottom', zorder=10,
        bbox=dict(boxstyle='round,pad=0.12', facecolor='#FFFFFF', edgecolor='none', alpha=0.75))

# 縮尺バー (左下: 5km)
sb_x0 = view_minx + (view_maxx - view_minx) * 0.025
sb_y0 = view_miny + (view_maxy - view_miny) * 0.032
sb_len = 5000.0  # 5 km
sb_h = (view_maxy - view_miny) * 0.012
ax.add_patch(Rectangle((sb_x0 - 450, sb_y0 - 380), sb_len + 1350, sb_h + 1250,
                       facecolor='#FFFFFF', edgecolor='#CBD5E0', linewidth=0.8, alpha=0.94, zorder=9.2))
for i in range(5):
    col = '#1A202C' if i % 2 == 0 else '#FFFFFF'
    ax.add_patch(Rectangle((sb_x0 + i * 1000, sb_y0), 1000, sb_h,
                           facecolor=col, edgecolor='#1A202C', linewidth=0.8, zorder=9.5))
for km in [0, 1, 2, 3, 4, 5]:
    lbl = f'{km} km' if km == 5 else f'{km}'
    ax.text(sb_x0 + km * 1000, sb_y0 + sb_h + 130, lbl, fontsize=7.6, color='#1A202C', ha='center', va='bottom', zorder=9.6)

# 凡例 (右下)
legend_handles = [
    Line2D([0], [0], color='#22313F', lw=2.1, label='紀の川市境界（N03）'),
    Line2D([0], [0], color='#5B6B7A', lw=1.0, ls=(0, (4, 2.5)), label='旧5町地区界（N03・H12）'),
    Line2D([0], [0], color='#8B5E6B', lw=1.3, ls=(0, (6, 2, 1.5, 2)), label='府県境'),
    Line2D([0], [0], color='#1E7A50', lw=3.0, label='高速・高規格道路（N06）'),
    Line2D([0], [0], marker='o', color='w', markerfacecolor='#FFFFFF', markeredgecolor='#1E7A50', markeredgewidth=1.6, markersize=6.5, label='IC・JCT（N06）'),
    Line2D([0], [0], color='#CF4A32', lw=2.3, label='一般国道（N10）'),
    Line2D([0], [0], color='#D4941A', lw=1.7, label='主要地方道（N10）'),
    Line2D([0], [0], color='#6D7F8E', lw=1.3, label='一般県道・指定市道（N10）'),
    Line2D([0], [0], color='#C84E37', lw=1.5, ls=(0, (4, 1.5)), label='国道補完（N01・H7基準）'),
    Line2D([0], [0], color='#C9962B', lw=1.1, ls=(0, (3, 1.5)), label='主要地方道補完（N01・H7基準）'),
    Line2D([0], [0], color='#1F6FA8', lw=2.8, label='一級河川・直轄区間（W05）'),
    Line2D([0], [0], color='#3D8AC2', lw=1.3, label='一級河川・指定区間（W05）'),
    Line2D([0], [0], color='#7BB4DB', lw=0.75, label='準用・その他流路（W05）'),
]
leg = ax.legend(handles=legend_handles, loc='lower right', bbox_to_anchor=(0.985, 0.022),
                fontsize=7.5, frameon=True, facecolor='#FFFFFF', edgecolor='#CBD5E0',
                framealpha=0.95, title='凡例', title_fontsize=8.6, handlelength=2.5, labelspacing=0.38, borderpad=0.6)
leg.get_title().set_fontweight('bold')
leg.set_zorder(10)

# 出典注記 (下部)
fig.text(0.015, 0.012,
         '出典：国土交通省 国土数値情報（行政区域 N03-2026・N03-2000／高速道路時系列 N06-2024／緊急輸送道路 N10-2024／道路 N01-07L（補完）／河川 W05-09）を加工して作成。',
         fontsize=7.5, color='#4A5568', ha='left', va='bottom')

plt.subplots_adjust(left=0.015, right=0.985, top=0.902, bottom=0.036)

png_path = os.path.join(OUT_DIR, 'kinokawa_map.png')
svg_path = os.path.join(OUT_DIR, 'kinokawa_map.svg')
fig.savefig(png_path, dpi=250)
fig.savefig(svg_path)
plt.close(fig)
print('Saved:', png_path, os.path.getsize(png_path))
print('Saved:', svg_path, os.path.getsize(svg_path))
