# 회로 검증 에이전트 분리 (4분할 1번) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `sch-pcb`를 회로도 에이전트 `sch`와 회로 검증 에이전트 `sch-verify`로 나누고, 검증 판정마다 데이터시트 근거가 붙는지를 스크립트로 강제한다.

**Architecture:** 파이프라인 단계는 그대로 두고, `sch`가 그린 뒤 게시판 하위 요청 `sch.verify`를 올려 기다린다. `sch-verify`는 KiCad 파일을 읽기만 하고 `sch_verdict.yaml`을 쓴다. `scripts/sch_verdict.py`가 그 파일의 형식·근거·파일 해시를 검사한다.

**Tech Stack:** Python 3.13 (`unittest`, PyYAML), 게시판 `scripts/bus.py`, `kicad-cli` 10, ngspice 47, Claude Code CLI `claude -p`.

**Spec:** `docs/superpowers/specs/2026-12-15-sch-pcb-4split-design.md` (5·6·8·9·10장). 앞선 설계 `docs/superpowers/specs/2026-12-14-sch-pcb-agent-design.md`.

## Global Constraints

- 브랜치는 `sch-pcb-core`. 다른 브랜치에 커밋·병합하지 않는다. push는 사용자가 요청할 때만.
- 사용자에게 보이는 글·문서·주석은 한국어. 커밋 메시지 끝에 `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>` 한 줄, 그 밖에 모델 이름을 코드·문서에 넣지 않는다.
- 파일을 지우지 않는다. 버릴 것은 `_trash/`로 옮긴다. 기존 파일을 고치기 전에 git으로 되돌릴 수 있는지 확인한다(추적 중인 파일이면 충분).
- 시험은 `unittest`: `python -m unittest scripts.test_<이름>`, 게시판 전체는 `python scripts/test_bus.py`(약 2분, 지금 240개 통과).
- 에이전트 실행 모델은 `opus`(`shared/bus/agents.yaml`의 `model`).
- 검증 판정에 쓰는 수치는 데이터시트 PDF에서 직접 읽은 값이고 `문서 번호 + 쪽 번호`가 붙는다. 데이터시트가 없으면 `pass`가 아니라 `unknown`이다.
- `sch-verify`는 KiCad 파일(`.kicad_sch`, `.kicad_pcb`, `.kicad_pro`, `.kicad_sym`, `sym-lib-table`)을 쓰지 않는다.
- KiCad 프로젝트 위치는 `projects/<p>/02-PCB/04-Project/<프로젝트명>/`, 중간 산출물은 `02-PCB/_temp/<req_id>/`. 사용자 전용 폴더(`02-견적`, `06-JLCPCB 전달자료`, `07-Reference`)에 쓰지 않는다.
- `projects/`는 git 제외이고 주 체크아웃(`C:\Users\Jacker_Desk\Desktop\Project\00. Claude Agents\projects\`)에만 있다. 무인 실행은 이 워크트리에서 `--project-dir`로 그 폴더를 가리킨다.
- 외부 주문·결제·로그인은 하지 않는다.
- Task 7(실사용 시험)은 실행 전에 예상 비용을 알리고 사용자 승인을 받는다.

## Review Focus

1. **근거 없는 통과**: `result: pass`인데 `basis`가 비었거나 쪽 번호가 없는 항목 → `sch_verdict.py check`가 실패로 잡아야 한다 (Task 3 시험).
2. **검증이 회로도를 고침**: 검증 전후 `.kicad_sch` 해시가 다른 판정 파일 → 실패 (Task 3 시험).
3. **`unknown`을 통과로 셈**: `unknown`이 하나라도 있으면 `verdict`가 `pass`일 수 없다 (Task 3 시험).
4. **이름 변경 누락**: `sch-pcb`가 남은 등록부·스키마·시험 때문에 요청이 "받을 에이전트 없음"이 됨 → 변경 뒤 저장소 전체에서 남은 곳을 세고 게시판 시험 전체를 돌린다 (Task 1).
5. **상대 경로 출력 폴더**: `spice_run.py run … -o sim/x/01`처럼 상대 경로를 주면 실패했다(2026-12-15 실행 기록) → 상대 경로로 도는 시험 (Task 2).

---

### Task 1: `sch-pcb` → `sch` 이름 변경

**Files:**
- Rename: `.claude/agents/sch-pcb.md` → `.claude/agents/sch.md` (`git mv`), `shared/bus/mcp/sch-pcb.json` → `shared/bus/mcp/sch.json` (`git mv`)
- Modify: `shared/bus/agents.yaml`, `shared/bus/topics.yaml`, `shared/bus/pipeline.yaml`, `shared/bus/artifacts.yaml`, `shared/bus/bus.md`, `schemas/agent-result.schema.json`, `scripts/test_bus.py`, `shared/contracts/sch.md`, `shared/contracts/spec.contract.yaml`, `shared/contracts/spec.md`, `shared/contracts/interface.md`, `shared/mech/fit.md`, `shared/mech/revise.md`, `.claude/agents/mech.md`, `README.md`, `CLAUDE.md`
- 건드리지 않는다: `docs/superpowers/`, `docs/evaluations/`, `docs/research/`, `docs/briefs/`, `docs/architecture.md`, `docs/HANDOFF.md`의 과거 기록(그때의 이름이 사실이다).

**Interfaces:**
- Produces: 에이전트 이름 `sch`. `agents.yaml`의 `agents.sch`(`mcp_config: "shared/bus/mcp/sch.json"`), `topics.yaml`의 `sch.netlist`·`sch.revise` 담당 `sch`, `pairs: [[mech, sch], [sch, parts], [sch, fw]]`, `groups.kicad: [sch]`, `pipeline.yaml`의 `schematic`·`pcb` 단계 담당 `sch`(pcb 단계는 `pcb` 에이전트를 만들 때 옮긴다), `artifacts.yaml`의 `pinmap.yaml` 담당 `sch`, 스키마 `agent` enum에 `sch`(`sch-pcb`는 뺀다).

- [ ] **Step 1: 지금 상태 기록** — `python scripts/test_bus.py 2>&1 >/dev/null | tail -3` → `Ran 240 tests`, `OK`. 다르면 멈추고 보고.
- [ ] **Step 2: 파일 이름 바꾸기** — 위 두 파일을 `git mv`.
- [ ] **Step 3: 본문 바꾸기** — Modify 목록의 파일에서 에이전트 이름으로 쓰인 `sch-pcb`를 `sch`로. 바꾸지 않는 것: 브랜치 이름 `sch-pcb-core`, 문서 파일 이름(`2026-12-14-sch-pcb-agent…`), 설계 문서 경로. `sch.md` frontmatter의 `name: sch`, `description`은 "회로도 에이전트"로.
- [ ] **Step 4: 남은 곳 세기** — `git grep -n "sch-pcb" -- . ":!docs/superpowers" ":!docs/evaluations" ":!docs/research" ":!docs/briefs" ":!docs/architecture.md" ":!docs/HANDOFF.md"` 결과가 `sch-pcb-core`·문서 파일 이름뿐이어야 한다. 그 밖의 줄이 있으면 고친다.
- [ ] **Step 5: 시험** — `python scripts/test_bus.py 2>&1 >/dev/null | tail -3` → `Ran 240 tests`, `OK`. `python -m unittest scripts.test_sch_block scripts.test_sch_check scripts.test_spice_run scripts.test_sch_symbol_check` → `OK`.
- [ ] **Step 6: Commit** — `git add -A -- .claude/agents shared schemas scripts/test_bus.py README.md CLAUDE.md && git commit -m "sch-pcb → sch 이름 변경 (4분할 1번)"`

### Task 2: `spice_run.py` 상대 경로 출력 폴더

**Files:**
- Modify: `scripts/spice_run.py` (`run`, 27행 근처)
- Test: `scripts/test_spice_run.py`

**Interfaces:**
- Consumes: `run(deck, out_dir, cmd=None, timeout=600) -> dict`
- Produces: 같은 시그니처. `out_dir`가 상대 경로여도 동작하고, 결과의 경로는 절대 경로.

- [ ] **Step 1: 실패하는 시험** — `test_run_relative_out_dir`: 임시 폴더로 `os.chdir`한 뒤(끝나면 되돌림) 기존 RC 분배 시험과 같은 deck으로 `spice_run.run(deck, "sim/a/01")`을 부른다. `assertTrue(r["ok"])`, `assertTrue(Path(r["log"]).is_absolute())`(결과에 로그 경로 키가 다른 이름이면 그 이름으로), 출력 파일이 `<임시>/sim/a/01/`에 있다.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_spice_run -k relative` → FAIL 또는 ERROR.
- [ ] **Step 3: 고치기** — `run`에서 `out_dir`를 처음에 `Path(out_dir).resolve()`로 만든다.
- [ ] **Step 4: 통과 확인** — `python -m unittest scripts.test_spice_run` → `OK` (기존 10개 + 1개).
- [ ] **Step 5: Commit** — `git commit -m "spice_run: 상대 경로 출력 폴더" -- scripts/spice_run.py scripts/test_spice_run.py`

### Task 3: 판정 파일 계약과 검사 도구 `sch_verdict.py`

**Files:**
- Create: `scripts/sch_verdict.py`, `scripts/test_sch_verdict.py`
- Modify: `shared/contracts/sch.md` (새 절 "5. `sch_verdict.yaml`")

**Interfaces:**
- Produces (Task 4·5·7이 쓴다):
  - `hashes(project_dir: Path) -> dict[str, str]` — `project_dir` 아래 모든 `*.kicad_sch`·`*.kicad_pcb`·`*.kicad_pro`·`sym-lib-table`의 `{상대 경로(슬래시): sha256}`. 줄바꿈 등 내용을 바꾸지 않고 바이트 그대로 해시.
  - `check(verdict: dict, base: Path, project_dir: Path | None = None) -> list[str]` — 문제 목록(빈 목록 = 정상). `base`는 `basis[].file`·`files[]`의 기준 폴더(프로젝트 폴더 `projects/<p>`).
  - CLI: `python scripts/sch_verdict.py hash <KiCad 프로젝트 폴더>` → JSON 출력, 종료 0. `python scripts/sch_verdict.py check <sch_verdict.yaml> --base <projects/<p>> [--project-dir <KiCad 프로젝트 폴더>]` → 문제를 한 줄씩 출력, 문제 없으면 종료 0, 있으면 1, 파일을 못 읽거나 YAML 오류면 2.

- 판정 파일 형식 (`shared/contracts/sch.md`에 이대로 적는다):

```yaml
req_id: R-20261215-0009
root: 02-PCB/04-Project/interview-test/interview-test.kicad_sch   # 프로젝트 폴더 기준
scope: all            # all | nets (재검증). nets이면 아래 nets에 바뀐 넷 이름
nets: []
hashes:
  before: {interview-test.kicad_sch: "<sha256>", Power.kicad_sch: "<sha256>"}
  after:  {interview-test.kicad_sch: "<sha256>", Power.kicad_sch: "<sha256>"}
items:
  - id: V001
    block: charger_bq25185
    kind: calc          # typical | rating | calc | spice | pin | erc | rule
    target: "R11 (ISET) 충전 전류"
    expected: "ICHG = KISET/RISET, KISET 300 (285~315)"
    actual: "910R → 330mA (313~346mA)"
    result: pass        # pass | fail | unknown
    basis:
      - {doc: SLUSF65B, page: 12, file: 02-PCB/05-Datasheet/BQ25185DLHR/Charger_TexasInstruments_BQ25185DLHR.pdf}
    files: []           # spice: deck·결과 파일, erc/rule: sch_check.json
    note: ""
    need: ""            # unknown일 때 필요한 자료
summary: {pass: 1, fail: 0, unknown: 0}
verdict: pass           # fail·unknown이 하나라도 있으면 fail
```

- `check`가 문제로 잡는 것:
  1. 최상위 필수 키(`req_id, root, scope, hashes, items, summary, verdict`) 누락, `items`가 비었음.
  2. `result`·`kind`·`scope`·`verdict`가 위 값이 아님. `id` 중복.
  3. `kind`가 `typical|rating|calc|pin`이고 `result`가 `pass` 또는 `fail`인데: `basis`가 비었음, `doc`이 비었음, `page`가 없음(정수 또는 `"7, 12"` 같은 문자열 허용, 빈 문자열 불가), `file`이 `base` 아래에 없음.
  4. `kind: spice`인데 `files`가 비었거나 없는 파일. `kind: erc|rule`인데 `files`가 비었거나 없는 파일.
  5. `result: unknown`인데 `need`가 비었음.
  6. `expected` 또는 `actual`이 비었음(`unknown` 제외).
  7. `summary` 개수가 `items`와 다름. `verdict: pass`인데 `fail` 또는 `unknown`이 있음. `fail`·`unknown`이 없는데 `verdict: fail`.
  8. `hashes.before`와 `hashes.after`가 다름(파일 이름과 함께 "검증 중 파일이 바뀜"). `--project-dir`를 주면 지금 디스크의 `hashes()`와 `after`도 비교.
  9. `scope: nets`인데 `nets`가 비었음.

- [ ] **Step 1: 실패하는 시험** — `scripts/test_sch_verdict.py`. 임시 폴더에 PDF 대신 빈 파일 `ds/a.pdf`, `sch_check.json`, `x.kicad_sch`를 만들고, 위 예시와 같은 모양의 정상 판정 `good()`을 만드는 도우미를 둔다. 시험:
  - `test_good`: `check(good(), base) == []`
  - `test_pass_without_basis`: `basis=[]` → 문제 1건, 글에 `V001`과 `basis`
  - `test_basis_without_page`: `page` 삭제 → 문제 있음
  - `test_basis_file_missing`: `file: ds/none.pdf` → 문제 있음
  - `test_unknown_needs_need`: `result: unknown, need: ""` → 문제 있음
  - `test_unknown_cannot_pass`: `result: unknown, need: "배터리 데이터시트"`, `summary`를 맞추고 `verdict: pass` → 문제 있음
  - `test_summary_mismatch`: `summary.pass = 2` → 문제 있음
  - `test_hash_changed`: `after`의 값 하나를 바꿈 → 글에 파일 이름
  - `test_hash_vs_disk`: `x.kicad_sch`를 쓴 뒤 `hashes(tmp)`를 `before`·`after`에 넣고 파일을 고친 다음 `check(v, base, project_dir=tmp)` → 문제 있음
  - `test_spice_needs_files`: `kind: spice, files: []` → 문제 있음
  - `test_scope_nets_needs_nets`: `scope: nets, nets: []` → 문제 있음
  - `test_hashes_crlf`: `x.kicad_sch`를 `b"a\r\nb"`로 쓰면 `hashes`가 `hashlib.sha256(b"a\r\nb").hexdigest()`
  - `test_cli_exit_codes`: `subprocess`로 `check` 실행 — 정상 0, 문제 1, 없는 파일 2
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_sch_verdict` → ImportError.
- [ ] **Step 3: 구현** — `scripts/sch_verdict.py`에 `hashes`, `check`, `main`. 다른 스크립트(`sch_check.py`)의 CLI 모양(argparse 하위 명령, 한국어 메시지, `sys.stdout.reconfigure(encoding="utf-8")`)을 따른다.
- [ ] **Step 4: 통과 확인** — `python -m unittest scripts.test_sch_verdict` → `OK` (13개).
- [ ] **Step 5: 계약 문서** — `shared/contracts/sch.md`에 5절을 추가: 위 형식, 필드 설명, `check`가 잡는 9가지, "판정 값은 데이터시트 PDF의 그 쪽에서 직접 읽는다. `specs/<mpn>.yaml`은 찾는 데만 쓴다".
- [ ] **Step 6: Commit** — `git add scripts/sch_verdict.py scripts/test_sch_verdict.py shared/contracts/sch.md && git commit -m "sch_verdict: 판정 파일 계약과 검사 (근거·해시·판정 일관성)"`

### Task 4: 게시판 등록 — `sch-verify`, 주제 `sch.verify`

**Files:**
- Modify: `shared/bus/agents.yaml`, `shared/bus/topics.yaml`, `shared/bus/bus.md`, `schemas/agent-result.schema.json`, `scripts/test_bus.py`, `README.md`(시험 개수)

**Interfaces:**
- Consumes: Task 1의 이름 `sch`, Task 3의 CLI.
- Produces:
  - `agents.yaml`: `sch-verify: {model: opus, tools: [Read, Write, Grep, Glob, Bash], allowed_tools: ["Bash(python scripts/sch_check.py:*)", "Bash(python scripts/spice_run.py:*)", "Bash(python scripts/sch_verdict.py:*)", "Bash(python scripts/ds_figure.py:*)", "Bash(kicad-cli:*)", "Bash(agent-browser:*)"], mcp_config: "", setting_sources: "project,local"}`. `Edit`와 MCP는 주지 않는다.
  - `agents.yaml`의 `sch`: `allowed_tools`에 `"Bash(python scripts/sch_verdict.py:*)"` 추가(이어받을 때 해시 확인용).
  - `topics.yaml`: `sch.verify: {owner: sch-verify, needs: [netlist], returns: sch_verdict_yaml}`, `pairs`에 `[sch, sch-verify]` 추가. `groups`는 그대로(`sch-verify`는 넣지 않는다).
  - 스키마 `agent` enum에 `sch-verify`.

- [ ] **Step 1: 실패하는 시험** — `scripts/test_bus.py`에 `test_sch_verify_registered`: 등록부를 읽어 `topics["sch.verify"]["owner"] == "sch-verify"`, `["netlist"] == needs`, `{"sch", "sch-verify"}`가 `pairs`의 한 쌍, `"sch-verify"`가 `groups["kicad"]`에 없음, `agents["sch-verify"]["mcp_config"] == ""`, `"Edit" not in agents["sch-verify"]["tools"]`, `agents["sch-verify"]["model"] == "opus"`. 기존 시험 중 에이전트 목록·쌍 집합을 고정값으로 비교하는 곳(파일 위쪽의 `AGENTS`, `pairs` 비교)은 새 값으로 고친다.
- [ ] **Step 2: 실패 확인** — `python scripts/test_bus.py 2>&1 >/dev/null | tail -5` → 새 시험 FAIL.
- [ ] **Step 3: 등록** — 위 Produces대로 네 파일을 고친다. `bus.md`에 `sch.verify` 한 단락: 누가 올리는지(`sch`가 `requests[]`로), 입력(`netlist` + 회로도 경로는 goal에), 결과(`sch_verdict.yaml`), "검증은 KiCad 묶음에 없다".
- [ ] **Step 4: 통과 확인** — `python scripts/test_bus.py 2>&1 >/dev/null | tail -3` → `Ran 241 tests`, `OK`. `README.md`의 시험 개수를 241로.
- [ ] **Step 5: Commit** — `git commit -m "게시판: sch-verify 에이전트와 주제 sch.verify 등록" -- shared/bus schemas scripts/test_bus.py README.md`

### Task 5: 에이전트 정의 — `sch-verify.md` 새로, `sch.md`에서 검증 떼어 내기

**Files:**
- Create: `.claude/agents/sch-verify.md`
- Modify: `.claude/agents/sch.md`

**Interfaces:**
- Consumes: Task 3의 형식·CLI, Task 4의 주제. 기존 도구의 실제 옵션(`scripts/sch_check.py`, `scripts/spice_run.py`, `scripts/ds_figure.py`의 argparse)을 읽고 그대로 적는다 — 지어내지 않는다.
- Produces: 정의 두 개. 이 Task에는 자동 시험이 없다. 확인은 Step 3의 대조와 Task 7의 실사용이다.

- [ ] **Step 1: `.claude/agents/sch-verify.md`** — frontmatter `name: sch-verify`, `description`(게시판 주제 `sch.verify`: 회로도를 데이터시트로 독립 검증해 `sch_verdict.yaml`을 낸다), `model: opus`. 본문에 반드시 들어갈 것(설계 6장):
  - 경로 표기 `<P>`, `<T> = <P>/02-PCB/_temp/<req_id>/`, KiCad 프로젝트 `<P>/02-PCB/04-Project/<프로젝트명>/`.
  - **쓰지 않는 것**: KiCad 파일 전부, `shared/kicad/`, `04-Project/` 아래 어떤 파일도. 쓰는 곳은 `<T>`와 결과 JSON, 그리고 SPICE 모델 등록(`shared/spice/`)뿐.
  - **믿지 않는 것**: `sch`의 `blocks.yaml`의 `verify`·`basis`, 요청 goal에 적힌 주장. 회로도와 데이터시트만 본다. `blocks.yaml`은 블록 경계와 용도를 아는 데만 쓴다.
  - 순서: ① `python scripts/sch_verdict.py hash <프로젝트 폴더>` → `before` ② `sch_check.py` 실행(옵션은 기존 정의의 "검사" 절 2번 그대로) → ERC·규칙 항목을 `kind: erc|rule`로 ③ 블록마다 전형 회로 대조·정격·설정 계산(`kind: typical|rating|calc`), 값은 `05-Datasheet/<부품명>/`의 PDF를 `ds_figure.py`로 그 쪽을 떠서 읽고 문서 번호·쪽 번호를 적는다. `specs/<mpn>.yaml`은 어느 쪽을 볼지 찾는 데만 쓴다 ④ `spice_run.py find`로 모델이 있으면 ngspice(기존 "검증" 절의 ngspice 순서 그대로, 출력 폴더는 `<T>/sim/<블록>/<번호>/`), 없으면 제조사 공식 사이트에서 찾고(`agent-browser`), 없거나 암호화면 `kind: spice, result: unknown, need: "<찾아본 주소>, 쓸 수 있는 모델 없음"`이 아니라 **항목을 만들지 않고** `note`에 적는다(모델이 없다는 것은 회로의 결함이 아니다) ⑤ `pin_candidates.yaml`이 입력에 있으면 넷마다 MCU 데이터시트 핀 표와 대조(`kind: pin`), 없으면 건너뜀 ⑥ `scope: nets`면 goal이 준 이전 넷리스트와 지금 넷리스트를 비교해 바뀐 넷과 그 넷에 닿는 블록만 ⑦ `hash` 다시 → `after` ⑧ `<T>/sch_verdict.yaml` 쓰고 `python scripts/sch_verdict.py check <파일> --base <P> --project-dir <프로젝트 폴더>`가 종료 0이 될 때까지 **판정 파일만** 고친다(회로도는 고치지 않는다).
  - 정격은 `passives.yaml`의 실제 품번 값으로 본다. `mpn`이 빈칸이면 `result: unknown, need: "품번"`.
  - 데이터시트가 없는 부품은 `unknown` + `need`.
  - 결과 JSON: `status: done`(판정이 fail이어도 검증 작업은 끝난 것), `artifacts`에 `sch_verdict_yaml`, `summary` 첫 문장에 `verdict: pass|fail`과 pass·fail·unknown 개수, `checks[]`에 fail·unknown 항목.
  - 금지: 회로도 수정, 부품 선정, 주문·결제·로그인, `Edit`·MCP 요청.
  - Bash 명령은 하나씩(이어 붙이면 거부).
- [ ] **Step 2: `.claude/agents/sch.md` 고치기**
  - "검사" 절 → "넘기기 전 점검": 가독성 검사와 `sch_check.py`를 **한 번** 돌려 L1(ERC 오류, 빈 풋프린트)만 고친다. "이 결과는 검증이 아니다"를 적는다.
  - "검증" 절 → "검증 요청": 결과 JSON의 `requests[]`에 `{topic: sch.verify, inputs: [{kind: netlist, path: <T>/netlist.xml}], goal: "<회로도 최상위 경로>, passives <경로>, blocks <경로>, [pin_candidates <경로>], scope all"}`을 싣고 `status: waiting`. 이어받으면: ① `python scripts/sch_verdict.py check <판정 파일> --base <P> --project-dir <프로젝트 폴더>`가 0인지 ② 0이 아니면(형식 오류·해시 다름) 고치지 말고 `summary`에 그대로 적고 사용자 판단을 구한다(`needs_approval`) ③ `verdict: fail`이면 fail·unknown 항목을 고치고 다시 `sch.verify`(재검증은 `scope nets` + 이전 넷리스트 경로) ④ `verdict: pass`면 `backup.py`로 단계 백업 → `netlist` 산출물 → `done`. **`verdict: pass` 없이 `netlist`를 `artifacts`에 싣지 않는다.**
  - 프로젝트 위치: "초안은 `<T>/kicad/`" 문장들을 `02-PCB/04-Project/<프로젝트명>/`로(설계 8장). 고치기 전 백업 규칙은 그대로.
  - ngspice·전형 회로 대조·계산의 자세한 절차는 지운다(`sch-verify`로 옮김). `blocks.yaml`의 `verify`에는 "sch-verify 판정 파일 경로"만 적게 한다.
- [ ] **Step 3: 대조** — 두 정의에 적은 모든 명령을 해당 스크립트의 `--help`로 확인한다: `python scripts/sch_check.py -h`, `python scripts/spice_run.py -h`, `python scripts/spice_run.py run -h`, `python scripts/sch_verdict.py check -h`, `python scripts/ds_figure.py -h`. 옵션 이름이 다르면 정의를 고친다. `shared/contracts/sch.md`의 `blocks.yaml` 절에 `verify` 필드 설명이 있으면 새 뜻으로 맞춘다.
- [ ] **Step 4: Commit** — `git add .claude/agents/sch-verify.md .claude/agents/sch.md shared/contracts/sch.md && git commit -m "sch-verify 정의, sch에서 검증 분리 (요청 → 판정 확인 → 넷리스트)"`

### Task 6: 게시판 실행 비용이 기록되지 않는 원인

**Files:**
- Modify (원인에 따라): `scripts/bus_flow.py`
- Test: `scripts/test_bus.py`

**Interfaces:**
- Consumes: `bus_flow._cost(proc)`(224행 근처, `proc.bus_out`의 JSON에서 `total_cost_usd`를 읽음), `events.jsonl`의 `cost_usd`.
- 사실: 2026-12-15의 세 실행(`projects/sch-smoke` R-20261215-0001, `projects/interview-test` R-20261215-0003·0004) 모두 `events.jsonl`의 `cost_usd`가 `null`이다. 12월 초 parts 실행 기록에는 값이 있었다(`docs/evaluations/2026-12-01_parts-agent-run.md`).

- [ ] **Step 1: 원인 찾기 (superpowers:systematic-debugging)** — 주 체크아웃의 `projects/interview-test/98-Bus/`에서 R-20261215-0004 요청 파일·`events.jsonl`·실행 출력 보관 위치를 읽어 `claude -p`의 표준 출력이 무엇이었는지 확인한다. `_cost`가 `None`을 돌려준 까닭을 하나로 좁힌다(출력이 JSON이 아님 / 키 이름이 다름 / 출력이 저장되지 않음 / MCP 설정 때문에 출력 형식이 달라짐 등). 추측으로 고치지 않는다.
- [ ] **Step 2: 원인을 재현하는 시험** — 찾은 출력 모양을 가짜 프로세스(`test_bus.py`의 기존 가짜 실행 방식)로 넣어 `cost_usd`가 `None`이 되는 시험을 쓴다 → FAIL 확인.
- [ ] **Step 3: 고치기** → 시험 통과, `python scripts/test_bus.py` 전체 `OK`.
- [ ] **Step 4: Commit** — `git commit -m "게시판: 실행 비용 기록 누락 수정 (<원인 한 줄>)"`
- 원인이 이 저장소 밖(Claude Code CLI 출력 형식 변화로 값 자체가 없음)이면 코드를 고치지 않고, 찾은 내용을 `docs/evaluations/2026-12-15_sch-pcb-run.md` 끝에 적고 그 사실을 보고한다.

### Task 7: 실사용 시험 — Power 시트 초안을 `sch-verify`로 검증 (사용자 비용 승인 필요)

**Files:**
- Create: `docs/evaluations/2026-12-XX_sch-verify-run.md`
- Modify: `docs/HANDOFF.md`
- 주 체크아웃 `projects/interview-test/02-PCB/`: `04-Project/interview-test/`(복사로 새로 만듦), `01-Backup/`, `_temp/<req_id>/`

**Interfaces:**
- Consumes: Task 1~6 전부.

- [ ] **Step 1: 사용자에게 예상 비용을 알리고 승인받는다.** 근거: 같은 시트를 고친 실행이 24분이었다(2026-12-15, 비용 기록 없음). 검증은 블록 7개 × (데이터시트 읽기 + 계산)이고 KiCad MCP가 없다. 승인 없이는 진행하지 않는다.
- [ ] **Step 2: 초안 옮기기** — 주 체크아웃에서 `python scripts/backup.py backup projects/interview-test/02-PCB PCB projects/interview-test/02-PCB/_temp/R-20261215-0003/kicad` 뒤 `_temp/R-20261215-0003/kicad/interview-test/`를 `04-Project/interview-test/`로 **복사**(원본은 둔다). `kicad-cli sch erc`가 복사본에서 도는지 확인(라이브러리 표는 절대 경로). 단, 주 체크아웃에는 `shared/kicad/`가 없으므로(2026-12-15 `_trash`로 옮김) 라이브러리 표의 경로를 이 워크트리의 `shared/kicad/`로 고쳐야 할 수 있다 — 고치면 그 사실을 기록한다.
- [ ] **Step 3: 워크트리에서 게시판 실행이 되는지** — 이 워크트리에서 `python scripts/bus.py status --project-dir "<주 체크아웃>/projects/interview-test"`가 도는지 확인. 안 되면 멈추고 보고(주 체크아웃 브랜치를 바꾸는 일은 사용자에게 묻는다).
- [ ] **Step 4: 요청 올리고 실행** — `python scripts/bus.py post --project-dir <…> --topic sch.verify --from main --input netlist=02-PCB/_temp/R-20261215-0003/netlist.xml --goal "회로도 02-PCB/04-Project/interview-test/interview-test.kicad_sch, passives 02-PCB/_temp/R-20261215-0004/passives.yaml, blocks 02-PCB/_temp/R-20261215-0004/blocks.yaml, scope all"` → `python scripts/bus.py run --project-dir <…> --agents sch-verify --once`(백그라운드).
- [ ] **Step 5: 결과를 직접 확인** (에이전트 보고를 믿지 않는다)
  - `python scripts/sch_verdict.py check <판정 파일> --base <…> --project-dir <…>` 종료 코드.
  - 판정 항목 중 5개를 골라 `basis`의 PDF 그 쪽을 직접 열어 `expected` 값이 거기 있는지 대조한다. 충전 전류(R11 910R)와 eFuse 과전압 분압은 반드시 포함.
  - 검증 전후 해시가 같은지, `04-Project/`의 파일 수정 시각이 실행 전 그대로인지.
  - `unknown` 항목이 진짜 자료 부족인지(배터리 극성, 품번 없는 것).
  - 걸린 시간, `events.jsonl`의 `cost_usd`(Task 6 뒤라 값이 있어야 한다).
- [ ] **Step 6: 기록** — `docs/evaluations/2026-12-XX_sch-verify-run.md`: 확인 표(무엇을, 결과, 확인 방법), 직접 대조한 5개 항목, 드러난 문제, 시간·비용. `docs/HANDOFF.md`의 1-2 항목에 한 일·다음 할 일(4분할 2번: 핀 후보 목록).
- [ ] **Step 7: Commit** — `git add docs && git commit -m "sch-verify 실사용 시험: interview-test Power 시트"`. push는 사용자에게 묻는다.
