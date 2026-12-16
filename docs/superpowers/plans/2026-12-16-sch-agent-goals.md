# 회로 에이전트 목표 반영 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 회로 에이전트(`sch`)가 상위 시트(전원·데이터 흐름·외부 커넥터)와 시트별 하위 회로를 그리고, EMI 대책·심볼 핀·글자 겹침·부품별 사유를 도구로 점검받게 한다.

**Architecture:** 계획 파일 `sch_plan.yaml` 하나가 시트·연결·커넥터·신호 등급을 정하고, 작은 검사 스크립트들이 그 파일과 넷리스트·PDF를 읽어 판정한다. 게시판에는 시트별 주제 `sch.sheet`와 파이프라인 단계 `parts_ref`를 더한다. 에이전트 정의는 그 도구를 쓰도록 고친다.

**Tech Stack:** Python 3 표준 라이브러리, PyYAML, pymupdf(이미 `ds_figure.py`가 씀), `unittest`, KiCad 10 `kicad-cli`.

**Spec:** `docs/superpowers/specs/2026-12-16-sch-agent-design-items.md` (1절 표, 2절 보고서, 3절 사용자 결정). 기준 문구: `docs/HANDOFF.md`의 "목표 재정리 (사용자 2026-12-16)".

## Global Constraints

- 브랜치 `sch-pcb-core`에만 커밋. push·병합 금지. `.claude/agents/parts.md`·`mech.md`는 고치지 않는다.
- 파일을 지우지 않는다(버릴 것은 `_trash/`). PDF·그림·넷리스트·제조사 모델은 커밋하지 않는다.
- 코드·문서·커밋 메시지에 AI 모델 이름을 넣지 않는다(커밋 꼬리줄 `Co-Authored-By`만 예외). 문서와 메시지는 한국어.
- 주 체크아웃의 `projects/`와 사용자 KiCad 프로젝트는 읽기만. 시험용 파일은 시험 코드의 임시 폴더에 만든다.
- 검사 도구의 종료 코드: 0 = 문제 없음, 1 = 문제 있음, 2 = 사용법·파일 없음. 출력은 한국어 한 줄씩, `--json`은 만들지 않는다(`-o <json>`만).
- 기존 명령줄과 기존 시험을 깨지 않는다: `python -m unittest scripts.test_sch_check scripts.test_sch_block scripts.test_sch_symbol_check scripts.test_sch_verdict scripts.test_ds_ref scripts.test_bus` 가 끝까지 OK.
- 토큰 최소(사용자 조건): 에이전트 정의에 넣는 문장은 필요한 것만, 회로 에이전트가 PDF를 읽게 만드는 절차를 추가하지 않는다.
- 검증 쪽(`sch-verify.md`, `sch_verdict.py`, `ds_ref.py`의 판정 형식)은 이 계획에서 고치지 않는다. 예외는 작업 3의 `pinmap` 키 하나.

## Review Focus

1. 계획 파일 없이 `sch_check.py`를 돌리는 기존 호출이 그대로 동작해야 한다(새 검사는 `--plan`·`--blocks`가 있을 때만).
2. EMI 검사가 "대책 없음"을 통과로 내면 안 된다: 외부 커넥터의 신호 넷에 보호 소자가 없으면 문제, 사유(`deviations`)가 빈 글자면 여전히 문제.
3. 미실장(`N.C(...)`) 부품은 대책으로 세지 않는다.
4. 글자 겹침 검사는 쪽 테두리 눈금 글자(`1`~`6`, `A`~`D`)와 표제란 때문에 거짓 겹침을 내면 안 되고, 같은 글자가 같은 자리에 두 번 찍힌 것(굵게 표현)도 겹침으로 세면 안 된다.
5. 심볼 핀 대조에서 심볼에 핀이 더 있거나 덜 있으면 문제(이름만 맞는 것으로 통과 금지).

---

### Task 1: 글자 겹침 검사 `scripts/sch_text_overlap.py`

