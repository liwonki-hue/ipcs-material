# Packing List / BOM 등록 규칙 (누적 정리, 2026-12-05 기준)

Packing List 또는 BOM 파일만 받아도 아래 규칙을 모두 적용해 DB에 등록한다. 새로 결정된 규칙은 이 문서에 추가한다.
모든 쓰기 작업은 **백업(xlsx) → 반영 → 건수 검증 → Data Check 카드 확인** 순서로 하고, 스크립트는 `scratch/`에 남긴다.
**등록·정정 뒤에는 `python tools/data_check.py`를 실행해 실패 0건을 확인한다(2026-12-29).** 새 정정 사항은 이 스크립트의 "과거 정정 유지"에도 추가한다. **Tag 자재는 Tag당 1 EA**이며, "Tag 자재 입고 2 EA 이상"이 실패하면 그대로 두지 말고 Packing List를 확인해 사용자에게 알린다(2026-12-30).

## 0. 공통
- DB 쓰기는 `.env`의 `SUPABASE_DB_URL`(psycopg2, 파라미터 바인딩). 정규식·백슬래시가 들어간 SQL은 `python -c`로 실행하지 말고 `.py` 파일로 실행.
- 판단이 필요한 값(플랜지 RF/FF, 신규 MatCode, 대체 자재)은 추정하지 말고 사용자 확인.

## 1. Packing List 등록
### 1-1. 공통
- 패키지 접두어로 카테고리 판별: `SUR`=Support, `EP`=Speciality(미태그 부속), `SBP`/`LBP`=Pipe·Fitting·Others, `VLV`=Valve.
- `receiving.doc_no`는 항상 `PGU-DE-XXXX` 전체 포맷, `pkg_no`도 원본 전체 포맷.
- `receiving.id`는 auto-increment가 아님 → `max(id)+1`부터 수동 채번.
- 등록 후 Shipping 화면에 패키지가 보이는지 확인(상태 입력은 사용자).

- **Steam Blowing 판정(2026-12-18)**: ipcs-drawing ISO 도면 중 System=`SB`가 Steam Blowing 도면이다. **SB 도면 BOM에 없는 배관·피팅은 영구자재로 등록**한다(도면 BOM은 `scratch/sb_compare.py`).
- **임시자재 Remark(2026-12-18)**: **Steam Blowing은 전부 CS이므로 SS(304/316/SUS) 자재는 Permanent로 두고 표시하지 않는다**(배관·Valve·Support·BOM 공통). Steam Blowing 자재는 `receiving.remark`·`support_receiving.remark`에 `Steam Blowing` 입력. 식별 근거 — Support: Supply List `SYSTEM=STEAM BLOWING` Tag와 `STEAM BLOWING BULK-n`, Valve: PL Tag `ST-BLOWING`, 배관: `PGU-DE-0630` 패키지는 **SS 자재를 제외한** 전량(사용자 확인, SS는 영구자재). 다른 배관 PL은 표시가 없으면 사용자 확인.
  - receiving의 임시자재는 `purpose='Temporary'`도 함께 입력(영구자재 집계에서 제외). `support_bom.remark`도 표시(Supply List와 대조, `scratch/steam_blowing_bom_mark.py`) — **Support BOM을 교체하면 다시 적용**. 집계는 Material Status의 Steam Blowing 탭. **Shortage/Surplus에는 넣지 않고 Steam Blowing 탭에서만 관리**(Report, Support Bulk 탭, 대시보드 `v_support_kpi`는 `remark IS NULL`만 집계).

