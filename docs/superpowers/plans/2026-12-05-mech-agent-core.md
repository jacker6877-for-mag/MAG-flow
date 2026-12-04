# mech 에이전트 1단계(핵심) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 확정 콘셉트에서 PCB 주요 부품 STEP·footprint DXF를 만들어 배치하고 `interface.yaml`을 쓰며(`mech.interface`), 그 계약으로 케이스 STEP을 만들고(`mech.detail`), 실제 PCB와 간섭을 검사하는(`mech.fit`) mech 에이전트를 게시판에서 1회 끝까지 돌린다.

**Architecture:** 판정·계산은 Fusion 없이 도는 순수 파이썬(`check_interface.py`, `check_pcb_part.py`, `mech_dxf.py`, `case_features.py`, `mech_check.py`)으로 만들고 단위 시험한다. 형상 생성·측정만 Fusion 스크립트(`scripts/fusion/*`)가 하고, 결과를 JSON으로 넘긴다. 에이전트(`.claude/agents/mech.md`)는 이 도구들을 순서대로 부르고 게시판 계약대로 결과를 쓴다.

**Tech Stack:** Python 3.13, PyYAML(설치됨), **ezdxf(새 의존성, MIT)**, unittest, Fusion 360 API(Fusion MCP 127.0.0.1:27182, `scripts/fusion/fmcp.py`), 게시판 `scripts/bus.py`.

**Spec:** `docs/superpowers/specs/2026-12-04-mech-agent-design.md` (D1~D32). 이 계획은 설계 12.5의 **1단계(핵심)** 만 다룬다. 2단계(12.1 검증 강화·12.3 패턴·D25 보스 강도), 3단계(`mech.proto`·D19), 4단계(`mech.release`·2D 도면·재질·기구 BOM·12.4·D24)는 별도 계획. D20의 Codex 치수 대조·확인 HTML, D21 라이브러리 등록 자동화 외 부분, D22 피드백 학습, D30 히스토리 넘김 파일 구조도 2단계 이후.

## 설계와 다른 점 (검토 때 확인)
- **부품 DXF·외곽 DXF·배치 DXF는 Fusion 내보내기가 아니라 `mech_dxf.py`(ezdxf)가 yaml에서 직접 쓴다.** 이유: Fusion 스케치 DXF 내보내기는 레이어(D9의 BODY·PADS·CENTER·PIN1·HOLES)를 넣을 수 없다. yaml이 원본(D3)이라 파생물을 같은 데이터에서 바로 쓰면 원점·좌표 불일치가 생길 수 없다. STEP은 그대로 Fusion이 만든다.
- 보스 외경은 D25(제조사 가이드)가 2단계라, 1단계에선 `하혈 Ø + 2 × MECH-S04 벽 1.0mm`로 계산한다.
- MECH-S11 기준은 설계 11장 제안값(홀 중심이 가장 가까운 외곽 변에서 5mm 이내, 보드 중앙 1/3 영역 밖)을 쓴다. 어기면 L2 경고.

## Global Constraints
- 수치에는 출처: 부품 치수는 데이터시트 쪽 번호(`p`) 필수, 없으면 검사 실패 (CLAUDE.md 작업 원칙).
- 기준점(D10): 부품 원점 = 패드 패턴 중심(모든 패드를 감싼 사각형 중심), Z=0 = PCB 윗면, 단위 mm.
- 부품 DXF 레이어 이름 고정: `BODY`, `PADS`, `CENTER`, `PIN1`, `HOLES`.
- MECH-S07 틈(한쪽): 상·하 케이스·PCB 안착 수평 0.2 / 수직 0.1mm, 노출 부품 개구부 0.2mm, 움직이는 부품 0.2mm.
- MECH-S15: M2 접시머리 관통 Ø2.3 / 머리 Ø4.0, 자가탭 하혈 Ø1.8. MECH-S16: 하판이 상판 안쪽 한쪽 1.2mm. MECH-S04: 벽 ≥ 1.0mm. MECH-S08/S09: 볼트 M2 하나·ISO 10642 접시머리.
- 허용 오차: yaml↔DXF 좌표 0.01mm, 패드 중심 0.005mm.
- Fusion 안전(D23): 에이전트 소유가 아닌 문서가 열려 있으면 실행하지 않는다(종료 코드 3). 강제 종료도 같은 조건에서만. 문서는 저장하지 않는다.
- 공용 부품 라이브러리(D21): `shared/mech/parts/<order_mpn>/{<mpn>.step,<mpn>.dxf,<mpn>.dims.yaml}`.
- 실제 `claude -p` 실행 비용은 실행 전 사용자 승인. 외부 내려받기 없음(D5).
- 문서·메시지는 한국어. 기존 파일 수정 전 브랜치(작업 시작 시 `git switch -c mech-core`).

