# ipcs-drawing ISO 최신 Revision 목록을 이 프로젝트 DB 스냅샷(drawing_iso_snapshot)으로 동기화하고 BOM↔도면 비교 뷰를 갱신하는 도구
"""
사용법:  python tools/sync_drawing_iso.py
- ipcs-drawing(별도 Supabase)은 읽기만 한다(drawing.dwg_iso, anon key). 이 프로젝트 쪽 쓰기는 .env의 SUPABASE_DB_URL.
- 도면이 추가/개정/VOID 되면 다시 실행한다(Data Check "ISO vs Drawing DB" 카드의 Synced 날짜로 최신 여부 확인).
"""
import os, sys, json, urllib.request, urllib.parse
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAWING_ENV = os.path.join(os.path.dirname(ROOT), 'ipcs-drawing', '.env')


def fetch_latest_drawings():
    env = {}
    for line in open(DRAWING_ENV, encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    url, key = env['SUPABASE_URL'].rstrip('/'), env['SUPABASE_KEY']
    headers = {'apikey': key, 'Authorization': f'Bearer {key}', 'Accept-Profile': 'drawing'}
    rows, off = [], 0
    while True:
        qs = urllib.parse.urlencode({'select': 'drawing_no,revision,line_no,system,bore,title,issued_date',
                                     'order': 'id.asc', 'limit': '1000', 'offset': str(off)})
        req = urllib.request.Request(f'{url}/rest/v1/dwg_iso?{qs}', headers=headers)
        chunk = json.loads(urllib.request.urlopen(req, timeout=60).read())
        rows += chunk
        if len(chunk) < 1000:
            break
        off += 1000
    # 도면별 최신 Revision만 (VOID도 그대로 보관 — 뷰에서 "삭제된 도면"으로 구분)
    latest = {}
    for r in rows:
        d = r['drawing_no']
        if d and (d not in latest or (r['revision'] or '') > (latest[d]['revision'] or '')):
            latest[d] = r
    return list(latest.values())


DDL = """
create table if not exists public.drawing_iso_snapshot (
    drawing_no  text primary key,
    revision    text,
    line_no     text,
    system      text,
    bore        text,
    title       text,
    issued_date date,
    synced_at   timestamptz not null default now()
);
alter table public.drawing_iso_snapshot enable row level security;  -- 정책 없음: 화면은 아래 뷰로만 조회

create or replace view public.v_iso_drawing_bom_diff as
with dw as (
    select * from public.drawing_iso_snapshot where coalesce(revision, '') <> 'VOID'
), b as (
    select iso_dwg_no, string_agg(distinct category, ', ' order by category) as categories, count(*) as bom_rows
    from public.bom where coalesce(iso_dwg_no, '') <> '' group by iso_dwg_no
    union all
    select iso_dwg_no, 'Support', count(*)
    from public.support_bom where coalesce(iso_dwg_no, '') <> '' group by iso_dwg_no
), bom_only as (
    select b.* from b where not exists (select 1 from dw where dw.drawing_no = b.iso_dwg_no)
)
select 'BOM only' as side, o.iso_dwg_no as iso, o.categories as category, o.bom_rows,
       v.revision, v.system, v.line_no,
       case when v.drawing_no is not null then 'VOID in Drawing DB (deleted drawing)'
            when cand.list is not null then 'Missing sheet suffix'
            else 'Not in Drawing DB' end as cause,
       cand.list as candidates
from bom_only o
left join public.drawing_iso_snapshot v on v.drawing_no = o.iso_dwg_no and v.revision = 'VOID'
left join lateral (
    -- '{ISO}-{숫자}' 형태의 도면 시트를 후보로 제시
    select string_agg(dw.drawing_no, ', ' order by dw.drawing_no) as list
    from dw
    where left(dw.drawing_no, length(o.iso_dwg_no) + 1) = o.iso_dwg_no || '-'
      and substr(dw.drawing_no, length(o.iso_dwg_no) + 2) ~ '^[0-9]+$'
) cand on true
union all
select 'Drawing only', dw.drawing_no, null, 0,
       dw.revision, dw.system, dw.line_no,
       case when exists (select 1 from public.support_bom s where s.iso_dwg_no = dw.drawing_no)
            then 'Support BOM only (no piping BOM)' else 'Not in BOM' end,
       null
from dw
where not exists (select 1 from public.bom x where x.iso_dwg_no = dw.drawing_no);

create or replace view public.v_drawing_iso_sync as
select max(synced_at) as synced_at, count(*) as drawings,
       count(*) filter (where revision = 'VOID') as void_drawings
from public.drawing_iso_snapshot;
"""


def main():
    drawings = fetch_latest_drawings()
    load_dotenv(os.path.join(ROOT, '.env'))
    conn = psycopg2.connect(os.environ['SUPABASE_DB_URL'])
    with conn, conn.cursor() as c:
        c.execute(DDL)
        c.execute('delete from public.drawing_iso_snapshot')
        execute_values(c, 'insert into public.drawing_iso_snapshot '
                          '(drawing_no, revision, line_no, system, bore, title, issued_date) values %s',
                       [(r['drawing_no'], r['revision'], r['line_no'], r['system'], r['bore'], r['title'],
                         r['issued_date'] or None) for r in drawings])
        c.execute('select side, cause, count(*) from public.v_iso_drawing_bom_diff group by 1, 2 order by 1, 2')
        print(f'synced {len(drawings)} drawings')
        for row in c.fetchall():
            print(' ', row)
    conn.close()


if __name__ == '__main__':
    main()
