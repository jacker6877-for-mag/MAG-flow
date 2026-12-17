# 근거 묶음과 계산 검사 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 회로 검증의 주 근거(정격, 전형 회로, 설계 지침, 계산)를 담는 파일 형식과 그것을 검사하는 도구를 만들고, TLV75533PDQNR 하나로 끝까지 해 본다.

**Architecture:** 부품마다 `shared/ds/<주문 품번>/`에 근거 묶음을 둔다: `extract.yaml`(표 값, 이미 있는 형식)과 `ref.yaml`(전형 회로, 지침 항목, 참고 문서). 새 스크립트 `scripts/ds_ref.py`가 형식을 검사하고, 인용 문구가 PDF의 그 쪽에 실제로 있는지 대조하며, 회로 쪽 계산 검사 파일(`calc.yaml`)의 식을 다시 계산해 적힌 값·판정과 대조한다. 식 평가는 `scripts/spice_model.py`의 `_formula`를 그대로 쓴다.

**Tech Stack:** Python 3.13, PyYAML, PyMuPDF(`scripts/ds_figure.py`), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` 11장(11.2 근거의 종류, 11.3 부품 에이전트가 모으는 것, 11.4 회로 검증이 하는 것, 11.6의 1번).

## Global Constraints

- 브랜치 `sch-pcb-core`. push는 사용자가 요청할 때만. 커밋 메시지 끝에 `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>` 한 줄, 그 밖에 모델 이름을 코드·문서에 넣지 않는다.
- 사용자에게 보이는 글·문서·주석·오류 문구는 한국어. 파일을 지우지 않는다.
- 데이터시트·응용 노트 PDF와 그림은 커밋하지 않는다. 인용(`quote`)은 근거를 짚는 짧은 문구만(한 항목에 80자 이하).
- **수치는 추측으로 채우지 않는다.** 모든 값은 문서와 쪽으로 되짚을 수 있어야 하고, 찾지 못한 것은 "없음"과 찾은 방법을 적는다.
- 데이터시트 읽기는 `CLAUDE.md`의 "데이터시트 읽기" 순서(`ds_figure.py extract`·`tables`, 경고 붙은 표는 그림 확인).
- 주 체크아웃의 `projects/`와 사용자 프로젝트 폴더는 읽기만 한다. `scripts/spice_model.py`는 고치지 않는다(식 평가 함수를 가져다 쓰기만).
- 근거의 기호는 설계 11.2 그대로: `R1` 정격, `R2` 전형 회로 대조, `R3` 설계 지침, `R4` 계산 검사, `R5` 참고 설계, `S` 보조 시뮬레이션. 증명 분류는 `rating|rail|startup|threshold|protection|setting|budget|power|signal`.
- 판정 값은 `pass`(통과), `violation`(위반), `no_basis`(근거 없음) 셋. `no_basis`는 통과가 아니다.
- 시험: `python -m unittest scripts.test_ds_ref`.

## Review Focus

1. **없는 문구를 근거로 댐**: 지침의 `quote`가 그 쪽에 없다(지어낸 요구, 쪽 번호 틀림) → `lint --pdf`가 쪽 글자와 대조해 거부 (Task 1).
2. **계산을 틀리게 적고 통과**: 식의 결과와 적힌 `value`가 다르거나, 여유가 음수인데 `verdict: pass` → `calc`가 다시 계산해 거부 (Task 1).
3. **유리한 코너를 고름**: 최악이 최대인데 전형값으로 계산 → 식의 이름마다 쓴 줄·칸을 적게 하고, 칸이 `typ`인 이름은 결과에 "전형값 사용"으로 표시해 개수를 낸다 (Task 1). 최악인지는 사람이 본다 — 문서화.
4. **회로 값의 출처가 없음**: 식에 쓰는 회로 쪽 상수(저항 값, 입력 전압 범위)에 출처가 없다 → 형식 문제 (Task 1).
5. **전형 회로와 다른데 같다고 적음**: 도구가 확인하지 못한다 → Task 2에서 독립 검토자가 회로도와 대조. 형식에 다른 곳마다 사유 칸을 필수로 (Task 1).

---

### Task 1: `scripts/ds_ref.py` — 근거 묶음 검사와 계산 검사

**Files:**
- Create: `scripts/ds_ref.py`, `scripts/test_ds_ref.py`, `shared/ds/README.md`

**Interfaces — 근거 묶음 `shared/ds/<mpn>/`:**

`extract.yaml`: `shared/spice/README.md`에 적힌 형식 그대로(`rows`, `curves`). 검사는 `spice_model._extract_problems`를 쓴다.

`ref.yaml`:

```yaml
mpn: TLV75533PDQNR
documents:                      # 근거로 쓴 문서. 데이터시트는 반드시 하나
- {id: ds, kind: datasheet, title: "…", file: "LDO_TexasInstruments_TLV75533PDQNR.pdf", sha256: "<64자>", url: "…", retrieved: "2026-12-15"}
- {id: an1, kind: app_note, title: "…", url: "…", retrieved: "2026-12-15", file: "…", sha256: "…"}   # kind: datasheet|app_note|evm|other
searched: "응용 노트를 찾은 방법과 결과 한두 문장"      # 필수, 비어 있지 않음
typical:                        # 전형 응용 회로. 데이터시트에 없으면 [] 와 typical_none: "<사유>"
- id: fig_typ
  doc: ds
  figure: "Figure 7-1. …"
  page: 14
  conditions: "VIN 1.45~5.5V, …"
  parts:                        # 그 회로에 그려진 외부 부품
  - {name: CIN, role: "입력 캐패시터", value: 1, unit: uF, required: true, quote: "…"}
  pins:                         # 핀별 연결 요구
  - {pin: EN, connect: "VIN 또는 로직 신호", quote: "…", page: 14}
