# 부품 검증 에이전트 (parts) 설계

> 상태: 승인 (2026-12-01) + 사용자 추가 요구(14·15장) + 설계 인터뷰(16장). 근거: HANDOFF 5장 1번, 에이전트 버스 설계 `2026-11-29-agent-bus-design.md` 6·9·13장, interview-test 부품 피드백(`projects/interview-test/00-Spec/01-Concept/parts_feedback.md`).

## 1. 의도와 이유

회로·PCB, BOM 에이전트와 사용자가 게시판에 "이 부품을 써도 되는지", "이 기능에 맞는 부품 후보"를 물으면 답하는 에이전트다.
회로 규칙 SCH-S08("부품 검증 에이전트가 승인한 부품만 사용")의 근거가 되는 **판정이 붙은 부품 목록**을 만든다.
이 목록을 다른 에이전트가 그대로 믿으므로, 가치는 **출처가 있는 값만 들어간다**는 신뢰에 있다.

## 2. 목표 / 비목표 / 실패 조건

**목표**
- 주제 `parts.verify`(받은 후보 판정)와 `parts.select`(후보 찾기 + 판정)를 모두 처리한다 [사용자 결정 2026-12-01, B안].
- 결과는 한 형식 `parts_verified.yaml` — 부품마다 판정·정책 단계·출처 붙은 값·재고(조회일)·대체 부품·승인 상태.
- 형식 계약과 검사 스크립트를 두고, 게시판이 결과를 받을 때 검사한다 [사용자 결정, 2안].
- 핵심 부품은 사용자 확인, 그 밖(수동 소자 등)은 에이전트 통과 = 승인 [사용자 결정].
- **`parts.select`는 Codex와 동시에 탐색**하고, 두 쪽 추천을 비교해 최적 부품을 고른다 [사용자 결정 2026-12-01]. 14장.
- **이전에 승인된 부품은 추천 보기에 포함**한다 (반복 사용) [사용자 결정 2026-12-01]. 15장.

**비목표**
- 부품 구매·주문, 장바구니 (절대 금지 원칙).
- LCSC/JLCPCB 조회 스크립트(3안). 필요가 확인되면 따로 추가.
- 누적 승인 대장(전 프로젝트 부품 DB). BOM 에이전트가 요청별 결과를 모아 쓴다.
- 회로 시뮬레이션(PART-S03은 회로 에이전트 쪽 흐름에서 다룸).

**실패 조건 (동작해도 실패로 본다)**
- 출처 없는 수치·부품번호가 `parts_verified.yaml`에 들어가 검사를 통과한다.
- 핵심 부품이 사용자 확인 없이 `approval.by: agent`로 나간다.
- 검색 캐시 재고가 확정값처럼 표시된다.

## 3. 제약

- 도구: `shared/bus/agents.yaml` 승인 값 — `Read, Write, Grep, Glob, WebFetch, WebSearch`, MCP 없음, Bash 없음. 데이터시트 PDF를 파일로 내려받지 못하므로 URL·쪽만 기록한다.
- interview-test 경험: LCSC 재고·가격은 검색 캐시라 페이지마다 다르다. JLCPCB 분류(Basic/Preferred/Extended)도 같은 이유로 "조회값"이다.
- 버스 공통 계약(설계 9장): 입력은 파일로만, 필수 입력 없으면 `blocked` + `missing[]`, 다른 담당 값은 `requests[]` + `waiting`, 사용자 판단은 `approvals[]` + `needs_approval`, 요청 파일은 직접 쓰지 않음.
- 규칙: L1(데이터시트 절대 최대 정격) 위반은 탈락. L2 PART-S01·S02와 spec `production.parts_policy`(단계 1~5, NRND 제외, 핵심 부품 대체 1개 이상) 위반은 규칙 ID·사유 기록.

## 4. 방식 검토 (Approaches)

| 안 | 내용 | 장단점 |
|---|---|---|
| 1 | 정의 파일만 | 가장 빠름. 형식·출처 누락을 막을 장치 없음 |
| **2 (선택)** | 정의 파일 + 형식 계약 + 검사 스크립트, 게시판이 결과 받을 때 검사 | "출처 필수"를 코드가 지킴. 가짜 에이전트로 비용 0 시험. 작업량 약 2배 |
| 3 | 2 + LCSC/JLCPCB 조회 스크립트 | 재고·분류 확정 가능. 비공식 주소 의존, parts에 Bash 없어 게시판 쪽 기능 추가 필요 → 보류 |

사용자 선택: 2안 (2026-12-01).

## 5. 구성 요소

