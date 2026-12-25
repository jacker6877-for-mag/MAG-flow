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

## 2차 실행 (2026-12-24, 사용자 승인 "둘 다 진행하고, 남은 것도 진행해")
결론: 고친 `main.md`로 `main.start` → 승인 재개 → `main.step`까지 한 번씩 돌았고 셋 다 뜻대로 끝났다. 하위 에이전트는 돌리지 않았다(`--agents main`).

- 프로젝트 `projects/main-run2/`(같은 spec 사본, git 제외). 코드: `99b6a36` + 이 커밋의 `main.md`(카드 문구).

| 실행 | 비용 | 결과 |
|---|---|---|
| `main.start` | $0.793 | 카드까지 2분 21초. `plan.yaml` 읽힘(`inbox`에 `error` 없음, `bus.log` 없음) |
| `main.start` 재개(답 `승인 / 보류`, 메모 `예산 5`) | $0.425 | `status: active`, `approved_usd: 5`, `events_done: 7`, `parts_1`·`mech_concept` 시작 |
| `main.step` 1회 | $0.610 | 사건 1건 처리, 사건 카드 I01, `events_done: 16` |

합계 $1.83 (요청 파일 `session_cost_usd`: `main.start` 1.218 + `main.step` 0.610).

- **카드 문구**: 계획 카드 질문이 169자가 됐다(1차는 기능 13개와 단계 흐름을 모두 늘어놓은 한 줄). 비용 기록이 없을 때 `$0` 대신 `예상 비용 기록 없음`으로 나왔다.
- **기능 수**: 이번에는 9개(1차 13개). 같은 spec인데 묶는 단위가 실행마다 다르다. 근거 경로 대조는 이번에 다시 하지 않았다.
- **단계 시작**: `bus.py start … --from main --goal`로 두 단계를 올렸고 goal에 기능·채울 값·확인 항목이 실렸다. `--agents main`이라 두 요청은 "받을 에이전트 없음" 카드가 됐다(의도한 것).
- **`main.step`**: `parts_1` 요청을 사용자 답으로 취소하자 실행기가 `main.step`을 올렸다(goal `사건 1건: R-20261224-0002#13 stage.parts_1 closed`). 메인은 `inbox`·`cost`를 읽고 `budget.spent_usd`를 0.4248로 옮긴 뒤, 세션이 없어 재시도할 수 없고 같은 실행기로 다시 시작해도 같은 결과라 조치 없이 사건 카드를 냈다(진단: 실행기 `--agents`에 `parts`가 빠짐 — 맞다). `parts_1`은 `failed`, 사건은 `carded`.
- **확인하지 못한 것**: 범위 확인(단계가 `done`으로 닫힌 뒤의 4가지 대조), 게이트 보고서, 재시도·수정 요청 조치, 예산 초과 카드, 한도 카드. 모두 하위 에이전트가 실제로 돌아야 나온다.

## 기능 목록 변동 검토와 3~5차 실행 (2026-12-24, 사용자 지시 "반영한 후에 다시 검증", "codex와 교차검증")
결론: 같은 spec에서 기능 목록이 13개 ↔ 9개로 달랐던 것은 `main.md`에 나누는 기준이 없어서였다. 원천 목록 방식으로 고친 뒤 3·4·5차는 기능 22개가 순서까지 같았고, 4·5차는 이름·단계 배정·보류까지 같았다.

| 실행 | `main.md` | 비용 | 기능 | 앞 실행과 다른 점 |
|---|---|---|---|---|
| 1차 | 기준 없음 | $0.784 | 13 | — |
| 2차 | 기준 없음 | $0.793 | 9 | 묶음이 다름, 단계 배정 다름 |
| 3차 | 원천 목록 + 빠짐 검사 | $0.840 | 22 | — |
| 4차 | + 빈 값 정의·이름 그대로·단계 배정 기준 | $0.908 | 22 | `source` 같음. 이름 11개·단계 배정 8개 다름(규칙을 바꿨기 때문) |
| 5차 | + 배터리를 기구 단계에 | $0.939 | 22 | `source`·이름 같음. 단계 배정은 `power.battery`만 다름(바꾼 규칙대로). `hold_on` 같음 |

