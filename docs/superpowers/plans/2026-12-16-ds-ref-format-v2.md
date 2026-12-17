# 근거 묶음·판정 형식 개정 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `scripts/ds_ref.py`의 판정 형식을 고쳐, 도구가 대조하지 못한 근거로 낸 통과가 요약에서 드러나고 R1·R2 조건을 도구가 다시 판정하게 한다.

**Architecture:** 기존 `lint`·`calc`를 그 자리에서 고친다(새 파일 없음). `calc`의 항목 결과에 `flags`를 더하고 요약을 나눈다. TLV75533PDQNR 근거 묶음과 시험 판정 파일을 새 형식으로 옮겨 다시 판정한다.

**Tech Stack:** Python 3, PyYAML, PyMuPDF(`scripts/ds_figure.py`), unittest. `scripts/spice_model.py`의 `_formula`, `_cell`, `_extract_problems`, `_num`, `_blank`를 그대로 쓴다(고치지 않는다).

**Spec:** `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` 11장, 특히 11.8.

## Global Constraints

- 판정 값: `pass | violation | no_basis | info`. `no_basis`와 `info`는 통과가 아니다.
- 표시(`flags`) 값: `typ`, `unchecked`. 통과 항목에만 요약에서 센다.
- 종료 코드는 그대로: 0 = 형식·대조 문제 없음(위반·근거 없음이 있어도 0), 1 = 문제 있음, 2 = 사용법·파일 없음.
- 식 평가는 `spice_model._formula`만 쓴다. 값 대조 허용 오차는 지금의 `_close`(상대 0.1%, 0이면 절대 1e-9).
- 문서·메시지는 한국어. 코드·문서에 AI 모델 이름을 적지 않는다. PDF·그림·넷리스트는 커밋하지 않는다. 파일 삭제 금지.
- 옛 형식은 받지 않는다(호환 층 없음). 저장소에 있는 판정 파일은 Task 2에서 옮기는 하나뿐이다.

## Review Focus

1. **손으로 적은 데이터시트 한계가 표시 없이 통과**: `{value: 0.047, source, kind: min}`으로 낸 통과에 `unchecked`가 붙고 요약의 약한 근거 수에 들어가야 한다 (Task 1 시험).
2. **정격을 넘는데 통과로 적음**: R1에 `observed_max`가 줄의 max보다 크면 적힌 `pass`와 다시 낸 `violation`이 어긋나 문제로 나와야 한다 (Task 1 시험).
3. **전형 조건을 벗어났는데 R2만으로 통과**: `at`이 전형 회로 `conditions` 범위 밖이고 `backed_by`가 없으면 문제 (Task 1 시험).
4. **검사에 걸린 항목이 통과로 세어짐**: 문제가 있는 항목은 요약의 통과에 들어가지 않고 `검사 실패`에 들어가야 한다 (Task 1 시험).
5. **실제 PDF 글자의 거짓 불일치·거짓 일치**: µ/μ, U+2212, 줄 끝 하이픈이 다른 quote가 맞아야 하고, 값 5가 "-5"에 맞으면 안 된다 (Task 1 시험). 실제 데이터시트로는 Task 2에서 `--strict`로 확인.

---

### Task 1: `ds_ref.py` 형식 개정

**Files:**
- Modify: `scripts/ds_ref.py`, `scripts/test_ds_ref.py`, `shared/ds/README.md`

**Interfaces:**
- Consumes: `spice_model._formula(expr, names)`, `_cell(rows, rid, col)`, `_extract_problems(ex)`.
- Produces (Task 2가 쓰는 형식):
  - `calc(calc_path, ds_root) -> {"problems", "items", "summary"}`. 항목: `{id, basis, class, verdict, flags: [..], …}`. 문제가 있는 항목은 `verdict: None`.
  - `summary`: `{pass, pass_weak, typ, unchecked, violation, no_basis, info, error}`. `pass`는 통과 전체, `pass_weak`는 그중 `flags`가 있는 수, `typ`·`unchecked`는 통과 중 그 표시가 붙은 수.
  - CLI 요약 줄: `통과 N (약한 근거 M: 전형·곡선 a, 대조 안 됨 b), 위반 N, 근거 없음 N, 사실 기록 N, 검사 실패 N`. 항목 줄 끝에 표시가 있으면 ` [typ,unchecked]`.
  - `lint(ds_dir, pdfs=None, stats=None, strict=False)`, CLI `lint … --strict`.

**형식 (README에 그대로 적는다):**