guidelines:                     # 설계 지침 항목
- id: cout_min
  class: rail                   # 증명 분류
  text: "출력 캐패시터는 유효 용량 0.47uF 이상"       # 요구를 우리말 한 문장으로
  param: COUT                   # 없어도 됨
  min: 0.47                     # min|typ|max 가운데 있는 것만
  unit: uF
  conditions: "…"               # 없어도 됨
  source: {doc: ds, page: 16, quote: "minimum effective capacitance of 0.47"}
```

- 검사(`lint`): 필수 키와 형, id 유일, `doc`는 `documents`의 id, `page`는 1 이상 정수, `class`는 목록 안, 수치는 유한한 수, `quote`는 비어 있지 않고 80자 이하, `retrieved`는 `YYYY-MM-DD`, 데이터시트 문서 1개 이상, `typical`이 비면 `typical_none` 사유 필수, `parts`의 `required`는 bool.
- `lint --pdf <doc id>=<pdf 경로>`(여러 번 줄 수 있음): 그 문서의 sha256이 파일과 같은지, 그 문서를 가리키는 모든 `quote`가 그 `page`의 글자에 있는지 본다. 비교는 공백류를 하나로 줄이고 대소문자를 무시한다(`ds_figure.text`의 출력 기준). 수치가 있는 항목은 그 숫자(`min`/`typ`/`max`/`value`를 `%g`로 쓴 것)가 `quote` 안에 있어야 한다 — 없으면 문제 "수치가 quote에 없음". `--pdf`를 주지 않은 문서의 quote는 확인하지 않고 `미확인 quote N개`로 센다.

**Interfaces — 회로 쪽 계산 검사 `calc.yaml`:**

```yaml
project: interview-test
sheet: Power
checks:
- id: u3_dropout_margin
  part: U3                      # 회로도의 참조 번호
  mpn: TLV75533PDQNR
  class: rail
  basis: R4                     # R1|R2|R3|R4|R5
  what: "입력 최소에서 드롭아웃 여유"
  names:                        # 식에 쓰는 이름
    VDO:   {mpn: TLV75533PDQNR, row: vdo_125_3v3, col: max, scale: 0.001}   # 추출 줄의 칸 (scale 없어도 됨)
    VIN_MIN: {value: 3.6, source: "회로도 Power 시트, 넷 VSYS — BQ25185 SYS 최소(행 vsys_min)"}  # 회로 쪽 값은 출처 필수
    VOUT:  {mpn: TLV75533PDQNR, row: vout_nom, col: typ}
  expr: "VIN_MIN - VOUT"        # 따질 양
  compare: ge                   # ge|le
  limit: "VDO"                  # 한계 (식)
  value: 0.3                    # 적어 둔 계산 값
  limit_value: 0.238
  verdict: pass                 # pass|violation|no_basis
