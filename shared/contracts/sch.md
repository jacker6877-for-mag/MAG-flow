# 회로도(sch) 파일 형식 계약

회로·PCB 에이전트(`sch`)가 회로도 블록을 찍고 결과를 기록하는 파일 형식. 설계: `docs/superpowers/specs/2026-12-14-sch-pcb-agent-design.md` 5·6장.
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

## 2. 블록 장부 — `<K>/agent/blocks.yaml`

보고서의 원천. 찍은 블록과 직접 그린 부분을 모두 한 항목으로 기록한다.

```yaml
blocks:
  - id: pwr_esp32
    sheet: Power.kicad_sch
    block: ldo_rail            # 라이브러리 블록 이름, 새로 그렸으면 null
    at: [50.8, 76.2]
    vars: {NAME: ESP32}
    refs: [U1, B1, C1, C2, C3, C4, C5, R1, TP-P1]
    parts: [{ref: U1, value: TLV75533PDQNR, role: 3.3V LDO, why: "ESP32 피크 전류 여유", source: "SBVS320D p.3, SCH-S02"}]
    place_near: [{part: C1, near: U1.1, why: "입력 캐패시터는 IN 핀에 붙임"}]
    purpose: ESP32 모듈용 3.3V 레일
    basis: [{claim: "CIN·COUT 1uF 이상", source: "TLV75533 SBVS320D p.3"}]
    verify: 02-PCB/_temp/R-20261215-0009/sch_verdict.yaml   # 통과한 sch-verify 판정 파일 (5절)
    deviations: [{rule: SCH-S02, target: VDD_ESP32, reason: ""}]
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
| `verify` | `sch-verify` 판정 파일 경로(`<P>` 기준, 5절). `sch`는 검증 결과를 직접 쓰지 않고 `verdict: pass`인 판정 파일 경로만 적는다. `sch-verify`는 이 값을 믿지 않는다 |
| `parts` | 블록의 부품마다 `[{ref, value, role, why, source}]`. `role` 하는 일, `why` 그 값·품번을 고른 이유, `source` 근거(문서와 쪽, 규칙 ID, 근거 묶음 항목). 설계 사유 보고서(나중 개발)의 원천 |
| `place_near` | PCB에서 붙여 놓을 쌍 `[{part, near, why}]`. `near`는 `<ref>` 또는 `<ref>.<핀 번호>`. PCB 에이전트에 넘기는 배치 의도 |
| `deviations` | 규칙을 어긴 곳 `[{rule, target, reason}]`. L2 규칙 위반은 ID와 사유를 반드시 기록. `target`(ref 또는 넷 이름)은 EMI 규칙(SCH-S01)에서 필수. L1 정격 초과(`rule: RATING`)는 `reason`이 있어도 `sch-verify`가 `fail`로 본다. 사용자가 그 건만 이번 보드에 한해 통과시키면 `waiver: "<날짜> 사용자: <사용자의 말>"`을 더한다(사용자 결정 2026-12-22). `waiver`는 사용자 결정이 있을 때만 쓰고 에이전트가 스스로 쓰지 않는다 |

`sch_check.py`는 `deviations`의 `rule`과 `target`이 모두 맞고 `reason`이 비어 있지 않은 항목만 `info`로 내린다(`EMI-*`·`REPORT`에만). `target`이 넷이면 넷 이름 전체 또는 `/` 뒤 짧은 이름이 같을 때, `EMI-ESD`에서 커넥터 ref면 그 커넥터의 항목 전부.
`EMI-DEC`는 이름이 `GND`로 끝나는 넷을 검사하지 않는다. `EMI-DEC`·`EMI-FILT`도 `--plan` 또는 `--blocks`가 있을 때만 돈다(`EMI-ESD`·`EMI-SER`는 `--plan`, `REPORT`는 `--blocks`).

위치: 프로젝트와 함께 두는 한 벌 — `<K>/agent/sch_plan.yaml`, `<K>/agent/blocks.yaml`, `<K>/agent/passives.yaml`(`<K>` = `02-PCB/04-Project/<프로젝트명>/`). 요청별 임시 폴더(`_temp/<req_id>/`)에는 그림·검사 결과, `parts_needed.yaml`(4절), 시트 요청 입력 `sheet_<id>.yaml`만 둔다.

## 2-1. 계획 파일 `sch_plan.yaml`

시트·연결·커넥터·신호 등급을 정한다. 검사: `python scripts/sch_plan.py check <plan.yaml> [--root-sch <root.kicad_sch>]`, 시트별 입력 파일 목록: `python scripts/sch_plan.py inputs <plan.yaml> <시트 id> --specs <dir> [--ds shared/ds]`.

```yaml
project: interview-test
root: interview-test.kicad_sch
sheets:
  - {id: power, file: Power.kicad_sch, title: Power, purpose: "USB·배터리 입력에서 레일까지", parts: [TLV75533PDQNR, BQ25185DLHR]}
  - {id: mcu, file: MCU.kicad_sch, title: MCU, purpose: "ESP32 모듈과 부트·디버그", parts: [ESP32-S3-WROOM-1U-N8R2]}
