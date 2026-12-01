# 설계 — 에이전트 간 통신 게시판 (Agent Bus) v0.3

> 작성 2026-11-29. 상태: v0.2.1 **승인됨 (사용자, 2026-11-29)** / v0.3 13장 **승인됨 (사용자, 2026-11-30)**
> v0.2: 시간·비용 상한 보류(사용자), 패턴 조사·Codex 2차 검증 반영(단계 DAG·게이트, 변경 전파, 물린 쌍 반복, ledger)
> v0.2.1: Codex 지적 재검증 반영(`docs/evaluations/2026-11-29_codex-findings_recheck.md`) — claim을 rename에서 배타 생성으로 변경(실측), 종료 보장 구멍 위치 명시
> 근거 대화: 메인 감독 에이전트 설계 세션 (2026-11-29). 교차 검증: `docs/evaluations/2026-11-29_agent-bus_codex.md` (판정: 조건부 적합 → 조건 반영)
> v0.3 (2026-11-30): 13장 토큰 절감 추가 — 사용자 지시 "1·2·3 모두 반영". 근거: Task 8 실측, Codex 교차 검증 `.superpowers/sdd/2026-11-29-agent-bus/q-board-agent-codex.md`
> 표기: **[사용자]** = 사용자가 정함, **[제안]** = 작성자 판단 (검토 시 확인 필요), **[확인 필요]** = 구현 전에 시험으로 확인

## 1. 의도와 이유

- **[사용자]** 기존 구조("하위 에이전트는 메인을 거쳐서만 통신")는 메인 감독 에이전트에 병목이 생긴다.
  → 하위 에이전트끼리 **요청을 브로드캐스트하고 해당 에이전트가 받아 처리**한다.
- **[사용자]** 메인 감독은 **최초 Task 분할(fan-out) → 중간 모니터링 → 최종 결과 종합(fan-in)** 만 한다. 중간 요청을 중계하지 않는다.
- **[사용자]** 하위 에이전트를 **개별로도 쓴다.** 예: 기구 설계를 사용자가 직접 끝냈으면 회로·PCB 에이전트만 돌린다. 메인 없이도 동작해야 한다.
- **[사용자]** 메인 감독 에이전트는 하위 에이전트를 모두 만든 뒤 **가장 마지막**에 만든다.

## 2. 목표 / 비목표 / 실패 조건

**목표**
1. 에이전트(mech, sch-pcb, parts, bom, fw, 이후 main)가 받는 쪽 이름을 몰라도 **주제(topic)** 로 요청을 올리면 담당 에이전트가 실행된다.
2. 어떤 조합의 에이전트만 켜도 동작한다. 꺼진 에이전트에 가는 요청은 사용자에게 돌아온다.
3. 대시보드(추후)와 메인(추후)이 **같은 파일만 읽어** 진행 상황을 알 수 있다.
4. 반복·순환·비용 폭주를 LLM이 아니라 **코드가** 막는다.

**비목표**
- 외부 메시지 브로커(Redis, MQTT, NATS), 네트워크 통신, 여러 PC 분산 실행
- 대시보드 구현, 메인 감독 에이전트 구현 (이 설계는 그들이 읽을 파일 형식만 정함)
- Claude Agent SDK 사용 (v0.4 결정 유지)
- 사가(saga)식 자동 롤백 — CAD/PCB 산출물은 기계적으로 되돌리기 어려움. 버전 기록 + 재실행 + 사용자 승인으로 대신함

**실패 조건 (동작해도 실패로 본다)**
- 같은 요청이 두 번 실행되어 산출물이 갈라짐
- 에이전트끼리 서로 요청을 주고받으며 끝나지 않음
- 받을 에이전트가 없는 요청이 조용히 쌓임 (사용자가 모름)
- 에이전트가 빠진 값을 추측으로 채우고 진행 (CLAUDE.md "추측으로 채우지 않는다" 위반)
- 단독 실행하려면 메인이나 다른 에이전트가 반드시 있어야 함

## 3. 제약

- 로컬 Windows PC 1대, Claude Code CLI 2.1.331. 헤드리스 실행에 쓰는 옵션은 `claude --help`로 확인함:
  `--print`, `--agent <name>`, `--session-id <uuid>`, `--resume <id>`, `--max-budget-usd`(존재만 확인, 비용 상한 보류로 쓰지 않음), `--output-format json`, `--permission-mode`
- Claude Code의 하위 에이전트는 **실행 중 사용자에게 질문할 수 없다** (요구사항 인터뷰를 스킬로 만든 이유). 질문은 `needs_approval`로 끝내고 재개한다 (v0.4 결정).
- 에이전트 한 번 실행 = 한 번의 `claude -p` 프로세스. 실행 중 메시지를 "듣는" 상주 에이전트는 없다.
- git 없음 (HANDOFF 다음 할 일 3번). 그래서 추적은 입력 파일 해시 + 이벤트 로그로 한다.
- CLAUDE.md 규칙 유지: L1 Hard > L2 Soft, 출처 필수, 수정 전 백업, 삭제 대신 `_trash/`, 외부 주문 금지, 한국어.