## Review Focus
1. **회전된 부품(rot 90/180/270)과 bottom 면 부품** — 배치 DXF·겹침 검사·개구부 계산이 회전·면 뒤집기를 맞게 해야 한다 → Task 3·5 시험에 rot 90 + side bottom 사례.
2. **외곽에 호(arc)가 섞인 보드** — 닫힘·내부 판정·DXF 비교가 호를 직선처럼 다루면 틀린다 → Task 1 시험에 모서리 R3 보드.
3. **다중 보드(D29)에서 같은 ref가 두 보드에 있을 때, `mate` 짝이 없는 커넥터** → Task 1 시험.
4. **Fusion에 사용자가 이름 없는 새 문서(저장 안 함)를 열어 둔 상태** — 에이전트 문서로 오인해 강제 종료하면 작업 손실 → Task 4 시험.
5. **라이브러리 부품이 있지만 검사에 실패하는 경우(옛 형식·출처 빠짐)** — 그대로 복사하면 안 된다 → Task 2 시험.

---

### Task 1: `interface.yaml` 계약과 검사

**Files:**
- Create: `shared/contracts/interface.md` (설계 7장 형식 + 필드별 필수·단위·기준점, 1쪽 분량)
- Create: `scripts/check_interface.py`
- Create: `scripts/test_check_interface.py`, `scripts/fixtures/interface/` (정상·실패 yaml + DXF)
- 준비: `pip install ezdxf` (새 의존성), `README.md`의 의존성 줄에 `ezdxf` 추가

**Interfaces:**
- Produces: `load(path: Path) -> dict`; `outline_points(board: dict, seg_deg: float = 5) -> list[tuple[float, float]]` (호를 5° 간격 점으로 펼친 닫힌 다각형); `check(iface: dict, root: Path) -> tuple[list[str], list[str]]` (errors, warnings; 메시지는 `"<board>/<항목>: <이유>"`); CLI `python scripts/check_interface.py <interface.yaml>` → errors 있으면 종료 1, 경고만이면 0.

- [ ] **Step 1: 실패 시험 작성** — `test_check_interface.py`:
  - `test_ok`: 50×40 사각 + 모서리 R3 호, 홀 4개(각 모서리에서 3mm), J1(rot 0)·SW1(rot 90, side bottom) → errors == [], warnings == [].
  - `test_open_outline`: 마지막 선 끝점 0.1mm 어긋남 → errors에 `"main/outline: 닫히지 않음"` 포함.
  - `test_hole_outside`: 홀 x=-1 → `"main/mounting_holes[0]: 외곽 밖"`.
  - `test_s11_center`: 홀 (25,20) 보드 정중앙 → warnings에 `"MECH-S11"` 포함, errors 비어 있음.
  - `test_dxf_mismatch`: `pcb_outline.dxf` 한 꼭짓점 0.05mm 이동 → `"main/dxf: 외곽 불일치"`.
  - `test_placement_center`: placement.dxf CENTER 점이 J1 좌표와 0.02mm 다름 → `"main/placement: J1 중심 불일치"`.
  - `test_parts_overlap`: J1과 U1 BODY가 겹치게 배치 → `"main/fixed_parts: J1↔U1 겹침"`.
  - `test_multi_board_mate`: boards main·sub, main J2 `mate: J5`인데 sub에 J5 없음 → `"main/fixed_parts[J2]: mate J5 없음"`.
