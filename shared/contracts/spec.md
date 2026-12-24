# 전달 계약: 기능 명세서 (spec.yaml) — contract_version 6

| 항목 | 내용 |
|---|---|
| 생산자 | 요구사항 에이전트 (`/requirements-interview`) |
| 소비자 | 메인 감독 에이전트 (→ 기구 / 회로·PCB / 부품 / BOM / 펌웨어로 Task 분배) |
| 대상 파일 | `projects/<프로젝트>/00-Spec/spec.yaml` (사람용 `spec.md`는 계약 대상 아님) |
| 필드 규칙 원본 | `shared/contracts/spec.contract.yaml` — **이 문서와 다르면 YAML이 우선** |
| 검사 | `python scripts/check_spec_contract.py <spec.yaml> [--json out.json]` (종료 코드 0 = 수신 가능, 1 = 되돌림) |
| 자체 검사 | `python scripts/test_check_spec_contract.py` (25건) |

## 1. 언제 검사하나
- **생산자**: 4단계 승인 요청 **전**에 실행한다. block이 있으면 승인을 묻지 않고 먼저 해결한다.
- **소비자**: spec을 받으면 **Task를 나누기 전에** 실행한다. 결과 JSON을 Task 계획의 입력으로 쓴다.

## 2. 누락 시 동작 (필드마다 정함)

| 동작 | 의미 | 메인이 하는 일 |
|---|---|---|
| **block** | 이 값 없이는 어떤 Task도 시작할 근거가 없음 | 분배하지 않고 요구사항 에이전트로 되돌림 (빠진 경로 목록 첨부) |
| **route** | 진행은 가능, 담당 에이전트가 채울 값 | `owner` 에이전트에 "미정 해결" Task 생성, **그 값에 기대는 Task만 보류** |
| **allow** | 없어도 진행 (예: 일정·목표 단가를 사용자가 미정으로 승인) | 결과 JSON에 기록만 |

"없음" = 키 없음, `null`, `""`, 빈 목록. "미정" = `state: undecided|accepted_undecided` 또는 값이 `undecided`/`미정…`.
`allow_empty` 필드(등록부)는 빈 목록이 "해당 없음"이라는 뜻이라 유효하다. 단, 키 자체는 있어야 한다.
`each_requires` 필드는 목록의 항목마다 필수 키를 검사한다. "해당 없음"은 빈 목록이 아니라 `[없음]`으로 명시한다.

### block 필드 (요약)
`meta.project·version·status(=approved)·approved`, `overview.product_type·purpose`, `power.sources·input_range.min_V·max_V`,
`power.protection`(항목마다 `type`·`where`, 노출 커넥터별 ESD·역극성 등), `comms.wired·wireless`, `comms.host_link`(product_type에 "모듈"일 때),
`sensors.list`(센서마다 `range`·`accuracy`·`interval_s` — 부품 선정 기준, 단위 포함), `mcu.family`(미정이면 route→parts),
`mechanical.size.x_mm·y_mm·z_mm`, `production.pcb_maker`(L1 DFM 기준 공정),
`pcb.special_signals`(고속·RF·차동, 없으면 `[없음]`)·`pcb.max_internal_V`(절연·안전 규격 판단), `firmware.fault_handling`·`debug_lock`(출하 시 처리),
`production.parts_policy`(부품 에이전트 판단 기준), `functions`(기능 목록, 아래 2-1), `certification.standards`·`mandatory_cert`(판매 제품일 때 — `market`에 "내부용"이 없으면 검사, 미정이면 route→user), 등록부 4개(`user_specified_parts`, `consistency_checks`, `open_items`, `sources`) 키.

### route 필드 (담당)
`power.rails`→sch, `power.low_power`→parts, `power.per_module_peak_mA`→parts(모듈일 때), `outputs.exposed_parts`→mech,
`mechanical.concept`→mech, `firmware.features·framework`→fw, `certification.market`→user, `production.layers`→sch, `production.target_cost`→bom(미정 승인 시 allow),
`power.power_tree`→sch, `pcb.board_outline.source`→mech, `pcb.connectors`→sch, `mechanical.manufacturing.method`·`service`→mech, `firmware.modes`→fw, `verification.acceptance`→main, `verification.production_test`→sch, `verification.calibration`→fw(센서 있을 때), `mechanical.appearance`→mech, `overview.external_docs`→user. (`pcb.deliverables`는 allow)

### 2-1. 기능 목록 `functions[]` (v6)
사용자가 승인한 **완전한** 기능 목록이다. 메인은 spec에서 기능을 다시 뽑지 않고 이 목록을 그대로 쓴다.
- 항목: `{function, from: [spec 경로…], needs: [hw|mech|fw…], purpose?, constraints?}`. `needs`로 메인이 단계를 정하고(`hw` 부품·회로·PCB / `mech` 기구 / `fw` 펌웨어), 기구 인터페이스 검사는 `hw`가 있는 기능에만 배치 부품을 요구한다. `purpose`·`constraints`는 부품 방식 카드 입력이다(`rules/parts-methods.md`).
- 빠짐 검사(block): 기능 원천 항목 — `firmware.features[i]`, `power.charging[i]`, `outputs.indicators[i]`·`display`·`actuators[i]`, `sensors.list[i]`, `comms.wired[i]`·`wireless[i]`, `power.battery`, `firmware.update`, `mechanical.concept` 중 비지 않은 것 — 은 모두 어느 기능의 `from`에 있어야 한다. 여러 원천을 한 기능으로 합쳐도 된다. `from`에는 기능 원천 경로만 쓴다(다른 경로는 block).
- `power.protection`과 `verification.production_test`는 기능이 아니다(제약·route 항목으로 전달).
- 초안: `python scripts/check_spec_contract.py <spec.yaml> --functions`.

