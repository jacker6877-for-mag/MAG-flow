# 감시·성능 측정(watch) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**목표:** 게시판 에이전트와 외부 프로그램의 현재 단계·진행률·남은 예상 시간을 대시보드와 휴대폰 알림으로 보여 주고, 지연을 진단해 승인 뒤 개입하며, 소요 시간을 쌓아 완료 후 피드백한다.

**구조:** 에이전트와 래퍼 스크립트가 `98-Bus/progress.jsonl`에 한 줄씩 보고한다. 모델 없는 `scripts/watch.py`가 요청 파일·`events.jsonl`·`progress.jsonl`·세션 기록 수정 시각을 읽어 `98-Bus/watch/status.json`을 쓰고, 알림을 보내고, 지연이면 게시판에 `watch.diagnose`를 올린다. 판단은 `watch` 에이전트(opus)가 지연·완료 때만 한다.

**기술:** Python 표준 라이브러리 + PyYAML(이미 사용), `unittest`, 기존 게시판(`scripts/bus*.py`), 기존 대시보드(`dashboard/`).

**설계:** `docs/superpowers/specs/2026-12-21-watch-agent-design.md` — 실행하는 쪽은 이 계획과 함께 읽는다.

## 전체 제약

- 브랜치 `watch-core`에만 커밋한다. push·PR은 사용자 지시가 있을 때만.
- 파일 삭제 금지(`_trash/`로 이동). 기존 파일을 고치기 전 상태는 git이 백업이다.
- 평소 모델 비용 0. 실제 `claude -p` 실행은 작업 9에서만, 사용자 비용 승인 뒤.
- 단계 보고·진행 보고는 어떤 경우에도 호출한 쪽을 실패시키지 않는다(종료 코드 0, 예외 삼킴, 경고만).
- `events.jsonl`에는 상태 전이만 쓴다. 진행 보고는 `progress.jsonl`.
- `pcb-core`에만 있는 파일(`scripts/pcb_route.py`, `.claude/agents/pcb.md`)은 건드리지 않는다.
- 에이전트 모델은 모두 `opus`.
- 지연 기준 시작값: 단계 초과 = 경과 > max(중앙값×2, 과거 최댓값), 요청 초과 = 경과 > 주제 중앙값×2, 무응답 = 600초, 최소 기록 3건, 감시 주기 30초, 요약 알림 1800초, 누적 분석 20건, 교훈 20줄.
- 사용자에게 보이는 글(알림, 카드, 문서)은 한국어.
- 시험 실행: `python scripts/test_watch.py`, `python scripts/test_bus.py`, `python dashboard/test_dashboard.py`. 작업마다 관련 시험 전부 통과 후 커밋.

## 검토 초점

설계가 말하지 않았지만 실제로 부딪힐 입력. 각 줄의 시험은 괄호 안 작업에 넣었다.

1. `progress.jsonl`의 마지막 줄이 쓰는 도중이라 깨져 있다 → 그 줄만 건너뛰고 나머지로 계산한다. (작업 2)
2. 에이전트가 같은 단계를 다시 보고하거나 앞 단계로 돌아간다(검사 → 배선 → 검사) → 단계 소요 시간은 같은 단계 구간을 합치고, 진행률은 뒤로 가지 않는다. (작업 2)
3. 웹훅이 응답하지 않는다 → 5초 안에 포기하고 감시 주기를 막지 않는다. (작업 4)
4. `watch.py run`을 두 번 띄운다 → 두 번째는 "이미 실행 중"으로 끝난다(알림·진단 요청이 두 번 나가지 않는다). (작업 3)
5. 진단 카드에 답했는데 대상 요청이 이미 끝났다 → 오류 없이 진단 요청만 `done`으로 닫고 대상은 건드리지 않는다. (작업 5)

## 파일 구성

| 파일 | 책임 |
|---|---|
| `scripts/bus_core.py` | `report()` 진행 보고 한 줄 쓰기, 등록부에 `stages`·`watch` 읽기 |
| `scripts/bus.py` | `stage` 명령 |
| `scripts/bus_flow.py` | 환경 변수 전달, 교훈 붙이기, 개입 카드·멈춤 표시 처리, `watch` 주제 예외 |
| `scripts/watch.py` | 측정·예상·지연 감지·`status.json`·알림·요청 올리기, 명령 `run`·`stats`·`tail` |
| `scripts/test_watch.py` | 위의 시험 |
| `shared/bus/stages.yaml`, `shared/bus/watch.yaml` | 주제별 단계 목록, 지연 기준 |
| `.claude/agents/watch.md` | 진단·분석 절차 |
| `dashboard/data.py`, `dashboard/static/app.js`, `style.css` | 진행 표시 |

---

### Task 1: 진행 보고 (`progress.jsonl`, `bus.py stage`, 환경 변수)

**파일:**
- 수정: `scripts/bus_core.py`, `scripts/bus.py`, `scripts/bus_flow.py`(`claude_launcher`, `fake_launcher`)
- 생성: `shared/bus/stages.yaml`(이 작업에서는 `sch.sheet` 한 주제만, 나머지는 작업 7), `shared/bus/watch.yaml`
- 시험: `scripts/test_watch.py`(생성)

