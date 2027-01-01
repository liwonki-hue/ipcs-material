# DB 정합성과 과거 정정 사항 유지 여부를 검사하는 읽기 전용 스크립트 (BOM·PL 등록 후 실행)
import os, sys, psycopg2
from dotenv import dotenv_values
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
c = psycopg2.connect(dotenv_values(os.path.join(ROOT, '.env'))['SUPABASE_DB_URL'])
c.set_session(readonly=True, autocommit=True)
k = c.cursor()
fails = 0


def check(name, sql, limit=6, warn=False):
    """결과 행이 있으면 실패(warn=True는 확인 대상 표시만)."""
    global fails
    k.execute(sql)
    rows = k.fetchall()
    fails += bool(rows) and not warn
    print((('WARN' if warn else 'FAIL') if rows else 'ok  '), name, f'({len(rows)})' if rows else '')
    for r in rows[:limit]:
        print('       ', tuple(str(v) for v in r))


print('[화면 조회 상한]')
for name, sql, cap in [
    ('receiving', 'select count(*) from receiving', 10000 * 10),
    ('bom_agg', 'select count(*) from bom_agg', 10000),
    ('bom_desc', 'select count(*) from bom_desc', 10000),
    ('bom_detail tag', 'select count(*) from bom_detail where tag is not null', 10000),
    ('v_iso_install_status', 'select count(*) from v_iso_install_status', 9000),
    ('v_mat_install_qty', 'select count(*) from v_mat_install_qty', 5000),
    ('bom iso_check', "select count(*) from bom where category in ('Valve','Speciality') and iso_check is not null", 5000),
    ('material_substitution', 'select count(*) from material_substitution', 5000),
]:
    k.execute(sql)
    n = k.fetchone()[0]
    fails += n >= cap * 0.9
    print('FAIL' if n >= cap * 0.9 else 'ok  ', f'{name}: {n:,} / {cap:,}')

print('[불변식]')
check('Support 입고에 PKG 없음', 'select id from support_receiving where pkg is null or package_no is null')
check('Support 패키지 목록과 입고 합계 불일치', '''
    select coalesce(a.p, b.p), a.q, b.q from
    (select package_no p, sum(qty) q from support_receiving group by 1) a
    full join (select package_no p, sum(qty) q from support_packing_list group by 1) b on a.p=b.p
    where a.q is distinct from b.q''', limit=3, warn=True)   # Shipping 화면 수량. 2026-12-30에 상세 합계로 맞춤
check('Shipping 상태 없는 입고 PKG(receiving) — 화면은 입고로 계산', 'select distinct pkg_no from receiving r where not exists(select 1 from pl_updates p where p.pkg_no=r.pkg_no)', limit=3, warn=True)
check('Shipping 상태 없는 입고 PKG(support) — 화면은 입고로 계산', 'select distinct package_no from support_receiving r where not exists(select 1 from pl_updates p where p.pkg_no=r.package_no)', limit=3, warn=True)
check('Pipe 단위가 M이 아님', "select id,pkg_no,unit from receiving where category='Pipe' and unit is distinct from 'M'")
check('수량 0 이하', 'select id,pkg_no,qty from receiving where qty<=0 union all select id,package_no,qty from support_receiving where qty<=0')
check('Pipe/Fitting/Others 입고에 MatCode 없음', "select id,pkg_no,full_description from receiving where category in ('Pipe','Fitting','Others') and coalesce(mat_code,'') in ('','None') and coalesce(remark,'')<>'Steam Blowing' and pkg_no not like '%-WEL-%'")
check('MatCode 마스터에 없음(입고)', "select distinct mat_code from receiving where coalesce(mat_code,'') not in ('','None') and upper(trim(mat_code)) not in (select upper(trim(mat_code)) from matcode_master) and mat_code<>'Insulation Kit'")
check('MatCode 마스터에 없음(BOM)', "select distinct mat_code from bom where coalesce(mat_code,'') not in ('','None') and upper(trim(mat_code)) not in (select upper(trim(mat_code)) from matcode_master) and mat_code<>'Insulation Kit'")
check('Valve/Speciality에 MatCode 있음', "select tag,mat_code from bom where (category like 'Valve%' or category='Speciality') and coalesce(mat_code,'')<>''")
check('Valve/Speciality BOM Tag 중복', "select tag,count(*) from bom where category in ('Valve','Speciality','Valve By Vendor') group by 1 having count(*)>1")
# Tag 자재는 Tag당 1 EA가 원칙. 2 EA 이상이면 Packing List를 확인한다(B0-FJ-36005 사례). Spare 표시분은 예비품일 수 있어 표시만
tag_qty = r'''select tag, sum(qty), string_agg(distinct pkg_no, ',') from receiving
    where category in ('Valve','Speciality') and tag ~ '^B[0-2]-[A-Z]+-[0-9]{5}$' and remark is %s distinct from 'Spare'
    group by tag having sum(qty)>1 order by tag'''