| 파일 | 내용 |
|---|---|
| `.claude/agents/parts.md` | 에이전트 정의. 이름은 등록부 owner `parts`와 같아야 함 (버스가 `.claude/agents/<owner>.md`로 찾음). HANDOFF의 `parts-verifier.md`는 이 이름으로 대체 [내 판단] |
| `shared/contracts/parts.md` | `parts_verified.yaml` 형식 계약 (사람용 설명) |
| `scripts/check_parts_verified.py` | 형식·출처·승인 규칙 검사. `check(data) -> list[str]`(오류 목록) + CLI |
| `scripts/test_check_parts_verified.py` | 검사 자체 시험 |
| `scripts/bus_flow.py` `_check_result` | ① 주제에 `returns`가 있으면 `done` 결과의 `artifacts[]`에 `type`이 그 값인 항목이 있어야 함 [내 판단, 검토 Q5] ② `type: parts_verified_yaml` 산출물은 검사 실행. 둘 다 오류면 형식 오류와 같이 처리(재시도) |
| `shared/bus/topics.yaml` | `parts.select`에 `returns: parts_verified_yaml` 추가 |
| `scripts/codex_agent.py` | Codex 실행 래퍼 (14장). `codex exec`를 돌려 후보 파일과 결과 JSON을 만든다 |
| `scripts/bus_flow.py` 동반 실행 | 주제에 `cross_check: codex`가 있으면 요청 실행과 동시에 Codex 하위 요청을 만들어 함께 띄운다 (14장) |
| `shared/bus/artifacts.yaml` | 추가 안 함 — 요청마다 새 파일이라 공유 산출물이 아님 [내 판단] |

## 6. 동작

### 6.1 입력
- 공통: `spec` (`00-Spec/spec.yaml`) — `production.parts_policy`, `user_specified_parts`, 전원·센서 요구.
- `parts.verify`: 후보 파일(`kind: file`, 형식 자유 — MPN 목록 + 사용 조건). 없으면 `blocked`, `missing: [{kind: candidates, why}]`.
- `parts.select`: 요청 `goal`에 기능·조건(예: "3.3V 500mA LDO, 입력 5V"). 판정에 필요한 조건이 빠졌으면 `blocked` + `missing` (요청자 쪽 정보이므로 `requests[]`가 아님) [내 판단].
- 사용 조건(동작 전압·전류·온도)이 주어지면 절대 최대 정격과 비교한다. 없으면 정격 값만 기록하고 비교는 `unchecked`.

### 6.2 절차
1. spec 정책 읽기 → 후보 확보. verify는 입력 파일. select는 ① 이전 승인 부품 조회(15장) ② 웹 검색으로 2~4개 ③ Codex 후보(14장)를 합친다.
2. 후보마다 제조사 공식 데이터시트(PART-S02)에서 핵심 사양·절대 최대 정격을 읽고 URL·쪽·조회일 기록.
3. 판매 상태(판매 중/NRND/단종), LCSC 번호, JLCPCB 분류, 재고를 조회 → 값마다 조회일, 재고·분류에는 `recheck: true`.
4. 정책 단계(1~5) 결정, 판정 `pass | conditional | fail`.
5. 핵심 부품이면 대체 부품 1개 이상(없으면 사유).
6. 핵심 부품 중 `pass`/`conditional`이 있으면 `status: needs_approval`, `approvals[0]`에 질문 **하나** — "승인할 핵심 부품을 모두 고르세요", 선택지 = 대상 부품(MPN + 한 줄 판정). 게시판은 카드를 하나만 띄우므로 복수 선택으로 받는다 [내 판단, 검토 Q1].
7. 답으로 재개되면 고른 부품은 `approval: {by: user, decision: approved, date}`, 안 고른 부품은 `{by: user, decision: rejected, date}`. 거절된 부품을 대체 부품으로 자동 재판정하지 않는다(자동 대체 범위 미정, 11장). 다른 후보가 필요하면 요청자가 새 `parts.select`를 올린다 [내 판단, 검토 Q2].
8. 작업 중 파일은 `02-PCB/_temp/<req_id>/`, 끝날 때(`done`) 확정본을 `02-PCB/05-Datasheet/parts_verified_<req_id>.yaml`에 쓰고 결과 JSON `artifacts[]`에 `type: parts_verified_yaml`로 기록.

### 6.3 핵심 부품 판단
- spec `production.parts_policy.rules`의 "핵심 부품(...)" 괄호 목록 + MCU/모듈 + 전원 IC + 외부 커넥터 + `user_specified_parts`에 있는 부품 [내 판단, 목록 확장].
- 판단 근거를 `core_reason`에 적는다. 수동 소자(R·C·L·일반 다이오드)는 위 목록에 없으면 핵심 아님.

### 6.4 출력 위치
- 확정본: `02-PCB/05-Datasheet/parts_verified_<req_id>.yaml` [사용자 결정 2026-12-01]. 임시 폴더를 나중에 zip·`_trash`로 옮겨도 경로가 깨지지 않게 트리 안 고정 폴더에 둔다. 핵심 부품 승인 응답(또는 핵심 부품 없음)을 이 파일의 최종 확인으로 본다.
- 작업 중 자료(검색 메모 등): `02-PCB/_temp/<req_id>/` (CLAUDE.md 작업 파일 관리 규칙).
- 소비자는 결과 JSON `artifacts[].path`로 찾는다. 요청마다 새 파일이라 기존 파일을 덮어쓰지 않는다.
- 결과 JSON `artifacts[]`에 `summary`·`index`(부품별 줄 범위) 기록 (버스 설계 13.2).

## 7. `parts_verified.yaml` 형식 (계약 요지)

