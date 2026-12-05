# 전체 MatCode(bom/receiving/matcode_master)를 실제 자재 설명(Description)과 세그먼트별로 대조하는 감사 스크립트 (읽기 전용)
import os, re, sys, json, psycopg2
from collections import defaultdict, Counter
from dotenv import load_dotenv
sys.stdout.reconfigure(encoding='utf-8')
load_dotenv('.env')
c = psycopg2.connect(os.environ['SUPABASE_DB_URL']).cursor()

DN_INCH = {15:.5,20:.75,25:1,32:1.25,40:1.5,50:2,65:2.5,80:3,90:3.5,100:4,125:5,150:6,200:8,250:10,300:12,350:14,
           400:16,450:18,500:20,550:22,600:24,650:26,700:28,750:30,800:32,850:34,900:36,1000:40,1050:42,1200:48}
def dcode(dn): return f"D{int(round(DN_INCH[dn]*10)):03d}" if dn in DN_INCH else None

# 규격 → MATL 세그먼트 (재질 계열)
def matl_family(d):
    d = d.upper().replace('SA-', 'A').replace('SA', 'A') if False else d.upper()
    d = re.sub(r'\bSA[- ]?(\d)', r'A\1', d)
    if re.search(r'316L', d): return 'S16L'
    if re.search(r'304L', d): return 'S04L'
    if re.search(r'316', d): return 'SS16'
    if re.search(r'304', d): return 'SS04'
    if re.search(r'\b(P|WP|F)91\b|WP91|F91|P91', d): return 'AS91'
    if re.search(r'\b(P|WP|F)22\b|WP22|F22|P22', d): return 'AS22'
    if re.search(r'\b(P|WP|F)11\b|WP11|F11|P11', d): return 'AS11'
    if re.search(r'WPC\b', d): return 'CSWC'
    if re.search(r'A53-?B', d): return 'A53B'          # A53-B 용접관 전용 세그먼트(프로젝트 관례)
    if re.search(r'A672-?B60', d): return 'CSB6'       # A672-B60 대구경 용접관 전용 세그먼트
    if re.search(r'A106|API ?5L', d): return 'CS06'
    if re.search(r'A105|WPBW?\b|A234-WPB', d): return 'CS05'
    return None

def item_prefix(d):
    d = d.upper()
    rules = [('GASKET','GSKT'),('STUD BOLT','STB'),('BLIND','FLB'),('FLANGE','FLN'),
             ('SWAGE.*ECC','SWE'),('SWAGE','SWC'),('NIPPLE','PIN'),('REDUCER.*ECC|RED.*ECC','RDE'),('REDUCER|RED-CON|RED CON','RDC'),
             ('TEE-RED|TEE RED|REDUCING TEE|RED.* TEE','TER'),('TEE','TEE'),('LATERAL','LAT'),
             ('ELBOW 30D','EL4L'),('ELBOW[^,]*(?<![0-9])45 ?D','EL4L'),('ELBOW SR|SR 90|SHORT','EL9S'),('ELBOW','EL9L'),('CAP','CAP'),
             ('COUPLING-HALF|HALF COUPLING|COUPLING HALF','CPH'),('COUPLING','CPF'),('WELDOLET','WOL'),('SOCKOLET','SOL'),
             ('PIPE WELDED|PIPE EFW|PIPE ERW|WELDED PIPE|EFW|ERW|A53-?B|A672','PIW'),('PIPE','PIS')]
    for pat, pre in rules:
        if re.search(pat, d): return pre
    return None

def sched_tokens(d):
    d = d.upper()
    out = []
    for m in re.finditer(r'\bCL\s?(\d{3,4})\b|#\s?(\d{3,4})\b|\bS-?(\d{2,3}S?)\b|\bSCH\s?(\d{2,3}S?)\b|\b(STD|XXS|XS)\b', d):
        if m.group(1) or m.group(2):
            v = int(m.group(1) or m.group(2)); out.append({3000:'C3K',6000:'C6K',9000:'C9K'}.get(v, f'C{v}'))
        else: out.append('S' + (m.group(3) or m.group(4)) if (m.group(3) or m.group(4)) else m.group(5))
    return out

def parse(mc):
    p = mc.split('-')
    return p

rows = []
for tbl, sql in [('bom', "select mat_code, full_description, count(*), sum(qty) from bom where mat_code is not null group by 1,2"),
                 ('receiving', "select mat_code, full_description, count(*), sum(qty) from receiving where mat_code is not null group by 1,2")]:
    c.execute(sql)
    for mc, desc, n, qty in c.fetchall(): rows.append((tbl, mc.strip(), desc or '', n, float(qty or 0)))
c.execute("select mat_code, item_desc, matl_desc, size1, size2, class_desc, et_desc from matcode_master")
master = {r[0].strip(): r for r in c.fetchall()}

issues = []
def flag(r, kind, detail): issues.append({'table': r[0], 'mat_code': r[1], 'description': r[2], 'rows': r[3], 'qty': r[4], 'check': kind, 'detail': detail})