**Files:**
- Create: `scripts/sch_text_overlap.py`, `scripts/test_sch_text_overlap.py`

**Interfaces:**
- Produces: `overlaps(words: list[tuple[float,float,float,float,str]], min_area: float = 1.0) -> list[dict]` — 입력은 `(x0, y0, x1, y1, text)`, 결과 항목 `{a: str, b: str, box: [x0,y0,x1,y1]}`(겹친 영역). `page_words(pdf: Path, page: int) -> list[tuple]` — pymupdf `get_text("words")`에서 테두리·표제란을 뺀 것. CLI `python scripts/sch_text_overlap.py <pdf> [--page N] [-o out.json]`.

- [ ] **Step 1: 실패하는 시험** — `overlaps`에 대해: 떨어진 두 글자 → `[]`; 가로로 절반 겹친 두 글자 → 1건(`a`,`b`가 두 글자); 같은 글자·같은 상자 두 번 → `[]`; 겹친 넓이가 `min_area`보다 작음 → `[]`. `page_words`에 대해: 시험 코드가 pymupdf로 A4 가로 PDF를 만들어(`page.insert_text`) 가장자리 15pt 안의 글자와 오른쪽 아래 표제란 영역(쪽 폭의 오른쪽 35%·아래 12%)의 글자가 빠지는지.
- [ ] **Step 2:** `python -m unittest scripts.test_sch_text_overlap` → FAIL(모듈 없음).
- [ ] **Step 3: 구현.** 겹침 = 두 상자의 교집합 넓이 ≥ `min_area`(pt²). 한쪽 상자를 세로로 15% 줄여 비교한다(줄 간격이 붙은 정상 배치를 겹침으로 세지 않게). CLI는 쪽마다 `p<N>: "<a>" 와 "<b>" 겹침 (x,y)`를 찍고 마지막 줄 `겹친 글자 <n>쌍`.
- [ ] **Step 4:** 시험 PASS. 그리고 실제 PDF로 한 번: `python scripts/sch_text_overlap.py "C:/Users/Jacker_Desk/Desktop/Project/00. Claude Agents/projects/interview-test/02-PCB/_temp/R-20261215-0004/view.pdf"` — 나온 쌍 가운데 5개를 `python scripts/ds_figure.py crop`으로 그림을 만들어(scratchpad에) 실제 겹침인지 눈으로 확인하고, 거짓이면 기준을 고친다. 결과(쌍 수, 확인한 5개의 참·거짓)를 보고에 적는다.
- [ ] **Step 5: Commit** `git commit -m "sch_text_overlap: 회로도 PDF 글자 겹침 검사" -- scripts/sch_text_overlap.py scripts/test_sch_text_overlap.py`

### Task 2: 계획 파일과 상위 시트 검사 `scripts/sch_plan.py`

**Files:**
- Create: `scripts/sch_plan.py`, `scripts/test_sch_plan.py`
- Modify: `shared/contracts/sch.md`(새 절 "계획 파일 `sch_plan.yaml`", 2절 블록 장부에 `parts`·`place_near`·`deviations[].target`, 장부 위치), `rules/soft-rules.md`(SCH-S10, SCH-S01)

**Interfaces:**
- Produces: `load_plan(path) -> dict`, `check_plan(plan: dict) -> list[str]`(형식 문제), `check_root(plan: dict, root_text: str) -> list[str]`(상위 시트 문제), `sheet_inputs(plan, sheet_id, specs_dir, ds_dir) -> list[str]`. CLI `python scripts/sch_plan.py check <plan.yaml> [--root-sch <root.kicad_sch>]`, `python scripts/sch_plan.py inputs <plan.yaml> <sheet id> --specs <dir> [--ds shared/ds]`.
- Consumes: `scripts/sch_block.py`의 `items(text)`·`_item(text, tag)`(S식 한 단계 읽기).

