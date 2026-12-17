# 데이터시트 모델 계약과 도구 (증명 설계 1번) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 데이터시트에서 추출한 값으로 만든 ngspice 모델의 형식과, 그 모델을 기계적으로 점검·검수하는 도구를 만들고, 부품 하나(TLV75533PDQNR)로 "데이터시트 표만으로 쓸 만한 모델이 나오는가"를 확인한다.

**Architecture:** 모델 하나는 `shared/spice/<mpn>/ds/` 폴더다(추출 `extract.yaml`, 서브서킷 `model.lib`, 설명 `model.yaml`, 검수 `checks.yaml` + 회로). `scripts/spice_model.py`가 "지어낸 값이 없는지"(lint), "데이터시트 시험 조건이 재현되는지"(check), "검수 뒤 바뀌지 않았는지"(status), "공식 모델과 어긋나는지"(crosscheck)를 본다. 실행은 기존 `scripts/spice_run.py`의 `run`을 쓴다.

**Tech Stack:** Python 3.13 (`unittest`, PyYAML, `hashlib`), ngspice 47 (`scripts/spice_run.py`), 데이터시트 읽기는 `scripts/ds_figure.py`와 Read(PDF).

**Spec:** `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` (4장, 7장 1번, 8·9장).

## Global Constraints

- 브랜치는 `sch-pcb-core`. push는 사용자가 요청할 때만. 커밋 메시지 끝에 `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>` 한 줄, 그 밖에 모델 이름을 코드·문서에 넣지 않는다.
- 사용자에게 보이는 글·문서·주석·메시지는 한국어. 파일을 지우지 않는다(`_trash/`로 이동).
- **데이터시트에 없는 값을 지어내 모델을 채우지 않는다.** 모델의 모든 값은 `extract.yaml`의 줄(쪽 번호 있음)에서 온다.
- **검수를 통과하지 않은 모델은 통과로 표시될 수 없다.** 통과 표시는 도구만 쓰고, 파일이 바뀌면 무효다.
- 검수 항목은 `input`(표의 숫자를 그대로 넣은 값 — 증명으로 세지 않음)과 `behavior`(여러 값이 얽힌 동작 — 검수의 본체)로 나눈다. 그래프에서 옮긴 점은 `graph: true`.
- 최악 조건을 위해 값은 **파라미터마다** 최소·전형·최대를 따로 고를 수 있어야 한다.
- 폴더 이름은 주문 품번 그대로(`TLV75533PDQNR`). 지금의 `spice_run.py find <mpn>` / `register`의 쓰임과 `scripts/test_spice_run.py`는 깨지 않는다.
- 제조사 모델 파일은 git에 넣지 않는다(지금처럼). 직접 만든 것(`ds/` 아래)은 넣는다. 데이터시트 PDF·그림은 넣지 않는다.
- 저장소 경로에 공백이 있다(`00. Claude Agents`). ngspice의 `.include`에 절대 경로를 쓰지 않는다: 도구가 필요한 파일을 실행 폴더로 복사하고 파일 이름만으로 포함한다.
- 시험은 `unittest`: `python -m unittest scripts.test_<이름>`. ngspice가 필요한 시험은 `@unittest.skipUnless(Path(spice_run.NGSPICE).exists(), "ngspice 없음")`.
- 데이터시트 PDF는 주 체크아웃에 있다(읽기만): `C:\Users\Jacker_Desk\Desktop\Project\00. Claude Agents\projects\interview-test\02-PCB\05-Datasheet\TLV75533PDQNR\LDO_TexasInstruments_TLV75533PDQNR.pdf`.

## Review Focus

