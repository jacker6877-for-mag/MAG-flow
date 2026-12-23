# 메인 감독 `main.start` 실제 실행 1회 (2026-12-23)

## 결론
- 계약 검사 → 기능 추출 → 단계 계획 → 승인 카드까지 한 번에 끝났다. 비용 **$0.78**, 2분 25초, opus 1회, 재개 0회.
- 기능 13개의 근거 경로 49개가 모두 spec에 실제로 있다. 지어낸 기능은 없다.
- **결함 2건을 찾아 고쳤다.** ① 메인이 쓴 `plan.yaml`이 YAML 문법 오류로 읽히지 않았다(승인 뒤 실행기가 메인을 깨우지 못하는 상태). ② 그 오류가 30초 동안 `bus.log`에 509줄 찍혔다.
- 단계 자동 진행(`main.step`)은 아직 실제로 돌리지 않았다. 고친 뒤의 `main.start`도 다시 돌리지 않았다.

## 실행
- 프로젝트: `projects/main-run/`(git 제외). `init_project.py`로 새로 만들고 `interview-test`의 `00-Spec/spec.yaml`·`spec.md`만 복사했다. 원본은 건드리지 않았다.
- 명령: `bus.py post --project main-run --topic main.start --from user --input spec=00-Spec/spec.yaml --goal "interview-test 최초 분할"` → `bus.py run --project main-run --agents main --once`
- 코드: 커밋 `85adcef`.

| 항목 | 값 |
|---|---|
| 비용 | $0.784 (`events.jsonl`의 `cost_usd`) |
| 시간 | 16:24:14 → 16:26:39 (2분 25초) |
| 진행 보고 | contract → functions → plan → ask_approval (4단계 모두) |
| 계약 검사 | block 0, route 12, allow 2, warn 0, inferred 1 |
| 기능 | 13개 (F01~F13), 근거 경로 49개 중 spec에 없는 것 0 |
| 단계 | 11개 + 게이트 3개. `firmware`·`bom`은 `no_owner` |
| 결과 상태 | `needs_approval` (카드 질문 2개) |

## 확인한 것
- **계약 검사**: `98-Bus/main/contract.json`에 저장됐고 수치가 `check_spec_contract.py`를 직접 돌린 결과와 같다.
- **기능 목록**: spec에 `functions[]`가 없어 본문에서 뽑았다. 근거 경로 49개를 스크립트로 spec과 대조해 모두 찾았다. `inferred` 값(`outputs.exposed_parts[3]`, 마이크 구멍)에서 나온 F12는 `inferred: true`이고 기구 단계의 확인 항목에 들어갔다.
- **단계 계획**: `bus.py next`가 지금 시작할 수 있다고 내는 단계(`parts_1`, `mech_concept`)와 카드의 "먼저 시작"이 같다. `pcb`는 `hold_on: [schematic, mech_concept]`(route 값 `power.power_tree`·`pcb.connectors`·`production.layers`·`pcb.board_outline.source`에 기댐).
- **route 항목 12개**: 담당별로 나뉘었다. `user` 담당(`certification.standards`)은 카드 질문으로, `fw` 담당 2개는 `fw_requirements`로, `bom` 담당은 `bom` 단계 확인 항목으로 갔다.
- **예상 비용**: `bus.py cost`가 단계마다 `n: 0`을 냈고(워크트리의 `projects/`에 다른 프로젝트 기록이 없음) 메인은 모두 `{value: null, basis: 기록 없음}`으로 옮겼다. 값을 지어내지 않았고, 카드에 "예상 합계가 $0이므로 메모에 예산 금액을 적어 주세요"라고 썼다. 실제 중앙값이 있을 때의 동작은 이 실행으로 확인되지 않는다.
- **거부된 도구 호출**: 요청 파일·결과 JSON에 거부 기록이 없다(실행기가 거부 횟수를 따로 남기지 않아, 세션 기록까지는 보지 않았다).

## 찾은 결함과 조치
1. **`plan.yaml`이 YAML로 읽히지 않음** — `spec_refs: [..., outputs.exposed_parts[0], ...]`처럼 흐름 목록 안에 따옴표 없는 `[0]`을 썼다(9행). 메인은 쓴 뒤 확인하지 않았고, `bus.py cost`·`inbox`는 깨진 계획을 "계획 없음"으로 조용히 넘겼다. 이대로 사용자가 승인하면 메인이 단계를 시작한 뒤 실행기가 `plan.yaml`을 못 읽어 메인을 다시 깨우지 못한다.
   - 고침: `bus_main.plan_error`를 더해 `bus.py inbox`·`cost` 출력에 `error`를 낸다. `main.md` 4번에 "쓴 뒤 `inbox`를 불러 `error`가 있으면 고쳐 쓴다, 목록 안의 `[ ] , : #`이 든 글은 따옴표"를 넣었다.
2. **`bus.log`에 같은 오류가 tick마다 찍힘** — 30초에 509줄.
   - 고침: 같은 파일 상태(경로 + 수정 시각)로는 한 번만 찍는다.
   - 시험: `scripts/test_bus_main.py`의 `PlanErrorTest` 2개. `scripts.test_bus_main` 54개 통과.

## 남은 것 (고치지 않음)
- 승인 카드의 질문이 한 줄로 매우 길다(기능 13개 + 단계 흐름 + 보류 + 비용). 대시보드·휴대폰에서 읽기 어렵다. 계획 요약을 보고서 파일로 빼고 카드에는 결론과 경로만 두는 편이 낫다.
- 비용 기록이 없으면 예상 합계가 `$0`으로 표시된다. "예상 불가"로 적는 편이 오해가 없다.
- `plan.yaml` 형식 검사 스크립트는 여전히 없다(설계 9장에서 미룸). 이번 결함은 YAML 문법만 잡는다. 필드 이름·상태 값이 틀린 것은 잡지 못한다.
- 게이트 단계(`gate_1` 등)의 `estimate_usd.basis`를 `게이트`로 쓴 것은 `main.md`에 없는 표기다(해는 없다).