아래 부품번호·수치는 **형식 예시일 뿐 검증된 값이 아니다**.

```yaml
version: 1
req_id: R-20261201-0003
conditions: {vin_max_V: 5.5, iout_mA: 500, temp_C: [-10, 60]}   # 요청자가 준 사용 조건, 없으면 {}
parts:
  - mpn: EXAMPLE-LDO-33
    manufacturer: Example Inc.
    function: "3.3V LDO"
    category: ic                  # ic | active | passive | electromech
    core: true
    core_reason: "전원 IC"
    verdict: pass                 # pass | conditional | fail
    conditions_note: null         # conditional이면 필수
    fail_reason: null             # fail이면 필수
    tier: 1                       # 1~5, 모르면 null + tier_reason
    lifecycle: {value: active, source: {url: "…", loc: "…", date: 2026-12-01}}   # active | nrnd | discontinued
    lcsc: {value: C00000, source: {url: "…", date: 2026-12-01}}
    jlc_class: {value: Basic, source: {url: "…", date: 2026-12-01}, recheck: true}
    stock: {value: 1000, source: {url: "…", date: 2026-12-01}, recheck: true}
    datasheet: {url: "…", version: "Rev X"}
    ratings:                      # ic·active는 abs_max 1개 이상 필수
      - {name: Vin, kind: abs_max, value: 6.5, unit: V, source: {url: "…", loc: "p.3", date: 2026-12-01}, vs_condition: ok}  # ok | violation | unchecked
    specs:
      - {name: Iout_max, value: 600, unit: mA, source: {url: "…", loc: "p.4", date: 2026-12-01}}
      - {name: PSRR, value: null, unresolved: true}           # 못 찾으면 이렇게. 추측 금지
    alternatives: [EXAMPLE-LDO-33B]   # core면 1개 이상 또는 alternatives_reason
    rule_notes: [{id: PART-S01, note: "…"}]   # L2 위반·예외 사유
    approval: {by: pending}       # agent | user | pending | none(fail 부품). user면 decision: approved|rejected, date
```

## 8. 검사 규칙 (`check_parts_verified.py`)

1. 필수 키·타입·enum (`verdict`, `category`, `tier` 1~5 또는 null+`tier_reason`, `approval.by`, `approval.decision`).
2. 값이 있는 `ratings[]`·`specs[]`·`lifecycle`·`lcsc`·`jlc_class`·`stock`은 `source.url`·`source.date` 필수. `ratings`·`specs`는 `source.loc`도 필수. 값이 null이면 `unresolved: true` 필수.
3. `jlc_class`·`stock`은 `recheck: true` 필수.
4. `conditional` → `conditions_note`, `fail` → `fail_reason` 필수.
5. `category`가 `ic`·`active` → `kind: abs_max` 1개 이상.
6. `vs_condition: violation`이 하나라도 있으면 `verdict: fail` (L1).
7. `verdict: fail` → `approval.by: none` (승인 질문 대상 아님) [내 판단, 검토 Q3].
8. `core: true`이고 `pass`/`conditional` → `approval.by`는 `pending` 또는 `user`(+`decision`·`date`); `agent`면 오류. `alternatives` 1개 이상 또는 `alternatives_reason`.
8-1. `core: false`이고 `pass`/`conditional` → `approval.by: agent` (pending이면 오류: 쓸데없는 질문 방지).
9. `lifecycle.value`가 `nrnd`·`discontinued`인데 `verdict: pass` → 오류 (정책 rule).

교차 검사(게시판 쪽): `approval.by: pending`인 부품이 있는데 결과 `status`가 `needs_approval`이면 정상, `done`이면 오류. 확정본 경로가 `02-PCB/05-Datasheet/`가 아니면 오류.

## 9. 시험

- `test_check_parts_verified.py`: 규칙 1~9 각각 통과·실패 1건씩.
- `test_bus.py`: `cross_check: codex` 주제를 띄우면 Codex 하위 요청이 동시에 생기고 부모가 둘 다 끝난 뒤 재개되는지, Codex 하위 요청이 실패해도 부모가 재개되는지 (가짜 실행기).
- `test_bus.py`: 가짜 에이전트가 잘못된 `parts_verified.yaml`을 내면 재시도로 돌아가는지, 올바르면 `done`인지, pending인데 `done`이면 거부되는지, `returns` 산출물이 빠진 `done`이 거부되는지.
- 실제 `claude -p` 1회 (HANDOFF 5장 0번 "도구 부족 확인"): interview-test의 I2S 앰프 비교(MAX98357A vs NS4168)를 `parts.verify`로 올려 끝까지 돌린다. 비용은 실행 전 사용자 승인.

## 10. 빌더에게 남긴 것
- 정의 파일 프롬프트 문장, 지시문 길이.
- 검사 스크립트 내부 구조, 오류 문구.
- `_check_result`에 검사를 붙이는 방식 (파일명 분기 vs 등록부 `check:` 키) — 단순한 쪽.

## 11. 미정
- 부품 자동 대체 허용 범위 (HANDOFF 3장) — 그 전까지 대체 제안은 `alternatives`에만 적고 바꾸지 않는다.
- PART-S01에 "재고 충분 + JLCPCB Basic 우선" 추가 여부 — 지금은 spec `parts_policy`가 같은 역할.

