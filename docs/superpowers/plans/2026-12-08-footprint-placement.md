# 부품 풋프린트·배치 재설계 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`).

**Goal:** 부품 DXF·STEP을 검증된 원본(라이브러리·제조사 파일) 우선으로 정확히 만들고, 기구 배치가 요구사항의 모든 기능 부품을 사용자 설계 원칙(우선순위·USB·고정 홀·PCB 1.6T)대로 배치하게 한다.

**Spec:** `docs/harness-questions-answered.md` 3장 추가분(2026-12-08 사용자) + 사용자 피드백 "Footprint DXF 치수·패드 위치·좌표 모두 틀림, Placement·PCB 크기 모두 틀림" + 브랜치 검토 `.superpowers/sdd/2026-12-05-mech-agent-core/branch-review.md` I2·I3·M5·M7.

## 원인 분석 (2026-12-08)

### 부품 DXF
1. **원본을 쓰지 않고 데이터시트 그림을 손으로 옮겼다.** 예: USB4105는 KiCad 10 기본 라이브러리에 공식 풋프린트가 있는데, 에이전트가 도면을 읽고 신호 패드 y를 "도면 비례 판독"으로 추정(0.53, 실제 0.575). ESP32-S3-MINI-1U는 Espressif가 랜드 패턴 원본·STEP을 내려받게 해 두었는데(데이터시트 p45), 도면의 "14"를 패드 바깥끝으로 읽어 패드 열 전체가 0.4mm 안쪽에 그려짐(KiCad 같은 패키지 S2-MINI-1U 패드 중심 ±7.0, 우리 ±6.6).
2. **검사기가 "자기 일관성"만 본다.** `check_pcb_part.py`는 값마다 쪽 번호가 있는지, DXF가 dims.yaml과 같은지만 검사한다. 값이 데이터시트와 맞는지는 아무도 대조하지 않는다(부품 비교표에는 있는 Codex 독립 대조가 풋프린트에는 없음).
3. **형식이 너무 단순하다.** 패드는 사각형만(원·타원·둥근 사각 없음), 슬롯 드릴 없음, 패드 회전 없음, 실크·1번 핀 표시 없음(지금 PIN1은 Ø0.3 점). 그래서 USB 슬롯, 포고 원형 패드, 엔코더 고정 다리가 모양부터 다르게 그려진다.
4. **사람이 보는 확인이 없다.** DXF를 그림으로 그려 데이터시트 도면과 나란히 보여 주는 단계가 없어, 틀린 채로 배치까지 갔다.

### 배치·PCB
1. **틀린 부품 DXF 위에 배치했다** (위 1~3이 그대로 전파).
2. **주요(노출) 부품만 배치했다.** 지금 절차는 콘셉트 C2 형상에 노출 부품 6개만 올리고 나머지 IC는 회로 단계로 미룬다. 새 원칙은 "기능에 해당하는 모든 부품이 PCB에 실장"이므로 PCB 크기 산정 근거 자체가 틀렸다(배터리 커넥터·충전 IC·LDO·앰프·LED 등 없음).
3. **설계 규칙이 없거나 달랐다.** PCB 두께 1.0(콘셉트 값, 원칙 1.6T 고정), PCB 고정 홀 Ø2.3(케이스 관통 구멍 규칙 MECH-S15를 PCB에 씀, 원칙은 볼트+3.4 = M2 Ø5.4), USB는 PCB 가장자리에 맞추고 케이스 벽에서 3.4mm 안쪽(원칙: 외벽 기준 1mm 안쪽), 배치 우선순위 없음, 공간 부족 시 단계(최소 크기 재검색 → PCB 2장 → 크기 확대) 없음.
4. **PCB 외곽이 케이스(콘셉트)에서 정해졌다.** 원칙은 부품 배치에서 PCB 크기를 정하고, 부족할 때만 위 단계로 키운다.

## 사용자 결정 (2026-12-08)
- Case 5번 폴더 `05-Parts` → `05-Assembly` (init_project·문서·에이전트·interview-test 폴더 이동).
- 데이터시트는 지금부터 `02-PCB/05-Datasheet/<부품명>/` 폴더로 정리 (interview-test 기존 PDF도 이동, 백업 후).
- 부품 STEP의 랜드 패턴은 **Fusion 스케치**로 PCB 접촉면(z=0)에 넣는다 (얇은 바디 아님). STEP 내보내기에 스케치가 남는지 실측으로 확인해 보고.
- 도구 수정 후 interview-test mech.interface(모든 기능 부품) 재실행 승인 (예상 15~25 USD).

## Global Constraints
- 규칙 L1: 데이터시트·원본 값과 다르면 수정 필수. 값마다 출처(파일·URL·쪽·조회일).
- 원본 우선순위: ① KiCad 설치 라이브러리(`C:/Program Files/KiCad/10.0/share/kicad/footprints`, `3dmodels`) ② 제조사 공식 풋프린트·STEP ③ 둘 다 없을 때만 데이터시트로 제작 + Codex 독립 판독 대조.
- 랜드 패턴 원점 = 랜드 패턴(패드·드릴) 가장 바깥 사각형의 정가운데. 실크 선폭 0.2mm, 1번 핀 표시 포함.
- 외부 다운로드는 사용자 승인 범위 안에서만(데이터시트와 같은 흐름), 결제·로그인 필요한 사이트(SnapEDA 등) 사용 안 함.
- 실제 `claude -p`·Codex·Fusion 실측은 사용자 비용 승인 후.

## Tasks

