# Agent Bus 설명서

에이전트 사이의 요청을 파일로 주고받는 게시판이다. 에이전트는 요청 파일을 직접 쓰지 않는다.
결과 JSON의 `requests`에 적으면 `scripts/bus.py`가 요청 파일을 만든다. 상태를 바꾸는 쪽은 이 스크립트뿐이다.
설계: `docs/superpowers/specs/2026-11-29-agent-bus-design.md`

## 등록부 (`shared/bus/`)
- `topics.yaml` — 주제와 담당(주제당 담당 1개), 물린 쌍, 상한, 도구 그룹
- `artifacts.yaml` — 공유 산출물의 쓰기 담당 (`interface.yaml`=mech, `pinmap.yaml`=pcb, `spec.yaml`=requirements)
- `pipeline.yaml` — 단계 DAG와 게이트. 단계마다 `stage.<이름>` 주제, 게이트마다 `gate.<이름>` 주제(담당 `user`)가 자동으로 생긴다
- `agents.yaml` — 에이전트별 `claude` 실행 플래그 (측정 `docs/evaluations/2026-11-30_baseline-tokens.md` 뒤 사용자 승인으로 정함, 2026-11-30)
- `request.schema.json` — 요청 파일 형식

## 상태 흐름과 폴더 (`projects/<p>/98-Bus/`)
| 폴더 | 상태 |
|---|---|
| `01-Open` | open |
| `02-Claimed` | claimed, running |
| `03-Waiting` | waiting(하위 요청 대기), needs_approval, unhandled(사용자 카드) |
| `04-Closed` | done, failed, blocked, cancelled, 보류로 닫은 unhandled |

흐름: `open -> claimed -> running -> done` 또는 `failed`(attempt < 3이면 open으로 복귀).
하위 요청을 올리면 `waiting`, 모두 끝나면 부모를 재개한다. 입력 파일이 없거나 해시가 바뀌면 `blocked`.
단, 재개·답으로 다시 실행할 때는 입력 해시가 바뀌어도 막지 않는다(하위 요청이 입력을 고친 정상 흐름, 설계 7.5). 새 해시를 기록하고 지시문에 "입력이 바뀜"으로 알린다. 파일이 없으면 그때도 `blocked`.
사용자가 올린 root 요청(`--from user`, 부모 없음)이 `blocked`·`failed`로 닫히면 `status`의 "멈춤"에 확인 카드(선택지 `확인`)로 나온다. `answer <req_id> 1`로 카드를 내린다(상태는 그대로).
`run`을 시작할 때 `recover`가 claim 도중 강제 종료로 남은 `02-Claimed/*.lock`(짝 요청이 claimed/running이 아닌 것)을 지운다.
상태의 원천은 요청 파일이다. `events.jsonl`은 감사 로그이고 상태 복원에 쓰지 않는다.

## 명령 8개 (+ 메인용 `inbox`·`cost`, 아래 "메인 감독")
```
python scripts/bus.py post   --project <p> --topic sch.netlist --from user --goal "회로 작성" --input spec=00-Spec/spec.yaml
python scripts/bus.py run    --project <p> --agents sch,parts
python scripts/bus.py status --project <p>
python scripts/bus.py answer <req_id> <선택> --project <p>
python scripts/bus.py provide <산출물> <경로> --project <p>
python scripts/bus.py next   --project <p>
python scripts/bus.py start  <단계> --project <p>
python scripts/bus.py cancel <root> --project <p>
```

공통 옵션: `--project <이름>`(= `projects/<이름>`) 또는 `--project-dir <경로>`, 선택 `--agents-dir`(기본 `.claude/agents/`). `post`는 `--goal` 필수, `run`은 `--fake`(가짜 에이전트)·`--once`(한 번 비우고 종료). `answer`는 번호(1부터, 쉼표로 여러 개)와 `--file`. 오류는 한국어 메시지와 종료 코드 2, 이미 실행 중이면 1.

## 단독 실행 (설계 7.3)
기구를 사용자가 직접 끝낸 경우:
```
python scripts/bus.py provide interface 01-Case/03-PCB/outline.dxf --project <p>
python scripts/bus.py post --project <p> --topic sch.netlist --from user --goal "회로 작성" \
    --input spec=00-Spec/spec.yaml --input interface=01-Case/03-PCB/outline.dxf
python scripts/bus.py run  --project <p> --agents sch,parts
```
`--agents`에 없는 에이전트(mech 등)로 가는 요청은 `unhandled` 카드가 된다. 미리 올려 둔 open 요청도 실행 시점에 같은 카드가 된다. 단 이미 한 번 이상 실행된 요청(재개 대기)은 세션을 지키려고 open으로 두고 건너뛴다. 답: ① 파일 지정(done) ② 보류(04-Closed, resolution `skip`) ③ 취소. 메인은 필요 없다.

## 토큰 절감 (설계 13장)
**색인·요약은 탐색용 지도일 뿐이다.** 수치·핀·정격·규칙 판단은 해당 원본 부분을 직접 읽어 확인하고 `sources`에 기록한다. 색인이 없거나 틀려도 원본을 읽으면 같은 결과가 나와야 한다.

