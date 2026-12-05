# 304L 엘보 입고분을 304 대용으로 인정해 BOM 코드(EL9L-SS04)로 합침 + 미사용 S04L 마스터 정리 (사용자 승인 2026-12-05)
import os, sys, psycopg2
from dotenv import load_dotenv
sys.stdout.reconfigure(encoding='utf-8'); load_dotenv('.env')
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); c = conn.cursor()
MAP = {15594: 'EL9L-SS04-D030-S10S-BW', 15592: 'EL9L-SS04-D060-S10S-BW'}
n = 0
for rid, code in MAP.items():
    c.execute("update receiving set mat_code=%s where id=%s and mat_code like 'EL9L-S04L-%%'", (code, rid)); n += c.rowcount
olds = ['EL9L-S04L-D030-S10S-BW', 'EL9L-S04L-D060-S10S-BW']
for t in ('bom', 'receiving', 'vendor', 'issued', 'issuance', 'expediting_log'):
    c.execute(f"select count(*) from {t} where mat_code = any(%s)", (olds,)); assert c.fetchone()[0] == 0, t
c.execute("delete from matcode_master where mat_code = any(%s)", (olds,)); d = c.rowcount
print('rec', n, 'master deleted', d); assert (n, d) == (2, 2)
conn.commit(); print('committed')
