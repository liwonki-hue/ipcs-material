# 입고된 Valve Tag 전체(4,562)를 도면 직접 확인용 Excel로 정리 — 기존 검토 파일에 없는 Tag를 구분별 시트로, 도면 PDF 링크·후보 도면 포함 (DB 쓰기 없음)
import os, sys, json, glob, re, collections
import psycopg2
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv('.env')
W = sys.argv[1]
match = {r['tag']: r for r in json.load(open(f'{W}/match_result.json', encoding='utf-8')) if r['category'] == 'Valve'}
iso = {r['drawing_no']: r for r in json.load(open(f'{W}/iso_latest.json', encoding='utf-8'))}
# P&ID 후보(scratch/pid_valve_line_candidates_20261205.py 결과): Tag → P&ID 쪽, 주변 같은 사이즈 Line, 그 Line의 ISO 시트
pid = json.load(open(sys.argv[2], encoding='utf-8')) if len(sys.argv) > 2 else {}

# --- 도면 OCR 색인: 보정 글자(O/0 혼동 제거) + 단독 숫자 5자리 + 밸브 종류 약어 ---
# 도면에는 Unit 없이 'MOV' + '26004'처럼 표기되기도 함 → 도면 번호의 Unit을 붙여 Tag로 봄(CCP-W-B126-... → B1-MOV-26004)
def tn(t): return re.sub(r'[^A-Z0-9]', '', (t or '').upper()).replace('O', '0')


tok = collections.defaultdict(set)
type_num = collections.defaultdict(set)   # (밸브 종류, 숫자) → 도면: 숫자 바로 앞뒤(±2 토큰)에 종류 약어가 있을 때만
for f in glob.glob(f'{W}/ocr_out/*.json'):
    d = json.load(open(f, encoding='utf-8'))
    ts = [re.sub(r'[\s()]', '', t.upper()) for t in d['texts']]
    for i, (t, s) in enumerate(zip(d['texts'], ts)):
        tok[tn(t)].add(d['drawing_no'])
        m = re.fullmatch(r'([A-Z]{2,4})-?(\d{5}[A-Z]?)', s)   # 'MOV 26004'처럼 한 덩어리로 읽힌 경우
        if m:
            type_num[m.groups()].add(d['drawing_no'])
        elif re.fullmatch(r'\d{5}[A-Z]?', s):
            for x in ts[max(0, i - 2):i + 3]:
                if re.fullmatch(r'[A-Z]{2,4}', x):
                    type_num[(x, s)].add(d['drawing_no'])
idx = collections.defaultdict(set)
for k in tok:
    for i in range(len(k) - 5):
        idx[k[i:i + 6]].add(k)


def by_text(tag):
    t = tn(tag)
    if len(t) < 7:
        return set()
    if t in tok:
        return set(tok[t])
    hits = set()
    for k in idx.get(t[:6], ()):
        p = k.find(t)
        if p >= 0 and not k[p + len(t):p + len(t) + 1].isdigit():
            hits |= tok[k]
    return hits


def by_type_number(tag):
    # 숫자 옆에 같은 밸브 종류가 표기된 도면 중 도면 번호 Unit이 Tag Unit과 같은 것
    # (숫자만 맞추는 방식은 PG 35001 같은 계기 번호와 혼동돼 사용하지 않음)
    m = re.match(r'B(\d)-([A-Z]+)-(\d{5}[A-Z]?)$', tag or '')
    if not m:
        return set()
    u, t, n = m.groups()
    return {d for d in type_num.get((t, n), ()) if re.match(rf'CCP-W-B{u}\d{{2}}-', d)}


def candidates(tag):
    h = by_text(tag)
    if h:
        return sorted(h), 'Tag text (O/0 corrected)'
    h = by_type_number(tag)
    return (sorted(h), 'Valve type + number, unit from ISO no.') if h else ([], '')


# --- 입고 Tag (Tag 단위 합산) ---
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); c = conn.cursor()
c.execute("""select tag, string_agg(distinct pkg_no, ', '), max(full_description), max(valve_type), max(size), max(rating),
                    max(parent_tag), sum(qty)
             from public.receiving where category = 'Valve' and coalesce(tag, '') not in ('', '-') group by tag order by tag""")
recv = c.fetchall()
c.execute("select tag, line_no, iso_dwg_no from public.bom where category = 'Valve'")
bom = {t: (ln, i) for t, ln, i in c.fetchall()}
conn.close()

HOWMAP = {'override': ('VALVE_ISO_OCR_REVIEW', '1_Override'), 'line+ocr': ('VALVE_ISO_OCR_REVIEW', '2_Fill'),
          'ocr': ('VALVE_ISO_OCR_REVIEW', '2_Fill'), 'ambiguous': ('VALVE_ISO_OCR_REVIEW', '3_Ambiguous'),
          'keep-ambiguous': ('VALVE_ISO_OCR_REVIEW', '3_Ambiguous'), 'confirm': ('this file', '3_Confirmed'),
          'not-found': ('this file', '1_NoISO_NotFound'), 'keep-not-found': ('this file', '2_HasISO_NotFound')}