**주고받는 것:**
- 만든다: `bus_core.report(stage=None, note=None, program=None, project=None, env=os.environ) -> bool`
  - 프로젝트 = `project` 인자 또는 `env["BUS_PROJECT_DIR"]`. 둘 다 없으면 쓰지 않고 `False`.
  - 한 줄: `{"at": _now(), "req_id": env.get("BUS_REQ_ID"), "topic": env.get("BUS_TOPIC"), "agent": env.get("BUS_AGENT"), "stage", "note", "program", "pid": os.getpid()}` 중 값이 있는 것만. `program`이 있을 때만 `pid`.
  - 어떤 예외도 밖으로 내지 않는다. 실패하면 `False`.
- 만든다: `bus_core.read_progress(project) -> list[dict]` — 깨진 줄은 건너뛴다.
- 만든다: `load_registry()`의 결과에 `reg["topic_stages"]`(`{주제: [{id, name}]}`), `reg["watch"]`(지연 기준 dict). 파일이 없으면 빈 dict.
- 만든다: 실행기가 띄우는 프로세스의 환경 변수 `BUS_PROJECT_DIR`(절대 경로), `BUS_REQ_ID`, `BUS_TOPIC`, `BUS_AGENT`(담당 이름).

`shared/bus/watch.yaml`:

```yaml
min_samples: 3
stage_factor: 2      # 단계 초과: 경과 > max(중앙값 × stage_factor, 과거 최댓값)
request_factor: 2    # 요청 초과: 경과 > 주제 중앙값 × request_factor
silent_secs: 600     # 무응답
tick_secs: 30
summary_secs: 1800
review_every: 20     # 프로젝트마다 닫힌 요청 N건에 누적 분석
lessons_max: 20
```

`shared/bus/stages.yaml` 형식:

```yaml
sch.sheet:
  - {id: read, name: 자료 읽기}
  - {id: place, name: 블록 배치}
  - {id: wire, name: 배선}
  - {id: check, name: 검사}
  - {id: tidy, name: 정리}
```

- [ ] **1단계: 실패하는 시험 작성** — `scripts/test_watch.py`의 `ReportTest`

```python
def test_report_writes_line(self):          # env에 네 변수 → progress.jsonl 한 줄, stage·req_id·topic·agent 일치
def test_report_no_env_returns_false(self): # env={} → False, 파일 안 생김
def test_report_never_raises(self):         # BUS_PROJECT_DIR가 없는 폴더 → False, 예외 없음
def test_program_line_has_pid(self):        # program="ngspice" → pid 있음, stage 없음
def test_read_progress_skips_broken_line(self):  # 마지막 줄 '{"at": "2026' → 앞 줄들만
def test_stage_cmd_exit_zero_without_env(self):  # bus.main(["stage", "check"]) == 0, stderr에 경고
def test_stage_cmd_unknown_stage_marked(self):   # 목록에 없는 id → 줄에 "unknown": true
def test_launcher_env(self):                # fake_launcher로 띄운 프로세스가 BUS_REQ_ID를 받는다
```

- [ ] **2단계: 실패 확인** — `python scripts/test_watch.py ReportTest` → `AttributeError: report`
- [ ] **3단계: 구현**
  - `bus_core.report`, `bus_core.read_progress`, 등록부 두 키.
  - `bus.py`: `stage` 명령은 `add()`를 쓰지 않고 따로 등록한다(`add()`는 `--project`를 필수로 요구한다). 인자 `stage`, `--note`. `main()`의 프로젝트 확인을 거치지 않게 `fn`이 `(a)`만 받는 분기를 둔다. 항상 0을 돌려준다.
  - `claude_launcher`·`fake_launcher`: `subprocess.Popen(..., env={**os.environ, ...네 변수})`. Codex 분기에도 같은 `env`.
- [ ] **4단계: 통과 확인** — `python scripts/test_watch.py ReportTest`, `python scripts/test_bus.py` 모두 OK
- [ ] **5단계: 커밋** — `진행 보고: progress.jsonl, bus.py stage, 실행기 환경 변수`

---

### Task 2: 측정과 예상 시간

**파일:**
- 생성: `scripts/watch.py`
- 시험: `scripts/test_watch.py`의 `MeasureTest`

**주고받는 것:**
- 쓴다: `bus_core.read_progress`, `bus_core.list_requests`, `reg["topic_stages"]`, `reg["watch"]`, `98-Bus/events.jsonl`(필드 `at`, `req_id`, `topic`, `from_status`, `to_status`, `cost_usd`).
- 만든다 (모두 `scripts/watch.py`, 시각은 `datetime`, 길이는 초 `float`):
  - `read_events(project) -> list[dict]` — 깨진 줄 건너뜀.
  - `running_spans(events, req_id) -> list[tuple[datetime, datetime | None]]` — `to_status == "running"`부터 다음 전이까지. 끝나지 않았으면 끝이 `None`.
  - `stage_secs(progress, spans, now) -> dict[str, float]` — 한 요청의 단계별 소요. 단계 구간은 그 단계 보고부터 다음 단계 보고(또는 구간 끝)까지이고, `running` 구간과 겹치는 부분만 센다. 같은 단계가 여러 번 나오면 합친다. `program` 줄은 단계가 아니다.
  - `history(projects_root) -> dict` — `{"stage": {(topic, stage): [secs…]}, "topic": {topic: [secs…]}, "cost": {topic: [usd…]}}`. 닫힌 요청만. 주제 소요는 `running` 구간의 합.
  - `estimate(topic, progress, spans, hist, stages, cfg, now) -> dict` — 키 `stage`, `stage_name`, `stage_no`, `stage_total`, `note`, `elapsed`(요청의 `running` 합), `stage_elapsed`, `pct`(0~100 정수 또는 `None`), `eta`(초 또는 `None`).