### 1-2. Pipe / Fitting / Others (MatCode 매칭)
1. `python tools/matcode_gate.py check <PL.xlsx> --desc-col <설명열> [--code-col <코드열>]` → `<PL>_MATCODE_CHECK.xlsx`
2. REVIEW 행만 사용자 확인. 신규 코드는 `matcode_master`에 추가(마스터 규칙: `ITEM-MATL-SIZE-RATING-ET`, D코드=인치×10, 플랜지는 항상 Class, GSKT/STB 전용 포맷).
3. 등록 후 `python tools/matcode_gate.py learn`(대응표 `matcode_alias` 갱신).
- 플랜지 RF/FF: 설명에 표기 없으면 Supply List에서 Tag 조회(최신 배치 Tag가 파일에 있는지 먼저 확인), 없으면 사용자 확인.
- **Grade는 MatCode로 구분(2026-12-06)**: 304=SS04, 304L=S04L, 304H=S04H, 316=SS16, 316L=S16L, 316H=S16H. 설명에 L/H가 있으면 해당 grade 코드로 등록(일반 grade 코드로 합치지 않음 — 이전 "304L→304 대용 인정" 규칙 폐기). 제조방식 차이(F304/WP304, 용접 W 접미)는 같은 grade라 구분하지 않음. CS A106-B/C는 동일 취급(CS06). 새 코드는 `matcode_master`에도 추가.
- Insulation Kit은 MatCode 불필요 Set로 입고되므로 PL에 1로 적혀 있어도 수량은 BOM 수량으로 등록(2026-12-10).
- `rating` 열도 채움(예: `SCH 40`, `CL150`).
- **Pipe는 PL 수량이 EA(본수)여도 `qty = 본수 × 6`, `unit = 'M'`으로 등록(2026-12-10, 0609·0610 오등록 정정)**. 등록 후 `category='Pipe' and unit<>'M'`이 0건인지 확인.
- Pipe 사이즈는 설명만 믿지 않고 중량으로 검증(순중량 ÷ 본수 ÷ 6 = kg/m). 0610에서 DN 25가 "DN 250"으로 적혀 있었음(19.2kg/6m). 공급사 원장 시트(`5차`/`8차` 등)가 있으면 사이즈 열과 대조.

- **S-60 등 BOM에 없는 스케줄은 실물대로 별도 코드(2026-12-18 사용자 결정 변경)**: 파이프 중량으로 두께를 확인한 뒤 `…-S60-…` 코드를 만들어 등록(마스터에 추가). 같은 S-60 피팅도 동일, 플랜지는 Class 코드 유지. BOM의 STD/S-40 코드로 합치지 않음(대체 인정은 Substitution 화면).
- 플랜지 RF/FF는 PL 파일의 공급사 원장 시트(`9차` 등) `END TYPE` 열을 먼저 확인.

### 1-3. Valve / Speciality (Tag 매칭, MatCode 미생성)
- `mat_code`는 항상 NULL, Tag로만 BOM과 매칭.
- Tag 없는 부속품은 `{PKG NO}-ACC-{nnn}` 유니크 Tag, `parent_tag`=PKG NO.
- Speciality의 Tagged/Untagged 구분은 `parent_tag IS NULL` 기준.
- **Speciality 예비품·Vendor 공급분(2026-12-28)**: BOM에 넣지 않고 입고 행의 `remark`를 `Spare` 또는 `By Vendor`로 표시(8개 Tag). 해당 PL을 다시 등록하면 remark도 다시 넣는다.
- **Speciality BOM 기준 파일은 `Raw File/Speciality.xlsx`(2026-12-28 최종)**: BOM 교체 후 이 파일의 Tag·Line·ISO를 다시 적용한다(`scratch/speciality_20261228/load_speciality.py` 참고).
- Manual Valve PL의 `ST-BLOWING`처럼 개별 Tag가 없는 밸브 본체는 PL 표기를 그대로 tag·parent_tag에 사용(`-ACC-` 합성 금지 — 부속으로 분류됨).
- Shortage가 이상하면 Tag 오류보다 Packing List 누락부터 패키지 단위로 대조.

### 1-4. Support
- `support_receiving`과 함께 `support_packing_list`에 패키지당 1행(description, qty 합계, unit) 필수 — 빠지면 Shipping에서만 안 보임.
- 불변식: `support_receiving`의 모든 행은 pkg를 가짐(NULL이면 버그).
- `SB BULK-N` 같은 무태그 행: `system='BULK'`, `support_tag=NULL`, 원본 식별자는 `id_no`.
- System/ISO/Type은 Tag 문자열에서 파싱 불가 → ipcs-drawing `drawing.support_latest`와 Tag 매칭으로 채움.
- Bulk 자재는 Item+Matl+Size 텍스트 완전일치로 집계되므로 표기를 기존 BOM과 맞춤.
- Support BOM도 ipcs-drawing에서 VOID인 ISO에 속한 행은 제외(2026-12-05 적용, 23장/254행 삭제). 이미 입고된 Tag는 Surplus로 남음.

