# 하드웨어 설계 착수에 필요한 최소 정보 — 웹 조사 (2026-11-27)

목적: 제품 종류와 무관하게, 회로·PCB·기구·펌웨어 설계를 시작하려면 요구사항 단계에서 받아 둬야 하는 정보를 조사하고
`checklist.yaml`(1순위 반영 후 64항목)과 비교한다. 특정 제품(test-product) 기준이 아니다.
조회일: 2026-11-27 (모두). 이전의 공기질 제품 기준 조사본은 `_trash/261127_requirement-items-web_airquality.md`.

표기: **없음** = 체크리스트에 없음 / **일부** = 비슷한 항목은 있으나 설계에 필요한 수준이 아님 / (2순위)(3순위) = 이전 부족 목록에 이미 있음

## 1. 회로·PCB 설계 착수 정보
설계 외주·레이아웃 업체가 착수 전에 고객에게 요구하는 항목 (Altium, 911EDA, Green Circuits, JetPCB).

| # | 항목 | 상태 | 근거 요약 |
|---|---|---|---|
| P1 | **보드 외곽·고정 홀·배치 금지 영역·부품 높이 제한** | 일부 (`mechanical.size`, 콘셉트 단계에서 간접 도출) | 외곽은 레이아웃 전에 확정해야 함 — 착수 후 바뀌면 영향이 큼 |
| P2 | **특수 신호 기술** (고속, RF, 임피던스 제어, 차동) | 없음 | 적층·설계 규칙을 착수 전에 정해야 함. 중간에 층 수를 바꾸면 대작업 |
| P3 | **최대 내부 전압·절연 요구** (상용 AC 연결 여부, 연면·공간 거리) | 없음 | 설계 규칙에 연면거리·공간거리 포함. 안전 규격 적용 여부를 결정 |
| P4 | **전원 트리·시퀀싱** (레일 간 순서, 부하별 전류) | 일부 (`rails`) | 전원 트리 검토: 공급원·부하·시퀀싱·데이터시트 커패시터 |
| P5 | **커넥터 종류·위치·핀 배정** (전체 외부 커넥터) | 일부 (모듈의 `host_link.pinout`만) | 레이아웃 체크리스트의 기구 항목 |
| P6 | **기존 설계 자산** (재사용 회로도, 라이브러리, 지정 부품) | 일부 (`references`, `user_specified_parts`) | 착수 자료: 기존 회로도, 부품번호, 데이터시트, 라이브러리 |
| P7 | **산출물 형식** (Gerber·BOM·좌표·STEP 등, 납품 대상) | 없음 | 착수 자료: 기대 산출물과 일정 |

## 2. 기구 설계 착수 정보
외함 설계 가이드·견적 요청(RFQ) 체크리스트 (prototypeguru, fabcon, silkbridge, 6CProto, PCBway).

| # | 항목 | 상태 | 근거 요약 |
|---|---|---|---|
| M1 | **보관·운송 환경** (보관 온습도, 결로, 진동·충격·낙하) | 일부 (동작 온도만) (2순위) | 환경이 소재·밀봉 수준·마감을 결정 |
| M2 | **IP 등급의 기준 규격·시험 조건** (조립 완성품 기준) | 일부 (`ip_rating` 등급만) | IP는 조립 완성품 시험 요구로 다뤄야 함. 가장 낮은 부품 등급이 전체 등급 |
| M3 | **서비스·분해 요구** (분해 가능, 부품 교체, 접근 패널) | 없음 | 서비스 방식이 체결 방식(나사·스냅·접착)을 결정 |
| M4 | **케이블 진입·배선 공간** | 없음 | 흔한 실수: 커넥터 공차, 케이블 굽힘 반경, PCB-벽 간격 |
| M5 | **제조 방식·공차 등급** (3D프린팅/사출/판금, 핵심 공차) | 일부 (`material`) | 핵심 공차: 고정 패턴, 부품 개구부, 결합면 |

## 3. 펌웨어 설계 착수 정보
산업용 펌웨어 개발 가이드, Arm EBBR/BBSR, Memfault, IEC 62443-4-2 체크리스트.