R4 `names`의 각 이름은 셋 중 하나:
- `{mpn, row, col, scale?}` — 추출 줄. `col: typ`이면 `typ`.
- `{mpn, guideline, field, scale?}` — `ref.yaml` 지침의 `field`(`min|typ|max`) 값. 지침이 없거나 그 칸이 숫자가 아니면 문제. `field: typ`이면 `typ`.
- `{value, source, kind}` — `kind`는 `circuit|min|max|typ|curve` 필수. `typ`·`curve`면 `typ`과 `unchecked`, `min`·`max`면 `unchecked`, `circuit`은 표시 없음.
- 이름 가운데 추출 줄·지침 참조가 하나도 없으면 `unchecked`.

R1: `ref: {mpn, row}` + `observed_source` + 둘 중 하나:
- 숫자: `observed_min`, `observed_max` 중 하나 이상(정격 줄의 단위, `scale` 없음). 판정을 다시 낸다 — `observed_max`가 있으면 줄의 `max` 칸이 숫자여야 하고 `observed_max <= max`, `observed_min`이 있으면 줄의 `min` 칸이 숫자여야 하고 `observed_min >= min`. 칸이 없으면 문제. 모두 맞으면 `pass`, 아니면 `violation`. 적힌 판정과 다르면 문제. 항목 결과에 `margin`(가장 작은 여유).
- 글: `observed`(비어 있지 않은 글자) — 다시 판정하지 않고 `unchecked`.
- `no_basis`는 지금처럼 `ref`만 확인하고 `note` 필수.

R2: 지금 규칙(`same` bool 필수, `same: false`+`pass`면 `note`)에 더해:
- `ref.yaml` 전형 회로의 `conditions`는 매핑 `{이름: {min?, max?, unit}}`(숫자, min·max 중 하나 이상) 또는 생략. 글자면 `lint` 문제. 조건을 글로 남길 곳은 `conditions_note`(선택).
- 전형 회로에 `conditions`가 있으면 R2 항목(`no_basis` 제외)은 `at: {이름: [lo, hi]}`를 그 이름 전부에 대해 적어야 한다(숫자 둘, lo ≤ hi). 빠지면 문제.
- `at`의 어느 범위든 `conditions`의 min·max를 벗어나면 항목 결과에 `outside: [이름…]`. 그때 `verdict: pass`면 `backed_by: [id…]`(하나 이상) 필수이고, 각 id는 같은 파일에 있는 `basis` R3 또는 R4, 적힌 `verdict: pass`인 항목이어야 한다.

R5: 지금 규칙 그대로, 통과면 항상 `unchecked`.

`verdict: info`: 어느 basis든 쓸 수 있고 `note` 필수. R4에는 쓸 수 없다(문제). `no_basis`처럼 R1~R3·R5의 `observed` 검사를 건너뛰되 `ref`가 있으면 존재를 확인한다.

항목에 문제가 하나라도 있으면 결과의 `verdict`는 `None`이고 요약의 `error`에 센다.

`calc`는 항목이 쓰는 mpn(R4 이름, `ref.mpn`)마다 `lint(<ds_root>/<mpn>)`을 한 번 돌려, 나온 문제를 `묶음 <mpn>: …`으로 `problems`에 넣는다.

`lint`:
- 글자 정규화 `_squash`: `unicodedata.normalize("NFKC", s)` → U+2212·U+2013을 `-`로 → `-` 뒤 공백 제거(`junction-to- ambient` = `junction-to-ambient`) → 공백 접기 → 소문자. quote 대조와 수치 대조 모두 정규화한 글자에 한다.
- 수치 대조: 숫자 앞이 숫자·소수점·`-`면 불일치(값 5는 "-5"에 안 맞음). 음수 값은 `-5`로 찾는다.
- `strict=True`: 대조하지 못한 quote가 1개 이상이면 문제 `미확인 quote N개 (--strict)`.