## 3. 값 해석 규칙
1. **추측·조용한 기본값 금지.** 메인과 서브에이전트는 빠진 값을 스스로 채우지 않는다. route Task로 담당에게 넘기거나 사용자에게 묻는다.
2. **source** — `user`(사용자 답변) / `reference`(레퍼런스·데이터시트) / `inferred`(추정).
   `inferred` 값은 "확인 필요"로 담당에게 넘기고, **사실로 쓰거나 L1 판단 근거로 쓰지 않는다.** 검사 결과의 `inferred` 목록이 그 대상이다.
3. **state** — `decided` / `undecided` / `accepted_undecided`(사용자가 미정인 채 진행을 승인).
4. **단위** — 수치 키에 단위 접미사(`_mm`, `_V`, `_mA`, `_uA`, `_bps`, `_s`, `_mAh`)를 붙인다. 단위 없는 수치는 해석하지 않고 생산자에게 묻는다.
5. **파생값** — 계산·판단으로 나온 값(전류 예산, 배치 가능 여부 등)은 `consistency_checks.detail` 또는 `basis` 필드에 근거를 적는다.
6. **출처** — 데이터시트·조회 수치는 `sources`에 `claim`·`url` 필수, `page`·`retrieved`(조회일) 권장. `claim`·`url`이 없으면 block.

## 4. 등록부 두 개 (누락과 모순을 섞지 않는다)

| 등록부 | 뜻 | 형식 | 메인 동작 |
|---|---|---|---|
| `open_items` (누락) | 아직 **말하지 않은** 것 — 질문·조사가 필요 | `{item, needed_by, owner?, state?}` | `needed_by` 시점 전에 owner Task 생성. owner가 없으면 메인이 정함 |
| `consistency_checks` 중 `result: fail` (모순) | **두 가지로 말한** 것 — 사용자 결정이 필요 | `{check, result, detail}` | **block.** 사용자가 정하기 전까지 분배하지 않음 |

`result: warn`은 모순이 아니라 "다음 단계에서 검증할 위험"이다. 메인은 해당 담당 Task의 확인 항목으로 넘긴다.

## 5. 승인·버전
- `meta.status: approved`인 spec만 받는다. `draft`는 block.
- spec 변경은 새 task_id로 `meta.version` +1, `meta.changelog`에 기록 (스킬의 후속 수정 규칙).
  메인은 changelog로 바뀐 섹션을 찾아 **그 섹션에 기대는 Task만** 다시 분배한다.
- `meta.contract_version`이 계약과 다르면 block. 없으면 v1로 본다.
- 계약이 올라가면 이전 버전 spec은 되돌려진다. 요구사항 에이전트가 새 필수 필드를 채워 spec v+1로 다시 승인받는다.

| 계약 | 날짜 | 변경 |
|---|---|---|
| v1 | 2026-11-27 | 최초 |
| v2 | 2026-11-27 | `power.protection`, 센서별 성능 사양(`range`·`accuracy`·`interval_s`) 필수 |
| v3 | 2026-11-27 | 설계 착수 정보(조사: `docs/research/2026-11-27_hw-design-inputs.md`): 특수 신호·최대 내부 전압, 고장 대응·디버그 출하 처리, 적용 규격·법정 인증 필수. 외곽·커넥터·전원 트리·제조/서비스·모드는 route. `when`에 `!~`(포함 안 함) 추가 |
| v4 | 2026-11-27 | 검증·양산 준비: 수용 기준·생산 테스트·교정 route (block 추가 없음) |
| v5 | 2026-11-27 | 부품 정책 필수, 외관 사양·외부 의존 문서 route |
| v6 | 2026-12-25 | `functions[]` 필수: 승인된 완전한 기능 목록(`function`·`from`·`needs`), 기능 원천 빠짐 검사. 메인은 기능을 다시 뽑지 않는다 (사용자 결정 2026-12-25) |

## 6. L1 규칙과의 관계
요구사항 단계에서는 DFM·절대 최대 정격·ERC/DRC를 **검사할 수 없다**(부품·회로 없음). 이 계약을 통과한 spec은 "L1 검증됨"이 아니다.
메인은 L1 검사를 각 담당 Task의 필수 항목으로 넣는다.

## 7. 계약 변경 규칙
- 필드 추가·동작 변경은 `spec.contract.yaml`을 고치고 `contract_version`을 올린다. 생산자(템플릿·스킬)와 소비자(메인)를 **같이** 고친다.
- 고친 뒤 `test_check_spec_contract.py`를 실행한다.

## 8. 예시 — test-product spec v2
계약 v3 기준(2026-11-27)으로는 **되돌림** (block 10건): 계약 버전 v1, `power.protection` 없음, 센서 2개 사양 필드 없음,
`pcb.special_signals`·`max_internal_V`, `firmware.fault_handling`·`debug_lock`, `certification.standards`·`mandatory_cert` 없음. 아래는 계약 v1 기준 결과.
```
[ROUTE] power.per_module_peak_mA: 미정  → parts
[ALLOW] production.target_cost: 미정  → bom
[ALLOW] production.deadline: 미정  → user
[WARN ] meta.contract_version: 없음 → v1로 간주
[WARN ] sources[0..2]: retrieved(조회일) 없음        # 파일 주석에만 조회일 있음
[INFER] source: inferred 2건 (확인 필요로 전달)
결과: 수신 가능
```
메인의 처리: 부품 에이전트에 "모듈당 피크 전류 상한" Task 생성(포고핀 관통 전류 검증은 그 결과까지 보류), 나머지는 분배 진행.
