# Checklist — 전체 코드 점검 개선 1~4절 적용 (2026-09-27)

Plan: 2026-09-27 전체 점검 보고서의 개선안을 적용. 사용자 결정 — 1절 ② 쓰기 권한 보호는 보류, BOM Upload는 제거, Overall %는 BOM 항목 수 가중, Heat No·MTR은 보류.

## 1절 (로직, 높음)
- [x] ① BOM Upload 기능 제거 (버튼·모달·삭제/삽입 코드)
- [x] ③ Valve Rating 필터 정확 일치 (CL150≠CL1500, CL300≠CL3000) + Rating/Item 목록을 데이터에서 추출
- [x] ④ Shipping 저장 시 날짜 검증 (Issue Date ≥ On-Site Date, Issue는 On-Site 상태에서만) — 값이 바뀐 PKG만
- [x] ⑤ Shipping 저장 시 바뀐 칸만 전송 (동시 편집 덮어쓰기 방지)

## 2절 (로직, 중간)
- [x] 입고 집계 기준 통일 (Dashboard/Summary/Shortage 공용 함수, Valve는 BOM Tag 매칭)
- [x] Overall % = BOM 항목 수 가중 평균
- [x] 상태 없는 PKG → Data Health 카드로 노출 (규칙 자체는 유지)
- [x] Shortage 자동 갱신 60초 → 5분 + 화면 숨김 시 건너뜀
- [x] 검색어의 쉼표·괄호가 조회를 깨지 않도록 처리

## 3절 (메뉴·화면)
- [x] 동작 안 하는 Add New Material 폼 제거
- [x] Valve Item 필터를 데이터에서 추출 (PLUG/SAFETY/CONTROL 포함)
- [x] Spool 진행률 계산식 통일 (Tag 매칭 기준)
- [x] 사용자 입력값(Remark/Item 등) HTML 이스케이프

## 4절 (범위 확장)
- [x] ISO 단위 불출 기록(MIV) — issuance 테이블에 tag/miv_no 컬럼 추가, Material Finding에서 기록·표시
- [x] 자재 확보 ISO 목록 Excel Export (Overview ISO Readiness)
- [x] OS&D — pl_updates에 osd 컬럼 추가, Shipping에서 입력·필터·Export
- [x] Shortage에 Expediting(우선순위/목표일/상태) 연결 + 최우선 필요 System 표시
- [ ] (보류) Heat No·MTR 추적 — 원본 데이터 없음

## 마무리
- [x] node --check + 로컬 브라우저 확인
- [x] 설계 문서(docs/superpowers/specs/2026-07-03-material-control-program-design.md) 갱신
- [x] semantic commit (push는 finish 때 — 아직 안 함)

## ISO PDF → BOM Excel 추출 (2026-10-03)
- [x] ipcs-drawing DB에서 VOID 제외 최신 Revision ISO 3,973장 목록 확보 (`scratch/iso_latest.json`)
- [x] Cloudinary PDF 접근 방식 확인 (file_link 공개 URL, 사용자 승인)
- [x] BOM 행이 텍스트 레이어가 아님을 확인 → OCR(rapidocr, `scratch/ocrenv`) 채택
- [ ] 전체 PDF 다운로드 (`scratch/iso_pdf/`)
- [ ] OCR 파서 작성 + 샘플 30장 검증
- [ ] 설명→MatCode/Mat1/Mat2/Rating 매핑 (기존 bom 테이블 기준 사전)
- [ ] 전체 실행 → Excel 산출 (+ 기존 bom 합계 대조, OCR 저신뢰 행 표시)
- [x] 전체 PDF 다운로드 (3,973장, `scratch/iso_pdf/`)
- [x] 벡터 재렌더링 인식 파서 작성(`scratch/vecread.py`) + 샘플 40장 검증(ISO 단위 Pipe·EA 합계 일치 29/40)
- [x] 설명→MatCode/Mat1/Mat2/Rating 매핑 + Excel 빌더(`scratch/build_excel.py`)
- [x] 전체 추출 실행(3,973장, 6,645초, 오류 0) → `ISO_PDF_BOM_Extract_261003.xlsx` 생성

