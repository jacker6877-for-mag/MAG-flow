# 부품 검증 에이전트 (parts) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 게시판 주제 `parts.verify`·`parts.select`를 처리하는 부품 검증 에이전트와, 그 결과(`parts_verified_<req_id>.yaml`)를 게시판이 받을 때 검사하는 장치, `parts.select`의 Codex 동시 탐색을 만든다.

**Architecture:** 에이전트 동작은 `.claude/agents/parts.md` 프롬프트. 신뢰는 코드가 지킨다 — `check_parts_verified.py`가 출처·승인 규칙을 검사하고 `bus_flow._check_result`가 결과를 받을 때 호출한다. Codex는 게시판의 기존 하위 요청·재개 구조를 재사용해 owner `codex`의 동반 하위 요청으로 띄우고, `scripts/codex_agent.py` 래퍼가 `codex exec`를 실행한다.

**Tech Stack:** Python 3.13 표준 라이브러리 + PyYAML(이미 사용 중), unittest(`test_bus.py`), assert 스크립트(`test_check_*.py` 관례), Claude Code CLI, Codex CLI.

**Spec:** `docs/superpowers/specs/2026-12-01-parts-verifier-design.md` (14·15·16장 포함). 규칙: `rules/soft-rules.md` PART-S04~S08, `rules/parts-criteria.md` (PART-C)

## Global Constraints

- 새 의존성 금지 (PyYAML 외).
- 문서·주석·오류 문구는 한국어.
- 수치·부품번호에는 출처(URL·위치·조회일). 추측으로 채우지 않는다 — 검사기가 강제.
- 외부 주문·결제 절대 금지. 에이전트 프롬프트에도 명시.
- 파일 삭제 금지 (`_trash/`로 이동).
- 확정본 경로: `02-PCB/05-Datasheet/parts_verified_<req_id>.yaml` [사용자 결정]. 작업 자료: `02-PCB/_temp/<req_id>/` (재개마다 task_id가 바뀌므로 요청 단위 폴더) [내 판단 — 설계 6.4의 `<task_id>`를 이것으로 정정 완료(설계 16장)].
- `shared/bus/agents.yaml`의 parts 값(도구 `Read, Write, Grep, Glob, WebFetch, WebSearch`, MCP 없음)은 바꾸지 않는다.
- 실제 `claude -p`·`codex exec` 실행은 비용이 들므로 Task 9에서 사용자 승인 뒤에만.
- 시험 실행: worktree 루트에서 `python scripts/test_bus.py`, `python scripts/test_check_parts_verified.py`.

## Review Focus

1. Codex 하위 요청이 parts 1차 실행보다 **먼저** 끝남 → parts가 waiting이 된 다음 tick에 바로 재개돼야 한다. (Task 4 `test_companion_done_first`)
2. parts 1차 실행이 실패해 재시도 → Codex 하위 요청이 **두 번 생기면 안 된다**. (Task 4 `test_companion_once_on_retry`)
3. parts가 1차 실행에서 waiting이 아닌 `blocked`로 끝남 → Codex 하위 요청이 남아도 부모는 그 상태로 정상 종료. (Task 4 `test_companion_parent_blocked`)
4. `parts_verified` 산출물 경로가 없는 파일·깨진 YAML·프로젝트 밖 → 예외로 루프가 죽지 않고 결과 형식 오류(재시도)로 처리. (Task 3 `test_parts_verified_bad_file`)
5. Codex 하위 요청 실패 → 부모가 재개되고 지시문에 `failed`가 보여 Claude 후보만으로 진행. (Task 4 `test_companion_failed_resumes`)

---

### Task 1: 결과 형식 계약 + 검사기

**Files:**
- Create: `shared/contracts/parts.md`
- Create: `scripts/check_parts_verified.py`
- Create: `scripts/test_fixtures_parts.py` (기준 데이터 `BASE`, `approved()`)
- Test: `scripts/test_check_parts_verified.py`

**Interfaces:**
- Produces: `check_parts_verified.check(data: dict) -> list[str]` (오류 문구 목록, 비면 통과). `check_parts_verified.PATH_PREFIX = "02-PCB/05-Datasheet/"`. CLI `python scripts/check_parts_verified.py <file>` → 오류 출력, 있으면 exit 1.
- Produces: `check_parts_verified.rule_ids() -> set[str]`.
- Produces: `test_fixtures_parts.BASE: dict` (핵심 IC 1개 pass·pending — `package`·`footprint`·`hand_solder`·`price`·`distributors.eleparts`·`criteria=[{id: PART-C10, result: pass, ...}]` 포함, 수동 소자 1개 pass·agent, fail 부품 1개 none — 순서대로 `parts[0..2]`; `conditions.vin_min_V = {value, from: spec, path}`), `test_fixtures_parts.approved() -> dict` (BASE 복사본에서 `parts[0].approval = {by: user, decision: approved, date: "2026-12-01"}`). Task 3·4가 import.

