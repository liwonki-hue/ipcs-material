# 신규 Packing List 등록 전 MatCode 검증 도구 — Vendor 설명→MatCode 대응표(matcode_alias) 학습 및 PL 행별 추천·규칙 검사 리포트 생성
"""
사용법 (프로젝트 루트에서 실행, .env의 SUPABASE_DB_URL 사용)

  python tools/matcode_gate.py learn
      bom/receiving에 이미 들어간 (설명, MatCode) 쌍을 대응표에 반영한다. 신규 PL 등록 직후에도 실행.
      같은 설명이 서로 다른 MatCode로 들어가 있으면 학습하지 않고 충돌 목록으로 출력한다.

  python tools/matcode_gate.py check <PL.xlsx> [--sheet 시트명] [--desc-col Description] [--code-col MatCode] [--header-row N]
      PL 각 행에 대해 MatCode를 추천(대응표 → 규칙 기반 마스터 검색 순)하고, 지정 MatCode가 있으면
      추천값·설명 규칙과 대조한다. 결과는 <PL>_MATCODE_CHECK.xlsx 로 저장하며 REVIEW 행만 사람이 확인하면 된다.

등록 스크립트에서 직접 쓸 때는 Gate(conn).suggest(desc) / Gate(conn).review(desc, code) 를 사용한다.
"""
from copy import copy
import os, re, sys, argparse
from collections import defaultdict
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matcode_rules import DN_INCH, check, item_prefix, matl_family, size_code, rating_matches, sched_tokens, normalize_desc

DDL = """
create table if not exists public.matcode_alias (
    norm_desc   text primary key,
    mat_code    text not null,
    sample_desc text,
    source      text,
    n_rows      integer,
    updated_at  timestamptz default now()
);
alter table public.matcode_alias enable row level security;
"""


class Gate:
    def __init__(self, conn):
        self.conn = conn
        c = conn.cursor()
        c.execute("select mat_code from matcode_master")
        self.master = {r[0].strip() for r in c.fetchall() if r[0]}
        c.execute("select to_regclass('public.matcode_alias')")
        self.alias = {}
        if c.fetchone()[0]:
            c.execute("select norm_desc, mat_code from public.matcode_alias")
            self.alias = dict(c.fetchall())

    def suggest(self, desc):
        """(추천 MatCode 또는 None, 근거, 후보 목록)."""
        key = normalize_desc(desc)
        if key in self.alias:
            return self.alias[key], 'alias', [self.alias[key]]
        item, matl = item_prefix(desc), matl_family(desc)
        if item in ('GSKT', 'STB'):
            return self._suggest_special(item, desc)
        size = size_code(item, desc) if item else None
        if not (item and matl and size):
            return None, 'unparsed', []
        cands = sorted(m for m in self.master if m.startswith(f'{item}-{matl}-{size}-'))
        if len(cands) > 1:   # 같은 품목·재질·사이즈가 여러 개면 Rating으로 좁힘(표기 완전일치 우선, 그다음 동등 관례)
            st = sched_tokens(desc)
            exact = [m for m in cands if st and m.split('-')[3] == (st[0] if item not in ('FLN', 'FLB') else next((t for t in st if t.startswith('C')), None))]
            narrowed = exact or [m for m in cands if rating_matches(item, matl, size, m.split('-')[3], desc)]
            cands = narrowed or cands
        if len(cands) > 1 and item in ('FLN', 'FLB'):   # 플랜지 면 형식은 설명에 RF/FF 표기가 있을 때만 결정
            face = re.search(r'(?:WN|SO|BL)?(RF|FF)\b', desc.upper())
            if face: cands = [m for m in cands if m.endswith('-' + face.group(1))] or cands
        if len(cands) == 1:
            return cands[0], 'rule', cands
        return None, ('ambiguous' if cands else 'no master code'), cands or [f'{item}-{matl}-{size}-?']

    def _suggest_special(self, item, desc):
        """GSKT-SW{304|316}-{inch}"-CLxxx / STB-A193-{grade}-{finish}-{dia}x{len} 형식 추천(마스터에 있는 코드만)."""
        d = desc.upper()
        if item == 'GSKT':
            fam = '316' if '316' in d else ('304' if '304' in d else None)
            dn = re.search(r'DN\s?(\d+)', d); cl = re.search(r'CL\s?(\d+)', d)
            if not (fam and dn and cl and int(dn.group(1)) in DN_INCH):
                return None, 'unparsed', []
            inch = DN_INCH[int(dn.group(1))]
            txt = {0.5: '1/2', 0.75: '3/4', 1.25: '1-1/4', 1.5: '1-1/2', 2.5: '2-1/2', 3.5: '3-1/2'}.get(inch, str(int(inch)) if inch == int(inch) else str(inch))
            code = f'GSKT-SW{fam}-{txt}"-CL{cl.group(1)}'
            return (code, 'rule', [code]) if code in self.master else (None, 'no master code', [code])
        g = re.search(r'A193-?(B\d+M?)', d)
        m = re.search(r'(\d+(?:[ -]\d+/\d+)?|\d+/\d+)"\s*X\s*(\d+)\s*L?', d)
        if not (g and m):
            return None, 'unparsed', []
        dia = m.group(1).replace(' ', '-')
        cands = sorted(c for c in self.master if c.startswith(f'STB-A193-{g.group(1)}-') and c.endswith(f'-{dia}"x{m.group(2)}'))
        if len(cands) == 1:
            return cands[0], 'rule', cands
        return None, ('ambiguous' if cands else 'no master code'), cands or [f'STB-A193-{g.group(1)}-?-{dia}"x{m.group(2)}']

    def review(self, desc, code=None):
        """행 하나의 검증 결과 dict — status OK/REVIEW."""
        sug, how, cands = self.suggest(desc)
        final = (code or '').strip() or sug
        notes = []
        if code and sug and code.strip() != sug:
            notes.append(f'given {code.strip()} ≠ suggested {sug} ({how})')
        if not final:
            notes.append(f'no MatCode ({how}): {", ".join(cands[:5])}')
        else:
            notes += [f'{k}: {d}' for k, d in check(final, desc)]
            fmt_ok = final.split('-')[0] in ('GSKT', 'STB') or len(final.split('-')) >= 5
            if fmt_ok and final not in self.master:
                notes.append('not in matcode_master (new code needed)')
        return {'suggested': sug, 'basis': how, 'final': final, 'status': 'OK' if not notes else 'REVIEW', 'notes': ' / '.join(notes)}