- [ ] **Step 2: 실행해 실패 확인** — `python -m unittest scripts.test_check_interface -v` → ModuleNotFoundError/FAIL.
- [ ] **Step 3: 구현** — `check_interface.py`. 내부 판정은 `outline_points` 다각형에 대한 점-다각형(ray casting). 겹침은 부품 DXF의 BODY·PADS 바운딩 박스를 rot·side 반영해 변환 후 사각형 교차. DXF 읽기는 `ezdxf.readfile`, 비교는 yaml 점 집합과 DXF 엔티티 점 집합의 최근접 거리 최대값 ≤ 0.01.
- [ ] **Step 4: 통과 확인** — 같은 명령 → 8개 PASS.
- [ ] **Step 5: 커밋** — `git commit -m "mech: interface.yaml 계약과 검사"`

### Task 2: 부품 치수 파일·부품 DXF·공용 라이브러리

**Files:**
- Create: `shared/contracts/pcb_part.md` (dims.yaml 형식)
- Create: `scripts/mech_dxf.py`, `scripts/check_pcb_part.py`, `scripts/test_pcb_part.py`, `scripts/fixtures/pcb_part/`
- Create: `shared/mech/parts/README.md` (라이브러리 규칙 3줄)

**dims.yaml 형식** (설계 D9·D10·D20):
```yaml
mpn: TYPE-C-31-M-12
datasheet: 02-PCB/05-Datasheet/<파일>.pdf
body:  [{box: {x: [-4.47, 4.47], y: [-3.0, 4.35], z: [0, 3.26]}, p: 3}]   # 또는 {cyl: {x, y, r, z: [z0, z1]}, p}
pads:  [{name: A1, x: -3.25, y: 3.6, w: 0.6, h: 1.15, p: 4}]
holes: [{x: -2.89, y: 2.55, dia: 0.65, p: 4}]
pin1: A1
```

**Interfaces:**
- Produces: `mech_dxf.part_dxf(dims: dict, out: Path) -> None` (레이어 5종, CENTER는 원점 십자 1mm, PIN1은 해당 패드 중심 원 Ø0.3); `mech_dxf.outline_dxf(board: dict, out: Path)`; `mech_dxf.placement_dxf(board: dict, root: Path, out: Path)` (부품 DXF를 x·y·rot·side로 변환해 합침, CENTER 레이어에 부품 중심점 POINT); `check_pcb_part.check(dims: dict, dxf: Path | None) -> list[str]`; `check_pcb_part.find_library(mpn: str) -> Path | None` (세 파일이 있고 `check` 통과할 때만 경로); `check_pcb_part.register(mpn: str, src_dir: Path) -> Path`.

