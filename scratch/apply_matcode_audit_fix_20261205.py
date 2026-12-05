# MatCode 감사(2026-12-05) 불일치 12종을 백업 후 bom/receiving/matcode_master에 반영 (Insulation Kit 제외, 사용자 승인)
import os, sys, datetime, psycopg2
from dotenv import load_dotenv
from openpyxl import Workbook
sys.stdout.reconfigure(encoding='utf-8'); load_dotenv('.env')
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); c = conn.cursor()

REC = {  # receiving id → (새 코드, 새 rating 또는 None)
    15594: ('EL9L-S04L-D030-S10S-BW', None), 15592: ('EL9L-S04L-D060-S10S-BW', None),
    95: ('PIW-SS04-D040-S10S-BE', None), 806: ('RDC-CS05-D060D030-S40-BW', None),
    758: ('RDE-CS05-D140D060-STD-BW', 'SCH STD'), 759: ('RDE-CS05-D160D140-STD-BW', 'SCH STD'),
    791: ('TER-CS05-D120D060-STD-BW', 'SCH STD'), 792: ('TER-CS05-D140D120-STD-BW', 'SCH STD'),
    767: ('TER-CS05-D280D180-STD-BW', 'SCH STD'), 769: ('TER-CS05-D280D180-STD-BW', 'SCH STD'),
    873: ('WOL-CS05-D160D030-STD-BW', None)}
BOM = {'PIS-S04L-D060-S10S-BE': ('PIW-S04L-D060-S10S-BE', 'A312-TP304LW'), 'SWC-SS16-D010-S80-SW': ('SWC-SS16-D010D005-S80-SW', None)}
MASTER_RENAME = {  # 기존 코드 → (새 코드, 변경 필드)
    'PIS-S04L-D060-S10S-BE': ('PIW-S04L-D060-S10S-BE', {'item_desc': 'PIPE WELDED', 'matl_desc': 'A312-TP304LW'}),
    'SWC-SS16-D010-S80-SW': ('SWC-SS16-D010D005-S80-SW', {}),
    'RDE-CS05-D140D060-S40-BW': ('RDE-CS05-D140D060-STD-BW', {'class_desc': 'STD'}),
    'RDE-CS05-D160D140-S40-BW': ('RDE-CS05-D160D140-STD-BW', {'class_desc': 'STD'}),
    'TER-CS05-D120D060-S40-BW': ('TER-CS05-D120D060-STD-BW', {'class_desc': 'STD'}),
    'TER-CS05-D140D120-S40-BW': ('TER-CS05-D140D120-STD-BW', {'class_desc': 'STD'}),
    'TER-CS05-D280D180-S40-BW': ('TER-CS05-D280D180-STD-BW', {'class_desc': 'STD'}),
    'WOL-CS05-D180D030-STD-BW': ('WOL-CS05-D160D030-STD-BW', {'size1': '16" x 3"', 'size2': 'DN 400 x DN 80'})}
MASTER_NEW = [  # (코드, category, item, matl, size1, size2, class, et)
    ('EL9L-S04L-D030-S10S-BW', 'Fitting', 'ELBOW LR 90D', 'A403-WP304L', '3"', 'DN 80', 'S-10S', 'BW'),
    ('EL9L-S04L-D060-S10S-BW', 'Fitting', 'ELBOW LR 90D', 'A403-WP304LW', '6"', 'DN 150', 'S-10S', 'BW'),
    ('RDC-CS05-D060D030-S40-BW', 'Fitting', 'REDUCER-CON', 'A234-WPB', '6" x 3"', 'DN 150 x DN 80', 'S-40 x S-40', 'BW')]

# 백업
ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S'); wb = Workbook(); wb.remove(wb.active)
for name, sql, arg in [('receiving', 'select * from receiving where id = any(%s)', list(REC)),
                       ('bom', 'select * from bom where mat_code = any(%s)', list(BOM)),
                       ('matcode_master', 'select * from matcode_master where mat_code = any(%s)', list(MASTER_RENAME))]:
    c.execute(sql, (arg,)); ws = wb.create_sheet(name); ws.append([d[0] for d in c.description])
    for r in c.fetchall(): ws.append([str(v) if v is not None and not isinstance(v, (int, float, str)) else v for v in r])
bk = f'scratch/BACKUP_matcode_audit_fix_{ts}.xlsx'; wb.save(bk); print('backup', bk)

n = {}
for rid, (code, rating) in REC.items():
    c.execute("update receiving set mat_code=%s, rating=coalesce(%s, rating) where id=%s", (code, rating, rid)); n['rec'] = n.get('rec', 0) + c.rowcount
for old, (new, mat2) in BOM.items():
    c.execute("update bom set mat_code=%s, mat2=coalesce(%s, mat2) where mat_code=%s", (new, mat2, old)); n['bom'] = n.get('bom', 0) + c.rowcount
for old, (new, f) in MASTER_RENAME.items():
    sets = ', '.join([f'{k}=%s' for k in f] + ['mat_code=%s'])
    c.execute(f"update matcode_master set {sets} where mat_code=%s", (*f.values(), new, old)); n['master_ren'] = n.get('master_ren', 0) + c.rowcount
for row in MASTER_NEW:
    c.execute("""insert into matcode_master (id, mat_code, category, item_desc, matl_desc, size1, size2, class_desc, et_desc, created_at)
                 select gen_random_uuid(), %s,%s,%s,%s,%s,%s,%s,%s, now() where not exists (select 1 from matcode_master where mat_code=%s)""", (*row, row[0]))
    n['master_new'] = n.get('master_new', 0) + c.rowcount
print(n)
assert n == {'rec': 11, 'bom': 18, 'master_ren': 8, 'master_new': 3}, 'unexpected counts — rollback'
conn.commit(); print('committed')