- id: u3_cout_guideline         # R1·R2·R3 항목: 식 없이 근거와 판정
  part: U3
  mpn: TLV75533PDQNR
  class: rail
  basis: R3
  what: "출력 캐패시터 유효 용량"
  ref: {mpn: TLV75533PDQNR, guideline: cout_min}     # R3은 guideline, R2는 typical(+part 또는 pin), R1은 row
  observed: "C12 1uF 6.3V X5R 1608, 3.3V 바이어스에서 유효 약 0.7uF (제조사 특성 곡선 p.3)"
  observed_source: "회로도 Power 시트 C12, <문서> p.3"
  verdict: pass
  note: ""                      # 전형 회로와 다르면 사유 필수 (R2에서 verdict가 pass이고 same: false일 때)
  same: true                    # R2에만: 전형 회로와 같은가
- id: u3_en_timing
  part: U3
  class: startup
  basis: R3
  what: "EN 상승 시간 요구"
  verdict: no_basis
  note: "데이터시트·응용 노트에 요구 없음. 실측 목록."
```

- `calc <calc.yaml> --ds <shared/ds 루트>`: 항목마다
  - 형식: 필수 키, `class`·`basis`·`verdict` 목록 안, id 유일.
  - `basis: R4`: `names`, `expr`, `compare`, `limit`, `value`, `limit_value` 필수. 이름은 추출 줄의 칸(`{mpn, row, col, scale?}` — 그 부품의 `extract.yaml`에서 읽음. 줄이나 칸이 없으면 문제) 또는 회로 값(`{value, source}` — `source` 비면 문제). `spice_model._formula`로 `expr`과 `limit`을 계산해 적힌 `value`·`limit_value`와 대조(상대 0.1%, 값이 0이면 절대 1e-9). 다르면 문제. `verdict`를 다시 낸다: `ge`면 값 ≥ 한계일 때 `pass`, 아니면 `violation`. 적힌 판정과 다르면 문제.
  - `basis: R1|R2|R3`: `ref`가 실제로 있어야 한다(R1: 그 부품 `extract.yaml`의 줄, R2: `ref.yaml`의 `typical` id와 그 안의 `part` 또는 `pin`, R3: `guidelines` id). `observed`와 `observed_source` 필수(`no_basis`면 불필요). R2에서 `same: false`인데 `verdict: pass`면 `note`(사유) 필수.
  - `verdict: no_basis`: `note` 필수.
  - 출력: 항목마다 `id basis class verdict` 한 줄(R4는 계산 값·한계·여유 `margin = value - limit` 또는 반대), 끝에 요약 `통과 N, 위반 N, 근거 없음 N, 전형값 사용 N`(식 이름 가운데 `col: typ`가 있는 R4 항목 수). 종료 코드: 형식·대조 문제가 있으면 1, 없으면 0(위반·근거 없음이 있어도 0 — 그것은 판정이지 파일의 결함이 아니다). 사용법·파일 없음은 2.
  - `--json`: 같은 내용을 JSON으로.
- 파이썬 함수: `lint(ds_dir, pdfs=None) -> list[str]`, `calc(calc_path, ds_root) -> dict`(`{"problems": [...], "items": [...], "summary": {...}}`).
- CLI: `python scripts/ds_ref.py lint <shared/ds/mpn> [--pdf id=path]…`, `python scripts/ds_ref.py calc <calc.yaml> --ds <루트> [--json]`.

- [ ] **Step 1: 실패하는 시험** — `scripts/test_ds_ref.py`. 임시 폴더에 근거 묶음과 `calc.yaml`을 만들고, PDF가 필요한 시험은 PyMuPDF로 글자 있는 한 쪽짜리 PDF를 만든다.
  - `test_lint_ok_and_required`: 온전한 묶음 → 문제 없음. `searched` 없음, 데이터시트 문서 없음, `typical: []`인데 사유 없음, `class` 목록 밖, `quote` 81자, id 중복, `doc`가 없는 문서 → 각각 문제.
  - `test_lint_pdf_quote`: PDF 쪽에 "minimum effective capacitance of 0.47 µF" → quote "Minimum  effective capacitance of 0.47"(공백 둘, 대문자) 통과. quote가 다른 쪽에 있음 → 문제. 지어낸 quote → 문제. `min: 0.47`인데 quote에 0.47 없음 → 문제 "수치가 quote에 없음". sha256이 다름 → 문제. `--pdf` 없이 → 문제 없음, 미확인 개수 1.
  - `test_calc_recompute`: 위 예의 R4 항목(VIN_MIN 3.6, VOUT 3.3, VDO 238mV×0.001) → 계산 값 0.3, 한계 0.238, `pass`, 여유 0.062. `value: 0.5`로 적음 → 문제. `verdict: pass`인데 VIN_MIN 3.5(0.2 < 0.238) → 문제(다시 낸 판정 `violation`). 추출에 없는 줄 → 문제. 회로 값에 `source` 없음 → 문제. 식에 `__import__` → 문제.
  - `test_calc_typ_flag`: 이름 가운데 `col: typ`가 있는 R4 항목 → 요약 `전형값 사용 1`.
  - `test_calc_ref_items`: R3 항목의 `guideline` id가 없음 → 문제. R2 `same: false`·`pass`·`note` 없음 → 문제. `no_basis`에 `note` 없음 → 문제. `observed_source` 없음 → 문제.
  - `test_cli_exit_codes`: 위반 1개·근거 없음 1개가 있어도 형식이 맞으면 종료 0과 요약 줄, 대조 문제면 1, 파일 없음 2.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_ds_ref` → ERROR(`ds_ref` 없음).
