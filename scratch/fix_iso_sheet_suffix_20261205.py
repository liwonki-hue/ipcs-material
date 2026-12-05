# BOM ISO 중 시트번호가 빠져 Joint Master와 매칭 안 되는 것 중, 해당 ISO 시트가 1장뿐인 경우 그 시트로 확정 (백업 후 반영)
import os, sys, re, datetime, psycopg2
from collections import defaultdict
from dotenv import load_dotenv
from openpyxl import Workbook
sys.stdout.reconfigure(encoding='utf-8'); load_dotenv('.env')
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); c = conn.cursor()
c.execute("select distinct iso_drawing from construction.joint_master where iso_drawing is not null"); jm = {r[0] for r in c.fetchall()}
sheets = defaultdict(list)
for j in jm:
    m = re.match(r'^(.*)-(\d+)$', j)
    if m: sheets[m.group(1)].append(j)
c.execute("select distinct iso_dwg_no from bom where coalesce(iso_dwg_no,'')<>''")
fix = {i: sheets[i][0] for (i,) in c.fetchall() if i not in jm and len(sheets.get(i, [])) == 1}
print('to fix', len(fix))
c.execute("select * from bom where iso_dwg_no = any(%s)", (list(fix),)); cols = [d[0] for d in c.description]; rows = c.fetchall()
wb = Workbook(); ws = wb.active; ws.append(cols)
for r in rows: ws.append([v if isinstance(v, (int, float, str)) or v is None else str(v) for v in r])
ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S'); bk = f'scratch/BACKUP_bom_iso_sheet_suffix_{ts}.xlsx'; wb.save(bk); print('backup', bk, len(rows))
n = 0
for old, new in fix.items():
    c.execute("update bom set iso_dwg_no=%s where iso_dwg_no=%s", (new, old)); n += c.rowcount
print('rows updated', n); assert n == len(rows)
conn.commit(); print('committed')
