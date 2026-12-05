# ipcs-drawing에서 VOID(삭제)된 ISO의 BOM 행을 백업 후 삭제 (사용자 기준 2026-12-05: VOID 도면은 BOM에서도 삭제)
import os, sys, json, datetime, psycopg2
from dotenv import load_dotenv
from openpyxl import Workbook
sys.stdout.reconfigure(encoding='utf-8'); load_dotenv('.env')
void_in_bom = json.load(open(sys.argv[1]))['void_in_bom']   # void_check 결과(JSON)의 BOM 포함 VOID ISO 목록
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); c = conn.cursor()
c.execute("select * from bom where iso_dwg_no = any(%s)", (void_in_bom,)); cols = [d[0] for d in c.description]; rows = c.fetchall()
wb = Workbook(); ws = wb.active; ws.append(cols)
for r in rows: ws.append([v if isinstance(v, (int, float, str)) or v is None else str(v) for v in r])
bk = f"scratch/BACKUP_bom_void_iso_{datetime.datetime.now():%Y%m%d_%H%M%S}.xlsx"; wb.save(bk); print('backup', bk, len(rows))
for r in rows: print('  ', dict(zip(cols, r)).get('iso_dwg_no'), dict(zip(cols, r)).get('category'), dict(zip(cols, r)).get('mat_code') or dict(zip(cols, r)).get('tag'), dict(zip(cols, r)).get('qty'))
c.execute("delete from bom where iso_dwg_no = any(%s)", (void_in_bom,)); print('deleted', c.rowcount)
assert c.rowcount == len(rows)
conn.commit(); print('committed')
