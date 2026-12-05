# 부품 방식 카드·분류 세분화 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`).

**Goal:** 부품 검증 에이전트가 부품을 찾기 전에 기능별 "방식"을 장단점·추천과 함께 사용자에게 고르게 하고, 고른 방식에 맞는 부품만 분류·중분류·조합 단위로 비교하게 한다.

**Architecture:** 방식 지식은 `rules/parts-methods.md`(기능 → 방식 후보·장단점·결정 근거) 한 곳에 둔다. parts.select는 1차 실행에서 방식 카드(`needs_approval`, multi 선택지 `"<기능>: <방식> — <한 줄>"`)를 내고, 답을 `_temp/<rid>/methods.yaml`에 기록한 뒤 그 방식의 부품만 조사한다. 비교 문서 그룹은 `part_class`(+ `subclass`), 조합(스피커+앰프, 로터리+택트)은 pair 그룹으로 만든다. 게시판 코드 변경은 검사 규칙(subclass·pair·methods 기록) 최소한만.

**Tech Stack:** Python 3.13, PyYAML, unittest (`python -m unittest scripts.<test>` 저장소 루트에서), 기존 `scripts/bus_flow.py`, `scripts/ds_figure.py`, `scripts/check_parts_verified.py`.

**Spec:** `docs/design/2026-12-06_method-selection-interview.md` + 사용자 피드백 `docs/evaluations/2026-12-05_mech-agent-run.md` "사용자 피드백 2".

## Global Constraints
- 요구사항 에이전트는 기능만 확인받는다. 방식 선택은 부품 검증 에이전트의 방식 카드에서 (결정 1).
- 방식 카드는 부품 조사 **전** (결정 2). 카드 선택지마다 장단점과 추천 표시.
- 배터리: 기구 공간에 들어가는 배터리와 사용 시간에서 계산한 필요 용량을 둘 다 보여 주고 충돌하면 사용자가 고른다 (결정 3).
- 서로 다른 분류는 한 비교표에 넣지 않는다. 커넥터는 중분류(USB-C, Pogo, BatteryJST, PinHeader, PinSocket …)마다 비교표.
- 인터페이스 부품(`interface: true`) 패키지 치수 데이터시트 필수 (Task 11 규칙 유지).
- 값마다 데이터시트 쪽·원문, 추측 금지. 실제 `claude -p`·Codex 실행 금지(비용, 실측은 사용자 승인 후 별도).
- 한국어 문서. 커밋 끝 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. `.superpowers`는 add 하지 않음.

## Review Focus
1. 방식 카드 답이 일부 기능만 골랐을 때 → 안 고른 기능은 추천 방식으로 가지 않고 다시 묻는다(재카드), 조용히 추천값으로 채우지 않음.
2. 이미 방식이 정해진 요청(지시문·spec에 명시, 예: 사용자가 품번 지정) → 방식 카드를 건너뛴다.
3. 조합 후보(스피커+앰프)의 한쪽만 승인 → 조합 전체를 승인하지 않은 것으로 처리.
4. subclass 없는 기존 Connector 비교표(예전 프로젝트) → 그대로 동작(하위 호환).
5. 배터리 공간 정보가 요청에 없을 때 → 공간 기준 비교를 건너뛰지 말고 blocked(기구 공간 필요) 또는 필요 용량만 + 경고.

---

### Task 1: 방식 지식 파일 `rules/parts-methods.md`
**Files:** Create `rules/parts-methods.md`; Modify `.claude/agents/parts.md`(먼저 읽을 것 목록).
- 기능별 항목: `무선(안테나)`: PCB 안테나 / 외장 안테나 커넥터(U.FL) / 안테나 없음(외부 안테나 패드) — 결정 근거(케이스 재질·금속 근처·통신 거리·인증). `음성 입력(마이크)`: 아날로그 마이크+코덱(I2S) / 아날로그 마이크+MCU ADC / PDM 디지털 MCU 직접 / I2S 디지털 MEMS — 근거(MCU PDM·I2S 지원, 웨이크워드 엔진, 음질, 핀 수). `소리 출력(스피커)`: 목적(알림음/음성/음악)에 따라 앰프 없음(버저·피에조) / 아날로그 앰프 / I2S 디지털 앰프 — 스피커와 앰프는 임피던스·정격 출력 매칭으로 한 조합. `누름 다이얼`: 푸시 엔코더 단일 / 로터리 엔코더 + 택트 스위치 조합 — 근거(높이·축 길이·조립·단가). `배터리`: 공간 우선 / 용량 우선 → 둘 다 비교(결정 3). `커넥터`: 중분류 목록과 중분류별 비교 항목 지시.
- 각 항목: 방식, 장점, 단점, 추천 조건, 필요한 요구사항 정보(없으면 카드 질문에 포함).
- [ ] 파일 작성, parts.md "먼저 읽을 것"에 추가, 커밋.

