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


DDL = r"""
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

create or replace view public.v_iso_drawing_bom_diff AS
 WITH dw AS (
         SELECT drawing_iso_snapshot.drawing_no,
            drawing_iso_snapshot.revision,
            drawing_iso_snapshot.line_no,
            drawing_iso_snapshot.system,
            drawing_iso_snapshot.bore,
            drawing_iso_snapshot.title,
            drawing_iso_snapshot.issued_date,
            drawing_iso_snapshot.synced_at
           FROM drawing_iso_snapshot
          WHERE COALESCE(drawing_iso_snapshot.revision, ''::text) <> 'VOID'::text
        ), b AS (
         SELECT bom.iso_dwg_no,
            string_agg(DISTINCT bom.category, ', '::text ORDER BY bom.category) AS categories,
            count(*) AS bom_rows
           FROM bom
          WHERE COALESCE(bom.iso_dwg_no, ''::text) <> ''::text
          GROUP BY bom.iso_dwg_no
        UNION ALL
         SELECT support_bom.iso_dwg_no,
            'Support'::text,
            count(*) AS count
           FROM support_bom
          WHERE COALESCE(support_bom.iso_dwg_no, ''::text) <> ''::text
          GROUP BY support_bom.iso_dwg_no
        ), bom_only AS (
         SELECT b.iso_dwg_no,
            b.categories,
            b.bom_rows
           FROM b
          WHERE NOT (EXISTS ( SELECT 1
                   FROM dw
                  WHERE dw.drawing_no = b.iso_dwg_no))
            AND NOT (b.iso_dwg_no LIKE '%(TEMP)' AND EXISTS ( SELECT 1
                   FROM dw
                  WHERE regexp_replace(dw.drawing_no, '-[0-9]+$', '') = replace(b.iso_dwg_no, '(TEMP)', '')
                     OR dw.drawing_no = replace(b.iso_dwg_no, '(TEMP)', '')))
        )
 SELECT 'BOM only'::text AS side,
    o.iso_dwg_no AS iso,
    o.categories AS category,
    o.bom_rows,
    v.revision,
    v.system,
    v.line_no,
        CASE
            WHEN v.drawing_no IS NOT NULL THEN 'VOID in Drawing DB (deleted drawing)'::text
            WHEN cand.list IS NOT NULL THEN 'Missing sheet suffix'::text
            ELSE 'Not in Drawing DB'::text
        END AS cause,
    cand.list AS candidates
   FROM bom_only o
     LEFT JOIN drawing_iso_snapshot v ON v.drawing_no = o.iso_dwg_no AND v.revision = 'VOID'::text
     LEFT JOIN LATERAL ( SELECT string_agg(dw.drawing_no, ', '::text ORDER BY dw.drawing_no) AS list
           FROM dw
          WHERE "left"(dw.drawing_no, length(o.iso_dwg_no) + 1) = (o.iso_dwg_no || '-'::text)
            AND substr(dw.drawing_no, length(o.iso_dwg_no) + 2) ~ '^[0-9]+$'::text) cand ON true
UNION ALL
 SELECT 'Drawing only'::text AS side,
    dw.drawing_no AS iso,
    NULL::text AS category,
    0 AS bom_rows,
    dw.revision,
    dw.system,
    dw.line_no,
        CASE
            WHEN (EXISTS ( SELECT 1
               FROM support_bom s
              WHERE s.iso_dwg_no = dw.drawing_no)) THEN 'Support BOM only (no piping BOM)'::text
            ELSE 'Not in BOM'::text
        END AS cause,
    NULL::text AS candidates
   FROM dw
  WHERE NOT (EXISTS ( SELECT 1
           FROM bom x
          WHERE x.iso_dwg_no = dw.drawing_no))
    -- Spool로 공급된 도면은 배관 자재가 BOM에 없는 것이 정상. 입고 ISO의 '(2OF5)'는 도면의 '-2' 시트
    AND NOT (EXISTS ( SELECT 1
           FROM spool_receiving sp
          WHERE regexp_replace(trim(sp.iso_dwg_no), '\(([0-9]+)OF[0-9]+\)$', '-\1') = dw.drawing_no));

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
