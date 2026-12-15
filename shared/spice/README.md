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
파일별 필드 설명은 이후 작업(Task 2·3)에서 채운다.

## 명령
- 등록: `python scripts/spice_run.py register --mpn <mpn> --file <모델> --url <주소> [--official] [--spiceinit "<한 줄>"]`
- 조회: `python scripts/spice_run.py find <mpn> [--kind official|datasheet]` (기본 `official`, 없으면 종료 코드 1). `datasheet`는 `ds/model.yaml` 내용에 `path`(`ds/model.lib`)와 `dir`(`ds` 폴더)을 더해 돌려준다.

## 실행과 .spiceinit
`python scripts/spice_run.py run <deck> -o <out_dir> [--spiceinit "<한 줄>"]`
- `out_dir`는 비어 있어야 한다(`.spiceinit`만 있는 것은 빈 것으로 본다). 예전 결과를 성공으로 오인하지 않기 위해서다.
- ngspice는 작업 폴더의 `.spiceinit`을 읽는다. 작업 폴더가 `out_dir`이므로 모델의 `spiceinit`은 `out_dir/.spiceinit`에 써야 하고, `--spiceinit` 옵션이 실행 전에 대신 써 준다.
- `ok: true`는 종료 코드 0, 로그에 오류 낱말 없음, 산출물 파일 있음을 모두 만족할 때만이다.