## 4. 방식 검토 (Approaches)

| 안 | 내용 | 판정 |
|---|---|---|
| **A. 파일 게시판 + 배정 스크립트** | 요청을 파일로 올리고, Python 배정 스크립트(LLM 아님)가 주제 등록부를 보고 담당 에이전트를 `claude -p --agent`로 실행 | **[사용자] 선택.** Codex: 조건부 적합 |
| B. 에이전트가 직접 호출 | 작업 중인 에이전트가 다른 에이전트를 `claude -p`로 중첩 실행 | 제외 — 비용·재귀 호출을 통제할 지점이 없음. 누가 무엇을 하는지가 프롬프트에 박혀 개별 사용이 어려움 |
| C. Claude Code 에이전트 팀 기능 | 팀원 간 메시지·공유 Task 목록 | 제외 — 대화형 세션 중심. 헤드리스·대시보드 연동이 확인되지 않음. 단독 실행 계약을 해결해 주지 않음 |
| (D. 외부 브로커) | Redis/MQTT pub/sub | 제외 — PC 1대에 과함. 대시보드도 결국 파일을 읽음 |

적용 패턴 (조사 `docs/research/2026-11-29_multi-agent-patterns.md`, Codex 교차 검증 반영):

| 층 | 패턴 | 이 문서 |
|---|---|---|
| 큰 흐름 | **단계 DAG + stage-gate** | 7.7 |
| 작업 배정 | 고정 주제 등록부 (pub/sub 구독). Contract Net 입찰은 쓰지 않음 | 6.1 |
| 중간 요청 | 메시지 버스 요청–응답 + 상관 ID | 6.2, 7.1 |
| 공유 산출물 | 게시판(blackboard) + 단일 작성자 + 제안/수락 (ECAD–MCAD IDX 방식) | 7.5 |
| 변경 전파 | 산출물 구독 → 첫 구현은 "재검토 필요" 표시만 | 7.8 |
| 물린 작업 반복 | DSM으로 정한 쌍에만 반복 허용 + 수렴 조건, 결정자 = 사용자 | 7.2 |
| 품질 | generator–verifier (L1 결정적 게이트 → Codex → 사람) | 9 |
| 감시·종합 | task / progress ledger = **게시판 상태 자체**, 메인은 나중에 판단·요약만 | 8 |
Codex 지적 "배정 스크립트가 새 병목": **[제안]** PC 1대에서 스크립트는 파일을 보고 프로세스를 띄우기만 하므로 LLM 메인과 부하 성격이 다르다. 단, 스크립트가 죽으면 전체가 멈추므로 **재시작해도 상태가 복구**되게 만든다(7.4).

## 5. 구성 요소

```
shared/bus/
  topics.yaml           주제 등록부: 주제 → 담당 에이전트, 필수 입력, 출력 형식
  artifacts.yaml        공유 산출물 쓰기 담당표 (interface.yaml, 핀맵 등)
  request.schema.json   요청 파일 형식
  bus.md                사람용 설명 (spec.md와 같은 성격)
schemas/agent-result.schema.json   기존 결과 형식 + 필드 추가 (6.3)
scripts/bus.py          배정 스크립트 (post / run / status / answer / provide / next / start / cancel)
scripts/test_bus.py     자체 시험
.claude/agents/<name>.md           하위 에이전트 정의 (이 설계 이후 하나씩 추가)

projects/<p>/98-Bus/    프로젝트별 게시판 (init_project.py에 추가)
  01-Open/              새 요청          (<req_id>.json)
  02-Claimed/           배정 스크립트가 가져간 요청
  03-Waiting/           다른 요청의 답 또는 사용자 답을 기다리는 요청
  04-Closed/            끝난 요청 (done / failed / unhandled / blocked / cancelled)
  events.jsonl          모든 상태 변화 한 줄씩 (대시보드·메인이 읽음)
  bus.lock              배정 스크립트 1개만 실행되게 하는 잠금 파일
projects/<p>/99-Agent/  기존 그대로: 실행 결과 <task_id>.json
```

- **[제안]** 폴더 번호 `98-Bus`는 `99-Agent` 바로 앞, 트리 규칙(두자리숫자-이름)을 따름. 하위 상태 폴더도 01부터.
- `needs_approval` 은 별도 폴더 없이 `03-Waiting/`에 두고 요청 파일의 `status`로 구분 (**[제안]** 폴더 수 최소화).

## 6. 파일 형식

### 6.1 주제 등록부 `shared/bus/topics.yaml`

```yaml
version: 1
topics:
  parts.verify:            # 부품 후보 검증 (사양·판매·데이터시트)
    owner: parts
    needs: [spec]          # 없으면 요청 즉시 blocked
    returns: parts_verified_yaml
  parts.select:
    owner: parts
    needs: [spec]
  mech.outline:            # PCB 외곽·고정 구멍·외부 노출 부품 위치
    owner: mech
    needs: [spec]
    returns: dxf
  sch.netlist:
    owner: sch-pcb
    needs: [spec, interface]
  # ... 주제 목록은 각 에이전트를 만들 때 추가. route 담당(spec.contract.yaml owner)과 같게 맞춘다
```