`estimate` 규칙(설계 4.3):
- 단계별 중앙값이 모든 단계에 `min_samples`건 이상 있으면: `pct = (끝난 단계 중앙값 합 + min(현재 단계 경과, 현재 단계 중앙값)) / 전체 중앙값 합`, `eta = max(현재 단계 중앙값 − 현재 단계 경과, 0) + 이후 단계 중앙값 합`.
- 아니고 주제 전체 기록이 `min_samples`건 이상이면: `pct = None`, `eta = max(주제 중앙값 − elapsed, 0)`.
- 둘 다 아니면 `pct = None`, `eta = None`.
- 현재 단계 = 가장 마지막 단계 보고. `stage_no`는 지금까지 도달한 가장 뒤 단계의 순번(뒤로 가지 않는다). 보고가 없으면 `stage = None`, `stage_no = 0`.

- [ ] **1단계: 실패하는 시험 작성**

```python
def test_stage_secs_excludes_waiting(self):
    # running 10:00~10:10, waiting 10:10~10:40, running 10:40~10:50
    # 보고: read 10:00, wire 10:05, check 10:45 → read 300, wire 600(5분+5분), check 300
def test_stage_secs_merges_repeated_stage(self):   # check → wire → check: check 두 구간의 합
def test_history_only_closed_requests(self):
def test_estimate_pct_and_eta(self):
    # 중앙값 read 100, wire 300, check 100. 현재 wire, 경과 150 → pct 50, eta 250
def test_estimate_caps_current_stage(self):        # wire 경과 900 → pct 80, eta 100
def test_estimate_pct_never_goes_back(self):       # check 뒤 wire 재보고 → stage "wire", stage_no 3
def test_estimate_under_min_samples(self):         # 단계 기록 2건, 주제 기록 3건 → pct None, eta 있음
def test_estimate_no_history(self):                # pct None, eta None, stage_no·stage_total은 있음
def test_estimate_no_stage_report(self):           # stage None, stage_no 0
def test_broken_progress_line_ignored(self):       # 검토 초점 1
```

- [ ] **2단계: 실패 확인** — `python scripts/test_watch.py MeasureTest`
- [ ] **3단계: 구현** — 중앙값은 `statistics.median`.
- [ ] **4단계: 통과 확인**
- [ ] **5단계: `stats` 명령** — `python scripts/watch.py stats [--projects-root <경로>]`가 주제·단계별 `건수 | 중앙값 | 최댓값 | 비용 중앙값` 표를 낸다(기본 루트는 `REPO/projects`). 주 체크아웃의 실제 기록으로 한 번 돌려 표가 나오는지 확인한다: `python scripts/watch.py stats --projects-root "C:/Users/Jacker_Desk/Desktop/Project/00. Claude Agents/projects"`.
- [ ] **6단계: 커밋** — `watch: 단계 소요 시간, 중앙값, 진행률·남은 시간, stats`

---

### Task 3: 지연 감지, `status.json`, 감시 루프, 요청 올리기

**파일:**
- 수정: `scripts/watch.py`, `scripts/bus_flow.py`(`_launch_ready`), `shared/bus/topics.yaml`, `shared/bus/agents.yaml`, `scripts/test_bus.py`(`AGENTS`에 `"watch"`)
- 시험: `scripts/test_watch.py`의 `DetectTest`, `LoopTest`

**주고받는 것:**
- 쓴다: 작업 2의 `estimate`, `history`, `running_spans`; `bus_flow.post(project, reg, topic, frm, inputs, goal)`; `bus_core.pid_alive(pid)`.
- 만든다:
  - `session_mtime(project_root, claude_home, session_id) -> float | None` — `dashboard/data.py`의 `session_index`와 같은 규칙으로 `<session_id>.jsonl`과 `<session_id>/subagents/*.jsonl` 중 가장 최근 수정 시각. `dashboard`를 import하지 않고 같은 규칙을 `watch.py`에 둔다(대시보드는 별도 프로세스·별도 시험이다).
  - `detect(est, hist, topic, cfg, last_activity_age, program_alive, is_codex, is_watch) -> list[str]` — 걸린 규칙 이름 `"stage_over"`, `"request_over"`, `"silent"`.
  - `snapshot(project, reg, hist, now, claude_home) -> dict` — `status.json`의 내용(설계 4.8의 키 그대로, `at` 포함).
  - `tick(project, reg, state, now, claude_home, send=notify) -> dict` — `status.json`을 임시 파일에 쓰고 `os.replace`, 지연 처리, 완료 처리. 바뀐 `state`를 돌려준다.
  - `98-Bus/watch/state.json`: `{"diagnosed": ["<req_id>:<stage>"], "notified": [...], "reviewed": ["<req_id>"], "closed_count": int, "events_offset": int, "last_summary": "<시각>"}`.
  - 명령 `python scripts/watch.py run [--projects-root <경로>] [--once]` — 루트 아래 `98-Bus`가 있는 모든 프로젝트를 `tick_secs`마다. 잠금 파일 `<루트>/_watch/watch.lock`(`bus_core.exclusive_create` + pid, 죽은 pid면 가져감).