## 전체 코드 최적화 + finish (2026-12-02)
- [x] 임시/디버그 코드 점검 (console.log·debugger·TODO·주석 처리된 코드 없음)
- [x] 미사용 코드 전수조사 — JS 함수/변수 0건, CSS 클래스 6개(12규칙) 제거
- [x] 성능: 시작 시 Supabase 30→22요청, 9.4MB→4.7MB / BOM 필터 옵션 카테고리별 캐시 / Support Receiving 필터 지연 로딩 / vendor 정적파일 캐시
- [x] 안정성: BOM 필터 탭 빠른 전환 경쟁 조건 가드
- [x] 전 기능 검증: 사이드바 16항목·BOM 9탭·Stock 하위탭·Data Health·Finding 검색·Shipping·Export 3종, 콘솔 오류 0
- [x] semantic commit + push

# Checklist — 매칭 보강 (2026-12-05, 추천 2-1·2-2·3-1)

Plan: 설계·Vendor MatCode 불일치와 ISO 이름 불일치로 인한 Stock 오차를 줄인다.

- [x] 3-1 BOM ISO vs Joint Master 불일치 원인 분석 (342장: 시트번호 누락 328, Joint Master에 없음 14)
- [x] 3-1 시트가 1장뿐인 Speciality ISO 230장(261행) 시트번호 보정 (백업 후)
- [x] 3-1 Data Check "ISO vs Joint Master" 카드 + `v_iso_joint_unmatched` 뷰
- [ ] 3-1 시트가 여러 장인 98장 + ISO 없는 Valve 1,173행 → Valve OCR 스윕 완료 후 Tag로 확정
- [x] 2-1 감사 규칙을 `tools/matcode_rules.py`로 분리 (감사 결과 동일 확인)
- [x] 2-1 `tools/matcode_gate.py check` — PL 행별 MatCode 추천·규칙 검사 리포트
- [x] 2-2 `matcode_alias` 대응표 + `learn` 명령 (bom/receiving 확정쌍 학습, 충돌 제외)
- [x] 2-2 learn 실행(988건 학습, 플랜지 RF/FF 충돌 11건 제외) / check CLI 시험 / 커밋

# Checklist — Shortage Report 탭 (2026-12-06)
- [x] 사이드바 Finding 위에 "Report > Shortage Report" 메뉴 추가
- [x] `_buildStockRows(cats, ignoreFilters)` — 화면 필터와 무관한 전체 집계 옵션 추가(기존 호출은 동작 동일)
- [x] 카테고리별 요약(BOM 항목/부족 항목/수량/입고율) + 부족 자재 상세 표(카테고리·검색 필터, Excel Export)
- [x] 검증: Others 부족 565EA·Pipe PIS A106-B 1" 4,868m가 DB 계산과 일치, 콘솔 오류 0, Material Status 필터 정상

# Checklist — Material Finding(ISO) Installed/Ongoing/In Stock 전환 (2026-12-06)
- [x] 표 열 변경: Issued Qty·Stock(불출 기준) 제거 → Installed / Ongoing / In Stock / Status 추가 (MIV Qty는 참고용 유지, Record MIV 기능 그대로)
- [x] 상태 규칙: ISO가 Joint Master 용접 전체 완료=Installed, 일부=Ongoing(라인 수량 전체), 그 외 Received≥BOM=In Stock / 일부=Partial / 0=Not Received. 시공 중인데 입고가 BOM보다 적으면 Check
- [x] FIFO: 같은 MatCode의 PKG를 On-Site 빠른 순으로 배분하되, 이미 Installed/Ongoing인 ISO가 먼저 소진 → 나머지는 System 시공 우선순위
- [x] 검증: Installed ISO(B028-ST-443-1)·Ongoing ISO(B129-LC-046-2)·미착수 ISO 6개 확인, 콘솔 오류 0
- [ ] (미적용) Support Material 탭은 기존 Issued 기준 그대로 — 필요 시 별도 요청

- [x] (2026-12-06) Material Finding Support Material �ǵ� Installed/Ongoing/In Stock ����, Material ���� �߰�, Search��Export to Excel ���� �� �и� ��ġ(Print�� ������ ��), ISO �ǵ� ���� ��ġ+Export �߰�

- [x] Shortage Report: "Short ISO Drawings" 탭 추가 (부족 자재가 있는 ISO 목록, 카테고리/System/검색 필터, Export/Print, 행 클릭 시 Material Finding 이동)

- [x] 최적화+finish: 코드 점검(미사용 0), gzip 적용, 사이드바 전 화면 검증, push

- [x] (2026-12-07) TAG Item Accessory 탭 추가 (Valve/Speciality 부속 자재, Item/Mat/Size/Rating 분리, 필터, Export)