- [ ] **Step 3: 구현** — `scripts/ds_ref.py`. `from scripts import spice_model` 또는 같은 폴더 import 방식은 `scripts/test_spice_model.py`가 쓰는 대로.
- [ ] **Step 4: 통과 확인** — `python -m unittest scripts.test_ds_ref` → `OK`.
- [ ] **Step 5: README** — `shared/ds/README.md`: 두 파일의 형식, 명령, 도구가 확인하는 것과 못 하는 것("전형 회로와 같은지, 지침을 빠짐없이 뽑았는지, 고른 코너가 최악인지는 확인하지 못한다").
- [ ] **Step 6: Commit** — `git commit -m "ds_ref: 근거 묶음 검사와 계산 검사" -- scripts/ds_ref.py scripts/test_ds_ref.py shared/ds/README.md`

### Task 2: TLV75533PDQNR로 끝까지 — 근거 묶음과 Power 시트 판정

**Files:**
- Create: `shared/ds/TLV75533PDQNR/extract.yaml`, `shared/ds/TLV75533PDQNR/ref.yaml`, `docs/evaluations/2026-12-15_ds-ref-trial.md`, `docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml`
- Modify: `docs/HANDOFF.md`

**Interfaces:**
- Consumes: Task 1의 `lint`, `calc`.

