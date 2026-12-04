# 부품 검증 에이전트(parts) 실측 — 2026-12-01

- 대상: `projects/interview-test` 복사본(worktree 안, git 제외), 주제 `parts.select`
- 목표: "I2S 디지털 오디오 앰프(모노), Li-Po 1셀 3.0~4.2V, 8Ω 0.7~1W, 대기·셧다운 전류 최소, 소형 패키지"
- 비용 합계 **3.18 USD** (상한 3 USD를 0.18 초과): 1차 시도 0.59 + 권한 확인 0.09 + 2차 시도 2.50 (parts 1차 0.81, 재개 1.69). Codex는 구독 사용량(금액 미집계).

## 1차 시도 (R-20261201-0001) — 중단
- Codex 동반 요청: 83초, 후보 3개 → 정상.
- parts: **WebSearch·WebFetch 권한 거부**. 원인: `--setting-sources project,local`이 사용자 전역 권한을 빼고, 프로젝트 권한 설정이 없어 `claude -p --permission-mode acceptEdits`에서 웹 도구가 보이지만 거부됨. 에이전트는 추측하지 않고 "재확인 전 값"이라고 밝혔다.
- 조치(사용자 결정 "에이전트별 허용"): `agents.yaml`에 `allowed_tools` 키 → `--allowedTools`. parts에만 `WebSearch, WebFetch`. 커밋 6630af5. 짧은 확인 실행에서 거부 0건.

## 2차 시도 (R-20261201-0003) — 완료(done), 약 12분
| 확인 항목 | 결과 |
|---|---|
| ① Codex 동시 실행 | ✅ 부모와 같은 초(13:39:04)에 시작, 50초 만에 후보 3개 |
| ② 비교·found_by | ✅ 5개 후보 합침, MAX98357A는 양쪽 공통. 값 충돌 2건을 `unresolved`로 남김(추측 안 함) |
| ③ 검사기 통과 | ✅ `check_parts_verified.py` 통과, 확정본 `02-PCB/05-Datasheet/parts_verified_R-20261201-0003.yaml` |
| ④ 승인 카드 | ⚠️ 시험 안 됨 — 앰프를 핵심 부품이 아니라고 판단(`approval.by: agent`). spec 핵심 목록·MCU·전원 IC·커넥터에 해당 없음 → 설계대로의 판단 |
| ⑤ 확정본 경로 | ✅ |
| ⑥ 도구 부족 | ⚠️ analog.com 접속 실패로 ADI 수치를 공식 PDF의 검색 색인 발췌로만 확인(쪽 번호 미확인) → 모두 `conditional` |
| ⑦ 비용 | 2.50 USD (재개 실행 1.69가 큼) |

결과 요약: 1순위 MAX98357AETE+T(셧다운 2µA max, TQFN 3×3, 양쪽 공통), 2순위 MAX98360AENL+T(셧다운 0.5µA max, WLP, 재고 없음 표기), 3순위 NS4168(최저 동작 3.0V = 배터리 최저로 여유 0, PART-C01). 모두 `conditional`.

## 발견한 문제 (다음 작업)
1. **`datasheet.url`이 모든 부품에서 비어 있음** → 데이터시트 내려받기가 하나도 실행되지 않음. 검사기가 `datasheet.url`을 요구하지 않아 통과했다. 검사기에 "pass/conditional 부품은 datasheet.url 필수(못 찾으면 unresolved 표시)" 추가 필요.
2. **KiCad 풋프린트가 모두 null** — TQFN-16 3×3 같은 일반 패키지도 매칭하지 않음. 프롬프트에 매칭 방법(패키지명으로 Grep) 보강 필요.
3. **analog.com 차단** — WebFetch가 ADI 사이트를 읽지 못함. Codex(웹 검색)·LCSC 사본·미러 등 대체 경로 규칙 필요 (PART-S02와 충돌하므로 사용자 판단).
4. **재개 실행 비용이 큼(1.69 USD)** — 재개 때 후보 5개 전부를 다시 웹 조회. 이미 1차에서 확인한 값은 재사용하도록 프롬프트 조정 검토.
5. 승인 카드 흐름은 핵심 부품(예: LDO) 요청으로 따로 시험 필요.

## 3차 시도 (R-20261201-0005, 3.3V LDO — 핵심 부품) — 검사 거부 후 재시도 중 취소
- 수정 반영(a50b3f6, 2e5a319): datasheet.url 필수, 풋프린트 Grep 방법, 재개 때 재조회 범위 축소.
- Codex: 후보 2개. parts 1차 1.57 USD, 재개 실행 `cost_usd` 2.55 USD → 재시도가 시작돼 비용 상한 때문에 취소.
  - `--resume` 실행의 `total_cost_usd`가 세션 누적값인지 이번 실행분인지 확인되지 않음 → 3차 비용은 2.55~4.11 USD 사이. **확인 필요.**