- [x] (2026-12-07) finish: Description 툴팁 따옴표 잘림·Accessory 검색(Item)·Excel 열 너비 수정, 사이드바 19개 JS 오류 0, push. v=20261210h

- [x] (2026-12-08) finish: Data Health 페이지 네비게이터, 사이드바 19개 JS 오류 0, push

- [x] (2026-12-08) finish: Shortage Report Item 필터, 문법 검사·화면 확인, push

- [x] (2026-12-08) BOM tab: Category replaces System, ISO/Line No status filters removed

- [x] (2026-12-08) optimize+finish: BOM Category change verified (19 screens, 5 BOM exports, no JS errors), push

## 2026-12-08 Material Status KPI
- [x] Piping/Fitting/Others 탭 분리(Others 맨 아래)
- [x] Piping/Fitting/Valve/Speciality KPI 6장, 상단 배너·페이지 제목 숨김
- [x] 화면 검증(분리 합계 = 기존 통합, Dashboard 입고율 일치, JS 오류 없음)

## Pipe/Fitting/Others PL 수량 대조 + 0610 EA→M 수정 (2026-12-10)
Plan: Raw File Detail PL·구매팀 PDF(9차/6차 예정 제외)를 receiving과 대조하고, 근거가 2개 이상 일치하는 오류만 수정한 뒤 전 화면 반영을 확인.
- [x] Detail PL ↔ DB 대조 (Invoice·패키지·사양 단위)
- [x] Pipe EA 등록 전수 조사 (0609 12행, 0610 10행)
- [x] PDF ↔ DB 대조
- [x] 백업 후 수정 반영, 건수·합계 검증
- [x] KPI·전 탭 반영 확인
- [x] 등록 규칙 문서 갱신, commit

## 2026-12-10 UI 잘림 점검
- [x] 전 화면 자동 점검(1366/1920)
- [x] 공통 CSS·필터 줄 수정
- [x] 재점검(1280/1366/1920, 모달·인쇄 화면은 미점검)

## 2026-12-10 최적화·finish
- [x] 죽은 CSS 제거, Shipping Print, Support BOM 버튼 연결
- [x] 전 화면 배치·Export 23개·Print 검증
- [x] commit, push

## 2026-12-10 속도 개선
- [x] 뷰 3개 개선·검증
- [x] 초기 로딩 개선·검증
- [ ] push (finish 대기)

## 2026-12-11 Connection Type 열
- [x] 품목 표 전체에 Conn. Type 열 추가(화면·Excel·Print)
- [x] 화면별 열 개수·값, Excel 열 위치 검증
- [x] commit, push

## 2026-12-11 Connection Type 필터
- [x] Rating 필터가 있는 화면에 Conn. Type 필터 추가
- [x] 선택값별 목록 일치, 1920px 1줄 확인
- [x] SWRF Flange가 WNRF로 보이던 표기 수정
- [x] commit, push

## 2026-12-12 필터 미반영 점검
- [x] 전 탭 필터 선택값별 결과 점검(Material Status·Receiving·BOM·Report·Shipping)
- [x] Status 필터(Ongoing/Installed/In Stock) 수량 기준으로 수정
- [x] Speciality Receiving Size 필터와 열 표시 통일
- [x] commit, push

## 2026-12-12 Receiving Status/Date 분리
- [x] Receiving 8개 표와 Excel에 Date 열 추가(Issued=초록, On-Site=주황)
- [x] commit, push

- [x] BOM Pipe 제외 전 수량 정수화 (011caf4)
- [x] 전 표 열 폭 균형 배분 (80a8a74)

- [x] Material Status 4개 패널 Status 필터 삭제

- [x] Material Status 6개 화면 틀 고정

- [x] Valve ISO 검토 파일 2차 반영(187행)

- [x] Data Health 필터 삭제, 한 줄 표시

- [x] Material Status Valve·Speciality·Support에 System/ISO Drawing/Tag 필터 추가

- [x] Material Status Tag 탭: Tag 필터를 Item 앞으로, Line No 필터 추가

- [x] Valve·Speciality·Support System을 Drawing DB 기준으로 정리(447행)