### Task 1: 풋프린트 원본 가져오기 `scripts/footprint.py`
- `from_kicad(<.kicad_mod>) -> fp dict`: 패드(이름, 모양 rect/roundrect/circle/oval, x, y, w, h, 회전, 드릴 round/oval, smd/tht), F.SilkS 선(선폭은 0.2로 통일), F.Fab 외형, 원점을 랜드 패턴 바깥 사각형 중심으로 옮김. KiCad Y(아래 +)→DXF Y(위 +) 변환.
- `find_kicad(mpn)`: 설치 라이브러리에서 이름으로 후보 찾기(정확 일치만 자동, 아니면 후보 목록만 돌려주고 에이전트가 데이터시트로 확인).
- 시험: USB4105 공식 풋프린트 → 패드 16+슬롯 4+NPTH 2, 신호 패드와 뒤 슬롯 y 차 0.575, 원점 대칭.

### Task 2: dims.yaml 형식 확장과 DXF 쓰기 (`mech_dxf.part_dxf`, `check_pcb_part.py`, `shared/contracts/pcb_part.md`)
- pads에 `shape`, `rot`, `drill: {dia}|{w,h}`, 최상위 `silk: [{line|arc|circle}]`, `source: {kind: kicad|vendor|datasheet, file, url, date}`.
- DXF 레이어: `PADS`(실제 모양), `DRILL`, `SILK`(선폭 0.2), `PIN1`(실크 1번 핀 표시), `BODY`, `CENTER`, `OPENING`.
- 검사: `source.kind`가 kicad|vendor면 원본 파일과 패드 일치(0.01mm) 검사, datasheet면 Codex 판독 기록(`fp_diff.json`) 필수 + 불일치 0. 원점 = 랜드 패턴 바깥 사각형 중심(0.005). openings 검사(I2): 필드·쪽·dia>0·DXF 원 일치.
- 하위 호환: 옛 dims(shape 없음)는 rect로 읽되 `source` 없으면 경고 → 새 프로젝트에선 거부.

### Task 3: 부품 STEP (`scripts/fusion/pcb_part_build.py`, `make_part.py`)
- 원본 STEP(KiCad `3dmodels` 또는 제조사)이 있으면 그것을 쓰고, 원점·축을 랜드 패턴 원점에 맞춰 옮긴 STEP을 저장.
- 없으면 dims로 제작하되 openings는 Difference로 뺌(I3).
- PCB 접촉면(z=0)에 랜드 패턴을 Fusion 스케치(`LAND_<mpn>`: 패드·드릴·실크)로 넣는다(사용자 결정).

### Task 4: 그림 확인 단계
- `kicad-cli fp export svg` 또는 DXF→SVG로 부품마다 그림을 만들어 승인 문서(HTML)에 데이터시트 랜드 패턴 그림 조각과 나란히 둔다. mech.interface 승인 카드에 경로를 넣는다.

### Task 5: 배치 규칙 (`rules/soft-rules.md`, `shared/mech/interface.md`, `check_interface.py`)
- 새 규칙 ID: MECH-S17 배치 우선순위(MCU→USB-C→조립 홀→JST→기타 IC, PCB 안테나 모듈이면 keepout 때문에 MCU 먼저), MECH-S18 USB-C 앞면은 케이스 외벽에서 1mm 안쪽 + 상하 흔들림 막는 기구 지지, MECH-S19 PCB 조립 홀 = 볼트+3.4(M2 Ø5.4), MECH-S20 PCB 1.6T 고정, 홀 옆 보강 리브에 PCB 거치, MECH-S21 JST 피치 = 배터리 커넥터 피치, 공간에 따라 수직/수평, MECH-S22 공간 부족 단계(최소 크기 부품 재검색 → PCB 2장 → 요구사항 크기 확대, 마지막은 사용자 승인).
- `check_interface`: 두께 1.6, 홀 지름 규칙, USB 앞면↔케이스 외벽 거리(케이스 외곽 정보 필요: interface.yaml `case.outer`), spec 기능마다 배치된 부품이 있는지(기능 커버리지).

### Task 6: 모든 기능 부품 배치 흐름 (`shared/mech/interface.md`, `.claude/agents/mech.md`, parts 연동)
- mech.interface는 spec `functions[]` 전체에 대해 parts.select를 올리고(노출 부품만이 아님), 승인된 부품 전부를 우선순위대로 배치. PCB 외곽은 배치 결과로 정하고 케이스는 그 바깥.
- 공간 부족이면 MECH-S22 순서로 요청(최소 크기 재검색은 parts.select goal에 `max_pkg_mm`).

### Task 7: 조립도 (`shared/mech/detail.md`)
- 최종 조립체(기구·PCB·볼트·범폰)와 조립 순서 그림(단계별 분해→조립 이미지)을 승인 카드에 넣는다.

### Task 8: 부품 검증 쪽 원칙 반영 (`.claude/agents/parts.md`, `rules/parts-criteria.md`)
- 공식 사이트가 없으면 Digikey·Mouser 검색으로 데이터시트.
- 배터리는 사용자 지정 상품 페이지(`https://smartstore.naver.com/pthaus/products/12075469972`) 제품 기준.
- `05-Datasheet/<부품명>/` 폴더 정리(아래 결정 필요 시 반영).

### Task 9: 문서·정리 (M5, M7)
- HANDOFF·실측 기록·architecture.md 갱신. 공용 라이브러리 `shared/mech/parts/`는 Task 1~3으로 다시 만든 뒤 커밋(지금 것은 틀려서 커밋하지 않음).

### Task 10: interview-test 다시 만들기 (사용자 비용 승인 후)
- 부품 DXF·STEP 재생성(로컬 스크립트, 비용 없음) → mech.interface 재실행(전체 기능 부품, 비용 발생) → mech.detail.