links:
  - {from: power, to: mcu, kind: power, nets: [VDD_ESP32]}
  - {from: mcu, to: audio, kind: data, nets: [ESP_I2S_BCLK, ESP_I2S_DOUT]}
connectors:
  - {ref: J1, sheet: power, external: true, label: "USB-C"}
signals:
  - {net: ESP_I2S_BCLK, class: clock}     # clock | fast | slow | analog
```

형식 검사(`check_plan`): `project`·`root`·`sheets` 필수. `sheets[].id`·`file` 유일. `links[].from/to`가 `sheets`에 있고 서로 다름. `kind`는 `power|data`. `nets`가 비어 있지 않음. `connectors[].sheet`가 `sheets`에 있음, `ref` 유일. `signals[].class`는 네 값 중 하나. 시트마다 `links`에 한 번 이상 나옴.

상위 시트 검사(`--root-sch`, SCH-S10): ① 시트마다 상위 시트에 `(sheet …)`가 있고 `Sheetfile`이 `file`과 같음 ② `links`의 넷마다 양쪽 시트 상자에 같은 이름의 시트 핀이 있음 ③ 외부 커넥터(`external: true`)마다 상위 시트의 글자(`text`·`text_box`)에 `ref`가 들어 있음 ④ 상위 시트에 부품 심볼이 없음(`power:`·`hw_power:` 심볼 제외).

## 3. 범용 소자 — `<K>/agent/passives.yaml`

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

## 5. `sch_verdict.yaml` — 회로 검증 판정 (`sch-verify`가 쓰고 `sch_verdict.py`가 검사)

`sch-verify`는 KiCad 파일을 읽기만 하고 이 파일을 쓴다. 판정 값은 데이터시트 PDF의 그 쪽에서 직접 읽는다. `specs/<mpn>.yaml`은 데이터시트를 찾는 데만 쓰고 판정 근거로 쓰지 않는다. 데이터시트가 없으면 `pass`가 아니라 `unknown`이다.

```yaml
req_id: R-20261215-0009
root: 02-PCB/04-Project/interview-test/interview-test.kicad_sch   # 프로젝트 폴더 기준
scope: all            # all | nets (재검증). nets이면 아래 nets에 바뀐 넷 이름
nets: []
hashes:
  before: {interview-test.kicad_sch: "<sha256>", Power.kicad_sch: "<sha256>"}
  after:  {interview-test.kicad_sch: "<sha256>", Power.kicad_sch: "<sha256>"}
items:
  - id: V001
    block: charger_bq25185
    kind: calc          # typical | rating | calc | spice | pin | erc | rule | footprint
    target: "R11 (ISET) 충전 전류"
    expected: "ICHG = KISET/RISET, KISET 300 (285~315)"
    actual: "910R → 330mA (313~346mA)"
    result: pass        # pass | fail | unknown
    basis:
      - {doc: SLUSF65B, page: 12, file: 02-PCB/05-Datasheet/BQ25185DLHR/Charger_TexasInstruments_BQ25185DLHR.pdf}
    files: []           # spice: deck·결과 파일(+ basis에 기대값의 데이터시트 쪽), erc/rule: sch_check.json
    note: ""
    need: ""            # unknown일 때 필요한 자료
  - id: V040            # 풋프린트: 부품(품번 + 풋프린트)마다 하나. block 없음
    kind: footprint
    target: "D1, D2 TPD4E05U06DQAR — hw:Texas_DQA0010A_USON-10_2.5x1.0mm_P0.5mm"
    expected: "DQA0010A p29: 패드 10개, 피치 0.5, 0.565×0.2 @ x ±0.3825"
    actual: "풋프린트 0.565×0.2 @ ±0.3825; cmp same 10, larger 0, smaller 0, moved 0"
    result: pass
    basis:
      - {doc: SLVSB16, page: 29, file: 02-PCB/05-Datasheet/TPD4E05U06DQAR/ESD_TexasInstruments_TPD4E05U06DQAR.pdf}
    files: [02-PCB/_temp/R-20261215-0009/fp/footprints.json, 02-PCB/_temp/R-20261215-0009/fp/TPD4E05U06DQAR.cmp.json]
    fp: {mpn: TPD4E05U06DQAR, footprint: "hw:Texas_DQA0010A_USON-10_2.5x1.0mm_P0.5mm", sha256: "<풋프린트 파일 sha256>"}
  - id: V041            # 2패드 수동 소자 전체를 한 항목으로 (fp 없음): passives.yaml 크기 코드 = 풋프린트 이름
    kind: footprint
    target: "2패드 수동 소자 21종"
    expected: "passives.yaml size = 풋프린트 이름의 크기 코드"
    actual: "21종 일치"
    result: pass
    files: [02-PCB/_temp/R-20261215-0009/fp/footprints.json]
