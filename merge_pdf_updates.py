import collections
import json
import os

BASE_DIR = '/home/antigravity/kinokawa_map'
DATA_DIR = os.path.join(BASE_DIR, 'data')

with open(os.path.join(DATA_DIR, 'facilities_506.json'), 'r', encoding='utf-8') as f:
    recs = json.load(f)

print('Loaded:', len(recs))

# 1) 「その他介護サービス」(43件) を分かりやすい個別レイヤーへ分割
SUBTYPE_TO_CAT = {
    '通所リハビリテーション（デイケア）': '通所リハ（デイケア）',
    '短期入所生活介護（ショートステイ）': 'ショートステイ',
    '短期入所療養介護（ショートステイ）': 'ショートステイ',
    '認知症対応型共同生活介護（グループホーム）': 'グループホーム',
    '訪問リハビリテーション': '訪問リハビリテーション',
    '介護老人保健施設（老健）': '老健・介護医療院',
    '介護医療院': '老健・介護医療院',
    '福祉用具貸与・特定福祉用具販売': '福祉用具貸与・販売',
    '介護予防支援事業所（地域包括支援センター）': '介護予防支援事業所',
    '認知症対応型通所介護': 'その他介護サービス',
    '定期巡回・随時対応型訪問介護看護': 'その他介護サービス',
    '特定施設入居者生活介護（養護老人ホーム）': 'その他介護サービス',
}

def append_note(rec, msg):
    cur = (rec.get('note') or '').strip()
    if msg not in cur:
        rec['note'] = f'{cur}／{msg}' if cur else msg

# 2) 令和8年7月パンフ（P30-37・P46-47）・kyotaku20260101.pdf との照合による注記・介護予防相当指定の反映
YOBO_HOMON_PHONES = {
    '0736-77-5231', '0736-79-3381', '0736-78-1877', '0736-60-1533',
    '0736-77-3575', '0736-77-0653', '0736-79-3832', '0736-73-7250',
    '0736-73-3132', '0736-66-4324', '0736-66-1200', '0736-66-1211',
    '0736-66-1245', '0736-60-3792', '0736-65-1117', '0736-64-0771',
    '0736-64-1507',
}
YOBO_TSUSHO_NAMES = {
    'デイサービス NICO', 'デイサービスUUGO', 'デイサービスこころね',
    'デイサービスセンター後楽', 'デイサービス りんく', '皆楽園心愛デイサービスセンター',
    '打田友愛デイサービスセンター', 'デイサービスセンター瑞穂', '医療法人慈愛会サニー倶楽部',
    '風の里デイサービスセンター', '栄寿苑デイサービスセンター', 'デイサービス花桃',
    'OCEANリハビリデイサービス', 'えぇわっしょ貴志川', 'デイサービスきのくに',
    'デイサービスセンターかがやき', 'デイサービスセンターきしがわ園', 'デイサービスセンターほほえみの里',
    'デイサービスひまわり',
}

# 介護予防支援事業所（要支援1・2）指定の居宅介護支援事業所8件（R8.1.1一覧・R8.7パンフP31）
YOBO_SHIEN_NAMES = [
    '皆楽園打田ケアプランセンター',
    'まりっくす居宅介護支援センター打田',
    'ケアプランセンターりんく',
    'OAO',
    '医療法人慈愛会勝田胃腸内科外科医院',
    'ケアプランセンターグリーンスマイル',
    '聖アンナケアプランセンター',
    'OCEAN',
]

