# 근거 묶음 (shared/ds/<주문 품번>/)

회로 검증의 주 근거(정격, 전형 회로, 설계 지침, 계산)를 부품마다 담는다. 데이터시트·응용 노트 PDF와 그림은 커밋하지 않는다.

## 파일
- `extract.yaml` — 표 값(`rows`, `curves`). 형식은 `shared/spice/README.md`와 같다.
- `ref.yaml` — `mpn`, `documents`(근거 문서, 데이터시트 하나 이상), `searched`(응용 노트를 찾은 방법과 결과), `typical`(전형 회로. 없으면 `[]`와 `typical_none` 사유), `guidelines`(설계 지침: `id`, `class`, `text`, `min|typ|max`+`unit`, `source{doc,page,quote}`).
  - `quote`는 근거를 짚는 짧은 문구(80자 이하). 수치가 있는 항목은 그 숫자가 `quote`에 들어 있어야 한다. 음수는 `-5`로 찾는다(값 5는 "-5"에 맞지 않는다).
  - 전형 회로의 `conditions`는 매핑 `{이름: {min?, max?, unit}}`(숫자, min·max 중 하나 이상) 또는 생략. 글자면 문제다. 조건을 글로 남길 곳은 `conditions_note`(선택).
- 회로 쪽 `calc.yaml` — 항목마다 `basis`(`R1` 정격, `R2` 전형 회로, `R3` 설계 지침, `R4` 계산, `R5` 참고 설계)와 `verdict`(`pass|violation|no_basis|info`). `no_basis`(근거 없음)와 `info`(사실 기록)는 통과가 아니며 `note`가 필요하다.
  - `R4`: `names`, `expr`, `compare`(`ge|le`), `limit`, `value`, `limit_value`. `names`의 각 이름은 셋 중 하나:
    - `{mpn, row, col, scale?}` — 추출 줄. `col: typ`이면 `typ`.
    - `{mpn, guideline, field, scale?}` — `ref.yaml` 지침의 `field`(`min|typ|max`) 값. 지침이 없거나 그 칸이 숫자가 아니면 문제. `field: typ`이면 `typ`.
    - `{value, source, kind}` — `kind`는 `circuit|min|max|typ|curve` 필수. `typ`·`curve`면 `typ`과 `unchecked`, `min`·`max`면 `unchecked`, `circuit`은 표시 없음.
    - 이름 가운데 추출 줄·지침 참조가 하나도 없으면 `unchecked`.
  - `R1`: `ref: {mpn, row}` + `observed_source` + 둘 중 하나:
    - 숫자: `observed_min`, `observed_max` 중 하나 이상(정격 줄의 단위, `scale` 없음). 판정을 다시 낸다 — `observed_max`가 있으면 줄의 `max` 칸이 숫자여야 하고 `observed_max <= max`, `observed_min`이 있으면 줄의 `min` 칸이 숫자여야 하고 `observed_min >= min`. 칸이 없으면 문제. 모두 맞으면 `pass`, 아니면 `violation`. 적힌 판정과 다르면 문제. 항목 결과에 `margin`(가장 작은 여유).
    - 글: `observed`(비어 있지 않은 글자) — 다시 판정하지 않고 `unchecked`.
  - `R2`: `ref: {mpn, typical, part|pin}`, `observed`, `observed_source`, `same`(bool 필수). `same: false`이고 `pass`면 `note`.
    - 전형 회로에 `conditions`가 있으면 R2 항목(`no_basis` 제외)은 `at: {이름: [lo, hi]}`를 그 이름 전부에 대해 적어야 한다(숫자 둘, lo ≤ hi). 빠지면 문제.
    - `at`의 어느 범위든 `conditions`의 min·max를 벗어나면 항목 결과에 `outside: [이름…]`. 그때 `verdict: pass`면 `backed_by: [id…]`(하나 이상) 필수이고, 각 id는 같은 파일에 있는 `basis` R3 또는 R4, 적힌 `verdict: pass`인 항목이어야 한다.
  - `R3`: `ref: {mpn, guideline}`, `observed`, `observed_source`.
  - `R5`: `ref`를 생략할 수 있으나 `verdict: pass`면 `ref`나 `note`(참고 설계의 문서·경로)가 있어야 한다. 통과면 항상 `unchecked`.
  - `no_basis`·`info`: `observed` 검사를 건너뛰되 `ref`가 있으면 존재를 확인한다. `info`는 R4에 쓸 수 없다.
  - 항목에 문제가 하나라도 있으면 결과의 `verdict`는 `None`이고 요약의 `검사 실패`에 센다.

## 표시 (`flags`, 통과 항목에만 요약에서 센다)
- `typ` — 전형값·곡선 값으로 낸 결과다. 최악 조건이 아니다.
- `unchecked` — 도구가 근거 문서와 대조하지 못한 값(손으로 적은 한계, 글로 적은 관측값, 참고 설계)으로 낸 결과다.

## 명령
```
python scripts/ds_ref.py lint shared/ds/<mpn> [--pdf <문서id>=<pdf>]... [--strict]
python scripts/ds_ref.py calc <calc.yaml> --ds shared/ds [--json]
```
종료 코드: 0 정상(위반·근거 없음 판정이 있어도 0), 1 형식·대조 문제, 2 사용법·파일 없음.
`calc` 요약 줄: `통과 N (약한 근거 M: 전형·곡선 a, 대조 안 됨 b), 위반 N, 근거 없음 N, 사실 기록 N, 검사 실패 N`. 항목 줄 끝의 ` [typ,unchecked]`가 표시다.

## 도구가 확인하는 것
- 필수 키·형·id 유일·목록 값, `--pdf`를 준 문서의 sha256과 quote가 그 쪽에 실제로 있는지, 수치가 quote에 있는지(`--pdf` 없는 문서의 quote는 `미확인 quote N개`로 센다. `--strict`면 그것도 문제).
- quote 대조는 글자를 정규화해서 한다: NFKC(µ/μ 같은 글자), U+2212·U+2013을 `-`로, `-` 뒤 공백 제거(줄 끝 하이픈), 공백 접기, 소문자.
- 식을 다시 계산해 적힌 값·판정과 대조, 추출 줄·지침·전형 회로 `ref`의 존재.
- R1 숫자 관측값을 정격 줄의 min·max와 비교해 판정을 다시 낸다.
- 전형 회로 조건 밖의 R2 통과에 같은 파일의 R3·R4 통과 항목이 받쳐 주는지.
- `calc`는 항목이 쓰는 묶음마다 `lint`를 돌려 문제를 `묶음 <mpn>: …`으로 낸다.

## 도구가 확인하지 못하는 것
- 회로가 전형 회로와 같은지(`same`은 사람이 적는다).
- `at`에 적은 회로 조건이 실제 회로와 맞는지.
- 지침을 문서에서 빠짐없이 뽑았는지.
- 고른 코너가 최악인지(`typ` 표시는 사람이 볼 곳을 알려 줄 뿐이다).
- 글로 적은 R1 관측값, R2·R3 판정 자체 — 가리킨 근거가 있는지만 본다(`backed_by` 항목이 그 조건을 실제로 다루는지도 보지 않는다).
- quote의 뜻이 `text`·수치와 맞는지(문구가 쪽에 있는지만 본다).
