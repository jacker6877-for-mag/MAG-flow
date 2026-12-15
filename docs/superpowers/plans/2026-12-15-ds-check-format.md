# 데이터시트 모델 검수 형식 확장 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 맞는 모델이 통과에 이를 수 있고, 어긋난 항목을 지워서는 통과할 수 없는 검수 형식으로 바꾼다.

**Architecture:** `scripts/spice_model.py`의 `checks.yaml` 형식에 증명 분류, 계산된 기대값, 미리 선언하는 불일치 성격, 필수 항목 규칙, 양쪽 범위 비교를 더하고, `status`를 분류별로 낸다. 교차 확인은 공식 모델을 데이터시트 값과도 비교한다. 그 뒤 TLV75533PDQNR 모델을 새 형식으로 옮겨 다시 판정한다.

**Tech Stack:** Python 3.13, PyYAML, `unittest`, ngspice 47(`scripts/spice_run.py`).

**Spec:** `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` 10장(4.3, 5.2, 5.3, 5.5를 고침). 근거: `docs/evaluations/2026-12-15_ds-model-trial.md` 7장.

## Global Constraints

- 브랜치 `sch-pcb-core`. push는 사용자가 요청할 때만. 커밋 메시지 끝에 `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>` 한 줄, 그 밖에 모델 이름을 코드·문서에 넣지 않는다.
- 사용자에게 보이는 글·문서·주석·오류 문구는 한국어. 파일을 지우지 않는다.
- 제조사 SPICE 모델 파일, 데이터시트 PDF·그림은 커밋하지 않는다.
- 모델 값은 추출 줄에서만 온다(지금 lint 규칙 유지). **검수를 통과시키려고 모델 값·허용 오차를 맞추지 않는다.** 허용 오차와 불일치 성격은 실행 전에 정하고 `checks.yaml`에 적는다.
- 옛 형식과의 호환은 두지 않는다(모델 폴더는 `shared/spice/TLV75533PDQNR/ds/` 하나뿐이고 Task 2가 옮긴다).
- `lint`·`check`·`status`·`crosscheck`의 CLI 이름과 종료 코드 뜻(0 정상/통과, 1 문제/미통과, 2 사용법·파일 없음)은 유지한다.
- 시험: `python -m unittest scripts.test_spice_model scripts.test_spice_run`.

## Review Focus

1. **지워서 통과**: 어긋난 항목을 `checks.yaml`에서 지우거나 `excluded`로 옮기면 흔적 없이 통과 → 필수 항목이 없으면 `check`가 실행을 거부하고, 제외는 사유와 함께 결과 요약에 개수로 남는다 (Task 1).
2. **불일치 성격을 사후에 붙여 통과**: 모델 오류를 "데이터시트 불일치"로 둔갑 → 성격은 항목에 미리 선언하고 근거(표 줄·곡선·한계 id)가 실제로 있어야 하며, `ds_conflict`는 표 줄과 곡선 값이 허용 오차 밖으로 다를 때만 인정 (Task 1).
3. **한쪽 비교가 고장 난 모델을 통과시킴**: `le` 항목에서 측정값이 기대의 2% → `band_pct` 밖이면 불일치 (Task 1).
4. **식 평가로 임의 코드 실행**: `expect.formula`에 `__import__` 등 → 허용한 문법만 (Task 1).
5. **분류 하나의 실패가 다른 분류를 막음 / 숨김**: 과도 분류가 `limited`여도 레일 분류는 `pass`여야 하고, `status`가 전체만 보고 `pass`라고 하면 안 됨 (Task 1 분류별 출력).

---

### Task 1: 검수 형식과 도구

**Files:**
- Modify: `scripts/spice_model.py`, `scripts/test_spice_model.py`, `shared/spice/README.md`

**Interfaces — `checks.yaml` (새 형식):**