split_cnt = 0
for r in recs:
    if r['category'] == 'その他介護サービス':
        st = r.get('subtype', '')
        new_cat = SUBTYPE_TO_CAT.get(st)
        if not new_cat:
            raise ValueError(f'Unmapped subtype: {st} ({r["name"]})')
        r['category'] = new_cat
        if new_cat != 'その他介護サービス':
            split_cnt += 1
    elif r['category'] == 'サービスA':
        st = r.get('subtype', '')
        if st.startswith('訪問型サービスA'):
            r['category'] = '訪問型サービスA'
        elif st.startswith('通所型サービスA'):
            r['category'] = '通所型サービスA'
        else:
            raise ValueError(f'Unmapped サービスA subtype: {st} ({r["name"]})')
    elif r['category'] == 'サービスC':
        st = r.get('subtype', '')
        if st.startswith('訪問型サービスC'):
            r['category'] = '訪問型サービスC'
        elif st.startswith('通所型サービスC'):
            r['category'] = '通所型サービスC'
        else:
            raise ValueError(f'Unmapped サービスC subtype: {st} ({r["name"]})')

    # PDFとの差異注記（確認結果の保持）
    if r['category'] == '福祉用具貸与・販売' and r['name'] == 'ぴーち':
        append_note(r, 'R8.7パンフP35記載住所: 紀の川市東大井321番地4（既存データ: 東国分643-10・同一電話）')
    if r['category'] == '老健・介護医療院' and r['name'] == '稲穂会病院介護医療院':
        append_note(r, 'R8.7パンフP30記載電話: 0736-77-2100（P33・P35および既存: 0736-74-2100）')
    if r['category'] == '居宅介護支援事業所' and r['name'] == '髙陽会居宅介護支援事業所':
        append_note(r, 'R8.7パンフP31・R8.1一覧記載電話: 0736-74-3116')
    if r['category'] == '訪問看護事業所' and r['name'] == '訪問看護ステーションれもん':
        append_note(r, 'R8.7パンフP33記載電話: 0734-79-3381（市外局番要確認）')
    if r['category'] == '居宅介護支援事業所' and r['name'] == '長雄ケアプランセンター':
        append_note(r, 'R8.7パンフP30記載住所: 下井阪八王子447番地1')

    # 介護予防相当サービス指定（R8.7パンフP46-47）
    if r.get('city', '紀の川市') == '紀の川市':
        if r['category'] == '訪問介護' and r.get('phone', '') in YOBO_HOMON_PHONES:
            append_note(r, '介護予防訪問介護相当サービス指定あり（R8.7パンフP46）')
        if r['category'] == 'デイサービス' and r['name'] in YOBO_TSUSHO_NAMES:
            append_note(r, '介護予防通所介護相当サービス指定あり（R8.7パンフP47）')

print('Split out from その他介護サービス:', split_cnt)

# 3) 介護予防支援事業所（要支援1・2）8件を新規レコードとして追加
kyotaku_by_name = {
    r['name']: r for r in recs
    if r.get('city', '紀の川市') == '紀の川市' and r['category'] == '居宅介護支援事業所'
}
next_id = max(r.get('id', i + 1) for i, r in enumerate(recs)) + 1
added = []
for nm in YOBO_SHIEN_NAMES:
    base = kyotaku_by_name.get(nm)
    if not base:
        raise ValueError(f'Kyotaku base not found for {nm}')
    append_note(base, '介護予防支援事業所（要支援1・2）指定あり（R8.1.1現在・R8.7パンフP31）')
    new_rec = {
        'id': next_id,
        'city': base.get('city', '紀の川市'),
        'category': '介護予防支援事業所',
        'subtype': '介護予防支援事業所（要支援1・2・指定居宅）',
        'name': base['name'],
        'zip': base.get('zip', ''),
        'address': base['address'],
        'phone': base.get('phone', ''),
        'town': base['town'],
        'status': '最新確認済',
        'lat': base['lat'],
        'lon': base['lon'],
        'geo_level': base.get('geo_level', '番地まで'),
        'in_kino': base.get('in_kino', True),
        'note': '出典: 指定介護予防・居宅介護支援事業所一覧（R8.1.1現在）／介護保険パンフP31（R8.7発行）。居宅介護支援事業所と同一所在地',
    }
    recs.append(new_rec)
    added.append(new_rec)
    next_id += 1

print('Added 介護予防支援事業所:', len(added))
for a in added:
    print('  +', a['name'], '|', a['address'], '|', a['phone'])

out_path = os.path.join(DATA_DIR, 'facilities_514.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(recs, f, ensure_ascii=False, indent=2)

print('\nSaved:', out_path, 'Total:', len(recs))
print('Category counts:')
for k, v in collections.Counter(r['category'] for r in recs).most_common():
    print(f'  {k}: {v}')
print('Town counts:')
for k, v in collections.Counter(r['town'] for r in recs).most_common():
    print(f'  {k}: {v}')