| # | 항목 | 상태 | 근거 요약 |
|---|---|---|---|
| F1 | **동작 모드·상태** (시작, 정상, 고장, 안전, 업데이트, 서비스) | 일부 (`features` 순서만) | 모드를 명시적 상태 머신으로 정의 권장 |
| F2 | **고장 대응** (워치독, 브라운아웃, 쓰기 중 전원 차단, 안전 상태) | 없음 | 브라운아웃을 1급 고장으로, 출하 전 워치독·BOR 임계값 확인 |
| F3 | **시간 요구** (부팅 시간, 응답 시간, 고장 대응 시간) | 없음 | 비기능 요구에 타이밍 포함 |
| F4 | **업데이트 보안** (서명, 롤백 방지, 실패 복구) | 일부 (`update` 방식만) (3순위 보안) | 서명만 있고 롤백 방지가 없으면 안전하지 않음 |
| F5 | **로그·진단** (리셋 원인, 오류 카운트, 시간 동기) | 없음 | 워치독 리셋·브라운아웃·업데이트 실패·통신 오류 기록. 비밀정보 기록 금지 |
| F6 | **디버그 포트 출하 처리** (읽기 보호, 디버그 비활성화) | 없음 | 출하 체크리스트: 읽기 보호, 디버그 출력 제거, 버전 고정 위치 |

## 4. 검증·인증 (공통)
ISO 13485 7.3.3 설계 입력 요건, 하드웨어 PRD·EVT/DVT/PVT 체크리스트, IEC 61000-4-2.

| # | 항목 | 상태 | 근거 요약 |
|---|---|---|---|
| V1 | **요구마다 검증 방법·합격 기준** | 없음 (2순위 "수용 기준") | 설계 입력은 완전·명확·검증 가능·상호 무모순이어야 함 |
| V2 | **개발 단계 게이트** (EVT/DVT/PVT 종료 기준) | 없음 | DVT에 기구·환경·신뢰성·안전·EMC 시험 |
| V3 | **적용 규격 목록** (안전·EMC·무선·환경·제품군 규격) | 일부 (`certs`: KC/CE/FCC 수준) | 제품군·판매 지역이 적용 규격을 정함. 착수 자료에 UL/IEC/CE/FCC/RoHS 요구 확인 |
| V4 | **제품군별 의무 인증 확인** (측정기기·의료·어린이 제품 등) | 없음 | 제품 분류에 따라 별도 법정 인증이 붙음 (예: 한국 측정기기 성능인증) |
| V5 | **ESD·서지 시험 레벨** (kV, 기준 규격) | 일부 (1순위 `protection`은 유무만) | IEC 61000-4-2는 레벨만 정의, 제품군 규격이 레벨을 정함 (예: CISPR 35 ±4kV 접촉/±8kV 기중) |
| V6 | **안전 요구·위험 분석** (고장 시 위해, 안전 상태) | 없음 | 설계 입력에 위험관리 결과 포함 |
| V7 | **판매 지역별 사이버보안 규제** | 없음 (3순위 보안) | EU: 무선기기 RED 위임법(2025-08-01, EN 18031), 유선 포함 CRA(2027-12) |
| V8 | **유해물질 규제** (RoHS·REACH, 한국 환경성보장제도) | 없음 (3순위) | 한국: 2028년부터 DC 1500V/AC 1000V 이하 전 전기전자제품으로 확대 |

## 5. 결론 — 체크리스트에 넣을 후보
- **이미 2·3순위에 있는 것**: V1, M1, F4·V7(보안), V8 — 근거만 보강하면 됨
- **새로 추가할 것 (설계 착수에 직접 필요)**: P1, P2, P3, P4, P5, P7, M2~M5, F1, F2, F3, F5, F6, V2, V3, V4, V5, V6
- **질문 수 관리**: 대부분 조건부(when) 또는 "기본값 제안 후 확인"으로 넣어야 인터뷰가 길어지지 않음
  - 예: P2·P3는 "해당 없음" 기본 제안, F2·F6은 표준 세트(워치독+BOR, 출하 시 읽기 보호) 제안 후 확인