- 대조 방법: spec에서 규칙대로 기대 `source` 목록을 뽑는 스크립트(저장소 밖 검증용)와 `plan.yaml`의 `functions[].source`를 비교했다. 3차는 `[없음]` 두 항목을 메인이 뺐고(규칙에 빈 값 정의가 없었다) 4·5차는 기대 22개와 순서까지 같다.
- 빠짐 검사: 값이 있는 spec 항목 51개가 5차에서 모두 기능 근거·`constraints`·`route_items` 중 하나에 실렸다(`unassigned` 0). 1·2차에서는 35개 안팎이 기능 근거에 없었다.
- **아직 실행마다 다른 것**: 기능이 아닌 항목을 `constraints`에 싣는 단위(`open_items` 통째 ↔ `open_items[1]`…)와 어느 항목을 `constraints`로, 어느 것을 기능 근거로 싣는지. 범위 확인의 기능 대조에는 영향이 없다.
- 4·5차 일치는 같은 규칙으로 한 번 비교한 것이다. 다른 spec으로는 돌려 보지 않았다.

### Codex 교차 검증 (codex exec, 읽기 전용, 1·2차 비교와 3차 규칙을 독립 검토)
| 항목 | 내 판정 | Codex | 결과 |
|---|---|---|---|
| 1·2차는 내용이 같고 굵기만 다르다 | 맞음 | 부분 — 1차에만 따로 있는 기능(저전력 깨우기·전원 보호·고장 처리·생산 시험)이 있어 단순 묶음 차이만은 아니다 | **불일치.** Codex 쪽이 정확하다. 범위 확인에서 따로 대조되느냐가 달라진다 |
| 근거 경로 49개 ↔ 45개 | 맞음 | 맞음(중복 포함해 셈) | 일치 |
| 2차에서 빠진 근거는 `mcu.compute`·`pcb.max_internal_V` 둘 | 맞음 | 틀림 — 세부 경로(`power.led_signal`, `power.rails[0]`, `firmware.fault_handling` 등)도 상위 경로로 뭉쳐졌다 | **불일치.** 나는 `<절>.<키>` 단위로 셌다. 세부 경로 단위로는 Codex가 맞다 |
| 지어낸 기능 없음 | 맞음 | 부분 — 생산 시험은 spec에 있지만 "제품 기능"은 아니다 | 부분 일치. 경로는 있고 성격이 다르다는 지적 |
| 생산 시험의 단계 배정이 1·2차에서 다름 | 맞음 | 맞음 | 일치 |
| 두 번 모두 근거에 안 잡힌 spec 항목이 있음 | 맞음 | 맞음(목록 38개) | 일치. 단 Codex 목록의 `sensors.inputs`·`mcu.compute`·`pcb.max_internal_V`는 1차에 있다(Codex 오류) |
| 규칙대로 뽑은 기능 목록 | 22개 | 24개(`outputs.display`·`outputs.actuators[0]`의 "없음" 포함) | 불일치 → 규칙에 빈 값 정의를 넣어 해소(4차부터 22개) |

Codex가 낸 규칙의 구멍과 조치:
- (치명) 단계 배정 기준이 없어 여전히 달라진다 → 반영(`stages` 기준). 5차에서 4차와 같음 확인.
- (중요) 빈 값·목록 항목 처리가 불명확, 이름을 줄여 쓰면 달라진다 → 반영(빈 값 정의, ⑧은 경로 하나에 기능 하나, 이름은 글 그대로).
- (중요) 원천 경로의 꼴이 다른 spec → 반영(`unassigned`에 적는다). 다른 spec으로 시험하지는 않았다.
- (치명) 보호·생산 시험·"없음"까지 기능으로 올린다, 제약과 기능을 나눠야 한다 → "없음"만 반영. 보호 항목을 기능으로 두는 것은 유지했다(작성자 판단: 범위 확인이 항목별로 되게 하려는 것이고, 사용자가 승인한 방향 "항목 하나가 기능 하나"다). 틀리면 `power.protection`을 `constraints`로 옮긴다.
- (중요) spec `functions[]`는 계약상 부품 방식 카드 입력용 선택 필드인데 메인이 기능 원천으로 쓴다 → 유지하되 "일부만 있을 수 있으니 ②~⑧도 한다"로 적었다. 요구사항 단계가 완전한 `functions[]`를 내도록 바꾸는 것은 요구사항 에이전트 쪽 일이라 여기서 하지 않았다(HANDOFF 다음 할 일).

