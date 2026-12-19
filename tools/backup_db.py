# 공용 DB의 표 데이터와 함수·뷰 정의를 PC에 백업하는 도구 (읽기 전용)
"""
사용법:  python tools/backup_db.py
.env의 SUPABASE_DB_URL을 읽어 상위 폴더의 ipcs-db-backup-YYYYMMDD 에 저장한다.
"""
import datetime, gzip, os
import psycopg2
from dotenv import dotenv_values

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMAS = ('public', 'construction', 'pms', 'drawing', 'material')


def main():
    out = os.path.join(os.path.dirname(ROOT), f'ipcs-db-backup-{datetime.date.today():%Y%m%d}')
    os.makedirs(out, exist_ok=True)
    conn = psycopg2.connect(dotenv_values(os.path.join(ROOT, '.env'))['SUPABASE_DB_URL'])
    conn.set_session(isolation_level='REPEATABLE READ', readonly=True)
    cur = conn.cursor()
    cur.execute("set local search_path = ''")
    cur.execute("select format('%%I.%%I', n.nspname, c.relname), n.nspname || '.' || c.relname from pg_class c "
                "join pg_namespace n on n.oid = c.relnamespace where c.relkind = 'r' and n.nspname in %s order by 2", (SCHEMAS,))
    rows = 0
    tables = cur.fetchall()
    for quoted, name in tables:
        with gzip.open(os.path.join(out, name + '.csv.gz'), 'wb') as f:
            cur.copy_expert(f'copy (select * from {quoted}) to stdout with (format csv, header)', f)
        rows += cur.rowcount
    cur.execute("select pg_get_functiondef(p.oid) || ';' from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
                "where n.nspname in %s", (SCHEMAS,))
    defs = [r[0] for r in cur.fetchall()]
    cur.execute("select '-- ' || n.nspname || '.' || c.relname || chr(10) || pg_get_viewdef(c.oid) from pg_class c "
                "join pg_namespace n on n.oid = c.relnamespace where c.relkind in ('v', 'm') and n.nspname in %s", (SCHEMAS,))
    defs += [r[0] for r in cur.fetchall()]
    with open(os.path.join(out, 'functions_views.sql'), 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(defs))
    print(f'{len(tables)} tables, {rows} rows -> {out}')


if __name__ == '__main__':
    main()