- **색인 위치:** `scripts/bus_index.py`의 `ensure_index`가 `98-Bus/index/<sha256>.json`을 만든다. 내용은 `{sha256, size, lines, kind, toc}`이고 경로는 넣지 않는다. 같은 해시면 다시 만들지 않고, 색인 파일은 지우지 않는다. `toc`는 md(코드 펜스 안은 제외)·yaml·json은 제목/최상위 키와 줄 범위, kicad_sch·kicad_pcb는 최상위 항목 수다. UTF-8 BOM은 허용한다. UTF-8이 아닌 바이너리(PDF, STEP 등)는 `lines: null`, `toc: []`다. 색인을 못 만들면 `None`이다.
- **지시문 입력 블록:** 실행 직전 현재 파일 내용으로 색인을 찾아(요청 생성 때 색인은 쓰지 않는다) 입력마다 한 줄을 쓴다.
  - 색인 있음: `<프로젝트 경로>/<입력> (<크기> B, <N>줄, 목차: <프로젝트 경로>/98-Bus/index/<hash>.json)`. 줄 수가 없으면(`lines: null`) 줄 수 부분은 빠지고, 목차가 비면 `목차: …` 대신 `목차 없음 — 원본을 읽을 것`.
  - 없는 입력 파일은 줄을 만들지 않는다. 같은 블록을 재개 때 `changed_inputs`에도 쓴다.
  - 색인 없음: `<프로젝트 경로>/<입력> (색인 없음 — 원본을 읽을 것)`. 프로젝트 폴더 밖 경로(절대 경로·`..`·링크)는 색인하지 않고 같은 줄을 쓴다.
  - 블록 끝에 "수치·핀·정격·규칙 판단은 해당 원본 부분을 직접 읽어 확인한다" 안내가 붙는다.
  - 색인 실패와 프로젝트 밖 건너뜀은 요청을 막지 않고 `98-Bus/bus.log`에 남긴다 (`events.jsonl`은 상태 전이 전용).
- **결과의 `artifacts[].summary` / `index`:** 선택 필드다. `summary`는 문자열, `index`는 `[{topic, loc}]`(둘 다 문자열, `loc`은 `L40-88`, `p.12` 등 근거 위치). `_check_result`는 형식만 검사하고 내용은 보지 않으며, 없는 기존 결과도 그대로 받는다. 결과를 받을 때 `artifacts[]` 파일도 색인한다(실패해도 요청 상태는 그대로). 부모 재개 지시문의 "하위 요청 결과:" 아래에는 자식 `summary`가 `  - <경로>: <요약>`(공백·줄바꿈 정리) 줄로 붙는다. 자식 결과가 없거나 깨지면 이 줄만 빠진다.
- **`agents.yaml`:** `agents: {에이전트: {키…}}`. 키는 `model`(문자열), `effort`(`low`·`medium`·`high`·`xhigh`·`max`, `--effort`), `tools`(문자열 목록), `allowed_tools`(문자열 목록, `--allowedTools` 권한 허용 목록 — `setting_sources`가 사용자 설정을 빼서 무인 실행에서 WebSearch 등이 거부되므로 `parts`에 지정, 2026-12-01), `mcp_config`(문자열, `""`=MCP 없음, 아니면 저장소 기준 경로), `setting_sources`(문자열), `exclude_dynamic_sections`(true/false). 모르는 키와 잘못된 형식(`agents`가 맵이 아닌 경우 포함)은 `agents.yaml {에이전트}: {키} 형식 오류` 등으로 거부한다. `--bare`에 해당하는 키 `bare`도 모르는 키라 거부된다. 그 요청은 재시도 한도까지 다시 열렸다가 `failed`가 되고(다른 에이전트의 요청은 영향 없음), `claimed`로 남지 않는다. `tools: []`는 `--tools ""`, 곧 내장 도구 없음이다. 플래그 순서: `--model`, `--tools`, `--allowedTools`, `--strict-mcp-config`(+`--mcp-config`), `--setting-sources`, `--exclude-dynamic-system-prompt-sections`. 등록되지 않은 에이전트와 버스 밖 실행은 플래그를 붙이지 않는다.
- **세션 고정(`launch`):** 첫 실행 때 정한 플래그 목록을 요청 파일 `launch`에 기록하고 재시도·재개에 같은 값을 쓴다. 등록부가 바뀌어도 기존 세션은 그대로다. 이 기능 이전에 이미 세션이 시작된 요청은 `[]`(플래그 없음)로 둔다.
- **`--bare` 금지:** CLAUDE.md 자동 탐색을 건너뛰어 L1/L2 규칙이 빠지고, 인증을 `ANTHROPIC_API_KEY`로만 받기 때문이다.