- Support PL의 System/ISO/Type/Item/Size는 `support_bom` 행에서 복사(`scratch/pl_support_register.py`). BOM은 ` / ` 뒤 부가표기(`W/4NUTS`, `H=100`)를 생략하고, BOM 선언 패키지와 실제 포장 패키지가 다를 수 있음(입고 package_no는 PL 값).
- `SPARE-n`은 BOM에 Tag로 등록돼 있으므로 입고도 같은 `support_tag`로 등록(PL에 Tag가 비어 있어도 BOM의 SPARE-n에 맞춤).
- **Part No(2026-12-28)**: PL에는 Part No가 없으므로 등록할 때 같은 Tag의 `support_bom`에서 품목·규격이 맞는 행의 `part_no`를 반드시 채운다. 비어 있으면 입고돼도 Shortage로 나온다. PL의 무태그 행이 Supply List에서 Tag에 지정돼 있으면 그 Tag로 나눠 등록.
- **선납 자재(2026-12-28)**: Supply List 항차번호가 `선납 자재`인 행은 부속 제작에 이미 사용돼 해당 Support와 함께 입고된 것이다. PL에 없어도 같은 Support의 패키지로 입고 등록하고 `size_or_type` 끝에 `/ PREPAID WK-n`을 붙인다.
- **Bulk 절단 형강(2026-12-28)**: 항차번호·Package No가 없는 Tag 행의 H-BEAM·CHANNEL·ANGLE·CLIP ANGLE은 Bulk 형강을 현장에서 잘라 쓰는 자재다. `support_bom.remark='Cut from Bulk'`로 표시해 Shortage에서 제외한다. **Support BOM을 교체하면 다시 적용**하고, 규격별 필요 길이와 Bulk 입고 길이를 비교해 Bulk가 없는 규격은 표시하지 않는다.

## 2. BOM 등록 (전체 교체)
- **ISO 유효성 기준: ipcs-control(Joint Master) 또는 ipcs-drawing(최신 Rev)에 있는 ISO가 정답.**
  - ipcs-drawing에서 최신 Rev가 **VOID인 도면은 삭제된 도면 → BOM에서 제외**.
  - ISO 이름은 시트번호(`-1`, `-2`…)까지 정확히 일치해야 함. 시트번호가 빠진 경우 해당 ISO의 시트가 1장뿐이면 그 시트로 확정, 여러 장이면 도면 OCR(Tag 정확일치)로 확정 — 라인번호만으로 추정 금지.
  - 두 곳 모두에 없는 ISO(예: `(TEMP)`)는 등록 전 목록으로 사용자 확인.