- 잘 된 것:
  - **"입력 최저 3.0V에서는 어떤 LDO도 3.3V를 유지할 수 없다(PART-C10, 유지 하한 3.64~3.9V)"**를 1차 실행에서 스스로 짚음 → 5개 모두 conditional.
  - 데이터시트 URL 5개 중 4개 기록(제조사 공식), KiCad 풋프린트 5개 중 4개 매칭(TSOT-23-5, SOT-23-5, SOT-89-3).
  - 핵심 부품으로 판단 → `approval.by: pending` (승인 카드 직전까지 진행).
- **거부 원인 (검사기 빈틈)**: 가격·엘레파츠 값을 찾지 못해 에이전트가 정직하게 `unresolved: true`로 적었지만, 검사기는 `price.proto/prod`·`distributors.eleparts`에 `unresolved` 형식을 허용하지 않아 15건 거부 → 비용이 드는 재시도. 수정: 가격·유통 항목도 `{unresolved: true, note}` 허용(판정 최대 conditional).
- LCSC 가격은 페이지가 동적 로딩이라 WebFetch로 못 읽음("가격 동적 로딩 — 미확인"). 엘레파츠는 5개 모두 검색 결과 없음.

## `--resume` 실행 비용 집계 확인 (계획 Task 14, 2026-12-03, 새 호출 없음)

세션 기록(`~/.claude/projects/<worktree>/<session_id>.jsonl` + 하위 에이전트 기록)에서 실행별 토큰을 모아, Opus 단가 비율(입력 1 : 출력 5 : 캐시 쓰기 1.25 : 캐시 읽기 0.1, 입력 $5/Mtok)로 추정해 기록값과 비교했다.

| 요청 | 1차 기록 / 추정 | 재개 기록 | 재개 실행분 추정 | 1차+재개 추정 |
|---|---|---|---|---|
| R-20261201-0003 | 0.81 / 0.84 | 1.69 | 1.06 | 1.90 |
| R-20261201-0005 | 1.57 / 1.63 | 2.55 | 1.21 | 2.84 |

- 기록값/추정 비율: 1차 0.96~0.97, 재개를 누적으로 보면 0.89~0.90, 실행분으로 보면 1.6~2.1. → **재개 실행의 `total_cost_usd`는 세션 누적값**으로 판정(추정 단가 오차 범위 안은 누적 쪽).
- 수정: `bus_flow._run_cost` — 요청 파일에 직전 누적값 `session_cost_usd`를 남기고 events의 `cost_usd`에는 차이(실행분)를 기록. 시험 `RunCostTest`.
- 이미 기록된 events(위 두 요청의 재개 값)는 고치지 않았다. 실제 실행분은 0.88, 0.98 USD.

## 4차 시도 (R-20261203-0001, `parts.verify` LDO 2개 — 결과 형식 v2) — 완료(done), 2026-12-03

- 입력: spec + 후보 파일 `02-PCB/_temp/candidates_ldo_v2.yaml` (RT9080-33GJ5, TLV75533PDBVR). Codex 동반 없음.
- 비용: 1차 2.20 USD(8분) + 재개 0.55 USD(재개 비용은 이번 실행분으로 기록됨, Task 14 수정 확인) = **2.75 USD**.

| 확인 항목 | 결과 |
|---|---|
| 결과 형식 v2 | ✅ `part_class`·`order_mpn`·`copy_url`·구매처 4곳·`fx`(1,326.2원, 출처·날짜)·Extended 부품비(출처 충돌 → unresolved) 모두 기록, 검사기 통과 |
| 구매처 4곳 | LCSC·DigiKey는 가격 구간·MOQ·재고 확보. 엘레파츠는 검색 결과 없음, Mouser는 시간 초과 → unresolved + 사유 (규칙대로 LCSC 링크 있음) |
| 승인 카드 | ✅ 질문 하나·복수 선택. 단, **한 줄 요약만으로는 사용자가 결정 못 함** (아래) |
| answer → done | ✅ 둘 다 `by: user, approved` |
| 데이터시트 | ✅ 공식 PDF 2개 `LDO_Richtek_RT9080-33GJ5.pdf`, `LDO_TexasInstruments_TLV75533PDBVR.pdf` |
| 단가 파일 | ✅ `parts_cost_R-20261203-0001.yaml` (5개·1,000개, 구매처별) |
| 도구 부족 | ⚠️ WebFetch가 두 PDF 본문 추출에 실패 → 에이전트는 제품 페이지·HTML 판으로 대신 읽음. RT9080 abs max·θJA·Vdo max·패키지 치수를 `unresolved`로 남김 (추측 없음) |

