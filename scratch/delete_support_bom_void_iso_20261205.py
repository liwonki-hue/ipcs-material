# ipcs-drawing에서 VOID(삭제)된 ISO에 속한 support_bom 행을 백업 후 삭제 (사용자 지시 2026-12-05: VOID 반영을 Support BOM에도 적용)
import os, sys, datetime
import psycopg2
import pandas as pd
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv('.env')
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL'])
WHERE = """from public.support_bom s
where exists (select 1 from public.drawing_iso_snapshot d where d.drawing_no = s.iso_dwg_no and d.revision = 'VOID')"""

df = pd.read_sql(f'select s.* {WHERE} order by s.iso_dwg_no, s.support_tag', conn)
for col in df.select_dtypes(include=['datetimetz']).columns:  # Excel은 timezone 포함 일시 저장 불가
    df[col] = df[col].dt.tz_localize(None)
stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
path = f'scratch/BACKUP_support_bom_void_iso_{stamp}.xlsx'
df.to_excel(path, index=False)
print('backup', path, len(df), 'rows', df['iso_dwg_no'].nunique(), 'ISO')

with conn, conn.cursor() as c:
    c.execute('select count(*) from public.support_bom'); before = c.fetchone()[0]
    c.execute(f'delete from public.support_bom where id in (select s.id {WHERE})')
    deleted = c.rowcount
    assert deleted == len(df), (deleted, len(df))
    c.execute('select count(*) from public.support_bom'); after = c.fetchone()[0]
    c.execute(f'select count(*) {WHERE}'); left = c.fetchone()[0]
print('support_bom', before, '->', after, 'deleted', deleted, 'remaining VOID rows', left)
conn.close()