## 14. Codex 동시 탐색 (`parts.select`) [사용자 요구 2026-12-01]

**목적:** 한 모델이 놓친 후보·잘못 읽은 값을 다른 모델이 잡게 한다. Codex는 CLAUDE.md "도구"의 교차 검증 역할이다.

**흐름 (기존 하위 요청·재개 구조 재사용)**
1. `topics.yaml`의 `parts.select`에 `cross_check: codex`. 게시판은 이 요청을 띄울 때 **같은 순간에** 하위 요청 `codex.parts_select`(owner `codex`)를 만들어 함께 실행하고 부모의 `waiting_on`에 넣는다.
2. 두 쪽은 서로의 결과를 보지 않고 독립 탐색한다 (같은 `goal`·spec만 받음).
3. parts 1차 실행: 자기 후보를 `_temp/<req_id>/claude_candidates.yaml`에 쓰고 `status: waiting`으로 끝낸다 (`requests[]` 없음 — 게시판이 만든 하위 요청이 이미 있으므로 이 경우 "waiting인데 requests 없음" 오류에서 뺀다).
4. Codex가 끝나면 parts 재개 → 비교·선정 → 최종 `parts_verified_<req_id>.yaml`.

**Codex 쪽 (`scripts/codex_agent.py`)**
- `codex exec`를 읽기 전용·웹 검색 켜고 실행, 출력은 `_temp/<req_id>/codex_candidates.yaml` (MPN, 제조사, 추천 이유, 핵심 사양 + 출처 URL·쪽). 결과 JSON은 래퍼가 쓴다. 정확한 플래그는 빌더가 `codex exec --help`로 정한다.
- **Codex 값은 그대로 믿지 않는다.** parts가 Codex 후보도 데이터시트를 직접 읽어 같은 검사 기준으로 판정한다.

**비교·선정 규칙**
- 부품마다 `found_by: [claude, codex]` 기록. 둘 다 찾은 부품은 근거가 겹친 것으로 보고 우선 검토.
- 같은 부품의 같은 항목 값이 두 쪽에서 다르면 원본을 다시 읽어 정하고, 못 정하면 `unresolved: true` (추측 금지).
- 최종 파일에 `ranking: [{mpn, rank, reason}]` — 정책 단계·판정·조건 여유·재고·가격 순으로 parts가 정한다. 사용자 승인 질문의 선택지 순서도 이 순위.
- 결과 JSON `checks[]`에 `{name: codex-cross-check, level: soft, result: pass|warn|skip}`. 의견이 갈린 항목 수를 `detail`에.

**Codex를 못 쓸 때** [내 판단]: 하위 요청이 `failed`·`unhandled`(실행 파일 없음, 로그인 안 됨 등)여도 parts는 Claude 후보만으로 진행한다. 단 `codex-cross-check: skip`과 사유를 남기고, 승인 질문 문구에 "Codex 비교 없음"을 붙여 사용자가 알게 한다. 2026-12-01 확인 시 이 셸 PATH에 `codex`가 없었다 → 구현 전에 실행 경로 확인 필요.

## 15. 이전 승인 부품 재사용 [사용자 요구 2026-12-01]

- parts는 탐색 전에 `projects/*/02-PCB/05-Datasheet/parts_verified_*.yaml`을 Glob·Grep으로 훑어, `approval.decision: approved`(사용자) 또는 `approval.by: agent`인 부품 중 이번 `goal` 기능에 맞는 것을 후보에 넣는다. 다른 프로젝트 것도 포함.
- 표시: `previously_approved: {file, project, date}`. 승인 질문 선택지에 "(이전 승인: <프로젝트> <날짜>)"를 붙인다.
- 재사용해도 **판매 상태·재고·JLCPCB 분류는 오늘 날짜로 다시 조회**한다(바뀔 수 있음). 데이터시트 수치는 이전 파일의 출처를 다시 열어 확인하고 같은 출처를 쓴다. 사용 조건이 다르면 절대 최대 정격 비교는 새로 한다.
- 이전 승인이어도 핵심 부품이면 이번 요청에서 다시 사용자 확인을 받는다 (조건이 프로젝트마다 다르므로) [내 판단].
- 사용자가 거절한 부품(`decision: rejected`)은 후보에 넣지 않는다 [내 판단].
- `parts.verify`에도 같은 MPN의 이전 판정이 있으면 `previously_approved`만 표시한다.

## 16. 설계 인터뷰 결과 (2026-12-01, 사용자 결정)

작업 폴더는 요청 단위 `02-PCB/_temp/<req_id>/` (재개마다 task_id가 바뀌므로) [내 판단].