```yaml
excluded:                     # 없어도 됨. 필수 항목을 만들지 않는 사유
- {param: RDO, corner: min, reason: "표에 최소 값이 없음"}     # param+corner 또는 curve
- {curve: fig_5_22_fall, reason: "…"}
checks:
- id: vout_worst
  class: rail                 # 필수. rating|rail|startup|threshold|protection|setting|budget|power|signal
  kind: behavior              # input|behavior (뜻은 지금과 같음)
  deck: checks/x.cir
  corner: {VOUT_ACC: min, RDO: max}     # 또는 typ|min|max
  vars: {VIN: 3.538, ILOAD: 0.5}
  measure: vout
  expect:                     # 셋 중 하나
    formula: "min(VNOM*(1+ACC/100) - LR*IOUT, VIN - RDO*IOUT)"
    rows: {ACC: {row: vout_acc_1v, col: min}, LR: {row: loadreg_dqn, col: typ}, RDO: {param: RDO, corner: max}}
    consts: {VNOM: 3.3, VIN: 3.538, IOUT: 0.5}
  #  {row: <줄 id>, col: min|typ|max}
  #  {curve: <곡선 id>, value: <숫자>}        # 옛 graph: true + value를 대신함. 값은 그 곡선의 points에서 읽은 것
  scale: 1
  compare: eq                 # eq|le|ge
  tol_pct: 2                  # eq에만. le|ge에는 쓰지 않는다(쓰면 형식 문제)
  band_pct: 5                 # le|ge에만, 필수, > 0
  on_mismatch:                # 없어도 됨. 어긋날 것을 미리 아는 경우의 성격
    kind: ds_conflict         # ds_conflict|undefined_spec|known_limit
    row: isc_typ              # ds_conflict: row와 curve 둘 다 / undefined_spec: row와 note / known_limit: limit
    curve: fig_5_26
    curve_value: 0.303        # ds_conflict에만: 곡선에서 읽은 값(같은 단위로 환산, scale 적용 전의 측정 단위)
    note: "…"
  official_deck: checks/x_official.cir
```

- `graph` 키는 없앤다(있으면 형식 문제 "graph는 expect.curve로 바꿀 것").
- `expect.formula`: 이름은 `rows`와 `consts`에서만. `rows`의 값은 `{row, col}`(추출 줄의 칸) 또는 `{param, corner}`(`corner(model, …)`가 내는 그 파라미터 값). 허용 문법: 숫자, 이름, `+ - * / **`, 단항 `-`, 괄호, 함수 `min max abs`. 그 밖(속성, 첨자, 호출, 문자열, 비교 등)은 형식 문제. `ast`로 검사·계산한다. `consts`의 값은 그 항목 `vars`에 같은 이름이 있으면 같은 숫자여야 한다(다르면 형식 문제 — 식과 회로가 다른 조건을 쓰는 것을 막는다).
- 비교: `eq`는 지금과 같다(`abs(m - e) <= abs(e)*tol_pct/100`). `le`는 `e - abs(e)*band_pct/100 <= m <= e + abs(e)*0.001`, `ge`는 `e - abs(e)*0.001 <= m <= e + abs(e)*band_pct/100`. 고정 폭 0.1%는 상수 `LIMIT_TOL_PCT = 0.1`.
- 항목 결과 `status`: `match` | `mismatch`(모델 오류) | `ds_conflict` | `undefined_spec` | `known_limit` | `error`. 규칙: 맞으면 `match`(선언이 있어도). 어긋나고 `on_mismatch`가 있으면 그 `kind`. 단 `ds_conflict`는 추가 조건 — `row`의 값(항목 `expect`가 가리키는 값)과 `curve_value`가 서로 `tol_pct`(없으면 `band_pct`) 밖으로 다르고, 측정값이 둘 중 하나와 `eq` 기준으로 맞아야 한다. 조건이 안 되면 `mismatch`.
- `on_mismatch` 형식 검사: `row`는 `extract.yaml`의 줄 id, `curve`는 곡선 id, `limit`은 `model.yaml`의 `limits` id여야 한다.
- `model.yaml`의 `limits`는 `[{id, text}]` 목록으로 바꾼다(lint: id 유일, 문자열, text 비어 있지 않음).
- **필수 항목 규칙**(`check` 실행 전 검사, 문제면 실행하지 않고 종료 1):
  - `model.yaml` 파라미터 가운데 `min`이 있는 것마다 그 파라미터를 `min` 코너로 두는 항목이 1개 이상(`corner: min` 전체 코너도 인정), `max`도 같다. 없으면 `excluded`에 `{param, corner, reason}`이 있어야 한다.
  - `model.yaml` 파라미터의 `rows`가 가리키는 곡선 id마다 `expect.curve`가 그 id인 항목이 1개 이상. 없으면 `excluded`에 `{curve, reason}`.
  - `excluded`의 `reason`은 비어 있지 않은 문자열, 대상은 실제로 있어야 하고, 이미 항목이 있는 대상을 제외로 적으면 형식 문제.