계획 파일 형식(계약에 그대로 적는다. 값은 형식 예시):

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

- `check_plan`: `project`·`root`·`sheets` 필수; `sheets[].id`·`file` 유일; `links[].from/to`가 `sheets`에 있고 서로 다름; `kind`는 `power|data`; `nets` 비어 있지 않음; `connectors[].sheet`가 `sheets`에 있음, `ref` 유일; `signals[].class`는 네 값 중 하나; 시트마다 `links`에 한 번 이상 나옴.
- `check_root`(SCH-S10 개정): ① 시트마다 상위 시트에 `(sheet …)`가 있고 `Sheetfile` 속성이 `file`과 같음 ② `links`의 넷마다 양쪽 시트 상자에 같은 이름의 시트 핀이 있음 ③ 외부 커넥터(`external: true`)마다 상위 시트의 글자(`(text …)` 또는 `(text_box …)`)에 `ref`가 들어 있음 ④ 상위 시트에 부품 심볼이 없음(`lib_id`가 `power:`·`hw_power:`로 시작하는 것은 제외).
- `sheet_inputs`: 그 시트의 `parts`마다 `<specs_dir>/<mpn>.yaml`과 `<ds_dir>/<mpn>/ref.yaml` 가운데 있는 파일의 경로. 없는 것은 `없음: <경로>` 줄로.

규칙 문구:
- SCH-S10: "시트: A4. 최상위 시트는 하위 시트 상자, 시트 사이의 전원 흐름과 데이터 라인 흐름(시트 핀과 연결선), 외부 커넥터 표시(도형과 이름표)만 둔다. 부품은 기능별 하위 시트에. 전원은 왼쪽 위에서 오른쪽으로, 데이터는 왼쪽→오른쪽. (기존 문장의 나머지 — 신호 왼쪽→오른쪽, 전원 위·GND 아래 등 — 는 그대로 둔다)"
- SCH-S01에 점검 목록을 붙인다: `EMI-ESD` 외부 커넥터의 신호·전원 넷마다 보호 소자, `EMI-DEC` 레일마다 캐패시터 수 ≥ 그 레일에 붙은 IC 전원 핀 수, `EMI-FILT` 부하별 레일(`VDD_*`)마다 직렬 비드 또는 인덕터, `EMI-SER` 등급이 `clock`·`fast`인 신호에 직렬 저항. 빠뜨리면 `deviations`에 규칙 ID·대상·사유.

블록 장부(계약 2절)에 더할 것:
- 위치: 프로젝트와 함께 두는 한 벌 — `<K>/agent/sch_plan.yaml`, `<K>/agent/blocks.yaml`, `<K>/agent/passives.yaml`(`<K>` = `02-PCB/04-Project/<프로젝트명>/`). 요청별 임시 폴더에는 그림·검사 결과만.
- `parts: [{ref, value, role, why, source}]` — 블록의 부품마다. `role` 하는 일, `why` 그 값·품번을 고른 이유, `source` 근거(문서와 쪽, 규칙 ID, 근거 묶음 항목). 설계 사유 보고서(나중 개발)의 원천.
- `place_near: [{part, near, why}]` — PCB에서 붙여 놓을 쌍(`near`는 `<ref>` 또는 `<ref>.<핀 번호>`). PCB 에이전트에 넘기는 배치 의도.
- `deviations: [{rule, target, reason}]` — `target`(ref 또는 넷 이름)은 EMI 규칙에서 필수.