- **[제안] 주제당 담당은 정확히 1개.** 브로드캐스트는 "요청자가 받는 쪽 이름을 모른다"는 뜻이고, 여러 명이 동시에 받는다는 뜻이 아니다. 그래서 중복 수령이 구조적으로 생기지 않는다.
  여러 에이전트의 의견이 필요하면 요청자가 주제별로 요청을 여러 개 올린다(명시적 fan-out).
- 담당 에이전트 정의 파일(`.claude/agents/<owner>.md`)이 없거나 이번 실행에서 꺼져 있으면 그 주제는 "구독자 없음" → `unhandled` (7.3).

### 6.2 요청 파일 `98-Bus/0x-*/<req_id>.json`

```json
{
  "req_id": "R-20261129-0007",
  "topic": "parts.verify",
  "from": "sch-pcb",               // 사용자가 올리면 "user", 메인이면 "main"
  "parent": "R-20261129-0003",     // 이 요청을 만든 요청. 최초 요청은 null
  "root": "R-20261129-0001",       // 계보 맨 위. 순환·깊이·비용 합산 단위
  "depth": 2,                      // root=0. 상한 3 (7.2)
  "goal": "LDO 후보 3개 절대 최대 정격·재고 검증",
  "inputs": [
    {"kind": "spec", "path": "00-Spec/spec.yaml", "sha256": "…"},
    {"kind": "file", "path": "02-PCB/_temp/T-021/ldo_candidates.yaml", "sha256": "…"}
  ],
  "needed_by": null,               // 선택. 예: "게이트1"
  "status": "open",                // open|claimed|running|waiting|needs_approval|done|failed|unhandled|blocked|cancelled
  "attempt": 0,                    // 실행 횟수. 상한 3
  "session_id": null,              // 배정 시 스크립트가 uuid 부여 → --session-id / --resume
  "task_id": null,                 // 실행 결과 99-Agent/<task_id>.json
  "waiting_on": [],                // 이 요청이 기다리는 하위 요청 req_id
  "created": "2026-11-29T10:12:00+09:00",
  "history": [ {"at": "…", "status": "open", "by": "sch-pcb"} ]
}
```

- `inputs[].sha256`: 요청 시점 입력 파일 해시. 실행 직전 다시 계산해 **다르면** 실행하지 않고 `blocked`("입력이 바뀜, 다시 요청 필요") — 공유 산출물 버전 충돌 방지 (Codex 조건 4). **[수정 2026-11-30, 최종 검토 I3]** 첫 실행(과 그 재시도)에만 적용한다. 재개·답 실행은 7.5 변경 요청 흐름에서 입력이 바뀌는 것이 정상이므로 막지 않고, 새 해시를 기록한 뒤 지시문에 "입력이 바뀜: <경로>"를 붙인다.
- 경로는 프로젝트 폴더 기준 상대 경로 (**[제안]** 사용자 프로필 경로 하드코딩 문제 재발 방지).

### 6.3 결과 JSON 확장 (`schemas/agent-result.schema.json`)

기존 필드는 그대로 두고 **선택 필드만 추가** (기존 결과 파일 호환):

| 필드 | 뜻 |
|---|---|
| `req_id` | 이 실행이 처리한 요청 |
| `session_id` | `--resume`용 |
| `inputs` | 실제로 읽은 입력 `{kind, path, sha256}` |
| `artifacts[].sha256` | 만든 산출물 해시 (git 없을 때 추적용) |
| `requests` | 실행 중 올린 하위 요청 `{topic, goal, inputs}` 목록 — 배정 스크립트가 요청 파일로 만듦 |
| `missing` | 필수 입력이 없어 멈췄을 때 무엇이 필요한지 `{kind, why}` |

`status` enum에 `waiting`(하위 요청 답을 기다림), `blocked`(필수 입력 없음) 추가.

**[제안] 에이전트는 요청 파일을 직접 쓰지 않는다.** 결과 JSON의 `requests`에 적고 끝내면 배정 스크립트가 `01-Open/`에 만든다. 이유: 게시판 상태를 바꾸는 쪽이 스크립트 하나뿐이라 claim·잠금·계보 계산이 단순해지고, 에이전트 프롬프트에 게시판 규칙을 넣을 필요가 없다.

## 7. 동작

### 7.1 요청 한 건의 흐름

```
open ──claim(배타 생성 .lock)──▶ claimed ──claude -p 실행──▶ running
running 종료 후 결과 JSON의 status 로:
  done             → 04-Closed. 이 요청을 기다리던 부모가 있으면 부모 재개 판정
  waiting          → requests[]를 하위 요청으로 올리고 03-Waiting (waiting_on 기록)
  needs_approval   → 03-Waiting. 사용자가 답하면 open 으로 (같은 session_id로 --resume)
  blocked          → 04-Closed. missing[] 을 요청자에게 돌려줌 (요청자가 user면 승인 카드)
  failed           → attempt < 3 이면 open 으로 재시도, 아니면 04-Closed
부모 재개: waiting_on 이 모두 done/failed/unhandled/blocked 가 되면
  부모를 open 으로 되돌리고 --resume <부모 session_id> 로 "하위 요청 결과: …" 를 넘김
```