- [ ] **Step 1: 실패 시험 작성** — `test_pcb_part.py`:
  - `test_ok`: 위 예시 + `part_dxf`로 만든 DXF → `check` == [], DXF 레이어 집합 == {BODY, PADS, CENTER, PIN1, HOLES}.
  - `test_missing_page`: pads[0]에 `p` 없음 → `"pads[A1]: 출처 쪽 없음"`.
  - `test_center_off`: 모든 패드 x +0.1 → `"패드 패턴 중심이 원점 아님 (0.100, 0.000)"`.
  - `test_pin1_unknown`: `pin1: Z9` → `"pin1 Z9 패드 없음"`.
  - `test_library_rejects_bad`: 라이브러리 폴더에 `p` 빠진 dims → `find_library` is None.
  - `test_placement_rot_bottom`: rot 90·side bottom 부품을 `placement_dxf`로 합친 뒤 PADS 첫 패드 좌표가 회전·좌우 반전 계산값과 0.005mm 이내.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_pcb_part -v` → FAIL.
- [ ] **Step 3: 구현** — 두 파일. bottom 면은 x 반전 후 회전(KiCad 뒷면 규약과 같게).
- [ ] **Step 4: 통과 확인** — 6개 PASS, Task 1 시험도 PASS(Task 1 fixture DXF를 `mech_dxf`로 다시 만들어도 통과).
- [ ] **Step 5: 커밋** — `git commit -m "mech: 부품 치수 계약·DXF 생성·공용 라이브러리"`

### Task 3: Fusion 문서 소유 표시와 실행 보호 (D23)

**Files:**
- Modify: `scripts/fusion/run_fusion.py` (`main` 시작 전 검사, `kill_fusion` 호출부 조건)
- Create: `scripts/fusion/agent_doc.py` (Fusion 스크립트에 인라인되는 조각: `new_agent_doc() -> adsk.core.Document` — 새 문서를 만들고 `doc.attributes.add("hw-agent", "owner", "mech")`)
- Modify: `scripts/fusion/example_concepts.py` (문서 생성 줄을 `new_agent_doc()`로), `run_fusion.py`의 치환에 `# __LIB:agent_doc__` → 파일 내용 인라인 추가
- Create: `scripts/fusion/test_run_fusion.py`

**Interfaces:**
- Produces: `run_fusion.foreign_docs() -> list[str]` (열린 문서 중 `hw-agent/owner` 속성 없는 문서 이름; Fusion 스크립트 1회 실행으로 얻음); `run_fusion.guard() -> None` (foreign 있으면 `"Fusion에 사용자 문서가 열려 있음: <이름들>. 저장 후 다시 실행"` 출력, `sys.exit(3)`); `kill_fusion`은 `foreign_docs()`가 비었을 때만 호출. 인라인 규칙: 스크립트 안 `# __LIB:<name>__` 줄을 `scripts/fusion/<name>.py` 내용으로 바꾼다.

- [ ] **Step 1: 실패 시험** — `fmcp.rpc`를 가짜로 바꿔:
  - `test_guard_blocks_untitled`: 가짜 응답 문서 목록 `[{"name": "Untitled", "agent": false}]` → `guard()`가 SystemExit(3).
  - `test_guard_allows_agent_docs`: `[{"name": "Untitled", "agent": true}]` → 통과.
  - `test_no_kill_with_foreign`: 실행 중 타임아웃 + foreign 문서 → `kill_fusion` 호출 0회, 종료 코드 3.
  - `test_lib_inline`: `# __LIB:agent_doc__` 가 들어간 스크립트 → 치환 결과에 `def new_agent_doc` 포함.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.fusion.test_run_fusion -v` → FAIL.
- [ ] **Step 3: 구현.**
- [ ] **Step 4: 통과 확인** — 4개 PASS. 실제 Fusion이 켜져 있으면 수동 확인: 빈 새 문서를 손으로 열고 `python scripts/fusion/run_fusion.py ...` → 종료 코드 3과 안내 문구.
- [ ] **Step 5: 커밋** — `git commit -m "fusion: 사용자 문서 보호(D23)와 스크립트 조각 인라인"`

### Task 4: 부품 STEP 생성 (Fusion)

**Files:**
- Create: `scripts/fusion/pcb_part_build.py` (Fusion 스크립트 템플릿: `__DIMS_JSON__`, `__STEP__` 치환; `new_agent_doc()`로 문서 생성, body의 box·cyl을 mm로 만들어 한 컴포넌트 `PART_<mpn>`에 합치고 STEP 내보내기; 끝에 바운딩 박스 JSON 출력)
- Create: `scripts/fusion/make_part.py` (CLI `python scripts/fusion/make_part.py <dims.yaml> <out.step>`: yaml→JSON, `guard()`, `ensure_fusion()`, 실행, 출력 바운딩 박스를 dims body 합집합과 비교해 0.01mm 넘으면 종료 1)
- Test: `scripts/fusion/test_make_part.py` (`@unittest.skipUnless(mcp_up())`)

**Interfaces:**
- Consumes: Task 2 dims 형식, Task 3 `guard`·`# __LIB:agent_doc__`.
- Produces: `make_part.build(dims_path: Path, step_out: Path) -> dict` (`{"bbox": [[x0,y0,z0],[x1,y1,z1]]}`).