1. **지어낸 값**: `model.yaml`의 값이 `extract.yaml`의 그 줄 값과 다르거나, 줄이 없거나, 쪽 번호가 없다 → `lint`가 잡는다 (Task 2).
2. **검수 뒤 모델 수정**: `check`가 통과한 뒤 `model.lib`를 한 글자 고치면 `status`가 `stale` (Task 3).
3. **어긋남과 실행 오류의 혼동**: ngspice가 실패한 것(수렴 실패, 측정 실패)을 "표와 어긋남"으로, 또는 그 반대로 보고 → 결과에 `mismatch`와 `error`를 구분 (Task 3).
4. **behavior 항목이 0개인 모델이 통과**: 입력 일치만 있는 모델은 통과가 아니다 (Task 3).
5. **공식 모델이 없는 부품에서 교차 확인이 실패로 처리됨**: 없으면 "건너뜀"이고 검수 결과에 영향 없음 (Task 3).

---

### Task 1: 폴더 형식, `.gitignore`, `find --kind`

**Files:**
- Modify: `shared/spice/README.md`, `.gitignore`, `scripts/spice_run.py` (`find_model`, `main`), `scripts/test_spice_run.py`

**Interfaces:**
- Produces:
  - 폴더 형식(README에 이대로 적는다):
    ```
    shared/spice/<mpn>/
      source.yaml            제조사 모델의 출처 (지금 그대로, 없을 수 있음)
      <제조사 모델 파일>      git 제외 (지금 그대로)
      ds/                    데이터시트로 직접 만든 모델 — git에 넣는다
        extract.yaml         데이터시트 전기 표 추출 (값마다 쪽 번호)
        model.lib            ngspice 서브서킷
        model.yaml           핀·파라미터·한계·검수 결과
        checks.yaml          검수 항목
        checks/<id>.cir      검수 회로 틀
    ```
  - `find_model(mpn, root=ROOT, kind="official") -> dict | None`. `kind="official"`은 지금과 같은 결과. `kind="datasheet"`는 `ds/model.yaml`이 있으면 그 내용에 `path`(= `ds/model.lib`의 절대 경로)와 `dir`(= `ds` 폴더 절대 경로)을 더한 dict, 없으면 `None`.
  - CLI: `python scripts/spice_run.py find <mpn> [--kind official|datasheet]` (기본 `official`).
  - `.gitignore`: `shared/spice/*/*` 아래에 `!shared/spice/*/ds/` 추가(그 안의 파일은 추적).

- [ ] **Step 1: 실패하는 시험** — `scripts/test_spice_run.py`에
  - `test_find_datasheet_kind`: 임시 root에 `X1/ds/model.yaml`(`{mpn: X1, subckt: X1_DS, file: model.lib}`)과 `X1/ds/model.lib`를 만들고 `find_model("X1", root, kind="datasheet")` → `["subckt"] == "X1_DS"`, `Path(["path"]).name == "model.lib"`, `Path(["dir"]).name == "ds"`. `find_model("X1", root)`는 `None`(`source.yaml` 없음).
  - `test_find_official_unchanged`: 기존 등록 시험과 같은 방법으로 등록한 뒤 `find_model(mpn, root)`와 `find_model(mpn, root, kind="official")`가 같다. `kind="datasheet"`는 `None`.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_spice_run` → 새 시험 2개 ERROR(`kind` 인자 없음).
- [ ] **Step 3: 구현** — `find_model`에 `kind`, CLI에 `--kind`.
- [ ] **Step 4: `.gitignore`와 확인** — 한 줄 추가 뒤 `git check-ignore -q shared/spice/TLV75533PDQNR/ds/model.lib; echo $?` → `1`(무시 안 함), `git check-ignore -q shared/spice/TLV75533PDQNR/TLV75533P_TRANS.lib; echo $?` → `0`(무시).
- [ ] **Step 5: README** — 위 폴더 형식과 `find --kind`, "직접 만든 모델은 `ds/`에만 둔다"를 적는다. 파일별 필드 설명은 Task 2·3이 채운다고 한 줄.
- [ ] **Step 6: 통과 확인** — `python -m unittest scripts.test_spice_run` → `OK` (13개).
- [ ] **Step 7: Commit** — `git commit -m "spice: 데이터시트 모델 폴더(ds/) 형식, find --kind" -- shared/spice/README.md .gitignore scripts/spice_run.py scripts/test_spice_run.py`

### Task 2: 추출·모델 파일 형식과 `lint`

**Files:**
- Create: `scripts/spice_model.py`, `scripts/test_spice_model.py`
- Modify: `shared/spice/README.md` (형식 절)

**Interfaces:**
- Produces:
  - `load(ds_dir: Path) -> dict` — `{"extract": …, "model": …, "checks": …}`. 없는 파일은 `None`. YAML 오류는 `ValueError`(파일 이름 포함).
  - `lint(ds_dir: Path) -> list[str]` — 문제 목록. 모양이 어긋난 입력에도 예외를 내지 않는다.
  - CLI: `python scripts/spice_model.py lint <ds 폴더>` → 문제를 한 줄씩, 없으면 `정상`과 종료 0, 있으면 1, 파일을 못 읽으면 2.

- 형식 (README에 이대로):

```yaml
# extract.yaml
mpn: TLV75533PDQNR
datasheet: {doc: SBVS320, rev: "C", file: LDO_TexasInstruments_TLV75533PDQNR.pdf}
rows:
  - id: vout_acc            # 파일 안에서 유일
    table: electrical       # abs_max | recommended | electrical | thermal | pin
    param: "Output accuracy"
    symbol: VOUT
    conditions: "TJ = -40..125C, VIN = VOUT+0.5V..5.5V, IOUT = 1mA..500mA"
    min: -1.5               # 없는 칸은 null
    typ: null
    max: 1.5
    unit: "%"
    page: 6                 # PDF 쪽 번호(1부터)
