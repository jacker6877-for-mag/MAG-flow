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
limits:
  - "루프 안정성 — 내부 보상 미공개"
check: null               # spice_model.py check만 쓴다
```

#### `lint` — `python scripts/spice_model.py lint <ds 폴더>`
문제를 한 줄씩 출력하고, 없으면 `정상`. 종료 코드 0 정상, 1 문제 있음, 2 폴더·파일을 못 읽음.
1. `extract.yaml`·`model.yaml`·`model.lib` 중 없는 파일 (`checks.yaml`이 없는 것은 문제가 아니다).
2. `extract`: `mpn`·`datasheet.doc`·`datasheet.file` 없음, `rows` 비었음, `id` 중복·누락(`curves`와도), `table`이 다섯 값이 아님, `page`가 1 이상의 정수가 아님, `unit` 빈칸(단위 없는 값은 `"-"`), `min`·`typ`·`max`가 모두 `null`이거나 숫자가 아님(NaN·±inf·`bool` 포함), `curves.points`가 숫자 쌍 2개 이상이 아님.
3. `model`: `mpn`이 `extract`와 다름, `subckt` 없음, `file`이 `model.lib`가 아님, `pins` 빔.
4. `params` 각 항목: `rows`가 비었거나 `extract`에 없는 id, `min`·`typ`·`max`가 모두 없거나 유한한 숫자가 아님, 이름이 대소문자만 다르게 중복. `derive`가 없으면 `rows`는 표 줄 하나여야 하고 `null`이 아닌 값은 그 줄의 같은 칸과 같아야 한다(`abs(a-b) <= 1e-9*max(1,abs(b))`). `derive`가 있으면 비어 있지 않은 문자열이어야 한다(값은 대조하지 않는다).
5. `model.lib`: `.subckt <subckt>` 줄이 없음, 핀 개수가 `pins`와 다름, `params:` 뒤의 `이름=`이 `model.yaml`의 `params`와 일치하지 않음(양쪽 모두, 대소문자 구분 없음, `+` 이어짐 줄 포함, `;` 뒤 주석은 선언이 아님). 또 `.subckt` 줄의 기본값(`NAME=값`)은 `float()`로 읽히는 평범한 숫자(식·중괄호·SI 접미사 불가)여야 하고, `typ`와 같아야 한다(`typ`가 없으면 `min` 또는 `max`와 같음, 같은 허용 오차).
6. `limits` 키가 없거나 목록이 아님 (빈 목록은 허용).

lint는 `model.lib` 본문에 직접 쓴 숫자를 검사하지 않는다. 모델 검수자는 본문을 읽고, 0·1이나 명시한 수렴 보조값이 아닌 모든 숫자가 선언된 파라미터를 통해서만 들어오는지 확인해야 한다.

## 명령
- 등록: `python scripts/spice_run.py register --mpn <mpn> --file <모델> --url <주소> [--official] [--spiceinit "<한 줄>"]`
- 조회: `python scripts/spice_run.py find <mpn> [--kind official|datasheet]` (기본 `official`, 없으면 종료 코드 1). `datasheet`는 `ds/model.yaml` 내용에 `path`(`ds/model.lib`)와 `dir`(`ds` 폴더)을 더해 돌려준다.

## 실행과 .spiceinit
`python scripts/spice_run.py run <deck> -o <out_dir> [--spiceinit "<한 줄>"]`
- `out_dir`는 비어 있어야 한다(`.spiceinit`만 있는 것은 빈 것으로 본다). 예전 결과를 성공으로 오인하지 않기 위해서다.
- ngspice는 작업 폴더의 `.spiceinit`을 읽는다. 작업 폴더가 `out_dir`이므로 모델의 `spiceinit`은 `out_dir/.spiceinit`에 써야 하고, `--spiceinit` 옵션이 실행 전에 대신 써 준다.
- `ok: true`는 종료 코드 0, 로그에 오류 낱말 없음, 산출물 파일 있음을 모두 만족할 때만이다.
