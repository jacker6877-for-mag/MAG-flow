# Agent Bus 설명서

에이전트 사이의 요청을 파일로 주고받는 게시판이다. 에이전트는 요청 파일을 직접 쓰지 않는다.
결과 JSON의 `requests`에 적으면 `scripts/bus.py`가 요청 파일을 만든다. 상태를 바꾸는 쪽은 이 스크립트뿐이다.
설계: `docs/superpowers/specs/2026-11-29-agent-bus-design.md`

## 등록부 (`shared/bus/`)
- `topics.yaml` — 주제와 담당(주제당 담당 1개), 물린 쌍, 상한, 도구 그룹
- `artifacts.yaml` — 공유 산출물의 쓰기 담당 (`interface.yaml`=mech, `pinmap.yaml`=sch-pcb, `spec.yaml`=requirements)
- `pipeline.yaml` — 단계 DAG와 게이트. 단계마다 `stage.<이름>` 주제, 게이트마다 `gate.<이름>` 주제(담당 `user`)가 자동으로 생긴다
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

## 명령 8개
```
python scripts/bus.py post   --project <p> --topic sch.netlist --from user --goal "회로 작성" --input spec=00-Spec/spec.yaml
python scripts/bus.py run    --project <p> --agents sch-pcb,parts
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
python scripts/bus.py run  --project <p> --agents sch-pcb,parts
```
`--agents`에 없는 에이전트(mech 등)로 가는 요청은 `unhandled` 카드가 된다. 미리 올려 둔 open 요청도 실행 시점에 같은 카드가 된다. 단 이미 한 번 이상 실행된 요청(재개 대기)은 세션을 지키려고 open으로 두고 건너뛴다. 답: ① 파일 지정(done) ② 보류(04-Closed, resolution `skip`) ③ 취소. 메인은 필요 없다.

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
- 왕복 1회 = 같은 root 아래 물린 쌍의 두 에이전트 사이(방향 무관) 요청 1건. 4번째는 만들지 않고 요청자를 `needs_approval`("왕복 3회 초과, 충돌 우선순위로 판단 필요")로 바꾼다.
- claim은 `O_CREAT|O_EXCL`로만 한다. rename은 이 PC에서 300건 중 약 200건이 중복 성공해 쓰지 않는다.
- 결과 JSON 검증: JSON 객체 + 필수 필드(task_id, agent, status, summary, created) + status가 스키마 enum 안. 아니면 `failed`.