- [ ] **Step 1: 계약 문서 `shared/contracts/parts.md` 작성**

설계 7장 형식 + 8장 규칙 + **16장 추가 필드**(`conditions` 값별 출처, `package`, `footprint`, `hand_solder`, `price`, `distributors.eleparts`, `criteria[]`, `read_from_graph`)를 사람용으로. 선택 필드(설계 14·15장):
`found_by: [claude|codex, ...]`, `previously_approved: {file, project, date}`, 최상위 `ranking: [{mpn, rank, reason}]`, 최상위 `cross_check: {codex: done|failed|skip, note}`.
`approval`: `{by: agent|user|pending|none, decision: approved|rejected (by=user일 때 필수), date (by=user일 때 필수)}`.

- [ ] **Step 2: 기준 데이터와 실패하는 시험 작성**

`test_fixtures_parts.py`에 `BASE`·`approved()`. `test_check_parts_verified.py`는 assert 스크립트(`test_check_spec_contract.py` 관례): `assert check(BASE) == []`, `assert check(approved()) == []`, 그리고 규칙마다 한 곳을 깨뜨려 오류가 나오는지:

```python
def bad(mut):
    d = copy.deepcopy(BASE); mut(d); errs = check(d); assert errs, mut; return errs

bad(lambda d: d["parts"][0].update(verdict="ok"))                                   # 1 enum
bad(lambda d: d["parts"][0].update(tier=None))                                      # 1 tier null인데 tier_reason 없음
bad(lambda d: d["parts"][0]["ratings"][0]["source"].pop("loc"))                     # 2 loc
bad(lambda d: d["parts"][0]["lcsc"]["source"].pop("date"))                          # 2 date
bad(lambda d: d["parts"][0]["specs"].append({"name": "X", "value": None}))          # 2 null인데 unresolved 없음
bad(lambda d: d["parts"][0]["stock"].pop("recheck"))                                # 3
bad(lambda d: d["parts"][0].update(verdict="conditional", conditions_note=None))   # 4
bad(lambda d: d["parts"][2].update(fail_reason=None))                               # 4
bad(lambda d: d["parts"][0].update(ratings=[]))                                     # 5 ic인데 abs_max 없음
bad(lambda d: d["parts"][0]["ratings"][0].update(vs_condition="violation"))         # 6 violation인데 pass
bad(lambda d: d["parts"][2].update(approval={"by": "pending"}))                     # 7 fail은 none
bad(lambda d: d["parts"][0].update(approval={"by": "agent"}))                       # 8 핵심은 agent 불가
bad(lambda d: d["parts"][0].update(approval={"by": "user", "decision": "approved"}))  # 8 date 없음
bad(lambda d: d["parts"][0].update(alternatives=[]))                                # 8 대체·사유 없음
bad(lambda d: d["parts"][1].update(approval={"by": "pending"}))                     # 8-1
bad(lambda d: d["parts"][0]["lifecycle"].update(value="nrnd"))                      # 9
bad(lambda d: d["parts"][0].update(found_by=["gpt"]))                               # 선택 필드 형식
bad(lambda d: d.update(ranking=[{"mpn": "없는부품", "rank": 1, "reason": "x"}]))     # ranking mpn은 parts 안
bad(lambda d: d["parts"].__setitem__(0, "문자열"))                                   # 타입 오류도 예외 없이 오류 문구
# 16장 추가 규칙
bad(lambda d: d["parts"][0]["criteria"].append({"id": "PART-C99", "result": "pass"}))  # 없는 기준 ID
bad(lambda d: d["parts"][0]["criteria"][0].update(result="fail"))                    # fail 기준인데 pass
bad(lambda d: d["parts"][0]["criteria"][0].update(result="warn"))                    # warn 기준인데 pass
bad(lambda d: d["conditions"]["vin_min_V"].update({"from": "assumed"}))              # 가정 조건인데 pass 부품 있음
bad(lambda d: d["conditions"]["vin_min_V"].pop("from"))                               # 조건 출처 없음
bad(lambda d: d["parts"][0]["specs"][0].update(read_from_graph=True))                 # 그래프 값인데 pass
bad(lambda d: d["parts"][0].pop("footprint"))                                         # 핵심 부품 footprint 필수
bad(lambda d: d["parts"][0].update(hand_solder="so-so"))                              # enum
bad(lambda d: d["parts"][0]["price"]["prod"].pop("source"))                          # 가격 출처
bad(lambda d: d["parts"][0]["distributors"].pop("eleparts"))                         # 핵심 부품 엘레파츠 필수
```

기준 ID 목록은 `check_parts_verified.rule_ids() -> set[str]`가 `rules/parts-criteria.md`·`rules/soft-rules.md`에서 정규식 `PART-[CS][0-9]+`로 뽑는다 (`assert "PART-C10" in rule_ids() and "PART-S07" in rule_ids()`).

