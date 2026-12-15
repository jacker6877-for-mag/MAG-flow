# SPICE 모델 공용 폴더

한 번 찾은 SPICE 모델을 등록해 두고 다시 쓴다. 등록·조회는 `scripts/spice_run.py`로 한다.

## 형식
`shared/spice/<mpn>/` 폴더 하나가 모델 하나다.
- 모델 파일(`.lib` 등): 원본 그대로 복사한 것. **git에는 넣지 않는다**(재배포 조건이 불확실, `.gitignore`). 다른 PC에서는 `source.yaml`의 `url`에서 받아 같은 이름으로 이 폴더에 둔다
- `source.yaml`:
  - `mpn`: 부품 번호
  - `file`: 모델 파일 이름
  - `url`: 모델을 받은 주소 (제조사 공식 페이지)
  - `official`: 제조사가 낸 공식 모델이면 true, 직접 만들었거나 제3자 모델이면 false (비공식은 결과 보고에 그렇게 밝힌다)
  - `fetched`: 등록한 날
  - `spiceinit`: 이 모델에 필요한 ngspice 초기 설정 한 줄 (없으면 빈 문자열)
  - `check`: 모델·출처를 어디까지 확인했는지 적는 자리 (확인 안 했으면 null)

### 데이터시트로 직접 만든 모델 (`ds/`)
직접 만든 모델은 `ds/`에만 둔다. 이 폴더는 git에 넣는다(데이터시트 PDF·그림은 넣지 않는다).
```
shared/spice/<mpn>/
  source.yaml            제조사 모델의 출처 (없을 수 있음)
  <제조사 모델 파일>      git 제외
  ds/                    데이터시트로 직접 만든 모델 — git에 넣는다
    extract.yaml         데이터시트 전기 표 추출 (값마다 쪽 번호)
    model.lib            ngspice 서브서킷
    model.yaml           핀·파라미터·한계·검수 결과
    checks.yaml          검수 항목
    checks/<id>.cir      검수 회로 틀
```
#### `extract.yaml` — 데이터시트 표에서 옮긴 값
```yaml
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

#### `model.yaml` — 서브서킷 설명
```yaml
mpn: TLV75533PDQNR
subckt: TLV75533PDQNR_DS
file: model.lib
pins: [{name: IN, number: 4}, {name: GND, number: 2}, {name: EN, number: 3}, {name: OUT, number: 1}]   # .subckt의 핀 순서
params:
  VOUT_NOM: {rows: [vout_nom], typ: 3.3, unit: V}
  VOUT_ACC: {rows: [vout_acc], min: -1.5, max: 1.5, unit: "%"}
  RDO:      {rows: [vdo_500], derive: "VDO(500mA)/0.5A", min: null, typ: 0.43, max: 0.65, unit: ohm}
spiceinit: ""
limits:                   # 모델이 담지 못하는 것. on_mismatch.kind: known_limit이 id로 가리킨다
  - {id: loop, text: "루프 안정성 — 내부 보상 미공개"}
