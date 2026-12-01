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