for r in rows:
    tbl, mc, desc, n, qty = r
    p = mc.split('-'); pre = p[0]
    if pre in ('GSKT', 'STB'):
        # 특수 포맷: GSKT-{SW304|SW316}-{inch}"-CLxxx / STB-{spec}-{grade}-{finish}-{dia}x{len}
        if pre == 'GSKT':
            fam = '316' if '316' in desc else ('304' if '304' in desc else None)
            if fam and fam not in p[1]: flag(r, 'MATL', f'desc {fam} vs code {p[1]}')
            cl = re.search(r'CL\s?(\d+)', desc.upper())
            if cl and not mc.upper().endswith(f'CL{cl.group(1)}'): flag(r, 'RATING', f'desc CL{cl.group(1)}')
            dn = re.search(r'DN\s?(\d+)', desc.upper())
            if dn and int(dn.group(1)) in DN_INCH:
                inch = DN_INCH[int(dn.group(1))]
                txt = {0.5:'1/2',0.75:'3/4',1.25:'1-1/4',1.5:'1-1/2',2.5:'2-1/2',3.5:'3-1/2'}.get(inch, str(int(inch)) if inch == int(inch) else str(inch))
                if f'-{txt}"' not in mc: flag(r, 'SIZE', f'desc DN{dn.group(1)}={txt}"')
        else:
            g = re.search(r'A193-?(B\d+M?)', desc.upper())
            if g and f'-{g.group(1)}-' not in mc.upper(): flag(r, 'MATL', f'desc A193-{g.group(1)}')
            L = re.search(r'(\d+)\s*(MM|L)\b', desc.upper())
            if L and not re.search(rf'x{L.group(1)}$', mc, re.I): flag(r, 'SIZE', f'desc length {L.group(1)}')
        continue
    if len(p) < 5 or not re.match(r'^[A-Z0-9]+$', pre):
        flag(r, 'FORMAT', 'not ITEM-MATL-SIZE-RATING-ET'); continue
    item, matl, size, rating, et = p[0], p[1], p[2], p[3], p[4]
    ip = item_prefix(desc)
    if ip and ip != item and not (item == 'PIW' and ip == 'PIS' and 'WELD' in desc.upper()):
        flag(r, 'ITEM', f'desc→{ip}')
    mf = matl_family(desc)
    if mf and mf != matl and not (matl == 'CS05' and mf == 'CS06' and item == 'TR') and not ((matl, mf) in (('SS04','S04L'),('SS16','S16L'))):  # L-grade를 일반 grade 대용으로 인정(2026-12-05)
        flag(r, 'MATL', f'desc→{mf}')
    dns = [int(x) for x in re.findall(r'DN\s?(\d+)', desc.upper())]
    if item == 'CPH' and len(dns) == 2: dns = dns[1:]   # Half Coupling: 분기 사이즈만 코드화(관례)
    if len(dns) == 2 and dns[0] == dns[1]: dns = dns[:1]  # 설명 중복 표기
    exp = ''.join(dcode(d) or '?' for d in dns[:2])
    if dns and exp != size and not (len(dns) == 1 and size.startswith(exp)):
        flag(r, 'SIZE', f'desc DN{dns[:2]}→{exp}')
    st = sched_tokens(desc)
    if st:
        if item in ('FLN', 'FLB'):
            cls = [t for t in st if t.startswith('C')]
            if cls and cls[0] != rating: flag(r, 'RATING', f'desc→{cls[0]}')
        else:
            t = st[-1] if item == 'TR' else st[0]          # Transition Piece는 두 번째 Schedule을 코드화(관례)
            ss = matl in ('SS04', 'SS16', 'S04L', 'S16L')
            norm = lambda x: x[:-1] if ss and x.startswith('S') and x.endswith('S') else x   # 스테인리스 S40=S40S
            m = re.match(r'D(\d{3})', size); big = int(m.group(1)) / 10 if m else 0
            same = norm(t) == norm(rating) or ({t, rating} == {'STD', 'S40'} and big <= 10)  # ≤10" STD=S40 동일두께
            if item == 'TR' and rating in st: same = True     # TR은 BOM/Receiving 표기 순서가 달라 어느 쪽이든 인정
            if not same: flag(r, 'RATING', f'desc→{t}')
    # 끝단 규칙: 플랜지 RF/FF, 그 외 큰쪽 사이즈 ≤2" = SW/TH/PE, ≥2.5" = BW/BE
    if item not in ('FLN', 'FLB', 'TR', 'LAT'):
        m = re.match(r'D(\d{3})', size)
        if m:
            big = int(m.group(1)) / 10
            if big <= 2 and et in ('BW', 'BE'): flag(r, 'ET', f'{big}" small bore but {et}')
            if big >= 2.5 and et in ('SW', 'TH', 'PE'): flag(r, 'ET', f'{big}" large bore but {et}')
    if mc not in master: flag(r, 'MASTER', 'not in matcode_master')

# 같은 MatCode에 서로 다른 자재(재질계열/사이즈)가 섞였는지, 같은 자재가 여러 MatCode로 갈렸는지
by_code = defaultdict(set)
for tbl, mc, desc, n, qty in rows:
    if mc.split('-')[0] in ('GSKT', 'STB'): continue
    sig = (matl_family(desc), tuple(int(x) for x in re.findall(r'DN\s?(\d+)', desc.upper())[:2]), tuple(sched_tokens(desc)[:1]))
    by_code[mc].add(sig)
mixed = {k: v for k, v in by_code.items() if len({s for s in v if s[0] and s[1]}) > 1}

cnt = Counter(i['check'] for i in issues)
print('rows checked', len(rows), 'distinct codes', len({r[1] for r in rows}), 'master', len(master))
print('issues by check', dict(cnt))
print('codes with mixed material signatures', len(mixed))
json.dump({'issues': issues, 'mixed': {k: [list(map(str, s)) for s in v] for k, v in mixed.items()}}, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