- [ ] **Step 1: 실패하는 시험** — `check_plan`: 위 예시(시트 `audio` 추가해 완성한 것) → `[]`; `links.to`가 없는 시트 → 문제 1건; `kind: analog` → 문제; 어떤 link에도 안 나오는 시트 → 문제. `check_root`: 시험 코드가 글자로 만든 작은 상위 시트(시트 상자 2개, 시트 핀, `(text "J1 USB-C" …)`)로 → `[]`; 시트 핀 하나 뺌 → 그 넷 이름이 든 문제; 커넥터 글자 뺌 → `J1`이 든 문제; `(symbol (lib_id "Device:R") …)` 추가 → 문제, `power:GND` 심볼은 문제 아님. `sheet_inputs`: 임시 폴더에 specs 하나만 두고 → 있는 경로 1줄과 `없음:` 줄들.
- [ ] **Step 2:** `python -m unittest scripts.test_sch_plan` → FAIL.
- [ ] **Step 3: 구현** (`sch_block.items`로 최상위 항목을 돌며 `sheet`·`symbol`·`text`를 본다).
- [ ] **Step 4:** PASS + `python -m unittest scripts.test_sch_block` OK.
- [ ] **Step 5:** 계약·규칙 문서 수정(위 문구).
- [ ] **Step 6: Commit** `git commit -m "sch_plan: 계획 파일과 상위 시트 검사, SCH-S10·S01 개정, 블록 장부에 부품별 사유·배치 쌍" -- scripts/sch_plan.py scripts/test_sch_plan.py shared/contracts/sch.md rules/soft-rules.md`

### Task 3: EMI·사유 검사(`sch_check.py`)와 심볼 핀 대조(`sch_pin_check.py`)

**Files:**
- Modify: `scripts/sch_check.py`, `scripts/test_sch_check.py`, `scripts/ds_ref.py`(`pinmap` 키만), `scripts/test_ds_ref.py`, `shared/ds/README.md`(`pinmap` 설명), `shared/ds/TLV75533PDQNR/ref.yaml`(`pinmap` 채움)
- Create: `scripts/sch_pin_check.py`, `scripts/test_sch_pin_check.py`

**Interfaces:**
- Consumes: Task 2의 `sch_plan.load_plan`.
- Produces: `sch_check.evaluate(net, erc, approved, passives=None, rails=None, plan=None, blocks=None, classes=None)` — 새 인자가 `None`이면 지금과 같은 결과. CLI에 `--plan <sch_plan.yaml>`, `--blocks <blocks.yaml>` 추가. `load_netlist`의 반환에 `pintypes: {(ref, pin): str}` 추가(기존 키는 그대로). `load_classes(specs_dir) -> {mpn: part_class}`.
- Produces: `sch_pin_check.compare(symbol_pins: list[tuple[str,str]], pinmap: list[dict]) -> list[str]`, CLI `python scripts/sch_pin_check.py --symlib <lib.kicad_sym> --symbol <이름> --ref <ref.yaml>`.

`sch_check` 새 항목(모두 `L2`, 사유가 있으면 `info`):
- `EMI-ESD` (`plan` 필요): 외부 커넥터마다, 그 커넥터 핀이 닿는 넷(이름이 `GND`로 끝나는 넷 제외)에 보호 소자가 없으면 문제. 보호 소자 = 값이 승인 부품이고 그 `part_class`에 `ESD` 또는 `TVS`가 들어 있는 부품, 또는 `passives.yaml`에서 `class`가 `esd|tvs`인 품번.
- `EMI-DEC`: 넷마다 `pintypes`가 `power_in`인 `U*` 핀 수 n(1 이상)에 대해, 그 넷의 캐패시터(미실장 제외) 수 < n이면 문제.
- `EMI-FILT`: 이름이 `VDD_`로 시작하는 넷에 `B*` 또는 `L*` 부품의 핀이 하나도 없으면 문제.
- `EMI-SER` (`plan` 필요): `signals`에서 `class`가 `clock`·`fast`인 넷에 저항(미실장 제외)의 핀이 없으면 문제. 넷이 넷리스트에 없으면 `L2` "계획의 넷이 회로도에 없음".
- `REPORT` (`blocks` 필요): 넷리스트의 부품(`#` 제외)마다 어떤 블록의 `parts[].ref`에 있고 `role`·`why`가 비어 있지 않아야 한다. `place_near`의 `part`와 `near`(점 앞부분)가 넷리스트에 있는 ref여야 한다.
- 사유: `blocks`의 `deviations`에 `{rule: <위 ID>, target: <ref 또는 넷>, reason: <비어 있지 않음>}`이 있으면 그 항목은 `info`로 내리고 메시지 끝에 `(사유: …)`.