- [ ] **Step 1: 실패하는 시험을 쓴다** — `scripts/test_ds_ref.py`에 추가(기존 시험의 도우미로 임시 묶음·임시 PDF를 만든다. 옛 형식을 쓰는 기존 시험은 새 형식에 맞게 고친다):
  - `test_r4_name_kinds`: 추출 줄만 쓴 통과 → `flags == []`. `CEFF_MIN: {value: 0.047, source: "x", kind: min}`만 쓴 통과 → `flags == ["unchecked"]`. `kind` 없음 → 문제. `kind: curve` → `flags`에 `typ`과 `unchecked`. `{mpn, guideline: g1, field: min}`(지침 min 0.47) → 값 0.47로 계산되고 `flags == []`. 없는 지침 → 문제.
  - `test_r1_numeric`: 줄 `vin_absmax` max 6.0, min -0.3. `observed_max: 4.59, observed_min: 3.0, verdict: pass` → 문제 없음, `margin` ≈ 1.41. `observed_max: 12, verdict: pass` → 문제(다시 낸 판정 violation), 결과 `verdict is None`. `observed_max: 12, verdict: violation` → 문제 없음. 글 `observed`만 → `flags == ["unchecked"]`. 숫자도 글도 없음 → 문제. `max` 칸이 없는 줄에 `observed_max` → 문제.
  - `test_r2_conditions`: 전형 회로 `conditions: {vin: {min: 4.3, max: 4.3, unit: V}, iout: {max: 0.25, unit: A}}`. `at` 없음 → 문제. `at: {vin: [4.3, 4.3], iout: [0, 0.2]}` → `outside` 없음, 문제 없음. `at: {vin: [3.0, 4.59], iout: [0, 0.355]}` + `pass` + `backed_by` 없음 → 문제. 같은 것 + `backed_by: [r4_ok]`(같은 파일의 R4 pass) → 문제 없음, `outside == ["vin", "iout"]`. `backed_by: [r2_other]`(R2 항목) 또는 없는 id → 문제. `lint`: `conditions`가 글자면 문제.
  - `test_info_and_error_summary`: `verdict: info` + `note` → 문제 없음, 요약 `info == 1`, `pass == 0`. `info`에 `note` 없음 → 문제. R4에 `info` → 문제. 식 문법 오류가 있는 R4 `pass` → 요약 `pass == 0`, `error == 1`.
  - `test_summary_weak`: 통과 3개(표시 없음 / `typ` / `unchecked`) → `pass == 3, pass_weak == 2, typ == 1, unchecked == 1`. CLI 출력 끝줄이 `통과 3 (약한 근거 2: 전형·곡선 1, 대조 안 됨 1), 위반 0, 근거 없음 0, 사실 기록 0, 검사 실패 0`.
  - `test_lint_normalize_and_sign`: PDF 쪽 글자 `1 μF junction-to- ambient −5 V`(U+03BC, U+2212)에 quote `1 µF`(U+00B5), `junction-to-ambient`, `-5 V`가 모두 맞음. 지침 `max: 5`에 quote `-5 V` → `수치가 quote에 없음`. 지침 `min: -5`에 quote `−5 V` → 문제 없음.
  - `test_lint_strict`: `--pdf` 없이 `strict=True` → 문제 `미확인 quote`; CLI `lint … --strict` 종료 1, `--strict` 없이는 종료 0.
  - `test_calc_runs_lint`: `ref.yaml`에 `searched`가 빈 묶음을 쓰는 calc → `problems`에 `묶음 <mpn>:`로 시작하는 줄.
- [ ] **Step 2: 실패를 확인한다** — `python -m unittest scripts.test_ds_ref` → 새 시험이 FAIL/ERROR.
- [ ] **Step 3: `scripts/ds_ref.py`를 고친다** — 위 "형식"대로. `_r4`는 이름 종류와 `flags`, `_ref`는 R1 숫자·R2 조건·`info`, `_summary`와 CLI 출력, `lint`의 `conditions` 검사·정규화·부호·`strict`, `calc`의 묶음 `lint`.
- [ ] **Step 4: 통과를 확인한다** — `python -m unittest scripts.test_ds_ref scripts.test_spice_model scripts.test_ds_figure` → OK.
- [ ] **Step 5: `shared/ds/README.md`를 고친다** — 형식 절을 위 내용으로, "도구가 확인하는 것/못하는 것"을 새 동작에 맞게(R1 숫자는 확인함으로 옮기고, 못하는 것에 `at`에 적은 회로 조건이 맞는지, 글로 적은 R1, R2·R3 판정 자체를 남긴다). 표시 `typ`·`unchecked`의 뜻 한 줄씩.
- [ ] **Step 6: Commit** — `git commit -m "ds_ref: 형식 개정 (이름 종류, R1 숫자, R2 조건, 약한 근거 표시)" -- scripts/ds_ref.py scripts/test_ds_ref.py shared/ds/README.md`. 이 커밋 뒤 `docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml`은 새 도구로 문제가 나는 상태다(Task 2에서 옮긴다).