## 6. 출처 (조회 2026-11-27)
- 회로·PCB: [Altium 레이아웃 전 체크리스트](https://resources.altium.com/p/completing-pre-layout-design-checklist-can-keep-your-pcb-design-crashing), [911EDA 회로도 작성 절차](https://www.911eda.com/resources/schematic-capture-process/), [911EDA 견적 자료](https://www.911eda.com/resources/pcb-design-quote-files/), [Green Circuits 고객 자료](https://www.greencircuits.com/data-input-requirement-from-customers/), [JetPCB 레이아웃 체크리스트](http://eu.jetpcb.com/Public/en-US/docs/Layout%20Design%20Checklist.pdf), [LanPDT 설계 검토](https://lanpdt.com/pcb-design-review/)
- 기구: [prototypeguru](https://prototypeguru.com/electronic-enclosure-design-guidelines/), [fabcon IP](https://fabcon.com/articles/product-development-design/specify-ip-ratings-electronic-enclosures/), [silkbridge 밀봉](https://www.silkbridgeltd.com/waterproof-electronics-enclosure-design-gaskets-overmolding-welding-and-ip-rated-production/), [6CProto 판금](https://www.6cproto.com/resources/blog/how-to-design-a-sheet-metal-enclosure-ip-emi-thermal-and-assembly/), [PCBway 외함](https://www.pcbway.com/blog/PCB_Design_Layout/PCB_Enclosure_Design_Guide_Materials_IP_Ratings_and_DFM_Considerations_3349fb77.html)
- 펌웨어: [산업용 펌웨어 가이드](https://www.scribd.com/document/968679646/Firmware-Development-Guideline-EU-US-v1-0), [Arm EBBR](https://arm-software.github.io/ebbr/), [Arm BBSR](https://documentation-service.arm.com/static/68775ff446dc1e49e34ba2b0?token=), [Memfault OTA](https://memfault.com/blog/ota-update-checklist-for-embedded-devices/), [워치독·브라운아웃](https://iotdigitaltwinplm.com/watchdog-timers-brownout-detection-and-fault-recovery-for-iot-devices-designing-firmware-that-never/), [IEC 62443-4-2 체크리스트](https://things-embedded.com/us/white-paper/iec-62443-4-2-hardware-security-checklist/), [STM32 출하 펌웨어](https://siliconwit.com/education/embedded-programming-stm32/low-power-production-firmware/)
- 설계 입력: [ISO 13485:2016](https://dms.csoftintl.com/wp-content/uploads/2018/01/ISO-13485-2016-EN.pdf), [Orcanos](https://www.orcanos.com/blog/cgmp-design-development-plan-general-iso-134852016-5-clause-7-2), [LearnGxP](https://www.learngxp.com/iso-134852016/3-categories-of-design-and-development-inputs-iso-13485/), [Kelsey QMS](https://kelseyqms.com/crosswalk/qmsr/req-iso13485-7-3-3)
- PRD·검증: [Fictiv PRD](https://www.fictiv.com/articles/prd-product-requirements-document), [Visure HRS](https://visuresolutions.com/plm-guide/write-hardware-requirements-specification/), [BestPCBS EVT/DVT/PVT](https://www.bestpcbs.com/blog/2026/07/electronic-product-development-testing/), [Westlake hardware-checklists](https://github.com/Westlake-Systems/hardware-checklists)
- ESD: [TI ESD Fundamentals](https://www.ti.com/lit/pdf/sszt871), [Accelonix/Ametek](https://accelonix.nl/wp-content/uploads/3_LB-Ametek_ESD_2024V2.pdf)
- 규제: [Schutzwerk RED](https://www.schutzwerk.com/en/compliance/red/), [RED vs CRA](https://regulatorydecoded.com/red-cybersecurity-delegated-act-compliance-cra/), [김앤장 한국 RoHS 확대](https://www.kimchang.com/ko/insights/detail.kc?sch_section=4&idx=32929), [KTL 간이측정기 성능인증](https://customer.ktl.re.kr/web/contents/K101060000.do)

## 7. 한계
- 출처 대부분이 업체 블로그·가이드다. 표준 원문(ISO 13485 외)은 직접 확인하지 않았다.
- 의료(ISO 13485)는 설계 입력의 "분류 틀"로만 참고했다. 의료기기 요구를 적용하는 것이 아니다.