`pinmap`(근거 묶음 `ref.yaml`의 선택 키): `pinmap: [{num: "1", name: OUT, page: 3}]`. `ds_ref lint`: 항목마다 `num`(글자)·`name`·`page` 필수, `num` 중복 금지, `page`는 문서 쪽 범위 안(이미 있는 쪽 검사 재사용). `sch_pin_check.compare`: 심볼의 핀 번호 집합과 `pinmap`의 `num` 집합이 같아야 하고(다르면 `심볼에만 있음: …`/`데이터시트에만 있음: …`), 번호마다 이름이 같아야 한다(대문자로, 영숫자만 남겨 비교. `pinmap` 이름에 `/`가 있으면 조각 가운데 하나와 같으면 일치).

- [ ] **Step 1: 실패하는 시험 (`test_sch_check`)** — 기존 시험의 넷 만들기 방식을 따라: 외부 커넥터 `J1`의 넷 `USB_DP`에 보호 소자 없음 → `EMI-ESD` L2, `part_class: ESD` 부품을 그 넷에 추가 → 없음, 사유(`reason` 있음) → info, `reason: ""` → 여전히 L2; `VDD_A`에 `U1`·`U2` 전원 핀 2개와 캐패시터 1개 → `EMI-DEC` L2, `N.C(100nF)` 하나 더 → 여전히 L2, 실장 하나 더 → 없음; `VDD_A`에 `B1` 없음 → `EMI-FILT`; `clock` 넷에 `R` 없음 → `EMI-SER`; `blocks`에 없는 ref → `REPORT`; `plan=None, blocks=None`이면 위 항목이 하나도 안 나옴.
- [ ] **Step 2: 실패하는 시험 (`test_sch_pin_check`, `test_ds_ref`)** — `compare`: 같음 → `[]`; 심볼에 핀 5 추가 → `심볼에만 있음: 5`; 이름 다름 → 번호가 든 문제; `pinmap` 이름 `EN/UVLO`와 심볼 `EN` → 일치. `lint`: `num` 중복 → 문제, `page` 범위 밖 → 문제, `pinmap` 없음 → 문제 없음.
- [ ] **Step 3:** 세 시험 모듈 FAIL 확인.
- [ ] **Step 4: 구현.** `sch_pin_check`의 심볼 핀 읽기는 `.kicad_sym` 글자에서 그 심볼 블록의 `(pin … (name "…") … (number "…")`를 정규식으로.
- [ ] **Step 5:** `shared/ds/TLV75533PDQNR/ref.yaml`에 `pinmap`을 채운다 — 핀 번호·이름은 데이터시트 핀 기능 표에서 읽는다: `python scripts/ds_figure.py find "<데이터시트 경로>" "Pin Functions"` → `tables`/`text`로 DQN 패키지 열. 데이터시트: `C:\Users\Jacker_Desk\Desktop\Project\00. Claude Agents\projects\interview-test\02-PCB\05-Datasheet\TLV75533PDQNR\LDO_TexasInstruments_TLV75533PDQNR.pdf`(읽기만). 그 뒤 `python scripts/ds_ref.py lint shared/ds/TLV75533PDQNR` 문제 없음, `python scripts/sch_pin_check.py --symlib shared/kicad/hw.kicad_sym --symbol <TLV75533 심볼 이름> --ref shared/ds/TLV75533PDQNR/ref.yaml` 실행 결과를 보고에 적는다(심볼이 틀렸으면 심볼은 고치지 말고 보고).
- [ ] **Step 6:** 전체 시험 `python -m unittest scripts.test_sch_check scripts.test_sch_pin_check scripts.test_ds_ref scripts.test_sch_plan` OK.
- [ ] **Step 7: Commit** `git commit -m "sch_check: EMI 점검·부품별 사유 검사, sch_pin_check: 심볼 핀을 근거 묶음 pinmap과 대조" -- scripts/sch_check.py scripts/test_sch_check.py scripts/sch_pin_check.py scripts/test_sch_pin_check.py scripts/ds_ref.py scripts/test_ds_ref.py shared/ds`