- 게시판 등록:
  - `topics.yaml`: `watch.diagnose`·`watch.review`, `owner: watch`. `needs`·`returns`는 기존 주제의 형식을 따르되 입력 종류는 `watch_delay`·`watch_review`로 하고 필요하면 `artifacts.yaml`에 그 종류를 더한다. `groups`에는 넣지 않는다.
  - `agents.yaml`: `watch: {model: opus, tools: [Read, Write, Grep, Glob, Bash], allowed_tools: ["Bash(python scripts/watch.py:*)"], mcp_config: "", setting_sources: "project,local"}`.

`detect` 규칙(설계 4.4):
- `stage_over`: 현재 단계의 과거 기록 ≥ `min_samples`이고 `stage_elapsed > max(중앙값 × stage_factor, 과거 최댓값)`.
- `request_over`: 주제 기록 ≥ `min_samples`이고 `elapsed > 주제 중앙값 × request_factor`.
- `silent`: `last_activity_age > silent_secs`이고 `program_alive`가 아님. `is_codex`면 적용하지 않는다.
- `is_watch`(담당이 `watch`)면 `silent`만 낸다.

지연 처리(`tick` 안):
- 키 `<req_id>:<stage 또는 "-">`가 `state["diagnosed"]`에 없을 때만: 알림 1회, 그리고 담당이 `watch`가 아니면 `98-Bus/watch/delay_<req_id>_<n>.json`(요청 번호, 주제, 담당, 걸린 규칙, `estimate` 결과, 그 요청의 진행 보고 줄)을 쓰고 `post(project, reg, "watch.diagnose", "watch", [{"kind": "watch_delay", "path": "98-Bus/watch/delay_…json"}], goal)`. goal = `"<req_id> <topic> 지연 진단: <규칙들>"`.

완료 처리:
- 요청이 닫혔고 `state["reviewed"]`에 없고, 다음 중 하나면 `watch.review`를 같은 방식으로 올린다(입력 `98-Bus/watch/review_<req_id>.json`): 그 요청이 `diagnosed`에 있음 / `runs − interventions ≥ 3` / `running` 합 > 주제 중앙값 × `request_factor`. 담당이 `watch`인 요청은 제외.
- 프로젝트의 닫힌 요청 수가 `review_every`의 배수를 새로 넘으면 누적 `watch.review`(입력 `98-Bus/watch/review_all_<n>.json`, 내용은 `stats` 표).

`_launch_ready` 예외(설계 4.9): 담당이 꺼져 있고 한 번도 안 돈 요청이어도 주제가 `watch.`로 시작하면 `unhandled`로 바꾸지 않고 `open`에 둔다. 이때 `snapshot`은 `watch_off: true`를 싣는다(`open` 상태의 `watch.*` 요청이 60초 넘게 남아 있으면).

실행기 멈춤(설계 4.9): `running`·`claimed` 요청이 있는데 `98-Bus/bus.lock`이 없거나 그 pid가 죽었으면 `snapshot`에 `runner_off: true`를 싣고 알림 `! 실행기가 멈춰 있음 (실행 중 요청 n개)`를 한 번 보낸다(`state["notified"]`에 `runner_off`, 실행기가 돌아오면 지운다).

- [ ] **1단계: 실패하는 시험 작성**

```python
# DetectTest
def test_stage_over_needs_min_samples(self):   # 기록 2건 → []
def test_stage_over_uses_max_of_factor_and_history(self):
    # 기록 [100, 100, 500] → 한계 500. 경과 450 → [], 경과 501 → ["stage_over"]
def test_request_over(self):
def test_silent(self):                         # 601초 → ["silent"], program_alive면 []
def test_codex_never_silent(self):
def test_watch_owner_only_silent(self):
# LoopTest (BusTestBase와 같은 임시 프로젝트, fake_launcher)
def test_tick_writes_status_json(self):        # running 요청 1개 → requests[0] 키 전부
def test_status_json_atomic(self):             # 쓰는 중 .tmp만 남기고 실패해도 이전 status.json은 온전
def test_delay_posts_diagnose_once(self):      # 같은 req·stage로 tick 두 번 → watch.diagnose 1개
def test_no_diagnose_for_watch_requests(self):
def test_review_posted_for_delayed_closed(self):
def test_review_not_posted_for_normal_closed(self):
def test_cumulative_review_every_20(self):
def test_runner_off_flag_and_single_alert(self):
def test_second_run_refused(self):             # 검토 초점 4: 잠금이 살아 있으면 run()이 1을 돌려준다
def test_watch_topic_stays_open_when_owner_off(self):  # test_bus.py TickTest에 추가
```