| # | 항목 | 결정 | 반영 |
|---|---|---|---|
| 1 | 데이터시트 보관 (PART-S02 "받음") | 승인 부품만 **게시판 스크립트가** `datasheet.url`을 내려받아 `02-PCB/05-Datasheet/<제조사>_<MPN>.pdf`로 저장, 색인 `05-Datasheet/datasheets.json` `{mpn: {file, sha256, url, date, error}}`에 기록. 실패(로그인·차단)는 `error`만 기록하고 요청을 막지 않음. 에이전트 판정 파일은 고치지 않음 | 계획 Task 6 |
| 2 | 패키지·풋프린트 | 부품마다 `package {name, size_mm [L,W,H], source}`, `footprint {kicad: "<lib>:<name>" 또는 null, note}`, `hand_solder: easy|hard|smt_only`. KiCad 풋프린트 이름 목록은 스크립트가 `shared/kicad/footprints.txt`로 뽑아 두고 에이전트는 그 파일을 Grep (KiCad 설치 폴더는 저장소 밖이라 무인 실행에서 읽기가 막힐 수 있음) [내 판단] | 계획 Task 1·7 |
| 3 | 수동 소자 크기 | L2 **PART-S04** 0603 기본, 부족하면 사유 기록 후 0402 | `rules/soft-rules.md` |
| 4 | 가격 | `price {proto: {qty, unit_usd, source}, prod: {qty, unit_usd, source}, jlc_extended_fee_usd}`. proto 수량 = spec `overview.quantity`, prod 수량 = spec 값 또는 없으면 1,000. 순위는 prod 단가 | 계획 Task 1 |
| 5 | 디레이팅 (L2) | **PART-S05** IC 권장 동작 조건, **S06** 커패시터 정격 ≥ 동작 × 2, **S07** MLCC DC 바이어스 실효 용량 기록, **S08** 저항 전력 ≤ 50%. 위반 → `conditional` + 규칙 ID | `rules/soft-rules.md` |
| 6 | 엘레파츠 | 핵심 부품만 `distributors.eleparts {stock, price_krw, url, date, recheck: true}`. 순위 영향 없음(참고) | 계획 Task 1 |
| 7 | 조건 누락 | 입력 전압 등은 spec에서 **최악 조건 유도**(`from: spec`) 또는 가정(`from: assumed`, 판정 최대 conditional). 부하 전류처럼 종류별 필수 조건이 spec으로도 안 나오면 `blocked` | `rules/parts-criteria.md` PART-C00, 6.1 대체 |
| 8 | 조건별 판정 기준 | 부품 종류별 기준 파일 **`rules/parts-criteria.md`** (PART-C 번호, 사용자 피드백으로 수정). 처음 범위: 전원 IC(LDO·벅·부스트·충전), 스위칭·보호(MOSFET·다이오드·TVS). 결과에 `criteria: [{id, result: pass|warn|fail|unchecked, detail, source}]` | 계획 Task 1 |

배경 (8번): "3.3V LDO 추천" 요청은 USB 전원이냐 배터리냐에 따라 드롭아웃 중요도가 달라 보이지만, 사용자 판단대로 **조건에 맞는지 판정은 parts**, **조건(전원·부하 전류)을 정하는 건 요청자(sch-pcb)**. Claude·Codex 교차 검토 결론이 같았다. 두 쪽 모두 "USB면 드롭아웃 무관"은 VBUS 강하·앞단 다이오드 때문에 위험하다고 지적 → 검사를 조건으로 끄지 않고 항상 최악 조건에서 계산(PART-C01).

`conditions` 형식 변경 (7장 대체): 값마다 출처.
```yaml
conditions:
  vin_min_V: {value: 3.0, from: spec, path: power.source, note: "Li-Po 방전 종지 (배터리 데이터시트 출처)"}
  iout_max_mA: {value: 300, from: request}
```

검사기 추가 규칙: `criteria[].id`가 `rules/parts-criteria.md`·`soft-rules.md`에 있는 ID, `criteria` 결과 `fail` → `verdict: fail`, `warn` → `verdict`가 `pass`면 오류, `conditions[*].from`이 `assumed`인데 `verdict: pass` → 오류, `read_from_graph: true` 값이 있는 부품이 `pass` → 오류, 핵심 부품은 `package`·`footprint`·`hand_solder`·`price` 필수, `distributors.eleparts`는 핵심 부품에만 필수.

## 17. 데이터시트 실제 보관 · 구매 정보 · 단가 산정 (사용자 요구 2026-12-01, 실측 뒤)

배경: 실측에서 데이터시트 URL이 비거나(앰프) 다운로드 전에 끝나 PDF가 하나도 남지 않았다. 확인(2026-12-01): TI·Richtek·Diodes 공식 PDF는 게시판 방식으로 받아짐, analog.com은 이 PC에서 연결 불가, 같은 부품의 LCSC 사본 PDF는 받아짐.