- [ ] **Step 1: 추출 값** — `shared/spice/TLV75533PDQNR/ds/extract.yaml`(독립 검토자가 PDF와 대조한 것)을 `shared/ds/TLV75533PDQNR/extract.yaml`로 복사한다. 값은 고치지 않는다.
- [ ] **Step 2: 근거 묶음** — 데이터시트(주 체크아웃 `projects/interview-test/02-PCB/05-Datasheet/TLV75533PDQNR/LDO_TexasInstruments_TLV75533PDQNR.pdf`, 읽기만)의 응용 절·전형 회로·레이아웃 절에서 `ref.yaml`을 만든다. 절 위치는 `ds_figure.py find`로 찾고 `text`·`tables`로 읽는다. 지침은 수치가 있는 요구(캐패시터 용량·ESR, EN 문턱과 처리, 입력 전압 범위, 전력 손실·열)와 수치 없는 요구(핀 처리, 배치)를 모두 뽑는다. 제조사 응용 노트·평가 보드 문서를 웹에서 찾아 `documents`에 넣고(찾은 방법과 결과를 `searched`에), 내려받은 PDF는 작업 공간(scratch)에만 둔다. 걸린 시간과 웹 조회 횟수를 적는다.
- [ ] **Step 3: 묶음 검사** — `python scripts/ds_ref.py lint shared/ds/TLV75533PDQNR --pdf ds=<데이터시트 경로>` → 문제 없음. 응용 노트를 근거로 썼으면 그 PDF도 `--pdf`로.
- [ ] **Step 4: 회로 읽기** — interview-test의 Power 시트에서 이 LDO(들)의 둘레를 읽는다: 주 체크아웃 `projects/interview-test/02-PCB/04-Project/` 아래 KiCad 회로도(`kicad-cli sch export netlist`를 작업 공간으로 내보내 읽거나 `.kicad_sch`를 직접 읽는다). 참조 번호, 핀별 넷, 둘레 부품의 값·품번, 입력 레일의 출처와 범위, 부하를 정리한다. 부하 전류나 입력 범위처럼 회로도에 없는 값은 `spec.yaml`·부품 근거에서 찾고, 못 찾으면 그 항목은 `no_basis`.
- [ ] **Step 5: 판정** — `calc.yaml`을 쓴다. 최소한: R1(모든 핀의 전압이 절대 최대·권장 범위 안), R2(전형 회로의 부품·핀마다 같음/다름), R3(지침 항목마다), R4(드롭아웃 여유, 출력 정확도로 본 레일 범위와 부하 요구, 전력 손실과 접합 온도, EN 문턱 여유, 접지 전류의 전류 예산 기여). 식의 코너는 최악 쪽으로 고르고, 전형값밖에 없으면 그대로 쓰되 `what`에 적는다. `python scripts/ds_ref.py calc docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml --ds shared/ds` → 종료 0, 출력 전체 기록.
- [ ] **Step 6: 평가 문서** — `docs/evaluations/2026-12-15_ds-ref-trial.md`: 만든 것, 판정 표(근거 종류별·분류별 통과/위반/근거 없음), 위반과 근거 없음의 목록과 사유, 걸린 시간·웹 조회 수·읽은 PDF 쪽 수, 모델 방식(`docs/evaluations/2026-12-15_ds-model-trial.md`)과 비교(시간, 무엇을 더 알게 됐고 무엇을 못 보는가), 형식이 불편했거나 담지 못한 것, 다음 단계(부품 에이전트 확장) 제안. 결과가 기대와 달라도 그대로 적는다. 회로에서 실제 문제를 찾았으면 맨 위에.
- [ ] **Step 7: 시험** — `python -m unittest scripts.test_ds_ref scripts.test_spice_model scripts.test_ds_figure` → `OK`.
- [ ] **Step 8: HANDOFF** — 한 일·결과·다음 할 일.
- [ ] **Step 9: Commit** — `git commit -m "TLV75533PDQNR 근거 묶음, interview-test Power 시트 판정 시험" -- shared/ds/TLV75533PDQNR docs/evaluations/2026-12-15_ds-ref-trial.md docs/evaluations/2026-12-15_ds-ref-trial docs/HANDOFF.md` (커밋 전 `git status --short`: PDF·그림·넷리스트 내보낸 파일 없음).