check: null               # spice_model.py check만 쓴다
```

#### `lint` — `python scripts/spice_model.py lint <ds 폴더>`
문제를 한 줄씩 출력하고, 없으면 `정상`. 종료 코드 0 정상, 1 문제 있음, 2 폴더·파일을 못 읽음.
1. `extract.yaml`·`model.yaml`·`model.lib` 중 없는 파일 (`checks.yaml`이 없는 것은 문제가 아니다).
2. `extract`: `mpn`·`datasheet.doc`·`datasheet.file` 없음, `rows` 비었음, `id` 중복·누락(`curves`와도), `table`이 다섯 값이 아님, `page`가 1 이상의 정수가 아님, `unit` 빈칸(단위 없는 값은 `"-"`), `min`·`typ`·`max`가 모두 `null`이거나 숫자가 아님(NaN·±inf·`bool` 포함), `curves.points`가 숫자 쌍 2개 이상이 아님.
3. `model`: `mpn`이 `extract`와 다름, `subckt` 없음, `file`이 `model.lib`가 아님, `pins` 빔.
4. `params` 각 항목: `rows`가 비었거나 `extract`에 없는 id, `min`·`typ`·`max`가 모두 없거나 유한한 숫자가 아님, 이름이 대소문자만 다르게 중복. `derive`가 없으면 `rows`는 표 줄 하나여야 하고 `null`이 아닌 값은 그 줄의 같은 칸과 같아야 한다(`abs(a-b) <= 1e-9*max(1,abs(b))`). `derive`가 있으면 비어 있지 않은 문자열이어야 한다(값은 대조하지 않는다).
5. `model.lib`: `.subckt <subckt>` 줄이 없음, 핀 개수가 `pins`와 다름, `params:` 뒤의 `이름=`이 `model.yaml`의 `params`와 일치하지 않음(양쪽 모두, 대소문자 구분 없음, `+` 이어짐 줄 포함, `;` 뒤 주석은 선언이 아님). 또 `.subckt` 줄의 기본값(`NAME=값`)은 `float()`로 읽히는 평범한 숫자(식·중괄호·SI 접미사 불가)여야 하고, `typ`와 같아야 한다(`typ`가 없으면 `min` 또는 `max`와 같음, 같은 허용 오차).
6. `limits` 키가 없거나 목록이 아님 (빈 목록은 허용). 항목마다 `{id, text}`(둘 다 비어 있지 않은 문자열), `id`는 유일.

lint는 `model.lib` 본문에 직접 쓴 숫자를 검사하지 않는다. 모델 검수자는 본문을 읽고, 0·1이나 명시한 수렴 보조값이 아닌 모든 숫자가 선언된 파라미터를 통해서만 들어오는지 확인해야 한다.

#### `checks.yaml` — 검수 항목
```yaml
excluded:                   # 없어도 됨. 필수 항목을 만들지 않는 대상과 사유
  - {param: RDO, corner: min, reason: "표에 최소 값이 없음"}     # param+corner 또는 curve
  - {curve: fig_5_22_fall, reason: "…"}
checks:
  - id: vout_worst
    class: rail             # 필수. rating|rail|startup|threshold|protection|setting|budget|power|signal
    kind: behavior          # input | behavior
    deck: checks/vout.cir
    corner: {VOUT_ACC: min, RDO: max}   # 또는 "typ" | "min" | "max"
    vars: {VIN: 3.538, ILOAD: 0.5}      # 회로 틀의 {VIN}·{ILOAD} 자리에 들어간다
    measure: vout           # 로그의 "vout = <숫자>" 줄
    expect:                 # 셋 중 하나
      formula: "min(VNOM*(1+ACC/100) - LR*IOUT, VIN - RDO*IOUT)"
      rows: {ACC: {row: vout_acc_1v, col: min}, LR: {row: loadreg_dqn, col: typ}, RDO: {param: RDO, corner: max}}
      consts: {VNOM: 3.3, VIN: 3.538, IOUT: 0.5}
    #  {row: <표 줄 id>, col: min|typ|max}
    #  {curve: <곡선 id>, value: <그 곡선 points에서 읽은 값>}
    scale: 1                # 기대값에 곱한다 (표 mV → 측정 V면 0.001). 없으면 1
    compare: le             # eq | le | ge
    band_pct: 5             # le·ge에만, 필수, > 0. eq는 tol_pct
    on_mismatch:            # 없어도 됨. 어긋날 것을 실행 전에 아는 경우의 성격
      kind: ds_conflict     # ds_conflict | undefined_spec | known_limit
      row: isc_typ
      col: typ              # expect가 {row, col}이 아닐 때 ds_conflict에 필수 (비교할 표 칸)
      curve: fig_5_26
      curve_value: 0.303
    official_deck: checks/vout_official.cir   # 선택. 공식 모델로 같은 측정