| # | 항목 | 결정 |
|---|---|---|
| 1 | 다운로드 범위 | 승인 부품(`approval.by: agent` 또는 `decision: approved`) 전부. 게시판이 `done` 때 받는다(지금 구조 유지) [내 판단: 탈락·미승인 후보까지 받으면 폴더가 섞임] |
| 2 | 파일명 | **`<기능>_<제조사>_<부품 풀네임>.pdf`** [사용자]. 기능 = 고정 영문 분류표 `part_class`(아래), 제조사 = `manufacturer`에서 공백 제거, 풀네임 = 실제 구매 때 입력하는 주문 품번 `order_mpn`(예: `MAX98357AETE+T`, `TLV75533PDBVR`). 파일명에 못 쓰는 문자(`\ / : * ? " < > |`, 제어 문자)는 `-`. 예: `LDO_TexasInstruments_TLV75533PDBVR.pdf` |
| 3 | 공식 사이트 실패 | **유통사 사본으로 대체 + 표시** [사용자]. 에이전트는 `datasheet.url`(공식)과 가능하면 `datasheet.copy_url`(LCSC 등 사본)을 함께 적는다. 게시판은 공식 → 사본 순으로 받고, 사본이면 파일명 끝에 `_copy`. 수치를 사본에서 읽었으면 판정 최대 conditional + PART-S02 사유. 둘 다 실패하면 `datasheets.json`에 오류, `bus.log`, `bus.py status`에 "데이터시트 없음" 표시 |
| 4 | 구매 정보 (BOM 에이전트로 넘김) | **모든 승인 부품**에 `purchase` — **엘레파츠·LCSC·DigiKey·Mouser 4곳 모두 조회** [사용자, 승인 때 추가]. 구매처마다 `{url, price_breaks [{qty, unit_price}], currency, moq, stock, date, recheck: true}` (LCSC는 `code: Cxxxx` 추가). 못 찾은 곳은 `{unresolved: true, note}`. **엘레파츠에 가격이 없으면 LCSC 상품 링크 필수** [사용자], LCSC도 없으면 DigiKey·Mouser 링크 중 하나 이상 필수. 판정 최대 conditional(가격·재고 미확인 시) |
| 5 | 단가 산정 | **수량별 단가 + 원화 환산 + 고정비 배분** [사용자]. 에이전트는 원자료만 적는다: 가격 구간(`price_breaks`), MOQ, JLCPCB Extended 부품비, 환율 `fx {usd_krw, source, date}`. 계산은 LLM이 하지 않고 **스크립트**(`scripts/parts_cost.py`)가 한다 [내 판단: 산술 오류 방지]. 결과는 게시판이 `done` 때 `02-PCB/05-Datasheet/parts_cost_<req_id>.yaml`로 쓴다 |

**단가 계산식** (부품 1개 기준, 보드당 수량은 BOM 에이전트가 곱함):
- 수량 N(시제품 = spec `overview.quantity`, 양산 = spec 값 또는 1,000), 구매 수량 `B = max(N, MOQ)`.
- 구간 단가 `p(B)` = `price_breaks`에서 `qty ≤ B`인 가장 큰 구간의 단가.
- `effective_unit = p(B) × B / N + extended_fee / N` (원래 통화), 원화 = × `usd_krw`.
- 가격 구간이 있는 구매처마다 계산한다(엘레파츠는 원화 그대로). 구매처 선택은 BOM 에이전트.

**고정 분류표 `part_class`** (`shared/contracts/parts.md`에 두고 필요하면 추가): `LDO, Buck, Boost, BuckBoost, Charger, LoadSwitch, PowerMux, MOSFET, Diode, TVS, Fuse, AudioAmp, Microphone, Speaker, MCU, Module, Sensor, Connector, Crystal, LED, Switch, Encoder, Battery, Inductor, Capacitor, Resistor, Other`.

**함께 고치는 실측 문제** (평가 문서 3차): 가격·유통 항목의 `unresolved` 허용(검사기), `--resume` 실행 비용 집계 확인.

## 18. 승인 비교표 · 선정 과정 기록 · 승인 메모 (설계 인터뷰 2026-12-03, 실측 4차 뒤)

배경: 실측 4차(R-20261203-0001) 승인 카드에서 사용자가 한 줄 요약만으로는 결정할 수 없었다. 자체 소비 전류·최대 출력 전류·PSRR·드롭아웃·패키지 크기·제조사·단가 표와, **전형 회로·핀맵·패키지 도면 이미지**가 필요했다. 또 에이전트가 웹에서 PDF 본문을 못 읽어 abs max·θJA 등을 unresolved로 남겼는데, 같은 PDF를 직접 열자 모두 찾을 수 있었다. 사용자는 선정 과정(검토한 부품·탈락 이유·순위 기준)도 기록으로 남기길 원했다. 수동으로 만든 첫 예: `projects/interview-test/02-PCB/_temp/R-20261203-0001/compare/`.