## 부품 검증 연동 (설계 `docs/superpowers/specs/2026-12-01-parts-verifier-design.md` 14·16장)
- **Codex 동반 요청:** 주제에 `cross_check: codex`가 있으면(`parts.select`) 첫 실행 때(2026-12-06 이후 만든 `parts.select`는 방식 단계가 끝난 때: 방식 카드 답으로 재개될 때, 또는 첫 실행이 모든 기능 `choice`가 채워진 채 `waiting`(requests 없음)으로 끝날 때. goal에 원래 goal과 `methods.yaml`의 기능별 choice(와 사용자 답)를 넣는다) 하위 요청 `codex.parts_select`(담당 `codex`, 에이전트 정의 없이 `scripts/codex_agent.py`가 `codex exec`를 돌림)를 같이 만들어 부모 `companion`·`waiting_on`에 넣는다. 재시도·재개는 다시 만들지 않는다. 첫 지시문은 parts에게 자기 후보를 `02-PCB/_temp/<req_id>/claude_candidates.yaml`에 쓰고 `requests` 없이 `waiting`으로 끝내라고 한다(이 첫 실행만 "waiting인데 requests 없음" 오류에서 뺀다). Codex 결과는 `02-PCB/_temp/<req_id>/codex_candidates.yaml`이고, 하위 요청이 실패해도 부모는 재개된다. codex 실행 파일은 PATH, 없으면 `%LOCALAPPDATA%/OpenAI/Codex/bin/<hash>/codex.exe` 중 가장 새 것. 못 찾거나 하위 요청을 못 만들면 지시문에 "Codex 동시 탐색 없음: <사유>"가 붙는다.
- **`returns` 강제:** 주제에 `returns`가 있으면 `done` 결과의 `artifacts[]`에 `type`이 그 값인 항목이 있어야 한다. 없으면 결과 형식 오류와 같이 재시도(`attempt` 한도 뒤 `failed`).
- **`parts_verified_yaml` 검사·데이터시트:** `type: parts_verified_yaml` 산출물은 경로가 `02-PCB/05-Datasheet/`로 시작해야 하고 `scripts/check_parts_verified.py`(계약 `shared/contracts/parts.md`)를 통과해야 한다. `done`인데 `approval.by: pending` 부품이 있으면 거부(재시도). `done`으로 받은 뒤 게시판이 승인 부품(`by: agent` 또는 `decision: approved`)의 `datasheet.url`을 `02-PCB/05-Datasheet/<제조사>_<MPN>.pdf`로 내려받고 색인 `datasheets.json`(`{mpn: {file, sha256, url, date, error}}`)에 기록한다. 내려받기는 `state.lock` 밖에서 하고, 실패는 `error`·`bus.log`에만 남기며 요청 상태를 바꾸지 않는다.
- **방식 카드 (`parts.select`):** `approvals[0].id == method-select`인 `needs_approval`은 `02-PCB/_temp/<req_id>/methods.yaml`(`functions[]`)이 있어야 하고, 2026-12-06 이후 만든 `parts.select`의 핵심 부품 승인 카드는 `methods.yaml`의 모든 기능에 `choice`가 있어야 한다(없으면 결과 거부, 재시도). `decided_by: user`가 있으면 요청 이력에 사용자 답이 있어야 한다(없으면 거부). 그 전 요청은 검사하지 않는다.
- **사양 요약 (설계 18.2, 다른 에이전트가 읽는 곳):** `done`으로 받은 뒤 게시판이 승인 부품마다 `02-PCB/05-Datasheet/specs/<order_mpn>.yaml`을 쓴다(`ds_figure.write_specs`, 비교표 `compare.yaml`에서). 한 부품 약 25줄: `mpn, order_mpn, part_class, datasheet, source, approval, spec{<데이터시트 영어 항목>: "값 | 조건 | p.쪽"}, figures`. 다른 에이전트는 부품 사양이 필요하면 **이 파일만 먼저 읽고**(Glob `02-PCB/05-Datasheet/specs/*.yaml`), 없는 항목만 `datasheet` PDF의 그 쪽을 연다. `parts_verified`·비교표 HTML은 읽지 않는다. 실패는 `bus.log`에만.
- **비교표 검사 (설계 18장):** `needs_approval`인데 핵심 부품이 `approval.by: pending`이면 `considered[]`와 `02-PCB/05-Datasheet/compare_<req_id>.html`, `02-PCB/_temp/<req_id>/compare.yaml`·`verify.json`이 있어야 하고, `compare.yaml`의 `codex.status`가 done|failed|skip이어야 한다(done이면 `diff.json`도). 없으면 결과 거부(재시도). 비교표 도구는 `scripts/ds_figure.py`(parts는 Bash로 이것만 실행 가능).
- **`codex.parts_compare`:** parts가 `requests[]`로 올린다(입력 `kind: compare` = `_temp/<req_id>/compare.yaml`). `codex_agent.py`가 Claude 값·문구를 지운 빈 표로 Codex에게 같은 PDF에서 독립 추출시키고 `codex_compare.yaml`을 쓴 뒤 `ds_figure.diff`로 `diff.json`을 남긴다.
- **질문이 여럿인 카드:** 결과 `approvals`가 둘 이상이면(각 `id`가 달라야 함, 아니면 결과 거부) 카드 `questions[]`에 모두 담기고 `status`가 Q1, Q2…로 모두 보여 준다. 답은 질문마다 번호를 `/`로 나눈다: `answer <id> 1/2,3` (Q1에 1번, Q2에 2·3번). `multi`가 아닌 질문은 하나만. 재개 지시문은 "사용자 답: [<질문 id>] <선택지>, …". 질문이 하나면 예전과 같다.
- **답 메모:** `bus.py answer <id> <번호> --note "..."` → 요청 `answer_note` → 재개 지시문에 "사용자 메모: …". parts는 `approval.note`에 적는다.