def group(tag):
    if '-ACC-' in tag:
        return 'ACC'
    if '-SPARE-' in tag.upper():
        return 'SPARE'
    if tag not in bom:
        return 'NOT_IN_BOM'
    return match[tag]['how']


SHEET_OF = {'ACC': '5_ACC_Accessory', 'SPARE': '6_Spare', 'NOT_IN_BOM': '4_Not_In_BOM'}
data = collections.defaultdict(list); index = []
for tag, pkg, desc, vtype, size, rating, parent, qty in recv:
    g = group(tag)
    ln, cur = bom.get(tag, ('', ''))
    m = match.get(tag, {})
    f, s = HOWMAP.get(g, ('this file', SHEET_OF.get(g)))
    index.append([tag, pkg, desc, float(qty or 0), 'Y' if tag in bom else 'N', ln or '', cur or '', m.get('iso') or '', f, s])
    data[g].append(dict(tag=tag, pkg=pkg, desc=desc, vtype=vtype, size=size, rating=rating, parent=parent,
                        qty=float(qty or 0), line=ln or '', cur=cur or ''))

HDR = PatternFill('solid', fgColor='1F4E78'); INP = PatternFill('solid', fgColor='E2EFDA')
LINK = Font(color='0563C1', underline='single')


def sheet(wb, title, header, rows, widths, link_cols=(), input_cols=(), pid_col=None):
    ws = wb.create_sheet(title); ws.append(header)
    for c_ in ws[1]:
        c_.font = Font(bold=True, color='FFFFFF'); c_.fill = HDR
        c_.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for r in rows:
        ws.append(r)
        rr = ws.max_row
        for col in link_cols:   # 도면 번호 셀에 PDF 링크
            cell = ws.cell(rr, col); d = iso.get(cell.value)
            if d and d.get('file_link'):
                cell.hyperlink = d['file_link']; cell.font = LINK
        for col in input_cols:
            ws.cell(rr, col).fill = INP
        if pid_col:   # P&ID 쪽 링크
            cell = ws.cell(rr, pid_col); p_ = pid.get(ws.cell(rr, 1).value)
            if p_:
                cell.hyperlink = p_['pid_link']; cell.font = LINK
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions
    return ws


def cand_cols(t):
    cands, basis = candidates(t['tag'])
    return [cands[0] if cands else '', len(cands), ', '.join(cands[1:6]) + (' ...' if len(cands) > 6 else ''), basis]


PID_HDR = ['P&ID (page)', 'P&ID Lines (same size, nearest first)', 'P&ID ISO 1', 'P&ID ISO 2', 'P&ID ISO 3', 'P&ID ISO 4', 'More P&ID ISO']
PID_W = [34, 40, 30, 30, 30, 30, 40]


def pid_cols(t):
    p_ = pid.get(t['tag'])
    if not p_:
        return ['(not found on P&ID)', '', '', '', '', '', '']
    i_ = p_['isos']
    return ([f"{p_['pid']} p.{p_['page']}" + (' (B1 sheet)' if p_['via_b1'] else ''), ', '.join(p_['lines']) or '(no same-size line nearby)']
            + (i_ + [''] * 4)[:4] + [', '.join(i_[4:])])


wb = openpyxl.Workbook(); sm = wb.active; sm.title = 'Summary'
summary = [
    ('Received Valve tags (total)', len(recv), ''),
    ('In VALVE_ISO_OCR_REVIEW_20261205.xlsx (Override/Fill/Ambiguous)', sum(len(data[k]) for k in ('override', 'line+ocr', 'ocr', 'ambiguous', 'keep-ambiguous')), 'review in that file'),
    ('1_NoISO_NotFound - BOM ISO empty, tag not found by first OCR pass', len(data['not-found']), 'enter ISO after checking drawing'),
    ('2_HasISO_NotFound - BOM ISO exists, tag not found by first OCR pass', len(data['keep-not-found']), 'confirm current ISO (Y/N)'),
    ('3_Confirmed - BOM ISO = OCR ISO', len(data['confirm']), 'reference (spot check)'),
    ('4_Not_In_BOM - valve tag format, not in BOM', len(data['NOT_IN_BOM']), 'check design change / BOM missing'),
    ('5_ACC_Accessory - untagged accessories ({PKG}-ACC-nnn)', len(data['ACC']), 'not ISO items (reference)'),
    ('6_Spare - spare items', len(data['SPARE']), 'not ISO items (reference)'),
]
sm.append(['Valve received tag check (2026-12-05)', '', '']); sm['A1'].font = Font(bold=True, size=13)
sm.append(['Group', 'Tags', 'Action'])
for r in summary:
    sm.append(list(r))