- [ ] **2단계: 실패 확인**
- [ ] **3단계: 구현**
- [ ] **4단계: 통과 확인** — `python scripts/test_watch.py`, `python scripts/test_bus.py`
- [ ] **5단계: 커밋** — `watch: 지연 감지, status.json, 감시 루프, 진단·분석 요청`

---

### Task 4: 알림

**파일:**
- 수정: `scripts/watch.py`, `.gitignore`(`shared/bus/watch.local.json`)
- 시험: `scripts/test_watch.py`의 `NotifyTest`

**주고받는 것:**
- 만든다: `notify(text, url=None) -> bool` — `url`이 없으면 `shared/bus/watch.local.json`의 `{"discord_webhook": "…"}`에서 읽는다. 파일이나 값이 없으면 `False`(오류 아님). `urllib.request`로 `{"content": text}`를 POST, `timeout=5`. 실패는 `98-Bus/bus.log` 형식의 줄을 `<루트>/_watch/watch.log`에 남기고 `False`.
- 만든다: `messages(project, events, state, snap, cfg, now) -> list[str]` — 보낼 글 목록. `tick`이 이것을 `send`로 보낸다.

보내는 글(설계 4.7). 프로젝트 이름을 맨 앞에 붙인다.
- `events.jsonl`의 새 줄(`state["events_offset"]` 이후) 중 `to_status == "running"`이고 그 요청의 첫 실행: `▶ <req_id> <topic> 시작 (<agent>)`
- 새 줄 중 `to_status`가 `done`·`blocked`·`failed`: `■ <req_id> <topic> <상태> <분>분 <비용>달러`
- `needs_approval`: `? <req_id> <topic> 승인 필요 — PC에서 답해 주세요`
- 지연: `! <req_id> <topic> 지연: <단계 이름> <경과>분 (평소 <중앙값>분)` + `watch_off`면 ` · watch가 실행 목록에 없어 진단 대기`
- 요약: 실행 중 요청이 있고 마지막 요약에서 `summary_secs`가 지났으면 요청마다 한 줄 `<req_id> <topic> <단계 이름> <n>/<m> <pct>% 남은 <분>분`.
- 파일 경로와 파일 내용은 넣지 않는다. 한 글은 1900자에서 자른다(디스코드 2000자 제한).
- 감시를 처음 띄울 때는 `events_offset`을 파일 끝으로 잡는다(과거 사건을 쏟아 내지 않는다).

- [ ] **1단계: 실패하는 시험 작성**

```python
def test_no_url_returns_false(self):
def test_post_body_and_timeout(self):     # urlopen을 바꿔치기: 본문 {"content": …}, timeout == 5
def test_slow_webhook_does_not_raise(self):  # 검토 초점 3: urlopen이 TimeoutError → False, 로그 한 줄
def test_start_and_end_messages(self):
def test_first_start_skips_old_events(self):
def test_summary_interval(self):          # 1799초 → 없음, 1800초 → 요약 1개
def test_message_has_no_paths(self):      # goal에 경로가 있어도 글에 '/'·'\\'로 된 경로 없음
def test_message_truncated_1900(self):
```

- [ ] **2~4단계: 실패 확인 → 구현 → 통과 확인**
- [ ] **5단계: 커밋** — `watch: 디스코드 웹훅 알림`

---

### Task 5: 개입 (진단 카드 → 멈추고 재개)

**파일:**
- 수정: `schemas/agent-result.schema.json`, `scripts/bus_flow.py`(`_finish`, `answer`, `tick`, `_message`), `shared/bus/bus.md`
- 시험: `scripts/test_bus.py`의 새 클래스 `InterveneTest(BusTestBase)`

**주고받는 것:**
- 결과 JSON `approvals[]` 항목에 선택 필드 `kind`(`"intervene"`만 허용), `target`(요청 번호), `note`(피드백 문구). `kind == "intervene"`이면 `options`는 정확히 `["계속 기다림", "멈추고 피드백으로 재개", "요청 취소"]`.
- `_finish`: 카드에 `kind`·`target`·`note`를 옮긴다. `kind == "intervene"`인데 `target`·`note`가 없거나 `options`가 다르면 기존 결과 거부 경로로 보낸다.
- `answer()`: `card.get("kind") == "intervene"` 분기를 `limit` 분기 앞에 둔다.
  - `계속 기다림`: 진단 요청을 `done`으로(`by="user"`, detail `계속 기다림`).
  - `멈추고 피드백으로 재개`: 대상이 `running`이면 대상 요청에 `req["interrupt"] = {"note": card["note"], "by": <진단 요청 번호>}`를 저장하고 진단 요청을 `done`으로. 대상이 `running`이 아니면 대상은 건드리지 않고 진단 요청만 `done`(detail `대상이 이미 끝남`).
  - `요청 취소`: `cancel_root(project, 대상의 root)` 뒤 진단 요청을 `done`으로.
  - 어느 답이든 진단 요청을 `open`으로 돌리지 않는다.