summary: {pass: 1, fail: 0, unknown: 0}
verdict: pass           # fail·unknown이 하나라도 있으면 fail
notes: []               # 선택. 문자열 목록(예: "TPS26621: 공식 SPICE 모델이 암호화되어 사용 불가, <주소>"). 검사하지 않음
```

| 키 | 설명 |
|---|---|
| `hashes.before/after` | 검증 전후 `*.kicad_sch`·`*.kicad_pcb`·`*.kicad_pro`·`sym-lib-table`의 `{프로젝트 폴더 기준 상대 경로: sha256}`. `python scripts/sch_verdict.py hash <KiCad 프로젝트 폴더>`가 낸다 |
| `items[].block` | 이 항목의 블록. `blocks.yaml`(2절)의 `id` |
| `items[].kind` | `typical` 전형 회로, `rating` 절대 최대 정격, `calc` 계산, `spice` 시뮬레이션, `pin` 핀 기능, `erc` ERC, `rule` 규칙, `footprint` 풋프린트 랜드 패턴(5.1절) |
| `items[].basis` | `doc` 문서 번호, `page` PDF 쪽 번호(1부터, PDF 뷰어가 보여 주는 쪽 번호. 인쇄된 쪽 번호가 아님. 정수 또는 `"7, 12"`·`"12-13"`), `file` 데이터시트 PDF (`base` 기준 상대 경로, `02-PCB/05-Datasheet/` 아래의 `.pdf`) |
| `items[].files` | `spice`: deck·결과 파일. `erc`·`rule`: `sch_check.json`. `footprint`: `footprints.json`과 대조 파일. `base` 기준 상대 경로 |
| `items[].net` | `pin` 항목의 넷 이름(`pin_candidates.yaml`의 `net` 그대로). 핀 항목은 넷마다 하나 |
| `items[].cond` | 필수 검사 조건 항목의 조건 id(5.2절). 조건의 단위(레일·부품·넷)마다 항목 하나 |
| `conds_na` | 선택(최상위). 이 보드에 해당하는 단위가 없는 조건 `[{id, why}]` |
| `items[].fp` | `footprint` 부품 항목의 `{mpn, footprint, sha256}`(`footprints.json` 묶음의 값). 수동 소자 묶음 항목에는 없다 |
| `items[].need` | `result: unknown`일 때 필요한 자료 |
| `notes` | 선택 항목. 판정에 영향 없는 메모 목록. 최상위·항목의 알 수 없는 추가 키는 모두 무시한다 |

실행: `python scripts/sch_verdict.py check <sch_verdict.yaml> --base <projects/<p>> [--project-dir <KiCad 프로젝트 폴더>] [--sent <hashes_sent.json>] [--scope all|nets] [--blocks <blocks.yaml>] [--fp <footprints.json>] [--pins <pin_candidates.yaml>] [--rules <sch_check.json>] [--conds <sch_verify_conditions.yaml>]` — 문제를 한 줄씩 출력. 종료 0 = 정상, 1 = 문제 있음, 2 = 파일(판정·`--sent`·`--blocks`·`--fp`)을 못 읽거나 YAML 오류.
`--sent`는 요청 쪽이 검증 요청 전에 `python scripts/sch_verdict.py hash <KiCad 프로젝트 폴더> -o <hashes_sent.json>`으로 남긴 해시다(설계 9장).

`check`가 문제로 잡는 것 (17가지):

1. 최상위 필수 키(`req_id, root, scope, hashes, items, summary, verdict`) 누락, `items`가 비었음.
2. `result`·`kind`·`scope`·`verdict`가 위 값이 아님, `id` 중복.
3. `kind`가 `typical|rating|calc|pin|spice`이고 `result`가 `pass` 또는 `fail`인데 `basis`가 비었음, `doc`이 비었음, `page`가 1 이상 정수나 숫자·쉼표·공백·`-`로 된 문자열(숫자 하나 이상, 0 없음)이 아님, `file`이 `base/02-PCB/05-Datasheet/` 아래의 실제 `.pdf`가 아님(절대 경로·`..`로 밖을 가리키면 안 됨).
4. `kind: spice|erc|rule|footprint`인데 `files`가 비었거나 `base` 아래에 없는 파일.
5. `result: unknown`인데 `need`가 비었음.
6. `expected` 또는 `actual`이 비었음 (`unknown` 제외, 숫자는 값으로 인정).
7. `summary` 개수가 `items`와 다름. `verdict: pass`인데 `fail`·`unknown`이 있음. `fail`·`unknown`이 없는데 `verdict: fail`.
8. `hashes.before`·`after`가 비었거나 값이 sha256(64자리 16진수)이 아님, 또는 둘이 다름("검증 중 파일이 바뀜"). `--project-dir`를 주면 지금 디스크의 해시와 `after`도 비교.
9. `scope: nets`인데 `nets`가 비었음.
10. `verdict: pass`인데 `kind: typical|rating|calc`이고 `result: pass`인 항목이 하나도 없음.
11. `--blocks`를 주면: 그 파일의 블록 `id`마다 `block`이 같은 `typical|rating|calc` 항목(결과 무관)이 없음. `--scope`를 주면: 판정 파일의 `scope`가 다름.
12. `--sent`를 주면: `hashes.before`가 보낸 해시와 다름("보낸 해시와 hashes.before가 다름: <파일>").
13. `kind: footprint`에 `fp`가 있는데 `mpn`·`footprint`가 비었음, `sha256`이 64자리 16진수가 아님, `sha256` 없이 `pass`. `sha256`이 있는 항목이 `pass`·`fail`이면 3과 같은 `basis`(랜드 패턴 쪽) 검사.
14. `--fp`를 주면: `cls: datasheet|missing` 묶음마다 `fp.mpn`·`fp.footprint`가 같은 항목이 없음, `missing` 묶음의 항목이 `fail`이 아님, `datasheet` 묶음의 항목 `fp.sha256`이 지금 풋프린트 파일과 다름(바뀐 풋프린트에 옛 판정). `passive` 묶음이 있는데 `fp` 없는 `footprint` 항목이 없음, `size_ok: false`가 있는데 그 항목이 `fail`이 아님.
15. `--pins`를 주면: `kind: pin` 항목의 `net`이 그 파일의 넷이 아님, 한 넷에 핀 항목이 둘 이상, `scope: all`인데 핀 항목이 없는 넷(`scope: nets`는 바뀐 넷만 보므로 빠진 넷은 문제가 아님).
16. `--rules`를 주면: `kind: erc` 항목 수가 `sch_check.json`의 `rule: ERC` 줄 수와, `kind: rule` 항목 수가 나머지 줄 수와 다름(줄마다 항목 하나. 줄이 0개인 쪽은 `pass` 항목 하나).
17. `--conds`를 주면: 항목의 `cond`나 `conds_na`의 `id`가 목록에 없는 id, `conds_na`의 `why`가 비었음, 한 조건이 항목과 `conds_na` 양쪽에 있음, `scope: all`인데 항목도 `conds_na`도 없는 조건.

형식이 어긋난 입력(`items`가 목록이 아님 등)은 예외 없이 문제 문장으로 보고한다.

### 5.1 풋프린트 랜드 패턴 대조 (`kind: footprint`, L1 — 사용자 결정 2026-12-22)

부품의 풋프린트는 회로도에서 확정돼 넷리스트로 넘어간다. 고른 쪽(`parts`가 이름을 고르고 `sch`가 넣음)과 다른 쪽인 `sch-verify`가, 넷리스트를 내보내기 전에 풋프린트 파일의 패드를 데이터시트의 권장 랜드 패턴 도면과 대조한다.

도구 `python scripts/sch_verdict.py fp …` (구현 `scripts/sch_fp.py`):

| 명령 | 하는 일 |
|---|---|
| `fp list <netlist.xml> --base <P> --project-dir <K> [--passives <passives.yaml>] -o <T>/fp/footprints.json` | (품번, 풋프린트) 묶음마다 `refs`, 풋프린트 파일(`<K>/fp-lib-table` → KiCad 설치 라이브러리)·`sha256`·패드 수, `cls`, 데이터시트 `pdfs`, 이전 판정 `reuse` |
| `fp req <footprints.json> <품번> --base <P> --datasheet <P 기준 PDF> --pages <쪽[,쪽]>` | 풋프린트의 패드를 `<품번>.dims.yaml`로(대조 기준이자 `codex.footprint` 입력. 파일 이름에 못 쓰는 글자는 `-`) |
| `fp cmp <dims.yaml> <pads.yaml> [-o <out.json>]` | 풋프린트 ↔ 데이터시트에서 읽은 패드(`pads: [{name, x, y, w, h}]`, mm, Y 위 +) 대조. 종료 0 = `pass`·`manual`, 1 = `fail`, 2 = 입력 오류 |

- `cls`: `datasheet` = 데이터시트와 대조(패드 2개 이상이고 `passives.yaml`에 없는 부품 — IC·커넥터·트랜지스터·다이오드), `passive` = `passives.yaml`의 값이고 패드 2개 이하(`size_ok` = 풋프린트 이름에 `_<size>_`), `missing` = 풋프린트 파일 없음, `skip` = 풋프린트 빈칸(`sch_check.py`의 FP 규칙이 잡음)·`TBD-`·패드 1개 이하(시험점).
- `cmp` 기준: 풋프린트 패드가 데이터시트보다 0.01 mm 넘게 작거나(`smaller`), 중심이 0.05 mm 넘게 다르거나(`moved` — 권장 패드를 다 덮어도 fail), 패드 이름이 한쪽에만 있으면 `fail`. 더 크기만 하면(`larger`) `pass`. 양쪽을 패드 중심들의 바깥 사각형 가운데로 옮기고, 데이터시트 쪽을 0·90·180·270° 돌려 가장 맞는 방향(`rot`)에서 이름별 가장 가까운 패드끼리 견준다(도면 방향이 달라도 됨, 핀 1이 다르면 `moved`). 같은 이름의 개수가 다른 패드(방열 패드 분할 등)와 custom 모양 패드(중심 맞춤에서도 뺀다)는 `manual` — 그림으로 직접 판정한다.
- 재사용: `<P>/02-PCB/_temp/*/sch_verdict.yaml`(지금 요청 제외, 새 파일 먼저)의 `footprint` 항목 가운데 `fp`의 품번·풋프린트·`sha256`이 같고 `pass`·`fail`인 것이 `reuse: {req_id, item}`로 붙는다. 풋프린트 파일이 바뀌면 `sha256`이 달라져 다시 읽는다.
- 데이터시트나 권장 랜드 패턴 도면이 없으면 `unknown` + `need`.
- Codex 독립 판독: 새로 읽은 부품마다 `codex.footprint` 하위 요청(입력 `dims` = `<T>/fp/<품번>.dims.yaml`). Codex가 낸 `<품번>.codex_fp.yaml`을 `fp cmp`로 같은 기준에서 다시 대조한다(절차는 `.claude/agents/sch-verify.md` "Codex 대조 요청과 재개").

### 5.2 필수 검사 조건 (추가 2026-12-22)

같은 회로도에서 실행마다 검사하는 동작 조건이 달라지지 않게, `sch-verify`가 반드시 보는 조건을 `shared/contracts/sch_verify_conditions.yaml`에 둔다(`conditions: [{id, name, per, kind, check}]`). 블록마다의 `typical`·`rating`·`calc` 항목과 별개다.

- 조건마다 `per`의 단위(레일·부품·넷) 하나에 항목 하나: `cond: <id>`, `kind`는 조건의 `kind`. 근거(`basis`) 규칙은 다른 항목과 같다.
- 이 보드에 단위가 없는 조건은 최상위 `conds_na: [{id, why}]`.
- 자료가 없으면 `result: unknown` + `need`(조건을 빼지 않는다).
- `check --conds`는 조건마다 항목 또는 `conds_na`가 있는지만 본다. 단위를 빠짐없이 골랐는지는 검사하지 못한다(에이전트가 `notes`에 조건별 단위 수와 ref를 적는다).
- 조건을 더하거나 고칠 때 id를 다시 쓰지 않는다.