check('Tag 자재 입고 2 EA 이상', tag_qty % '')
# B1·B2-SG-32007은 예비품 각 2 EA로 사용자 확인(2026-12-30)
check('Tag 자재 Spare 입고 2 EA 이상(미확인)', (tag_qty % 'not').replace('group by', "and tag not in ('B1-SG-32007','B2-SG-32007') group by"), warn=True)

print('[과거 정정 유지]')
lo = [f'B1-MV-524{n}' for n in (51, 52, 53, 65, 66, 67, 68)] + [f'B2-MV-524{n}' for n in (54, 55, 56, 65, 66, 67, 68)] + [f'B2-MV-525{n}' for n in (61, 62, 63, 64)]
check('LO 1" Ball 18개 CL150', f"select tag,full_description from bom where tag in ({','.join(map(repr, lo))}) and full_description not like '%CL150%'")
check('CL1500 밸브 입고 Rating', "select tag,rating from receiving where tag ~ '^B[12]-MV-3[01]41[45]$' and category='Valve' and rating is distinct from 'CL1500'")
check('A192-F91 오타', "select tag,full_description from receiving where full_description like '%A192-F91%' or mat2='A192-F91'")
check('BOM mat2 용접 W 접미', "select distinct mat2 from bom where mat2 ~ '(304L?W|316L?W|WPBW)$'")
check('Steam Blowing 표시인데 SS 배관·피팅', "select id,pkg_no,full_description from receiving where remark='Steam Blowing' and category in ('Pipe','Fitting') and mat1 ilike 'S%S%'")
check('임시자재 표시 불일치(Steam Blowing인데 Temporary 아님)', "select id,pkg_no,tag from receiving where remark='Steam Blowing' and purpose is distinct from 'Temporary'")
check('PL 0523 Rev.4 (19패키지 10,782 EA)', "select count(distinct package_no), sum(qty) from support_receiving where package_no like 'PGU-DE-0523%' having count(distinct package_no)<>19 or sum(qty)<>10782")
check('Valve 설계 Keep 반영(Pending Design 0건)', "select tag from bom where category='Valve Pending Design'")
check('0562 명판은 입고 수량 제외(Valve 344)', "select count(*) from receiving where doc_no='PGU-DE-0562' and category='Valve' and tag !~ '-ACC-' having count(*)<>344")
check('PL 0516 EJT-004 부속 12행 836 EA', "select count(*), sum(qty) from receiving where pkg_no='PGU-DE-0516-BOP-EJT-004' having count(*)<>12 or sum(qty)<>836")
check('PL 0558 Air Trap 5 EA (Spare 4 포함)', "select sum(qty) from receiving where doc_no='PGU-DE-0558' having sum(qty) is distinct from 5")
check('PL 072 MOV 30002·31002 재질 WCC', "select tag,mat2 from receiving where doc_no='PGU-DE-0072' and tag ~ '^B[12]-MOV-3[01]002[AB]$' and mat2 is distinct from 'A216-WCC'")
check('BOM 072 MOV 30002·31002 재질 WCC', "select tag,mat2 from bom where tag ~ '^B[12]-MOV-3[01]002[AB]$' and mat2 is distinct from 'A216-WCC'")
check('PL 0478 PIP-003 Spool 6건', "select count(*) from spool_receiving where pkg_no='PGU-DE-0478-BOP-PIP-003' having count(*)<>6")
check('0558 Air Trap 비고에 PL Tag 40056', "select id,remark from receiving where tag='B0-AT-40012' and remark is distinct from 'PL Tag: B0-AT-40056'")
check('B0-MOV-28021 입고·BOM CL300', "select 'receiving',rating from receiving where tag='B0-MOV-28021' and rating is distinct from 'CL300' union all select 'bom',full_description from bom where tag='B0-MOV-28021' and full_description not like '%CL300%'")
check('PL Tag 비고 75건 유지', r"select count(*) from receiving where remark like 'PL Tag: %' and tag not in ('B0-AT-40012','0454-BOP-VLV-021-SPARE-002') having count(*)<75")
check('PL 0504 Orifice Assembly 기준 1,186 EA', "select sum(qty) from receiving where doc_no='PGU-DE-0504' having sum(qty) is distinct from 1186")
check('입고 Rating 표기(C150·CL 3000 형태)', r"select id,pkg_no,rating from receiving where rating ~ '^(C[0-9]|CL )'")
check('NV 30203·30204 입고 3"', "select tag,size from receiving where tag ~ '^B[12]-NV-3[01]20[34]$' and size is distinct from '3\"'")
check('삭제 확정 Valve 35161·35162', "select tag from bom where tag in ('B0-MV-35161','B0-MV-35162')")
check('0562 본체 Retag B0-36432~35 → B1·B2', "select tag from receiving where tag ~ '^B0-MV-3643[2-5]$' union all select tag from receiving where category='Valve' and tag ~ '^B[12]-MV-3643[2-5]$' group by tag having count(*)>1")

print(f'\n실패 {fails}건')
sys.exit(1 if fails else 0)