- [ ] **Step 1: 시험** — `test_bbox_matches`: Task 2 fixture로 STEP 생성 → 반환 bbox == body 합집합(0.01mm), STEP 파일 존재.
- [ ] **Step 2: 실패 확인** (Fusion 켠 상태) → FAIL.
- [ ] **Step 3: 구현.**
- [ ] **Step 4: 통과 확인** → PASS. STEP을 KiCad 3D 뷰어에서 offset 0으로 붙여 패드와 맞는지 눈으로 1회 확인(설계 9장).
- [ ] **Step 5: 커밋.**

### Task 5: 케이스 형상 계산 (D18) 과 케이스 생성 라이브러리

**Files:**
- Create: `scripts/case_features.py`, `scripts/test_case_features.py`
- Create: `scripts/fusion/case_lib.py` (Fusion 조각, `# __LIB:case_lib__`로 인라인): `apply_features(comp, features: list[dict]) -> None` — boss는 원기둥 돌출 + Ø1.8 구멍, opening은 벽 관통 컷, pcb_rib는 외곽 오프셋 리브, pocket은 컷. 벽은 셸이 아니라 돌출로(사용자 스타일 12.10).

**Interfaces:**
- Consumes: Task 1 `load`, Task 2 부품 DXF(BODY 외형).
- Produces: `case_features(iface: dict, root: Path) -> list[dict]` — 항목 형식
  `{"kind": "boss", "board": id, "x", "y", "od": 3.8, "hole": 1.8, "rule": "MECH-S15"}`,
  `{"kind": "opening", "board", "ref", "face": "+x|-x|+y|-y|top", "rect": [u0,v0,u1,v1], "gap": 0.2, "rule": "MECH-S07"}`,
  `{"kind": "pcb_rib", "board", "offset": 0.2, "rule": "MECH-S07"}`,
  `{"kind": "pocket", "board", "ref", "box": [[...],[...]], "gap": 0.2}`. 좌표는 케이스 좌표계(보드 `pose` 적용).

- [ ] **Step 1: 실패 시험**:
  - `test_boss_per_hole`: 홀 4개 → boss 4개, od == 1.8 + 2*1.0, hole == 1.8.
  - `test_opening_usb`: J1이 y=0 외곽 변에 있음(type USB-C) → opening face `-y`, rect가 부품 BODY 투영 + 0.2 사방.
  - `test_rotated_part_opening`: rot 90 부품 → opening face가 회전 반영.
  - `test_pose_offset`: board pose origin [10,0,5] → boss x가 +10.
  - `test_recompute_after_move`: J1 x를 5mm 옮긴 iface → opening rect만 5mm 이동, 다른 항목 동일(D18 재생성 근거).
- [ ] **Step 2: 실패 확인** → FAIL.
- [ ] **Step 3: 구현** — `case_features.py`(순수 파이썬)와 `case_lib.py`(Fusion).
- [ ] **Step 4: 통과 확인** → 5개 PASS. Fusion 수동 1회: interview-test C2 콘셉트에 `apply_features` 적용 이미지 확인.
- [ ] **Step 5: 커밋.**

### Task 6: 간섭·틈·벽·볼트 검사 (`mech_check`)

**Files:**
- Create: `scripts/fusion/mech_measure.py` (Fusion 템플릿: `__STEPS_JSON__`이 비어 있지 않으면 새 에이전트 문서에 STEP들을 import, 아니면 열린 에이전트 문서 측정. 출력 JSON: `bodies[{comp, name}]`, `overlaps[{a, b, volume_mm3}]`(`analyzeInterference`), `gaps[{a, b, d, p1, p2}]`(근접 쌍만 `measureMinimumDistance`), `walls[{comp, min_mm, at}]`(면 표본점에서 법선 반대로 `findBRepUsingRay`), `std_parts[name]`)
- Create: `scripts/mech_check.py`, `scripts/test_mech_check.py`

