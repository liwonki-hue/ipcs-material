# Context Notes — 전체 코드 점검 개선 적용 (2026-09-27)

- 사용자 결정(2026-09-27): 1절 ② 쓰기 권한 보호(서버 경유·비밀번호·RLS 정리)는 **보류**. BOM Upload는 **제거**(BOM 적재는 그동안 전부 스크립트로 해왔음). Overall %는 **BOM 항목 수 가중**. Heat No·MTR은 원본 데이터가 없어 **보류**.
- 현재 RLS: bom/receiving/support_*/spool_*/vendor/pl_updates/issuance/expediting_log 모두 public(anon) 쓰기 허용. 권한 보호를 보류했으므로 새 기능도 같은 방식(anon)으로 저장한다. 권한 변경은 하지 않는다.
- 실측(2026-09-27): Valve CL150 ilike 조회 1,030행 중 410행이 CL1500. Valve Rating 실제 값은 CL150/300/600/900/1500/3000 — 고정 목록에 900·3000 누락, CL3000은 CL300 부분일치에도 섞임.
- 실측: pl_updates 971행 중 Issue Date < On-Site Date 81건. 데이터 자체는 정답을 모르므로 수정하지 않고, 저장 시 검증만 추가.
- 실측: receiving.purpose는 거의 NULL, 'Temporary'는 Others 10행(111EA)뿐. 입고 집계 공용 기준 = 현장 도착(Preparing/Shipping 아님) + purpose≠Temporary.
- 실측: Valve 입고 Tag — B0~B2 규칙 2,964 / BOM Tag 매칭 2,961. Dashboard도 Speciality·Summary처럼 BOM Tag 매칭으로 통일.
- Overall은 카테고리별 %를 100에서 잘라 가중 평균(초과입고가 다른 카테고리 부족을 메우지 않도록). 결과 97.7% → 93.9%. Valve 입고 2,605 → 2,608(BOM Tag 매칭), Others 8,277 → 8,166(Temporary 111 제외).
- MIV는 Stock/Issued 집계에 넣지 않음 — 기존 PKG Issue Date 기준과 합치면 모든 화면 수치가 바뀌므로 사용자 결정 전까지 Material Finding의 MIV Qty 컬럼에만 반영. BOM 잔량 초과 불출은 차단.
- OS&D는 pl_updates.osd(텍스트 1칸)만 추가하고 비고는 Remark 사용(osd_note 컬럼은 만들었다가 중복이라 즉시 삭제).
- expediting_log INSERT가 401 — anon에 id 시퀀스 USAGE 권한 없음. GRANT(권한 변경) 대신 max(id)+1 직접 채번(receiving.id와 같은 방식).
- v_iso_stage_status는 rec_agg(프로젝트 전체 입고)를 ISO마다 LEAST(total_rec, qty)로 중복 인정 → 과대 표시. Material-Ready ISO Export는 SYSTEM_PRIORITY → ISO 이름 순 배분으로 별도 계산(약 11초, bom 4.7만행 순차 조회).
- 브라우저 검증 중 넣은 테스트 데이터(issuance MIV 'TEST-CLAUDE-DELETE' 1행, expediting_log id=1, PGU-DE-0524-BOP-PIP-004 osd/updated_at)는 모두 원복 확인.

## 후속 (2026-09-27, 사용자 지시 "1. Expediting 신규 입력 보류 2. MIV 반영 3. Issue Date를 On-Site Date로 수정 4. 도넛 차트 ISO 수정")
- 1번 해석: GRANT(권한 변경) 보류, 현재 max(id)+1 직접 채번 유지 — 코드 변경 없음.
- 2번: Issued = 자재별 max(PKG Issue Date 기준, MIV 합계). 합산하면 같은 불출이 두 번 빠지므로 max. `_mivTotals`를 초기 동기화·MIV 저장 후 로드. Finding 라인도 issued = max(PKG 배분분, 라인 MIV).
- 3번: 81건 전부 PGU-DE-0524, issue 03-27 → on_site 03-31로 정정(백업 JSON).
- 4번: v_iso_stage_status 재정의(윈도 함수 누적합으로 배분). REST 조회 약 2초. 첫 로드 때 bom_agg/bom_iso_list/bom_desc가 57014 타임아웃 후 재시도 성공한 적 1회 — 직전 페이지 쿼리와 겹친 것으로 보이며, 이후 두 번 재로드 시 경고 0.