- [x] 2026-12-17 LB/SB BOM(261210) Pipe/Fitting 전체 교체(43,764→43,837행), 신규 MatCode 8건 추가
- [x] 2026-12-17 PGU-DE-0631 Packing List(SBP-001~007, 81행) receiving 등록, GSKT 4" CL600 마스터 추가
- [x] 2026-12-17 Support BOM(Supply List 20261215) 전체 교체(16,206행), VOID ISO 254행 재삭제
- [ ] Support 미등록 Packing List 등록(0523-SUR-016~019, 0615-SUR-001~010, 0626-SUR-001~005) — PL 파일 수령 후
- [ ] Others(GSKT/STB) BOM 갱신 — 신규 BOM의 Bolt&Gasket 시트가 비어 있어 이번에 미변경, 설계팀 재송부 확인
- [x] 2026-12-21 LO 1" Ball Valve 18개 BOM CL150 정정, 0474 SPARE에 Tag 배정
- [ ] 배정한 SPARE 18개의 명판 150# 현장 확인
- [ ] B1/B2-MV-32491 Globe(CL600, SW) 미입고 — PL 누락 여부·납품 예정 확인
- [x] 2026-12-21 32490 명판을 B1/B2-MV-32491로 배정(위 Globe 미입고 항목 종결)
- [ ] 0562 밸브 본체 실물 수량 확인(원본 344 / DB 359)

## 2026-12-21 최종 Valve List
- [x] 삭제 Tag Remark "Deleted" 기입
- [x] Spare 전용 확인
- [x] Valve List vs PL 종합 보고서
- [ ] 설계 확인: Ball 1"·2" Rating, 목록 외 입고 Tag 6개
- [ ] DB 확인: NV Type, 1500# Globe 6건

## 2026-12-21 Valve 도면 규격 대조
- [x] 제작 도면 146001~146007과 입고·BOM·설계 List 대조 보고서
- [x] 입고 DB 74행 정정(Check 밸브 형식 42, End 27, Size 5)
- [x] 단조 변경 승인 반영(28 Tag, 입고 DB·BOM·PL 0391·설계 List)
- [x] Ball CL150(List CL600) 66 제외(설계 List 별도 변경 예정)
- [ ] 설계 확인: 형식·Class 상이 6
- [x] 보고서에 Summary·설계 확인 시트 추가
- [ ] 사용자 최종 검증 후 DB 업데이트