- **claim** = `02-Claimed/x.lock`을 **배타 생성**(`os.open(..., O_CREAT|O_EXCL)`)한 쪽만 `01-Open/x.json` → `02-Claimed/x.json`으로 옮긴다. 배타 생성에 실패하면 다른 쪽이 이미 가져간 것이다. 배정 스크립트는 `bus.lock`(배타 생성)으로 1개만 실행되므로 이중 안전장치다. (Codex 조건 1)
  - **rename만으로 claim하지 않는다.** 이 PC 시험에서 4개 프로세스가 동시에 rename하면 300개 중 약 200개가 중복 성공했다. 배타 생성은 중복이 0이었다 (`docs/evaluations/2026-11-29_codex-findings_recheck.md` 1장).
- 하위 에이전트는 상주하지 않는다. "기다림" = 실행을 끝내고 `waiting`으로 나간 뒤, 답이 오면 **같은 세션을 재개**한다.
- **실행 명령 [제안]**: `claude -p --agent <owner> --session-id <uuid> --output-format json --permission-mode acceptEdits "<지시>"`.
  지시 = 요청 파일 경로 + 배정 스크립트가 정한 `task_id` + "결과를 `99-Agent/<task_id>.json`에 쓴다". 재개 시 지시 = 하위 요청별 `{req_id, topic, status, 결과 파일 경로}` 목록.
  `bypassPermissions`는 쓰지 않는다. 허용 도구는 각 에이전트 정의의 `tools`와 프로젝트 settings로 제한 (**확인함, 2026-11-30, claude 2.1.331 실측**: `--permission-mode acceptEdits` 헤드리스에서 Read·Write 모두 권한 때문에 막히지 않음. 사용자 훅 PreToolUse(Fact-Forcing Gate)가 첫 Write를 1회 거절했으나 에이전트가 같은 호출을 다시 해서 통과함. `--resume <uuid>`는 `--agent` 없이도 같은 세션으로 이어졌고(`--agents`는 같이 줬으므로 `--agents` 불필요 여부는 미확인), 세션 기록에 앞선 실행이 남아 있음. `--session-id`로 처음 만든 uuid가 그대로 session_id였음).

### 7.2 반복·순환·비용 상한 (Codex 조건 2, 6)

| 상한 | 값 | 넘으면 |
|---|---|---|
| 요청당 실행 횟수 `attempt` | 3 (architecture 2장 C) | `failed` 종료, 요청자에게 원인 전달 |
| 계보 깊이 `depth` | **[제안]** 3 | 하위 요청을 만들지 않고 `needs_approval`("깊이 초과, 사용자 판단") |
| 순환 | 같은 `root` 아래에 **같은 topic + 같은 입력 해시** 요청이 이미 있으면 | 새로 만들지 않고 기존 요청 결과를 기다림 (A→B→A 차단) |
| 물린 쌍 반복 | DSM으로 정한 쌍(mech↔sch-pcb, sch-pcb↔parts, sch-pcb↔fw)만 서로 제안 왕복 허용. 상대 수락 / 같은 제안 재등장(진척 없음) / 왕복 3회 | 반복 종료 → `needs_approval`, 충돌 우선순위를 근거로 사용자가 결정 |
| root 전체 실행 횟수 | **[사용자 2026-11-29] 상한 없음 — 사용하면서 정한다.** 대신 root별 실행 횟수·재개 횟수를 `bus.py status`에 표시하고 `events.jsonl`에 남겨 나중에 상한을 정할 근거로 쓴다. 종료는 보장되지 않는다(아래 구멍). 이상하면 사용자가 `bus.py cancel <root>`로 그 묶음을 취소한다. 구멍: `attempt`는 `failed`만 세므로, 재개된 부모가 입력이 다른 새 요청을 올리며 `waiting`을 반복하는 것은 제한이 없다 (재검증 문서 3장) | 없음 (기록·표시만) |
| 동시 실행 | **[제안]** 에이전트별 1개 (KiCad·Fusion은 PC에 한 개만 띄우므로 같은 도구 쓰는 실행끼리도 1개) | 대기 (open 유지) |

- **[사용자] 시간·비용 상한은 보류.** 결과물의 정확도·품질이 우선이라 사용하면서 정한다. 그 전까지는 제한 없이 실행하고, 각 결과 JSON의 `usage`(토큰·비용·시간)만 기록해 나중에 상한을 정할 근거로 쓴다 (**확인함, 2026-11-30, claude 2.1.331 실측**: 비용 필드는 `total_cost_usd`이고 `bus_flow._cost`가 그대로 읽어 events의 `cost_usd`에 기록됨 (0.5957, 0.7329 USD). `--max-budget-usd`는 한 턴이 끝난 뒤 검사해 상한을 넘긴 값이 기록되며, 이 PC 하네스에서는 첫 호출이 읽기 2번에 0.5957 USD라 0.5 상한으로는 한 건도 못 끝냄. 일반 실행에는 넣지 않는 현재 결정이 맞음).