- `tick`: `_handle_cancelled` 다음에 `_handle_interrupts(project, procs)`.
  - `procs`의 요청 중 `interrupt`가 있는 것: `_kill(proc)`, `del procs[rid]`, `state_lock` 안에서 `resume_kind = "revise"`, `answer_note = interrupt["note"]`, `interventions += 1`, `interrupt = None`, `transition(project, req, "open", "user", "개입: <note 앞 80자>")`. `attempt`는 그대로 둔다.
  - `_finish`는 `running`이 아닌 요청을 무시하므로 죽인 프로세스의 결과는 버려진다.
- `_message`의 `revise` 문구(`사용자 수정 요청: …`)를 그대로 쓴다.

- [ ] **1단계: 실패하는 시험 작성**

```python
def test_card_carries_kind_target_note(self):
def test_intervene_card_wrong_options_rejected(self):
def test_wait_closes_diagnose_only(self):
def test_resume_marks_target_and_closes_diagnose(self):
def test_tick_kills_and_reopens_with_note(self):
    # 대상이 open으로, resume_kind "revise", answer_note == note, attempt 그대로, interventions == 1
def test_reopened_message_has_feedback(self):   # 다음 실행 지시문에 "사용자 수정 요청: <note>"
def test_cancel_answer_cancels_target_root(self):
def test_target_already_closed(self):           # 검토 초점 5: 예외 없음, 진단 done, 대상 그대로
def test_diagnose_not_reopened_after_answer(self):
```

- [ ] **2~4단계: 실패 확인 → 구현 → 통과 확인** — `python scripts/test_bus.py` 전체 OK
- [ ] **5단계: `shared/bus/bus.md`에 "감시·개입" 절** — 진행 보고, `watch` 주제 예외, 개입 카드 답 세 가지와 "진행 중이던 단계는 다시 한다".
- [ ] **6단계: 커밋** — `게시판: 개입 카드(멈추고 피드백으로 재개)`

---

### Task 6: `watch` 에이전트, `tail`, 교훈

**파일:**
- 생성: `.claude/agents/watch.md`
- 수정: `scripts/watch.py`(`tail`), `scripts/bus_flow.py`(`_message` 첫 실행)
- 시험: `scripts/test_watch.py`의 `TailTest`, `scripts/test_bus.py`의 `LessonsTest`

**주고받는 것:**
- 만든다: `python scripts/watch.py tail <req_id> --project-dir <경로> [--last 40]` — 그 요청의 세션 기록에서 최근 도구 호출을 한 줄씩: `<시각> <도구> <명령 또는 대상 앞 120자> <걸린 초> <ok|error>`. 맨 아래에 "같은 명령 반복" 요약(같은 줄이 3회 이상이면 `×n`). 세션 기록의 형식은 `dashboard/data.py`의 `_session_tokens`가 읽는 방식과 실제 파일 한 개를 보고 맞춘다. 출력은 200줄을 넘기지 않는다.
- 만든다: `bus_flow._lessons(project, owner) -> str` — `<project의 부모>/_watch/lessons/<owner>.md`의 처음 `lessons_max`줄. 없으면 `""`.
- `_message` 첫 실행 지시문 끝에, 교훈이 있으면 `\n이전 실행의 교훈 (감시 에이전트 기록):\n<줄들>`.
- 교훈·제안 파일 위치: `<projects 루트>/_watch/lessons/<에이전트>.md`, `<projects 루트>/_watch/proposals.yaml`, 고치기 전 사본 `<projects 루트>/_watch/lessons/_trash/<YYMMDD>_<에이전트>.md`.

`.claude/agents/watch.md` 내용(다른 정의의 앞머리 형식을 따른다):
- 설명: 감시 에이전트. 주제 `watch.diagnose`, `watch.review`. 모델 없는 `watch.py`가 측정하고, 이 에이전트는 판단만 한다.
- 도구: Read, Write, Grep, Glob, `Bash(python scripts/watch.py:*)`.
- 공통: 세션 기록 원본을 Read로 열지 않는다. 다른 에이전트의 정의·스크립트·규칙·산출물을 고치지 않는다. 숫자는 `watch.py`의 출력을 그대로 쓰고 직접 세지 않는다.
- `watch.diagnose` 절차: ① 입력 `delay_*.json` 읽기 ② `watch.py tail <대상>` ③ 대상 요청 파일의 `status` 확인 — `running`이 아니면 `approvals` 없이 `status: done`, summary `대상이 이미 끝남` ④ 원인을 한두 줄로(반복 명령, 오류, 외부 프로그램 대기, 입력 부족 중 무엇인지와 근거 횟수·시간) ⑤ 결과 JSON에 `status: needs_approval`, `approvals` 한 개: `kind: intervene`, `target`, `note`(재개 때 대상 에이전트가 읽을 피드백 — 무엇을 그만하고 무엇을 할지 3줄 이내), `question`(원인 + "재개하면 진행 중이던 단계는 다시 합니다"), `options` 세 개 고정.
- `watch.review` 절차: ① 입력 읽기 ② `watch.py stats` ③ 요청별이면 `watch.py tail <대상> --last 200` ④ 교훈 — 근거가 이 요청에 있고 다음 실행에서 그대로 따를 수 있는 것만, 한 줄에 하나, 끝에 `(<req_id>, <날짜>)`. 고치기 전 파일을 `_trash`에 복사한 뒤 쓴다. 20줄을 넘으면 겹치는 줄을 합친다. ⑤ 정의·스크립트·규칙 변경이 필요하면 `proposals.yaml`에 `{id, target_file, change, evidence: [req_id…], expected, status: proposed}`를 더하고 `approvals`에 제안마다 선택지(`multi: true`, 선택지는 제안 id와 "모두 보류"). 답을 받은 재개에서는 고른 제안의 `status`를 `approved`로만 바꾼다. 적용은 하지 않는다.
- 결과 JSON은 `schemas/agent-result.schema.json` 형식.