통과 사례: `alternatives=[]` + `alternatives_reason`, `tier=None` + `tier_reason`, `approval={"by":"user","decision":"rejected","date":"2026-12-01"}` 각각 `check(...) == []`.
CLI: 깨진 데이터를 임시 파일에 써서 `subprocess.run([sys.executable, CHECKER, tmp]).returncode == 1`. 마지막 줄 `print("OK")`.

- [ ] **Step 3: 시험이 실패하는지 확인**

Run: `python scripts/test_check_parts_verified.py`
Expected: `ModuleNotFoundError: No module named 'check_parts_verified'`

- [ ] **Step 4: `check(data) -> list[str]` 구현 (`scripts/check_parts_verified.py`)**

규칙은 설계 8장 1~9, 8-1 그대로. 오류 문구 형식 `parts[<i>] <mpn>: <무엇이 왜>`. 키 누락·타입 오류도 예외 없이 오류 문구로 (외부 입력).

- [ ] **Step 5: 시험 통과 확인**

Run: `python scripts/test_check_parts_verified.py`
Expected: `OK`

- [ ] **Step 6: Commit**

```bash
git add shared/contracts/parts.md scripts/check_parts_verified.py scripts/test_fixtures_parts.py scripts/test_check_parts_verified.py
git commit -m "parts 결과 형식 계약과 검사기"
```

---

### Task 2: 등록부 — 주제·담당 추가

**Files:**
- Modify: `shared/bus/topics.yaml`
- Modify: `schemas/agent-result.schema.json` (`agent` enum에 `"codex"`)
- Modify: `scripts/test_bus.py` (`AGENTS`에 `"codex"`, `RegistryTest.test_parts_topics`)

**Interfaces:**
- Produces: `reg["topics"]["parts.select"] == {"owner": "parts", "needs": ["spec"], "returns": "parts_verified_yaml", "cross_check": "codex"}`; `reg["topics"]["codex.parts_select"] == {"owner": "codex", "needs": ["spec"], "returns": "codex_candidates_yaml"}`. `parts.verify`는 그대로(`returns: parts_verified_yaml`).

- [ ] **Step 1: 실패하는 시험** — `test_parts_topics`: 위 두 dict assertEqual. `AGENTS`에 `"codex"` 추가.
- [ ] **Step 2:** `python scripts/test_bus.py RegistryTest` → FAIL (KeyError `codex.parts_select`).
- [ ] **Step 3:** `topics.yaml`·스키마 enum 수정. `load_registry`는 주제 dict를 그대로 복사하므로 코드 변경 없음.
- [ ] **Step 4:** `python scripts/test_bus.py RegistryTest` → OK.
- [ ] **Step 5: Commit** — `git commit -m "등록부: parts.select returns·cross_check, codex.parts_select 주제"`

---

### Task 3: 게시판 결과 검사 — returns 강제 + parts_verified 검사

**Files:**
- Modify: `scripts/bus_flow.py` (`_check_result`, 231행 부근)
- Test: `scripts/test_bus.py` (`TickTest.setUp`, 새 클래스 `PartsResultTest(TickTest)`)

**Interfaces:**
- Consumes: `check_parts_verified.check`, `PATH_PREFIX`, `test_fixtures_parts.BASE`·`approved()` (Task 1); 주제 `returns` (Task 2).
- Produces: `_check_result`의 새 오류 문구 (모두 기존 형식 오류처럼 `_fail` → 재시도):
  - `결과 JSON 오류: returns 산출물 없음 (<returns>)` — `status == "done"`, 주제에 `returns`, `artifacts[]`에 `type == returns` 없음.
  - `parts_verified 오류: <첫 오류>` (+ ` 외 N건`) — `type == "parts_verified_yaml"` 산출물이 검사 실패 / 경로가 `PATH_PREFIX`로 시작 안 함 / 파일 없음·YAML 오류·프로젝트 밖(`_inside`가 None).
  - `parts_verified 오류: 승인 대기 부품이 있는데 done` — `approval.by == "pending"` 부품이 있고 `status == "done"`.

