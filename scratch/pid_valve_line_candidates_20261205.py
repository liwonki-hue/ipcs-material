# P&ID(ipcs-drawing pid_master) 글자 레이어에서 밸브 Tag 위치를 찾고, 주변의 같은 사이즈 Line No와 그 Line의 ISO 시트를 후보로 뽑는 스크립트 (DB 쓰기 없음)
# 실행: python scratch/pid_valve_line_candidates_20261205.py <P&ID 작업폴더(pid_master.json, pdf/)> <Valve 작업폴더(iso_latest.json)>
import pymupdf, re, json, math, collections, sys
sys.stdout.reconfigure(encoding='utf-8')
P, V = sys.argv[1], sys.argv[2]
rows = json.load(open(f'{P}/pid_master.json', encoding='utf-8'))
TYPES = {'MV','MOV','PCV','TCV','PV','PSV','FCV','LCV','NV','CV','HV','SV','XV','TV','LV','FV','BDV','SDV','PRV','RV','CHV','DV','SOV'}
LINE = re.compile(r'(\d+(?:\.\d+)?)"-([A-Z0-9]+)-(B\d)-(\d{2})/(\d{3}[A-Z]?)')
out = []
for r in rows:
    d = pymupdf.open(f"{P}/pdf/{r['drawing_no']}.pdf")
    um = re.match(r'CCP-P?W-B(\d)', r['drawing_no']); unit = f'B{um.group(1)}' if um else None
    for pno, pg in enumerate(d):
        w = [(x[0], x[1], x[2], x[3], x[4].strip()) for x in pg.get_text('words')]
        c = lambda x: ((x[0]+x[2])/2, (x[1]+x[3])/2)
        lines = [(c(x), LINE.search(x[4])) for x in w if LINE.search(x[4])]
        valves = []
        for i, x in enumerate(w):
            t = x[4]
            m = re.fullmatch(r'(B\d)-([A-Z]+)-(\d{5}[A-Z]?)', t)
            if m: valves.append((m.group(0), c(x), 'full')); continue
            m = re.fullmatch(r'(B\d)-([A-Z]+)-?', t)
            if m:
                cx, cy = c(x)
                cand = [(math.hypot(c(y)[0]-cx, c(y)[1]-cy), y) for y in w if re.fullmatch(r'-?\d{5}[A-Z]?', y[4])]
                cand = [q for q in cand if q[0] < 30]
                if cand:   # 가로·세로(회전) 글자 모두: 가장 가까운 '-숫자' 토큰과 결합
                    y = min(cand, key=lambda q: q[0])[1]
                    valves.append((t.rstrip('-') + '-' + y[4].lstrip('-'), (cx, cy), 'split'))
                continue
            if t in TYPES and unit:
                cx, cy = c(x)
                best = None
                for y in w:
                    if re.fullmatch(r'\d{5}[A-Z]?', y[4]):
                        dx, dy = c(y)[0]-cx, c(y)[1]-cy
                        if abs(dx) < 15 and 0 < dy < 22 or (abs(dy) < 4 and 0 < y[0]-x[2] < 8):
                            dd = math.hypot(dx, dy)
                            if best is None or dd < best[0]: best = (dd, y)
                if best: valves.append((f'{unit}-{t}-{best[1][4]}', ((cx+c(best[1])[0])/2, (cy+c(best[1])[1])/2), 'bubble'))
        for tag, (vx, vy), kind in valves:
            ds = sorted((math.hypot(lx-vx, ly-vy), lm.group(0)) for (lx, ly), lm in lines)
            out.append(dict(pid=r['drawing_no'], system=r['system'], page=pno+1, tag=tag, kind=kind, x=round(vx), y=round(vy),
                            near=[(round(a), b) for a, b in ds[:20]]))
json.dump(out, open(f'{P}/pid_valves.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(len(out), collections.Counter(o['kind'] for o in out), len({o['tag'] for o in out}))
print(collections.Counter(o['system'] for o in out))

# --- 후보 만들기: Tag 주변 80pt 안, 밸브 사이즈와 같은 사이즈의 Line 상위 3개 → 그 Line의 ISO 시트 ---
# (검증: OCR로 확정된 Tag 기준 정답 Line이 후보 3개 안에 든 비율 74%, 평균 ISO 3.2장)
import os, psycopg2
from dotenv import load_dotenv
load_dotenv('.env')
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); cur = conn.cursor()
cur.execute("select tag, max(size) from public.receiving where category = 'Valve' and tag is not null group by tag")
size = dict(cur.fetchall()); conn.close()
iso = json.load(open(f'{V}/iso_latest.json', encoding='utf-8'))
def core(l):
    m = re.search(r'([A-Z0-9]+)-(B\d)-(\d{2})/(\d{3})', re.sub(r'\s', '', (l or '').upper())); return m.groups() if m else None
def fsz(s):
    m = re.match(r'\s*(\d+(?:\.\d+)?)', s or ''); return float(m.group(1)) if m else None
iso_by_line = collections.defaultdict(list)
for d_ in iso:
    if core(d_['line_no']): iso_by_line[core(d_['line_no'])].append(d_['drawing_no'])
link = {r['drawing_no']: r['file_link'] for r in rows}
by_tag = collections.defaultdict(list)
for o in out: by_tag[o['tag']].append(o)
cand = {}
for tag in size:
    hits, b2 = by_tag.get(tag), False
    if not hits and tag[:2] == 'B2':   # B2 P&ID가 따로 없으면 B1 도면에서 같은 번호를 찾아 B2로 변환
        hits, b2 = by_tag.get('B1' + tag[2:]), True
    if not hits: continue
    vs = fsz(size[tag]); near = []
    for h in hits:
        for dist, l in h['near']:
            if dist <= 80 and (vs is None or fsz(l) == vs):
                near.append((dist, re.sub(r'-B1-', '-B2-', l) if b2 else l))
    near.sort(); lines = list(dict.fromkeys(l for _, l in near))[:3]
    h = hits[0]
    cand[tag] = dict(pid=h['pid'], page=h['page'], pid_link=f"{link[h['pid']]}#page={h['page']}", via_b1=b2, lines=lines,
                     isos=[i for l in lines for i in sorted(iso_by_line.get(core(l), []))])
json.dump(cand, open(f'{P}/pid_candidates.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('received tags on P&ID', len(cand), 'with size-matched lines', sum(1 for v in cand.values() if v['lines']))
for t in ('B1-MOV-26004', 'B0-MOV-35001'): print(t, cand.get(t))
