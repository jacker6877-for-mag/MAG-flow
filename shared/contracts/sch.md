# 회로도(sch-pcb) 파일 형식 계약

회로·PCB 에이전트(`sch-pcb`)가 회로도 블록을 찍고 결과를 기록하는 파일 형식. 설계: `docs/superpowers/specs/2026-12-14-sch-pcb-agent-design.md` 5·6장.
규칙 ID는 `rules/soft-rules.md`의 `SCH-S09`~`SCH-S16`, `PCB-S10`. 아래 예시의 값은 형식 예시일 뿐 검증된 값이 아니다.
좌표는 mm, 격자 1.27(50mil)의 배수만 허용한다.

## 1. 블록 정의 — `shared/kicad/blocks/<name>/block.yaml`

블록 본체는 같은 폴더의 작은 `.kicad_sch` 파일이다. `sch_block.py`가 원문 글자를 잘라 대상 시트에 붙인다.

```yaml
name: ldo_rail
purpose: 비드 + LDO + 출력 캐패시터 4개로 부하별 레일 하나를 만든다
vars: {NAME: 부하 이름 (넷 VDD_<NAME>, PWR_CTRL_<NAME>)}
size: [101.6, 45.72]        # 블록이 차지하는 폭·높이 mm (1.27 배수). 원점은 왼쪽 위
status: 신규                 # 신규 | 시뮬레이션됨 | 제작됨 | 결함
source: projects/interview-test/02-PCB/_temp/SPIKE-sch-ldo (2026-12-14)
parts: 9
```

| 키 | 설명 |
|---|---|
| `name` | 블록 이름 (폴더 이름과 같음) |
| `purpose` | 블록이 하는 일 한 줄 |
| `vars` | 찍을 때 채워야 하는 변수 `{이름: 설명}`. 본문의 `{NAME}` 자리에 들어감. 하나라도 빠지면 쓰지 않고 빠진 이름을 알려 준다 |
| `size` | `[폭, 높이]` mm, 1.27 배수. 원점은 왼쪽 위 |
| `status` | `신규` \| `시뮬레이션됨` \| `제작됨` \| `결함` |
| `source` | 블록을 만든 근거(작업 폴더와 날짜) |
| `parts` | 블록 안 부품 수 |

## 2. 블록 장부 — `<P>/02-PCB/_temp/<req_id>/blocks.yaml`

보고서의 원천. 찍은 블록과 직접 그린 부분을 모두 한 항목으로 기록한다.

```yaml
blocks:
  - id: pwr_esp32
    sheet: Power.kicad_sch
    block: ldo_rail            # 라이브러리 블록 이름, 새로 그렸으면 null
    at: [50.8, 76.2]
    vars: {NAME: ESP32}
    refs: [U1, B1, C1, C2, C3, C4, C5, R1, TP-P1]
    purpose: ESP32 모듈용 3.3V 레일
    basis: [{claim: "CIN·COUT 1uF 이상", source: "TLV75533 SBVS320D p.3"}]
    verify:
      - {method: spice | typical | calc | none, result: pass | fail | 모델 없음, files: [], note: ""}
    deviations: [{rule: SCH-S02, reason: ""}]
```

| 키 | 설명 |
|---|---|
| `id` | 블록 항목 ID (장부 안에서 유일) |
| `sheet` | 찍은 시트 파일 이름 |
| `block` | 라이브러리 블록 이름. 새로 그렸으면 `null` |
| `at` | 블록 원점(왼쪽 위) `[x, y]` mm, 1.27 배수 |
| `vars` | 찍을 때 채운 변수 값 |
| `refs` | 이 블록의 부품 번호 목록 (접두어 `R C L D Q U J B MIC TP-<글자>`, SCH-S13) |
| `purpose` | 블록의 용도 |
| `basis` | 설계 근거 `[{claim, source}]`. 수치에는 데이터시트와 페이지(CLAUDE.md 작업 원칙) |
| `verify` | 검증 결과 목록. `method`는 `spice`(ngspice 실행) \| `typical`(데이터시트 전형 회로와 대조) \| `calc`(계산) \| `none`. `result`는 `pass` \| `fail` \| `모델 없음`. `files`는 산출물, `note`는 메모 |
| `deviations` | 규칙을 어긴 곳 `[{rule, reason}]`. L2 규칙 위반은 ID와 사유를 반드시 기록 |

## 3. 범용 소자 — `<P>/02-PCB/_temp/<req_id>/passives.yaml`

에이전트가 자동 선택한 범용 소자(SCH-S09: 같은 값은 한 크기·한 품번).

```yaml
- {value: 100nF, size: "0603", mpn: "", lcsc: "", rating: "16V X7R", source_url: "", checked: 2026-12-14, used: 12}
```

| 키 | 설명 |
|---|---|
| `value` | 값 표기 (`100nF`, `10K`, `33R`, `0R`; 미실장은 `N.C(원래 값)`) |
| `size` | 패키지 크기 (기본 `"0603"`, SCH-S03). 반드시 따옴표로 감싼다(`0603`은 정수 387로 읽혀 `sch_check.py`가 거부) |
| `mpn`, `lcsc` | 품번, JLCPCB 부품 번호 |
| `rating` | 정격 (예: `16V X7R`). 전압(`숫자V`)이 있어야 레일 캐패시터 정격 검사를 통과한다 |
| `source_url`, `checked` | 조회 출처와 조회일 |
| `used` | 보드에서 쓰인 개수. 1이면 사유 기록(SCH-S09) |

## 4. 승인 필요 부품 조건 — `<P>/02-PCB/_temp/<req_id>/parts_needed.yaml`

범용 소자가 아니라 부품 검증 에이전트(`parts`)의 승인이 필요한 부품의 조건. 회로도에는 자리표시자를 넣고 승인 뒤 바꾼다.

```yaml
- {class: load_switch, placeholder: "TBD-load_switch", refs: [U4], conditions: {vin: "5V", iout: "1A"}, reason: ""}
```

| 키 | 설명 |
|---|---|
| `class` | 부품 분류 (분류별로 한 항목, 비교표는 분류별 문서) |
| `placeholder` | 회로도에 넣은 자리표시자 값 `TBD-<class>` |
| `refs` | 자리표시자를 쓴 부품 번호 |
| `conditions` | 사용 조건 (예: `vin`, `iout`) |
| `reason` | 이 부품이 필요한 이유 |