- [ ] **Step 1: 기존 시험 보호** — `TickTest.setUp`에서 `self.reg = copy.deepcopy(bus_core.load_registry())` 후 모든 주제의 `returns`·`cross_check`를 지운다 (기존 시험은 산출물 없이 `done`을 낸다는 이유를 한 줄 주석으로).
- [ ] **Step 2: 실패하는 시험 작성** (`PartsResultTest`: setUp에서 원본 등록부를 다시 받고 `cross_check`만 지움. 헬퍼 `put(rel, data)`가 프로젝트 안에 YAML을 씀)
  - `test_returns_missing_retries`: `parts.verify` 1회차 `{"status":"done"}`, 2회차 올바른 산출물 → 최종 `done`, `runs == 2`, 이력 detail에 `returns 산출물 없음`.
  - `test_parts_verified_ok`: `02-PCB/05-Datasheet/parts_verified_X.yaml`에 `approved()`, 결과 `artifacts=[{"type":"parts_verified_yaml","path":...}]` → `done`.
  - `test_parts_verified_bad_file`: 없는 파일 / `":::"` 깨진 YAML / `../밖.yaml` 각각 → 예외 없이 재시도, detail이 `parts_verified 오류`로 시작.
  - `test_pending_needs_approval_ok`: `BASE`(pending) + `status: needs_approval` + approvals → `needs_approval`. 같은 파일 + `done` → detail에 `승인 대기 부품이 있는데 done`.
  - `test_wrong_dir`: `approved()`를 `02-PCB/_temp/x.yaml`에 두고 산출물로 내면 거부.
- [ ] **Step 3:** `python scripts/test_bus.py PartsResultTest` → FAIL.
- [ ] **Step 4: 구현** — 쓰기 담당 검사 뒤에 두 검사 추가. 파일 읽기는 `bus_core._retry`, 경로는 `_inside`.
- [ ] **Step 5:** `python scripts/test_bus.py` 전체 → OK (기존 시험 포함).
- [ ] **Step 6: Commit** — `git commit -m "게시판: returns 산출물 강제, parts_verified 결과 검사"`

---

### Task 4: 게시판 — Codex 동반 하위 요청

**Files:**
- Modify: `scripts/bus_flow.py` (`owner_available` 24행, `claude_launcher` 158행, `_check_result`, `_finish` waiting 분기 308행 부근, `_message` 첫 실행 분기, `_launch_one`)
- Test: `scripts/test_bus.py` (새 클래스 `CompanionTest(TickTest)`)

**Interfaces:**
- Consumes: Task 2 주제, Task 1 `approved()`.
- Produces:
  - `bus_flow.codex_exe() -> str | None` — `shutil.which("codex")`, 없으면 `%LOCALAPPDATA%/OpenAI/Codex/bin/*/codex.exe` 중 수정 시각 최신. 시험은 모듈 속성을 바꿔 끼운다.
  - `owner_available(reg, "codex", ...)` → `codex_exe() is not None` (`.claude/agents/codex.md`·`--agents` 목록과 무관).
  - 요청 필드 `companion: str | None` (Codex 하위 req_id), `companion_skip: str | None` (건너뛴 사유).
  - `claude_launcher`: 주제 담당이 `codex`면 `[sys.executable, <scripts>/codex_agent.py, <project>, <req_id>, <task_id>]`를 `cwd=REPO`로 Popen (Task 5).

- [ ] **Step 1: 실패하는 시험 작성** (`CompanionTest`: 원본 등록부, `self.flow.codex_exe = lambda: "codex"`, tearDown에서 복원. 가짜 실행기는 `codex.parts_select`도 `fake_script`로 처리. parts의 done 결과는 `approved()` 산출물, codex의 done 결과는 `codex_candidates_yaml` 산출물)
  - `test_companion_created_with_parent`: `parts.select` 올리고 tick 2번 → 자식 1개, 주제 `codex.parts_select`, 부모 `companion` == 자식 id, 자식 `parent` == 부모 id, 두 요청이 같은 시점에 `running`인 tick이 있음.
  - `test_waiting_without_requests_resumes`: 부모 1회차 `{"status":"waiting"}`(requests 없음), 2회차 done; 자식 done → 부모 `done`, `resumes == 1`, 재개 지시문에 `codex.parts_select done`.
  - `test_companion_done_first`: 자식 즉시, 부모 1회차 `$sleep: 2` → 부모 `done`.
  - `test_companion_once_on_retry`: 부모 1회차 `$exit: 1`, 2회차 waiting, 3회차 done → 자식 정확히 1개.
  - `test_companion_failed_resumes`: 자식 매 회차 `$exit: 1` → 자식 `failed`, 부모 재개, 지시문에 `codex.parts_select failed`, 부모 최종 `done`.
  - `test_companion_parent_blocked`: 부모 1회차 `{"status":"blocked","missing":[{"kind":"goal","why":"전압 조건 없음"}]}` → 부모 `blocked`, 예외·멈춤 없음.
  - `test_no_codex_skip`: `codex_exe = lambda: None` → 자식 없음, `companion_skip == "codex 실행 파일 없음"`, 첫 지시문에 `Codex 동시 탐색 없음`, 부모 1회차 done 정상.
  - `test_first_message_companion_line`: 첫 지시문에 `Codex 동시 탐색: <자식 id>`와 `02-PCB/_temp/<부모 id>/claude_candidates.yaml`.
  - `test_waiting_without_requests_rejected_elsewhere`: `parts.verify`(cross_check 없음)가 requests 없이 waiting → 기존대로 `waiting인데 requests 없음`으로 재시도.
