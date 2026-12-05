# Valve ISO OCR 매칭 결과를 사용자 검토용 Excel로 내보내는 스크립트 (DB 쓰기 없음) — 덮어쓰기/빈칸채움/후보다수 시트 분리
import sys, json, re
from collections import Counter
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')
W = sys.argv[1]
res = json.load(open(f'{W}/match_result.json', encoding='utf-8'))
iso = {r['drawing_no']: r for r in json.load(open(f'{W}/iso_latest.json', encoding='utf-8'))}


def core(l):
    m = re.search(r'([A-Z]{2,3})-?(B\d|[A-Z]\d)-?(\d{2})/(\d{3})', re.sub(r'\s+', '', (l or '').upper()))
    return m.groups() if m else None


def unit_of_tag(t):
    m = re.match(r'(B[12])-', t or ''); return m.group(1) if m else None


def unit_of_iso(i):
    m = re.match(r'CCP-W-B(\d)', i or ''); return ('B' + m.group(1)) if m and m.group(1) in '12' else None


HOW = {'line+ocr': 'Line No + Drawing text', 'ocr': 'Drawing text only (tag found on 1 drawing)'}
HDR_FILL = PatternFill('solid', fgColor='1F4E78')
HL = PatternFill('solid', fgColor='FFF2CC')


def sheet(wb, title, header, rows, widths):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF'); c.fill = HDR_FILL
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    return ws


over = [r for r in res if r['category'] == 'Valve' and r['how'] == 'override']
fill = [r for r in res if r['category'] == 'Valve' and not r['current_iso'] and r['iso']]
amb = [r for r in res if r['category'] == 'Valve' and r['how'] in ('ambiguous', 'keep-ambiguous')]

# 덮어쓰기: 기존 ISO가 도면 DB에 있는지, 기존/OCR ISO의 라인번호가 BOM 라인번호와 맞는지 같이 표시
ov_rows = []
reason = Counter()
for r in sorted(over, key=lambda x: (x['current_iso'], x['tag'])):
    cur = iso.get(r['current_iso'])
    bl = core(r['line_no'])
    cur_line_ok = bool(cur and bl and core(cur['line_no']) == bl)
    ocr_line_ok = bool(bl and core(r['iso_line_no']) == bl)
    same_base = r['current_iso'].rsplit('-', 1)[0] == r['iso'].rsplit('-', 1)[0]
    tu = unit_of_tag(r['tag'])
    if not cur:
        why = 'Current ISO not in Drawing DB'
    elif tu and unit_of_iso(r['iso']) == tu and unit_of_iso(r['current_iso']) != tu:
        why = f'Tag is {tu}: OCR ISO is {tu}, current ISO is other unit (BOM Line No likely wrong)'
    elif same_base:
        why = 'Different sheet of same ISO'
    elif ocr_line_ok and not cur_line_ok:
        why = 'OCR ISO matches BOM Line No (current does not)'
    elif cur_line_ok and not ocr_line_ok:
        why = 'Current ISO matches BOM Line No (OCR does not) - check'
    else:
        why = 'Different ISO'
    reason[why] += 1
    ov_rows.append([r['tag'], r['line_no'], r['current_iso'], cur['line_no'] if cur else '(not in Drawing DB)',
                    r['iso'], r['iso_line_no'], r['system'], HOW.get(r.get('how_basis', ''), ''), why, ''])
# override 행의 매칭 근거(line+ocr / ocr)는 hits·cands로 다시 판정
for row, r in zip(ov_rows, sorted(over, key=lambda x: (x['current_iso'], x['tag']))):
    row[7] = HOW['line+ocr'] if r['iso'] in r['cands'] else HOW['ocr']

wb = openpyxl.Workbook()
summary = wb.active; summary.title = 'Summary'
summary.append(['Valve ISO OCR review (2026-12-05)', ''])
summary.append(['Sheet', 'Rows'])
summary.append(['1_Override (current ISO -> OCR ISO)', len(ov_rows)])
summary.append(['2_Fill (empty ISO -> OCR ISO)', len(fill)])
summary.append(['3_Ambiguous (not applied)', len(amb)])
summary.append(['', ''])
summary.append(['Override reason', 'Rows'])
for k, v in reason.most_common():
    summary.append([k, v])
summary.append(['', ''])
summary.append(['How to review', 'Mark column "Approve" with N for rows that must NOT be changed. Blank = approve.'])
summary.column_dimensions['A'].width = 52; summary.column_dimensions['B'].width = 80
summary['A1'].font = Font(bold=True, size=13)

ws = sheet(wb, '1_Override', ['Tag', 'BOM Line No', 'Current ISO', 'Current ISO Line No', 'OCR ISO', 'OCR ISO Line No',
                              'System', 'Match Basis', 'Reason', 'Approve (blank=Y / N)'],
           ov_rows, [30, 30, 30, 30, 30, 30, 10, 34, 44, 14])
for row in ws.iter_rows(min_row=2):
    if row[8].value and row[8].value.endswith('- check'):
        for c in row: c.fill = HL

sheet(wb, '2_Fill', ['Tag', 'BOM Line No', 'OCR ISO', 'OCR ISO Line No', 'System', 'Match Basis', 'Approve (blank=Y / N)'],
      [[r['tag'], r['line_no'], r['iso'], r['iso_line_no'], r['system'],
        HOW['line+ocr'] if r['iso'] in r['cands'] else HOW['ocr'], ''] for r in sorted(fill, key=lambda x: (x['iso'], x['tag']))],
      [30, 30, 30, 30, 10, 34, 14])
sheet(wb, '3_Ambiguous', ['Tag', 'BOM Line No', 'Current ISO', 'Drawings containing tag', 'Line No candidates'],
      [[r['tag'], r['line_no'], r['current_iso'] or '-', ', '.join(r['hits']), ', '.join(r['cands'])] for r in amb],
      [30, 30, 30, 70, 70])

out = 'scratch/VALVE_ISO_OCR_REVIEW_20261205.xlsx'
wb.save(out)
print(out, 'override', len(ov_rows), 'fill', len(fill), 'ambiguous', len(amb))
for k, v in reason.most_common():
    print(' ', k, v)