- **결과 기록**(`model.yaml`의 `check`): 
  ```yaml
  check:
    date: 'YYYY-MM-DD'
    result: pass|fail          # 분류 가운데 fail이 하나라도 있으면 fail
    classes:
      rail: {status: pass, behavior: {total: 2, match: 2}, input: {total: 6, match: 6}, ds_conflict: 0, undefined_spec: 0, known_limit: 0, mismatch: 0, error: 0}
    excluded: 2
    sha256: {…지금과 같음…}
  ```
  분류 `status` (위에서부터 먼저 맞는 것): `fail`(mismatch 또는 error ≥ 1) → `limited`(known_limit ≥ 1) → `input_only`(behavior match 0개) → `pass`. 항목이 없는 분류는 적지 않는다. `ds_conflict`·`undefined_spec`은 분류를 막지 않고 개수로 남는다. 해시 요약(`check#summary`)에는 `result`, `classes`, `excluded`가 들어간다.
- `check`가 돌려주는 값과 CLI 출력: 항목마다 `id class kind status measured expected`, 끝에 분류별 한 줄. 종료 코드: `result`가 `pass`이고 `pass` 분류가 1개 이상이면 0, 아니면 1.
- `status(ds_dir, classes=None) -> dict`: `{"status": none|stale|pass|fail, "classes": {분류: 상태}}`. `stale`·`none` 규칙은 지금과 같다(해시, 손 편집 검사는 새 요약 기준). `classes`를 주면 그 분류가 **모두 `pass`**일 때만 전체 `pass`(없는 분류는 `none`으로 보고 미통과). 안 주면 `fail` 분류가 없고 `pass` 분류가 1개 이상일 때 `pass`.
  CLI: `status <ds> [--class rail,threshold]` — 첫 줄에 전체 상태, 이어서 분류별 `분류: 상태`. 전체 `pass`면 종료 0.
- `crosscheck`: 항목마다 지금 필드에 더해 `official_status`(공식 모델 측정값을 그 항목의 `expect`·`compare`와 비교한 `match`|`mismatch`|`error`)를 넣고, 반환값에 `official_mismatch: [항목 id…]`(= "공식 모델 쪽 불일치")를 더한다. `diff_pct`는 유지.

