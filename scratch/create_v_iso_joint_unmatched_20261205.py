# Data Check용 뷰 생성 — BOM ISO 중 Joint Master와 이름이 안 맞는 ISO(시트번호 후보 포함)와 ISO 없는 BOM 행을 카테고리별로 표시
import os, sys, psycopg2
from dotenv import load_dotenv
sys.stdout.reconfigure(encoding='utf-8'); load_dotenv('.env')
conn = psycopg2.connect(os.environ['SUPABASE_DB_URL']); c = conn.cursor()
c.execute("""
create or replace view public.v_iso_joint_unmatched as
with jm as (
    select distinct iso_drawing from construction.joint_master where iso_drawing is not null
), b as (
    select iso_dwg_no, string_agg(distinct category, ', ' order by category) as categories, count(*) as bom_rows
    from public.bom where coalesce(iso_dwg_no, '') <> '' group by iso_dwg_no
), un as (
    select b.* from b where not exists (select 1 from jm where jm.iso_drawing = b.iso_dwg_no)
)
select un.iso_dwg_no, un.categories, un.bom_rows,
       case when cand.list is not null then 'Missing sheet suffix' else 'Not in Joint Master' end as cause,
       cand.list as candidates
from un
left join lateral (
    -- 정규식 대신 문자열 비교: '{ISO}-{숫자}' 형태의 Joint Master 시트를 후보로 제시
    select string_agg(jm.iso_drawing, ', ' order by jm.iso_drawing) as list
    from jm
    where left(jm.iso_drawing, length(un.iso_dwg_no) + 1) = un.iso_dwg_no || '-'
      and substr(jm.iso_drawing, length(un.iso_dwg_no) + 2) ~ '^[0-9]+$'
) cand on true
union all
select '(No ISO Drawing)', category, count(*), 'No ISO Drawing in BOM', null
from public.bom where coalesce(iso_dwg_no, '') = '' group by category
""")
conn.commit()
c.execute("select cause, count(*), sum(bom_rows) from public.v_iso_joint_unmatched group by 1 order by 1")
print(c.fetchall())