**Interfaces:**
- 컴포넌트 이름 규약(측정·판정 공통): `CASE_<이름>`, `PCB_<id>`, `PART_<ref>`, `MOVE_<이름>`, `BOLT_M<d>x<l>_<규격>`.
- Produces: `evaluate(measure: dict) -> dict` → `{"items": [{"rule", "status": "ok"|"L1"|"L2", "value", "limit", "where"}], "pass": bool}`. `pass`는 L1이 없을 때 True. CLI `python scripts/mech_check.py <measure.json> <out check.json>`.

- [ ] **Step 1: 실패 시험** (측정 JSON을 손으로 만든 fixture):
  - `test_overlap_is_L1`: CASE_TOP↔PART_J1 겹침 0.5mm³ → status L1, pass False.
  - `test_gap_direction`: CASE_TOP↔CASE_BOTTOM d=0.15, p1→p2 수평 → L2(한도 0.2); 같은 d 수직 → ok(한도 0.1).
  - `test_opening_gap`: CASE_TOP↔PART_J1 d=0.1 → L2(한도 0.2).
  - `test_wall_thin`: walls min 0.8 → L2 `MECH-S04`.
  - `test_bolts`: `BOLT_M2x6_ISO10642`, `BOLT_M3x6_ISO10642` → L2 `MECH-S08`; `BOLT_M2x6_ISO7380` → L2 `MECH-S09`.
- [ ] **Step 2: 실패 확인** → FAIL.
- [ ] **Step 3: 구현** — 방향 판정은 |p2−p1|의 z 성분이 수평 성분보다 크면 수직.
- [ ] **Step 4: 통과 확인** → 5개 PASS. Fusion 수동 1회: 일부러 겹친 상자 2개·0.1mm 틈 상자로 `mech_measure` 실행 → `evaluate` 결과가 L1·L2로 나오는지(설계 9장).
- [ ] **Step 5: 커밋.**

### Task 7: 게시판 등록 (주제·단계·산출물·도구)

**Files:**
- Modify: `shared/bus/topics.yaml` — `mech.outline` 삭제, 추가:
  `mech.interface {owner: mech, needs: [spec], returns: interface_yaml}`,
  `mech.detail {owner: mech, needs: [spec, interface], returns: case_step}`,
  `mech.fit {owner: mech, needs: [interface, pcb_step], returns: fit_report}`,
  `mech.revise {owner: mech, needs: [case_step], returns: case_step}`
- Modify: `shared/bus/pipeline.yaml` — `mech_fit: {owner: mech, needs: [kicad_pcb, case_step], gives: [fit_report]}`, `gate_pinmap.needs: [pinmap, fit_report]`
- Modify: `shared/bus/artifacts.yaml` — `placement.dxf: {writer: mech}`, `fit_report.json: {writer: mech}`
- Modify: `shared/bus/agents.yaml` mech — `allowed_tools: ["Bash(python scripts/fusion/run_fusion.py:*)", "Bash(python scripts/fusion/make_part.py:*)", "Bash(python scripts/check_interface.py:*)", "Bash(python scripts/check_pcb_part.py:*)", "Bash(python scripts/mech_check.py:*)", "Bash(python scripts/ds_figure.py:*)"]`
- Modify: `scripts/test_bus.py` — `mech.outline`을 쓰는 시험(383·860·887행 부근)을 `mech.interface`로, `test_mech_topics` 추가

- [ ] **Step 1: 실패 시험** — `test_mech_topics`: 네 주제의 owner·returns가 위 값; `test_pipeline_dag` 그대로 통과; `st["gate_pinmap"]["needs"]`에 `fit_report`.
- [ ] **Step 2: 실패 확인** — `python -m unittest scripts.test_bus -v` → FAIL.
- [ ] **Step 3: yaml 수정 + 기존 시험의 주제 이름 교체.**
- [ ] **Step 4: 통과 확인** — test_bus 전체 PASS(현재 206개 + 신규).
- [ ] **Step 5: 커밋.**