sm.append(['', '', ''])
sm.append(['Drawing links', 'Blue ISO numbers open the latest-revision PDF from ipcs-drawing.', ''])
sm.append(['Candidate drawings', 'Second OCR pass, in order: (1) tag text with O/0 correction; (2) valve type + 5-digit number shown without unit next to each other (e.g. MOV 26004), unit taken from the ISO no. (CCP-W-B1xx -> B1-MOV-26004). A number alone is not used (it can be an instrument no. such as PG 35001).', ''])
sm.append(['P&ID columns', 'Valve located on the P&ID text layer; lines of the same size as the valve near the tag (up to 3) and all ISO sheets of those lines. Long lines are split into several ISO sheets - check each. Tested on OCR-confirmed tags: correct line among candidates 74%.', ''])
sm.append(['Input columns', 'Green columns are for your input.', ''])
for col, w in zip('ABC', (70, 12, 40)):
    sm.column_dimensions[col].width = w

sheet(wb, '0_All_Received', ['Tag', 'PKG NO', 'Description', 'Qty', 'In BOM', 'BOM Line No', 'BOM ISO', 'OCR ISO (1st pass)', 'File', 'Sheet'],
      index, [24, 30, 50, 6, 7, 30, 30, 30, 26, 20], link_cols=(7, 8))
sheet(wb, '1_NoISO_NotFound',
      ['Tag', 'PKG NO', 'Description', 'Valve Type', 'Size', 'Rating', 'BOM Line No', 'Candidate ISO (2nd pass)', 'No. of Candidates',
       'Other Candidates', 'Candidate Basis'] + PID_HDR + ['Correct ISO (input)', 'Remark'],
      [[t['tag'], t['pkg'], t['desc'], t['vtype'], t['size'], t['rating'], t['line']] + cand_cols(t) + pid_cols(t) + ['', ''] for t in data['not-found']],
      [24, 30, 45, 14, 8, 10, 30, 30, 8, 45, 22] + PID_W + [30, 25], link_cols=(8, 14, 15, 16, 17), input_cols=(19, 20), pid_col=12)
sheet(wb, '2_HasISO_NotFound',
      ['Tag', 'PKG NO', 'Description', 'Valve Type', 'Size', 'BOM Line No', 'Current ISO', 'Current ISO Line No', 'Candidate ISO (2nd pass)',
       'No. of Candidates', 'Other Candidates', 'Candidate Basis'] + PID_HDR + ['Current ISO OK? (Y/N)', 'Correct ISO if N', 'Remark'],
      [[t['tag'], t['pkg'], t['desc'], t['vtype'], t['size'], t['line'], t['cur'], (iso.get(t['cur']) or {}).get('line_no', '(not in Drawing DB)')]
       + cand_cols(t) + pid_cols(t) + ['', '', ''] for t in data['keep-not-found']],
      [24, 30, 45, 14, 8, 30, 30, 30, 30, 8, 45, 22] + PID_W + [12, 30, 25], link_cols=(7, 9, 15, 16, 17, 18), input_cols=(20, 21, 22), pid_col=13)
sheet(wb, '3_Confirmed', ['Tag', 'PKG NO', 'Description', 'BOM Line No', 'ISO (BOM = OCR)'],
      [[t['tag'], t['pkg'], t['desc'], t['line'], t['cur']] for t in data['confirm']], [24, 30, 50, 30, 30], link_cols=(5,))
sheet(wb, '4_Not_In_BOM',
      ['Tag', 'Parent Tag', 'PKG NO', 'Description', 'Valve Type', 'Size', 'Qty', 'Candidate ISO (2nd pass)', 'No. of Candidates',
       'Other Candidates', 'Candidate Basis'] + PID_HDR + ['Remark'],
      [[t['tag'], t['parent'], t['pkg'], t['desc'], t['vtype'], t['size'], t['qty']] + cand_cols(t) + pid_cols(t) + [''] for t in data['NOT_IN_BOM']],
      [24, 22, 30, 45, 14, 8, 6, 30, 8, 45, 22] + PID_W + [30], link_cols=(8, 14, 15, 16, 17), input_cols=(19,), pid_col=12)
for key, title in (('ACC', '5_ACC_Accessory'), ('SPARE', '6_Spare')):
    sheet(wb, title, ['Tag', 'Parent Tag', 'PKG NO', 'Description', 'Valve Type', 'Size', 'Qty'],
          [[t['tag'], t['parent'], t['pkg'], t['desc'], t['vtype'], t['size'], t['qty']] for t in data[key]], [34, 26, 30, 55, 14, 8, 6])

out = 'scratch/VALVE_RECEIVED_TAG_CHECK_20261205.xlsx'
wb.save(out)
print(out)
for r in summary:
    print(f'  {r[1]:>5}  {r[0]}')
for key in ('not-found', 'keep-not-found', 'NOT_IN_BOM'):
    pc = collections.Counter('off P&ID' if t['tag'] not in pid else ('lines' if pid[t['tag']]['lines'] else 'no line') for t in data[key])
    print(f'  P&ID [{key}]:', dict(pc))
    cnt = collections.Counter((candidates(t['tag'])[1] or '-', min(len(candidates(t['tag'])[0]), 2)) for t in data[key])
    print(f'  2nd pass [{key}]:', dict(sorted(cnt.items())))