### 7.3 받을 에이전트가 없을 때 / 단독 실행 (Codex 조건 3, 개별 사용 요구)

- 주제가 등록부에 없음, 담당 정의 파일 없음, 이번 실행에서 꺼짐 → 즉시 `unhandled`로 닫고 **사용자 승인 카드**를 만든다:
  "`mech.outline` 요청을 받을 에이전트가 없습니다 — ① 파일을 직접 지정 ② 이 값 없이 진행(해당 항목 보류) ③ 취소".
  ①을 고르면 그 파일을 요청 결과로 등록하고 기다리던 부모를 재개.
- 단독 실행 예 (기구는 사용자가 직접 끝냄):
  ```
  python scripts/bus.py post --project <p> --topic sch.netlist --from user --goal "회로 작성" \
      --input spec=00-Spec/spec.yaml --input interface=01-Case/03-PCB/outline.dxf
  python scripts/bus.py run  --project <p> --agents sch-pcb,parts
  ```
  `--agents`에 없는 에이전트(mech 등)로 가는 요청은 모두 위 카드로 온다. 메인은 필요 없다.
- **[제안]** 대시보드가 생기기 전까지 승인 카드는 `python scripts/bus.py status`로 보이고 `bus.py answer <req_id> <선택>`으로 답한다.

### 7.4 배정 스크립트 재시작 복구

- 상태는 전부 파일에 있으므로 재시작 시: `02-Claimed/`에 있는데 실행 프로세스가 없는 요청 → `attempt` +1 하고 `open`으로 되돌림.
- `bus.lock`이 남아 있는데 그 PID가 살아 있지 않으면 잠금 해제 (**[제안]**).

### 7.5 공유 산출물 쓰기 담당 (Codex 조건 4)

`shared/bus/artifacts.yaml`:

```yaml
interface.yaml: {writer: mech}      # 기구↔PCB 계약 (architecture 5장). [제안] 외곽·고정구멍·노출부품 위치가 기구 쪽 결정이라
pinmap.yaml:    {writer: sch-pcb}   # 핀맵 동결 게이트 전까지만 변경 (PCB-S07)
spec.yaml:      {writer: requirements}
```

- 담당이 아닌 에이전트가 바꾸고 싶으면 `<산출물>.change` 주제로 요청 → 담당이 반영하거나 거절(사유). 거절 시 충돌 우선순위(안전 > DFM > 기구 기능 > 디자인 > 단가)로 요청자가 판단, 그래도 안 되면 `needs_approval`.
- 배정 스크립트는 결과 JSON의 `artifacts` 경로가 담당표와 어긋나면 그 결과를 `failed`로 처리 (코드로 강제).
- 수정 전 백업 규칙(CLAUDE.md)은 에이전트 몫으로 유지. 배정 스크립트가 대신 백업할지는 git 도입 시 다시 정함.

### 7.6 이벤트 로그 `98-Bus/events.jsonl`

한 줄 = `{"at","req_id","root","topic","agent","from_status","to_status","detail","cost_usd"}`.
상태를 바꾸는 쪽은 배정 스크립트뿐이므로 기록도 스크립트만 한다 (architecture 2장 H "JSON 이벤트 로그" 구현).
**상태의 원천은 요청 파일**이고 이 로그는 감사·대시보드용이다 (이벤트 소싱 아님 — 로그로 상태를 다시 만들지 않음).
사용자 답을 기다리는 요청(`needs_approval`, `unhandled` 카드)은 `status` 출력에 **멈춤(paused)** 으로 모아 보여 준다. 시간 만료는 두지 않는다(시간 상한 보류).

### 7.7 단계 DAG + 게이트 `shared/bus/pipeline.yaml`

architecture 4장 파이프라인을 순서 목록이 아니라 **선행 산출물 기준 DAG**로 적는다.

```yaml
stages:
  parts_1:      {owner: parts,   needs: [spec],                      gives: [parts_candidates]}
  mech_concept: {owner: mech,    needs: [spec],                      gives: [concept_step, exposed_parts]}
  gate_1:       {gate: user,     needs: [parts_candidates, exposed_parts]}
  interface:    {owner: mech,    needs: [gate_1],                    gives: [interface]}
  schematic:    {owner: sch-pcb, needs: [interface, parts_candidates], gives: [netlist]}
  mech_detail:  {owner: mech,    needs: [interface],                 gives: [case_step]}
  parts_2:      {owner: parts,   needs: [netlist],                   gives: [parts_verified]}
  pcb:          {owner: sch-pcb, needs: [parts_verified, interface], gives: [kicad_pcb, pinmap]}
  gate_pinmap:  {gate: user,     needs: [pinmap]}
  firmware:     {owner: fw,      needs: [gate_pinmap],               gives: [fw_src]}
  bom:          {owner: bom,     needs: [gate_pinmap, parts_verified], gives: [bom_csv]}
  # 결정적 검증 → Codex → gate_3 은 각 에이전트를 만들 때 이어 붙임
```