### Task 4: 게시판과 에이전트 정의

**Files:**
- Modify: `shared/bus/topics.yaml`, `shared/bus/pipeline.yaml`, `shared/bus/agents.yaml`, `shared/bus/bus.md`, `.claude/agents/sch.md`, `scripts/test_bus.py`(필요한 단정만), `docs/HANDOFF.md`

**Interfaces:**
- Consumes: Task 1~3의 명령줄 전부.

- [ ] **Step 1: 게시판.**
  - `topics.yaml`: `sch.sheet`(owner `sch`, needs `[sch_plan]`, 주석 "하위 시트 한 장") 추가. `sch`가 자기 주제로 하위 요청을 올릴 수 있어야 한다 — `scripts/bus_flow.py`의 쌍 검사(99행 부근)를 읽고, 같은 담당끼리가 막혀 있으면 `pairs`에 `[sch, sch]`를 넣는 것으로 되는지 시험으로 확인한다(안 되면 코드는 고치지 말고 보고).
  - `pipeline.yaml`: `parts_ref: {owner: parts, needs: [gate_1], gives: [parts_ref]}` 단계를 `interface` 다음 줄에 넣고 `schematic`의 needs를 `[interface, parts_candidates, parts_ref]`로. 파일 머리에 주석 한 줄: "parts_ref = 부품 확정 뒤 부품 에이전트가 만드는 회로용 자료(사양 요약 + 근거 묶음). 부품 에이전트가 이 단계를 처리하기 전까지는 `bus.py provide`로 넣는다."
  - `agents.yaml`의 `sch.allowed_tools`에 `"Bash(python scripts/sch_plan.py:*)"`, `"Bash(python scripts/sch_text_overlap.py:*)"`, `"Bash(python scripts/sch_pin_check.py:*)"` 추가. `sch-verify.allowed_tools`에 `sch_plan.py`·`sch_text_overlap.py`·`sch_pin_check.py` 추가(읽기 전용 검사라서).
  - `test_bus.py`에서 위 변경으로 깨지는 단정만 새 값으로 고친다. `python -m unittest scripts.test_bus` OK.