## 2026-12-25 Valve 신규 BOM 확정 (진행 중)
- [x] BOP Valve List vs 3D Model 대조, ISO Review N 대조
- [x] Verification Valve List 작성(ISO Review - N + 3D only, MV/NV만, Steam Blowing 제외)
- [x] BOP BOM vs Verification 통합 파일, Compare 수식 자동 갱신
- [x] Size·Type 차이 21건 ISO 도면 확인 → 차이 0
- [x] 32490(옛 번호)·RUSSIAN only FO 4개 BOP BOM에서 삭제
- [x] Speciality 시트 추가, 산출 엑셀 서식 점검(맑은 고딕 10·가운데)
- [ ] 추가 후보 처리 방향 결정(12-27 기준 105)
- [x] (12-27) Compare 수식 보정(M열 #REF!, Drain Valve 반복 행)
- [x] (12-27) Special Valve List 시트 267 + 확정 BOM 파일(링크 자동 갱신)
- [x] (12-27) B2-MV-343443 오타 수정, B1-MV-32/435 중복 삭제, 35151/37174 Verification 값 유지
- [ ] Type·Size 빈칸 11행 사용자 추가 검증
- [ ] BOM 확정 후 DB 반영
- [x] (12-28) By Vendor 23 별도 시트, ISO Check 'Review' 결과 → BOM 자동 반영, 검토 PDF 46건
- [x] Review 시트 미검증 건 → 도면 직접 확인으로 종결(사용자 검토 불필요)
- [x] (12-28) Confirmed BOM을 DB bom 형식으로 변경, Valve 정보는 BOP Valve List에서 링크
- [x] (12-28) 특수 밸브 263 DB 값 반영, C01 Deleted 24건 By Vendor 이동
- [x] Valve 정보 없는 60행 → 확인 파일 시트 1·2·4로 이관
- [x] (12-28) 특수 밸브 Size 9·재질 4 정정, Pending Design 시트 240, 설계 질의 파일 갱신(240+38)
- [x] 설계 질의 파일 → 확인 파일 시트 3으로 통합
- [x] (12-28) 확인 사항을 Fixed BOM Check List (261228).xlsx 한 파일로 통합(4개 시트, 답 자동 반영)
- [x] (12-28) 확인 파일 시트 1 중복 Tag 10건 제안대로 반영
- [x] (12-28) Drain Valve 2" 14건 GATE 확정(PL 0611)
- [x] (12-28) 도면 BY VENDOR 10건 이동, ST-481 Tag 오기 8건 정정
- [x] (12-28) 시트 3 도면 대조 — 도면 Tag 오기 16건 정정(230 → 214, 시트 2 남은 14)
- [x] (12-28) P&ID `*` 표기 대조 — FO 12건 By Vendor 이동
- [x] (12-28) P&ID `*`가 있으나 우리 PL로 입고된 13건 — 12건 BOM 유지, 37416은 Confirmed BOM으로 이동
- [x] (12-28) Pending Design·시트 3에 Received Size 열 추가
- [x] (12-28) 누락된 B2-PSV-32006을 특수 밸브·Confirmed BOM에 추가
- [x] (12-28) Steam Blowing 시트 신설 — Drain Valve 18 이동, HSB·LSB-MOV와 여분 1 추가(총 21)
- [ ] BOM 확정 후 입고 Tag 정정(34567·34568, 32490·32495, 36432~36435 중복, 29109, 0562 과다 15)
- [ ] 확인 파일 답변(시트 2: 2, 시트 3: 213 설계팀, 시트 4: MOV 4)
- [x] (12-28) Speciality 최종본 등록(BOM 412) + SPARE SPECIALITY 서브탭(Spare 7, By Vendor 1)
- [ ] Speciality 입고 Tag 16건 정정(ST→STR 4, B0-FH→B1/B2-FH 12) — 사용자 확인 대기
- [ ] Speciality Size 상이 22건 + 5"/6" Hose 12건 사용자 확인
- [x] (12-28) Valve BOM DB 교체(2,812) + STEAM BLOWING·BY VENDOR 서브탭
- [ ] Pending Design 213건(입고 211) 설계 회신 후 BOM 추가 또는 제외
- [x] (12-28) PENDING DESIGN 서브탭(213건)
- [x] (12-28) Speciality Check List 답 43건 반영
- [x] (12-30) B0-FJ-36004·36005(8", 각 1 EA), B1·B2-ED-34001(4" x 3") 반영
- [ ] B1-SP-26491 설계 확인 중 — 그동안 Spare 처리(12-30)
- [x] (12-30) B1·B2-SG-32007 입고 각 2 EA 확인
- [x] (12-30) Speciality 확인 목록 4·5·7·8·9번 확인 완료(Approval Y)
- [x] (12-30) data_check에 Tag 자재 입고 2 EA 이상 검사 추가
- [x] (12-28) Support 입고 Part No 재연결·선납 자재 DB 반영 (Shortage 6,414→1,572건)
- [ ] Speciality Check List (261228) '3 Support' 시트 26건 답 (Snubber 10 Tag, Tag 상이 3, PL에 없음 7, C200 4, 공통 2)
- [x] (12-28) Bulk 절단 형강 1,521행 Shortage 제외 (remark='Cut from Bulk')
- [x] (12-28) v_support_kpi 입고량을 품목별 BOM 한도로 변경 (25,112 / 25,201 = 99.6%)
- [x] (12-29) 입고 Valve Tag 정정 29109 4건 (GATE 2개 → B1-MV-32192·32193, Valve 미입고 13→11)
- [x] (12-29) Speciality Check List '2 Valve 미입고' 시트의 32192·32193 정정
- [x] (12-29) 현장 확인: 32192·32193 GATE, 29109 GLOBE 제자리 설치 (사용자 확인)
- [x] (12-29) Valve 구매 필요 3건 재확인·배정 (미입고 11→8), 0542 SPARE 규격 19개 정정
- [ ] 현장 확인: 0611의 37174 이름표 Valve가 2" GLOBE인지, 0542-BOP-VLV-003 SPARE의 F316 각인 2개

## BOM 탭 필터 개편 (2026-12-29)
- [x] Valve Item의 "VALVE" 생략, MOV·TCV·PV 등 Tag 코드 우선 표기
- [x] Size 필터 동작, Excel에 Size 열 (VENDOR Excel은 Item·Size)
- [x] Category 필터 삭제 (MATCODE MASTER는 유지)
- [x] 왼쪽→오른쪽 연동 필터 (BOM 5개 탭, VENDOR, SUPPORT)
- [x] 로컬 브라우저 확인
- [x] PL 0523 원본 Rev.4 반영(Support Shortage 51→21건)
- [x] Valve 설계 확인 답(Keep 210·Delete 2) BOM 반영
- [x] 전면 재점검, 종류별 Material Check List, 최적화·finish (2026-12-29)
- [x] (12-30) 전체 코드 점검, 로딩 중 진입 버그 등 수정, 최적화·finish