## 기능 목록을 요구사항 단계로 (2026-12-25, 사용자 결정)
- 결정: ① 보호 항목은 기능이 아니라 제약 ② 요구사항 에이전트가 완전한 `functions[]`를 낸다 ③ `main-core` push·PR·병합.
- 한 일: spec 계약 v6(`functions[]` 필수, `function`·`from`·`needs`, 기능 원천 빠짐 검사, `--functions` 초안), 요구사항 스킬 4단계, `main.md`(기능을 다시 뽑지 않고 그대로 옮김, 단계는 `needs`로), `check_interface.py`(`hw`가 있는 기능만 배치 부품 요구).
- `interview-test` spec의 초안은 17개다(5차의 22개에서 보호 4개·생산 시험 1개가 빠짐).
- 확인: `test_check_spec_contract.py` 25건, `test_check_interface`·`test_bus_main` 73건, `test_bus`·`test_watch` 363건, 대시보드 29건 OK. 실제 `main.start` 실행은 하지 않았다(유료).
- Codex 검토(변경분, 읽기 전용) 지적 7건 반영: `functions`가 목록이 아니거나 `from`·`needs`가 비었거나 `from`에 원천이 아닌 경로가 있으면 block, `{value: […]}` 꼴 원천 풀기, `spec_refs`는 `from` 그대로(메인이 경로를 고르지 않음), 템플릿 구형 예시 정리, 체크리스트의 `functions[이름]` 표기 뜻을 스킬에 명시.
- 앞 절의 Codex 지적 중 "보호를 제약으로", "`functions[]` 계약과의 충돌"은 이 변경으로 해소됐다.

### 6차 실행 (2026-12-25, 계약 v6, 사용자 승인 "진행해")
- `projects/main-run6`: `interview-test` spec 사본에 `--functions` 초안 17개를 `functions[]`로 넣고 `contract_version: 6`. `main.start` $0.895, 승인 카드까지.
- 결과: `plan.yaml` 기능 17개의 이름·`from`·`needs`가 spec과 순서까지 같다. `spec_refs` = `from`. 단계 배정은 `needs` 규칙과 어긋남 0. `power.protection[0..3]`이 `constraints`(단계 `parts_1`·`schematic`·`pcb`)에 있다. `unassigned` 0, `bus.log` 없음, `inbox` 오류 없음.
- 한 번만 돌렸다. `functions[]` 초안을 손대지 않은 사본이라 요구사항 스킬이 이름·`needs`를 고친 spec은 확인하지 않았다.

## 남은 것 (고치지 않음)
- `plan.yaml` 형식 검사 스크립트는 여전히 없다(설계 9장에서 미룸). 지금은 YAML 문법만 잡는다. 필드 이름·상태 값이 틀린 것은 못 잡는다.
- 기능 22개는 겹치는 것이 있다(예: `firmware.features`의 상태 표시와 `outputs.indicators`의 LED·스피커). 단계 goal의 기능 목록이 길다(`parts_1` 17개 안팎).
- 요구사항 단계가 승인받은 완전한 `functions[]`를 spec에 넣으면 메인의 원천 목록 규칙은 ① 하나로 줄일 수 있다(요구사항 에이전트·spec 계약 변경 필요).
- 메인이 시작한 단계가 "받을 에이전트 없음"이 되면 사건이 생기지 않는다(사용자가 그 카드에 답해야 한다).