- [ ] **Step 2: `.claude/agents/sch.md`.** 아래를 반영해 고친다(문장은 짧게, 기존 절을 고치는 방식으로. 새 절은 "계획"과 "시트 한 장" 둘만).
  - 주제 표: `sch.netlist` = 계획 + 상위 시트 + 시트별 하위 요청 + 통합 점검·검증 요청, `sch.sheet`(needs `sch_plan`) = 하위 시트 한 장, `sch.revise` 그대로.
  - 먼저 읽을 것: 승인 부품은 `specs/<mpn>.yaml`과 근거 묶음 `shared/ds/<mpn>/ref.yaml`(전형 회로·핀·지침)만 읽는다. `extract.yaml`은 Grep으로 필요한 줄만. **PDF는 읽지 않는다** — 자료가 없으면 `requests[]`로 `parts`에 요청하고 `waiting`(주제는 `parts.verify`, goal에 "회로용 자료(근거 묶음) 필요: <mpn>").
  - "계획"(`sch.netlist`의 앞부분): spec·interface·승인 부품으로 `<K>/agent/sch_plan.yaml`을 쓴다 → `sch_plan.py check` → 프로젝트 뼈대와 하위 시트 파일 → 상위 시트(SCH-S10: 시트 상자, 전원·데이터 연결선, 외부 커넥터는 도형과 이름표 `<ref> <label>`) → `sch_plan.py check --root-sch` 0 → 시트마다 `requests[]`에 `{topic: sch.sheet, inputs: [{kind: sch_plan, path: …}], goal: "sheet <id>"}`를 싣고 `waiting`. 하위 요청의 입력 목록은 `sch_plan.py inputs`가 낸 파일만.
  - "시트 한 장"(`sch.sheet`): `sch_plan.py inputs <plan> <id>`가 낸 파일만 읽는다 → 그 시트만 그린다(시트 핀 이름은 계획의 `links.nets` 그대로) → `<K>/agent/blocks.yaml`에 그 시트의 블록을 더한다(부품마다 `parts[]`의 `role`·`why`·`source`, 붙여 놓을 쌍 `place_near`, EMI 대책은 해당 핀·커넥터 옆에 그림) → 새 심볼은 `sch_symbol_check.py` 비교 그림에 더해 `sch_pin_check.py` 0(근거 묶음에 `pinmap`이 있을 때) → 그림 내보내기 → `sch_text_overlap.py <T>/view.pdf --page <그 시트 쪽>` 0쌍 → `done`(산출물 `kicad_sch`).
  - 이어받은 뒤(`sch.netlist`의 뒷부분): 넘기기 전 점검의 `sch_check.py`에 `--plan <K>/agent/sch_plan.yaml --blocks <K>/agent/blocks.yaml`을 붙인다. 글자 겹침은 `sch_text_overlap.py` 0쌍이 기준(그림을 눈으로 보는 것은 도구가 0쌍인데 의심될 때만). 검증 요청의 goal 경로는 `<K>/agent/` 것으로.
  - `<T>/blocks.yaml`·`<T>/passives.yaml`이라고 적힌 곳을 `<K>/agent/`로 바꾼다.
- [ ] **Step 3: `shared/bus/bus.md`** sch 항목에 `sch.sheet`와 `parts_ref` 단계 한 줄씩.
- [ ] **Step 4: `docs/HANDOFF.md`** "목표 재정리" 항목 아래에 한 일(도구 4개, 주제·단계, 정의 개정)과 다음 할 일을 적는다: ① interview-test 전체 회로도 무인 실행(실행 전 예상 비용 승인, 이 브랜치 워크트리에서 `--project-dir`) ② `sch-verify` 개정(근거 묶음 형식 + EMI 판단 — 이 계획에서 안 함) ③ 부품 에이전트의 `parts_ref` 만들기(`parts-core`) ④ 설계 사유 보고서 만들기(나중). 그리고 **사용자 확인 필요**로: 상위 시트의 외부 커넥터를 실제 심볼이 아니라 도형과 이름표로 표시하기로 한 것(ESD가 커넥터 옆 하위 시트에 그려져야 해서), 장부 위치를 `<K>/agent/`로 옮긴 것.
- [ ] **Step 5:** `python -m unittest scripts.test_bus scripts.test_sch_check scripts.test_sch_plan scripts.test_sch_pin_check scripts.test_sch_text_overlap scripts.test_sch_block scripts.test_sch_symbol_check scripts.test_sch_verdict scripts.test_ds_ref` OK.
- [ ] **Step 6: Commit** `git commit -m "sch: 계획 + 시트별 요청, parts_ref 단계, 새 검사 도구를 쓰는 정의" -- shared/bus .claude/agents/sch.md scripts/test_bus.py docs/HANDOFF.md`

---

## 이 계획에서 하지 않는 것

- `sch-verify` 개정(근거 묶음 형식으로 판정, EMI 점검 목록의 판단 쪽) — 다음 계획.
- 부품 에이전트가 근거 묶음을 만드는 일 — `parts-core` 브랜치.
- 설계 사유 보고서 생성 — 나중 개발(데이터는 Task 2·3에서 남긴다).
- 실제 무인 실행(비용 승인 뒤).