## 회로·PCB 연동 (설계 `docs/superpowers/specs/2026-12-14-sch-pcb-agent-design.md`)
- **sch** (`.claude/agents/sch.md`): 주제 `sch.netlist`(needs `spec, interface`, 설계의 `sch.draft`)와 `sch.revise`(needs `netlist`). 결과 산출물 type은 `kicad_sch`, `netlist`(파이프라인 `schematic` 단계 gives와 같은 이름), `sch_verdict_yaml`, `blocks_yaml`. `sch`의 결과가 `done`이고 `netlist`를 실으면 게시판이 `sch_verdict_yaml`을 요구한다: 그 판정 파일이 `verdict: pass`이고 `sch_verdict.check`(KiCad 폴더 = `root`의 폴더, 디스크 해시 비교 포함)를 통과해야 하며, 없거나 못 읽거나 통과하지 못하면 "결과 JSON 오류"로 거부한다(`bus_flow._check_sch_verdict`). 형식 계약 `shared/contracts/sch.md`.
- `sch.sheet`(needs `sch_plan`): 하위 시트 한 장. `sch.netlist`가 계획·상위 시트를 만든 뒤 시트마다 `requests[]`로 올린다. 같은 담당끼리는 `pairs` 밖이라 왕복 상한이 없다. 같은 주제·같은 입력(종류·해시)의 열린 요청은 게시판이 하나로 합치므로 시트마다 입력이 달라야 한다.
- 파이프라인 단계 `parts_ref`(owner `parts`, needs `gate_1`, gives `parts_ref`): 회로용 자료(사양 요약 + 근거 묶음). `schematic`이 이것을 기다린다. 부품 에이전트가 처리하기 전까지는 `bus.py provide`로 넣는다.
- `agents.yaml`: `mcp_config: shared/bus/mcp/sch.json`(`kicad` MCP 하나), `allowed_tools`는 `mcp__kicad`, `sch_block.py`·`sch_check.py`·`spice_run.py`·`sch_symbol_check.py`·`ds_figure.py`·`backup.py`·`sch_verdict.py`·`sch_plan.py`·`sch_text_overlap.py`·`sch_pin_check.py`의 `Bash(python scripts/<이름>:*)`, `Bash(kicad-cli:*)`(PATH의 `C:\Program Files\KiCad\10.0\bin`).
- **pcb 배선** (주제 `pcb.route`, 절차 `.claude/agents/pcb.md`의 "순서 (`pcb.route`)"): `pcb.place`가 배치·간섭 검사를 통과하면 사용자에게 묻지 않고 하위 요청으로 올린다(사용자 결정 2026-12-21). 입력 `netlist`·`interface`, goal에 보드·`routing.yaml`·`fab.yaml` 경로. 전원·중요 넷은 손배선(`pcb_route.py edit`), 나머지는 자동(`route --stage 2`), GND 비아·Pour(`pcb_fix.py`), 측정(`pcb_verify.py emc`) 뒤 `pcb.verify`와 최종 `mech.fit`을 요청한다. 종료 조건은 L1 0건, 남은 L2는 `pcb_shot.py` 그림을 붙인 승인 카드 한 장.
- **pcb** (주제 `pcb.place`, 설계 `docs/superpowers/specs/2026-12-17-pcb-agent-design.md`): 입력 `netlist`·`interface`. `scripts/pcb_place.py`(KiCad 파이썬 `pcbnew`, MCP 없음)로 넷리스트를 PCB에 올리고 배치·검사한 뒤 `mech.fit` 하위 요청을 올린다. 파이프라인 `pcb` 단계 담당. KiCad 묶음(`groups.kicad: [sch, pcb]`)이라 `sch`와 동시에 돌지 않는다. 쌍 `[sch, pcb]`, `[mech, pcb]`.
- **sch-verify** (주제 `sch.verify`): `sch`가 회로도를 그린 뒤 `requests[]`로 올린다. 입력은 `netlist`이고 회로도 경로는 goal에 적는다. 결과는 `sch_verdict.yaml`(`scripts/sch_verdict.py check`로 근거·해시 검사). `sch.verify`의 `returns`(`sch_verdict_yaml`)는 강제된다. 풋프린트 랜드 패턴을 새로 읽은 부품이 있으면 `waiting`으로 `codex.footprint`(입력 `dims` = `02-PCB/_temp/<req_id>/fp/<품번>.dims.yaml`)를 올리고, 재개 때 Codex 판독과 대조한 뒤 `done`한다(계약 `shared/contracts/sch.md` 5.1절). 검증은 KiCad 묶음(`groups.kicad`)에 없다: MCP 없이 KiCad 파일을 읽기만 하고, 부모 `sch`가 `waiting`인 동안 돈다. 검증 중 같은 프로젝트의 다른 `sch` 요청이 KiCad 파일을 쓰면 해시가 달라져 결과가 사용자에게 간다(`sch`의 카드 B). 쌍 `[sch, sch-verify]`.
- 시험: `python -m unittest scripts.test_sch_block scripts.test_sch_check scripts.test_spice_run scripts.test_sch_symbol_check` (kicad-cli·ngspice가 없으면 해당 시험은 건너뜀).