### Task 2: 방식 카드 절차와 기록 (parts.select)
**Files:** Modify `.claude/agents/parts.md`, `scripts/bus_flow.py`(검사), `scripts/test_bus.py`.
**Interfaces:** Produces `_temp/<rid>/methods.yaml`: `{functions: [{function, choice, options[{method, pros, cons}], recommend, decided_by: user|request, note}]}`.
- parts.md 절차 0단계(Codex 동시 탐색보다 먼저): 요청 기능마다 `rules/parts-methods.md`로 방식 후보를 만들고, 요청·spec에 방식이 이미 정해졌으면(`decided_by: request`, 근거 인용) 건너뛴다. 남은 기능이 있으면 `needs_approval` 카드: `id: method-select`, `multi: true`, question "기능별 방식을 하나씩 고르세요 — 근거: <P>/02-PCB/_temp/<rid>/methods.yaml", options `"<기능>: <방식> — <장점 한 줄> (추천)"`(추천 방식에만 "(추천)", 쉼표 금지). 방식 카드 동안 부품 조사·Codex 탐색을 하지 않는다.
- 재개 답: 기능마다 정확히 하나가 골라져야 한다. 빠진 기능·중복이면 그 기능만 다시 카드(Review Focus 1).
- `bus_flow`: parts.select가 `needs_approval`인데 `approvals[0].id == method-select`이면 `methods.yaml` 존재 검사(없으면 결과 거부). 부품 승인 카드(`parts-approval`) 전에 `methods.yaml`의 모든 기능 `choice`가 채워졌는지 검사.
- 시험: methods.yaml 없음 → 거부, choice 빈 기능 → 부품 승인 카드 거부, decided_by request만 → 통과.
- [ ] 실패 시험 → 구현 → 통과 → 커밋.

### Task 3: 커넥터 중분류·조합 그룹
**Files:** Modify `scripts/check_parts_verified.py`(+`subclass`, `pair`), `shared/contracts/parts.md`, `scripts/bus_flow.py::_compare_missing`, `scripts/ds_figure.py`(그룹 이름), `rules/parts-compare.md`(Connector 중분류 행·Pair 행), `.claude/agents/parts.md`, 시험.
**Interfaces:** parts_verified 부품 `subclass`(Connector 필수: `USB-C|Pogo|BatteryJST|PinHeader|PinSocket|FPC|Other`); 최상위 `pairs: [{id, function, mpns: [..], match: {..}}]`. 그룹 폴더 `compare_<part_class>-<subclass>/`, pair 그룹 `compare_Pair-<id>/`(열 = pair id, 행: 스피커 임피던스·정격 출력, 앰프 해당 임피던스 출력, 매칭 판정 / 로터리+택트: 높이·축 길이·실장 면적).
- `_compare_missing`: Connector는 subclass별 그룹 필수(subclass 없는 예전 단일 표는 하위 호환). pair 부품은 각자 분류 그룹 + pair 그룹 둘 다.
- 승인: pair의 한 부품이라도 rejected면 pair 전체 rejected로 기록(parts.md 재개 규칙, Review Focus 3).
- [ ] 실패 시험 → 구현 → 통과 → 커밋.

### Task 4: 배터리 공간·용량 이중 비교
**Files:** Modify `.claude/agents/parts.md`, `rules/parts-compare.md`(Battery 행), `scripts/ds_figure.py`(calc 행) 또는 `scripts/parts_cost.py` 옆 작은 계산, 시험.
- 요청 `conditions`: `battery_envelope_mm: [L, W, H]`(기구가 줌), `runtime_h`, `avg_current_ma`(spec). 필요 용량 = runtime_h × avg_current_ma / 0.8(방전 여유 — 값 출처는 규칙 파일 ID로). 비교표 calc 행 `fits_envelope`(pkg_l·w·h ≤ envelope), `required_mah`, `capacity_margin`.
- envelope가 없으면 결과 `blocked` + missing `{kind: battery_envelope, why}` (Review Focus 5). runtime 정보가 없으면 필요 용량 행은 unresolved + 경고.
- 카드: 공간 적합 최대 용량 1안과 필요 용량 충족 1안이 다르면 둘 다 선택지에 "(공간 우선)"·"(용량 우선)" 표시.
- [ ] 실패 시험 → 구현 → 통과 → 커밋.

### Task 5: 요구사항 인터뷰 — 기능 확인 강화
**Files:** Modify `.claude/skills/requirements-interview/SKILL.md`, `checklist.yaml`, `shared/contracts/spec.md`, `scripts/check_spec_contract.py`+시험(필드 추가 시).
- 방식은 묻지 않는다. 대신 방식 카드에 필요한 기능 정보를 확인: 무선(통신 거리, 케이스 재질·금속 근처 여부), 음성 입력(용도: 웨이크워드/녹음/통화), 소리 출력(목적: 알림음/음성/음악, 크기 기대), 사용 시간(runtime_h)과 사용 패턴(평균 전류 추정 근거), 누름 다이얼 여부. spec `functions[]`에 `purpose`·`constraints`로 기록.
- 3단계 일관성 검토에 "방식은 부품 단계에서 카드로 정함" 안내 한 줄.
- [ ] 수정 → 계약 검사 시험 통과 → 커밋.

### Task 6: 정리·문서
- HANDOFF·architecture에 방식 카드 흐름 한 단락, `shared/bus/bus.md` 카드 종류 추가. 실측(interview-test 재실행)은 사용자 비용 승인 후 별도.
- [ ] 커밋.