- [ ] **Step 2:** `python scripts/test_bus.py CompanionTest` → FAIL.
- [ ] **Step 3: 구현**
  - `_launch_one`: claim 뒤 `"launch"` 기록과 같은 자리에서 **`"companion" not in req`일 때만** — 주제 `cross_check == "codex"`면 `codex_exe()`가 있을 때 `_post(project, reg, "codex.parts_select", <owner>, req["inputs"], req["goal"], parent=req, ...)`로 자식을 만들어 `req["companion"]`에. 없거나 `_post`가 거절하면 `req["companion"] = None`, `req["companion_skip"] = "codex 실행 파일 없음"` 또는 거절 사유.
  - `_check_result`: `st == "waiting" and not rq`는 `req.get("companion")`이 있으면 허용.
  - `_finish` waiting 분기: `req["waiting_on"]`을 `[]` 대신 `[req["companion"]]`(있을 때)로 시작.
  - `_message` 첫 실행: 자식이 있으면 `Codex 동시 탐색: <id> 진행 중. 자기 후보를 <pre>/02-PCB/_temp/<rid>/claude_candidates.yaml 에 쓰고 requests 없이 status: waiting 으로 끝낸다.`, skip이면 `Codex 동시 탐색 없음: <사유>. Claude 후보만으로 진행하고 checks에 codex-cross-check skip을 남긴다.`
  - `owner_available`, `codex_exe`, `claude_launcher` 분기 (Interfaces대로).
- [ ] **Step 4:** `python scripts/test_bus.py` 전체 → OK.
- [ ] **Step 5: Commit** — `git commit -m "게시판: parts.select Codex 동반 하위 요청"`

---

### Task 5: Codex 실행 래퍼

**Files:**
- Create: `scripts/codex_agent.py`
- Test: `scripts/test_bus.py` (새 클래스 `CodexAgentTest`)

**Interfaces:**
- Consumes: 요청 파일(`bus_core.load`), Task 4 실행 인자.
- Produces:
  - `build_prompt(req: dict, pre: str) -> str` — 목표, spec 경로, "독립 탐색, 후보 2~4개, 후보마다 mpn·manufacturer·reason·specs[{name, value, unit, source{url, loc, date}}], 못 찾은 값은 value: null + unresolved: true, 추측 금지, 주문 금지", 출력은 ```yaml 블록 하나(`candidates:` 목록).
  - `parse_output(text: str) -> dict | None` — 마지막 ```yaml 블록을 `yaml.safe_load`, `candidates` 목록이 없거나 YAML 오류면 None.
  - `CODEX_CMD(prompt: str, last_msg: Path) -> list[str]` — `codex exec` 명령 목록.
  - `main(project: Path, req_id: str, task_id: str) -> int` — `CODEX_CMD` 실행(`cwd=REPO`) → 파싱 성공 시 `02-PCB/_temp/<부모 req_id>/codex_candidates.yaml` + 결과 JSON(`agent: codex`, `status: done`, `artifacts: [{type: codex_candidates_yaml, path, summary}]`), 실패 시 결과 JSON `status: failed` + 사유. stdout `{"total_cost_usd": null}`.