```
- `class`: 무엇을 증명하는 항목인지. 결과는 분류별로 모으고, 분류 하나의 실패가 다른 분류의 통과를 막지 않는다.
- `kind`: `input`은 표의 숫자를 그대로 넣은 값이 맞게 들어갔는지(증명으로 세지 않음), `behavior`는 여러 값이 얽힌 동작(검수의 본체). behavior 일치가 0개인 분류는 `input_only`다.
- `id`는 파일 안에서 유일하고 폴더 이름으로 쓸 수 있는 글자(`영숫자 _ . -`)만.
- `corner`: 고른 칸이 `null`인 파라미터는 `typ`를 쓴다. `typ`도 없으면 문제로 보고하고 실행하지 않는다. dict에 없는 파라미터는 `typ`.
- `expect`:
  - `{row, col}`: `extract.yaml`의 표 줄 id와 `min|typ|max` 중 값이 있는 칸.
  - `{curve, value}`: 그래프에서 읽은 값. `curve`는 `extract.yaml`의 곡선 id. (옛 `graph` 키는 없앴다 — 있으면 "graph는 expect.curve로 바꿀 것".)
  - `{formula, rows, consts}`: 여러 표 값으로 계산한 기대값. 식의 이름은 `rows`·`consts`에서만(대소문자 구분). `rows`의 값은 `{row, col}`(표 칸) 또는 `{param, corner}`(그 코너에서의 파라미터 값, 빈 칸이면 `typ`). 허용 문법은 숫자, 이름, `+ - * / **`, 단항 `-`, 괄호, 함수 `min max abs`뿐이고 그 밖(속성, 첨자, 다른 호출, 문자열, 비교 등)은 형식 문제다. `consts`의 이름이 `vars`에도 있으면 같은 숫자여야 한다(식과 회로가 다른 조건을 쓰는 것을 막는다).
- 비교 (`e` = 기대값 × `scale`, `m` = 측정값):
  - `eq`: `|m - e| ≤ |e| × tol_pct/100`.
  - `le`: `e - |e|×band_pct/100 ≤ m ≤ e + |e|×0.1/100`. `ge`: `e - |e|×0.1/100 ≤ m ≤ e + |e|×band_pct/100`. 한계 쪽 고정 폭 0.1%는 `LIMIT_TOL_PCT`. 반대쪽도 막으므로 기대의 2%처럼 엉뚱한 값은 한계 안이어도 불일치다.
  - `tol_pct`는 `eq`에만, `band_pct`는 `le`·`ge`에만 쓴다(반대로 쓰면 형식 문제).
- `on_mismatch` 근거: `ds_conflict`는 `row`(표 줄 id)·`curve`(곡선 id)·`curve_value`(숫자), `undefined_spec`은 `row`·`note`, `known_limit`은 `limit`(`model.yaml` `limits`의 id). 근거가 없으면 형식 문제.
- `scale`은 0보다 큰 유한한 숫자(음수면 le/ge가 뒤집힌다). `vars`는 `이름: 숫자 또는 문자열` 매핑(목록·dict·bool 불가).
- `deck`·`official_deck`은 `checks/` 아래 상대 경로만(절대 경로, `..`, 다른 폴더 불가). `checks/` 밖의 틀은 해시에 들지 않아 검수 뒤에 고쳐도 알 수 없기 때문이다.
- 항목 하나라도 형식이 틀리면(위 규칙, 틀 규칙, `deck` 파일 없음 등) 아무것도 실행하지 않는다.

**필수 항목 규칙** (`check` 실행 전 검사. 어기면 실행하지 않고 종료 1, `model.yaml`은 그대로)
- `model.yaml` 파라미터 가운데 `min`이 있는 것마다(값이 `typ`와 같아도) 그 파라미터를 `min` 코너로 두는 항목이 1개 이상 — `corner: min` 또는 `corner: {그 파라미터: min}`. `max`도 같다. 없으면 `excluded`에 `{param, corner, reason}`.
- 파라미터의 `rows`가 가리키는 곡선 id마다 `expect.curve`가 그 id인 항목이 1개 이상. 없으면 `excluded`에 `{curve, reason}`.
- `excluded`의 `reason`은 비어 있지 않은 문자열, 대상은 위 필수 대상이어야 하고, 이미 항목이 있는 대상을 제외로 적으면 문제다. 문제 문구: `필수 항목 없음: RDO max`, `필수 항목 없음: 곡선 fig_5_26`.
- 한계: 항목을 `excluded`로 옮기면 실행은 되지만 사유와 개수가 기록에 남는다. 사유의 옳고 그름은 사람이 본다.

#### 회로 틀 (`checks/*.cir`)
일반 ngspice 파일에 자리표시 세 가지를 쓴다. `{MODEL}`과 `{PARAMS}`는 **반드시** 있어야 하고(`official_deck`도 같음), `.include`·`.inc`·`.lib` 줄(대소문자 무시)은 `{MODEL}`만 가리켜야 한다 — 없으면 ngspice가 서브서킷 기본값(typ)으로 조용히 돌아 최악 코너 항목이 typ로 통과하거나 다른 모델을 읽기 때문이다. 이 셋 말고 다른 중괄호(`{R1*2}` 같은 ngspice 식)는 건드리지 않는다.
- `{MODEL}` → `../model.lib`. 도구가 `work/<id>/`에 `model.lib`를 복사하고 `work/<id>/out/`에서 ngspice를 돌리므로 상대 경로다(저장소 경로의 공백 문제를 피한다. 절대 경로를 쓰지 않는다).
- `{PARAMS}` → 고른 코너의 `이름=값 …` (예: `VOUT_NOM=3.3 VOUT_ACC=0 RDO=0.65`). X 줄 끝에 둔다. ngspice 47에서 `X1 … SUB R1=3000`과 `X1 … SUB params: R1=3000` 둘 다 동작함을 확인했다.
- `{vars의 이름}` → 그 값. `vars`에 있는데 틀에 그 자리가 없으면 그 항목은 `error`. 반대로 틀에 자리가 있는데 `vars`에 없으면 ngspice가 정의 안 된 파라미터로 실패해 `error`가 된다.

틀은 측정값을 로그에 `이름 = 값`으로 남기고, 파일도 하나 이상 써야 한다(`spice_run.run`은 산출물이 없으면 실패로 본다). 실제 ngspice 47로 확인한 형태:
```
* 분압 검수 (DC)
.include {MODEL}
V1 in 0 dc {VIN}
X1 in 0 out DIV_DS {PARAMS}
.control
op
let vout = v(out)
print vout           ; 로그에 "vout = 1.650000e+00"
wrdata out.txt v(out) ; 산출물 파일
.endc
.end
```
과도 해석은 `.control` 안에서 `tran 1u 20u` / `meas tran vfin find v(out) at=15u`(로그에 `vfin = 1.65000e+00`) / `write out.raw`. 측정 이름은 `checks.yaml`의 `measure`와 같게 쓴다. 도구는 로그에서 `^\s*<measure>\s*=\s*<숫자>`(대소문자 무시)의 마지막 것을 읽는다.

#### `check` — `python scripts/spice_model.py check <ds 폴더> --work <폴더>`
1. `--work` 폴더가 ds 폴더 안이거나(해시 대상을 더럽힘, CLI 종료 코드 2), `lint` 문제가 있거나, `checks.yaml`이 없거나 비었거나, 형식 문제나 필수 항목 문제가 있으면 실행하지 않고 실패(`problems`에 이유).
2. 항목마다 `work/<id>/`(있으면 `<id>_2`, `_3` …)에 `model.lib` 복사본과 자리표시를 바꾼 `deck.cir`를 쓰고 `work/<id>/out/`에서 실행한다. 모델의 `spiceinit`이 있으면 `out/.spiceinit`.
3. 항목 결과 `status`:

   | status | 뜻 |
   |---|---|
   | `match` | 비교 기준 안 (`on_mismatch` 선언이 있어도 맞으면 `match`) |
   | `mismatch` | 모델 오류. 어긋났고 선언이 없거나, `ds_conflict` 조건이 안 됨 |
   | `ds_conflict` | 데이터시트끼리 불일치. 선언했고, `row`의 칸(expect가 `{row, col}`이면 그 `col`, 아니면 `on_mismatch.col`)과 `curve_value`가 서로 `tol_pct`(없으면 `band_pct`) 밖으로 다르고, 측정값이 둘 중 하나와 `eq` 기준으로 맞을 때만. 둘 다 `scale`을 곱해 비교한다 |
   | `undefined_spec` | 선언했고 어긋남. 표 값의 조건이 정의되지 않음(`note`) |
   | `known_limit` | 선언했고 어긋남. 모델이 담지 못하는 것(`limits`의 id) |
   | `error` | ngspice 실패·수렴 실패·측정값 없음 (`detail`에 이유) |

   ngspice가 DC 동작점 수렴에 실패하면 `gmin/source stepping failed` 뒤 `Transient op`로 넘어가 틀린 값을 내고도 정상 종료하므로, 로그 줄 머리에 `Warning: source stepping failed` 또는 `Note: Transient op started`(대소문자 무시)가 있으면 측정값과 상관없이 `error`(`DC 수렴 실패(로그: …)`)다. `crosscheck`도 같다.
4. 분류 `status` (위에서부터 먼저 맞는 것):

   | 분류 status | 조건 |
   |---|---|
   | `fail` | `mismatch` 또는 `error` ≥ 1 (`input` 항목도 — 값을 잘못 옮겼거나 핀이 틀렸다는 뜻) |
   | `limited` | `known_limit` ≥ 1 |
   | `input_only` | behavior `match`가 0개 |
   | `pass` | 그 밖. `ds_conflict`·`undefined_spec`은 막지 않고 개수로 남는다 |

   항목이 없는 분류는 적지 않는다. `result`는 `fail` 분류가 하나라도 있으면 `fail`, 아니면 `pass`.
5. `model.yaml`의 `check`에 쓴다:
   ```yaml
   check:
     date: 'YYYY-MM-DD'
     result: pass
     classes:
       rail: {status: pass, behavior: {total: 2, match: 2}, input: {total: 6, match: 6}, ds_conflict: 0, undefined_spec: 0, known_limit: 0, mismatch: 0, error: 0}
     excluded: 2              # checks.yaml excluded 개수
     sha256: {...}
   ```
   해시 대상은 `extract.yaml`, `model.lib`, `checks.yaml`, `checks/` 아래 모든 파일(줄 끝은 `\n`으로 맞춰 계산), `model.yaml`에서 `check`를 뺀 내용(`model.yaml#body`), 그리고 기록의 `result`·`classes`·`excluded`(`check#summary`). `model.yaml`은 PyYAML로 다시 쓰므로 **주석은 사라진다**(값과 키 순서는 유지).
6. 출력: 항목마다 `id class kind status measured expected detail`, 이어서 분류별 한 줄(`rail: pass (behavior 2/2, input 6/6, ds_conflict 0 …)`), 끝에 `결과: …, 제외 N개`. 형식 문제는 `문제: …`. 종료 코드 0은 `result: pass`이고 `pass` 분류가 1개 이상일 때, 1은 그 밖, 2는 폴더·파일을 못 읽음.

**`check` 기록은 도구만 쓴다. 손으로 고치지 않는다. `status`가 `pass`가 아닌 모델은 회로 증명에 쓰지 않는다.**

#### `status` — `python scripts/spice_model.py status <ds 폴더> [--class rail,threshold]`
첫 줄에 전체 상태, 이어서 분류마다 `분류: 상태` 한 줄. 함수는 `status(ds_dir, classes=None) -> {"status": …, "classes": {분류: 상태}}`.
- 전체 상태: `none`(model.yaml을 읽을 수 있고 검수 기록 없음) | `pass` | `fail` | `stale`(기록 뒤에 위 해시 대상 중 하나라도 바뀜 — `model.lib` 한 글자, 회로 틀 추가·삭제·수정, `tol_pct`·`band_pct`, `limits`, 기록의 판정·분류·개수 수정 등 — 또는 model.yaml·기록을 읽을 수 없거나 기록의 분류 상태가 개수와 맞지 않음).
- `--class`를 주면 그 분류가 **모두 `pass`**일 때만 전체 `pass`다. 기록에 없는 분류는 `none`으로 보고 미통과. 예: 과도 분류가 `limited`여도 `--class rail`은 레일 분류만 보고 `pass`일 수 있다.
- `--class`가 없으면 `fail` 분류가 없고 `pass` 분류가 1개 이상일 때 `pass`.
- 해시를 다시 계산해 기록 전체를 위조하는 것은 비밀 키 없이는 막을 수 없다(이 장치는 실수·부분 수정을 잡는다). `check.date`만 바꾸거나 줄 끝만 바뀐 것은 `stale`이 아니다. 종료 코드 전체 `pass`면 0, 아니면 1.

#### `crosscheck` — `python scripts/spice_model.py crosscheck <ds 폴더> --work <폴더>`
`official_deck`이 있는 항목만, 데이터시트 모델(모든 파라미터 `typ`)과 공식 모델(`spice_run.py register`로 등록한 `source.yaml`)로 각각 돌려 `diff_pct = (ds-official)/official*100`을 표로 출력한다.
- 항목마다 `official_status`: 공식 모델 측정값을 그 항목의 `expect`·`compare`(`on_mismatch`는 보지 않음)와 비교한 `match` | `mismatch` | `error`. `mismatch`인 항목 id는 반환값 `official_mismatch`와 출력 끝 줄 `공식 모델 쪽 불일치: …`에 모인다 — 공식 모델도 데이터시트와 어긋난다는 뜻이라, 데이터시트 모델의 같은 불일치를 판단할 때 참고한다.
- `official_deck`에서 `{MODEL}`은 `../<공식 모델 파일 이름>`(그 파일을 실행 폴더에 복사), `{PARAMS}`는 빈 글자, `vars`는 같게 들어간다. 공식 모델의 `spiceinit`은 `out/.spiceinit`에 쓴다. 실행 폴더는 `work/<id>_ds/`, `work/<id>_official/`.
- 항목 형식은 `check`와 같은 규칙으로 검사하고, 문제가 있으면 실행하지 않고 `problems`(출력 `문제: …`)로 낸다.
- 공식 모델이 없거나 파일이 없으면 `건너뜀: 공식 모델 없음`. 한쪽이 실패하면 그 항목 `diff_pct`는 비고 `detail`에 이유.
- 참고용이다. 검수(`check`) 결과와 `status`에 영향을 주지 않고, 종료 코드는 항상 0(못 읽거나 `--work`가 ds 폴더 안이면 2).

## 명령
- 등록: `python scripts/spice_run.py register --mpn <mpn> --file <모델> --url <주소> [--official] [--spiceinit "<한 줄>"]`
- 조회: `python scripts/spice_run.py find <mpn> [--kind official|datasheet]` (기본 `official`, 없으면 종료 코드 1). `datasheet`는 `ds/model.yaml` 내용에 `path`(`ds/model.lib`)와 `dir`(`ds` 폴더)을 더해 돌려준다.

## 실행과 .spiceinit
`python scripts/spice_run.py run <deck> -o <out_dir> [--spiceinit "<한 줄>"]`
- `out_dir`는 비어 있어야 한다(`.spiceinit`만 있는 것은 빈 것으로 본다). 예전 결과를 성공으로 오인하지 않기 위해서다.
- ngspice는 작업 폴더의 `.spiceinit`을 읽는다. 작업 폴더가 `out_dir`이므로 모델의 `spiceinit`은 `out_dir/.spiceinit`에 써야 하고, `--spiceinit` 옵션이 실행 전에 대신 써 준다.
- `ok: true`는 종료 코드 0, 로그에 오류 낱말 없음, 산출물 파일 있음을 모두 만족할 때만이다.