| # | 항목 | 결정 |
|---|---|---|
| Q1 | 그림 담당 | **에이전트 + 전용 스크립트** [사용자]. parts에 Bash를 `python scripts/ds_figure.py` 한 명령으로만 허용(`agents.yaml` `allowed_tools: Bash(python scripts/ds_figure.py:*)`). 에이전트가 쪽·영역을 정해 자르고, 잘린 PNG를 Read로 직접 보고 틀리면 다시 자른다 |
| Q2 | 후보 PDF | **후보 전부 `02-PCB/_temp/<req_id>/datasheets/`** [사용자]. `ds_figure.py fetch`로 받고(공식 → 사본 순, 게시판과 같은 규칙), 에이전트는 **받은 PDF를 Read(pages)로 직접 읽어** 수치를 확인한다(웹 본문 추출 실패 대책). 승인된 것만 지금처럼 게시판이 `05-Datasheet/`에 확정 보관 |
| Q3 | 비교 항목 | **분류별 고정표 + 에이전트 추가** [사용자]. `rules/parts-compare.md`: 공통 항목(제조사·주문 품번·패키지 크기·전형 회로 외부 부품·전형 회로 그림·핀맵 그림·패키지 그림·단가·재고) + `part_class`별 필수 항목(예: LDO = IQ, 셧다운 전류, 최대 출력 전류, 드롭아웃(typ/max·조건), PSRR, 출력 노이즈, abs max 입력, θJA). 사용자가 고친다. 에이전트는 조건상 중요한 항목을 더할 수 있고, 표에 없는 분류는 항목을 정해 `compare.proposed_items`로 제안 |
| Q4 | 선정 과정 | **검토한 부품 전부** [사용자]. 결과 YAML 최상위 `considered[]`: 검색에서 본 부품까지 `{mpn, manufacturer, found_by: claude\|codex\|previous, outcome: candidate\|excluded, reason, source{url, date}}`. 비교표 맨 위에 "조건 → 검토한 부품 → 탈락 이유 → 순위 기준" 요약 |
| Q5 | 승인 메모 | **답에 메모 칸** [사용자]. `bus.py answer <id> 1,2 --note "..."` → 요청 `answer_note` → 재개 지시문 "사용자 메모: …". 에이전트는 부품별 `approval.note`로 기록하고, 이전 승인 부품 재사용(15장) 때 note를 읽어 용도를 맞춘다 |
| Q6 | 비교표 형식 | **HTML 한 파일, `02-PCB/05-Datasheet/compare_<req_id>.html`** [사용자], 그림 내장(base64). 승인 카드 `question` 끝에 경로 표시. 잘린 그림·후보 PDF는 `_temp/<req_id>/` |

**구성 [내 판단]**
- HTML은 에이전트가 직접 쓰지 않는다. 에이전트는 `_temp/<req_id>/compare.yaml`(행 = 항목, 열 = 후보, 칸 = `{value, source{url, loc, date}}` 또는 `unresolved`; 그림 칸 = PNG 경로)을 쓰고, `ds_figure.py html`이 HTML을 만든다(형식 일정, 값마다 출처 쪽 표시, 단가는 `parts_cost.compute`로 계산해 넣음 — LLM 산술 금지 원칙 유지).
- `ds_figure.py` 하위 명령: `fetch <url> <out.pdf>`(http(s)만, 50MB 상한, `%PDF` 확인), `find <pdf> <text>`(쪽·좌표 — 그림 제목 위치 찾기), `crop <pdf> <page> <x0,y0,x1,y1> <out.png> [--dpi 200]`, `page <pdf> <page> <out.png>`(저해상도 전체 쪽, 영역 고르기용), `html <compare.yaml> <out.html>`. 쓰기 경로는 `projects/*/02-PCB/_temp/` 와 `05-Datasheet/compare_*.html`로 제한(스크립트가 검사).
- 게시판 검사: 핵심 부품 승인 카드(`needs_approval` + pending 부품)인데 `05-Datasheet/compare_<req_id>.html`이 없으면 결과 거부(재시도). `considered[]`는 계약 검사(필수 키·enum, 결과 `parts`의 MPN은 `outcome: candidate`로 포함).
- 비용: 쪽 렌더링·Read(이미지)로 실행당 토큰 증가 예상. 그림은 후보당 3장, 재시도는 그림당 1회까지로 프롬프트에 제한.
- 도구: PyMuPDF(사용자 승인 설치 2026-12-03, `pip install --user pymupdf`). 실행은 `python -P -E`(user site 허용, 현재 폴더 경로 제외).

**표 형식 v2 (2026-12-03 사용자 피드백, 실측 5차 후)**: 맨 위 최종 추천(`recommend`) → 조건 영어 표 → 검토한 부품 3~5개(부품명·제조사·사유) → 비교표. 선정 과정 문단·검증 기록·계산 행(출력 유지 입력 하한·접합 온도)·θJA 행 제거. 숫자는 `값 단위 (typ)`, 범위는 `min~max`, 원문 표기(3.000) 유지. 패키지는 L·W·H + 도면 한 칸, 외부 부품은 전형 회로 칸에 합침. Codex 대조는 숫자 집합 포함 관계로 판정(필드·표기 차이는 같음), 다른 칸만 '불일치' 링크 → 맨 아래 사유. 양산 단가 100개. 규칙 `rules/parts-compare.md` v2.

**표 형식 v3 (같은 날 피드백 2차)**: 표 안 글(항목 이름·value·cond·loc)은 데이터시트 영어 원문, 쪽 번호는 PDF 그 쪽 링크(`#page=N`, 05-Datasheet 확정 사본 우선), 조건 표 삭제, 패키지 칸은 값만(`brief`), 치수·도면은 mm만, 데이터시트를 못 찾으면 제조사 공식 사이트 검색.