- [ ] **1단계: 실패하는 시험 작성**

```python
# TailTest — 시험용 세션 기록 파일을 임시 폴더에 만든다
def test_tail_lists_tool_calls(self):
def test_tail_marks_repeats(self):        # 같은 명령 4회 → "×4"
def test_tail_max_200_lines(self):
def test_tail_missing_session(self):      # 종료 코드 0, "세션 기록 없음"
# LessonsTest
def test_first_run_message_has_lessons(self):
def test_no_lessons_file_no_section(self):
def test_lessons_capped_at_20_lines(self):
def test_resume_message_has_no_lessons(self):
```

- [ ] **2~4단계: 실패 확인 → 구현 → 통과 확인**
- [ ] **5단계: 정의 형식 확인** — `python scripts/test_bus.py RegistryTest`(등록부의 에이전트 이름·실행 플래그 검사) OK
- [ ] **6단계: 커밋** — `watch 에이전트 정의, tail, 교훈을 첫 실행 지시문에`

---

### Task 7: 기존 에이전트의 단계 보고, 외부 프로그램 보고

**파일:**
- 수정: `shared/bus/stages.yaml`, `shared/bus/agents.yaml`, `.claude/agents/parts.md`·`mech.md`·`sch.md`·`sch-verify.md`, `scripts/fusion/run_fusion.py`, `scripts/spice_run.py`
- 시험: `scripts/test_watch.py`의 `StagesTest`, 각 래퍼의 기존 시험

**주고받는 것:**
- 쓴다: `bus_core.report(...)`(작업 1).

- [ ] **1단계: 단계 목록 초안** — 각 정의의 절차를 읽고 `topics.yaml`의 모든 주제(`watch.*`, `gate.*`, `codex.*` 제외)에 단계 3~7개를 적는다. 한 단계는 "끝났는지 에이전트가 분명히 아는 구분점"이어야 한다. `bom`·`fw` 주제는 정의가 없으므로 빈 목록 `[]`.
- [ ] **2단계: 사용자 확인** — 주제별 단계 목록을 표로 보여 주고 확인받는다(선택형 질문). 받은 수정을 반영한다.
- [ ] **3단계: 시험 작성·통과**

```python
def test_every_topic_has_stages_entry(self):   # watch.*·gate.*·codex.* 제외 모든 주제가 stages.yaml에 있음
def test_stage_ids_unique_per_topic(self):
def test_agents_allow_stage_cmd(self):         # parts·mech·sch·sch-verify의 allowed_tools에 "Bash(python scripts/bus.py stage:*)"
```

- [ ] **4단계: 정의 수정** — 네 정의 각각에 같은 단락을 넣는다:

```markdown
## 진행 보고
단계가 바뀔 때마다 `python scripts/bus.py stage <단계 id>`를 부른다. 단계 id는 `shared/bus/stages.yaml`의 이 주제 목록에서 고른다.
한 단계가 길면 그 안의 구분점에서 `python scripts/bus.py stage <단계 id> --note "<한 줄>"`로 다시 부른다(예: `--note "시트 2/4"`).
이 명령은 실패해도 작업에 영향이 없다. 실패하면 무시하고 계속한다.
```

  `agents.yaml`의 네 에이전트 `allowed_tools`와, `mech.md`·`sch-verify.md` 앞머리 `tools:`에 `Bash(python scripts/bus.py stage:*)`를 더한다.
- [ ] **5단계: 래퍼** — `run_fusion.py`는 Fusion 명령을 보내기 직전에 `bus_core.report(program="fusion", note=<명령 이름>)`, 끝난 뒤 `note="끝"`. `spice_run.py`는 ngspice 실행 직전과 직후에 `program="ngspice"`. 프로젝트 폴더는 환경 변수에 있으면 그것을 쓰고, 없으면 보고하지 않는다(설계 4.2). `scripts/fusion/`에서 `bus_core`를 import하는 경로는 그 폴더의 다른 스크립트가 상위 `scripts/` 모듈을 가져오는 방식을 따른다.
- [ ] **6단계: 통과 확인** — `python scripts/test_watch.py`, `python scripts/test_bus.py`, `python -m unittest scripts.test_spice_run`(있으면), Fusion 래퍼의 기존 시험
- [ ] **7단계: 커밋** — `에이전트 단계 보고 규칙, 주제별 단계 목록, Fusion·ngspice 진행 보고`

---

### Task 8: 대시보드

**파일:**
- 수정: `dashboard/data.py`, `dashboard/static/app.js`, `dashboard/static/style.css`, `dashboard/README.md`
- 시험: `dashboard/test_dashboard.py`