## ISO PDF → BOM Excel 추출 (2026-10-03)
- 대상: 각 도면의 최신 Revision(문자열 비교), VOID 제외 3,973장. PDF는 Cloudinary 공개 URL(`dwg_iso.file_link`), 사용자가 .env 키 사용 승인.
- PDF의 BOM 표 행은 텍스트 레이어에 없음(벡터/이미지) → OCR 필요. 헤더만 텍스트로 잡힘. 일부 PDF는 텍스트 0자.
- **기존 `bom` 테이블은 PDF 표의 합계가 아님**: Pipe는 절단 조각별 행(LB는 Cut Pipe Length 표, SB는 치수 기반), Fitting/Valve는 1EA씩 개별 행. 따라서 Excel은 PDF 표 행(합계) 그대로 추출하고, `bom`을 ISO+MatCode로 합산해 대조한다.
- OCR 오인식 보정 필요(예: ELB0W→ELBOW, 사이즈 `1"` 누락). 미매칭/저신뢰 행은 Excel에 표시.
- MatCode/Mat1/Mat2는 PDF에 없으므로 기존 `bom`의 (설명 토큰집합, DN)→값 사전으로 매핑.
- (2026-10-03 진행) RapidOCR 일반 OCR은 한 자리 숫자·헤어라인에서 정확도 한계 → **벡터 글자 경로를 굵은 선으로 재렌더링해 행/셀 단위 인식**(scratch/vecread.py)으로 전환. 핵심 보정: 회전 페이지 좌표 변환(rotation_matrix), 리비전 스탬프(글자높이 1.12~1.35배)·구름(곡선) 제외, 단독 '1' 표준글리프 재그림, 숫자셀 합성(간격 1.5ch) 후 문법 분할(size/qty/weight), 쪼개진 숫자 절반 경로는 세로 최근접 행에 부착.
- 검증 방식: ISO별 PDF Pipe(M)·EA 합계 vs bom 합계 (scratch/validate_test.py). 무작위 40장에서 둘 다 일치 27장(67%). 불일치 일부는 실제 데이터 차이(예: CWR-412-1은 bom에 Pipe/Fitting 행 없음).
- 전체 추출 결과: scratch/bomx_all/*.json (extract_all.py, 8프로세스).
- 결과(2026-10-03): `ISO_PDF_BOM_Extract_261003.xlsx` — 14,609행/3,973 ISO. 매핑 EXACT 10,816·FUZZY 1,095·DERIVED 140·NONE 2,558. ISO 단위 bom 합계(Pipe M·EA) 일치 2,630(66%)/차이 1,188/bom에 Pipe·Fitting 없음 155, 표 미검출 10. 불일치는 OCR 오독과 bom 자체 차이가 섞여 있어 전량 자동 확정 불가 → CHECK 열로 구분, 검토 필요.

## 디자인 정비 (2026-12-02, "프론트엔드 디자인 적용 / 디자인 최적화")
- 방향: 틀(레이아웃)은 유지하고 CSS 토큰·컴포넌트 위주로 정비. 핵심은 **도면의 선 굵기 규칙** — 구조선(헤더 하단·표 머리글 하단)은 2px 남색(`--rule-strong`), 내용선은 헤어라인(`--border-color`/`--rule-soft`).
- 숫자는 `font-variant-numeric: tabular-nums`로 자릿수 정렬. 표 머리글·사이드바 섹션명은 전체 대문자 제거(문장형 12px).
- 그림자·호버 들뜸 제거(그림자는 모달만), 모서리 4px(`--radius`) 통일, 키보드 `:focus-visible` 표시, 얇은 스크롤바, `prefers-reduced-motion` 존중.
- 상태색 통일: 정상 #1c7a4a / 주의 #a86400 / 정지 #b3261e / 정보·강조 #1d6fb8. app.js에 박힌 저대비 색(#66bb6a, #42a5f5)과 구 초록·빨강(#2e7d32, #c62828)을 새 값으로 교체(의미·임계값은 그대로).
- 검증 팁: Playwright 브라우저가 비정상 배율(뷰포트 5760px)이라 `document.documentElement.style.zoom=3*z; width=W/z; height=H/z` 후 `clip={0,0,W*3,H*3}`로 캡처하고 PIL로 W×H 크롭하면 실제 크기 화면이 나옴.

## 전체 코드 최적화 + finish (2026-12-02)
- 시작 로딩에서 **BOM Pipe 필터용 `bom_detail` 5조각(약 3MB)**과 **`support_receiving` 필터용 3조각(약 2MB)**이 화면 표시와 무관하게 선행 조회되고 있었음. BOM은 탭 진입 시 `renderActiveBomTab`이 이미 필터를 채우므로 시작 호출 제거, Support는 `ensureSrecFilters()`로 Support Receiving 탭 첫 진입 시 1회 로드(동기화 시 `initFilterOptions`가 플래그 리셋).
- BOM 탭 전환마다 해당 카테고리 전체(Pipe 2.15만/Fitting 2.2만 행)를 재조회해 Mat1/Mat2만 뽑던 것을 `getBomFilterOpts(cat)` 캐시로 교체(동기화 시 `invalidateBomFilterOpts()`). 실패한 조회는 캐시하지 않음. 응답 순서가 뒤바뀌어 다른 탭 드롭다운을 덮는 경쟁 조건은 `_bomFilterSeq` 가드로 방지.
- `app.py`: `/static/vendor/*`만 `Cache-Control: public, max-age=604800`. 앱 코드(app.js/style.css)는 기존대로 no-cache(+`?v=`). **라이브러리 교체 시 파일명 또는 ?v= 변경 필요.** gzip/brotli는 이미 적용 중(브라우저 기준 app.js 409KB→91KB).
- 재조사 불필요: JS 미사용 함수 0건, `.limit()` row cap은 2026-09-28 전수 확인 완료.

## 매칭 보강 (2026-12-05, 추천 2-1·2-2·3-1)
- PL 등록은 화면 기능이 아니라 Claude가 스크립트로 처리해 왔으므로, "등록 전 검증"은 UI가 아니라 재사용 도구 `tools/matcode_gate.py`로 구현. **신규 PL 등록 절차: ① `check <PL.xlsx>`로 리포트 → REVIEW 행만 사용자 확인 → ② 등록 → ③ `learn`**.
- 추천 순서: 대응표(`matcode_alias`, 설명을 영숫자만 남겨 정규화한 키) → 규칙(품목·재질·사이즈로 마스터 검색, Rating 완전일치 우선 → 동등 관례) → 못 정하면 추천하지 않고 REVIEW. 규칙만으로 기존 입고 704개 설명 중 658개 정확, **오추천 0건**. 미결정은 주로 플랜지 RF/FF(설명에 면 형식 표기가 없으면 근거가 없어 일부러 결정하지 않음).
- `matcode_alias`는 스크립트(SUPABASE_DB_URL) 전용이라 RLS를 켜고 정책을 두지 않음(anon 접근 불가). 같은 설명이 서로 다른 코드로 들어간 경우는 학습에서 제외하고 충돌로 출력.
- ISO 불일치 대부분은 Speciality ISO의 시트번호 누락. 시트 1장뿐인 것만 자동 확정, 여러 장인 것은 추정 금지(Valve와 같은 원칙) → OCR 결과로 확정 예정.

## MatCode Grade 세분화 (2026-12-06)
- 결정(사용자): 304L/316L/316H를 MatCode로 구분(SS04/S04L/SS16/S16L/**S16H**, 304H는 S04H 예약). 제조방식 차이(F/WP, 용접 W)는 같은 grade라 구분 안 함. CS A106-B/C는 동일(CS06) 유지.
- DB 반영: bom 194행(316H 피팅 101·파이프 93) SS16→S16H, receiving 316H 5행 SS16→S16H·304L 2행(15594/15592) SS04→S04L, `matcode_alias` 12행 갱신, `matcode_master` 신규 7건(S16H 5, S04L 2). 백업 `scratch/BACKUP_matcode_grade_split_20261206.xlsx`.
- 코드: `tools/matcode_rules.py` — 316H/304H 인식 추가, "L-grade를 일반 grade 대용 인정" 예외 제거. `docs/registration-rules.md` 규칙 교체(이전 "304L→304 대용" 폐기).
- 결과: MatCode↔설명 grade 불일치 0건. S16H는 BOM·입고 모두 5종에서 매칭(입고 ≥ BOM). Substitution 후보표(`SUB_MATL_OK`)에는 S16H/S04H 대체 규칙을 넣지 않음 — 설계팀 확인 후 결정.
- 남은 설계팀 문의: BOM에 없는 grade 입고(304L 엘보 DN80/150 12EA, 304 소구경 입고분 등) · 316L BOM 입고 0 — `scratch/MATERIAL_GRADE_DETAIL_REVIEW_20261206.xlsx`.

## Others Surplus 분석 — 스터드 볼트(STB) (2026-12-06)
- Others Surplus 3,753EA(필터 없음) 중 STB 3,399EA(90%). STB 입고 9,168 vs BOM 6,292(+46%).
- BOM 검증: 가스켓(1 joint=1장)×ASME B16.5 스터드수로 역산하면 BOM 스터드는 직경별로 거의 일치(5/8" 1,728=1,728, 1-3/8" 192=192) → BOM 누락 아님. 입고 쪽이 5/8"·3/4"·1-1/8"에서 역산 필요량보다도 +800/+840/+510 많음 → 구매 과다 의심(구매팀 확인).
- 길이 어긋남: 부족 7/8"x100(187)·1"x130(64)·1/2"x80(148) vs 초과 7/8"x130(530)·1"x150(245) — 대체 후보는 Excel로만 제공(UI 기능화 안 함).
- 산출물: `scratch/STB_SURPLUS_REVIEW_20261206.xlsx`

## Shortage Report 탭 (2026-12-06)
- 사용자 요청: 부족 자재 현황 탭을 Finding 위에 신설. 가정: "부족" = Material Status와 같은 기준(BOM − Received, 승인된 대체 반영).
- Pipe/Fitting/Others는 MatCode 단위(`_buildStockRows`), Valve/Speciality/Support는 Tag 단위 부족을 Item+Matl+Size+Rating으로 묶고 "Short Tags"에 개수 표시. 요약의 Received는 BOM 수량으로 상한(초과입고가 다른 부족을 가리지 않게).
- 화면 문구는 영문(코드 주석만 한글). 정적 캐시 v=20261209o.

## Material Finding(ISO) — Installed/Ongoing/In Stock (2026-12-06)
- 요청: Issue 관리가 아니라 Installed/Ongoing/In Stock으로 관리, 자재는 선입선출.
- 가정: Installed/Ongoing은 Material Status와 같은 ISO 단위 규칙(Joint Master 용접 기준, 해당 ISO 라인 BOM 수량 전체). In Stock = FIFO 배분 Received − (Installed+Ongoing).
- FIFO 순서 변경: 설치·시공 중 ISO를 먼저 배분(실제로 자재를 먼저 소진). Material-Ready ISO Excel의 배분은 별개 로직이라 이번에 건드리지 않음(순서 차이로 숫자가 다를 수 있음).
- Issued(PKG Issue Date) 기반 계산은 이 표에서 제거. `isPkgIssued`는 PKG 목록 표시·Support 탭에서 계속 사용.
- 캐시 v=20261209s.

- MIV(Material Issue Voucher) 기능 삭제(2026-12-06, 사용자 결정 "의미 없음"): Record MIV 버튼·모달·MIV Qty 열·관련 JS 제거. DB의 issuance 테이블(tag/miv_no 컬럼 포함)은 그대로 둠. 캐시 v=20261209t.

- Material Finding Support 탭(2026-12-06): Tag::Part 1:1 매칭이라 FIFO 배분 없음. Check 상태는 Joint Master 실적이 있는 Pipe/Fitting/Others만 사용 ? Support·Valve/Speciality(ISO 상태 추정)는 Check 없이 ISO 상태 표시(Material Status와 같은 규칙, 안 그러면 미입고 Support 전부 Check 오탐). Export/Print는 화면 표 그대로(DOM) 사용. 캐시 v=20261209u.

- DB `issuance` 테이블 삭제(2026-12-06, 사용자 결정, 0행·코드 참조 없음). `v_project_summary` 뷰가 참조해 CASCADE 대신 뷰를 재정의(global_issued_qty=0 고정, 앱 미사용 뷰). 구조 백업 `scratch/BACKUP_issuance_schema_20261206.txt`.

- DB `issued` 테이블도 삭제(2026-12-06, 0행·코드/뷰/FK 참조 없음). 구조는 `scratch/BACKUP_issuance_schema_20261206.txt`에 같이 백업.

## 2026-12-06 Short ISO Drawings 탭
- 자재별 입고량을 ISO 순서(Installed/Ongoing → System 우선순위 → ISO명)로 FIFO 소진시켜 모자라는 BOM 라인을 가진 ISO를 추출. Valve/Speciality는 Tag 입고 여부, Support는 Tag::Part 입고량 기준.
- bom 전체 라인을 순차 청크로 읽어 첫 진입 시 ~13초 소요(탭 최초 열 때만 지연 로딩, Report 재진입 시 캐시 무효화). 캐시 v=20261209y.
- 검증: 부족 ISO 1,612개(Pipe 594/Fitting 391/Others 57/Valve 3/Support 718), 콘솔 오류 없음.

- Short ISO Drawings 탭 표시 변경: BOM/Short Lines 열 삭제, ISO×자재 한 줄씩(Required/Short/Unit)으로 표시. 캐시 v=20261209z

- Short ISO Drawings: Short Material을 Item/Material/Size/Rating 4열로 분리(Valve/Speciality/Support는 Item 아래 Tag 표시), 헤더 가운데 정렬. v=20261209zb

- Shortage Report 필터 추가: Short Materials 탭(Mat 1/Mat 2/Size/Rating), Short ISO 탭(Material/Size/Rating/ISO Drawing/Line No, bom.line_no 사용). 옵션은 현재 부족 목록 값만. v=20261209zc

- STB Size 표기 수정: getEffectiveSize가 description "5/8\" x 100mm"에서 "8\""만 잘라 표시하던 버그 → STB MatCode의 직경 x 길이("5/8\" x 100mm")로 표시(전 화면 공통). v=20261209zf

- Size 표기 전수검증(568 MatCode + Tag 3,383건): 분수 직경 정규식 버그가 STB 외 GSKT 1/2" 2종(2"로 표시)에도 있어 extractSizeFromDesc/LineNo 정규식에 순수 분수(1/2") 대안 추가. 수정 후 불일치 0건. v=20261209zh

- Shortage Report Short Materials에 Remark 열 추가: buildSubstitutionCandidates() 결과(Substitution 화면과 동일 규칙)로 추천 대체 자재+여유 수량 표시(Pipe/Fitting/Others만, 최대 3건+more, Export/Print는 전체). v=20261209zi

- Shortage Report 로딩 개선: 독립 조회 병렬화(Short Materials 11.7초→2.6초), Short ISO는 description 컬럼 제외+BOM 청크 4개 동시 조회+첫 탭 로딩 후 백그라운드 선계산(20초→약 10초, 탭 전환 시 대기 단축), ISO 목록 5분 재사용. 결과 건수는 변경 전과 동일(1,612 ISO/7,524건). v=20261209zj

- Search 버튼 추가(Shortage Report 두 탭·Substitution): 입력창 옆 Search 버튼과 Enter 키로 검색 실행(입력 즉시 필터 동작 유지). v=20261209zk

- Search 입력창+버튼을 필터 뒤(Export 앞)로 재배치(Report 두 탭·Substitution). v=20261209zl

- 최적화(2026-12-06): app.py gzip 설정 — 정적 파일(app.js 429KB→108KB, style.css 22KB→6KB)은 스트리밍 응답이라 flask-compress 기본값에서 gzip 제외였음 → COMPRESS_ALGORITHM_STREAMING에 gzip 추가, COMPRESS_MIMETYPES에 text/javascript 추가. 미사용 함수/디버그 코드 0건, 사이드바 전 화면 JS 오류 0. 교훈: 로컬 검증 전 이전 서버 프로세스가 남아 있으면 옛 설정으로 응답하니 PID 종료 확인할 것.

- Shortage Report 페이지 네비게이터 추가: Short Materials 50행/페이지, Short ISO 30 ISO/페이지(공용 renderPagination). 필터·검색 변경 시 1페이지로, Export/Print는 필터 결과 전체. v=20261209zm

- Shortage Report 표 여백 축소: 행 패딩 축소, Support Tag를 Item 옆 한 줄로(행 높이 44→28px, 화면당 11→26행), 표 높이를 화면 높이에 맞춤, ISO 탭 열 너비 재배분. v=20261209zp

- Shortage Report 페이지 크기 13행으로 변경(두 탭 모두 행 단위, ISO가 페이지를 넘기면 다음 페이지 첫 줄에 ISO 정보 재표시), 표 내부 스크롤 제거. v=20261209zq

- Shortage Report 페이지 행 수를 화면 높이에 자동 맞춤(_fitRptRows): 실측 행 높이로 남는 공간/넘침을 계산해 행 수 보정, ResizeObserver로 창 크기 변경·탭 전환 시 재계산(최소 5행). 해상도별 고정 13행 방식 폐기. v=20261209zu

- 버그 수정: 마지막(덜 찬) 페이지에서 자동 맞춤이 행 수를 늘려 현재 페이지가 사라지며 1페이지로 되돌아가던 문제(2페이지로 안 넘어감). 덜 찬 페이지에서는 행 수를 늘리지 않음. v=20261209zv

- Accessory 탭: 대상은 Valve/Speciality의 -ACC-/-SPARE- 합성 Tag 행(Spare 예비 본체는 제외, Spare 탭 소관). Item/Mat/Size/Rating은 DB를 바꾸지 않고 static/js/accessory_parse.js가 Description에서 화면 표시 시점에 분리(DB 값이 있으면 우선). Valve/Speciality 탭의 기존 표시는 그대로 둠. v=20261210a

- (2026-12-07) 사용자 지시로 Accessory를 사이드바 별도 메뉴에서 Valve/Speciality 탭 안의 ACCESSORY 서브탭으로 변경. 화면은 하나를 공유하고 category로 구분, Category 열·필터 삭제. v=20261210b

- (2026-12-07) Accessory 필터에서 Status 제거(표의 Status 열은 유지), Parent Tag 필터 추가. v=20261210c

- (2026-12-07) -ACC-/-SPARE- 합성 Tag 부속은 Valve/Speciality 본체 탭에서 제외하고 ACCESSORY 서브탭에서만 표시(합성 Tag는 화면 비노출, DB 식별자로는 유지). Parent가 PKG NO인 행은 정식 Tag가 아니므로 "-". v=20261210g

- (2026-12-08) Data Health 상세 표 7개에 페이지 네비게이터(25행, renderPagination 공용) 추가. 필터 변경 시 1페이지, Export는 전체 행 그대로. v=20261210i

- (2026-12-08) Shortage Report Short Materials에 Item 필터 추가. v=20261210j
- (2026-12-08) ISO 검토 Excel의 -ACC-/-SPARE- Tag 출처 확인: 2026-08 Valve/Speciality Receiving 재적재 때 Tag 없는 부속에 부여한 내부 식별자이며, 12-05 검토 파일 생성 시 제외하지 않은 것이 원인. 사용자 지시로 오늘은 파일·DB 미변경.

## 2026-12-08 BOM tab: Category column
- Category takes the System position in tables and main filter bar (filter switches sub-tab). System moves after Rating. ISO Drawing/Line No status filters removed. Vendor/Spool/Support are single-category: column only.

## 2026-12-08 Material Status KPI
- KPI는 화면 필터와 무관한 카테고리 전체 합계.
- Speciality KPI의 Received는 행별 BOM 수량까지만 인정(Dashboard Tag 개수 기준과 맞춤). 수량 422, Dashboard는 Tag 420.
- Category 드롭다운은 탭 분리로 삭제. 배너 숨김은 Material Status 카테고리 화면에만 적용.
- 입고율 = 품목별 min(Received, BOM) 합 / BOM (2026-12-08 사용자 지정). Received 카드는 실제 입고량 그대로. Dashboard 입고율은 변경하지 않음.
- Overview의 Pipe/Fitting/Others도 같은 기준 적용(2026-12-08 사용자 요청). Shortage 카드·진행 막대·Overall에 함께 반영.
- 배너 숨김은 사용자 요청으로 되돌림(페이지 제목만 숨김). finish 중 bom_mat12_agg 실패 시 빈 캐시 고착 수정.
- [x] finish: 사이드바 21개 JS 오류 0, Export 3종 행수 확인(52/374/63)

## 2026-12-09 BOM 원본(LB/SB 260420) 대조 + mat2 W 접미사 정리
- mat2의 W(Welding) 접미사 제거: bom 648행(TP304W 265, WP304W 228, WPBW 145, TP304LW 10). mat_code는 이미 grade 기준이라 불변. 수량 합계 전후 동일. 백업 `scratch/BACKUP_bom_before_mat2_w_*.xlsx`. receiving/vendor/spool_bom mat2에는 W 표기 없음. `full_description`/`matcode_master.matl_desc`의 원문 표기는 설계 원문이라 유지.
- 대조 결과는 `scratch/BOM_VERIFY_RAW_VS_DB_20261209.xlsx`: Pipe 수량 일치, Fitting 원본이 18EA 많음(1" UW 라인 8개 ISO의 CAP+NIPPLE 16 + NOZZLE 2), Bolt&Gasket 건수·수량 전부 일치.
- 재질 grade 상이 61키(TP304↔TP304L 29, F92↔F304L 20, WP304↔WP304L 12)와 GSKT 사이즈 기준 차이(DB=Line 사이즈, 원본 PipeSize는 일부 상이)는 설계팀 확인 필요.

## 2026-12-09 원본 BOM 대조 결과 반영 (사용자 지시)
- TP304↔TP304L 29키(53행) 원본 기준 정렬: DW 라인 9키는 L→TP304, CD 라인 20키는 TP304→L. mat_code/mat2/full_description 동시 수정. master에 없던 `PIN-S04L-D005/D020-S40S-PE` 추가.
- 1" UW 라인 8개 ISO(067/068/078/079/082~085)의 CAP·NIPPLE 16EA 추가(DB에 ISO 자체가 없어 System=SW는 UW 서비스 코드로 결정). NOZZLE 2EA는 같은 라인에 Speciality `SPRAY NOZZLE`이 이미 있어 추가하지 않음.
- GSKT 279행(bom+vendor) 사이즈를 원본 PipeSize 기준으로 변경, master에 `GSKT-SW304-1-1/4"-CL150`·`GSKT-SW316-10"-CL150` 신규. **GSKT 사이즈는 이제 Line 사이즈가 아니라 원본 PipeSize 기준.**
- 미처리(지시 없음): 재질 상이 F92↔F304L 20키, WP304↔WP304L 12키. 백업 `scratch/BACKUP_bom_vendor_master_before_raw_fixes_20261209_191001.xlsx`, 스크립트 `scratch/apply_bom_raw_fixes_20261209.py`.

## 2026-12-09 W 접미사 후속 (CS 포함)
- bom.mat2에는 CS(WPBW)까지 이미 W 제거 완료, CS Pipe(A106/A53)에는 W 표기 없음. 추가로 bom.full_description 648행, matcode_master.matl_desc 32행의 W 제거(백업 `scratch/BACKUP_desc_w_suffix_*.xlsx`). receiving.full_description은 공급사 원문이라 유지.

## 2026-12-09 Valve ISO 검토 파일 1차 반영
- `Raw File/VALVE_SPECIALITY_ISO_REVIEW_20261205.xlsx`의 Approval=Y 963행(Valve만, Speciality는 승인 0건)을 Tag 기준으로 bom.iso_dwg_no에 반영. 빈칸 313 채움 + 기존값 66 덮어쓰기 = 379행 갱신, 583행은 이미 동일. 반영 ISO는 전부 ipcs-drawing 스냅샷에 존재. Valve ISO 채움 1,790→2,103/2,963.
- 건너뜀: `B1-MOV-34014`(BOM에 Tag 없음). 나머지 미승인(공란) Valve 2,009행·Speciality 420행은 추후. 백업 `scratch/BACKUP_bom_valve_spec_before_iso_20261209_192600.xlsx`, 스크립트 `scratch/apply_valve_iso_review_20261209.py`(Y만 반영).

## 2026-12-09 WP304L 반영 / F92 유지 (사용자 결정)
- CD 라인 Fitting 16행(12키)을 설계팀 원본대로 A403-WP304→WP304L, MatCode SS04→S04L로 변경. master에 `RDE-S04L-D100D060-S10S-BW` 추가. 백업 `scratch/BACKUP_wp304l_rows_*.xlsx`, 스크립트 `scratch/apply_wp304l_20261209.py`.
- F92(원본) vs F304L(DB) 20키는 **DB 유지**(원본 오기로 판단, 사용자 확인). 원본 BOM 대조의 잔여 차이는 이 20키와 NOZZLE 2EA(Speciality SPRAY NOZZLE로 이미 등록)뿐.

## 2026-12-10 PL 수량 대조
- Pipe EA 등록은 0609·0610뿐. 1본=6m로 환산(unit M). 다른 Invoice는 M÷6 = PL 본수로 일치.
- 0610 SBP-001~003: Detail PL의 "DN 250 S-40"은 오기. PDF·0610 `5차` 시트·중량(19.2kg/6m) 모두 DN 25 S-80 → MatCode PIS-CS06-D010-S80-PE로 정정.
- 0602 LBP-004/006(253/80EA→240/77): Detail PL과 PDF가 일치해 DB 정정.
- 0554 Insulation Kit(DB 4, PL·PDF 1): BOM 수요가 4EA라 1세트=4개일 가능성 → 4 유지, 사용자 확인 대기.
- 판단 필요(미수정): F91 893EA(0602-LBP-001, 2026-08-17 사용자 지시로 삭제 보류), 0610 가스켓 24EA 사이즈, 0589 SWAGE 7EA, 0524 TEE 4EA(Detail PL=DB, PDF만 상이).
- DB가 맞는 것: 0443 FDR-206(350A, 08-18 확인 완료), 0503 PIP-007 60본(중량 일치, PDF 58 오기).
- (확정) F91 893EA: 0554 누락분을 0602-BOP-LBP-001로 긴급 납품, 입고 완료(사용자 확인). receiving 12행 등록(scratch/register_0602_f91_20261210.py). 0554 PL의 같은 893EA는 등록하지 않음.
- (확정) F22 Coupling 1EA도 0602로 납품(사용자 확인) → 0554-BOP-PIP-004의 중복 행(id 750) 삭제. 0554 PL과 DB의 894EA 차이(F91 893 + F22 1)는 정상.
- 0602 F22 Coupling(id 9633)은 DN25→DN50 정정. 0554 PL·PDF·PO(2025011461-13)가 DN50이고 0602 Detail PL만 DN25 오기.
- (확정) 0610 가스켓 24EA(id 15624~15626)를 PDF·5차 시트 사양 열 기준으로 정정(DN100 CL150 5, DN25 CL300 5, SS316 DN25 CL150 14). 사용자 승인.
- (확정) 0524 PIP-078 TEE 4EA → DN150x100, 0589 SWAGE-CON 7EA → DN50x40으로 PDF 기준 정정(사용자 승인).
- (확정) 0554 Insulation Kit은 BOM 수량만큼 Set로 입고(사용자 확인). DB 4EA(=BOM) 유지, PL의 '1'은 Set 표기. PL 대조 남은 항목 없음.

## 2026-12-10 표 글자 잘림·겹침 수정
- 원인: table-layout fixed + nowrap/ellipsis, 필터 줄 nowrap.
- 방식: 공통 CSS(자동 열폭, 필요할 때만 줄바꿈) + 14자 이하 셀은 app.js 가 .nw 부여. 1600px 이하 표 글자 11px.
- 화면별 JS/colgroup 은 건드리지 않음(공통 규칙이 덮어씀).

## 2026-12-10 Material Finding 삭제 + 최적화
- Material Finding 탭과 전용 코드 삭제(사용 빈도 낮음). Data Health Search·Short ISO 행 클릭 연결도 제거.
- Shipping Print 빈 페이지: window.print() 대신 _printRows(Export와 같은 행) 사용.
- Support BOM 버튼이 필터 데이터(14,000+행) 로딩 뒤에야 연결되던 문제 → 연결을 조회 앞으로 이동.
- anon statement_timeout 3s에 뷰 3개가 약 2s라 부하 시 시간 초과 후 재시도(설정 변경은 하지 않음).

## 2026-12-10 뷰·초기 로딩 속도
- 뷰 3개 재정의(결과 동일 확인): drawing_bom_diff 685→139ms, joint_unmatched 623→147ms, iso_stage_status 661→428ms. SQL docs/sql/20261210_view_speedup.sql, 이전 정의 scratch/BACKUP_views_20261210.sql.
- 시작 로딩: pl_updates 병렬, receiving 1회 조회, Speciality 조회 통합.
- 대시보드 선조회는 빨라지지만(4.2→2.9s) anon 3s 시간 초과가 늘어 적용하지 않음. 재시도하지 말 것(DB 증설·타임아웃 변경 없이는).

## 2026-12-11 Connection Type 열
- DB에 전용 컬럼이 없어 `connType(matCode, desc)`로 표시 시점에 유도. MatCode 5번째 세그먼트 우선(기존 ET 규칙 유지), 없으면 Description 표기. THD/THRD/NPT는 TH로 통일, FLN은 Description의 SWRF/WNRF/WNFF(소구경은 SWRF).
- Description과 MatCode가 다른 BOM Fitting(SWAGE PBE↔SW 101행, LATROLET SW↔BW 54행, CAP SW↔TH 31행, COUPLING THRD↔SW 2행)은 MatCode 값을 표시.
- Support·Spool·Others(가스켓/볼트)·Vendor는 원본에 정보가 없어 빈칸. Shortage/Surplus의 Tag 묶음 키에 접속 방식 포함.

## 2026-12-11 Connection Type 필터
- Rating 필터가 있는 화면에만 추가(Valve/Speciality/Spare Receiving은 Rating 필터가 없어 제외).
- BOM은 서버 조회라 Pipe/Fitting은 접속 방식→MatCode 목록, Valve/Speciality는 Description 정규식으로 거름.
- FLN MatCode는 RF/FF만 담고 있어 BOM 377행(2" 이하)이 SWRF인데 WNRF로 표기됐음(Status Item, Receiving Type 포함) → Description 우선으로 수정. MatCode당 면 표기는 1가지(혼재 없음 확인).
- Receiving Fitting의 "Type" 열은 Conn. Type과 겹쳐 삭제(화면·Excel, 사용자 요청). Speciality Receiving의 Type 열은 유지.
- finish 점검에서 BOM·Vendor Excel의 Conn. Type 누락을 발견해 추가. 나머지 품목 Export는 모두 포함 확인(Shipping·Ready ISO·MatCode Master 제외).
- Speciality Receiving의 "Type" 열도 삭제(사용자 요청, Conn. Type으로 통일). 쓰는 화면이 없어진 hideType/flangeType 코드 제거.

## 2026-12-12 필터 미반영 점검
- Material Status Status 필터가 열의 대표 상태(In Stock > Ongoing > Installed 우선)와만 비교해, 재고가 남은 행은 Ongoing/Installed로 걸러도 0건이 나옴(Piping Ongoing 0건인데 KPI는 29,982). 해당 수량이 있는 행을 거르도록 변경(Not Received·Check는 기존대로). Status 열 표시는 그대로.
- Speciality Receiving Size: 필터 옵션은 라인 사이즈, 열은 '-', 거르는 값은 또 다름 → Description 3번째 항목(`_specialitySize`)으로 통일.
- 나머지 탭은 선택값과 결과 일치 확인. 선택만으로는 갱신되지 않고 Search를 눌러야 하는 것은 기존 설계(Report 탭은 즉시 반영).

## 2026-12-12 Receiving Status/Date 분리
- Status는 Issued(issue_date 있음)/On-Site 등 상태명만, Date는 그 상태의 일자(Issued Date 초록 #1c7a4a, On-Site Date 파랑 #1976d2(사용자가 주황→파랑으로 변경 요청)). `_recvStatusInfo(plNo)` 한 곳에서 계산해 Bulk·Valve·Speciality·Spare·Accessory·Spool 렌더러와 Excel이 공용.
- 대상 제외: Support Receiving(Status 열 없음), Support BULK(이미 Issue Date 열 있음).

## 2026-12-12 최적화+finish
- 사이드바 전 화면·서브탭 33개 + Excel 전수: JS 오류 0, 실패 요청 0, 로딩 고착 0. 시작 3.7~4.0초/Supabase 20건, app.js gzip 373KB.
- 정적 점검: 미사용 함수·디버그 코드·중복 ID·누락 ID 없음.

## 2026-12-12 정수 수량 + 열 폭 균형
- BOM Pipe 탭만 수량 소수 2자리 유지, 그 외 화면·Excel·Print 수량은 정수(`_bomQtyText`/`_bomQtyNum`). Substitution 입력칸도 정수(1 미만 수량은 0으로 보일 수 있음).
- 표 열 폭: 자동 배분이 긴 열에 몰려 `_balanceTable()`로 남는 폭을 전 열에 균등 분배. 페이지에 CSS zoom이 있어 getBoundingClientRect 대신 offsetWidth 사용 필수.

## 2026-12-12 Material Status Status 필터 삭제
- 한 행에 설치·시공 중·재고가 함께 있어 상태 구분이 의미 없다는 사용자 판단. Status 열은 유지, Receiving/Shipping의 Status(출하 상태) 필터는 별개라 유지.

## 2026-12-12 Material Status 틀 고정
- KPI·필터·표 제목·머리글 고정, 표 본문만 스크롤(CSS flex). 창 높이가 낮으면 표 영역 최소 320px를 유지하고 페이지가 스크롤됨.

## 2026-12-12 Valve ISO 검토 파일 2차 반영
- Approval=Y 1,528행 중 187행 갱신(덮어쓰기 84 + 빈칸 103), Valve ISO 채움 2,206/2,963. `B1-MOV-34014`는 BOM에 Tag 없어 제외. Speciality는 승인 0건.
- 이어서 line_no 488행도 파일 값으로 갱신(사용자 지시; 관 사이즈 변경 150, 라인 번호 변경 258, 빈칸 37). 원래 line_no는 백업에 있음. 백업 `scratch/BACKUP_bom_valve_spec_before_iso_20261212.xlsx`, 스크립트 `scratch/apply_valve_iso_review_20261212.py`.

## 2026-12-12 Data Health 표 정리
- 상세 표 필터 전부 삭제, 모든 셀 한 줄 표시. 도면 후보는 화면에서 "…-010-1~16"으로 묶음(툴팁·Excel은 전체 목록).

## 2026-12-12 Material Status Tag 탭 필터 추가
- Valve·Speciality·Support 필터 줄 맨 뒤에 System·ISO Drawing·Tag 드롭다운(앞 값을 고르면 뒤 목록이 좁혀짐). Support의 기존 System 필터는 뒤로 옮김.

## 2026-12-12 Tag 필터 위치, Line No 필터
- Tag는 Item 앞, Line No는 ISO Drawing 뒤. Support BOM에는 Line No가 없어 같은 ISO의 Pipe BOM Line No를 사용(없으면 Line No 선택 목록에서 빠짐).

## 2026-12-12 System을 Drawing DB 기준으로 정리 (Valve·Speciality·Support)
- 매칭 순서: ISO → ISO 시트접미어(`{ISO}-n`) → Line No, 후보 System이 하나일 때만 채택. 값이 다르면 Drawing DB 값으로 덮어씀.
- 447행 갱신(Valve 빈칸 431 + FGH→FW 4, Support ATM→HP 12). Speciality는 변경 없음.
- 못 찾은 행은 기존 값 유지. Valve 742행은 System 공란(ISO 공란·Line No로도 불가, 그중 281행은 Line No도 없음).
- 백업 `scratch/BACKUP_system_before_20261212_224943.xlsx`, 스크립트 `scratch/system_match_20261212.py`.

## 2026-12-17 BOM·PL·Support 일괄 등록
- **BOM**: `Piping&Fitting` 시트만 사용(Bolt&Gasket 시트는 헤더뿐이라 Others/Valve/Speciality는 미변경). 설명은 `ITEM, MATL1, SIZE, THICK, END TYPE` 조합이 기존 `full_description`과 동일 포맷. 규칙: LB의 HP/LP 제외·SB는 포함, `PIPE NIPPLE→NIPPLE`, mat2 W 접미사 제거(`WPBW→WPB` 등), UOM MM→M(÷1000), ISO `(nOF m)→-n`, 시스템 풀네임→약어.
- 제외: GLOBE 3행·NOZZLE 2행(Valve/Speciality 관리), VOID 도면 8장 16행, Drawing DB·Joint Master 모두에 없는 IG-036 8장 66행(사용자 확인 대기, `(TEMP)` 4장은 기존 DB에 있어 유지). ISO 공란 27행은 기존과 동일하게 공란 유지.
- 신규 MatCode(규칙 도출): CAP-CS05-D005-C3K-SW, CPF-S16L-D020-C3K-SW, FLN-CS05-D020-C600-RF, FLN-S16L-D010-C300-RF, FLB-CS05-D060-C300-RF, SWC-S16L-D010D005-S40S-SW, TEE-S16L-D010-C3K-SW, TER-S16L-D020D010-C3K-SW. 원본 MATL1이 빈 CAP 1행은 alias 기준 CS05로 보완.
- 백업 `scratch/BACKUP_bom_pipe_fitting_before_20261217_*.xlsx`, 차이 리포트 `scratch/BOM_20261217_DIFF_REPORT.xlsx`, 스크립트 `scratch/bom_20261217_*.py`.
- **PGU-DE-0631**: Detail PL 81행→receiving 81행(Fitting 47/Others 25/Pipe 9). Pipe는 EA×6=M(순중량÷본수÷6로 사이즈 검증 완료). tag='BULK'. STB 5/8" 130L(원문 x 누락)은 `STB-A193-B7-HDG-5/8"x130`으로 수동 지정. `scratch/pl0631_register.py`.
- **Support BOM**: 새 Supply List는 기존 대비 +885행/−28행(0615·0626 신규 패키지, STEAM BLOWING 316행 포함). 보정값 우선순위 = Drawing DB(support_latest) > 기존 DB Tag별 값 > 파일 값, `SB/LB/STEAM BLOWING BULK-N` 태그는 support_tag NULL(Bulk). 되살아난 VOID ISO 254행은 규칙대로 재삭제. STEAM BLOWING 296행은 Drawing DB에 없어 System/ISO 공란. 백업 `scratch/BACKUP_support_bom_before_20261217_*.xlsx`, `scratch/BACKUP_support_bom_void_iso_*.xlsx`.

## 2026-12-17 0554-PIP-001 스터드 볼트 길이
- CIPL 원문은 `x 1000L`(현장 절단용 자재)이나, 사용자 지시로 receiving·Description 모두 최초 등록값 `x100`으로 유지. 자재 불출 시 별도 지시 예정.
- 한때 x1000으로 바꿨다가 전부 원복함(백업 `scratch/BACKUP_receiving_0554_*`). x1000 마스터 코드는 삭제.

## 2026-12-17 검토용 리포트 5종 (scratch/, 설계팀 확인용)
- `REVIEW_BOM_CHANGES`(추가/삭제, Others 제외), `REVIEW_RECEIVED_WITHOUT_BOM`, `REVIEW_SHORTAGE_PURCHASE`, `REVIEW_IG036_UNREGISTERED_ISO`(SB IG-036 8개 ISO 66행, Drawing DB·Joint Master 미등록으로 BOM 미반영), `REVIEW_RECEIVED_VS_PDF_PL`(취합본 PDF vs 입고, 항목별).
- Shortage 목록은 앱 Report 화면 값(Playwright로 추출)을 DB 직접 계산과 대조해 사용. Support 부족 6,614 Tag 중 상당수는 BOM 선언 Tag의 미입고라 구매 필요와 구분 필요.
- 취합본 PDF는 0602 행이 같은 페이지에 2번 반복(수량 2배)돼 있음 — 중복 행 제거 후엔 입고와 일치. 0631은 PDF의 F316 일부(CAP 8·ELBOW45D 6)가 CIPL에서는 F316L로 입고됨.
- scratch는 사용자 지시로 정리(롤백용 BACKUP 5개와 검토 xlsx만 유지).

- (2026-12-17) PGU-DE-0443-BOP-FDR-206(id 261) ELBOW LR 45D 4EA: 취합본 PDF(DN250)에 맞춰 DN250 S-40으로 고쳤다가 같은 날 사용자 지시로 **취소**, DN350 STD 유지(2026-08-18 구매팀 확인, 원본에 350A 명시). PDF 쪽이 틀린 것. 비교 리포트에서는 의도적으로 차이 항목으로 남김. 0461(시험 파이프 vs 시험편·용접봉)은 사용자 요청으로 리포트에서 제외.

## 2026-12-18 PL 4건 등록 (0611·0615·0626·0630)
- 0611 Valve 28행(receiving). B1/B2-MV-11001~12003, B0-MV-37174는 BOM에 없음. ST-BLOWING 15대는 PL 표기 그대로.
- 0615 Support 545행/6,697EA, 0626 52행/2,055EA(support_receiving + support_packing_list 15행). `1"-ST-B2-34/453-FB1-G-211`은 BOM에 없음(BOM은 GB1-G-211).
- 0630 LB 85행/628EA(Pipe 30행은 ×6 M 환산). S-60은 BOM 코드(STD/S-40)로 등록(사용자 결정). matcode_master 신규 13건.
- 쓰기 전 xlsx 백업은 만들지 않음(신규 INSERT만). 롤백 = doc_no/pkg 기준 삭제 + 신규 마스터 13건.
- (같은 날 변경) 0630 S-60 30행/716(파이프 M 포함)을 S60 코드로 전환. 백업 `scratch/BACKUP_receiving_0630_before_s60_20261218.xlsx`, `scratch/pl0630_s60_recode.py`.
- Steam Blowing 구분: receiving·support_receiving에 `remark` 컬럼 추가. Support 306행/1,320, Valve 15, Target Plate 1. 입고 화면·Excel에 Remark 열 추가(`scratch/steam_blowing_remark.py`). Support BOM에는 Steam Blowing 행이 이미 있음. 0630 나머지 품목은 표시 근거가 없어 사용자 확인 대기.
- Material Status에 Steam Blowing 탭 추가(Others 아래). support_bom 316행/1,580 표시, 입고 1,320·Shortage 260. 영구 Support 탭과 Shortage/Surplus Report에서는 제외. Dashboard의 v_support_kpi는 아직 Steam Blowing 포함.
- (2026-12-18) 사용자 지시로 Steam Blowing 자재를 Shortage/Surplus 전체에서 제외: Support Bulk 탭 쿼리·대시보드 Tag 건수에 remark IS NULL, v_support_kpi 뷰 재정의(29,027/27,784 → 27,819/26,580, 운영 DB 반영됨, 백업 scratch/BACKUP_v_support_kpi_20261218.sql). 바로 윗줄의 "v_support_kpi는 아직 포함"은 해소. Support Bulk 입고 목록에서도 Steam Blowing 행은 보이지 않는다.
- (2026-12-18) 사용자 확인: PGU-DE-0630은 전량 Steam Blowing. receiving 84행 추가 표시(Fitting 54행/436, Pipe 30행/1,146 M, scratch/steam_0630_all.py). Steam Blowing 탭은 MatCode 행의 Item/Matl/Size/Conn을 Piping 화면 규칙으로 유도.
- (2026-12-18) 사용자 정정: 0630의 SS 자재는 Permanent. RDC-SS04-D060D025-S10S-BW 4EA, PIW-S04L-D060-S10S-BE 12M 표시 해제(Steam Blowing은 Fitting 53행/432, Pipe 29행/1,134 M).
- (2026-12-18) Steam Blowing은 모두 CS(사용자). Support의 SUS PLATE(A240 304) 표시 해제: BOM 3행/3, 입고 2행/2. Steam Blowing Support는 BOM 313행/1,577, 입고 304행/1,318. v_support_kpi 27,821/26,582. scratch/steam_support_ss.py.
- (2026-12-18) SB ISO 64장 BOM과 0630 대조(scratch/SB_ISO_BOM_vs_PL0630_20261218.xlsx). 사용자 지시로 BOM에 없는 FLN 10" CL150 FF 6, FLB 6" CL300 3, Pipe 6" S-120 24M을 영구자재로 복귀. 0630 Steam Blowing: Fitting 51행/423, Pipe 28행/1,110 M, Target Plate 1.
- (2026-12-18) Valve/Speciality ISO 검증 파일 반영: Approval=Y만, Valve 725행·Speciality 137행 bom.iso_dwg_no 갱신. B1-SG-32008(시트번호 없음) 제외. 백업 scratch/BACKUP_bom_valve_iso_20261218.xlsx. 파일 Line No가 도면과 맞고 BOM line_no가 다른 775건은 미반영(사용자 확인 대기).
- (2026-12-18) 사용자 지시로 검증 파일의 Line No도 bom.line_no에 반영(Approval=Y, scratch/apply_valve_line_review_20261218.py).
- (2026-12-18) Valve/Speciality Approval=Y 행의 bom.system을 ipcs-drawing 도면 System으로 수정(Valve 300, Speciality 16). 백업 scratch/BACKUP_bom_system_*_20261218.csv. 대조본 Excel System 열도 갱신.
- (2026-12-18) 최적화: Steam Blowing 로더가 첫 로딩(_syncReady) 후 조회하고 재동기화 때 캐시를 비우도록 수정(로딩 중에 탭을 열면 시간 초과·입고 누락). 확인: 사이드바 22개 JS 오류 0, Export 9곳, 첫 로딩 6.7초·Supabase 19건·콘솔 오류 0. v=20261218g

## 2026-12-18 로딩 속도 재검증
- 원인 측정: 요청이 Cloudflare FRA 경유 → DB는 ap-southeast-2(시드니). DB 직접 왕복 0.37초, 1행 REST 조회·auth health도 0.5~1.7초, DB 실행은 30~60ms. 지연의 대부분은 코드가 아니라 네트워크 구간.
- 수정: 결과를 아무 데서도 읽지 않던 bom_iso_list 시작 조회 제거(7→6건), Valve BOM 페이지 2000→5000, Support 필터 목록 2곳 구간 병렬 조회.
- 보류: 대시보드 선조회는 2026-12-10에 시험 후 기각(재시도 금지). DB 리전 이전은 사용자 결정 사항.

## 2026-12-18 조회 재시도 대기

- 뷰 실행은 평소 0.2초 안팎(첫 회 최대 0.9초)이라 조회는 고치지 않음.
- DB가 일시적으로 느려지면 3초 제한(anon)에 걸리는데 즉시 재시도가 겹치므로 `fetchWithRetry`에 1초·3초 대기 추가.
- 로컬 확인 때도 시작 화면에서 bom_agg·bom_desc·v_iso_stage_status가 시간 초과 후 재시도로 성공. 동시 조회가 원인인지는 미확인.

## 2026-12-19 로딩 실패 재점검
- 증거: anon statement_timeout 3s. 공용 DB(100MB, 작은 사양)의 누적 시간 상위는 construction(ipcs-control) 조회. 운영 서버 첫 요청 23초, 이후 0.4초(Render 잠자기로 추정).
- 코드 원인: 래퍼 없는 조회는 500에 재시도 없음, pl_updates 실패를 삼켜 전 PKG가 입고로 계산, 시작 조회 실패가 0/부분 값으로 표시.
- 수정: createClient의 fetch에서 GET/HEAD 재시도(1·3초)+20초 제한, 라이브러리 재시도 끔, 시작·Dashboard 실패 시 Reload 안내, 부분 데이터 사용 금지.

## 2026-12-19 DB 부하·접속 지역
- 지역 왕복(이 PC, TCP 연결 중앙값): 프랑크푸르트 117ms, 싱가포르 264ms, 서울 356ms, 시드니(현재) 368ms.
- anon 누적 조회 시간: construction 33% 이상(other의 RPC 포함 시 더 큼), public(ipcs-material) 15%.
- v_iso_stage_status는 호출마다 약 0.55초+임시파일 10MB. Dashboard 재조회를 60초 재사용으로 줄임.
- 리전 이전(새 프로젝트+데이터 복원+전 모듈 URL·키 교체)은 사용자 확인 전 실행 안 함.

## 2026-12-19 프랑크푸르트 이전 검토 (무료 요금, 조회만 수행)
- 조직은 Free. 활성 프로젝트 2개(시드니 ognhv…, 도쿄 ccgt-trukistan)로 한도가 차서 새 프로젝트를 만들려면 하나를 Pause 해야 함.
- 옮길 대상: DB 100MB(PG17). public(표 15·뷰 27·함수 5), construction(표 9·matview 1·함수 22), pms(표 2), drawing(표 1), material(함수 1), RLS 51개. auth 사용자 0, storage 객체 0(public 버킷 drawings).
- 순서: 새 프로젝트 → 리허설 복사·검증 → 입력 중지 → 최종 복사 → 각 모듈 주소·키 교체 → 확인. 시드니는 검증 완료까지 보존(되돌리기 = 주소·키 원복).
- 상태: 사용자에게 ccgt-trukistan Pause 여부 확인 대기. 변경한 것 없음.
- (사용자 승인) ccgt-trukistan(krvrpryfyralblwtjpxq) Pause 요청 성공. 프랑크푸르트 무료 프로젝트 ipcs-frankfurt(qlcvatdgvvuoflsxhjfq, eu-central-1) 생성. 시험 복사는 사용자가 새 DB 비밀번호를 설정해 .env에 FRA_DB_URL(Session pooler)을 넣은 뒤 진행.
- 시험 복사 완료(scratch/fra_copy.py, 대상이 비어 있어야 실행됨). pg_dump 내려받기는 권한 검사에서 차단되어 psycopg2로 복사. 검증(fra_verify.py) 66항목 중 차이 2건: v_iso_drawing_bom_diff 별칭 표기, bom_mat12_agg의 DISTINCT ON 임의 대표값(원본부터 그런 것, 수량 동일). API 역할 설정(search_path, pgrst.db_schemas)도 복사.
- 시험 사본(scratch/fra_site)으로 22개 화면 오류 0, 요청 중앙값 194ms(시드니 원본 862ms). 쓰기와 다른 모듈은 미시험.
- 운영 서비스는 실제 코드·시드니 그대로. 전환은 사용자 확인 대기. 전환 때는 대상을 비우고 최종 복사 필요. ccgt-trukistan 복원은 시드니를 Pause 해야 가능(무료 2개 한도).
- (사용자 승인) 최종 복사·검증 후 ipcs-material 접속처를 프랑크푸르트로 전환. 로컬 .env의 SUPABASE_DB_URL도 교체(시드니는 SYD_DB_URL). ipcs-control은 Render 환경 변수·로컬 .env 교체. PMS(ccgt-pms)는 service_role 키를 사용자가 넣은 뒤 전환. 시드니 Pause는 그 뒤.
- 전환 결과(2026-12-19): ipcs-material(a294a2f)·ipcs-control Render 배포 live, control 조회 RPC·표 결과 시드니와 동일. 남음: ccgt-pms 주소·service_role 키(사용자 입력) → 재대조 → 시드니(ognhv…) Pause → ccgt-trukistan Restore.
- KPI 오류(사용자 발견): 새 프로젝트 API Max rows가 1,000(시드니 10,000)이라 잘림. authenticator에 pgrst.db_max_rows=10000 설정, control 화면 API 8개 일치, material 화면은 A335/SA335 표기 1건 외 일치.
- 2026-12-19 완료: ccgt-pms 전환(Render, sb_secret 키) 확인, 두 DB 66항목 일치 후 시드니 Pause(INACTIVE), ccgt-trukistan Restore 요청. 남음: PMS 로컬 .env(시드니 그대로), Legacy anon 키를 publishable 키로 교체(2027년 초 폐지).
- Legacy anon 키를 publishable 키로 교체(material 코드, control Render·로컬 .env). control 로컬 Python은 supabase 2.4.5라 새 키를 거부함 → pip install -r requirements.txt 필요.
- 시드니 삭제 전 점검(2026-12-19): 코드에 시드니 참조 없음, API 오류는 시험 쿼리뿐, ID 순번 정상, VACUUM ANALYZE 28표, control 테스트 265개 통과. testpkg_pid_links 실패는 도면 서비스 재배포 중 일시 실패(회복 확인). 데이터 백업 c:/Users/PCLOVE/Downloads/ipcs-db-backup-20261219(28표 172,650행). .env의 SYD_DB_URL 제거. 시드니 삭제는 사용자가 화면에서 실행.
- 검토 의견: Render 서비스(싱가포르)와 DB(프랑크푸르트)가 떨어져 control·PMS의 서버 조회는 왕복이 길어짐. 화면에서 직접 조회하는 material은 해당 없음.
- 2026-12-19 시드니 프로젝트 삭제 확인(Supabase 목록에 ipcs-frankfurt, ccgt-trukistan만 존재). 서비스 응답 정상.
- finish(2026-12-19): 임시 파일 정리, tools/backup_db.py 추가(백업 도구), 문법 검사 통과.

## 2026-12-19 Valve 원본 PL 대조 정정
- PGU-DE-0474. BOM Tag가 붙어 있던 1" 17건(B1/B2-MV-524xx·525xx)을 원본대로 SPARE-037~053으로 복원, DN50 SPARE 5건 추가(054~058). 원본 126 EA와 일치. 17개 Tag는 BOM에 있어 Shortage가 됨.
- PGU-DE-0521. B0-MV-35101/35105 (10" Gate CF8 CL150) 신규 등록. BOM에는 없음.
- 0364·0390은 BOM 연결 유지를 위해 그대로 둠. 0474의 CL600 표기(원본 150#)는 BOM도 CL600이라 확인 대기.
- 백업 scratch/BACKUP_receiving_0474_0521_20261219.xlsx, 스크립트 scratch/fix_valve_0474_0521_20261219.py.
- PGU-DE-0474 등급을 원본 150# 기준 CL150으로 정정(receiving, BOM, 검토 Excel). 위의 CL600 확인 대기는 종결.
- 다음 작업. Valve 전체를 도면으로 다시 검증 예정(사용자, 2026-12-19). SPARE로 되돌린 17개 Tag의 Approval과 BOM CL600 표기도 함께 확인.
- PGU-DE-0572 Tag & Name Plate 1→36 EA 정정(원본 기준). 명판에는 Tag 번호가 없음. Tag 교체 후보는 BOM 미입고 1" LO Ball Valve 18개와 0474 1" SPARE 53개(사용자 지정 대기). 확인 대기. 0586 TAG PLATE 66 EA(DB 1), 다른 Valve PL의 부속 수량 차이.
- Valve PL 수량 대조 정정. 누락 SPARE 42건(0191 1, 0390 9, 0454 10, 0540 22) 추가, 0536 부속 29행 수량, 0586 명판 66 EA·Valve 8개 CL150 RF(BOM 포함). 0562는 명판 Tag를 SPARE에 붙인 문서라 유지(Valve 행이 원본보다 13 많음, 확인 대기). 검토 Excel에 Retag Check 시트 추가. 백업 scratch/BACKUP_valve_pl_diff_20261219.xlsx.
- 최적화·재검증(2026-12-19). 무결성(중복 id·Tag, 수량 0, 필수값) 0건, 전 화면 JS 오류 0건(favicon 404만). 미입고 Valve 20건은 LO Ball 18 + B1/B2-MV-32491 Globe 2(Retag Check에 추가). 코드 변경 없음.

## 2026-12-21 LO 1" Ball Valve Retag
- BOM CL600 18개(B1-MV-52451~453·465~468, B2-MV-52454~456·465~468·561~564)를 CL150으로 정정. 근거는 ISO 18장의 상대 플랜지 CL150 SWRF. P&ID(CCP-PW-B052-PR-007 C01E)에는 압력 등급 표기를 찾지 못함.
- PGU-DE-0474 1" CL150 SPARE 18개에 위 Tag 배정. Ball Shortage 18→0, Spare 67→49. 현장에서 SPARE 명판 150# 확인 필요.
- 검토 파일 Retag Check에 18건 `CL150 확정` 기록, Globe 2건(B1/B2-MV-32491)만 남음. 백업 scratch/BACKUP_retag_lo_ball_20261221.xlsx, 스크립트 scratch/retag_lo_ball_cl150_20261221.py.
- 32490 명판(PGU-DE-0562)을 B1/B2-MV-32491로 배정(사용자 지시). 입고 2행 추가, Remark에 명판 번호 기록. 0562 Valve DB 359행(원본 본체 344) — 실물 확인 필요. 백업 scratch/BACKUP_VALVE_REVIEW_PL_20261221_32491.xlsx, 스크립트 scratch/assign_32491_20261221.py.
- finish(2026-12-21): 앱 코드 변경 없음, 문법 검사 통과(테스트 없음), 무결성 확인(중복 id·오늘 배정 Tag 중복 0, 미입고 Valve BOM 0건), push.
- Ball Valve 도면 재확인(146003·146006): BOM 189 전부 입고. 146003 1" 150# 109 = Tag 56 + SPARE 53이고 LO 18개 Tag는 도면에 없음. 사용자 결정(2026-12-21): 지정 SPARE 18개를 설치용으로 쓰는 배정을 유지(1" 예비 35).
- finish(2026-12-21, 2차): 앱 코드·DB 추가 변경 없음, 문법 검사·무결성 확인 후 push.

## 2026-12-21 설계 최종 Valve List 대조
- 기준은 CCP-W-B000-PI-SPC-0003_C01_20261103의 VALVELIST_BOP 시트(개정 2026-10-13까지). (2) 시트는 구판, RUSSIAN 시트는 미갱신.
- 삭제 = 빨간 취소선 행 130개. REMARKS(AH)에 Deleted 기입(셀 XML만 수정). 백업 scratch/BACKUP_ValveList_C01_20261103_before_deleted.xlsx.
- SPARE 활용 576건: 0562 명판+Spare 본체 296, 당사 지정 20, Tag 본체 입고 219, 미입고 41.
- 보고서 Raw File/Valve/VALVE_FINAL_LIST_vs_PL_Report_20261221.xlsx. DB는 조회만 했고 변경 없음.

## 2026-12-21 Valve 제작 도면 규격 대조
- ipcs-drawing valve_master의 수동 밸브 도면 146001~146007 GA 페이지를 OCR해 Tag별 규격표(2,294 Tag)를 만들고 입고·BOM·설계 List와 대조. DB·원본 파일 변경 없음.
- 불일치 162 Tag. 입고 DB만 다른 것(Check 밸브가 Globe 42, End 27, 3"가 4"로 5), 설계 List만 CL600인 Ball 66(도면·입고·BOM CL150), 도면과 설계가 다른 것(A105/WCB 16, F91/C12A 4 등).
- 도면에서 못 찾은 Tag 582(그중 PL 0562 입고 357, 146001 개정본 필요).
- 보고서 Raw File/Valve/VALVE_DRAWING_SPEC_REVIEW_20261221.xlsx, 스크립트 scratch/valve_dwg/(ocr, ocr_hi, parse, report).
- (사용자 지시) 입고 DB 74행을 도면 기준으로 정정(Globe→Check 42, End 27, Size 4"→3" 5). 백업 scratch/BACKUP_receiving_valve_dwg_spec_20261221.xlsx, 스크립트 scratch/fix_valve_dwg_spec_20261221.py. B1/B2-MV-34318은 End만 RF로 정정, Class(도면 CL150 / DB·BOM CL600)는 설계 확인 대기.
- List만 CL600인 Ball 66개는 원본 PL 0474도 150#로 확인. 설계 List 정정 대상.
- (사용자 확정) 3" 이상 대구경 밸브 Body는 A216-WCB 또는 WCC. 30104~07·31104~07 16개는 PL(PGU-DE-0391)의 WCB가 맞고 도면 146005의 A105 표기가 오류. DB·BOM 변경 없음.
- (사용자) 설계 List Ball Rating 600#→150# 66개는 설계 List가 별도 변경 예정이라 검토에서 제외.
- PL 0391 원본의 오타 A127-C12A → A217-C12A 수정 완료(Detail PL, VALVELIST_BOP). 백업 scratch/BACKUP_PL0391_before_typo_20261221.xlsx. DB·BOM은 원래 A217-C12A.
- 발견: PL 0391 VALVELIST_BOP 시트의 SAMSHIN DEVIATION 열에 A216-WCB=>A105, A217-C12A=>A182-F91, 비고 "단조로제작"이 있음. 도면 146005의 A105/F91 표기는 제작사 단조 변경을 반영한 것으로 보임. 앞의 "도면 표기 오류" 판단은 재검토 필요(실물 각인·MTR, Deviation 승인 여부).
- (사용자) 단조 변경 승인. 28 Tag(3" Gate 24는 A105, 26101·26439는 F91)를 입고 DB, BOM, PL 0391 Detail PL, 설계 List에 반영. 옛 Tag 35108/35109/35113/35114는 30112/30113/31112/31113. 앞의 "도면 표기 오류" 판단은 폐기.
- 대조 보고서에 Summary(Type×Size: BOM·입고·Surplus), Summary 상세, 설계 확인 시트 추가(scratch/valve_dwg/summary.py). BOM 2,963 / 입고 3,154 / Surplus 191(Spare 160, BOM에 없는 Tag 31) / 미입고 0. 사용자 최종 검증 후 DB 업데이트 예정. report.py를 다시 돌리면 summary.py도 다시 실행해야 함.

## 2026-12-24 최신 Valve List(CCP-W-B000-PI-SPC-0003 C01) 정리와 BOM·입고 대조
- 원본 Raw File/Valve/CCP-W-B000-PI-SPC-0003_C01_20261103.xlsx는 변경하지 않음. 결과 엑셀 4개는 Raw File/Valve/에, 재생성 스크립트는 scratch/valve_list_20261224/(build → linefix → diff → status → final 순서, verify2로 원본 대조).
- 취소선 행: 행 안의 값 있는 셀 절반 넘게 취소선이면 삭제. BOP 134행, RUSSIAN 숨김+취소선 25행. Tag 매칭은 공백·괄호 무시. RUSSIAN 병기 값은 첫 줄(영문)만 사용(둘째 줄은 모두 러시아어로 확인).
- (사용자) BOP vs RUSSIAN 비교에서 INSTALLATION, REV, P&ID DESCRIPTION, LIMIT SWITCH, VALVE DESCRIPTION, REMARKS, BODY MAT'L 차이는 무시. 남는 차이는 Tag 유무뿐(BOP Only 26, Russian Only 6, 그중 4개는 BOP에서 취소선 삭제된 Tag).
- 총괄(Master) = BOP 정리본 + Russian Only 6 = 2,761 Tag. (사용자) B2 Tag에 B1 라인 번호가 들어간 324건은 DB BOM 값으로 교정(주황색). B1-MV-27506, B0-MV-46145의 호기 차이 2건은 미교정, 설계 확인 대기.
- (사용자) MOV/PSV/TCV/PCV/FV/PV/FCV/LCV/TUBE/DE 270개는 특수 밸브로 별도 납품 — Valve 검토 대상에서 제외.
- DB Valve BOM 2,693(특수 제외) vs Valve List 2,761: Valve List에만 있는 Tag 68(BOM 누락인지 설계 추가인지 미확인), 값 차이는 Line No.뿐(770).
- 입고(Temporary 제외) 2,709 / 미입고 52. 대체 후보는 BOM·List에 배정 안 된 SPARE(사양 완전 132, 불완전 32는 미사용). 같은 종류·사이즈·재질·등급(플랜지 밸브는 플랜지 등급)·끝단이면 Same spec, 1:1 배정 → 대체 40(설계 승인 필요, 4개는 끝단 확인 필요), 추가 구매 12.
- 수정 BOM의 SYSTEM: DB 값 우선, 빈 곳은 (Tag 번호 앞 2자리, 라인 코드, P&ID 시스템명)이 95% 이상 한 값일 때만 보완(DB 값으로 검증 99.5%). 255개 보완, 46개 미확정(비움). DB bom.system은 변경 안 함.
- 변환 오류 점검: 숫자가 텍스트로 저장되던 문제와 원문 이중 공백 축소를 수정해 재생성. 원본·DB와 칸 단위 대조 불일치 0.

## 2026-12-24 화면 수정 (Material Status·Receiving·BOM)
- Material Status Valve/Speciality/Support: Tag·ISO Drawing 드롭다운 삭제, Search에서 Tag·ISO 부분 일치. 필터 순서 System → PKG … Status → Shortage/Surplus. Valve/Speciality Material을 Mat 1·Mat 2로 분리.
- Receiving Valve/Speciality/Spare, BOM 메인·Spool·Support 표 제목 옆에 "(N items)"(필터 적용 후 행 수) 표시. BOM 탭 표의 Category 열 삭제(탭이 이미 카테고리별).

## 2026-12-25 32490 명판 재배정
- (사용자 지시) PL 0562의 32490 명판을 B1/B2-MV-32490에 다시 배정. 12-21에 32491로 넣은 입고 2행(id 15898, 15899)의 tag·parent_tag를 32490으로 바꾸고 Remark 삭제. 최신 Valve List에 32490(CCW SUPPLY HDR TO ST LO COOLER #B DRAIN)과 32491(ST COOLER #A TO CCW RETURN HDR DRAIN)이 별개 밸브로 있어 "번호 오기" 전제를 폐기.
- 영향: DB BOM에 있는 B1/B2-MV-32491은 미입고(앱 Valve Shortage +2), 32490은 BOM에 없는 Tag라 앱 Valve 화면에는 안 보임. 엑셀 최종 정리에서는 32491을 GLOBE 1" Spare로 대체(Tag Plate 필요), 미입고·대체·추가 구매 수는 그대로(52/43/9).
- 백업 scratch/BACKUP_receiving_32491_before_reassign_20261225.csv, 스크립트 scratch/reassign_32490_20261225.py. 12-21 도면 대조 보고서(VALVE_DRAWING_SPEC_REVIEW_20261221)의 32491 표기는 당시 기록이라 그대로 둠.
- (사용자 지시) B1/B2-MV-32490을 Valve BOM에 추가(2,963→2,965). Valve List RUSSIAN 시트 값(CCW, `1"-WD-B1/B2-32/490-GB1-PP`, GLOBE VALVE, A105, DN 25, CL600, SW). 32/490 라인 ISO는 ipcs-drawing·Joint Master 모두 없음 → iso_dwg_no 비움, iso_check=R. 입고(0562)와 Tag 매칭 확인. 스크립트 scratch/add_bom_32490_20261225.py, 등록 규칙 문서에 재적용 항목 추가. 엑셀 재생성: 당초 BOM 2,695, Valve List에만 있는 Tag 66, 나머지 숫자 동일.

## 2026-12-25 Valve 신규 BOM 확정 작업 (엑셀만, DB 미반영)
- 사용자 지시: 새 BOM 셋팅 중에는 기존 DB BOM·등록 규칙을 적용하지 않음. 32490 정리로 바꿨던 DB(BOM 삭제·0562 입고 재배정)는 백업으로 복구(scratch/restore_32490_32495_20261225.py), 관련 문서 커밋은 revert.
- master 파일 `Raw File/Valve/BOP_BOM_vs_Verification_20261225.xlsx` — 사용자가 Summary 시트를 지우고 BOP 시트 열을 재배치함. Compare는 make_live.py로 만든 수식(시트별 6,000행까지, B열 Tag 연속 입력 필요). 수정은 이 파일에서 직접 하고 Excel COM으로 재계산·검증.
- 스크립트 scratch/valve_bom_3d_20261225/: 현재 쓰는 것은 make_live·apply_ver_line·fix_ver_size·fix_29510_type·fix_last3·excel_32490_35161·delete_russian_only·add_speciality_sheet·format_fix·size21_*·query. build.py·verify_list.py·compare_verify.py는 사용자가 지운 중간 파일(BOP_BOM_vs_3D*, Verification_Valve_List_20261225.xlsx)을 쓰거나 읽으므로 다시 실행하지 말 것.
- ISO Review 파일의 Valve Size 칸은 Line size가 적힌 경우가 많아 신뢰 낮음(21건 중 15건 오류). ISO PDF 공개 링크는 scratch/iso_ocr/todo.json, OCR 색인은 scratch/iso_ocr/json.
- 주의: openpyxl로 다른 파일의 셀 `_style`을 복사하면 저장 중 실패하고 파일이 깨짐(1회 발생, 백업으로 복구). 저장은 임시 파일에 먼저 한 뒤 교체.
- 백업: Raw File/Backup/BOP_BOM_vs_Verification_20261225_before_*.xlsx(단계별).

## 2026-12-27 Verification 갱신 재검토와 확정 Valve BOM 파일
- master가 `Raw File/Valve/Valve Data/`로 이동됨. 사용자가 Verification 시트를 갱신함(2,601→2,619행). Source·3D LINE 열 삭제, SYSTEM·ISO DRAWING 168건 보완, 열 이름 TYPE·SIZE, Remark 새 값(By Vendor 23, ISO 없음 20, Steam Blowing 18, Tag 명기 오류·ISO 표기 오류 각 1). Steam Blowing 'Drain Valve' 18행(Tag 없음, 같은 이름 반복)을 추가함.
- Compare 보정: M열(VER SOURCE)은 지워진 Source 열을 가리켜 #REF! → 비우고 숨김. T열은 Verification only 행을 Calc 순번으로 찾게 바꿈(같은 Tag 반복 행이 모두 첫 행을 가리키던 문제). 백업 Raw File/Backup/BOP_BOM_vs_Verification_20261225_before_20261227.xlsx.
- 결과: 일치 2,512, 차이 2, 삭제 후보 241, 추가 후보 105(이전 87 + Drain Valve 18. By Vendor 23은 BOP에 없음).
- 확인 필요(데이터는 손대지 않음): B2-MV-343443은 B2-MV-34433 오타로 보임(Line 34/433, BOP에 34433 있음). B1-MV-32/435는 B1-MV-32435와 Line·ISO가 같은 중복 행. B0-MV-35151/37174는 12-25에 BOP 기준으로 맞바꿨던 값이 ISO 값으로 되돌아가 차이 2가 다시 생김. Type·Size 빈칸 11행(B2-MV-30318~25, 42401/02, B1-MV-33401)은 비교 안 됨.
- 특수 밸브: C01 VALVELIST_BOP에는 MOV/PSV 등이 없음(예전 270은 DB BOM 숫자였음). 새 자료 원칙에 따라 ISO Review 파일 Valve 시트의 특수 밸브 270(262 + HP/LP TBS D-TUBE 8)을 쓰고, Verification과 같은 규칙으로 Approval N 3(B1-MOV-26002, B2-MOV-26001, B2-PSV-32006)은 뺌 → 267. Approval 빈칸 2(B0-MOV-38001/38002, INTEGRA SCOPE)는 Remark에 표시하고 포함. 데이터가 빈 HSB-MOV-00001·LSB-MOV-00002는 제외. TYPE은 Tag 접두어(MOV, PSV…, TUBE).
- master에 `Special Valve List` 시트를 추가하고(Verification 다음), 확정 BOM `Valve_Confirmed_BOM_20261227.xlsx`는 두 시트를 외부 링크로 이어 붙임(Verification 4,000행·특수 1,000행·합계 5,000행까지). Verification 시트 중간에 빈 Tag 행이 있으면 그 뒤가 밀리므로 행을 연속으로 둘 것. 검증: 값 2,886행 일치, master 닫힌 상태 링크 갱신, master 수정 즉시 반영(저장 안 함) 확인.
- Excel COM 주의: 한국어 Excel에서 NumberFormat='General'은 실패함. 첫 실행에서 ClearContents가 반영 안 된 적이 있어 저장 후 openpyxl로 다시 확인할 것.
- (사용자 지시) 확정 BOM을 `Raw File/Valve/Report/Fixed BOP Valve List (261026).xlsx`로 옮김(Excel SaveAs로 링크 경로 재설정, 새 위치에서 링크 갱신·값 2,886행 일치 확인, 이전 파일 삭제). 재생성 시 build_confirmed.py 출력 경로를 이 파일로 줄 것.
- (사용자 결정 2026-12-27) ① B2-MV-343443→B2-MV-34433 오타 수정 ② 중복 행 B1-MV-32/435(1070행) 삭제 ③ B0-MV-35151/37174는 사용자가 검증한 Verification 값을 그대로 씀(12-25의 'BOP 기준·Tag 뒤바뀜' 판단 폐기, BOP 시트는 원본 값이라 Compare 차이 2는 남음) ④ Type·Size 빈칸 11행은 사용자 추가 검증 예정, 유지. 스크립트 fix_typo_dup.py, 백업 Raw File/Backup/BOP_BOM_vs_Verification_20261225_before_typo_dup_20261227.xlsx.
- 주의: Verification 행을 지우면 숨김 Calc A·B열 수식이 #REF!·한 칸 밀림이 생김 → 삭제 후 A2:A6001, B3:B6001 수식을 다시 채워야 함(fix_typo_dup.py 참고). NO.는 행 번호로 다시 매김. Report 파일은 링크 갱신 후 저장해야 저장 값도 최신이 됨.
- 결과: 일치 2,513 / 차이 2 / 삭제 후보 240 / 추가 후보 103. 확정 BOM 2,885(Valve 2,618 + 특수 267), Report 파일 값 일치 확인.
- (사용자 지시 2026-12-27) Compare에서 특수 밸브·Drain Valve 제외 — 특수 밸브는 원래 Compare 대상이 아니고, Calc A·B 수식에 'Tag에 -MV- 또는 -NV- 포함' 조건을 추가해 Drain Valve 18행을 뺌(compare_exclude.py). 추가 후보 103→85. Verification·Fixed BOP Valve List의 Drain Valve 행은 그대로.
- Fixed BOP Valve List vs ISO 검증 대조(iso_check.py → Report/Fixed BOP Valve List vs ISO Check (261227).xlsx): 기준 ① ISO Review 파일 Valve 시트(ISO 도면 검증 결과) ② 12-05 ISO PDF OCR 색인(scratch/iso_ocr, match.find 정확일치 규칙). ISO Review에 값이 있고 N이 아닌 행 기준 차이 0(12-25 Size 정정 15만 표시). OCR은 Control Valve가 IA(계기 공기) 도면에도 Tag가 적혀 있어 'IA 도면에만'은 B등급으로 분리. 차이 라벨에 ', '를 넣으면 등급 판정 split이 깨짐(한 번 발생, 수정).
- (사용자 도면 확인 2026-12-27) 5건 Verification 반영(fix_iso5.py, 주황, Remark 'ISO checked 12-27 (was …)'): B1-NV-31202B ISO B131-BWF-008-2·Line 6"-BWF-B1-31/008-BB1-HC, B2-MV-30103A ISO B230-BWF-014-1·Line 4"-BWF-B2-30/014-GB1-HC(Line은 도면 메타 값), B1-MV-12001/12003·B2-MV-52165 ISO 채움. 백업 …_before_iso_fix5_20261227.xlsx. iso_check.py는 Remark에 'ISO checked'가 있으면 ISO Review와 달라도 A등급에서 뺌. OCR Confirmed 2,626, To Check 208(A 28, B 180).
- 발견: B1-NV-31202A도 Line 30/007·ISO B130-BWF-007-2로 31202B와 같은 오기 의심 — OCR이 B131-BWF-007-2(6"-BWF-B1-31/007)에서 'B1MV31202A'(NV→MV 오독)를 읽음. B130-BWF-007-2에는 B1-NV-30202A가 있음. 사용자 확인 전이라 미수정.
- (사용자 지시 2026-12-27) Valve A등급 6건 + B1-NV-31202A 반영(fix_iso7.py, 주황, 기존 Remark 뒤에 'ISO checked 12-27 (was …)'). 백업 …_before_iso_fix7_20261227.xlsx. 결과 OCR Confirmed 2,632, To Check 202(A 22 전부 특수 밸브, B 180). B1-NV-31202A는 OCR이 NV를 MV로 읽어 정확일치 규칙상 B등급(Not found)으로 남음 — 정상.
- (12-27) ISO Check 파일에 'B - ISO Not Verified' 시트 추가(iso_check.py가 매번 생성): B등급 중 Not in ISO Review·Approval N·blank 24건(전부 Valve), 도면 PDF 링크와 노란 Check Result 칸.

## 2026-12-28 By Vendor 분리, ISO 검토 결과 자동 반영
- (사용자 지시) Remark에 'By Vendor'가 있는 23행은 ISO에는 있으나 Vendor 공급이라 BOM에서 제외하고 Fixed BOP Valve List의 'By Vendor' 시트로 분리. Confirmed BOM 2,885→2,862(Valve 2,595 + 특수 267). master Remark 기준 수식이라 표시를 넣고 빼면 자동 이동. 'Vendor Bypass V/V'(MOV 4)는 다른 표현이라 BOM에 유지.
- (사용자 지시) ISO Check 파일의 'Review' 시트(기존 'B - ISO Not Verified' 대체, 201행: Priority 1=24, 2=22, 3=155) 입력값을 BOM이 외부 링크로 Tag 기준 반영. OK→Remark만, Change→ISO/Line 교체+이전 값 기록, Not on ISO→값 유지+Remark. Size는 자동 반영 안 함. master 값은 바꾸지 않음.
- 스크립트 scratch/valve_review_20261228/(iso_check·build_confirmed·make_pdf·test_link, 실행 경로는 run.sh). valve_confirmed_20261227의 같은 이름 스크립트는 이제 쓰지 말 것(By Vendor·Review가 사라짐). iso_check 재실행 시 Review 입력값은 보존됨(시험 확인).
- 주의: BOM 링크 중 master 쪽은 절대 경로로 저장되어 다른 PC에서 갱신 안 될 수 있음 → 회사에서는 ISO Check 파일만 입력해 덮어쓰기. Review 시트 B·K·L·M 열 위치와 파일 이름 변경 금지.
- 검토용 PDF: Report/Valve ISO Review List (261228).pdf(1·2순위 46건). 백업 Raw File/Backup/*_before_review_link_20261228.xlsx.
- (사용자 지시 2026-12-28) Confirmed BOM 시트를 DB bom 테이블 형식으로 변경: mat_code~iso_check 12열 + Remark(M). Valve 정보(Mat'l·등급·End)는 master 'BOP BOM (Line Fixed)'에서 Tag로 링크. 설명 `TYPE VALVE, MAT, DN n, CLn, END`, 플랜지형은 플랜지 등급. DB에도 있는 2,452 Tag에서 설명·mat1 차이 0. 자체 Type·Size·구분은 숨김 Link 시트 BL~BN(iso_check.py가 읽음).
- BOP 시트에 없는 24 Tag(By Vendor 제외)는 C01 원본 VALVELIST_BOP의 Deleted 행에서 정보를 가져오고 Remark 'Deleted in BOP Valve List C01'. 35151/37174는 Verification 결정에 맞춰 BOP 정보를 서로 바꿔 읽음(Link BC:BD). Valve 정보 없음 323(특수 267, MV 38, Drain Valve 18)은 '-'와 노란색.
- iso_check 규칙: ISO 빈칸+'ISO 없음' 또는 Review 'Not on ISO' = N(15), Review Priority 1 미완료 = R(21), 나머지 빈칸. DB는 변경하지 않음(형식 확인·대조용 읽기만).
- (사용자 지시 2026-12-28) 특수 밸브 263은 현재 DB BOM의 설명·mat1·mat2로 채움(예외적으로 DB 값 사용 승인). 값은 master 'Special Valve List' J~L열에 저장, BOM은 링크. DB에 없는 4건(B1/B2-MOV-34012·34014)은 '-'. 목록 Size와 DB DN이 다른 9건은 Remark 'Size differs: list / DB'.
- (사용자 지시 2026-12-28) C01 Deleted 24건은 master Remark에 'By Vendor; Deleted in BOP Valve List C01'을 넣어 By Vendor 시트로 이동. Confirmed BOM 2,838(Valve 2,571+특수 267), By Vendor 47, Valve 정보 없음 60. 스크립트 fix_special_vendor.py(1회용), 백업 *_before_special_vendor_20261228.xlsx.
- (사용자 승인 2026-12-28) Size 차이 9건 원본 확인 후 master 정정(fix_size_mat.py): PCV-46081 8", LCV-35083 3", MOV-26012 2"(PL 0363·0072 = DB), PCV-27081/27082는 ISO `18X16"`라 설명 DN 450/DN 400(PL 0138에는 Size 없음). 재질 A192-F91은 DB 오기 → PL대로 B1-MOV-26001 SA182-F91, 26003·26004·26012 A182-F91. DB에는 같은 오류가 남아 있음(BOM 확정 후 정정).
- (사용자 승인 2026-12-28) C01 Valve List에 있으나 ISO·3D에 없는 240 Tag → Fixed BOP Valve List 'Pending Design' 시트(합계 제외). 238건은 밸브 본체 입고 완료, 미입고는 B0-MV-35161/35162. 계기 Root Valve가 많아 회신 전 삭제 확정 금지. Verification에 Tag를 추가하면 Confirmed BOM으로 자동 이동, BOP 시트에서 지우면 사라짐.
- 설계 질의 `Raw File/Valve/Valve Data/Design_Query_Valve_20261228.xlsx`(make_query.py): Q1 240건 Keep/Delete, Q2 38건(ISO/3D에는 있으나 C01에 없음, 32건은 ISO에서 Tag 확인, 입고 0). Q2 중 7건은 번호만 다른 같은 밸브 의심(24107↔34107, 36044↔36131, 40083↔40183, B1/B2-35405↔35432, 42434/42435↔32434/32435). 이전 질의 파일은 Backup으로 이동. 발송 기록 없음.
- (사용자 지시 2026-12-28) 확인할 파일이 흩어져 복잡하다 → `Report/Fixed BOM Check List (261228).xlsx` 하나로 통합. 시트 1 중복 Tag 10, 2 목록에 없는 Valve 30, 3 설계 확인 238, 4 사양 5. 검증이 끝난 것은 넣지 않음. ISO Check 엑셀·검토 PDF·Design_Query는 입력이 없음을 확인하고 Backup으로 이동.
- 답 → 숨김 시트 Apply(Tag별 Action) → Fixed BOM Link(CK:CS)로 자동 반영. Action: N Tag 변경, R 제외, V By Vendor, A 포함, P 설계 확인으로, K Keep, D Delete, X 다른 Tag로 처리됨. BOM의 미답변 행은 Remark 'Open: Check n'. 사본 시험 통과(2,838→2,855, By Vendor 48, Pending 195 예상과 일치).
- ISO 미검증(R)이던 행은 도면을 직접 보고 종결(35405 2건만 시트 1로 이관). 오기 2건 master 정정: B0-MV-40185 → IA-010-14, B1-MOV-26012 → B126 ST-497-1·2" 라인. 도면 Tag 오타로 판단해 BOM Tag를 유지한 것: B2-MV-34433(도면 3434433), B2-NV-31202A·B2-NV-52209(도면은 MV).
- 중복 10쌍은 도면에 Valve가 1개뿐이고 입고 Tag가 BOP List Tag와 같음. B2-MV-35401/35402는 CH-401/402 도면의 Tag 오기로 보임(암모니아 라인 SS316은 42401/42402). 사용자 답 전에는 BOM을 바꾸지 않음.
- MOV-34012/34014 4건은 PGU-DE-0364(T-Type Globe Valve 2")로 입고됨, PL에 재질·등급 없음. Steam Blowing Drain Valve는 C01 2890~2891행(2" GATE 15, 1" GLOBE 7, A105 CL600 SW)과 PL 0611(15개) 근거로 사양을 채우고 2" 종류만 질문.
- 재생성: scratch/valve_review_20261228/run.sh check | bom. check는 답이 입력돼 있으면 중단됨.
- (사용자 승인 2026-12-28) 중복 Tag 10건 모두 제안대로 반영(answer_dup.py): Tag 변경 4(B0-52565→B1-52565, B1-24107→34107, B2-36044→36131, B2-40083→40183), 제외 4(B1/B2-35405, B2-42434·42435), 설계 확인으로 이동 2(B2-35401·35402). Confirmed BOM 2,832, Pending Design 238, iso_check R 0. master의 Verification 시트는 그대로 두고 확인 파일의 답으로만 적용됨. 확인 파일을 다시 만들면 이 답이 필요하므로 삭제 금지.
- (사용자 지시 2026-12-28) Steam Blowing Drain Valve 2" 14건은 PL 0611 공급품 기준으로 확정 → GATE. PL 원본에는 종류·Size 표기가 없고(단조 수동 밸브 600# 이하, ST-BLOWING 15개), C01 2890행 GATE 2" A105 600# SW 15개와 수량이 일치해 GATE로 판단. BOM 14, 공급 15(1개 여유). 1" 4건은 GLOBE 유지(C01 2891행).
- (사용자 승인 2026-12-28) 설계 List에 없는 30건은 모두 ISO 도면에서 Tag 직접 확인. 이 중 B1/B2-MV-34409·34410·34411·34412·34499는 도면에 BY VENDOR 표기 → By Vendor(확인 파일 답으로 적용).
- (사용자 승인 2026-12-28) ST-481 도면의 27421~27424는 LS 27011A/B Root Valve로, C01의 27324~27327(입고 완료)과 같은 Valve. master Verification에서 B2 4건 Tag 변경, B1 4건 추가(B1 27421~27424는 ST-422~424의 다른 Valve라 유지). fix_st481.py, 백업 *_before_st481*. 결과 Confirmed BOM 2,826, By Vendor 57, Pending 230. make_check.py는 이제 기존 답을 이어받아 재생성함.
- 교훈: 시트 3의 "도면에 없음"은 Tag 기준이라, 도면 Tag 오기 때문에 실제로는 도면에 있는 Valve가 더 있을 수 있음(특히 계기 Root Valve).
- (사용자 지시 2026-12-28 "계기 번호로 도면 대조해서 더 줄여줘") 도면에 그려진 Valve인데 이웃 라인의 Tag가 적힌 16건을 라인·도면 제목·입고 Tag로 확인해 C01 Tag로 정정. 추가 14(B0-38409, B1-31403B·31404B, B2-27401, B1/B2-51103~51106·NV-51202), Tag 변경 2(B1-51143→51142, B2-51144→51141; 시트 2와 시트 3에 같은 Valve가 따로 있었음). B2-51101·51102·NV-51201의 ISO는 LN-204→LN-202, B1-36143은 UW-051-1(도면 Tag 36137). fix_isotag.py, 백업 *_before_isotag_1228*.
- FIT Root Valve 96건은 도면에 FE만 있고 Root Valve·취출구가 그려져 있지 않아 설계 확인 유지(시트 3에서 별도 묶음). 윤활유 탱크 쪽은 LO-009·LO-026이 LUBE OIL TP(BAZIS)에서 끝남. Sampling 4건은 호기마다 한 조만 도면에 있어 중복으로 보임.
- 불일치(미수정, 보고함): B2-MV-30318~30325와 B1-MV-33401은 ISO가 없는데 Verification List에 있어 BOM에 포함, 같은 종류의 다른 호기 Tag는 Pending. 설계 답에 맞춰 함께 처리할 것.
- 교훈: Excel COM으로 master를 연 세션에서 이어서 BOM을 열면 저장 후 닫기에서 멈춤 → master와 BOM은 Excel 세션을 따로 열 것.
- (사용자 규칙 2026-12-28) P&ID에서 Valve Tag 옆 `*`는 Vendor 공급분(범례: MARKED ITEMS ARE TO BE SUPPLIED BY VENDOR/SUB SUPPLIER, 네모 안 별표는 TURBINE SUPPLIER). 도면 21종을 별표 도형으로 검출한 뒤 BOM·Pending에 있는 후보는 확대해 눈으로 확인.
- 반영 12건: B0-MV-46303~46308·46314~46317·46324·46326(펌프 PG Root Valve 등, C01·입고 기록 없음) → 시트 2 By Vendor. Confirmed 2,828, By Vendor 69, Pending 214, 시트 2 남은 2(38434·42506은 별표 없음). make_check.py STAR 목록, 백업 *_before_star_1228*.
- 보류 13건: 별표가 있으나 C01에 있거나 특수 밸브이고 우리 PL로 입고됨 → B0-MV-37427~37434·37515·37516(PL 0562), 37416(PL 0542, Pending), B1/B2-PSV-32007(PL 0191). 사용자 결정 대기, BOM은 그대로.
- 별표 오인 주의: 35322·34301·34302는 별표 붙은 Valve와 Tag 번호만 같은 다른 Valve, 36421·38145의 별표는 탱크 오버플로 배관 것, 30415는 배관 부속 것, 52145는 화살표 오검출, MOV의 별표는 구동부 옆.
- 미확인: LP(B127)·HRSG(B114) P&ID는 공개 링크로 받지 못함.
- (사용자 결정 2026-12-28) 별표가 있어도 우리 PL로 입고된 13건은 BOM 유지. 37416은 시트 3에 Keep을 넣어 Pending → Confirmed(2,829 / 69 / 213). BOM Remark는 공용 문구 "Keep (design)"로 나오지만 실제로는 사용자 결정이며 시트 3 Remark에 적어 둠. 백업 *_before_37416_1228*.
- (사용자 요청 2026-12-28) 설계팀 질의용으로 Fixed BOM Pending Design(P열)과 확인 파일 시트 3(J열)에 Received Size 추가. DB receiving.size 기준(pending_size.json), 213건 중 211건 입고이고 모두 설계 Size와 같음, 미입고는 B0-MV-35161·35162. 시트 3은 Answer K·Result L·Remark M으로 한 칸씩 밀렸고 make_check.py는 기존 답을 제목으로 찾음. B2-MV-35401·35402는 비어 있던 P&ID·입고 Package도 보완. 검증 check_size.py.
- (2026-12-28 조사) 입고 Valve 본체 DB 3,169(예비 160 포함) 중 Fixed BOM에 없는 24개(임시 ST-BLOWING 15 제외) 원인. 설계 삭제·SPARE 처리 7(B0-46119·46122·46125·46160·52411, B1/B2-52158) / 옛 Tag로 등록 4(B1-34567→34467, 34568→34468, B1/B2-32490, C01 "기존 Valve No.") / 같은 Valve를 본체와 명판으로 두 번 등록 4(B0-36432~36435) / Type 변경 대체품 2(29109-01·-02가 BOM 사양 GLOBE, 0454의 GATE 2개가 남음) / 해당 호기 도면에 없음 2(B1-MOV-26002, B2-MOV-26001) / Steam Blowing Martyr valve 2(HSB·LSB) / PL에 Tag 없음 2(125-BFV-007 DN200) / BOM 누락 1(B2-PSV-32006, ISO CCP-W-B232-PI-140-SV-198-1에 있음). 조회 스크립트 nobom.py.
- PL 0562 원본: 본체 344 = Tag 61 + SPARE 283, 명판 298. DB는 명판 298을 모두 본체로 등록해 359(15 과다). 이 중 4개는 36432~36435의 중복으로 특정, 나머지 11은 미특정. DB는 BOM 확정 후 정정.
- (사용자 승인 2026-12-28) B2-PSV-32006을 master Special Valve List(269행)에 추가 → 특수 밸브 268, Confirmed 2,830 / By Vendor 69 / Pending 213. ISO는 PSV가 그려진 SV-198-1로 기입(WD-419-1에는 PSV 표시 없음). 도면에 BY VENDOR라고 적혀 있으나 1호기와 같이 우리 PL 0191로 입고되어 BOM에 포함. add_psv.py, 백업 *_before_psv32006_1228*.
- (사용자 결정 2026-12-28) Steam Blowing Valve는 영구 Valve가 아니므로 Fixed BOM에 `Steam Blowing` 시트를 신설. Remark에 "Steam Blowing"이 있으면 자동으로 이 시트로 분류되고 Total에서 빠짐. 내용은 Confirmed BOM에 있던 Drain Valve 18(2" GATE 14, 1" GLOBE 4), HSB-MOV-00001(16")·LSB-MOV-00002(22"), PL 0611 입고 15개 중 ISO에 없는 여분 1(ST-BLOWING) = 21행. By Vendor와 달리 Packing List에 포함되어 Received Package 열이 있음. 1" GLOBE 4개는 C01에 "SPARE 활용"(수량 7)으로 적혀 있고 전용 입고가 없음. Confirmed 2,812 / By Vendor 69 / Steam Blowing 21 / Pending 213. add_steam.py, 백업 *_before_steam_1228*.

## 2026-12-28 Speciality 최종 검토본 등록, Spare Speciality 탭
- (사용자 지시) `Raw File/Speciality.xlsx`(420행, 전부 Approval Y)로 bom Speciality를 삭제 후 재등록. BOM 412행, Spare 7 + By Vendor 1은 BOM에서 제외. scratch/speciality_20261228/load_speciality.py, 백업은 같은 폴더 BACKUP_*.csv.
- 파일에는 Tag·Line·ISO·Size만 있어 설명·재질·단위·수량은 기존 DB 값을 승계. System은 도면 DB 스냅샷, 도면이 없으면 Line의 서비스 코드.
- Tag 변경 16건: B0-ST-37008/37009/37080/37081 → B0-STR-*, B0-FH-52015~52026 → B1/B2-FH-*(번호 동일). 입고 Tag는 옛 이름 그대로라 'Not in PL'로 표시됨. 입고 Tag 정정은 사용자 확인 대기.
- 파일 오타 정정: B1/B2-SP-33001 ISO `CP-W-…` → `CCP-W-…`, B0-XJ-46010 ISO 끝의 탭 문자 제거. B1-SG-32008은 시트 번호가 없고 시트가 2장이라 그대로 등록.
- 'Refer to the PSP ISO' 12건은 우리 ISO가 없는 것으로 확정된 것이라 iso_check=N(No ISO). 나머지는 검토 완료라 R을 모두 해제.
- 파일 Size가 기존 설명과 다른 22건은 설명을 바꾸지 않음(대부분 Line Size이고 입고 Size는 설명과 일치).
- Spare 판별은 receiving.remark = 'Spare' / 'By Vendor'(Speciality만, `isMarkedSpare`). 스키마 변경 없음. Material Status Speciality의 SPARE SPECIALITY 서브탭과 TAG Item Spare에 함께 표시되고, 합성 Tag 예비품(0530 Air Trap 1)도 포함.
- (사용자 요청 2026-12-28) 확인 사항을 `Raw File/Speciality Check List (261228).xlsx`로 작성(1 Size 19, 2 ISO·Line 6, 3 입고 Tag 16). ISO 도면을 직접 대조해 제안을 넣음. 답을 받기 전에는 DB 변경 없음. 생성 make_check.py는 파일이 있으면 중단(답변 보호).
- 도면 확인 결과: Hose 12건은 도면에 새 Tag로 있고 펌프 연결부 6"/5"가 입고 Size와 같음(4"는 배관 Size). B0-FJ-35005 ISO는 압력계 PG-35005와 혼동된 것 → DW-016-1. B0-STR-46001 ISO는 Drain 배관 → FO-008-1. B1-SG-32008은 CWR-030-1. B1-SP-26491은 도면에 B2 1개뿐이라 설계 확인. B0-FJ-36004/36005는 도면 8", 입고 10". B2-ED-34001은 도면 4"x3", 입고 8".

## 2026-12-28 Valve BOM 교체(Fixed BOP Valve List), STEAM BLOWING·BY VENDOR 탭
- (사용자 지시) DB Valve BOM 2,965행을 삭제하고 Fixed BOP Valve List의 Confirmed BOM 2,812행으로 교체. By Vendor 69·Steam Blowing 21은 `bom.category`를 'Valve By Vendor' / 'Valve Steam Blowing'으로, qty 0으로 등록(우리 영구 소요가 아님). 모든 집계가 qty > 0만 쓰므로 Readiness·입고율에 영향 없음. 새 테이블·RLS 변경 없음. scratch/valve_bom_20261228/load_valve.py, 백업 BACKUP_*.csv.
- System은 규칙대로 도면 DB 값 우선(파일과 다른 84행은 도면 값: CD→WWT 36, FW→FGH 22 등).
- Pending Design 213건은 사용자가 지정한 시트가 아니라 등록하지 않음. 이 중 211건은 이미 입고되어 있어 Material Status Valve에서 사라짐(TAG Item Valve에는 남음).
- HSB-MOV-00001·LSB-MOV-00002 입고 행 remark='Steam Blowing' 표시. Drain Valve 2" 14개와 여분 1은 ST-BLOWING 입고 15개를 화면에서 1개씩 배정(purpose=Temporary라 isCountableReceiving을 쓰면 0이 됨).
- 대시보드 도넛은 total_bom_qty > 0인 도면만 집계(소요 0 도면 22장이 CRITICAL로 잡히는 것 방지).
- 결과: BOM 2,812 / 입고 2,760 / 미입고 52. 미입고에는 입고 Tag가 옛 번호인 B1-34467·34468(입고 34567·34568), 32491(입고 32490) 포함 — 입고 Tag 정정은 대기.
- (사용자 정정 2026-12-28) Steam Blowing Valve는 임시 Valve로 입고되는 **실제 구매 자재**. STEAM BLOWING 탭과 사이드바 Steam Blowing 화면에 소요 21 / 입고 17 / 부족 4(1" GLOBE)로 집계. DB qty 0은 영구자재 집계(Readiness·입고율)에서 빼는 용도로만 유지. HSB-MOV-00001·LSB-MOV-00002 입고 행도 purpose='Temporary'로 통일.
- (사용자 결정 2026-12-28) Steam Blowing 1" GLOBE 4개는 Spare 재고에서 배정: PGU-DE-0542-BOP-VLV-002-SPARE-001~004(A105 CL600)에 remark='Steam Blowing', purpose='Temporary'. Steam Blowing 21/21, SPARE VALVE 160→156(1" GLOBE A105 CL600은 73→69). scratch/valve_bom_20261228/assign_spare_steam.py, 백업 BACKUP_receiving_spare_steam.csv.
- (사용자 지시 2026-12-28) PENDING DESIGN 서브탭 추가: Pending Design 시트 213건을 bom category 'Valve Pending Design', qty 0으로 등록(입고 211, 미입고 B0-MV-35161·35162). 영구 집계에는 미포함. scratch/valve_bom_20261228/load_pending.py. Data Check의 '(No ISO Drawing)' 목록에 이 category 1줄이 추가로 보임(전부 ISO 없음).
- (사용자 지시 2026-12-28) 옛 번호로 입고된 Valve Tag를 `Raw File/Speciality Check List (261228).xlsx`의 '4 Valve 입고 Tag' 시트에 추가(6행, 답 대기, DB 미변경). C01 "기존 Valve No." 확인 결과 32490→32495, 기존 32495→32491로 번호가 밀린 것이라 B1/B2 각각 두 행을 함께 바꿔야 함(32490을 바로 32491로 바꾸는 안은 폐기). 34567→34467, 34568→34468. 적용 시 32495→32491을 먼저, 32490→32495를 나중에. scratch/speciality_20261228/add_valve_sheet.py, 백업 BACKUP_check_list_before_valve.xlsx.
- (사용자 답 '제안대로' 2026-12-28) Speciality Check List 47건 중 제안이 있는 43건을 반영(답을 파일 전체에 대한 것으로 해석). 입고 Tag 22건 변경(부속 4행의 parent_tag 포함 26행), B1-ED-34001 Size 4" x 3", ISO·Line 5건 정정. Size 15건은 DB 유지라 변경 없음. 결과: Valve 미입고 52→48, Speciality 412/412 입고. 남은 4건(선택 필요): B0-FJ-36004·36005, B2-ED-34001 실물 Size, B1-SP-26491 설계 확인. scratch/speciality_20261228/apply_answers.py, 백업 BACKUP_receiving_retag.csv·BACKUP_bom_answers.csv.
- (2026-12-28) Valve 미입고 48건 엑셀: `Raw File/Valve/Report/Valve Not Received List (261228).xlsx`(make_not_received.py). BALL 1" CL150 36(같은 사양 Spare 35, 1 부족), Spare 사양 확인 2(35163·40185), 구매 필요 4, 현장 구매 이력 4(32194~32197), 사양 없음 2(38434·42506). Spare 배정은 사용자 결정 대기.
- (사용자 지시 2026-12-28) 1" Ball Valve(A105 CL150 RF) 미입고 35건에 PGU-DE-0474-BOP-MBV-001 Spare 35개 배정. 입고 행의 tag·parent_tag를 BOM Tag로 바꾸고 remark에 'From spare stock (원래 SPARE Tag)' 기록. 용접 완료·진행 15건 우선, B2-MV-52474 1건은 부족으로 남김. Valve 미입고 48→13, SPARE VALVE 156→121. assign_spare_ball.py, 백업 BACKUP_receiving_spare_ball.csv. 엑셀 목록에도 결과 기입.
- (2026-12-28) 사용자가 Speciality Check List를 직접 정리함('1 Size' 시트에 남은 4건만 두고 나머지 시트 삭제). 여기에 '2 Valve 미입고' 시트(남은 13건, 구분별 답 선택지)를 추가. 답 대기. add_not_received_sheet.py.

## 2026-12-28 Support 항차 있는데 Shortage로 나오는 문제
- 원인: Support는 Tag+Part No로 BOM과 입고를 맞추는데 원본 PL에는 Part No가 없어 입고 4,658행이 빈칸이거나 BOM과 달랐음. 입고 수량 자체는 원본 PL 8건과 일치(0603-006의 PSS-C-DN50 1,411 EA는 원본 661행에 있고 패키지 칸만 비어 있음).
- 변경안: Tag 안에서 품목·규격이 맞는 BOM 행의 Part No로 연결, 0523·0533 무태그 PL 행은 Supply List의 Tag로 분할, 0373의 BULK-00n은 HP #1-BULK-00n으로 정정. BOM에 1.1·1-1이 있어 support_receiving.part_no를 integer에서 text로 변경.
- (사용자 설명) 항차번호 '선납 자재'는 부속 제작에 이미 쓰여 해당 Support와 함께 입고된 것. 32행 260 EA를 같은 Support의 패키지로 입고 처리하고 규격 끝에 'PREPAID WK-n' 표시.
- 시험 실행 결과 Shortage 6,414건 8,102 EA → 1,572건 2,709 EA(BULK 제외 기준). 남는 것은 항차번호 없는 H-Beam 등 1,525건과 확인 필요 50건.
- 2026-12-28 DB 반영 완료. scratch/support_partno_20261228 (build.py → apply.py), 백업 BACKUP_support_receiving_20261228.csv(변경 전 14,586행).
- (사용자 확인 2026-12-28) 항차번호 없는 H-Beam·Channel·Angle은 10M로 입고된 Bulk 형강을 현장에서 잘라 쓰는 자재. support_bom 1,521행 2,620 EA에 remark='Cut from Bulk'를 넣어 Shortage·KPI에서 제외. C-200 채널 4행은 입고된 Bulk가 없어 Shortage로 유지. 길이 비교: L100x100x10은 필요 16.9 m, 입고 16.0 m로 0.9 m 부족. mark_cut_from_bulk.py, 백업 BACKUP_support_bom_cut_rows_20261228.csv.
- (2026-12-28) v_support_kpi 입고량을 Tag+Part No별 BOM 한도로 변경(초과 입고 제외). 25,112 / 25,201 EA. scratch/support_partno_20261228/v_support_kpi.sql, 이전 정의 BACKUP_v_support_kpi.sql.
- (사용자 지시 2026-12-28) 확인 항목을 Raw File/Speciality Check List (261228).xlsx의 '3 Support' 시트(26건, Tag 단위)로 추가, 답 대기. PL 0603은 Supply List 643행의 Tag가 비어 있어 입고 337 Tag 575행 1,162 EA가 BOM과 연결되지 않고 Surplus로 집계됨. add_support_sheet.py, 백업 BACKUP_check_list_before_support.xlsx.

## 2026-12-29 Valve 29109 → 32192·32193 Tag 정정
- 원인: 29109가 GATE에서 GLOBE로 변경(C01 2026-03-16)되어 PL 0454의 GATE 2개가 SPARE가 되고, 2026-08-27 개정에서 32192·32193에 "SPARE 활용"으로 배정됨. DB에는 GATE가 옛 Tag 29109로 남아 Spare 검색(Tag에 SPARE 포함)에서 빠졌고 "구매 필요"로 잘못 판정함.
- (사용자 승인) 입고 4건 변경: 0454 GATE B1-MV-29109→B1-MV-32192, B2-MV-29109→B1-MV-32193 / 0593 GLOBE 29109-01→B1-MV-29109, 29109-02→B2-MV-29109. Valve 미입고 13→11. scratch/valve_retag_20261229/retag_29109.py, 백업 BACKUP_receiving_29109.csv.
- Valve Not Received List (261228).xlsx 반영. Speciality Check List의 '2 Valve 미입고' 시트도 반영(fix_check_list.py).
- (사용자 확인 2026-12-29) 4개 Valve 모두 제자리에 맞게 설치됨. 종결.
- 교훈: Spare 유무는 Tag의 SPARE 글자뿐 아니라 BOM과 Type이 다른 입고, BOM에 없는 입고 Tag까지 확인할 것.

## 2026-12-29 Valve 구매 필요 3건 재확인 → 구매 0건
- (사용자 승인) 입고 4건 변경: B0-MV-52411(설계 삭제)→B2-MV-52474 / 0611의 B0-MV-37174→B0-MV-35151(GLOBE 2" F304 규격 기입) / 0454-VLV-031-SPARE-001→B0-MV-37174(GATE 8" CF8) / 0542-VLV-003-SPARE-002→B0-MV-42414(F316). Valve 미입고 11→8.
- 35151·37174는 설계 List와 ISO의 Tag가 서로 바뀐 건(BOM은 12-27 결정대로 ISO 기준). PL 0611은 설계 List 번호로 발행됨.
- PL 0542 SPARE는 규격이 없고, 같은 규격 묶음의 끝에 놓인 순서로 규격을 판단함(F316 33+SPARE 2 = 제작 도면 35, VLV-004 SPARE 16 = C01 2" A105 16). DB 규격 정정: VLV-004 16개 1"→2" A105, VLV-003 001 F304, 002·003 F316. 실물 각인 확인 필요.
- scratch/valve_retag_20261229/assign_three.py, 백업 BACKUP_receiving_three.csv(22행).
- (2026-12-29) 남은 Valve 미입고 8건 재확인(조회만, DB·엑셀 미변경). 40185·35163: 0454 PL의 SPARE 행(012는 126~127행 GLOBE CF8 4" 150LB RF-BW, 021은 원래 B0-MV-35141/35142 행 GLOBE CF8 8")에 규격이 있어 배정 가능 — 12-28의 "PL에 등급·끝단 없음"은 잘못. 38434(GB1→A105 CL600 SW)·42506(FM1→F316 CL600 SW)은 배관 등급으로 추정 시 1" SPARE 있음. 32194~32197은 같은 사양 여분 없음(중복 입고 0). 사용자 승인 대기.
- (2026-12-29) 사용자 승인으로 4건 배정 반영(scratch/valve_retag_20261229/assign_four.py, 백업 BACKUP_*_four.csv, BACKUP_before_four_*.xlsx). 승인 표의 0542-VLV-002-SPARE-001은 Steam Blowing 임시용이라 같은 규격의 0542-VLV-003-SPARE-004로 대체. BOM 38434·42506 사양 기입(DB만, BOM 원본 엑셀은 미수정). Valve 미입고 4(32194~32197).
- (2026-12-29) BOM 탭 필터를 서버 조건식에서 브라우저 필터(표시값 기준)로 전환 — Valve/Speciality는 mat_code가 없어 Size 조회가 불가능했고 필터 목록과 표 값이 어긋났음. MATCODE MASTER는 Category별 분리 화면이 아니라 Category 필터 유지.
- (2026-12-29) BOM VALVE 탭 Size는 인치(DN 환산), Description의 "VALVE"는 화면·Excel에서만 생략(DB 원본 유지).
- (2026-12-29) Ball 1" 117/122 조사: 117은 B0-MV-52411→B2-MV-52474 배정 전 값(현재 118/118), 122-118=4는 Pending Design Tag 입고. 리포트는 BOM Tag 일치·영구·현장도착 입고만 셈. 전수조사 스크립트 scratch/valve_retag_20261229/audit_tag.py, DB 미변경.
- (2026-12-29) 사용자 지시 "오타 우선 수정": 입고 5행(B1-MOV-26001~26004·26012) 재질 A192-F91→A182-F91(백업 BACKUP_receiving_a192.csv). CL1500 6행은 미수정. 점검 목록 Raw File/Valve/Report/Receiving vs BOM Audit (261229).xlsx.
- (2026-12-29) 사용자 지시 "도면 확인해서 맞으면 수정": CL1500 6 Tag는 146002(C01A)에 없음(p3~p5 육안 확인). NV-30203·30204·33206도 12-21 도면 OCR 결과에 없음. 도면으로 확인이 안 돼 DB 미수정.
- (2026-12-29) CL1500 6 Tag의 ISO(B130·B131·B230 BWF-407-1) 확인: 도면에 Tag 있음, 밸브 Class 표기는 없음. 라인 설계압 142barg·198°C(BB1)라 A105 CL600(200°C 87.6bar)로는 부족. DB 미수정.
- (2026-12-29) 사용자 승인: B1·B2-MV-30414·30415, B1-MV-31414·31415 입고 Rating CL600→CL1500(PL 900# AND OVER, ISO 설계압 142barg). 백업 BACKUP_receiving_cl1500.csv, 점검 Excel 재생성. 현장 명판 확인 권고.

## 2026-12-29 PL 0523 원본 Rev.4 반영
- DB의 0523은 Rev.1(15패키지, 11,334 EA)이었다. 사용자가 올린 원본 Rev.4는 19패키지 10,782 EA(Summary PL 일치).
- Snubber SUR-001~004 30행 30 EA 신규. 기존 Tag 배정 행은 유지하고 패키지 번호만 변경(009~019, FW는 005~008).
- Tag 없는 행만 정정: Clamp Shoe DN200 521 EA 삭제, DN300 Shoe 2 EA, Spring Hanger·Sliding Plate 각 2 EA 삭제, SUR-016 413→358 EA(행마다 7로 채워져 있던 값).
- Support Shortage 51건 89 EA → 21건 59 EA. 남은 것: Stiffener Plate 4건 26 EA(0523에 없음), 확인 목록 11~24번 33 EA.
- Snubber 패키지는 On-Site(3/6)로 두고 불출일은 비워 둠. 백업 scratch/valve_retag_20261229/BACKUP_0523_*.csv.

## 2026-12-29 Valve 설계 확인 답 반영
- Pending Design 213건 중 Keep 210건 → Valve BOM(2,812 → 3,022), 전부 입고됨. Delete 2건 삭제(B0-MV-35161·35162, 미입고). 답 없는 B0-MV-35318은 Pending 유지.
- 시트 '2 목록에 없는 Valve'의 BOM 포함 2건(38434·42506)은 이미 BOM에 있음.
- 백업 scratch/valve_retag_20261229/BACKUP_bom_pending_design.csv.
- B0-MV-35318은 사용자 지시로 Keep(Valve 3,023, Pending 0).

## 2026-12-29 전면 재점검·Check List·finish
- `tools/data_check.py`(읽기 전용) 신설: 화면 조회 상한, 불변식, 과거 정정 유지 검사. 실패 0건, 경고 3종(Shipping 상태 없는 PL, Support 패키지 목록 수량 차이).
- 계산 코드 검토에서 계산식 오류는 발견하지 못함. Tag 화면의 Installed/Ongoing은 ISO 용접 상태 추정이라 "미입고 + Ongoing"이 동시에 표시될 수 있음(현재 B1-MV-32194~32197).
- 확인 목록: `Raw File/Material Check List (261229)/` 5개 파일(생성 `scratch/valve_retag_20261229/make_checklists.py`).
- app.js 미사용 선언 13줄 제거. 전 화면·Excel 36개 확인, JS 오류 0.

## 2026-12-30 불안정 점검·최적화·finish
- Render 배포·로그(12-27 이후 경고 0), Supabase 24시간 로그(4xx/5xx 0)에는 장애 흔적 없음. 일반 순회에서도 JS 오류 0.
- 재현된 버그: 시작 로딩 중에 연 Shipping(254/1,041건)·Data Health("0 of 0")·Others(필터 빈칸)가 로딩 후에도 그대로 남음 → `_syncReady` 대기·필터 재채움으로 수정.
- 잠재 버그 수정: 조회 실패가 0건·일부 목록으로 보이던 것, 늦게 온 이전 응답 덮어쓰기(BOM Spool/Support, Support 입고), 필터 변경 후 페이지 이동 시 빈 표, 툴팁이 인치 기호에서 잘림.
- `gunicorn.conf.py` 추가(worker 1, thread 4): Render 실제 시작 명령이 `gunicorn app:app`이라 render.yaml 옵션은 적용되지 않았음. 장애 로그 근거는 없는 예방 조치.
- 사용자가 느낀 불안정의 원인이 위 로딩 중 버그인지는 확인되지 않음(증상 설명을 받으면 재확인). Render 무료 플랜의 15분 유휴 후 첫 접속 지연은 그대로.

## 2026-12-30 B0-FJ-36004·36005 Size 정정
- 사용자 확인: 실물은 8" (도면 C03과 일치). 8월의 10" 확정을 대체.
- receiving(size, full_description) 2행, bom(full_description) 2행을 10"→8"로 수정.
- 사용자 지시: 입고 수량은 각 1 EA — B0-FJ-36005 receiving.qty 2→1(초과 1 EA는 Spare로 옮기지 않고 수량만 정정). 길이 350L은 그대로(확인 안 함).
- 12-30 확인: `Raw File/Speciality.xlsx`의 36004·36005 Size는 이미 8"(파일은 맞고 DB 설명만 10"였음). ED-34001은 파일에 B1 3, B2 4로 한쪽 구경만 있으나 설명은 DB 값을 승계하므로 재적재해도 4" x 3" 유지.
- 백업 `scratch/speciality_20261230/`, 확인 목록(261229) 2_Speciality 1번 답 기입.
- B2-ED-34001: 사용자 지시로 도면대로 4" x 3" — receiving(size, full_description) 8"→4" x 3", bom(full_description) 4"→4" x 3". 백업 `scratch/speciality_20261230/BACKUP_*_ed.csv`, 확인 목록 3번 답 기입.
- B1-ED-34001: 사용자 지시로 4" x 3" — receiving 3"→4" x 3"(BOM은 이미 4" x 3"). 확인 목록 2번 답 기입.
- 36005 수량 2의 원인: 2026-08-12 누락분 36004·36005를 `Raw File/Packing List.xlsx`(Detail PL)로 추가 등록할 때 36005가 2 EA로 적혀 있었고 그대로 반영(당시 Surplus +1로 기록 후 미처리). 해당 파일은 지금 없음. 12-30 사용자 확인: 0516 Packing List에는 1 EA — 등록 쪽 오류였음.
- 교차 확인: PGU-DE-0516 EJT-007의 8" x 350L Gasket 32(본체당 4)·Tie Rod 16(본체당 2) = 본체 8개 = 35001·35002·38026·38027·38039·38041·36004·36005 각 1. 8월의 10" 확정도 오류였음.
- B1-SG-32007·B2-SG-32007(PGU-DE-0348, 각 2 EA, Spare): 사용자가 Packing List 오류로 보이며 추후 통보 예정 — 통보 전까지 DB 유지. data_check의 Spare 경고 2건이 이것.
- 12-30 사용자 답: SG-32007은 B1·B2 각 2 EA 맞음(DB 유지, 점검 경고에서 제외). B1-SP-26491은 설계 확인 중. "Y로 등록된 것은 확인 완료" → `Speciality.xlsx` Approval Y 기준으로 확인 목록(261229) 4·5·7·8·9번 종결(DB 변경 없음, 입고 기록의 품목·Size·Rating 차이는 그대로).
- B1-SP-34001: 사용자 지시로 입고 기록 MIXER 3"→8"(size, full_description). BOM(EDUCTOR 8")은 그대로. 백업 `scratch/speciality_20261230/BACKUP_receiving_sp34001.csv`.
- B1-STR-29182: 사용자 확인 "1\"가 맞음" — receiving(size, full_description) 2"→1". BOM·B2 입고는 이미 1". 백업 `scratch/speciality_20261230/BACKUP_receiving_str29182.csv`, 확인 목록 5번 답 갱신.
- Mixer/Eductor 구분(사용자 확인, 도면 CCP-XK00-P0ZEN-146109 STATIC MIXER 목록 참조): BOM B1·B2-SP-33001·34001 품명 EDUCTOR→STATIC MIXER(4행). Eductor는 B1·B2-ED-34001만. 앞서 "B1-SP-34001 EDUCTOR 8\"→MIXER 8\""은 BOM 품명 정정 뜻이었는데 입고 Size만 고쳤었다. 백업 `scratch/speciality_20261230/BACKUP_bom_mixer.csv`.
- RO BOM은 도면 CCP-XK00-P0ZEN-146106 참조(사용자 지시). 4쪽 Tag 29 vs BOM 28: Size·Rating·접속 일치, B2-RO-32001은 By Vendor라 제외 유지. Line No 5건 정정(B1-RO-26001·26002 BA2→BA1, B2-RO-33001·33002 GB2→GB1, B2-RO-33003 FB2→FB1; 배관 BOM과도 일치). B0-RO-35001(014/015)·B2-RO-30001(501/502)은 ISO 번호가 BOM과 같아 유지. 입고 Rating 차이: 46001·46002 CL600(도면 150#), B1·B2-RO-29002 CL150(도면 300#) — 실물 명판 확인 권고. 백업 `scratch/speciality_20261230/BACKUP_bom_ro_line.csv`.
- 도면 146109 그림 확인: SP-33001·34001 = LINE MIXER, ED-34001 = EDUCTOR 4"x3" — 품명 정정 4건 맞음.
- B1·B2-RO-29002: 사용자 플랜지 확인 300# — receiving rating·full_description CL150→CL300(2행). 백업 `scratch/speciality_20261230/BACKUP_receiving_ro29002.csv`, 확인 목록 8번 갱신. RO 남은 확인은 B0-RO-46001·46002(CL600 vs 150#).
- B0-RO-46001·46002: 사용자 확인 — Packing List에는 46001·46002가 없고 48001·48002가 있음. 48001·48002는 BOM·입고·도면 146106에 없음. 0504 부속 입고(ACC)는 600# DN50 4세트(30001·31001 1·2호기)와 150# S/80 DN50 2세트(ACC-077~084)라, 46001·46002의 Flange는 150#로 보임(추정). DB는 변경하지 않고 사용자 답 대기.
- B0-RO-46001·46002: 사용자 승인 — receiving rating·full_description CL600→CL150, remark `PL Tag Error: B0-RO-48001/48002`. Tag는 유지. 백업 `scratch/speciality_20261230/BACKUP_receiving_ro46001.csv`, 확인 목록 7번 갱신. RO Rating·Tag 확인 항목 모두 종결.
- B1-SP-26491: 사용자 지시로 설계 확인 동안 Spare 이동 — bom 1행 삭제(Speciality BOM 412→411), receiving remark=Spare. 되돌릴 때 `scratch/speciality_20261230/BACKUP_bom_sp26491.csv`로 복원하고 remark 비움. 확인 목록 6번 갱신.
- Support 패키지 목록 수량 62건(0373·0447 상자 수 1 → EA, 0533 SUP-002·004·005 선납 자재 포함)을 입고 상세 합계로 변경(사용자 승인). 백업 `scratch/speciality_20261230/BACKUP_support_packing_list_qty.csv`.
- Material Status Valve Size DN→inch 통일(사용자 지시): 변환을 `extractDnSizeFromDesc`로 옮겨 Valve·By Vendor·Steam Blowing·Pending Design·Shortage Report·Excel에 적용, Size 필터 숫자순(`_bySize`), 34" 4행의 `-` 해소. app.js?v=20261230b. 로컬 화면에서 DN 0건 확인.
- 2026-12-30 전 화면 필터·Excel 점검(37화면, scratch/audit/): Excel 내보내기·건수·서식 정상, 삭제 항목(B1-SP-26491)·Valve DN 잔존 없음. 발견(미수정): ① Bulk 입고(Piping/Fitting/Others) Item·Size·Rating 목록이 BOM 기준이라 입고값 누락·0건 옵션 ② Support 입고 TAG 필터가 system 없는 985행(538 Tag)을 목록에서 빼고, Bulk 전용 PKG 57개는 목록에 있으나 0건 ③ Material Status Piping/Fitting/Others의 DOC·PKG·Rating·Size에 집계 제외 항목 옵션(0건) ④ Support Bulk는 필터 해제 후 펼침 유지.
- 필터 문제 ①~④ 수정(사용자 지시): Support 입고 목록 대상=표와 같은 Tag 행, Bulk·Speciality 입고는 표시값으로 목록·비교(_fillRecvOptions), Material Status Piping/Fitting/Others는 표의 행으로 목록 생성, Support Bulk 자동 펼침 해제. 안 쓰게 된 함수·specialityItems 제거, app.js?v=20261230c. 재점검 13화면 통과(남은 0건 옵션은 고정 상태 목록).
- Receiving Valve 탭을 BOM 기준으로(사용자 지시): 열 순서 Tag→PKG→PKG NO→Operation Type→Item→Mat→Size→Rating→Conn→Description→Unit→Qty(→Status·Date·Remark), Item은 _valveRecvItem(Tag로 BOM 참조, MOV 등 구동 방식 표기 포함), Item·Description의 VALVE 제거, Excel 동일. Spare 탭은 변경 없음. app.js?v=20261230d.
- Spare 행의 PL Tag를 Remark에 기록(사용자 지시): PL Detail의 Tag 칸을 전수 대조하니 실제 Tag가 있던 Spare 행은 0454-BOP-VLV-021-SPARE-002 한 행(B0-MV-35142, 도면변경으로 Spare 전환)뿐. 나머지는 PL에도 SPARE(0191은 SPARE 1·2). receiving id 10942 remark만 수정, 백업 scratch/BACKUP_receiving_10942_20261230.csv. 이후 Spare 전환 시에도 원래 PL Tag를 Remark에 남길 것.
- (사용자 확인·삭제 승인 2026-12-30) 0562의 B0-MV-36432~36435는 명판 Tag(B1-36432·36433, B2-36434·36435)로 바꾸라는 뜻. 본체 행(id 12851~12854)을 Retag, 명판에서 만든 중복 Valve 행(15386·15387·15506·15507) 삭제. 명판 Accessory 행은 유지. 0562 Valve 359→355(PL 344와 차이 11 남음, 미특정). 백업 scratch/BACKUP_receiving_3643x_20261230.csv.
- (검토, DB 미변경 2026-12-30) 사용자 규칙: 명판만 공급 = 기존 본체의 Tag 교체. 0562 PL은 본체 344(Tag 61, SPARE 283)·명판 298. 명판 소요 본체: 600# 268(4건은 B0 본체 Retag 완료분 제외) vs SPARE 262 → 6 부족, 900#(BOM CL1500) 26 vs 21 → 5 부족. 11개는 타 문서 SPARE(0540 900# 22개, 0542 600# A105 1" 49개)로 충당 가능, 현재는 0562 Valve 행과 타 문서 Spare에 이중 계상. 다른 문서 명판(0391 76건)은 본체 일치. 사용자 결정 대기.
- (사용자 확정·승인 2026-12-30) 명판 Tag는 Valve 입고 수량이 아님. 0562의 명판 유래 Valve 행 294개 → SPARE 본체 283행(VLV-001 262, VLV-002 21, 규격 빈칸), 11행 삭제. 0562 Valve 344 = PL. Valve BOM 미입고 4 → 298(0562 명판 Tag 294 + 32194~32197). 본체는 현장에 있으므로 구매·절단 판단에 쓰지 말 것. 백업 scratch/BACKUP_receiving_0562_valve_20261230.csv. 명판 Accessory 행 유지.
- (사용자 지시 2026-12-30 'B안으로 복구') 직전 A안 반영을 백업으로 되돌리고 0562 명판 유래 11행만 삭제: B2-MV-26516~26518·31414·31415(CL1500), B2-MV-42407·42501~42505(CL600 F316). 명판 PL 순서의 마지막부터 임의 지정(600# 6, 900# 5). 0562 Valve 344(SPARE 0), Valve BOM 미입고 15(11 + 32194~32197).
- (설계팀 확인, 사용자 지시 2026-12-30) 5/8" x 90mm Stud Bolt는 x100 사용. 부족은 A193-B8 SS304 52개뿐(B7 HDG는 x90 입고 276 ≥ BOM 240). material_substitution에 Approved 52(short X90, sub X100, approved_by Design Team) 등록. BOM·receiving 원본 불변. x90 SS304 부족 0, x100 SS304 여분 55→3. 취소는 Substitution 화면에서 Cancel.
- (2026-12-30 최적화·finish) 문법·미사용 함수·디버그 출력 0, 전 화면 37개 열기·Excel 다운로드 확인(JS 오류 0), 시작 4.0초·DB 요청 18, data_check 실패 0. 전 필터 조합 점검(audit.py)은 오늘 앞서 통과했고 소요가 1시간 이상이라 재실행을 중단함. 성능상 추가 수정 없음.
- (사용자 결정 2026-12-30) Material Status Valve의 'No ISO' 상태 표시·필터 항목 제거(재고 상태로 표시). bom.iso_check 값(N 226)은 DB에 유지. Speciality의 No ISO(12)는 변경 없음. app.js?v=20261230e.
- (사용자 지시 2026-12-31) 사이드바: BOM은 Overview 아래, Substitution·Data Health는 Report로 이동(Data Health 맨 아래), 간격 축소. BOM ISO 필터에 '(No ISO Drawing)' 추가. BOM의 (TEMP) ISO 4건(FG-118~121)은 3번 시트이며 Data Health 대조에서만 일치 처리(docs/sql/20261231_temp_iso_match.sql, 운영 DB 적용). Installed/Ongoing 수량에는 연결하지 않기로 결정.
- (2026-12-31 finish) 문법 확인, 사이드바 22개 화면 열기(JS 오류 0), data_check 실패 0.
- (2026-12-31 finish 2) 사용자 지적(간격이 너무 좁음)으로 사이드바 메뉴를 창 높이에 맞춰 균등 분배(30~40px). 1920x940에서 22개 메뉴 스크롤 없음 확인, data_check 실패 0.
- (사용자 지시 2026-12-31) Valve·Spare Receiving에서 Operation Type 열·필터·Excel 열 삭제(DB 값은 유지).
- (사용자 설명 2026-12-31) ISO 없는 Valve는 기기(FE·Tank 등) 직결, HRSG 설치 등으로 ISO Drawing 자체가 없는 것이 정상. ISO를 채우지 않는다. DB 변경 없음.
- (2026-12-31 finish 3) 22개 화면 열기 JS 오류 0, Valve·Spare Excel 열 확인, data_check 실패 0.

## 2027-01-01 IG-036 Flame Arrestor 연결부 자재 BOM 제외
- Flange, Gasket, Stud Bolt & Nut은 Flame Arrestor 납품분(사용자 지시). IG-036-2 4개 ISO에서 10행 삭제(Gasket 4, Stud Bolt 4행 16EA, Flange 2). 백업 scratch/BACKUP_bom_ig036_flame_arrestor_20270101.csv.
- BOM 원본 엑셀은 고치지 않았다. BOM 재적재 시 이 행들이 되살아나지 않게 할 것.

## 2027-01-01 Data Health Drawing only에서 Spool 공급 도면 제외
- HP·LP 배관 자재는 Spool로 공급되어 bom에 없는 것이 정상(사용자 설명). spool_receiving에 ISO가 있으면 Drawing only에서 제외. bom에는 행을 추가하지 않는다(Spool은 spool_bom으로 따로 집계, 이중 계산 방지).
- 입고 ISO 표기 '(2OF5)'는 도면 '-2' 시트, 끝 공백 있는 값이 있어 trim 필요.
- Drawing only 147→50 (SB 46, CCW 3, GT MISC 1). HP·LP 0. 이전 뷰 백업 scratch/BACKUP_view_iso_drawing_bom_diff_20270101.sql.
- tools/sync_drawing_iso.py의 뷰 정의가 옛 버전이라 재실행 시 (TEMP) 수정이 되돌아가는 상태였음 → 최신 정의로 교체.

## 2027-01-01 Drawing DB에 없는 ISO의 Support BOM 삭제 (사용자 지시)
- BOM only 31 ISO(FG 계열, LO, UW, 81-PI-P02)의 support_bom 552행 838 EA 삭제. 배관 bom 행은 해당 없음. 백업 scratch/BACKUP_support_bom_not_in_drawing_20270101.csv.
- Support Tag 313개는 support_receiving에 541행 입고 기록이 있고 다른 BOM 행이 없음. 입고 기록은 삭제하지 않음.
- Support BOM 원본 엑셀은 고치지 않았다. 재적재 시 이 ISO가 되살아나지 않게 할 것.

## 2027-01-01 PL 원본 전수 대조 (조회만, DB 미변경)
- 대상: `Raw File/Packing List/` 전체 Detail PL ↔ receiving·support_receiving·spool_receiving.
- 결과 목록: `Raw File/PL vs DB Check (270101).xlsx` (확인·수정 필요 / Tag 변경 비고없음 76건 / 기록된 차이).
- 사용자 결정: 0131·0234·0569·0607(DB 없음), 0461·0537·0596(파일 없음), 0523(Rev.4 파일 없음)은 대조 대상에서 제외.
- 주요 건: 0516 Loose Part 312 EA 누락, 0558 Spare 4 EA 누락·Tag 변경, 0478 Spool 1건 누락, 0504 Plate 행 통합, 072 WCC→WCB 8건.
- 수정은 사용자 결정 대기.
- 반영(2027-01-01, 사용자 승인): 0516 부속 3행 312 EA·0558 Spare 4 EA 추가(receiving id 15900~15904), 072 MOV 8개 재질 WCC. BOM의 해당 8개 Tag는 WCB 그대로. 백업 `scratch/BACKUP_receiving_0516_0558_0072_20270101.xlsx`, 스크립트 `scratch/pl_audit_20270101/apply_fix.py`.
- 반영(2027-01-01, 사용자 지시): BOM의 같은 MOV 8개도 WCB→WCC. 백업 `scratch/BACKUP_bom_0072_wcc_20270101.xlsx`, 원본 Fixed BOP Valve List 파일은 수정하지 않음.
- 반영(2027-01-01): 0478 누락 Spool `HS-B2-26/021-2-P011` 등록(spool_receiving, Spool BOM에는 없는 Tag라 입고만 있음). 0558 Air Trap은 PL 40056 / BOM·ISO 등록 40012이며 40056은 다른 자료에 없음. P&ID·ISO PDF는 내려받지 못함. DB Tag는 40012 유지.
- 반영(2027-01-01, 사용자 지시): 0558 receiving id 14884 remark에 `PL Tag: B0-AT-40056` 기록.
- 사용자 확정(2027-01-01): 0558 Air Trap은 DB `B0-AT-40012` 유지. 확인 대기 아님.
- `B0-MOV-28021` 확인(2027-01-01): PL 등급은 300(설명·Rating 열), 150은 DN이었음(앞선 "PL 내부 불일치" 판단은 열 오독). ISO AS-002(6OF6) 설계 20 barg·326°C. DB 입고·BOM의 CL150은 오류로 판단, 수정은 사용자 결정 대기.
- 반영(2027-01-01, 사용자 지시): `B0-MOV-28021` 입고·BOM CL150→CL300. 백업 `scratch/BACKUP_28021_cl300_20270101.xlsx`. BOM 원본 파일은 수정하지 않음.
- 반영(2027-01-01, 사용자 지시): PL과 Tag가 다른 75행의 remark에 `PL Tag: …` 기록(0504 29001→33003 2건은 estimated). Tag·수량 변경 없음. 검토 파일의 -TANK 8건 원본 Tag 표기 오류도 정정.
- 사용자 확정(2027-01-01): 0504 Orifice의 PLATE·BODY는 Assembly 공급이라 현재 DB(본체 1행)가 맞음. PL 대조의 62 EA 차이는 종결.
- 반영(2027-01-01, 사용자 지시): NV 30203·30204(B1) 입고 사이즈 6"→3", Rating 표기 42행 CL 형태로 통일. 백업 `scratch/BACKUP_receiving_nv_rating_20270101.xlsx`.

## 2027-01-01 전체 코드 리뷰 (수정 전, 결과 기록)

- 범위. app.js 전체, accessory_parse.js, app.py, tools 5개, index.html 스크립트. style.css·화면 마크업·DB 뷰 SQL은 제외.
- 영향 확인됨. Logistics 목록이 PKG 첫 행만 표시(787 중 339 PKG가 여러 행), Dashboard Items Pending이 Item+Size 합산이라 부족 누락(Pipe 81→0, Fitting 181→42), Packing List 팝업의 Valve/Speciality Item·Size 빈칸, Support No 필터 앞부분 일치(SPARE-1~5), Material-Ready ISO의 승인 대체·Support 미반영.
- 현재 데이터 영향 없음. bom 분할 조회 정렬 없음(3회 시험 누락 0), Data Health 저장의 갱신 행 수 미확인, 일부 innerHTML 미이스케이프.
- 코드는 사용자 결정 전까지 수정하지 않음.
- (같은 날 수정) 사용자 지시로 위 5건을 app.js에서 수정. Logistics는 PKG 전체 행을 합산(_mergeByPkg, 단위가 섞이면 "120 + 4" 표기), Items Pending은 MatCode별 BOM 한도 입고, 팝업의 Valve·Speciality는 입고 칸·부속 파서 값, Support No는 정확 일치, Material-Ready ISO는 승인 대체·Support 포함. 브라우저 확인 완료, DB 변경 없음.
- (같은 날) 사용자 결정으로 Logistics의 Status·On-Site Date·Custom Clear는 필터와 무관하게 같은 Packing 전체 PKG에 적용. 로컬 확인(1행만 보이는 상태에서 6 PKG 반영, 저장은 안 함).
- (같은 날) PGU-DE-390-CBV-022 선적 상태 등록(On-Site 2025-11-22, Cleared). 사용자 확인, 같은 Packing 22개 동일.

## 2027-01-01 FO-024-3 BOM 정정
- 20" Elbow 45°/90° 수량이 뒤바뀌어 있어 도면(C03, 전 Revision 동일)대로 45° 5개·90° 1개로 수정.
- 20" Pipe 7개 절단 길이를 도면 값으로 수정 (21.799 → 22.386 m).
- 백업·스크립트: scratch/fo024_3_20270101/. 다른 20" 도면 16장의 Elbow 수량은 자재표와 일치.

## 2027-01-02 부족 Fitting 22종 도면 대조 (DB 수정 없음)
- 관련 ISO 310건의 자재표를 OCR로 읽고, 다른 곳은 눈으로 확인. 비교 범위는 부족 코드의 품목·규격만.
- 차이 목록: scratch/fit_short_20270101/FITTING_SHORTAGE_DWG_CHECK_20270102.xlsx (부족 174 → 162 EA 예상). 사용자 확인 후 반영.
- (TEMP) BOM에 해당하는 "GT Performance Test" 표: FG-118·119는 3번 시트, FG-121은 5번 시트.

## 2027-01-02 부족 Fitting 도면 대조분 BOM 반영 (18건)
- 사용자 지시: IG-034-5(B111) Flange 1" 3 EA(도면에 없음)는 제외, 나머지 18건은 도면대로 수정. Skid 25mm RFFE Flange 공급 주체 확인 전까지 BOM 유지.
- BOM 행 -7. 백업 `scratch/fit_short_20270101/BACKUP_bom_fitting_18.csv`(해당 ISO 216행), 스크립트 `apply.py`.
- MatCode 마스터에 `CAP-CS05-D010-C3K-SW` 1건 추가(ST-403-1은 도면과 BOM 설명이 SW인데 MatCode만 TH였음. 같은 불일치 CAP 29행, CPH 2행은 미수정).
- 결과: 부족 Fitting 21종 170 EA. 대조 보고의 예상 162 EA와 차이는 Flange 제외 3, SW Cap 신규 부족 4(THRD Cap은 123 EA 여유), WD-013-1 Coupling 추가 부족 1. 대조 보고 때 SW Cap·Coupling 신규 부족을 빠뜨렸음.
- data_check 실패 0건.

## 2027-01-02 전체 ISO vs BOM 대조 (Pipe·Fitting·Gasket·Stud)
- 산출물 `scratch/iso_all_20270102/ISO_vs_BOM_DIFF_20270102.xlsx`, 코드 같은 폴더(fetch → shx → extract(OCR) → compare → report). DB 수정 없음.
- 4,074장 중 2,671장은 PDF 주석(AutoCAD SHX Text)에 자재표 원문이 있어 그대로 읽는다(개정 구름 안의 행 포함). 나머지만 OCR.
- 표본 대조 결과 원문 방식 17/18, OCR 방식 6/15만 실제 차이. OCR 결과는 `Qty Check (OCR)` 시트로 분리했고 확정 자료로 쓰지 않는다.

## 2027-01-02 OCR 후보 347건 도면 확인
- 165개 도면의 자재표를 눈으로 읽어(`scratch/iso_all_20270102/verified.txt`) `verify.py`로 DB BOM과 다시 대조. DB 수정 없음.
- OCR 후보 347건 중 149건은 도면과 BOM이 일치(오판). 확정 차이 205행, 67개 ISO. 눈 확인에서 새로 찾은 15행 포함.
- FG-120-3의 8행은 BOM (TEMP) 수량 때문이라 `TEMP Rows` 시트로 분리(BOM 수정 대상 아님).
- 잘라 본 영역 위로 표가 벗어나는 도면이 있었음. "도면 < BOM" 건은 표 전체를 다시 확인해야 함.
- 결과: `ISO_vs_BOM_DIFF_20270102.xlsx`의 `Qty Difference (Checked)`. Qty Unread는 81행 남음.

## 2027-01-02 BOM 없는 Spool 아닌 도면의 품목별 수량
- 73건 중 6건은 PDF에 VOID 도장(LO-411·461, WD-477·516). 도면 DB에는 VOID 표시가 없음. 나머지 67건 235행을 `scratch/iso_all_20270102/DRAWING_NO_BOM_QTY_20270102.xlsx`로 정리(`nobom.py`). DB 수정 없음.
- 56개 도면은 원문 글자, 11개는 눈 확인. 23개 ISO는 같은 Line의 다른 시트가 BOM에 있어 등록 전 중복 확인이 필요.
- Spectacle ass'y, Thermowell, Target Plate는 대조 범위 밖이라 제외.

## 2027-01-02 VOID 도면 제외
- ipcs-drawing `dwg_iso`는 VOID를 `revision='VOID'` 행으로 기록. 이전 Revision 행이 남아 있어도 삭제된 도면이다(사용자 지시: BOM·검토 대상에서 제외).
- VOID 도면 53개. BOM·spool_bom·spool_receiving·vendor에는 해당 행 0건이라 DB 삭제 없음.
- 검토 대상에 잘못 들어가 있던 23개를 `fetch.py`와 결과 Excel에서 제외. Drawing No BOM 170→147, Spool 아닌 도면 73→50(앞의 "67건"은 폐기).
- `support_receiving`에는 VOID 도면의 입고 행 254건(23개 ISO)이 있음. 실제 입고 기록이라 유지, 사용자 확인 대상.

## 2027-01-02 원문 대조 시트의 (TEMP) 분리
- `Qty Difference` 523행 중 24행(FG-118-3, FG-119-3, FG-121-5)이 (TEMP) BOM 수량 때문인 거짓 차이. `TEMP Rows`로 이동: Qty Difference 499행, TEMP Rows 32행.
- 원본 xlsx가 Excel에 열려 있어 `ISO_vs_BOM_DIFF_20270102_r2.xlsx`로 저장. 이 파일이 최신.

## 2027-01-02 최종 보고서 2종을 Report 폴더에 작성
- `Report/Fitting_Shortage_Drawing_Check_20270102.xlsx`(`scratch/fit_short_20270101/final.py`): 현재 부족 21종 170 EA. ISO별 252행 중 도면 일치 249, IG-034-5(B111) Flange 3 EA 상이, ISO 없는 BOM 2행(3 EA).
- `Report/BOM_vs_ISO_Drawing_20270102.xlsx`(`report.py` → `nobom.py`): 못 읽었던 60장을 눈으로 확인(차이 2건, 8" Gasket). 눈 확인 ISO 227, Qty Difference 491행, Checked 207행, Drawing No BOM 147. Spec Difference 149행은 미확인.
- 옛 Excel 4개는 `scratch/_archive/old/superseded/`로 이동. DB 수정 없음. `Report/`는 git에 넣지 않음.

## 2027-01-02 Qty Difference 491행 눈 확인

- 대상 214개 도면의 자재표를 이미지로 확인했다. 판독 오류는 8개 도면(같은 표를 두 번 읽음 4, 1" Pipe의 "HOLD" 표시 4)이며 가짜 차이 17행을 뺐다.
- 표를 두 번 읽는 오류가 일치 판정 도면에 숨어 있는지 원문 대조 전체를 검사했다. 전체가 중복된 도면은 없었다.
- 결과는 Qty Difference 한 시트 681행(275 ISO)이다. Checked 시트는 합쳤고 Check Result 열이 확인 경로를 표시한다.
- Spec Difference 149행은 눈 확인을 하지 않았다. DB는 수정하지 않았다.

## 2027-01-02 Spool 아닌 행의 BOM 수정 대상

- Qty Difference 548행을 수정 대상 529행, Sheet 간 이동 8행, 제외 11행으로 나눴다. 파일은 Report/BOM_Fix_Target_NonSpool_20270102.xlsx.
- 제외는 IG-036-2 Flame Arrestor 연결부와 IG-034-5(B111) Flange(둘 다 사용자 지시). 같은 라인의 Sheet끼리 합이 0인 행은 추가·삭제 대상에서 뺐다. DB는 수정하지 않았다.

## 2027-01-02 자재표 없는 도면 확인

- 유효 도면 4,051장 중 프로그램이 자재 행을 못 읽은 것은 9장이다. 눈 확인 결과 실제로 자재표가 없는 것은 CCP-W-B128-PI-140-SV-191-1 한 장(PSV-28190이 AS-023에 붙는 Joint만 표시, BOM은 Valve 1행).
- 나머지 8장은 자재표가 있고 앞선 눈 확인 대조에 이미 포함되어 있다. 2호기 B228 SV-191-1은 4" Pipe 0.2 M 표가 있다.

## 2027-01-02 최종 검증

- `tools/data_check.py` 0건, `app.py`·JS 구문 검사 통과. Drawing DB 4,051장(VOID 53 제외)은 대조 때와 같음. 같은 DB로 다시 생성한 보고서 3종은 이전과 셀 단위로 일치.
- 차이 없음 도면 60장(도면 글자 30, OCR 30) 표본을 눈으로 대조, 모두 일치.
- 발견 1. 30° Elbow를 90°로 분류(BOM은 EL4L). B037 PW 4장에서 가짜 수량 차이 8행. Qty Difference 681→673, 비Spool 수정 대상 529→521.
- 발견 2. Spec Difference의 OCR 판독 67행을 모두 눈으로 확인, 51행이 글자 깨짐에 의한 가짜 차이. 149→98. 판정은 scratch/iso_all_20270102/spec_verified.txt.
- 남은 Spec 중 A106-C(도면) vs A106-B(BOM) 5행은 B·C 비구분 규칙 대상. RW-015-1은 도면 문구 자체에 P91 S-80과 A106-B S-40이 함께 적혀 있음.

## 2027-01-02 차이 행 2차 검증

- Qty Difference: 차이 도면 274장을 다시 눈으로 확인. 기존 673행은 모두 도면 자재표와 일치.
- 누락 수정: BOM에 그 규격의 Pipe가 아예 없는 도면의 0.1~0.15 m가 허용오차(0.1*행수+0.05)에 가려 빠져 있었다. BOM 행이 없으면 허용오차를 0.05로 바꿔 31행 추가(1" 19, 2" 12). Qty Difference 704행, 비Spool Fix List 544행.
- Spec Difference 98행(72장)도 눈 확인. 도면 표기와 다른 행 없음. BOLT LENGTH 17행 포함.
- BOM을 도면에 맞추기 전에 설계 확인이 필요해 보이는 도면 표기: 304L 배관의 A182-F92 Fitting(B111·B112·B221·B222 CD-002/005), 1/2" Bolt 220 mm(B132 WD-412), RW-015-1의 P91·A106-B 병기.
- DB 변경 없음. push 안 함.

## 2027-01-02 HP·LP 계통 검토 제외

- 사용자 지시. HP(B126·B226 HS), LP(B127·B227 LS) 도면은 Spool 공급이라 보고서 2종에서 제외. Steam Blowing Valve 행(수량 0)만 있는 6장도 제외.
- Qty Difference 704→551, 차이 도면 274→242, 비Spool Fix List 544→497, Drawing No BOM 147→56, No BOM Qty Detail 191→70.
- B114·B115·B214·B215의 HS·LS(BOM system SS)는 HP·LP 계통이 아니어서 대상에 남긴다.

## 2027-01-02 화면 개선 (finish)

- 리포트 표 행 수: html zoom 때문에 rect와 offsetHeight 단위가 섞여 계산이 틀렸다. 같은 단위로 맞춤.
- Short ISO 표는 모든 행에 System·ISO·Status를 표시.
- Support 부족 행 Remark에 같은 규격(Tag+Bulk) 여유분 표시. Shortage 56 EA는 그대로이며 Net Short는 22 EA. A=/H= 치수 표기 입고로 충당되는 Clamp Shoe DN25·250·400은 현장 확인 대상.
- 점검: 메뉴 22개 JS 오류 0, data_check 실패 0, 문법 검사 통과.

## 2027-01-02 AS V-201 Spring Hanger 중복 정리 (DB)

- `14"-AS-B1·B2-28/050-GB1-V-201` VM60L-F-13 2행 삭제, Tag 없던 Bulk 2행을 34/050 Tag로 연결(입고 PL 0603 SUR-002와 매칭).
- 근거: 도면 DB에는 34/050만 있고 C03 도면에서 Tag의 34에 개정 표시, PL 0533 SUP-009에는 Clamp Shoe만 있음.
- 백업 `scratch/BACKUP_support_bom_spring_AS050_20270102.csv`. Support 부족 56→54 EA. data_check 0.
- Supply List 원본 엑셀은 고치지 않아 재적재하면 다시 제외해야 한다.
- 남은 확인: 34/050 도면의 VSG-12는 DEL인데 BOM에 Tag 행이 남아 있음(VSG-13은 ADD).

## 2027-01-02 삭제 Support Drawing 확인
- Supply List(261215) REMARK=DELETED 2행(RW-024 U-208·W-209 clamp shoe, PIP-008)을 support_bom에서 삭제(id 67107·67108). 추가분 행(PIP-021·019)은 유지. 백업 scratch/BACKUP_support_bom_deleted_RW024_20270102.csv. Supply List를 다시 적재하면 DELETED 행을 제외할 것.
- BOM Tag는 모두 Supply List에 있음. 도면 목록에 없는 1,778 Tag는 Report/Support_Deleted_Drawing_Check_20270102.xlsx에 분류, 사용자 판정 전 삭제 금지.
- 2027-01-02 34/050 Sliding Plate: DEL된 VSG-12 2행(id 73422·73423) 삭제, ADD된 VSG-13 2행(74377·74387)을 Tag로 연결. 백업 scratch/BACKUP_support_bom_VSG_AS050_20270102.csv. Supply List에는 VSG-12 행이 남아 있어 재적재 시 제외.