curves:
  - id: vdo_vs_iout
    figure: "Figure 6-10"
    page: 9
    x: {name: IOUT, unit: mA}
    y: {name: VDO, unit: mV}
    conditions: "VOUT = 3.3V, TJ = 25C"
    points: [[100, 45], [300, 130], [500, 215]]
```

```yaml
# model.yaml
mpn: TLV75533PDQNR
subckt: TLV75533PDQNR_DS
file: model.lib
pins: [{name: IN, number: 4}, {name: GND, number: 2}, {name: EN, number: 3}, {name: OUT, number: 1}]   # .subckt의 핀 순서
params:
  VOUT_NOM: {rows: [vout_nom], typ: 3.3, unit: V}
  VOUT_ACC: {rows: [vout_acc], min: -1.5, max: 1.5, unit: "%"}
  RDO:      {rows: [vdo_500], derive: "VDO(500mA)/0.5A", min: null, typ: 0.43, max: 0.65, unit: ohm}
spiceinit: ""
limits:
  - "루프 안정성 — 내부 보상 미공개"
check: null               # spice_model.py check만 쓴다
```

- `lint`가 문제로 잡는 것:
  1. `extract.yaml`·`model.yaml`·`model.lib` 중 없는 것. (`checks.yaml`이 없는 것은 문제가 아니다 — `check`가 본다.)
  2. `extract`: `mpn`·`datasheet.doc`·`datasheet.file` 없음. `rows`가 비었음. 줄마다 `id` 중복·누락, `table`이 위 다섯 값이 아님, `page`가 1 이상의 정수가 아님, `unit`이 빈칸(단위 없는 값은 `"-"`), `min`·`typ`·`max`가 모두 `null`, 숫자가 아닌 값(`bool` 포함). `curves`의 `id` 중복(`rows`와도), `page`, `points`가 숫자 쌍 2개 이상이 아님.
  3. `model`: `mpn`이 `extract`와 다름, `subckt`·`file` 없음, `pins` 빔.
  4. `model.params`의 각 항목: `rows`가 비었거나 `extract`에 없는 id(`rows`·`curves` 모두에서 찾는다). `min`·`typ`·`max`가 모두 없음. **`derive`가 없으면** `rows`는 하나여야 하고, 파라미터의 `min`·`typ`·`max` 중 `null`이 아닌 값은 그 줄의 같은 칸 값과 같아야 한다(`abs(a-b) <= 1e-9*max(1,abs(b))`). `derive`가 있으면 빈 문자열이 아니어야 한다(값은 대조하지 않는다).
  5. `model.lib`: `.subckt <subckt>` 줄이 없음. 그 줄의 핀 개수가 `pins`와 다름. `params`의 이름이 그 `.subckt` 줄(이어지는 `+` 줄 포함)의 `params:` 뒤에 `이름=`으로 나오지 않음, 또는 그 반대(서브서킷 줄에 있는데 `model.yaml`에 없는 파라미터). 대소문자는 구분하지 않는다.
  6. `limits`가 리스트가 아님(빈 리스트는 허용).

- [ ] **Step 1: 실패하는 시험** — `scripts/test_spice_model.py`. 임시 폴더에 위 예시를 줄인 정상 모델(`rows` 3줄, `params` 3개, `model.lib`는 `.subckt X_DS IN GND EN OUT params: VOUT_NOM=3.3 VOUT_ACC=0 RDO=0.43` + `.ends`)을 쓰는 도우미 `make(tmp, **고칠 것)`. 시험:
  - `test_lint_good`: `lint(d) == []`
  - `test_param_value_differs_from_row`: `VOUT_NOM.typ = 3.31` → 문제 1건, 글에 `VOUT_NOM`과 `vout_nom`
  - `test_param_row_missing`: `rows: [nope]` → 문제
  - `test_param_without_rows`: `rows: []` → 문제
  - `test_derive_allows_different_value`: `RDO`(derive 있음)의 `typ`을 바꿔도 문제 없음. `derive: ""` → 문제
  - `test_row_without_page`: `page: 0`, `page: None`, `page: "6"` 각각 문제
  - `test_row_all_null`: `min/typ/max` 모두 `null` → 문제
  - `test_subckt_param_mismatch`: `model.lib`에서 `RDO=`를 뺌 → 문제. `model.lib`에 `EXTRA=1`을 더함 → 문제
  - `test_pin_count_mismatch`: `pins`에서 하나 뺌 → 문제
  - `test_missing_files`: `model.lib` 없음 → 문제(예외 아님)
  - `test_malformed_shapes`: `rows: "x"`, `params: []`, 줄이 문자열 → 각각 문제 있음, 예외 없음
  - `test_cli_exit_codes`: 정상 0, 문제 1, 없는 폴더 2
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_spice_model` → ImportError.
- [ ] **Step 3: 구현** — `load`, `lint`, `main`(argparse 하위 명령, `sys.stdout.reconfigure(encoding="utf-8")`; `scripts/sch_verdict.py`의 모양을 따른다).
- [ ] **Step 4: 통과 확인** — `python -m unittest scripts.test_spice_model` → `OK` (12개).
- [ ] **Step 5: README** — `extract.yaml`·`model.yaml` 형식과 `lint` 규칙 6가지.
- [ ] **Step 6: Commit** — `git add scripts/spice_model.py scripts/test_spice_model.py shared/spice/README.md && git commit -m "spice_model: 추출·모델 형식과 lint (모델 값은 추출 줄에서만)"`