- 단계는 `needs`의 산출물이 **모두 있으면** 시작 가능. 산출물은 에이전트가 만들었든 **사용자가 직접 지정했든**(`bus.py provide <산출물> <경로>`) 같게 본다 → 개별 사용: 기구를 직접 했으면 `interface`·`case_step`을 지정하고 `schematic`부터 돌린다.
- `gate`는 사용자 승인 전에는 통과하지 않는다 (게이트 = `needs_approval` 카드).
- 단계 하나 = root 요청 하나. 단계 안의 중간 요청은 7.1의 버스로.
- **[제안]** 메인이 생기기 전에는 `bus.py next`가 "지금 시작할 수 있는 단계"를 보여 주고, 사용자가 `bus.py start <stage>`로 시작한다. 메인은 나중에 이 판단을 대신한다.

### 7.8 변경 전파 (산출물 구독)

- 산출물이 바뀌면(해시 변화) 배정 스크립트가 pipeline.yaml에서 그 산출물을 `needs`로 쓰는 **직접 다음 단계**를 찾아 "재검토 필요"로 표시한다. 예: `pinmap` 변경 → `firmware`, `bom` (PCB-S07).
- **첫 구현은 표시만** 하고 재실행은 사용자가 정한다 (Codex: 자동 재작업은 연쇄·중복 위험). 자동 생성은 영향 분석·중복 병합·오래된 요청 취소 규칙을 만든 뒤.

## 8. 메인 감독 에이전트와의 관계 (나중에 만듦)

- **분할**: spec 계약 검사 결과(route 목록) → owner별 "미정 해결" 요청 + pipeline.yaml에서 시작 가능한 단계를 `from: main`으로 올림.
- **감시**: Magentic-One의 task ledger / progress ledger 역할. 단, ledger 자체는 게시판 상태(요청 파일 + 단계 상태)이고 메인은 그것을 **읽고 판단**만 한다 — 진척 없음·반복 감지, 재계획 제안. 중간 요청을 중계하지 않음.
- **종합**: 단계·게이트별로 닫힌 요청의 결과를 모아 게이트 판정 자료·최종 보고.
- 이 설계는 메인이 없어도 완결된다. 메인은 "요청을 올리는 또 하나의 사용자"다.

## 9. 개별 에이전트 입출력 계약 (모든 하위 에이전트 공통)

에이전트를 만들 때 정의 파일에 아래를 지킨다.

1. **입력은 파일로만**: 받은 `inputs` 경로와 spec 외에 다른 에이전트 상태를 가정하지 않는다.
2. **필수 입력이 없거나 해시가 안 맞으면** 추측 없이 `status: blocked` + `missing[]`.
3. **다른 담당의 값이 필요하면** 직접 만들지 않고 `requests[]`에 적고 `status: waiting`으로 끝낸다.
4. **사용자 판단이 필요하면** `approvals[]` + `status: needs_approval` (선택형, 복수 선택 허용).
5. **출력**: 결과 JSON(6.3) + 도메인 파일. 출처·L1/L2 검사 결과는 기존 규칙 그대로.
6. 작업 파일은 CLAUDE.md "작업 파일 관리"(`_temp/<task_id>/` → `_archive/`) 그대로.
7. **[v0.3] 산출물마다 결과 JSON에 요약·색인·근거 위치를 남긴다** (13.2). 받은 색인은 지도로만 쓰고, L1 수치·데이터시트 값은 원본의 해당 위치를 읽어 확인한다.

## 10. 첫 구현 범위 (계획 단계에서 세분)

1. `shared/bus/` 등록부(topics·artifacts·pipeline)·요청 스키마·설명서, 결과 스키마 확장
2. `scripts/bus.py` (post / run / status / answer / provide / next / start / cancel) + `scripts/test_bus.py`
   시험: claim 경합(배타 생성, 다중 프로세스), root 취소 → 하위 요청 cancelled, 깊이·순환 차단, 구독자 없음 → unhandled, waiting → 부모 재개, 해시 불일치 → blocked, 재시작 복구, 단계 DAG 시작 판정(사용자 지정 산출물 포함), 산출물 변경 → 재검토 표시, 물린 쌍 왕복 3회 → needs_approval
   **[제안]** 실제 `claude -p` 대신 가짜 에이전트(결과 JSON을 바로 쓰는 스크립트)로 시험 — 비용 0
3. `init_project.py`에 `98-Bus/` 추가
4. 문서 갱신: `CLAUDE.md` 구조 문단("메인을 거친다" → 게시판), `architecture.md` 0장·2장 C·6장, `HANDOFF.md`
5. 실제 `claude -p --agent` 1회 시험 (최소 에이전트, 예산 0.5 USD) — `--output-format json`의 비용 필드, `--resume` 재개 확인

