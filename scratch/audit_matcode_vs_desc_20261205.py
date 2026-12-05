# 전체 MatCode(bom/receiving/matcode_master)를 실제 자재 설명(Description)과 세그먼트별로 대조하는 감사 스크립트 (읽기 전용)
import os, re, sys, json, psycopg2
from collections import defaultdict, Counter
from dotenv import load_dotenv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from matcode_rules import check, matl_family, sched_tokens   # 판정 규칙은 tools/matcode_rules.py 공용
sys.stdout.reconfigure(encoding='utf-8')
load_dotenv('.env')
c = psycopg2.connect(os.environ['SUPABASE_DB_URL']).cursor()

rows = []
for tbl, sql in [('bom', "select mat_code, full_description, count(*), sum(qty) from bom where mat_code is not null group by 1,2"),
                 ('receiving', "select mat_code, full_description, count(*), sum(qty) from receiving where mat_code is not null group by 1,2")]:
    c.execute(sql)
    for mc, desc, n, qty in c.fetchall(): rows.append((tbl, mc.strip(), desc or '', n, float(qty or 0)))
c.execute("select mat_code, item_desc, matl_desc, size1, size2, class_desc, et_desc from matcode_master")
master = {r[0].strip(): r for r in c.fetchall()}

issues = []
for tbl, mc, desc, n, qty in rows:
    for kind, detail in check(mc, desc) + ([('MASTER', 'not in matcode_master')] if mc not in master and mc.split('-')[0] not in ('GSKT', 'STB') and len(mc.split('-')) >= 5 else []):
        issues.append({'table': tbl, 'mat_code': mc, 'description': desc, 'rows': n, 'qty': qty, 'check': kind, 'detail': detail})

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