## 감시·개입 (설계 `docs/superpowers/specs/2026-12-21-watch-agent-design.md`)
- **진행 보고:** 실행기가 `BUS_PROJECT_DIR`·`BUS_REQ_ID`·`BUS_TOPIC`·`BUS_AGENT` 환경 변수를 넘긴다. 에이전트는 `python scripts/bus.py stage <단계> [--note ...]`로 `98-Bus/progress.jsonl`에 한 줄씩 남긴다(항상 종료 코드 0). `events.jsonl`은 상태 전이 전용이다. `scripts/watch.py`가 이것으로 진행률·지연을 계산하고, 지연이면 `watch.diagnose`, 늦게 끝난 요청은 `watch.review`를 `--from watch`로 올린다(담당은 `main`, 아래 "메인 감독").
- **`watch` 주제 예외:** `watch.*` 요청은 담당(`main`)이 실행 목록에 없어도 `unhandled` 카드가 되지 않고 `open`으로 기다린다(지연마다 카드가 쌓이지 않게).
- **감시 세션의 명령 제한:** 환경 변수 `BUS_TOPIC`이 `watch.`으로 시작하면 `bus.py`는 게시판 상태를 바꾸는 명령(`post`·`run`·`start`·`answer`·`retry`·`revise`·`note`·`provide`·`cancel`)을 종료 코드 2로 거부한다. 감시 세션은 다른 에이전트의 세션 기록(신뢰할 수 없는 글)을 읽기 때문이다. `status`·`next`·`inbox`·`cost`·`stage`는 된다.
- **개입 카드:** `watch.diagnose` 결과의 `approvals[0]`에 `kind: intervene`, `target`(멈출 요청), `note`(피드백)가 있으면 질문이 하나이고 선택지가 정확히 `계속 기다림`, `멈추고 피드백으로 재개`, `요청 취소`여야 한다(아니면 결과 거부·재시도). `kind`는 `intervene`만 받고, 개입 카드는 `watch.*` 결과에서만 받으며 `watch.diagnose`의 `needs_approval`은 개입 카드여야 한다. 게시판은 카드를 저장할 때 질문 끝에 `대상: <번호> <주제>`, `피드백: <note>`, `"요청 취소"는 <root> 아래 요청 N건을 모두 취소합니다`, `"멈추고 피드백으로 재개"를 고르면 진행 중이던 단계는 다시 합니다`를 덧붙인다(대상이 없으면 그 사실). 그래서 `bus.py status`와 대시보드가 사용자가 동의하는 피드백 문구를 그대로 보여 준다. 답:
  - `계속 기다림`: 진단 요청만 `done`. 대상은 그대로 돈다.
  - `멈추고 피드백으로 재개`: 대상이 `running`이면 대상 요청에 `interrupt` 표시를 남기고 진단 요청을 `done`으로. 실행기 tick이 표시를 보면 그 프로세스를 끝내고 같은 세션을 "사용자 수정 요청: <피드백>"으로 다시 연다(`interventions` +1, `attempt`는 그대로). **진행 중이던 단계는 다시 한다.** 죽은 것을 확인한 뒤에만 다시 연다(아니면 다음 tick에 다시). 멈추기 전에 실행이 스스로 끝났으면 결과를 정상 처리하고 표시만 버린다(`bus.log` "개입 표시 버림: 대상이 먼저 끝남", 그 전이 기록에 "개입 피드백 미반영(대상이 먼저 끝남)"). 실행기가 다시 켜지면 `recover`가 표시 있는 `running` 요청을 같은 방식으로 피드백 재개한다.
  - `요청 취소`: 대상의 root 전체를 취소(`cancel`과 같음)하고 진단 요청을 `done`으로.
  - 대상이 없거나 `watch.*` 요청이면 "대상 없음", 이미 닫혔으면(멈춤은 `running`이 아니면) "대상이 이미 끝남"으로 진단 요청만 `done`. 어느 답이든 진단 요청은 다시 열리지 않는다.