### Task 3: 검수 `check`, 상태 `status`, 교차 확인 `crosscheck`

**Files:**
- Modify: `scripts/spice_model.py`, `scripts/test_spice_model.py`, `shared/spice/README.md`

**Interfaces:**
- Consumes: Task 2의 `load`·`lint`, `spice_run.run(deck, out_dir, cmd=None, timeout=600) -> dict`(키 `ok`, `errors`, `log`, `outputs`), `spice_run.find_model(mpn, root, kind)`.
- Produces:
  - `corner(model: dict, pick: dict | str) -> dict[str, float]` — `pick`이 `"typ"|"min"|"max"`면 모든 파라미터에 그 칸, dict면 `{이름: "min"|"typ"|"max"}`로 고르고 나머지는 `typ`. 고른 칸이 `null`이면 `typ`, `typ`도 없으면 `ValueError`(파라미터 이름 포함).
  - `check(ds_dir: Path, work: Path, run=spice_run.run, write=True) -> dict` — `{"ok": bool, "results": [...], "behavior": {"total": n, "match": m}, "problems": [str]}`. `write=True`면 `model.yaml`의 `check`를 갱신한다.
  - `status(ds_dir: Path) -> str` — `"none"`(검수 기록 없음) | `"pass"` | `"fail"` | `"stale"`(기록은 있으나 해시가 다름).
  - `crosscheck(ds_dir: Path, work: Path, root=spice_run.ROOT, run=spice_run.run) -> dict` — `{"skipped": 이유 | None, "results": [{"id", "ds", "official", "diff_pct"}]}`.
  - CLI: `check <ds 폴더> --work <폴더>`(통과 0, 실패 1, 못 읽음 2), `status <ds 폴더>`(상태 한 낱말 출력, `pass`면 0 아니면 1), `crosscheck <ds 폴더> --work <폴더>`(항상 0, 표 출력; 못 읽으면 2).