- **교체 시 이전 BOM에서 보정한 값 재적용**: Valve/Speciality Tag→ISO(도면 OCR 매칭 결과 `match_result.json`), Speciality 시트번호 보정. **검증 완료본 `Raw File/Valve/VALVE_SPECIALITY_ISO_REVIEW_20261205.xlsx`의 Approval=Y 행을 `scratch/apply_valve_iso_review_20261218.py`(ISO)와 `scratch/apply_valve_line_review_20261218.py`(Line No)로 반영. **System은 파일 값이 아니라 ipcs-drawing 도면 값**(`scratch/valve_system_from_drawing.py --apply`)**한다(가장 우선). 새 BOM 원본이 같은 오류를 갖고 있으면 그대로 다시 들어오므로 등록 스크립트에서 다시 적용.
- MatCode: Pipe/Fitting/Others는 `tools/matcode_gate.py`의 `Gate.review()`로 설명과 대조, Valve/Speciality는 NULL.
- mat1/mat2: mat1=재질등급(Pipe/Fitting: CS/SS/ALLOY, Others: S/S(304)/S/S(316)/HDG/ALLOY), mat2=실규격.
- **mat2의 용접(W) 접미사는 제거(2026-12-09)**: W는 Welding Type이지 재질 접미사가 아님 → `TP304W→TP304`, `WP304W→WP304`, `TP304LW→TP304L`, `WPBW→WPB`. 등록 시 mat2에 W를 붙이지 않는다(스크립트 `scratch/normalize_mat2_w_suffix_20261209.py`). CS(`WPBW→WPB`)도 동일하며, `bom.full_description`과 `matcode_master.matl_desc`도 같은 기준으로 W 없이 저장한다(`scratch/normalize_desc_w_suffix_20261209.py`). receiving 설명은 공급사 원문이라 그대로 둔다.
- 등록 전후로 `python tools/sync_drawing_iso.py` 실행(ipcs-drawing 최신 Rev 스냅샷 갱신) → Data Check "ISO vs Drawing DB"에서 BOM에만 있는 ISO(VOID·시트번호 누락·미등록)와 도면에만 있는 ISO 확인.
- 등록 후 확인: `v_iso_joint_unmatched`(Data Check "ISO vs Joint Master"), Material Status Shortage/Surplus 건수 변화, `bom_mat12_agg`(일반 뷰, 자동 반영).
- 기존 BOM은 반드시 전체 백업 후 교체.
- **0474 Valve 등급(2026-12-19)**: 원본 PL의 150# Tag는 BOM 원본에 CL600으로 되어 있어도 CL150(`B0-MV-44164`만 600#). BOM 교체 후 `scratch/fix_0474_rating_cl150_20261219.py`의 BOM 갱신 조건으로 다시 적용.
- **Valve PL 수량 검증(2026-12-19)**: 등록 후 문서별 원본 수량 합계와 DB 합계를 비교한다. 부속(볼트·명판)은 원본 수량 그대로, Tag 칸이 `SPARE`인 행도 모두 등록한다. 0562는 SPARE 본체 283개에 명판 Tag를 붙인 것으로 등록한다(2026-12-30 사용자 결정 B안). 명판 298 중 본체가 없는 11개는 Valve로 등록하지 않는다(B2-MV-26516~26518·31414·31415(CL1500), B2-MV-42407·42501~42505(CL600 F316)). 0562 Valve는 344개이며 명판 자체는 Accessory로 둔다. 어느 11개인지는 자료로 정할 수 없어 임의 지정한 것이므로 현장·규격 확인 후 바꿀 수 있다.

