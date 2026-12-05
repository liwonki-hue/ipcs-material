# Speciality 420행의 ISO를 도면 OCR로 판정해 사용자 검토용 Excel + 반영용 JSON을 만드는 스크립트 (DB 쓰기 없음)
# 판정 순서: ① Tag 전체 글자 일치(O/0 혼동·앞뒤 붙은 글자 보정) → ② 도면의 단독 숫자 5자리 + Tag 호기·구역과 도면 번호 일치
import sys, json, glob, re, collections
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')
W = sys.argv[1]
res = [r for r in json.load(open(f'{W}/match_result.json', encoding='utf-8')) if r['category'] == 'Speciality']
iso = {r['drawing_no']: r for r in json.load(open(f'{W}/iso_latest.json', encoding='utf-8'))}


def tn(t): return re.sub(r'[^A-Z0-9]', '', (t or '').upper())
def fold(s): return s.replace('O', '0')   # OCR의 O/0 혼동 제거(비교용)


tok = collections.defaultdict(set)       # 보정된 글자 → 도면
num_tok = collections.defaultdict(set)   # 단독 숫자 5자리 → 도면
for f in glob.glob(f'{W}/ocr_out/*.json'):
    d = json.load(open(f, encoding='utf-8'))
    for t in d['texts']:
        tok[fold(tn(t))].add(d['drawing_no'])
        s = re.sub(r'[\s()]', '', t)
        if re.fullmatch(r'\d{5}', s):
            num_tok[s].add(d['drawing_no'])
idx = collections.defaultdict(set)
for k in tok:
    for i in range(len(k) - 5):
        idx[k[i:i + 6]].add(k)


def by_tag_text(tag):
    t = fold(tn(tag))
    if len(t) < 7:
        return set()
    if t in tok:
        return set(tok[t])
    hits = set()
    for k in idx.get(t[:6], ()):
        p = k.find(t)
        if p >= 0 and not k[p + len(t):p + len(t) + 1].isdigit():   # 뒤에 숫자가 이어지면 다른 Tag
            hits |= tok[k]
    return hits


def area_ok(tag, dwg):
    m = re.match(r'B([0-2])-[A-Z]+-(\d{2})\d{3}', tag or '')
    a = re.match(r'CCP-W-B(\d)(\d{2})-', dwg)
    return bool(m and a and m.group(1) == a.group(1) and m.group(2) == a.group(2))


def by_number(tag):
    m = re.search(r'-(\d{5})[A-Z]?$', tag or '')
    return {d for d in num_tok.get(m.group(1), ()) if area_ok(tag, d)} if m else set()


rows = []
for r in res:
    cur = r['current_iso']
    h1 = by_tag_text(r['tag'])
    if len(h1) == 1:
        hits, basis = h1, 'Full tag text on drawing'
    else:
        h2 = by_number(r['tag'])
        hits, basis = (h2, 'Tag number (5 digits) + unit/area') if h2 else (h1, 'Full tag text on drawing')
    ocr = next(iter(hits)) if len(hits) == 1 else None
    if ocr is None:
        kind = 'Multiple drawings' if hits else 'Not found on drawings'
    elif not cur:
        kind = 'Fill'
    elif ocr == cur:
        kind = 'Confirm'
    elif ocr.rsplit('-', 1)[0] == cur:
        kind = 'Sheet suffix added'
    elif ocr.rsplit('-', 1)[0] == cur.rsplit('-', 1)[0]:
        kind = 'Other sheet of same ISO'
    else:
        kind = 'Different ISO'
    curd = iso.get(cur)
    rows.append({'tag': r['tag'], 'line_no': r['line_no'], 'current_iso': cur,
                 'current_iso_line': curd['line_no'] if curd else ('(not in Drawing DB)' if cur else ''),
                 'current_area_ok': area_ok(r['tag'], cur) if cur else None,
                 'ocr_iso': ocr, 'ocr_iso_line': iso[ocr]['line_no'] if ocr else '', 'system': iso[ocr]['system'] if ocr else '',
                 'basis': basis if hits else '', 'kind': kind, 'hits': sorted(hits)})

HDR = PatternFill('solid', fgColor='1F4E78'); HL = PatternFill('solid', fgColor='FFF2CC')


def sheet(wb, title, header, data, widths, hl=None):
    ws = wb.create_sheet(title); ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF'); c.fill = HDR
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for d in data:
        ws.append(d)
        if hl and hl(d):
            for c in ws[ws.max_row]: c.fill = HL
    for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions


def reason(r):
    if r['kind'] == 'Sheet suffix added':
        return 'Current ISO has no sheet number - OCR gives the sheet'
    if r['kind'] == 'Other sheet of same ISO':
        return 'Tag found on another sheet of the same ISO'
    if not r['current_iso_line'] or r['current_iso_line'] == '(not in Drawing DB)':
        return 'Current ISO not in Drawing DB'
    if r['current_area_ok'] is False:
        return 'Current ISO unit/area differs from tag (likely wrong)'
    return 'Current ISO area matches tag - check'


chg = [r for r in rows if r['kind'] in ('Sheet suffix added', 'Other sheet of same ISO', 'Different ISO')]
fill = [r for r in rows if r['kind'] == 'Fill']
conf = [r for r in rows if r['kind'] == 'Confirm']
rest = [r for r in rows if r['kind'] in ('Multiple drawings', 'Not found on drawings')]

wb = openpyxl.Workbook(); s = wb.active; s.title = 'Summary'
s.append(['Speciality ISO OCR review (2026-12-05) - all 420 BOM rows', ''])
s.append(['Sheet', 'Rows'])
s.append(['1_Change (current ISO -> OCR ISO)', len(chg)])
s.append(['2_Fill (empty ISO -> OCR ISO)', len(fill)])
s.append(['3_Confirm (OCR = current, no change)', len(conf)])
s.append(['4_Not_Determined (no change)', len(rest)])
s.append(['', ''])
s.append(['Change reason', 'Rows'])
for k, v in collections.Counter(reason(r) for r in chg).most_common():
    s.append([k, v])
s.append(['', ''])
s.append(['Match basis', 'Full tag text on drawing / Tag number (5 digits) shown in the drawing symbol + same unit & area as drawing no.'])
s.append(['How to review', 'Column "Approve": blank, Y or OCR = change to OCR ISO / N = keep current / ? = undecided (not applied).'])
s.column_dimensions['A'].width = 52; s.column_dimensions['B'].width = 100; s['A1'].font = Font(bold=True, size=13)

sheet(wb, '1_Change', ['Tag', 'BOM Line No', 'Current ISO', 'Current ISO Line No', 'OCR ISO', 'OCR ISO Line No', 'System',
                       'Match Basis', 'Reason', 'Approve (blank=Y / N)'],
      [[r['tag'], r['line_no'], r['current_iso'], r['current_iso_line'], r['ocr_iso'], r['ocr_iso_line'], r['system'],
        r['basis'], reason(r), ''] for r in sorted(chg, key=lambda x: (reason(x), x['tag']))],
      [22, 30, 30, 30, 30, 30, 10, 34, 50, 14], hl=lambda d: d[8].endswith('- check'))
sheet(wb, '2_Fill', ['Tag', 'BOM Line No', 'OCR ISO', 'OCR ISO Line No', 'System', 'Match Basis', 'Approve (blank=Y / N)'],
      [[r['tag'], r['line_no'], r['ocr_iso'], r['ocr_iso_line'], r['system'], r['basis'], ''] for r in sorted(fill, key=lambda x: x['tag'])],
      [22, 30, 30, 30, 10, 34, 14])
sheet(wb, '3_Confirm', ['Tag', 'BOM Line No', 'Current ISO (= OCR)', 'Match Basis'],
      [[r['tag'], r['line_no'], r['current_iso'], r['basis']] for r in sorted(conf, key=lambda x: x['tag'])], [22, 30, 30, 34])
sheet(wb, '4_Not_Determined', ['Tag', 'BOM Line No', 'Current ISO', 'Result', 'Candidate drawings'],
      [[r['tag'], r['line_no'], r['current_iso'] or '-', r['kind'], ', '.join(r['hits'])] for r in sorted(rest, key=lambda x: (x['kind'], x['tag']))],
      [22, 30, 30, 22, 90])

out = 'scratch/SPECIALITY_ISO_OCR_REVIEW_20261205.xlsx'
wb.save(out)
json.dump(rows, open(f'{W}/speciality_match_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(out, 'total', len(rows), 'change', len(chg), 'fill', len(fill), 'confirm', len(conf), 'not determined', len(rest))
for k, v in collections.Counter(reason(r) for r in chg).most_common():
    print(' ', k, v)
print(' ', collections.Counter(r['kind'] for r in rest))