- `checks.yaml` 형식 (README에 이대로):

```yaml
checks:
  - id: dropout_500mA
    kind: behavior          # input | behavior
    graph: false            # 그래프에서 옮긴 값이면 true
    deck: checks/dropout.cir
    corner: {RDO: max}      # 또는 "typ" | "min" | "max"
    vars: {ILOAD: 0.5}      # 회로 틀의 {ILOAD} 자리에 들어간다
    measure: vdo            # 로그의 "vdo = <숫자>" 줄
    expect: {row: vdo_500, col: max}     # 또는 {value: 0.215} — value는 graph: true 일 때만
    scale: 0.001            # 기대값에 곱한다 (표 mV → 측정 V). 없으면 1
    compare: le             # eq | le | ge
    tol_pct: 5              # eq: |측정-기대| ≤ 기대의 5%. le/ge: 그만큼 여유를 준다
    official_deck: checks/dropout_official.cir   # 선택. 공식 모델로 같은 측정
```

- 회로 틀: 일반 ngspice 파일에 자리표시 `{MODEL}`(도구가 `../model.lib`로 바꿈), `{PARAMS}`(고른 코너의 `이름=값 …`), `{vars의 이름}`. 예: `.include {MODEL}` / `X1 in 0 en out TLV75533PDQNR_DS {PARAMS}`. `official_deck`에서는 `{MODEL}`이 공식 모델 파일 이름이다.
- `check`의 동작:
  1. `lint` 문제가 있으면 실행하지 않고 `ok: False`, `problems`에 그 목록.
  2. `checks.yaml`이 없거나 `checks`가 비었거나 `behavior` 항목이 0개면 `ok: False`, `problems`에 이유.
  3. 항목마다: `work/<id>/` 폴더를 새로 만든다(있으면 `work/<id>_2`, `_3` …). 그 안에 `model.lib` 복사본과, 틀의 자리표시를 바꾼 `deck.cir`를 쓰고 `run(deck, work/<id>/out)`. `spice_run.run`은 출력 폴더가 비어 있어야 하고(`.spiceinit`만 허용) 그 폴더를 작업 폴더로 삼으므로 `{MODEL}`은 `../model.lib`로 바뀐다. 모델의 `spiceinit`이 있으면 `out/.spiceinit`에 쓴다. `run`은 로그 말고 파일이 하나도 안 생기면 실패("산출물 없음")로 보므로, 회로 틀은 측정값을 로그에 `이름 = 값`으로 남기면서 파일도 하나 이상 써야 한다. 그 방법(`.control` 안의 `meas`와 `write` 등)은 `test_real_ngspice_divider`로 확정하고 README에 틀 예시로 적는다.
  4. 결과 `status`: `run`의 `ok`가 거짓이거나 로그에서 `measure` 값을 못 찾으면 `error`(`detail`에 `errors` 또는 "측정값 없음"). 값을 찾으면 기대값과 비교해 `match` | `mismatch`. `results` 항목: `{id, kind, graph, status, measured, expected, compare, tol_pct, dir}`.
  5. `ok`는 모든 항목이 `match`일 때만 참(`input` 항목의 `mismatch`·`error`도 실패다 — 잘못 옮겼거나 핀이 틀렸다는 뜻).
  6. `write=True`면 `model.yaml`의 `check`에 `{result: pass|fail, date, behavior: {total, match}, input: {total, match}, sha256: {<ds 기준 상대 경로>: <해시>}}`를 쓴다. 해시 대상: `extract.yaml`, `model.lib`, `checks.yaml`, `checks/` 아래 모든 파일, 그리고 `model.yaml`에서 `check` 키를 뺀 내용을 `yaml.safe_dump(sort_keys=True)`한 것(키 이름 `model.yaml#body`). 파일 해시는 줄 끝을 `\n`으로 맞춘 뒤 계산한다(git이 다른 PC에서 줄 끝을 바꿔도 `stale`이 되지 않게). 시험 `test_stale_after_model_edit`에 "`model.lib`의 줄 끝만 `\r\n`으로 바꾸면 그대로 `pass`"를 더한다.