이후: 첫 하위 에이전트 = **부품 검증(parts)** (HANDOFF 다음 할 일 2번, `projects/interview-test/00-Spec/01-Concept/parts_feedback.md`가 출발점).

## 11. 빌더에게 남긴 것

- `bus.py` 내부 구조, 폴링 간격(**[제안]** 5초), 로그 문구
- 프로세스 트리 종료 방법 (Windows `taskkill /T` 등)
- `req_id` 생성 규칙 세부 (날짜 + 순번, 충돌 시 재시도)

## 12. 미정 (이 설계로 정하지 않음)

- 부품 자동 대체 허용 범위 (HANDOFF 3장) — 그 전까지 parts의 대체는 `needs_approval`
- 형상관리(git) 도입 시 해시 기록을 커밋 해시로 바꿀지

## 13. 토큰 절감 (v0.3, 승인됨 2026-11-30)

**배경 (실측, Task 8 세션 `a68b3b21`, claude 2.1.331, 2026-11-30):** 파일을 읽기 전 첫 턴의 기본 맥락이 `cache_creation_input_tokens` 73,961. 파일 Read 1회는 600~1,500 토큰. `--resume` 재개는 이전 내용을 캐시에서 읽는다. → 낭비의 대부분은 **기본 맥락**, 다음이 **세션 사이(다른 에이전트·새 요청)의 중복 읽기**.

**결정 [사용자, 2026-11-30]:** LLM 게시판 요약 에이전트는 두지 않는다 (호출마다 기본 맥락 비용 + 요약 손실로 L1 수치 누락 위험). 아래 세 가지를 넣는다. 큰 파일 유형 한정 요약은 13.3 측정 뒤 별도 판단.

**공통 원칙 (정확도 우선):** 색인·요약은 **탐색용 지도**다. 원본 확인, `sources` 기록, L1 검사 의무는 그대로다. 색인이 없거나 틀려도 에이전트는 원본을 읽어 같은 결과를 내야 한다.

교차 검증: `.superpowers/sdd/2026-11-29-agent-bus/q-token-design-codex.md` (조건부 적합 → Important 7건·Minor 4건 반영).

### 13.1 결정적 색인 (스크립트, LLM 없음)

- `scripts/bus_index.py` 의 `index_file(path) -> dict`. 내용: `{sha256, size, lines, kind, toc}` — **경로는 넣지 않는다** (같은 내용·다른 경로 혼동 방지). 저장 `98-Bus/index/<sha256>.json`, 같은 해시면 다시 만들지 않는다. 경로는 요청 `inputs[].path`가 지시문에 따로 준다.
- `toc`는 형식별로만: `.md` → 제목 줄과 줄 범위, `.yaml/.json` → 최상위 키와 줄 범위, `.kicad_sch/.kicad_pcb` → 최상위 S-식 항목 수 **[제안]**. PDF·STEP·그 밖 → `toc` 없음 (pypdf 등 새 의존성 안 들임, 필요가 측정되면 추가).
- **시점:** 실행 직전(`_launch_one`이 `_input_check`로 입력 해시를 다시 계산하는 그 자리)에 현재 해시로 색인을 찾고, 없으면 만든다. 요청 생성 시점의 색인을 쓰지 않으므로 재개 중 입력이 바뀌어도(6.2, 막지 않음) 색인은 항상 지금 내용과 맞는다. 결과 `artifacts[]`도 결과를 받을 때 같은 방식으로 만든다.
- **지시문:** 입력마다 한 줄 — `경로 (크기, 줄 수, 목차: 98-Bus/index/<hash>.json)` + "목차로 필요한 부분만 읽어도 되나, 수치·핀·정격·규칙 판단은 해당 원본 부분을 직접 읽어 확인".
- **실패:** 색인 실패(읽기 오류·쓰기 실패·프로젝트 밖 경로)는 요청을 막지 않는다. 그 입력 줄은 `경로 (색인 없음 — 원본을 읽을 것)`으로 바뀌고 (toc가 비었을 뿐이면 색인은 있고 줄은 `목차 없음 — 원본을 읽을 것`) bus.log에 남긴다 (events.jsonl은 상태 전이 전용). 큰 텍스트는 offset/limit, PDF는 쪽 범위로 나눠 읽으라고 지시문에 적는다.
- **정리:** 색인 파일은 지우지 않는다 (삭제 금지 원칙, 파일 수 KB 단위). 해시로 찾으므로 낡은 색인이 잘못 쓰일 일은 없다.

### 13.2 결과 JSON의 산출물 요약·색인

- 결과 스키마 `artifacts[]`에 선택 필드 추가: `summary` (한두 문장), `index` `[{topic, loc}]` — `loc`은 `"L40-88"`, `"p.12"`, `"sheet:Power"` 같은 근거 위치. 필드가 없는 기존 결과도 그대로 받는다.
- 배정 스크립트(`_check_result`)는 형식만 검사한다 (`summary` 문자열, `index` 항목마다 `topic`·`loc` 문자열). 형식이 틀리면 지금의 다른 형식 오류와 같이 처리. 내용 검증은 하지 않는다 — 공통 원칙대로 탐색용이다.
- 부모 재개 지시문의 "하위 요청 결과:" 줄에 자식 `artifacts[].summary`를 함께 넣는다 (부모가 다음 행동을 정하는 데만 쓰고, 값은 원본에서 확인).