**구현 순서 (계획에 Task 15~)**: ① `rules/parts-compare.md` 초안(사용자 검토) ② `ds_figure.py` + 시험(네트워크 없이, 작은 PDF 생성해 crop·find·html) ③ 계약 `considered[]`·`approval.note`·`compare` + 검사기 ④ `bus.py answer --note` + 재개 지시문 ⑤ 게시판 비교표 존재 검사 ⑥ `agents.yaml` Bash 패턴 + parts 프롬프트 ⑦ 실측 1회(사용자 승인 후).

### 18.1 비교표 정확성 검증 (사용자 요구 2026-12-03: "비교표는 선정 기준이므로 데이터시트와 정확히 일치해야 한다. 최종 비교표는 검토 필수, Codex 교차 검증")

| # | 항목 | 결정 |
|---|---|---|
| Q7 | Codex 교차 검증 | **독립 추출 후 대조** [사용자]. Codex가 Claude 값을 보지 않고 같은 PDF(`_temp/<req_id>/datasheets/`)에서 같은 항목표(`rules/parts-compare.md` + 에이전트 추가 항목)를 따로 채운다. 게시판 하위 요청 `codex.parts_compare`(14장 Codex 동반과 같은 방식, 읽기 전용) |
| Q8 | 불일치 처리 | **원문 재확인 후 남으면 표시** [사용자]. Claude가 해당 쪽을 다시 읽어 판정(근거 문구 포함). 그래도 갈리면 비교표 칸을 빨간 "불일치"로 두 값·쪽을 모두 보이고, 승인 카드 질문에 "확인 필요 N건" |

**칸 기록 규칙 [내 판단, 정확성 확보용]**
- 칸마다 `{value, unit, kind: min|typ|max|range, cond(시험 조건), source{file, page, loc(표·그림 번호), quote(원문 문구 그대로)}}`. 데이터시트에 쓰인 그대로 적고 단위 변환·반올림·typ↔max 혼동 금지. 그래프에서 읽은 값은 `read_from_graph: true`(표에 "그래프" 표시).
- **계산값**(3.3V 유지 하한 = Vout + Vdo max, 접합 온도 = Ta + Pd×θJA, 단가 등)은 에이전트가 쓰지 않는다. 스크립트가 원값 칸을 참조해 계산하고 표에 "계산: 식"으로 표시.

**검증 3단계 (모두 통과해야 HTML 생성, 결과는 비교표 하단 "검증 기록"에 남김)**
1. **기계 확인** — `ds_figure.py verify`: 칸마다 `quote`가 `file`의 `page` 텍스트에 있는지(공백·하이픈·특수 기호 정규화 후 부분 일치), `value`가 `quote` 안에 있는지. 실패 칸은 "원문 미일치"로 표시하고 에이전트가 고친다. 텍스트 추출이 안 되는 쪽(그림·스캔)은 "기계 확인 불가"로 표시하고 2·3단계 결과로만 판단.
2. **Codex 독립 추출 대조** — 같은 항목의 Codex 값과 칸마다 비교(값·단위·kind·조건). 다르면 Claude가 원문 재확인(Q8).
3. **최종 검토** — 에이전트가 HTML을 만들기 전 칸 전체를 다시 훑어(재확인한 칸·계산값 입력·그림이 해당 부품·패키지 변형과 맞는지) 결과 JSON `checks[]`에 `{name: compare-review, result, detail}`. 최종 결정은 사용자가 승인 카드에서 한다.
- 게시판 검사: `compare_<req_id>.html`과 `compare.yaml`의 검증 기록(1·2단계 결과)이 없으면 승인 카드 거부. Codex가 실패하면 비교표에 "Codex 교차 검증 없음: <사유>"를 크게 표시하고 카드 질문에도 표시(14장 규칙과 같음).
- 비용: Codex 1회 추가 + 재확인. 정확성 우선 [사용자].

**구현 순서 갱신**: 18장 ①~⑦에 ⑤-1 `ds_figure.py verify` + 시험, ⑤-2 `codex.parts_compare` 주제·Codex 프롬프트(독립 추출, 같은 항목표·같은 칸 형식) + 대조 스크립트(`ds_figure.py diff`) 추가.

### 18.2 사양 요약 — 다른 에이전트용 (사용자 요구 2026-12-04: "다른 에이전트가 비교표에서 사양을 가져가되 토큰을 가장 적게")
- 게시판이 parts `done` 때 승인 부품마다 `02-PCB/05-Datasheet/specs/<order_mpn>.yaml` (`ds_figure.write_specs`). 원천은 검증된 `compare.yaml`(원문 대조·Codex 교차 검증·최종 검토를 거친 값).
- 한 부품 한 파일, 항목당 한 줄 `"값 | 조건 | p.쪽"`(quote·loc·그림·구매처 값 제외, 그림은 `figures` 한 줄에 쪽만). 약 25줄 ≈ HTML(이미지 base64 수 MB)·parts_verified(부품당 ~90줄)보다 훨씬 작다.
- 다른 에이전트는 이 파일만 먼저 읽고, 없는 항목만 데이터시트 PDF의 그 쪽을 연다. 승인 전 부품은 파일이 없다(승인 부품만 설계에 쓴다). 단가는 `parts_cost_<req_id>.yaml`.