- [ ] **Step 1: 실패하는 시험** — `test_parse_output`: 설명문 + ```yaml 블록 → dict, 블록 없음 → None, `candidates` 없음 → None. `test_build_prompt`: 목표·spec 경로·`추측 금지`·`주문 금지` 포함. `test_main_fake_codex`: `CODEX_CMD`를 가짜 Python 스크립트(정해진 yaml을 `last_msg`에 씀)로 바꿔 `main` → 후보 파일·`done` 결과; 가짜가 exit 1 → `failed` 결과.
- [ ] **Step 2:** `python scripts/test_bus.py CodexAgentTest` → FAIL.
- [ ] **Step 3: 플래그 확인 후 구현.** `codex exec --help`로 읽기 전용 샌드박스·웹 검색·마지막 메시지 파일 옵션을 확인해 `CODEX_CMD`에 쓴다. `codex`는 PATH에 없고 Codex 데스크톱 앱 안에 있다 (2026-12-01 확인: `%LOCALAPPDATA%/OpenAI/Codex/bin/<해시>/codex.exe`, codex-cli 0.171). 확인된 플래그: `exec -s read-only --ephemeral -o <파일> -`(프롬프트는 stdin, 2026-12-01 실제 실행 성공). 웹 검색을 켜는 설정은 `codex exec --help`·`-c` 설정에서 확인해 쓰고, 확인 못 하면 사용자에게 보고.
- [ ] **Step 4:** `python scripts/test_bus.py CodexAgentTest` → OK, 전체 → OK.
- [ ] **Step 5: Commit** — `git commit -m "Codex 실행 래퍼"`

---

### Task 6: 승인 부품 데이터시트 내려받기

**Files:**
- Create: `scripts/bus_datasheet.py`
- Modify: `scripts/bus_flow.py` (`_finish`: `done`이고 `parts_verified_yaml` 산출물이 있으면 호출)
- Test: `scripts/test_bus.py` (새 클래스 `DatasheetTest`)

**Interfaces:**
- Produces: `bus_datasheet.fetch_approved(project: Path, rel: str, get=None) -> dict` — 판정 파일에서 `verdict != fail`이고 (`approval.by == agent` 또는 `approval.decision == approved`)인 부품의 `datasheet.url`을 받아 `02-PCB/05-Datasheet/<제조사>_<MPN>.pdf`에 저장(파일 이름에 못 쓰는 문자와 공백은 `_`), `05-Datasheet/datasheets.json`을 갱신해 그 항목들을 반환. 항목 `{file, sha256, url, date, error}`. 같은 url로 이미 받은 파일이 있으면 다시 받지 않음. 내용이 `%PDF`로 시작하지 않으면 저장하지 않고 `error: "PDF 아님"`.
- `get(url) -> bytes`는 시험에서 바꿔 끼운다. 기본은 `urllib.request`, 시간 제한 30초, User-Agent는 일반 이름(개인 정보 없음).
- [ ] **Step 1: 실패하는 시험** — `test_saves_approved_only`(승인 1·pending 1·fail 1 → 파일 1개), `test_not_pdf`(HTML 반환 → 파일 없음, error), `test_network_error`(예외 → error 기록, 전파 없음), `test_skip_existing`(두 번째 호출 때 `get` 미호출), `test_finish_calls_fetch`(가짜 에이전트 `done` + 판정 파일 → `datasheets.json` 생김; fetch가 예외를 내도 요청은 `done`).
- [ ] **Step 2:** FAIL 확인. **Step 3:** 구현. **Step 4:** `python scripts/test_bus.py` 전체 OK.
- [ ] **Step 5: Commit** — `git commit -m "승인 부품 데이터시트 내려받기"`

---

### Task 7: KiCad 풋프린트 이름 목록

**Files:**
- Create: `scripts/kicad_footprints.py`
- Create(생성물): `shared/kicad/footprints.txt`
- Test: `scripts/test_bus.py` (`KicadFootprintsTest`)

**Interfaces:**
- Produces: `kicad_footprints.list_footprints(root: Path) -> list[str]` — `<root>/*.pretty/*.kicad_mod` → `"<lib>:<name>"` 정렬 목록. CLI `python scripts/kicad_footprints.py [root]` (기본 `C:/Program Files/KiCad/10.0/share/kicad/footprints`) → `shared/kicad/footprints.txt` (첫 줄 `# KiCad <root> <날짜> <개수>`).
- [ ] **Step 1: 실패하는 시험** — 임시 폴더 `A.pretty/x.kicad_mod`, `B.pretty/y.kicad_mod`, `C.txt` → `["A:x", "B:y"]`.
- [ ] **Step 2:** FAIL. **Step 3:** 구현. **Step 4:** 실제 실행 → 항목 수가 15,428개(2026-12-01 확인한 `.kicad_mod` 수)인지 확인.
- [ ] **Step 5: Commit** — `git commit -m "KiCad 풋프린트 이름 목록"`

---

### Task 8: 에이전트 정의 + 문서

**Files:**
- Create: `.claude/agents/parts.md`
- Modify: `shared/bus/bus.md` (Codex 동반 요청, returns 강제, parts_verified 검사 한 문단씩)
- Modify: `docs/HANDOFF.md` (4장 현재 단계, 5장 1번, `parts-verifier.md` → `parts.md`)

- [ ] **Step 1: `.claude/agents/parts.md` 작성** — frontmatter `name: parts`, `description`(부품 후보 판정·탐색, 게시판 주제 parts.verify·parts.select), `tools: Read, Write, Grep, Glob, WebFetch, WebSearch`. 본문은 짧게, 설계를 요약해 담는다:
  - 버스 공통 계약 (설계 9장).
  - 주제별 입력·blocked 조건 (6.1).
  - 절차 (6.2) + 이전 승인 부품 조회 `projects/*/02-PCB/05-Datasheet/parts_verified_*.yaml` — 승인(`decision: approved` 또는 `by: agent`)만, 거절 제외, 판매 상태·재고·분류는 오늘 다시 조회 (15장).
  - Codex 동반: 1차 실행은 자기 후보를 `claude_candidates.yaml`에 쓰고 requests 없이 waiting, 재개 시 `codex_candidates.yaml`과 비교 — Codex 값은 데이터시트를 직접 열어 확인, 값 충돌은 원본 재확인 후 못 정하면 `unresolved`, `found_by`·`ranking`·`cross_check` 기록 (14장).
  - 핵심 부품 판단 (6.3). 승인 질문: 질문 하나, 복수 선택, 선택지 순서 = ranking, "(이전 승인: <프로젝트> <날짜>)", Codex 비교 없으면 문구에 표시.
  - 판정 기준: `rules/parts-criteria.md`(조건 기록 C00, 최악 조건 C01, 그래프 값 C02)와 `rules/soft-rules.md` PART-S01~S08. 풋프린트는 `shared/kicad/footprints.txt`에서 Grep. 가격은 시제품·양산 두 구간, 핵심 부품은 엘레파츠도 (설계 16장).
  - 출력: `shared/contracts/parts.md` 형식, 확정본 경로, 결과 JSON `artifacts[]`에 `type: parts_verified_yaml`·`summary`·`index`, `checks[]`에 `codex-cross-check`.
  - 금지: 주문·결제, 추측 값, 핵심 부품 `approval.by: agent`, 거절 부품 자동 대체.
- [ ] **Step 2: 형식 확인** — `python -c "import yaml;t=open('.claude/agents/parts.md',encoding='utf-8').read();print(yaml.safe_load(t.split('---')[1])['name'])"` → `parts`. `python scripts/test_bus.py` → OK.
- [ ] **Step 3: 문서 3개 갱신.**
- [ ] **Step 4: Commit** — `git commit -m "parts 에이전트 정의와 문서 갱신"`

---

### Task 9: 실제 실행 1회 (비용 발생 — 사용자 승인 후)

**Files:** 결과 기록 `docs/evaluations/<실행일>_parts-agent-run.md`

- [ ] **Step 1: 사용자 승인** — 예상 비용(claude -p 2~3회 + codex 1회, 상한 제안 3 USD)을 AskUserQuestion으로 확인.
- [ ] **Step 2:** `projects/interview-test`에서 `parts.select` 1건(목표 "I2S 앰프, 3.7V Li-Po, 정지 전류 최소")을 `python scripts/bus.py post`로 올리고 `run --once`.
- [ ] **Step 3: 확인** — ① Codex 하위 요청 동시 실행 ② 재개 후 비교·`found_by` 기록 ③ 검사기 통과 ④ 승인 카드가 질문 하나·복수 선택 ⑤ `answer` 뒤 `done`, 확정본 경로 ⑥ 도구 부족 여부 (HANDOFF 5장 0번) ⑦ 비용.
- [ ] **Step 4:** 결과 문서 작성. 문제는 원인·해결 방법과 함께 사용자에게 보고.
- [ ] **Step 5: Commit** — `git commit -m "parts 에이전트 실측 기록"`

---

## 추가 작업 (설계 17장, 2026-12-01 실측 뒤 사용자 승인)

Global Constraints는 위와 같다. 추가: 단가 계산은 LLM이 아니라 스크립트, 시험은 네트워크·실제 claude/codex 금지.

### Task 10: 결과 형식 v2 — 분류·주문 품번·구매 정보·환율 (계약 + 검사기 + fixture)
**Files:** `shared/contracts/parts.md`, `scripts/check_parts_verified.py`, `scripts/test_fixtures_parts.py`, `scripts/test_check_parts_verified.py`, `scripts/test_bus.py`(fixture 영향만)
- 새 필드(설계 17장): 부품 `part_class`(고정 분류표 enum, `PART_CLASSES` 상수), `order_mpn`(승인 대상 = verdict pass/conditional이면 필수, 비지 않은 문자열), `datasheet.copy_url`(선택, http(s)), `purchase {eleparts, lcsc, digikey, mouser}` (pass/conditional이면 4곳 키 모두 필수; 각 값은 `{url(http/https), price_breaks [{qty>0 int, unit_price>0 number}], currency(KRW|USD), moq(int≥1, 선택), stock, date, recheck: true}` 또는 `{unresolved: true, note}`; lcsc 데이터면 `code: C<숫자>`), 최상위 `fx {usd_krw>0, source, date}`(purchase에 USD 가격이 하나라도 있으면 필수), 최상위 `jlc_extended_fee_usd`는 부품별 `jlc_extended_fee_usd`(숫자 또는 unresolved)로.
- 규칙: 엘레파츠가 unresolved이거나 price_breaks 비어 있으면 LCSC `url` 필수; LCSC도 unresolved면 digikey·mouser 중 하나 이상 `url` 필수. purchase에 unresolved가 있으면 verdict `pass` 불가.
- 기존 `price`·`distributors.eleparts` 필수 규칙(핵심 부품)은 `purchase`로 대체한다(계약 문서에 v2 변경 표시). 실측 3차 빈틈(가격·유통 unresolved 거부)은 이 형식으로 해소.
- 시험: 위 규칙마다 bad() 1건 이상 + 통과 사례(엘레파츠 가격 있음 / 엘레파츠 없음 + LCSC 링크 / 둘 다 없음 + DigiKey 링크).

### Task 11: 단가 계산 스크립트
**Files:** Create `scripts/parts_cost.py`, Modify `scripts/bus_flow.py`(`_finish`가 반환하는 후처리 목록에 추가, 잠금 밖), Test `scripts/test_bus.py` `PartsCostTest`
- `compute(data: dict, proto_qty: int, prod_qty: int) -> dict` — 승인 부품마다, 가격 구간이 있는 구매처마다 `{proto: {qty N, buy_qty B, break_price p(B), effective_unit, effective_unit_krw}, prod: {...}}`. `B = max(N, moq or 1)`, `p(B)` = `qty ≤ B`인 가장 큰 구간(없으면 최소 구간), `effective_unit = p(B)×B/N + (jlc_extended_fee_usd if 구매처 lcsc else 0)/N`, USD면 `×fx.usd_krw`, KRW면 그대로. 소수 넷째 자리 반올림. 값이 없으면 그 칸은 `null` + `note`.
- `write(project, rel_yaml) -> str` — spec `overview.quantity`에서 정수 추출(없으면 5), 양산 수량은 spec `production.quantity_mass`(없으면 1000) [내 판단: 키 이름은 spec을 읽어 확인하고 없으면 기본값], `02-PCB/05-Datasheet/parts_cost_<req_id>.yaml` 저장. 맨 위에 계산식·환율·수량 기록.
- 시험: 구간 선택(경계값), MOQ > N, Extended 부품비 배분, KRW 그대로, USD 환산, 가격 없음 → null, 게시판 done 후 파일 생성(가짜 에이전트).

### Task 12: 데이터시트 파일명·사본 대체·상태 표시
**Files:** `scripts/bus_datasheet.py`, `scripts/bus.py`(status), `scripts/test_bus.py` `DatasheetTest`
- 파일명 `<part_class>_<manufacturer 공백 제거>_<order_mpn>.pdf`, 금지 문자·제어 문자 → `-` (`+`는 유지). `part_class`·`order_mpn`이 없으면 `Other`·`mpn`으로 대신하고 `datasheets.json`에 `note`.
- 공식 `url` 실패(예외·PDF 아님) → `copy_url`로 재시도, 성공 시 파일명 끝 `_copy`, 항목에 `copy: true`. 둘 다 실패 → `error`.
- `datasheets.json` 키는 `order_mpn`(없으면 mpn).
- `bus.py status`에 "데이터시트 없음: <order_mpn> …" 줄 (해당 프로젝트 `datasheets.json`의 error 항목).
- 시험: 파일명(공백·`+`·`/` 포함 제조사·품번), 공식 실패 → 사본 `_copy`, 둘 다 실패 → error, status 출력.

### Task 13: 프롬프트·Codex 프롬프트 갱신
**Files:** `.claude/agents/parts.md`, `scripts/codex_agent.py`(`build_prompt`), 시험 `CodexAgentTest.test_build_prompt`
- parts.md: `part_class`(계약 분류표), `order_mpn`(구매 때 입력하는 주문 품번 그대로, 테이프·릴 접미사 포함), 공식 데이터시트 URL + 가능하면 `copy_url`(LCSC 데이터시트 링크), 승인 부품마다 엘레파츠·LCSC·DigiKey·Mouser 4곳 조회(가격 구간·MOQ·재고·링크, 못 찾으면 unresolved+note), 엘레파츠 가격 없으면 LCSC 링크 필수, `fx`(환율 출처·날짜), `jlc_extended_fee_usd`. 단가는 계산하지 말 것(게시판 스크립트가 계산). 기존 `price`·`distributors` 지시 제거. 순증 15줄 이내.
- Codex 프롬프트: 후보마다 `order_mpn`, `part_class`, 데이터시트 URL, 4곳 구매 링크(아는 것만)를 적게 한다.

### Task 14: `--resume` 실행 비용 집계 확인
**Files:** 조사 결과에 따라 `scripts/bus_flow.py`(`_cost`·기록), `docs/evaluations/2026-12-01_parts-agent-run.md`
- 실측 세션의 Claude 기록(`~/.claude/projects/<worktree 경로>/` 아래 세션 jsonl, 요청 파일의 `session_id`)에서 각 실행의 토큰 사용량을 읽어, 재개 실행의 `total_cost_usd`(R-20261201-0003: 0.81 → 1.69, R-20261201-0005: 1.57 → 2.55)가 누적인지 그 실행분인지 판정한다. 비용이 드는 새 호출 금지.
- 누적이면: 요청 파일에 직전 누적값을 저장해 events의 `cost_usd`에 차이를 기록하도록 고치고 시험 추가. 아니면 평가 문서에 결론만 적는다.