- `status`: `check`가 `None`이면 `none`. 해시를 다시 계산해 기록과 하나라도 다르거나 파일 목록이 다르면 `stale`. 같으면 `result` 값.
- `crosscheck`: `find_model(mpn, root, kind="official")`가 `None`이거나 그 파일이 없으면 `skipped: "공식 모델 없음"`. `official_deck`이 있는 항목만, 데이터시트 모델(`corner: "typ"`)과 공식 모델로 각각 돌려 `diff_pct = (ds-official)/official*100`. 공식 모델 파일과 그 `spiceinit`을 실행 폴더에 복사·기록한다. 한쪽이 `error`면 그 항목은 `diff_pct: None`과 `detail`.

- [ ] **Step 1: 실패하는 시험** — `scripts/test_spice_model.py`에 가짜 실행기 `fake_run(values)`를 둔다: `deck.cir`를 읽어 `checks.yaml`의 `measure` 이름에 대해 `{"ok": True, "errors": [], "log": "vdo = 2.0e-01\n", "outputs": []}` 같은 결과를 돌려주는 함수(값은 시험이 정한다). 시험:
  - `test_corner_pick`: `corner(m, "max")`, `corner(m, {"RDO": "max"})`(나머지 typ), 고른 칸이 null이면 typ, typ도 없으면 `ValueError`
  - `test_check_pass_writes_record`: behavior 1개 + input 1개 모두 match → `ok`, `status(d) == "pass"`, `model.yaml`의 `check.result == "pass"`, `check.behavior == {"total": 1, "match": 1}`
  - `test_check_mismatch`: 측정값이 기대를 벗어남 → `ok` 거짓, 그 항목 `status == "mismatch"`, `status(d) == "fail"`
  - `test_run_error_is_not_mismatch`: 가짜 실행기가 `ok: False, errors: ["로그 오류: singular matrix"]` → 그 항목 `status == "error"`
  - `test_measure_missing_is_error`: 로그에 측정 줄이 없음 → `error`, `detail`에 "측정값 없음"
  - `test_no_behavior_checks_fails`: `input` 항목만 → `ok` 거짓, `problems`에 `behavior`
  - `test_lint_problem_blocks_check`: lint 문제가 있는 모델 → 실행기가 한 번도 불리지 않음(호출 수 0), `ok` 거짓
  - `test_stale_after_model_edit`: 통과 뒤 `model.lib`에 한 글자 추가 → `status(d) == "stale"`. `checks/x.cir` 수정, `extract.yaml` 수정, `model.yaml`의 `limits` 수정 각각 `stale`. `model.yaml`의 `check.date`만 바꾸면 그대로 `pass`
  - `test_status_none`: 검수 전 → `"none"`
  - `test_le_ge_tolerance`: `compare: le, tol_pct: 5`, 기대 0.215 → 측정 0.22는 match, 0.23은 mismatch
  - `test_scale_applied`: `expect` 줄 값 215, `scale: 0.001`, 측정 0.215, `eq` → match
  - `test_value_expect_requires_graph`: `expect: {value: …}`인데 `graph: false` → `problems`에 문제, 실행 안 함
  - `test_params_and_vars_substituted`: 가짜 실행기가 받은 `deck.cir` 글에 `RDO=0.65`와 `0.5`가 있고 `{`가 남아 있지 않다. `.include ../model.lib`(절대 경로 아님)
  - `test_work_dir_not_reused`: 같은 `work`로 두 번 `check` → 두 번째는 `<id>_2`
  - `test_crosscheck_skipped_without_official`: 임시 root에 공식 모델 없음 → `skipped == "공식 모델 없음"`, 결과 빈 목록
  - `test_crosscheck_diff`: 임시 root에 공식 모델 등록(`spice_run.register_model`), 가짜 실행기가 ds 0.20, official 0.25 → `diff_pct == -20.0`
  - `test_real_ngspice_divider`(ngspice 있을 때만): 저항 분압 서브서킷 모델(파라미터 `R1`, `R2` — 추출 줄 `r1`, `r2`)과 behavior 항목 1개(입력 3.3V일 때 출력 전압, 기대값은 추출 줄 `vout_3v3`의 `typ` 1.65, `eq`, `tol_pct: 1`)를 만들어 실제 `spice_run.run`으로 `check` → `ok`. 공백이 든 폴더 이름(`"a b"`) 아래에서 돈다.
  - `test_cli_check_status`: `check` 종료 코드와 `status` 출력
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_spice_model` → 새 시험 ERROR/FAIL.
- [ ] **Step 3: 구현** — `corner`, `check`, `status`, `crosscheck`, CLI 하위 명령. 측정값 찾기: 로그에서 `^\s*<measure>\s*=\s*([-+0-9.eE]+)`(대소문자 무시)의 마지막 것.
- [ ] **Step 4: 통과 확인** — `python -m unittest scripts.test_spice_model` → `OK` (12 + 18 = 30개). `python -m unittest scripts.test_spice_run` → `OK`.
- [ ] **Step 5: README** — `checks.yaml` 형식, 회로 틀의 자리표시, `check`/`status`/`crosscheck`의 뜻, "`check` 기록은 도구만 쓴다. `status`가 `pass`가 아닌 모델은 회로 증명에 쓰지 않는다".
- [ ] **Step 6: Commit** — `git commit -m "spice_model: 검수(check)·상태(status)·공식 모델 교차 확인" -- scripts/spice_model.py scripts/test_spice_model.py shared/spice/README.md`

### Task 4: 부품 하나로 끝까지 — TLV75533PDQNR

이 Task가 설계의 성패를 가른다(설계 7장 1번, 9장). 목표는 "통과시키는 것"이 아니라 **데이터시트 표만으로 어디까지 되는지를 사실대로 적는 것**이다. 안 되는 것을 되는 것처럼 맞추지 않는다.

**Files:**
- Create: `shared/spice/TLV75533PDQNR/ds/extract.yaml`, `model.lib`, `model.yaml`, `checks.yaml`, `checks/*.cir`
- Create: `docs/evaluations/2026-12-15_ds-model-trial.md`
- Modify: `docs/HANDOFF.md`

**Interfaces:**
- Consumes: Task 1~3의 CLI. 데이터시트 PDF(Global Constraints의 경로, 읽기만). 공식 모델 `shared/spice/TLV75533PDQNR/TLV75533P_TRANS.lib`(이 PC에만 있음, `spiceinit`은 `set ngbehavior=ps`).

- [ ] **Step 1: 추출** — PDF의 Absolute Maximum Ratings, Recommended Operating Conditions, Thermal Information, Electrical Characteristics, Pin Functions 표를 **빠짐없이** `extract.yaml`의 `rows`로 옮긴다(같은 항목이 조건별로 여러 줄이면 줄마다). 3.3V 고정 출력 품번(`TLV75533P`)에 해당하는 줄만이 아니라 표 전체를 옮기되, 다른 출력 전압 전용 줄은 `conditions`에 그렇게 적는다. `page`는 PDF 쪽 번호. 모델이 쓸 그래프(드롭아웃 대 부하 전류, 전류 제한 등 있는 것)만 `curves`로. 문서 번호·개정은 PDF 머리말에서 읽는다.
- [ ] **Step 2: 모델** — 추출한 값만으로 `model.lib`(핀: 데이터시트 핀 표 순서)와 `model.yaml`. 담을 동작(표·그림에 있는 것만): 출력 전압과 정확도, 드롭아웃(부하 전류에 따라), 전류 제한(있으면 폴드백 모양), 대기 전류와 셧다운 전류, EN 문턱(상승·하강), 출력 방전 저항(`P` 품번의 능동 방전), 켜짐 시간(표에 있으면). 담지 못한 것은 `limits`에 이유와 함께.
- [ ] **Step 3: 검수 항목** — 모델이 쓴 추출 줄마다 항목을 만든다. `input`/`behavior`를 정직하게 나눈다. behavior 후보: 부하 전류 2점 이상에서의 드롭아웃, 전류 제한에 걸린 출력 전류, EN 상승·하강 문턱에서의 켜짐·꺼짐, 셧다운 때 출력 방전 시정수, 최악 코너(출력 정확도 최소 + 드롭아웃 최대)에서 입력 최소일 때 출력 전압. 공식 모델로 같은 측정을 할 수 있는 항목에는 `official_deck`.
- [ ] **Step 4: 도구 실행** — 하나씩: `python scripts/spice_model.py lint shared/spice/TLV75533PDQNR/ds` → `정상`. `python scripts/spice_model.py check shared/spice/TLV75533PDQNR/ds --work <scratch>/tlv_check`. `python scripts/spice_model.py crosscheck shared/spice/TLV75533PDQNR/ds --work <scratch>/tlv_cross`. `python scripts/spice_model.py status shared/spice/TLV75533PDQNR/ds`. 결과를 그대로 기록한다. `mismatch`가 나오면 모델이 틀렸는지 데이터시트 읽기가 틀렸는지 원인을 찾아 고치되, **기대값이나 허용 오차를 결과에 맞춰 바꾸지 않는다**(바꿨으면 무엇을 왜 바꿨는지 적는다). 수렴하지 않는 항목은 그대로 `error`로 두고 적는다.
- [ ] **Step 5: 직접 대조** — `extract.yaml`에서 10줄을 골라(Electrical Characteristics에서 6줄 이상, 모델이 쓴 줄 포함) PDF의 그 쪽을 다시 열어 값·조건·단위·쪽 번호가 맞는지 대조하고 표로 적는다.
- [ ] **Step 6: 평가 문서** — `docs/evaluations/2026-12-15_ds-model-trial.md`:
  - 추출한 줄 수(표별), 걸린 시간.
  - 모델이 담은 동작 / 담지 못한 동작(`limits`)과 이유.
  - 검수 결과 표: 항목, 종류(input/behavior/graph), 코너, 기대, 측정, 판정.
  - 교차 확인 표: 항목, 데이터시트 모델, 공식 모델, 차이 %. 차이가 큰 항목의 해석(어느 쪽이 데이터시트와 맞는가).
  - 직접 대조 10줄.
  - **판단**: 이 방식으로 회로 증명에 쓸 수 있는 항목 분류(설계 5.2의 아홉 분류 중 이 모델로 판정 가능한 것 / 불가능한 것), 과도 항목(켜짐·돌입)을 믿을 수 있는 정도, 부품 하나에 드는 일의 양, 설계를 바꿔야 할 점.
- [ ] **Step 7: HANDOFF** — 1-2 항목에 한 일·결과·다음 할 일(설계 7장 2번: 부품 에이전트 확장, 브랜치 `parts-core`).
- [ ] **Step 8: Commit** — `git add shared/spice/TLV75533PDQNR/ds docs/evaluations/2026-12-15_ds-model-trial.md docs/HANDOFF.md && git commit -m "데이터시트 모델 시험: TLV75533PDQNR 추출·모델·검수·교차 확인"`. 커밋 전에 `git status --short`로 제조사 모델 파일·PDF가 들어가지 않았는지 확인한다.