**주고받는 것:**
- 쓴다: `<프로젝트>/98-Bus/watch/status.json`(작업 3) — `{"at", "watch_off", "requests": [{req_id, agent, topic, stage, stage_name, stage_no, stage_total, note, elapsed, stage_elapsed, pct, eta, delayed: [규칙…], last_activity}], "programs": [{program, pid, req_id, note, elapsed, alive}], "stage_table": {req_id: [{stage, name, secs, median}]}}`. `stage_table`은 작업 3의 `snapshot`이 실행 중 요청에 대해 채운다(이 작업에서 `snapshot`에 더한다).
- 만든다: `data.watch(pdir, now) -> dict` — 파일을 읽어 그대로 돌려주되 `stale`(파일이 없거나 `at`이 120초보다 오래됨)을 더한다. `state()`의 결과에 `"watch"` 키로 넣고, `agents[]` 각 항목에 그 에이전트의 실행 중 요청 진행(`progress`: `stage_name`, `stage_no`, `stage_total`, `pct`, `eta`, `delayed`)을 붙인다.

화면(읽기 전용, 버튼 없음):
- 에이전트 목록 행: 실행 중이면 `<단계 이름> n/m`, 진행률 막대(`pct`가 없으면 막대 없이 단계만), `남은 약 N분`(`eta`가 없으면 `예상 없음`), 지연이면 표시.
- 작업 세부: 단계별 표 `단계 | 이번 | 평소(중앙값)`.
- 위쪽 작은 뷰 옆: 실행 중 외부 프로그램 `이름 · 경과 · 마지막 보고`, 죽었는데 끝 보고가 없으면 `비정상 종료`.
- `stale`이면 `감시 꺼짐`을 표시하고 진행 값은 숨긴다.

- [ ] **1단계: 실패하는 시험 작성**

```python
def test_watch_missing_file_is_stale(self):
def test_watch_old_file_is_stale(self):        # at이 121초 전
def test_state_attaches_progress_to_agent(self):
def test_state_without_watch_file_still_works(self):  # 기존 시험과 같은 결과 + watch.stale
def test_broken_status_json_is_stale(self):    # 읽기 실패 → stale, 예외 없음
```

- [ ] **2~4단계: 실패 확인 → 구현 → 통과 확인** — `python dashboard/test_dashboard.py`
- [ ] **5단계: 화면 확인** — 시험용 `status.json`을 임시 프로젝트에 두고 서버를 띄워 브라우저로 본다: 진행 중 1건, 지연 1건, 예상 없음 1건, 감시 꺼짐. 좁은 화면(375px)도 본다.
- [ ] **6단계: `dashboard/README.md`** — 진행 표시와 `감시 꺼짐`의 뜻, `watch.py run`을 같이 띄우는 방법(자동 실행 등록 예에 한 줄).
- [ ] **7단계: 커밋** — `대시보드: 현재 단계·진행률·남은 시간·지연 표시`

---

### Task 9: 운영 문서와 실제 실행 확인

**파일:**
- 수정: `shared/bus/bus.md`, `docs/HANDOFF.md`, `CLAUDE.md`(구조 절에 감시 한 줄)

- [ ] **1단계: 문서** — `bus.md` "감시" 절에 실행 방법(`python scripts/watch.py run --projects-root <주 체크아웃>/projects`, 실행기는 `--agents …,watch`), 웹훅 설정 파일 위치, 교훈·제안 파일 위치, Freerouting 보고는 `pcb-core`에서 `bus_core.report(program="freerouting", note=…)`를 부르면 된다는 안내.
- [ ] **2단계: 웹훅 설정** — 사용자에게 디스코드 웹훅 주소를 `shared/bus/watch.local.json`에 넣어 달라고 요청한다(에이전트가 만들지 않는다). 넣은 뒤 `python scripts/watch.py run --once`로 시험 알림 1건.
- [ ] **3단계: 실제 실행 1회 (사용자 비용 승인 뒤)** — 작은 새 요청 하나(예: `sch-smoke` 프로젝트의 `sch.sheet`)를 올리고 실행기와 `watch.py run`을 같이 띄운다. 확인할 것:
  - 에이전트의 `bus.py stage`가 거부되지 않고 `progress.jsonl`에 `req_id`가 찍힌다 — 환경 변수가 에이전트의 Bash까지 전달되는지.
  - 대시보드에 단계가 바뀌어 보인다.
  - `watch.yaml`의 `silent_secs`를 임시로 낮춰 지연 → `watch.diagnose` → 카드 → `멈추고 피드백으로 재개` → 대상이 같은 세션으로 재개되는지(강제 종료한 세션의 `--resume`).
  - 끝난 뒤 `silent_secs`를 되돌린다.
  - 환경 변수가 전달되지 않으면: 지시문(`_message`)에 `BUS_REQ_ID` 값을 적어 주고 `bus.py stage --req <id> --project-dir <경로>` 인자를 받게 고친 뒤 다시 확인한다.
- [ ] **4단계: 결과 기록** — `docs/evaluations/2026-12-21_watch-run.md`에 확인 결과와 비용, `docs/HANDOFF.md` 갱신.
- [ ] **5단계: 커밋** — `watch: 운영 문서, 실제 실행 확인 기록`