- **켜는 법:** `python scripts/watch.py run --projects-root <주 체크아웃>/projects` (한 번만 돌고 끝내려면 `--once`). 기본 `--projects-root`는 `<저장소>/projects`라서 git 워크트리에서 띄우면 워크트리의 `projects`를 보게 되니 주 체크아웃 경로를 직접 준다. 감시는 하나가 모든 프로젝트를 본다(루트 아래 `98-Bus`가 있는 폴더 전부). 잠금과 로그는 `<projects 루트>/_watch/`, 프로젝트별 상태는 `<프로젝트>/98-Bus/watch/status.json`. 두 번째 `run`은 "이미 실행 중"을 출력하고 끝난다. 다른 명령: `watch.py stats`(주제·단계 소요 통계), `watch.py tail <req_id> --project-dir <프로젝트>`(세션 기록 끝부분). 단계 id 목록은 `bus.py stage --list`, 주제별 목록은 `shared/bus/stages.yaml`, 지연 기준은 `shared/bus/watch.yaml`.
- **꺼져 있을 때:** 실행기(`bus.py run --project <p> --agents …`)의 에이전트 목록에 `main`이 없으면 `watch.diagnose`·`watch.review` 요청이 `open`으로 쌓이고 진단·분석이 안 된다. 감시 스크립트가 안 돌면 대시보드에 `감시 꺼짐` 표시가 뜨고 진행 값이 숨겨진다(`status.json`이 120초 넘게 갱신 안 됨). 알림·지연 진단·`status.json` 갱신 모두 멈추지만 요청 처리 자체는 영향이 없다.
- **웹훅:** 디스코드 주소는 `shared/bus/watch.local.json`의 `discord_webhook` 키(git 제외, 에이전트가 만들지 않는다). 파일이 없으면 알림만 빠지고 나머지는 모두 동작한다.
- **처음 켤 때:** 그 시점에 이미 닫힌 요청은 완료 분석에 보내지 않고, 지난 사건은 알림으로 쏟아 내지 않는다.
- **교훈·제안:** 교훈은 `<projects 루트>/_watch/lessons/<에이전트>.md`(실행기가 그 에이전트의 첫 실행 지시문에 붙인다, `watch.yaml`의 `lessons_max`줄까지만). 정의·스크립트·규칙 변경 제안은 `<projects 루트>/_watch/proposals.yaml`에 쌓이고 자동으로 적용되지 않는다(사용자 승인 카드로만).
- **외부 프로그램 보고:** Freerouting은 `pcb-core`의 호출 쪽에서 `bus_core.report(program="freerouting", note=…)`를 부르면 감시가 실행 중 프로그램으로 표시한다(Fusion·ngspice는 이미 보고한다). 약속: 프로그램이 끝날 때 반드시 `note="끝"`으로 한 번 더 보고한다. 그래야 표시가 사라진다(안 하면 프로세스가 죽고 `silent_secs`가 지날 때까지 남고, 그동안 대시보드에 `비정상 종료`로 보인다). 실행기 환경 변수(`BUS_*`)가 없으면 기록하지 않으므로 대화 세션에서 직접 부른 외부 프로그램은 보고되지 않는다(설계 4.2의 그 부분은 이번 범위 밖). 화면 설명은 `dashboard/README.md`의 진행 표시.
- **지연 알림·진단 횟수:** 단계 초과는 요청·단계마다 한 번, 요청 초과·무응답은 요청마다 한 번이다. 같은 대상의 `watch.diagnose`가 아직 닫히지 않았으면 새 알림·진단을 내지 않는다. Codex 담당 요청은 알림만 보낸다(재개가 피드백을 쓰지 않는다). `watch.*` 요청의 시작·끝은 알리지 않는다(승인 필요는 알린다). 파이프라인 주제 `stage.*`의 단계 목록은 `stages.yaml`에서 같은 절차 주제의 목록을 별칭으로 가리킨다(근거가 정의에 없는 단계는 빈 목록).

## 메인 감독 (설계 `docs/superpowers/specs/2026-12-23-main-agent-design.md`, 절차 `.claude/agents/main.md`)
메인(`main`, opus·`high`)은 승인된 spec 하나로 계약 검사 → 기능 추출 → 단계 계획 → 예산 승인 → 단계 자동 진행·범위 확인·게이트 보고를 하는 게시판 에이전트다. 판단은 `main.md`가 하고, 게시판 코드는 도구만 준다. `main`은 `groups`에 없어 다른 에이전트와 동시에 돈다. `watch.diagnose`·`watch.review`의 담당도 `main`이다(`watch` 에이전트 항목·`watch.md`는 아직 남아 있지만 쓰이지 않는다).
- **시작:** 프로젝트마다 한 번 사용자가 올린다.
  ```
  python scripts/bus.py post --project <p> --topic main.start --from user --input spec=00-Spec/spec.yaml --goal "<지시>"
  python scripts/bus.py run  --project <p> --agents main,parts,mech,sch,sch-verify,pcb,pcb-verify
  ```
  `main.start`는 `check_spec_contract.py`로 계약을 검사하고(block·모순이면 분배하지 않고 `blocked`) 기능·단계 계획·예상 비용을 `98-Bus/main/plan.yaml`(`status: draft`)에 쓴 뒤 **계획·예산 승인 카드**(`승인`·`수정`·`취소`, 메모에 예산 금액)를 낸다. 승인하면 `plan.yaml`이 `active`가 되고 시작 가능한 단계를 `bus.py start <단계> --from main --goal "…"`로 시작한다.
- **`plan.yaml` (`98-Bus/main/plan.yaml`, 메인만 쓴다):** 형식은 `main.md`의 "`plan.yaml` 형식". 이 파일이 없으면 실행기는 아무것도 더 하지 않고 단독 실행은 이전과 같다. 깨졌거나 쓰는 도중이면 그 프로젝트의 깨우기만 그 tick에 건너뛰고 `bus.log`에 한 줄 남긴다. 같은 폴더의 `contract.json`(계약 검사 결과)·`reports/<게이트>.html`(종합 보고서)도 메인이 쓴다.
- **깨우기 (`bus_main.wake`):** 실행기 tick이 `_launch_ready` 뒤에 부른다(깨우기 오류가 실행을 막지 않게). 아래가 모두 맞으면 `main.step` 하나를 `--from bus`로 올린다.

  | 조건 | 내용 |
  |---|---|
  | 계획 | `plan.yaml`이 있고 `status`가 `active` 또는 `paused` (`draft`·`done`은 깨우지 않음) |
  | 한 번에 하나 | 닫히지 않은 `main.start`·`main.step`이 없음 |
  | 안 본 사건 | `events.jsonl`에서 `plan.yaml`의 `events_done`(본 줄 수) 뒤 줄 중 아래 사건이 있음 |
  | 새 사건 | 가장 최근 `main.step`의 goal과 이번 goal이 다름(아래 한계) |

  메인이 볼 사건은 메인이 올린 root(`--from main`, 주제가 `main.`·`watch.`가 아님)에 대한 것뿐이다: `closed`(root가 `done`·`failed`·`blocked`·`cancelled`로 닫힘), `limit`(그 아래 요청이 왕복 한도 카드로 `needs_approval`이 됨. 깊이 초과·순환·하위 요청 취소 카드는 메인이 답할 수 없어 사건이 아니다), `gate`(메인이 시작한 게이트에 사용자가 답함, 통과 `done`과 `보류` 둘 다). `events_done` 앞의 줄(계획을 만들기 전의 옛 기록)은 보지 않는다. 사용자가 올린 root와 하위 에이전트가 사용자에게 낸 승인 카드(부품 승인·기구 승인·L2 예외)는 사건이 아니다.