def connect():
    load_dotenv('.env')
    return psycopg2.connect(os.environ['SUPABASE_DB_URL'])


def learn(conn):
    """bom/receiving의 확정 (설명, MatCode) 쌍을 대응표로 반영 — 같은 설명에 코드가 둘 이상이면 충돌로 제외."""
    c = conn.cursor()
    c.execute(DDL)
    pairs = defaultdict(lambda: defaultdict(int)); sample = {}
    for tbl in ('receiving', 'bom'):
        c.execute(f"select full_description, mat_code, count(*) from public.{tbl} "
                  f"where mat_code is not null and coalesce(full_description,'') <> '' group by 1, 2")
        for desc, code, n in c.fetchall():
            code = code.strip()
            if len(code.split('-')) < 3: continue      # Insulation Kit 등 MatCode 형식이 아닌 값 제외
            key = normalize_desc(desc)
            pairs[key][code] += n; sample.setdefault(key, (desc, tbl))
    conflicts = {k: dict(v) for k, v in pairs.items() if len(v) > 1}
    rows = [(k, next(iter(v)), sample[k][0], sample[k][1], sum(v.values())) for k, v in pairs.items() if len(v) == 1]
    c.execute("delete from public.matcode_alias where source in ('receiving', 'bom')")
    # 행별 왕복(executemany)은 원격 DB에서 수 분 걸려 한 번에 묶어 전송
    execute_values(c, """insert into public.matcode_alias (norm_desc, mat_code, sample_desc, source, n_rows)
                     values %s
                     on conflict (norm_desc) do update set mat_code = excluded.mat_code, sample_desc = excluded.sample_desc,
                         source = excluded.source, n_rows = excluded.n_rows, updated_at = now()""", rows, page_size=1000)
    conn.commit()
    print(f'alias learned: {len(rows)}  conflicts (excluded): {len(conflicts)}')
    for k, v in sorted(conflicts.items()):
        print(f'  CONFLICT {sample[k][0][:80]!r} -> {v}')
    return conflicts


def apply_default_style(wb):
    """Excel 기본 서식(맑은 고딕 10, 가로·세로 가운데 정렬). 굵게·글자색·줄 바꿈은 그대로 둔다."""
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                font, align = copy(cell.font), copy(cell.alignment)
                font.name, font.sz, font.scheme = "맑은 고딕", 10, None
                align.horizontal, align.vertical = "center", "center"
                cell.font, cell.alignment = font, align


def check_file(conn, path, sheet=None, desc_col='Description', code_col=None, header_row=1):
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import Font, PatternFill
    ws = load_workbook(path, read_only=True, data_only=True)[sheet] if sheet else load_workbook(path, read_only=True, data_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h or '').strip() for h in rows[header_row - 1]]
    find = lambda name: next((i for i, h in enumerate(hdr) if h.upper() == name.upper()), None)
    di = find(desc_col)
    if di is None:
        sys.exit(f'Description column "{desc_col}" not found. Headers: {hdr}')
    ci = find(code_col) if code_col else None
    gate = Gate(conn)
    out = Workbook(); o = out.active; o.title = 'MatCode Check'
    o.append(['Row', 'Description', 'Given MatCode', 'Suggested', 'Basis', 'Final MatCode', 'Status', 'Notes'])
    for cell in o[1]: cell.font = Font(bold=True, color='FFFFFF'); cell.fill = PatternFill('solid', fgColor='1F4E78')
    red = PatternFill('solid', fgColor='FDE2E1'); n_ok = n_rev = 0
    for i, r in enumerate(rows[header_row:], start=header_row + 1):
        desc = str(r[di] or '').strip() if di < len(r) else ''
        if not desc: continue
        given = str(r[ci] or '').strip() if ci is not None and ci < len(r) else ''
        res = gate.review(desc, given)
        o.append([i, desc, given, res['suggested'], res['basis'], res['final'], res['status'], res['notes']])
        if res['status'] == 'REVIEW':
            n_rev += 1
            for cell in o[o.max_row]: cell.fill = red
        else:
            n_ok += 1
    for col, w in zip('ABCDEFGH', [6, 60, 28, 28, 14, 28, 9, 70]): o.column_dimensions[col].width = w
    dst = re.sub(r'\.xlsx?$', '', path, flags=re.I) + '_MATCODE_CHECK.xlsx'
    apply_default_style(out)
    out.save(dst)
    print(f'OK {n_ok}  REVIEW {n_rev}  -> {dst}')
    return dst


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('learn')
    ck = sub.add_parser('check'); ck.add_argument('path'); ck.add_argument('--sheet'); ck.add_argument('--desc-col', default='Description')
    ck.add_argument('--code-col'); ck.add_argument('--header-row', type=int, default=1)
    a = ap.parse_args()
    conn = connect()
    if a.cmd == 'learn':
        learn(conn)
    else:
        check_file(conn, a.path, a.sheet, a.desc_col, a.code_col, a.header_row)