### 13.3 에이전트별 기본 맥락 줄이기 (측정 먼저)

- **등록부 `shared/bus/agents.yaml`** (새 파일): 에이전트별 `{model, tools, mcp}`. 값은 측정 뒤 정해 사용자 승인. 등록부에 없는 에이전트·버스 밖 직접 실행(`claude --agent X`)은 지금과 같다 (아무 플래그도 안 붙임).
- **세션 설정 고정:** 첫 실행 때 붙인 설정을 요청 파일 `launch` 필드에 기록하고, 재시도·재개에는 **같은 값**을 붙인다 (세션 도중 등록부가 바뀌어도 그 세션은 처음 설정 유지). `--resume`과 함께 붙인 플래그가 실제로 적용·유지되는지는 측정 단계에서 실험으로 확인하고 결과를 기록한다 **[확인 필요]**. 적용되지 않으면 이 절의 해당 플래그는 쓰지 않는다.
- **`allowed_tools`[]** (2026-12-01 추가): `--allowedTools` 권한 허용 목록. `--setting-sources project,local`이 사용자 전역 허용 규칙을 빼고 `claude -p`는 승인 창이 없어, 허용을 안 하면 WebSearch/WebFetch 호출이 전부 거부됐다 (실제 실행에서 확인). `parts`만 `[WebSearch, WebFetch]`.
- 후보 플래그: `--model`, `--tools`, `--allowedTools`, `--strict-mcp-config --mcp-config <에이전트별 JSON>`, `--setting-sources project,local`, `--exclude-dynamic-system-prompt-sections`.
- **제외:** `--bare` — CLAUDE.md 자동 탐색을 끄고 인증을 `ANTHROPIC_API_KEY`로만 받는다(`claude --help`, 2.1.331). L1/L2 규칙이 빠지므로 쓰지 않는다.
- **`--setting-sources` 사전 확인:** 측정 전에 사용자 전역 설정(`~/.claude/settings.json`)의 훅·플러그인·권한 목록을 뽑아, 안전·규칙에 필요한 것이 있는지 표로 판정한다. 필요한 것이 있으면 프로젝트 설정으로 옮길지 사용자에게 묻고, 아니면 이 플래그는 쓰지 않는다.
- **측정 `scripts/measure_baseline.py`** → `docs/evaluations/YYYY-MM-DD_baseline-tokens.md`
  - 조합: 현행 / +MCP 제한 / +도구 제한 / +setting-sources / 모두 (전수 조합은 안 함).
  - 과제 2종: ① "OK만 답하라" 1턴 (기본 맥락 크기) ② **정답이 정해진 대표 과제** — 저장소 안 자료에서 알려진 수치와 규칙 ID(`rules/*.md`의 L2 규칙 ID, CLAUDE.md L1 항목, 주어진 데이터시트 발췌의 정격값)를 찾아 결과 JSON에 쓰게 하고 정답과 대조.
  - 조합마다 2회. 기록: 입력·캐시 생성·캐시 읽기·출력 토큰, `total_cost_usd`, 정답 일치 여부, 담당 도구·MCP 노출 여부, `--resume` 1회 뒤 설정 유지 여부.
  - **탈락 기준:** 정답 하나라도 틀림 / 규칙 인용 실패 / 필요한 도구·MCP 안 보임 / 재개 뒤 설정 바뀜 → 그 조합은 쓰지 않는다.
- 모델 선택은 비용보다 정확도 우선: 판단이 필요한 에이전트(sch-pcb, parts)는 상위 모델 유지가 기본 **[제안]**, 바꿀 때는 사용자 승인.

### 13.4 구현 범위 (계획 단계에서 세분)

**A. 코드 (비용 0, 가짜 에이전트 시험)**
1. `bus_index.py` — 시험: md·yaml·json·kicad 표본 toc, 읽기 실패 → "색인 없음" 줄, 같은 해시 재사용, 다른 경로·같은 내용, 재개 중 입력 변경 → 새 해시 색인
2. 결과 스키마 `artifacts[].summary/index` + `_check_result` 형식 검사 + 재개 지시문 — 시험: 필드 없음 허용, 형식 오류 처리, 자식 summary가 지시문에 들어감
3. `agents.yaml` 읽기 + 요청 `launch` 기록·재사용 + launcher 플래그 — 시험: 미등록 에이전트 무변경, 재개 시 같은 값, 등록부 변경 뒤에도 기존 세션 유지

**B. 측정 (실제 `claude -p` 약 20회, 비용 발생 — 실행 전 사용자 확인)**
4. 전역 설정 표 → 측정 → 결과 문서 → `agents.yaml` 값 제안 → 승인

**C. 문서:** `bus.md`, 9장 계약, HANDOFF

구현 계획: `docs/superpowers/plans/2026-11-30-bus-token.md`