- **`main.step` 입력과 goal:** `main.step`은 입력을 싣지 않는다(`needs: []`). 메인이 실행 중 `plan.yaml`을 고칠 때마다 입력 해시가 바뀌어 "입력이 바뀜"으로 `blocked`되기 때문이다. 대신 goal에 계획 경로와 사건 요약을 적는다: `계획: 98-Bus/main/plan.yaml | 사건 N건: <req_id>#<줄 번호> <topic> <kind>; …`(앞 10건, 넘으면 ` 외 M건`). `<줄 번호>`는 그 사건의 `events.jsonl` 줄 번호(1부터)라, 같은 root가 `retry` 뒤 다시 닫혀도 goal이 달라져 메인이 다시 깬다. 원본은 `bus.py inbox`다.
- **실행 목록에 `main`이 없으면:** 올라간 `main.step`이 "`main.step` 요청을 받을 에이전트가 없습니다" 카드(`unhandled`) 한 장이 된다. 그 카드가 열려 있는 동안 새 `main.step`은 올라오지 않으므로 사건마다 카드가 쌓이지 않는다. `watch.*`는 위 "`watch` 주제 예외"대로 `open`으로 기다린다.
- **카드가 열려 있는 동안:** 사건 카드(`incident-<번호>`)와 예산 카드(`budget`)는 `main.step` 결과의 `needs_approval`이다. 닫히지 않은 `main.step`이 있으면 실행기가 새 `main.step`을 올리지 않으므로, 사용자가 답할 때까지 다른 단계의 완료 확인·다음 단계 시작도 멈춘다(이미 돌고 있는 하위 에이전트는 계속 돈다). 그래서 메인은 카드를 내기 전에 그 `main.step`에서 처리할 수 있는 다른 사건을 먼저 끝낸다. 예산이 승인 금액(`budget.approved_usd`)을 넘으면 `paused`로 하고 새 단계·조치·게이트를 시작하지 않는다.
- **메인의 답 제한:** 메인은 메인이 올린 root(`from: main`) 아래의 왕복 한도 카드(왕복 횟수 초과로 생긴 카드, `card.why == "왕복 3회 초과"`)의 `계속` 하나만 답할 수 있다. 깊이 초과·순환·하위 요청 취소 카드, 사용자가 올린 root의 카드, `why`가 없는 옛 카드는 사용자가 답한다. `bus.py answer`는 환경 변수 `BUS_AGENT=main`(실행기가 넘긴다)일 때만 메인으로 보고, 그 밖의 카드(부품 승인·게이트·L2 예외·개입 카드, 위의 다른 한도 카드)나 `취소`로 답하려 하면 "메인은 왕복 한도 카드의 '계속'만 답할 수 있음"으로 거부한다(상태는 바뀌지 않음). 사용자의 답은 환경 변수가 없으므로 그대로 된다. 게이트 통과·요청 취소(`cancel`)·수정 요청 답(`revise`)은 메인의 정의에서 허용하지 않는다.
- **`start --from`·`--goal`:** `python scripts/bus.py start <단계> --project <p> [--agents …] [--from main] [--goal "…"]`. 요청자 기본 `user`, goal 기본 `단계 <이름>`. 요청자가 `main`이어야 단계가 `failed`·`blocked`로 닫혔을 때 사용자 확인 카드 대신 메인에게 사건으로 간다.
- **`inbox`:** `python scripts/bus.py inbox --project <p>` → 한 줄 JSON `{"upto": <events.jsonl의 개행으로 끝난 줄 수>, "events": [<events 줄 그대로> + "kind": "closed"|"limit"|"gate", "line": <줄 번호>]}`. 실행기가 쓰는 도중인 마지막 줄(개행 없음)은 `upto`에도 `events`에도 넣지 않는다(다음 `inbox`에서 보인다). 메인은 처리를 마치면 `upto`를 `plan.yaml`의 `events_done`에 쓴다. `plan.yaml`이 없으면 `events_done`은 0으로 본다.
- **`cost`:** `python scripts/bus.py cost --project <p>` → 한 줄 JSON `{"spent_usd": <합>, "since": <plan.yaml budget.approved_at 또는 null>, "stages": {<단계>: {"n": <기록 건수>, "median_usd": <중앙값 또는 null>}}}`. `spent_usd`는 `since` 이후(없으면 전부) `events.jsonl`의 `cost_usd` 합(메인 자신 포함)이다. `stages`는 같은 `projects` 폴더 아래 모든 프로젝트에서 닫힌 단계 root 하나마다 root 아래 모든 줄의 합을 모은 것이고(합이 0인 건은 뺀다) 게이트는 넣지 않는다. 기록이 없으면 `n: 0, median_usd: null`이다(숫자를 지어내지 않는다). `plan.yaml`의 `budget`이 맵이 아니거나 `approved_at`을 시각으로 읽을 수 없으면 종료 코드 0으로 `since: null`, `spent_usd` = 프로젝트 전체 누계, 그리고 무엇이 틀렸는지 `"error": "…"`를 더해 낸다.
- **게이트:** 게이트 카드의 `보류` 답도 `events.jsonl`에 남는다(상태는 `needs_approval` 그대로, 카드는 사용자에게 남음). `gate_final`(최종 승인, `pipeline.yaml`의 `needs: [pinmap, fit_report, case_step]`)은 메인이 `gate_pinmap`이 `passed`가 된 뒤에만 시작한다. 메인은 게이트를 시작하고 보고서를 쓸 뿐 통과시키지 않는다.
- **한계 — 같은 사건으로는 다시 안 돈다:** 실행기는 가장 최근 `main.step`과 goal(= 사건 목록)이 같으면 새로 올리지 않는다(5초마다 opus 실행이 반복되는 것을 막음). 그래서 `main.step`이 `failed`·`blocked`로 닫히거나 `done`인데 `events_done`을 못 올렸으면, **새 사건이 생길 때까지 다시 시도되지 않고 알림도 없다.** 단계가 멈춘 채 조용하면 `bus.py status`로 `main.step`을 확인한다. `failed`·`blocked`인 `main.step`은 `python scripts/bus.py retry <req_id> --project <p>`로 같은 세션을 다시 열 수 있다(세션이 시작된 요청만 되고, 시도 횟수는 0으로, `--note "<지시>"`를 주면 그 지시로 재개). `done`으로 닫혔는데 `events_done`이 안 오른 경우나 세션 없이 실패한 경우는 `retry`가 안 되므로 새 사건을 기다리거나 사용자가 `plan.yaml`·게시판을 직접 확인한다.
- **비용:** 메인 자신의 비용(단계마다 `main.step` 한 번)은 아직 측정하지 않았다. 첫 실제 실행에서 잰다.