### Task 2: TLV75533PDQNR 묶음과 시험 판정을 새 형식으로

**Files:**
- Modify: `shared/ds/TLV75533PDQNR/ref.yaml`, `docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml`, `docs/evaluations/2026-12-15_ds-ref-trial.md`, `docs/HANDOFF.md`

**Interfaces:**
- Consumes: Task 1의 형식과 요약(`shared/ds/README.md`가 기준).

- [ ] **Step 1: `ref.yaml`** — 전형 회로 `fig7_4`의 `conditions`(지금 글자: "표 7-1 설계 조건: VIN 4.3V…, 부하 250mA DC, 최대 주변 온도 70°C")를 숫자 매핑으로, 원래 글은 `conditions_note`로. 값은 데이터시트 p19 표 7-1을 `python scripts/ds_figure.py tables <pdf> 19`로 다시 확인해 적는다. 그 밖의 값·인용은 바꾸지 않는다.
- [ ] **Step 2: `calc.yaml`을 옮긴다** — 판정 내용(무엇을 보고 어떤 결론인지)은 바꾸지 않고 형식만 옮긴다:
  - R4의 `{value, source}`마다 `kind`를 붙인다. `ref.yaml` 지침에 있는 값(예: 실효 캐패시턴스 최소 0.47µF)은 `{mpn, guideline, field}`로 바꾼다. 다른 부품(BQ25185, ESP32)의 데이터시트 값은 그 칸이 MIN/MAX/TYP 중 무엇인지에 따라 `min|max|typ`, 그림에서 읽은 값은 `curve`, 회로도·spec 값은 `circuit`.
  - R1 중 숫자로 적을 수 있는 것은 `observed_min`·`observed_max`로(정격 줄의 단위). `OUT ≤ VIN + 0.3V` 같은 상대 한계는 글로 둔다.
  - R2 항목마다 `at`. 범위를 벗어난 통과에는 그 부품·핀을 실제로 뒷받침하는 R3·R4 통과 항목을 `backed_by`로. 뒷받침할 항목이 없으면 판정을 `no_basis`로 내리고 사유를 적는다(이 경우만 판정이 바뀐다 — 평가 문서에 목록으로).
  - `u5_r3_dropout_bat`(사실 기록)은 `info`.
  - `u8_r2_en`은 100kΩ 풀다운이 추가됐으므로 `same: false`와 사유.
- [ ] **Step 3: 도구를 돌린다** — `python scripts/ds_ref.py lint shared/ds/TLV75533PDQNR --pdf ds=<데이터시트> [--pdf evm=<있으면>] --strict`와 `python scripts/ds_ref.py calc docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml --ds shared/ds`. `calc`는 문제 0(종료 0)이어야 한다. `--strict`에서 EVM PDF가 없어 미확인이 남으면 그 사실을 그대로 적는다(PDF를 다시 내려받을지는 구현자가 정하되 저장소에 넣지 않는다). 정규화 덕에 이제 맞는 quote(예: 그림 7-4의 `1 …F`)가 있으면 원문 글자로 되돌릴 수 있는지 본다 — PDF 글자 층 자체가 `…`이면 그대로 둔다.
- [ ] **Step 4: 평가 문서** — `docs/evaluations/2026-12-15_ds-ref-trial.md`에 "형식 개정 뒤 다시 판정 (2026-12-16)" 절: 새 요약 줄, 통과 가운데 약한 근거 항목 목록(id, 표시, 무엇에 기댔는지), 판정이 바뀐 항목과 이유, R1에서 도구가 다시 낸 여유 가운데 가장 작은 것, 개정 뒤에도 도구가 못 보는 것. 앞 절의 옛 숫자는 지우지 않고 "개정 전"이라고 표시한다.
- [ ] **Step 5: HANDOFF** — "부품 에이전트 확장 전에 형식에서 고칠 것" 목록을 한 일로 옮기고(남은 것이 있으면 남은 것으로), 다음 할 일(11.6의 2번: 부품 에이전트 확장, `parts-core` 브랜치)을 적는다.
- [ ] **Step 6: Commit** — `git commit -m "TLV75533PDQNR 근거 묶음·판정을 개정 형식으로, 다시 판정" -- shared/ds/TLV75533PDQNR docs/evaluations/2026-12-15_ds-ref-trial.md docs/evaluations/2026-12-15_ds-ref-trial docs/HANDOFF.md` (커밋 전 `git status --short`: PDF·그림·넷리스트 없음).