- **LO 1" Ball Valve 18개 등급(2026-12-21)**: `B1-MV-52451~453·465~468`, `B2-MV-52454~456·465~468·561~564`는 BOM 원본이 CL600이어도 CL150(ISO 상대 플랜지 CL150). BOM 교체 후 이 18개 Tag의 설명을 다시 CL150으로 정정.- **B1/B2-MV-32490 BOM 추가(2026-12-25 사용자 지시)**: 최신 Valve List(C01) RUSSIAN 시트에만 있는 Tag. BOM 원본에 없으면 BOM 교체 후 `scratch/add_bom_32490_20261225.py`로 다시 추가(System CCW, Line `1"-WD-B1/B2-32/490-GB1-PP`, GLOBE 1" A105 CL600 SW, ISO 도면 없음 → iso_check=R). 입고는 PL 0562의 32490 명판(12-25 재배정).
- **Valve 단조 변경(2026-12-21 승인)**: `B1/B2-MV-30104~30107, 30112, 30113, 31104~31107, 31112, 31113`은 A105, `B1/B2-MV-26101, 26439`는 A182-F91(제작사 Deviation). BOM 원본이 A216-WCB·A217-C12A여도 BOM 교체 후 `scratch/fix_valve_forged_20261221.py`의 BOM 갱신 조건으로 다시 적용.
- **072 MOV 재질 WCC(2027-01-01 사용자 지시)**: `B1/B2-MOV-30002A·B, 31002A·B`는 PL PGU-DE-072 기준 A216-WCC이다. BOM 기준 파일이 WCB여도 Valve BOM 교체 후 `scratch/pl_audit_20270101/fix_bom_wcc.py --apply`를 다시 실행한다.
- **0558 Air Trap Tag(2027-01-01)**: PL의 B0-AT-40056은 BOM·ISO의 B0-AT-40012로 등록하고 remark에 `PL Tag: B0-AT-40056`을 남긴다(2027-01-01 사용자 확정). 0558을 다시 등록하면 다시 넣는다.
- **B0-MOV-28021 CL300(2027-01-01 사용자 지시)**: PL PGU-DE-072의 설명·Rating 열은 300이다(150은 호칭경 DN150). BOM 기준 파일이 CL150이어도 Valve BOM 교체 후 `scratch/pl_audit_20270101/fix_28021_cl300.py`의 BOM 갱신 조건으로 다시 적용하고, 0072를 다시 등록하면 입고도 CL300으로 한다.
- **PL Tag 비고(2027-01-01)**: PL과 다른 Tag로 등록한 입고 행은 remark에 `PL Tag: 원래 표기`를 남긴다. 해당 패키지를 다시 등록하면 `python scratch/pl_audit_20270101/apply_pl_tag_remarks.py`(대상 `pl_tag_remarks.csv`)를 다시 실행한다.
- **PL 0504 Orifice는 Assembly 공급(2027-01-01 사용자 확정)**: PL의 Tag별 `ORIFICE PLATE`·`BODY` 행은 따로 등록하지 않고 본체 1 EA에 포함한다. PL 합계 1,248 EA와 DB 1,186 EA의 차이 62는 정상이며 누락이 아니다.
- **Rating 표기(2027-01-01)**: 입고 `rating`과 설명은 `CL150` 형태로 쓴다(`C150`, `CL 3000` 금지). PL 0391의 NV 30203·30204는 3"이다.
- **Valve BOM 기준 파일은 `Raw File/Valve/Report/Fixed BOP Valve List (261026).xlsx`(2026-12-28 DB 교체)**: 시트가 바뀌면 `scratch/valve_bom_20261228/load_valve.py`로 다시 등록(건수 assert와 백업 파일명 갱신). 위의 0474 CL150·LO Ball 18개·단조 변경은 이 파일에 이미 반영되어 있어 재적용 불필요. B1/B2-MV-32490은 옛 번호라 이 파일에 없으므로 다시 추가하지 않는다.
- **By Vendor·Steam Blowing Valve**: `bom.category`를 `Valve By Vendor` / `Valve Steam Blowing`, `qty`를 0으로 등록. qty를 1로 넣으면 ISO Readiness와 Overview가 틀어진다. Steam Blowing은 실제 구매하는 임시 자재이므로 화면에서는 행당 소요 1로 집계하고, 입고 행은 `purpose=Temporary`·`remark=Steam Blowing`으로 등록한다.
- **Spare를 Steam Blowing에 배정**: 해당 Spare 입고 행의 `remark`를 `Steam Blowing`, `purpose`를 `Temporary`로 바꾼다. Tag는 그대로 두며, SPARE VALVE 재고에서 자동으로 빠진다.
- **Pending Design Valve**: `bom.category`를 `Valve Pending Design`, `qty` 0으로 등록(`load_pending.py`). 설계 회신이 Keep이면 category `Valve`·qty 1로 바꾸고, Delete면 행을 삭제한다. 전체를 다시 등록할 때는 `load_valve.py` 전에 이 category를 먼저 정리해 Tag가 겹치지 않게 한다.
- **Speciality.xlsx를 다시 등록할 때**: 파일에는 2026-12-28 확인 답이 들어 있지 않다. 등록 뒤 `scratch/speciality_20261228/apply_answers.py`의 BOM 정정 6건(B1-ED-34001 Size, ISO·Line 5건)을 다시 적용한다. B1·B2-SP-33001·34001의 BOM 품명은 `STATIC MIXER`이다(2026-12-30, Eductor는 ED-34001뿐, 도면 CCP-XK00-P0ZEN-146109). RO BOM은 도면 CCP-XK00-P0ZEN-146106 4쪽을 기준으로 하며, B1-RO-26001·26002는 BA1, B2-RO-33001·33002는 GB1, B2-RO-33003은 FB1 Line이다. PGU-DE-0504의 B0-RO-48001·48002는 PL 표기 오류이며 Tag 46001·46002, CL150, 비고 `PL Tag Error: B0-RO-4800n`으로 등록한다. B1-SP-26491은 설계 확인 중이라 BOM에서 빼고 입고 비고 `Spare`로 둔다(2026-12-30). 0562·0542·0361·0505 패키지를 다시 등록하면 입고 Tag 22건도 `BACKUP_receiving_retag.csv`를 참고해 다시 바꾼다.
- **PL에 Tag가 있는 자재를 Spare로 전환(2026-12-30)**: 입고 행 `remark`에 `PL Tag: 원래 Tag`를 남긴다. 현재 해당 행은 0454-BOP-VLV-021-SPARE-002(`PL Tag: B0-MV-35142`) 하나이며 0454를 다시 등록하면 remark도 다시 넣는다.
- **0562 본체의 명판 Tag(2026-12-30, 사용자 확인)**: 본체가 B0 Tag로 왔고 명판이 B1·B2 Tag이면 본체의 Tag를 명판 Tag로 바꾸는 뜻이다. 본체 행 1개만 명판 Tag로 등록하고 `Retag: B0 Tag`를 remark에 남기며, 명판은 Accessory 행으로만 둔다. 해당: B0-MV-36432~36435 → B1-MV-36432·36433, B2-MV-36434·36435. 0562를 다시 등록하면 다시 적용한다.
- **Spare를 영구 Valve에 배정**: Spare 입고 행의 `tag`·`parent_tag`를 BOM Tag로 바꾸고 `remark`에 `From spare stock (원래 SPARE Tag)`를 남긴다. 현장 Tag Plate는 실물에 새로 부착해야 한다.
- **Valve 29109 Tag(2026-12-29)**: PL 0454의 B1/B2-MV-29109(GATE 6" CL300)는 B1-MV-32192·32193으로, PL 0593의 GLOBE는 B1/B2-MV-29109로 등록한다. 재적재 시 `-01`/`-02`를 붙이지 않는다. Type 변경으로 남은 입고품은 Tag에 SPARE가 없어도 Spare 후보로 본다.
- **PL 0542 SPARE 규격(2026-12-29)**: 원본에 규격이 없다. VLV-002 47개·VLV-003 004~010은 1" A105, VLV-003 001은 1" F304, 002·003은 1" F316, VLV-004 16개는 2" A105로 등록한다.
- **B0-MV-35151·37174(2026-12-29)**: PL 0611의 37174(GLOBE 2" F304)는 ISO 기준 B0-MV-35151로 등록하고, B0-MV-37174(GATE 8" CF8)에는 PL 0454-BOP-VLV-031 SPARE 1개를 배정한다. B0-MV-52411(PL 0474)은 B2-MV-52474로 등록한다.
- (2026-12-29) Spare 규격이 DB에 `Globe (4" SS)`처럼 비어 있으면 실물 확인을 요청하기 전에 PL의 SPARE 행을 읽는다(등급·Rating·끝단이 적혀 있음). `purpose='Temporary'` SPARE는 영구 배관에 배정하지 않는다.
- **PL 개정본(2026-12-29)**: 같은 PL 번호의 파일이 여러 개면 개정 번호가 높은 원본을 사용하고, 등록 후 패키지별 수량을 `Summary PL`과 대조한다. PL 0523은 `batch 4_CIPL(Rev.4)`(19패키지, 10,782 EA)가 기준이다(Rev.1은 Snubber SUR-001~004가 없고 수량이 다름). 패키지 번호가 바뀌면 `support_packing_list`와 `pl_updates`도 함께 옮긴다(`scratch/valve_retag_20261229/apply_0523_rev4.py`).
- **설계 확인 답 반영(2026-12-29)**: `Raw File/Valve 검증/Fixed BOM Check List (261228).xlsx` 시트 '3 설계 확인'의 Keep 210건은 category `Valve`·qty 1(라인 B2 정정 44건 포함), Delete 2건(B0-MV-35161·35162)은 삭제. B0-MV-35318은 답이 비어 있었으나 2026-12-29 사용자 지시로 Keep(재적재 시 함께 `Valve`·qty 1). Valve BOM을 다시 등록하면(`load_valve.py`, `load_pending.py`) `scratch/valve_retag_20261229/apply_design.py --apply`를 다시 실행한다.