- [ ] **Step 1: 실패하는 시험** — `scripts/test_spice_model.py`의 기존 임시 모델 폴더 도우미를 새 형식으로 고치고(옛 `graph` 키를 쓰는 시험은 새 형식으로 옮김), 시험을 더한다. 실행기는 지금 시험들처럼 가짜 `run`(측정값을 정해 주는 함수)을 쓴다.
  - `test_formula_expect`: 위 예와 같은 식 → 기대값 `min(3.3*(1-0.015) - 0.036*0.5, 3.538 - RDO_max*0.5)`를 숫자로 확인. `rows`에 `{param, corner}`와 `{row, col}`가 함께.
  - `test_formula_rejects_unsafe`: `"__import__('os').system('x')"`, `"a.b"`, `"a[0]"`, `"f(1)"`, 이름이 `rows`·`consts`에 없음 → 각각 형식 문제, 실행 0회.
  - `test_formula_const_must_match_vars`: `consts: {VIN: 3.5}`, `vars: {VIN: 3.8}` → 형식 문제.
  - `test_le_ge_two_sided`: `le`, 기대 100, `band_pct` 5 → 측정 99 match, 100.05 match, 100.2 mismatch, 94 mismatch, 2 mismatch. `ge` 대칭. `le`에 `tol_pct`가 있으면 형식 문제, `band_pct` 없으면 형식 문제.
  - `test_on_mismatch_kinds`: 어긋난 항목에 `known_limit`(있는 limit id) → status `known_limit`; 없는 limit id → 형식 문제. `undefined_spec`(row+note) → `undefined_spec`. 맞은 항목에 선언이 있어도 `match`.
  - `test_ds_conflict_needs_real_conflict`: 표 값 0.355, `curve_value` 0.303, 측정 0.355 → `ds_conflict`가 아니라 `match`(표와 맞으므로). 곡선 기대 항목(`expect: {curve, value: 0.303}`, `on_mismatch: {kind: ds_conflict, row, curve, curve_value: 0.303}`…)에서 측정 0.355 → `ds_conflict`. 측정 0.5(둘 다와 다름) → `mismatch`. `curve_value`가 표 값과 허용 오차 안이면 → `mismatch`.
  - `test_required_items`: `min`·`max`가 있는 파라미터에 `max` 코너 항목이 없음 → `check` 문제 "필수 항목 없음: <파라미터> max", 실행 0회, `model.yaml` 그대로. `excluded`에 사유와 함께 적으면 실행됨. 파라미터 `rows`에 곡선 id가 있는데 `expect.curve` 항목이 없음 → 문제. 사유 빈 문자열 → 문제. 항목이 있는 대상을 제외로 적음 → 문제.
  - `test_class_status_order`: 분류 a에 mismatch 1 → `fail`; b에 known_limit 1과 match → `limited`; c에 input match만 → `input_only`; d에 behavior match와 ds_conflict 1, undefined_spec 1 → `pass`. `result`는 `fail`. a를 고치면 `result` `pass`.
  - `test_status_by_class`: 위 기록에서 `status(ds, classes=["d"])` → `pass`; `["d", "c"]` → `fail`; `["zz"]` → `fail`; 파일 하나를 고치면 `stale`. CLI `status <ds> --class d` 종료 0과 분류별 줄.
  - `test_class_required_and_valid`: `class` 없음, 목록 밖 값 → 형식 문제. `graph` 키 → 형식 문제.
  - `test_limits_ids`: `limits`가 문자열 목록이면 lint 문제, id 중복 lint 문제.
  - `test_crosscheck_official_status`: 공식 모델 측정이 기대와 어긋나는 항목 → `official_status: mismatch`, `official_mismatch`에 그 id.
  - `test_tamper_summary`: `check` 뒤 `classes.rail.status`를 손으로 `pass`로 바꿈 → `status`가 `stale`.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_spice_model` → 새 시험 FAIL/ERROR.
- [ ] **Step 3: 구현** — `_item_problems`(형식), 식 평가 `_formula(expr, names) -> float`, `_matches`, 필수 항목 검사 `_required_problems(model, checks, excluded)`, `check`의 분류 집계, `status`, `crosscheck`, `lint`의 `limits`, CLI. 
- [ ] **Step 4: 통과 확인** — `python -m unittest scripts.test_spice_model scripts.test_spice_run` → `OK`. (이 시점에 `python scripts/spice_model.py lint shared/spice/TLV75533PDQNR/ds`는 `limits` 형식 문제를 내는 것이 정상이다 — Task 2가 옮긴다.)
- [ ] **Step 5: README** — `shared/spice/README.md`의 `checks.yaml`·`model.yaml` 형식 설명, 결과 종류 표, 분류 상태 표, 필수 항목 규칙, `status --class`, 교차 확인의 "공식 모델 쪽 불일치". 한계 한 줄: "항목을 `excluded`로 옮기면 실행은 되지만 사유와 개수가 기록에 남는다. 사유의 옳고 그름은 사람이 본다."
- [ ] **Step 6: Commit** — `git commit -m "spice_model: 검수 형식 확장 (분류별 status, 계산된 기대값, 불일치 성격, 필수 항목, 양쪽 범위 비교)" -- scripts/spice_model.py scripts/test_spice_model.py shared/spice/README.md`

### Task 2: TLV75533PDQNR 모델을 새 형식으로 옮겨 다시 판정

**Files:**
- Modify: `shared/spice/TLV75533PDQNR/ds/model.yaml`, `shared/spice/TLV75533PDQNR/ds/checks.yaml`, `docs/evaluations/2026-12-15_ds-model-trial.md`, `docs/HANDOFF.md`
- Create (필요하면): `shared/spice/TLV75533PDQNR/ds/checks/*.cir`

**Interfaces:**
- Consumes: Task 1의 형식과 CLI.

- [ ] **Step 1: 백업** — `shared/spice/TLV75533PDQNR/ds/`를 작업 공간(scratch)에 복사해 둔다(git에도 이전 판이 있다).
- [ ] **Step 2: 형식 옮기기** — 값은 바꾸지 않는다.
  - `model.yaml`의 `limits`를 `{id, text}`로(id는 `dropout_single_r`, `foldback_shape`, `no_thermal`, `no_loop_dynamics`, `no_line_reg` … 뜻이 드러나게).
  - 항목 30개에 `class`를 붙인다: 출력 정확도·드롭아웃·부하 레귤레이션 → `rail`, EN·UVLO 문턱 → `threshold`, 전류 제한·단락·폴드백 → `protection`, 켜짐 지연·상승·방전 → `startup`, 접지·대기 전류 → `budget`. 맞지 않는 항목은 가장 가까운 분류에 두고 평가 문서에 사유.
  - `graph: true` 항목 → `expect: {curve, value}`. 값은 지금 값 그대로, 곡선 id는 `extract.yaml`의 것.
  - `le`/`ge` 항목: `tol_pct`를 지우고 `band_pct`를 넣는다. 값은 실행 전에 정한다: 코너가 그 한계 값을 그대로 내는 항목은 `band_pct: 1`, 그렇지 않은 항목은 표의 min~max 폭에서 계산해 적고 주석에 근거.
  - 어긋났던 5개에 `on_mismatch`: `vdo_100_graph` → `known_limit: dropout_single_r`; `foldback_1v_graph` → `known_limit: foldback_shape`; `tstr_typ` → `undefined_spec`(row `tstr`, note "표에 시작·끝 정의 없음, 켜짐은 그림 5-9·5-11이 기준"); `isc_graph` → `ds_conflict`(row 단락 전류 줄, curve 그림 5-26, `curve_value` 지금 그래프 값); `rpd_graph_5mA` → 그림에 VIN이 없어 단정할 수 없으므로 `known_limit`에 새 한계 id(`discharge_curve_vin_unknown`)를 만들어 연결. **실행해 보고 성격을 바꾸지 않는다** — 실행 결과가 선언과 다르면(예: `ds_conflict` 조건 불충족으로 `mismatch`) 그대로 두고 평가 문서에 적는다.
  - 최악 코너 동작 항목 추가: `checks.yaml` 머리 주석에 적어 둔 식 그대로 `vout_worst`(class `rail`, kind `behavior`, `expect.formula`, `compare: eq`, `tol_pct: 2`). 필요한 회로 틀은 기존 `dropout.cir`/`acc.cir`를 보고 새로 만들거나 재사용. 머리 주석의 "만들지 못한 항목" 문단은 지운다.
  - 필수 항목 규칙이 요구하는 코너·곡선 항목 가운데 없는 것은 만들거나, 만들 수 없으면 `excluded`에 사유(예: "표에 그 코너 값이 없고 derive로 둔 값").
- [ ] **Step 3: 실행** — `python scripts/spice_model.py lint shared/spice/TLV75533PDQNR/ds` → `정상`. `python scripts/spice_model.py check shared/spice/TLV75533PDQNR/ds --work <scratch>/chk` 출력 전체 기록. `status`, `status --class rail,threshold,budget`. `crosscheck`(공식 모델 `shared/spice/TLV75533PDQNR/TLV75533P_TRANS.lib`는 로컬에만 있다. 없으면 건너뜀이 정상).
- [ ] **Step 4: 평가 문서** — `docs/evaluations/2026-12-15_ds-model-trial.md` 끝에 "새 검수 형식으로 다시 판정" 절: 분류별 상태 표(behavior/input 맞은 수, ds_conflict·undefined_spec·known_limit·mismatch 수), 이전 판정(fail, behavior 1/4)과의 차이, 선언과 다르게 나온 항목, `excluded` 목록과 사유, 교차 확인의 "공식 모델 쪽 불일치" 목록, 그리고 이 모델로 회로 검증이 증명할 수 있는 분류와 없는 분류(대체 근거가 필요한 것). 결과가 기대와 달라도 그대로 적는다.
- [ ] **Step 5: 시험** — `python -m unittest scripts.test_spice_model scripts.test_spice_run scripts.test_ds_curve` → `OK`.
- [ ] **Step 6: HANDOFF** — 한 일·결과·다음 할 일(③ 부품 에이전트 확장: `parts-core` 브랜치).
- [ ] **Step 7: Commit** — `git commit -m "TLV75533PDQNR 모델을 새 검수 형식으로 다시 판정" -- shared/spice/TLV75533PDQNR/ds docs/evaluations/2026-12-15_ds-model-trial.md docs/HANDOFF.md` (커밋 전에 `git status --short`로 제조사 `.lib`·PDF가 없는지 확인).
