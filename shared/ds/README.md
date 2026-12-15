# 근거 묶음 (shared/ds/<주문 품번>/)

회로 검증의 주 근거(정격, 전형 회로, 설계 지침, 계산)를 부품마다 담는다. 데이터시트·응용 노트 PDF와 그림은 커밋하지 않는다.

## 파일
- `extract.yaml` — 표 값(`rows`, `curves`). 형식은 `shared/spice/README.md`와 같다.
- `ref.yaml` — `mpn`, `documents`(근거 문서, 데이터시트 하나 이상), `searched`(응용 노트를 찾은 방법과 결과), `typical`(전형 회로. 없으면 `[]`와 `typical_none` 사유), `guidelines`(설계 지침: `id`, `class`, `text`, `min|typ|max`+`unit`, `source{doc,page,quote}`).
  - `quote`는 근거를 짚는 짧은 문구(80자 이하). 수치가 있는 항목은 그 숫자가 `quote`에 들어 있어야 한다.
- 회로 쪽 `calc.yaml` — 항목마다 `basis`(`R1` 정격, `R2` 전형 회로, `R3` 설계 지침, `R4` 계산, `R5` 참고 설계)와 `verdict`(`pass|violation|no_basis`).
  - `R4`: `names`(추출 줄의 칸 `{mpn,row,col,scale?}` 또는 출처 있는 회로 값 `{value,source}`), `expr`, `compare`(`ge|le`), `limit`, `value`, `limit_value`.
  - `R1~R3`: `ref`, `observed`, `observed_source`. `no_basis`는 통과가 아니며 `note`가 필요하다.
  - `R5`: `ref`를 생략할 수 있으나 `verdict: pass`면 `ref`나 `note`(참고 설계의 문서·경로)가 있어야 한다.

## 명령
```
python scripts/ds_ref.py lint shared/ds/<mpn> [--pdf <문서id>=<pdf>]...
python scripts/ds_ref.py calc <calc.yaml> --ds shared/ds [--json]
```
종료 코드: 0 정상(위반·근거 없음 판정이 있어도 0), 1 형식·대조 문제, 2 사용법·파일 없음.

## 도구가 확인하는 것
- 필수 키·형·id 유일·목록 값, `--pdf`를 준 문서의 sha256과 quote가 그 쪽에 실제로 있는지, 수치가 quote에 있는지(`--pdf` 없는 문서의 quote는 `미확인 quote N개`로 센다).
- 식을 다시 계산해 적힌 값·판정과 대조, 추출 줄·지침·전형 회로 `ref`의 존재, 칸이 `typ`인 이름을 쓴 항목 수(`전형값 사용`).

## 도구가 확인하지 못하는 것
- 회로가 전형 회로와 같은지(`same`은 사람이 적는다).
- 지침을 문서에서 빠짐없이 뽑았는지.
- 고른 코너가 최악인지(`전형값 사용` 표시는 사람이 볼 곳을 알려 줄 뿐이다).
- R1·R2·R3·R5의 판정 자체는 검사하지 않는다 — 가리킨 근거가 있는지만 본다(예: 정격 줄을 가리키고 관측값이 그 정격을 넘어도 통과로 적으면 통과).
- 전형 회로의 조건(입력 전압·부하·온도)과 회로의 조건이 다른지는 보지 않는다.
- quote의 뜻이 `text`·수치와 맞는지(문구가 쪽에 있는지만 본다).