### 사용자 피드백 (승인 카드)
- "정보가 부족해" → 자체 소비 전류·최대 출력 전류·PSRR·드롭아웃·패키지 크기·**전형 회로·핀맵·패키지(이미지)**·제조사·단가 비교표가 있어야 결정 가능. **항상 만들기**로 결정.
- 이번에는 사람이 공식 PDF(게시판이 받은 것과 같은 파일)를 PyMuPDF로 렌더링해 표를 만듦: `projects/interview-test/02-PCB/_temp/R-20261203-0001/compare/` (`make_compare.py`, HTML 한 파일).
- 원본 확인으로 에이전트 값 정정: RT9080 abs max 6.5V, θJA 189.4(JEDEC)/100.7(EVB), Vdo max 0.53V → 3.3V 유지 하한 약 3.83V(에이전트 3.71V).
- 사용자 판단: **RT9080 = 5V 상시 전원용, TLV75533 = 배터리 전원용**(드롭아웃이 작아 배터리 사용 범위가 넓음). 둘 다 승인 + 용도 메모. 카드 답에 메모 칸이 없어 확정본 `approval.note`에 수동 기록(원본 백업 `_temp/R-20261203-0001/parts_verified_before_note.yaml`).

### 다음 작업
1. 비교표 자동화: parts에는 Bash가 없어 PDF 렌더링 불가 → 설계 결정 필요(아래 HANDOFF).
2. 승인 카드 답에 사용자 메모(용도·조건) 칸 — `bus.py answer --note`와 계약 `approval.note`.
3. PDF 본문 추출 실패: 게시판이 받은 PDF를 에이전트가 Read(pages)로 읽게 하면 unresolved가 줄어듦(이번 수동 확인에서 모든 빈 칸을 PDF에서 찾음).

## 5차 시도 (R-20261203-0002, `parts.verify` LDO 2개 — 비교표 자동화 실측) — 완료(done), 2026-12-03~04

| 확인 | 결과 |
|---|---|
| 비용 | 본 실행 2.74 + 재개(Codex 대조 뒤) 1.34 + 재개(승인 뒤) 2.17 = **6.25 USD** (Codex `codex.parts_compare` R-20261203-0003 비용은 미집계) |
| Bash 패턴 | ✅ `--allowedTools`의 `Bash(python scripts/ds_figure.py:*)`로 fetch·text·crop·verify·html 실행됨 |
| 원문 대조 | ✅ verify 26칸 ok (+그림 6, 구매처 4), 누락 없음 |
| Codex 독립 추출 | ✅ 읽기 전용 sandbox에서 `ds_figure.py text` 실행됨. 같음 15·불일치 11 → 에이전트가 11칸 원문 재확인, 노이즈(TLV) 71.5→143µVrms 수정(표 값은 VOUT 1.2V 조건) |
| 승인 카드 | ✅ 비교표 경로 포함 질문 → `bus.py answer 1,2 --note "…"` → 두 부품 approved + `approval.note`(용도) |
| 단가·데이터시트 | ✅ `parts_cost_R-20261203-0002.yaml`, 데이터시트 05-Datasheet 사본 |
| 사양 요약 | ⚠️ 자동 생성 안 됨 — 게시판 루프가 18.2 코드 추가 전에 시작돼 옛 코드로 돌았음. 같은 함수로 수동 생성(`specs/*.yaml`, 각 24줄). 다음 실행부터는 자동 |

### 사용자 피드백 (비교표 v2~v4, 2026-12-03~04)
- 너무 복잡함 → 추천 맨 위, 선정 과정 문단·검증 기록·계산 행·θJA·조건 표 제거, 검토 부품 3~5개 간단 표, 불일치는 링크 + 맨 아래 사유, Codex와 값이 같으면 표시 안 함(필드·표기 차이 무시하도록 diff 판정 변경).
- 숫자 `값 단위 (typ)`, 범위 `~`, 원문 표기(3.000) 유지, 패키지 L·W·H + 도면(mm만, 값만), 외부 부품은 전형 회로 칸, 양산 100개.
- 표 안 글은 데이터시트 영어 원문. 쪽 번호는 로컬 PDF 그 쪽 + 폰용 `web` 링크.
- 검토 부품은 공식 데이터시트 필수: AP2112K는 공식 데이터시트 있음(IQ 55µA로 탈락 사유 수정), HT7833·AP2213K(공식 DS42665에 K 품번 없음) 제외 → MCP1700·TPS7A2033로 교체.
- 다른 에이전트용 사양 요약 파일(설계 18.2).