### Task 8: 에이전트 정의·콘셉트 절차 이동·요구사항 스킬·폴더 트리

**Files:**
- Create: `.claude/agents/mech.md` (parts.md 구조를 따름: 먼저 읽을 것 → 게시판 공통 계약 → 주제별 절차 `mech.interface`(설계 5.0·5.1, 라이브러리 먼저 `find_library`, 없으면 데이터시트 도면 → dims.yaml → D20 확인 HTML은 2단계라 이번엔 crop 이미지만 결과에 첨부) / `mech.detail`(5.2, `case_features` → `case_lib`, MECH-S14 이미지 6장, 승인 카드) / `mech.fit`(5.3, 조립 이슈는 D11 승인 카드: 두 안과 영향) / `mech.revise`(5.4) → 결과 JSON). 주제별 긴 절차는 `shared/mech/<topic>.md`로 나누고 정의에는 "요청 주제 파일만 읽는다"(12.6 토큰).
- Create: `shared/mech/concept.md` (`.claude/skills/requirements-interview/SKILL.md` 48~82행 이동, D23 문서 보호 한 줄 추가)
- Modify: `.claude/skills/requirements-interview/SKILL.md` — 48~82행을 "`shared/mech/concept.md` 절차대로 실행" 한 줄로; 시작 질문에 기존 기구 설계·PCB 부품 배치 파일 유무(D12) 추가
- Modify: `shared/contracts/spec.contract.yaml` — `{path: mechanical.inputs, on_missing: route, owner: mech}` 추가 + `check_spec_contract.py` 시험 1건
- Modify: `scripts/init_project.py` TREE — `"00-Spec": ["01-Concept", "02-Input"]`, `"01-Case"` 아래 `03-PCB`는 그대로 두고 생성 후 `03-PCB/parts` 추가; `CLAUDE.md` 트리 같은 줄 수정

- [ ] **Step 1: 실패 시험** — `test_check_spec_contract`에 `test_mechanical_inputs_routes_to_mech`(빠지면 route·owner mech); init_project 시험 `test_tree_has_input_and_parts`(임시 폴더에 생성 후 두 폴더 존재).
- [ ] **Step 2: 실패 확인** → FAIL.
- [ ] **Step 3: 문서·코드 수정.**
- [ ] **Step 4: 통과 확인** — 두 시험 + 기존 spec 계약 시험 15건 PASS. `git diff .claude/skills/requirements-interview/SKILL.md`에서 콘셉트 절차가 한 줄 참조로 바뀐 것 확인.
- [ ] **Step 5: 커밋.**

### Task 9: 실측 — interview-test로 `mech.interface` → `mech.detail` 1회

**Files:**
- Modify: `docs/evaluations/` 새 기록 `2026-12-xx_mech-agent-run.md`, `docs/HANDOFF.md`

- [ ] **Step 1: 비용 승인** — 예상 비용(parts 실측 기준 회당 약 2~3 USD × 2회)을 사용자에게 묻고 승인 후 진행.
- [ ] **Step 2: 실행** — `python scripts/bus.py post mech.interface ...`(interview-test, spec + 콘셉트 C2) → `run` → 승인 카드 답 → `mech.detail` 같은 방식. Fusion은 사용자 문서 닫힌 상태에서.
- [ ] **Step 3: 확인** — `check_interface.py` 통과, `01-Case/03-PCB/parts/` STEP·DXF 존재, `mech_check` 결과 L1 없음, S14 이미지 6장, 결과 JSON 스키마 통과, 도구 거부(권한) 로그 없음.
- [ ] **Step 4: 기록** — 비용·시간·문제·피드백을 평가 문서와 HANDOFF에.
- [ ] **Step 5: 커밋.**