## 상한과, 종료가 보장되지 않는다는 점 (설계 7.2)
- `attempt` 3, `depth` 3, 물린 쌍 왕복 3. 넘으면 `failed` 또는 `needs_approval`.
- 같은 root 아래 같은 topic + 같은 입력 해시 요청은 새로 만들지 않는다(순환 차단).
- 동시 실행은 에이전트별 1개(같은 도구 그룹끼리도 1개).
- **root 전체 실행 횟수에는 상한이 없다.** 기록·표시만 한다. `attempt`는 `failed`만 세므로, 재개된 부모가 입력이 다른 새 요청을 올리며 `waiting`을 반복하면 끝나지 않을 수 있다. 이상하면 `bus.py cancel <root>`.
- 시간·비용 상한과 사용자 대기 만료는 없다. 대기 중 요청은 `status`에 "멈춤"으로 표시된다.

## 작성자 판단 (계획에서 설계의 빈 곳을 정한 것)
- `unhandled` 두 단계: 담당이 없으면 `03-Waiting`에서 사용자 카드가 되고 부모는 아직 재개하지 않는다. 사용자가 답하면 닫힌다(파일 지정 done / 보류 04-Closed·`skip` / 취소 cancelled).
- 잠금 두 종류: `bus.lock`은 `run` 루프 1개를 보장하며 실행 내내 잡는다. `state.lock`은 상태를 바꾸는 순간에만 잡는다(post, answer, provide, cancel, run의 각 변경). `run` 중에도 `answer`가 가능해야 하기 때문이다.
- 단계·산출물 상태는 `98-Bus/state.json`: `{"artifacts": {kind: {path, sha256, by, at}}, "gates": {name: "passed"}, "review": {stage: reason}}`.
- 단계 하나 = root 요청 하나(주제 `stage.<이름>`, 담당은 pipeline의 `owner`). 게이트는 실행 없이 `needs_approval` 카드(통과, 보류).
- 실행 번호 `task_id = <req_id>.<runs>`, 결과는 `99-Agent/<task_id>.json`.
- 왕복 1회 = 같은 root 아래 물린 쌍의 두 에이전트 사이(방향 무관) 요청 1건. 4번째는 만들지 않고 요청자를 `needs_approval`("왕복 3회 초과, 충돌 우선순위로 판단 필요")로 바꾼다. 카드의 "계속"은 한도를 풀지 않는다 — 요청자만 재개되고, 그 요청자가 같은 하위 요청을 또 올리면 같은 카드가 다시 뜬다(2026-12-16 헛돌기 1회). 한 번 더 왕복시키려면 메인이 `--from main` 독립 요청으로 따로 올린다.
- claim은 `O_CREAT|O_EXCL`로만 한다. rename은 이 PC에서 300건 중 약 200건이 중복 성공해 쓰지 않는다.
- 결과 JSON 검증: JSON 객체 + 필수 필드(task_id, agent, status, summary, created) + status가 스키마 enum 안. 아니면 `failed`.
- **재시도 (`bus.py retry <req_id>`):** failed·blocked로 닫힌 요청을 사용자 결정으로 (blocked는 Fusion 멈춤·권한 막힘을 해소한 뒤, 2026-12-10) 같은 세션 재개(시도 횟수 0). 지시문에 "사용자 재시도: 이전 결과가 게시판 검사에서 거부됨 — <사유>". 새 지시를 주려면 `retry <req_id> --note "<지시>"` — '사용자 수정 요청'으로 재개된다(2026-12-17). `note`는 실행 중인 요청에는 못 남긴다(끝나면 지워지므로).
