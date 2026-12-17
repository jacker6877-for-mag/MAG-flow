# sch-pcb 에이전트 1차-A (회로도 도구 + 첫 실사용 시험) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 블록을 찍어 KiCad 회로도를 만들고, 규칙 검사와 ngspice 검증을 돌려, interview-test의 Power 시트 하나를 게시판 무인 실행으로 끝까지 만든다.

**Architecture:** 블록은 작은 `.kicad_sch` 파일로 `shared/kicad/blocks/`에 두고, `sch_block.py`가 글자 단위(괄호 깊이 스캔)로 대상 시트에 복사한다. 검사는 `kicad-cli`가 낸 넷리스트(XML)·ERC(JSON)를 `sch_check.py`가 판정하고, 시뮬레이션은 `spice_run.py`가 ngspice를 직접 실행한다. 편집용 MCP는 `kicad` 하나만 쓴다.

**Tech Stack:** Python 3.13 표준 라이브러리 + 이미 쓰는 PyYAML·PyMuPDF·Pillow, KiCad 10.0 (`kicad-cli`), ngspice 47, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-14-sch-pcb-agent-design.md` (구현 순서 12장의 1~2단계). 3~4단계(보고서·Codex 검토·일괄 승인, 배치)는 이 계획이 끝난 뒤 별도 계획으로 쓴다.

## Global Constraints

- 새 pip 의존성 금지. `.kicad_sch`는 파서로 다시 쓰지 않고 원문 글자를 잘라 붙인다(서식 보존).
- 좌표는 mm, 격자 1.27(50mil)의 배수만 허용.
- 사용자 기존 프로젝트 폴더(`Desktop\Project\02-0. Node` 등)에는 절대 쓰지 않는다. 읽기만.
- 대상 회로도 폴더에 KiCad 잠금 파일(`~*.lck`)이 있으면 쓰지 않고 멈춘다.
- 파일 쓰기는 임시 파일 → `os.replace`, `PermissionError`면 0.5초 간격 3회 재시도.
- 값 표기: 저항 `10K`·`33R`·`0R`, 캐패시터 `100nF`, 미실장 `N.C(22pF)`. 부품 번호 접두어: `R C L D Q U J B MIC TP-<글자>`.
- 주제 이름은 기존 `sch.netlist`를 그대로 쓴다(스펙의 `sch.draft`와 같은 것, `test_bus.py`가 12곳에서 사용). 이 계획에서는 `returns` 강제를 넣지 않는다.
- `projects/`는 git 제외이고 주 체크아웃(`C:\Users\Jacker_Desk\Desktop\Project\00. Claude Agents\projects\`)에만 있다. 워크트리에서는 절대 경로로 접근한다.
- 시험: `python -m unittest scripts.test_<이름>`. `kicad-cli`·ngspice가 필요한 시험은 실행 파일이 없으면 `skipTest`.
- 문서·주석·메시지는 한국어. 태스크마다 커밋.
- 경로 상수: `KICAD_CLI = C:/Program Files/KiCad/10.0/bin/kicad-cli.exe`, ngspice는 환경 변수 `NGSPICE`, 없으면 `C:/Users/Jacker_Desk/tools/ngspice-47/Spice64/bin/ngspice_con.exe`.

## Review Focus

1. 사용자가 대상 프로젝트를 KiCad에서 열어 둔 채 블록을 찍는다 → 아무것도 쓰지 않고 "KiCad에서 열려 있음" 오류 (Task 2).
2. 이미 부품이 있는 자리에 블록을 찍는다 → 쓰지 않고 겹치는 영역을 알려 준다 (Task 2).
3. 블록 변수(`{NAME}`)를 빠뜨리고 찍는다 → 쓰지 않고 빠진 변수 이름을 알려 준다 (Task 2).
4. ngspice가 실패했는데 출력 폴더에 예전 결과가 있다 → `ok: False`. 비어 있지 않은 출력 폴더는 실행 전에 거부 (Task 5).
5. 넷리스트가 비었거나 ERC 파일이 없다 → "통과"가 아니라 L1 실패 (Task 4).

---

### Task 1: 규칙과 계약 문서

**Files:**
- Modify: `rules/soft-rules.md` (회로·PCB 절)
- Create: `shared/contracts/sch.md`

**Interfaces:**
- Produces: 규칙 ID `SCH-S09`~`SCH-S16`, `PCB-S10`. 파일 형식 `block.yaml`, `blocks.yaml`, `passives.yaml`, `parts_needed.yaml` (아래 그대로).

- [ ] **Step 1: `rules/soft-rules.md` 수정**

SCH-S03을 바꾸고 아래를 추가한다 (문구 그대로):

```
- SCH-S03 수동소자 1608 기본(수리·손납땜). 배치가 안 되면 값 단위로 전체를 1005로 (10uF 이상·대전류 비드는 1608 이상 유지)
- SCH-S09 부품 종류 최소화: 같은 값은 보드에서 한 크기·한 품번. 정밀도가 필요 없는 자리는 이미 쓰는 값으로 맞춘다. 한 번만 쓰인 값은 사유 기록
- SCH-S10 시트: A4, 최상위는 블록 상자와 연결선만, 부품은 기능별 하위 시트. 신호 왼쪽→오른쪽, 전원 위·GND 아래, 직각 배선, 1.27mm 격자
- SCH-S11 넷 이름: MCU 쪽 `<MCU약칭>_<기능>`, 상대 쪽 `<IC>_<핀기능>`, 레일 `VDD_<부하>`, 전원 제어 `PWR_CTRL_<부하>`, 배터리 `+BAT`, USB `VBUS`
- SCH-S12 시트 사이는 계층 라벨, 시트 안에서 멀리 건너뛸 때만 글로벌 라벨, 레일은 전원 심볼
- SCH-S13 값 표기 `100nF`·`10K`·`33R`·`0R`, 미실장은 `N.C(원래 값)`. 부품 번호 `R C L D Q U J`, 비드 `B`, 마이크 `MIC`, 테스트 포인트 `TP-<시트약자><번호>`
- SCH-S14 심볼 핀 배치는 패키지 그대로 두고, 신호 흐름과 안 맞으면 회전으로 해결. 거울 반전 금지 (S06 보충, 사용자 결정 2026-12-14)
- SCH-S15 회로도에 설명 메모를 넣지 않는다. 설명은 보고서에
- SCH-S16 처음 만든 심볼은 데이터시트 핀 배치 그림·핀맵과 나란히 놓은 비교 그림을 만든다 (`scripts/sch_symbol_check.py`)
- PCB-S10 디커플링 캐패시터는 해당 전원 핀에 작은 값부터 가깝게, 블록의 부품은 한 덩어리로 배치
```

S10~S13은 끝에 "(에이전트 초안 2026-12-14, 실사용 피드백으로 수정)"을 붙인다.

- [ ] **Step 2: `shared/contracts/sch.md` 작성** — 아래 네 형식과 필드 설명.

```yaml
# shared/kicad/blocks/<name>/block.yaml
name: ldo_rail
purpose: 비드 + LDO + 출력 캐패시터 4개로 부하별 레일 하나를 만든다
vars: {NAME: 부하 이름 (넷 VDD_<NAME>, PWR_CTRL_<NAME>)}
size: [101.6, 45.72]        # 블록이 차지하는 폭·높이 mm (1.27 배수). 원점은 왼쪽 위
status: 신규                 # 신규 | 시뮬레이션됨 | 제작됨 | 결함
source: projects/interview-test/02-PCB/_temp/SPIKE-sch-ldo (2026-12-14)
parts: 9
```

```yaml
# <P>/02-PCB/_temp/<task_id>/blocks.yaml — 블록 장부 (보고서의 원천)
blocks:
  - id: pwr_esp32
    sheet: Power.kicad_sch
    block: ldo_rail            # 라이브러리 블록 이름, 새로 그렸으면 null
    at: [50.8, 76.2]
    vars: {NAME: ESP32}
    refs: [U1, B1, C1, C2, C3, C4, C5, R1, TP-P1]
    purpose: ESP32 모듈용 3.3V 레일
    basis: [{claim: "CIN·COUT 1uF 이상", source: "TLV75533 SBVS320D p.3"}]
    verify:
      - {method: spice | typical | calc | none, result: pass | fail | 모델 없음, files: [], note: ""}
    deviations: [{rule: SCH-S02, reason: ""}]
```

```yaml
# passives.yaml — 자동 선택한 범용 소자
- {value: 100nF, size: "0603", mpn: "", lcsc: "", rating: "16V X7R", source_url: "", checked: 2026-12-14, used: 12}
# parts_needed.yaml — 승인이 필요한 부품 조건
- {class: load_switch, placeholder: "TBD-load_switch", refs: [U4], conditions: {vin: "5V", iout: "1A"}, reason: ""}
```

- [ ] **Step 3: 전체 시험이 그대로인지 확인**

Run: `python scripts/test_bus.py`
Expected: 기존과 같은 개수 통과 (규칙 ID를 읽는 검사가 깨지지 않음)

- [ ] **Step 4: Commit** — `git add rules/soft-rules.md shared/contracts/sch.md && git commit -m "sch-pcb: 회로도 스타일 규칙 SCH-S09~S16·PCB-S10, 결과 계약"`

---

### Task 2: `sch_block.py` — 블록 찍기

**Files:**
- Create: `scripts/sch_block.py`
- Create: `scripts/fixtures/sch/blk_rc.kicad_sch` (저항 1 + 캐패시터 1 + 라벨 `SIG_{NAME}` + 전원 GND, 원점 (0,0) 기준), `scripts/fixtures/sch/root.kicad_sch`(시트 `Power` 하나), `scripts/fixtures/sch/Power.kicad_sch`(빈 시트)
- Test: `scripts/test_sch_block.py`

**Interfaces:**
- Produces:
  - `items(text: str) -> list[tuple[str, int, int]]` — 최상위 `(kicad_sch …)`의 직계 자식마다 `(태그, 시작, 끝)`. 문자열 안의 괄호는 세지 않는다.
  - `sheet_path(root_sch: Path, sheet_file: str) -> str` — `"/<root uuid>/<sheet uuid>"`
  - `used_refs(project_dir: Path) -> set[str]` — 폴더의 모든 `.kicad_sch`에서 쓰인 부품 번호(`#`로 시작하는 것 제외)
  - `stamp(block_sch: Path, target_sch: Path, root_sch: Path, at: tuple[float, float], subs: dict[str, str], size: tuple[float, float] | None = None) -> dict` — 반환 `{"refs": {옛: 새}, "added": int, "bbox": [x0, y0, x1, y1]}`
  - `class BlockError(Exception)`
  - CLI: `python scripts/sch_block.py stamp --block <이름|경로> --target <sch> --root <root sch> --at X,Y --set K=V …` / `list` / `register --from <sch> --name <이름> --purpose <글>` (출력은 JSON 한 줄)
  - `BLOCKS = Path("shared/kicad/blocks")`

`stamp`가 하는 일 (서명과 시험만으로 정해지지 않는 부분):
1. 블록 파일에서 `lib_symbols` 안의 심볼 정의와, 최상위의 `symbol`·`wire`·`junction`·`label`·`global_label`·`hierarchical_label`·`no_connect` 항목을 원문 그대로 잘라 낸다.
2. 잘라 낸 글자에서 `{KEY}`를 `subs`로 바꾼다. 남은 `{…}`가 있으면 `BlockError("변수 없음: KEY")`.
3. 좌표 이동: `(at X Y`, `(xy X Y)`의 X·Y에 `at`을 더한다. 단 `lib_symbols` 정의와 `(property … (at …))`의 좌표 중 심볼 정의 안의 것은 옮기지 않는다(배치된 심볼의 property 좌표는 절대 좌표라 옮긴다).
4. `(uuid …)`는 전부 새 `uuid.uuid4()`로 바꾼다.
5. 부품 번호: 접두어는 `^(.*?)(\d+)$`의 앞부분. 접두어마다 `used_refs`에 없는 가장 작은 번호부터 블록 안 순서대로 매긴다. `(property "Reference" "…")`와 `(instances … (reference "…"))` 둘 다 바꾼다. `#PWR`류는 `#PWR0<n>` 같은 방식으로 겹치지 않게만.
6. `(instances (project "<이름>" (path "<경로>" …)))`의 프로젝트 이름은 `root_sch.stem`, 경로는 `sheet_path(...)`로 바꾼다.
7. 대상 파일: `lib_symbols`에 없는 심볼 정의만 추가하고, 항목들은 `(sheet_instances` 앞(없으면 마지막 `)` 앞)에 넣는다.

- [ ] **Step 1: 실패하는 시험 작성** (`scripts/test_sch_block.py`, 대상 파일은 `tempfile`에 복사해서 쓴다)

```python
def test_items_ignores_parens_in_strings(self):
    tags = [t for t, _, _ in sb.items('(kicad_sch (paper "A(4") (wire (pts (xy 0 0))))')]
    self.assertEqual(tags, ["paper", "wire"])

def test_stamp_moves_substitutes_and_renumbers(self):
    r = sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "ESP32"})
    t = self.power.read_text(encoding="utf-8")
    self.assertEqual(r["refs"], {"R1": "R1", "C1": "C1"})
    self.assertIn('(label "SIG_ESP32"', t)
    self.assertNotIn("{NAME}", t)
    self.assertIn(sb.sheet_path(self.root, "Power.kicad_sch"), t)

def test_second_stamp_gets_next_refs_and_new_uuids(self):
    sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
    r = sb.stamp(BLK, self.power, self.root, (50.8, 127.0), {"NAME": "B"})
    self.assertEqual(r["refs"], {"R1": "R2", "C1": "C2"})
    uu = re.findall(r"\(uuid \"?([0-9a-f-]{36})", self.power.read_text(encoding="utf-8"))
    self.assertEqual(len(uu), len(set(uu)))

def test_missing_var_writes_nothing(self):            # Review Focus 3
    before = self.power.read_bytes()
    with self.assertRaisesRegex(sb.BlockError, "NAME"):
        sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {})
    self.assertEqual(self.power.read_bytes(), before)

def test_off_grid_rejected(self):
    with self.assertRaisesRegex(sb.BlockError, "격자"):
        sb.stamp(BLK, self.power, self.root, (50.0, 76.2), {"NAME": "A"})

def test_overlap_rejected(self):                       # Review Focus 2
    sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
    before = self.power.read_bytes()
    with self.assertRaisesRegex(sb.BlockError, "겹침"):
        sb.stamp(BLK, self.power, self.root, (53.34, 76.2), {"NAME": "B"})
    self.assertEqual(self.power.read_bytes(), before)

def test_locked_project_rejected(self):                # Review Focus 1
    (self.power.parent / "~Power.kicad_sch.lck").write_text("x")
    with self.assertRaisesRegex(sb.BlockError, "열려"):
        sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})

@unittest.skipUnless(sb.KICAD_CLI.exists(), "kicad-cli 없음")
def test_netlist_after_two_stamps(self):
    sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
    sb.stamp(BLK, self.power, self.root, (50.8, 127.0), {"NAME": "B"})
    xml = export_netlist(self.root)                     # kicad-cli sch export netlist --format kicadxml
    self.assertIn("SIG_A", xml); self.assertIn("SIG_B", xml)
    self.assertEqual(xml.count("<comp "), 4)
```

겹침 판정: 블록 영역 = `at`부터 `size`(인자 없으면 블록 항목 좌표의 최소·최대)까지의 사각형. 대상 시트의 기존 항목 좌표가 그 안에 하나라도 있으면 겹침.

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest scripts.test_sch_block` / Expected: `ModuleNotFoundError: scripts.sch_block`
- [ ] **Step 3: 고정 파일 만들기** — KiCad 10에서 저장한 형식 그대로여야 한다. `projects/interview-test/02-PCB/_temp/SPIKE-sch-ldo/`의 `spike_ldo.kicad_sch`·`Power.kicad_sch`를 복사해 줄여 만든다(R1, C1, 라벨, GND만 남기고 좌표를 원점 근처로).
- [ ] **Step 4: `scripts/sch_block.py` 구현** — 위 Interfaces와 1~7.
- [ ] **Step 5: 통과 확인** — Run: `python -m unittest scripts.test_sch_block -v` / Expected: 8개 통과 (kicad-cli 없으면 1개 skip)
- [ ] **Step 6: Commit** — `git add scripts/sch_block.py scripts/test_sch_block.py scripts/fixtures/sch && git commit -m "sch_block: 블록을 회로도 시트에 찍기 (좌표 이동·변수 치환·번호 매김)"`

---

### Task 3: 전원 심볼 라이브러리와 첫 블록 `ldo_rail`

**Files:**
- Modify: `scripts/sch_block.py` (`power_symbol`, `register`)
- Create: `shared/kicad/hw_power.kicad_sym`, `shared/kicad/hw.kicad_sym`(시험에서 만든 `TLV75533PDQN` 심볼 복사), `shared/kicad/blocks/ldo_rail/ldo_rail.kicad_sch`, `shared/kicad/blocks/ldo_rail/block.yaml`
- Test: `scripts/test_sch_block.py` (추가)

**Interfaces:**
- Consumes: Task 2의 `stamp`, `items`, `BlockError`
- Produces:
  - `power_symbol(name: str, lib: Path = Path("shared/kicad/hw_power.kicad_sym")) -> str` — 라이브러리에 `name` 전원 심볼이 없으면 추가하고 `"hw_power:<name>"`을 돌려준다. KiCad 표준 `power.kicad_sym`의 `VDD` 심볼 원문을 복사해 이름·Value만 바꾼다.
  - `register(src_sch: Path, name: str, purpose: str, vars: dict[str, str]) -> Path` — 블록 폴더를 만들고 좌표를 왼쪽 위가 (0,0)이 되게 옮겨 저장, `block.yaml`(`status: 신규`, `size`는 1.27 배수로 올림) 작성.
  - 블록 `ldo_rail` 변수: `NAME`. 넷 `VDD`(입력), `VDD_{NAME}`(출력, 전원 심볼 `hw_power:VDD_{NAME}`), `PWR_CTRL_{NAME}`(계층 라벨).

- [ ] **Step 1: 실패하는 시험 추가**

```python
def test_power_symbol_added_once(self):
    lib = self.tmp / "hw_power.kicad_sym"; lib.write_text('(kicad_symbol_lib (version 20251024) (generator "hw"))\n')
    self.assertEqual(sb.power_symbol("VDD_ESP32", lib), "hw_power:VDD_ESP32")
    sb.power_symbol("VDD_ESP32", lib)
    self.assertEqual(lib.read_text(encoding="utf-8").count('(symbol "VDD_ESP32"'), 1)

def test_register_normalizes_origin(self):
    p = sb.register(self.power_with_block_at_50_76, "t_blk", "시험", {"NAME": "부하"})
    y = yaml.safe_load((p / "block.yaml").read_text(encoding="utf-8"))
    self.assertEqual(y["status"], "신규")
    self.assertEqual(y["size"][0] % 1.27, 0)

@unittest.skipUnless(sb.KICAD_CLI.exists(), "kicad-cli 없음")
def test_ldo_rail_block_netlist(self):
    sb.stamp(sb.BLOCKS / "ldo_rail", self.power, self.root, (50.8, 76.2), {"NAME": "ESP32"})
    nets = netlist_nets(self.root)                       # {넷 이름: {(ref, pin)}}
    self.assertEqual(nets["VDD_ESP32"] >= {("U1", "1"), ("C2", "1"), ("C3", "1"), ("C4", "1"), ("C5", "1")}, True)
    self.assertIn(("U1", "3"), nets["/Power/PWR_CTRL_ESP32"])
    self.assertEqual({r for r, _ in nets["GND"] if r == "U1"}, {"U1"})
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest scripts.test_sch_block`
- [ ] **Step 3: `power_symbol`, `register` 구현**
- [ ] **Step 4: `ldo_rail` 블록 만들기** — `SPIKE-sch-ldo/Power.kicad_sch`를 복사해 ① 글로벌 라벨 `VDD_ESP32`를 `hw_power:VDD_{NAME}` 전원 심볼로 교체, ② `ESP32`를 `{NAME}`으로, ③ 심볼 라이브러리 이름 `spike_ldo:` → `hw:`, ④ `register`로 등록. `block.yaml`의 `source`에 시험 폴더와 날짜를 적는다.
- [ ] **Step 5: 통과 확인** — Run: `python -m unittest scripts.test_sch_block -v`
- [ ] **Step 6: 눈으로 확인** — 시험 프로젝트에 두 번 찍고 `kicad-cli sch export pdf`로 뽑아 겹침·꼬임이 없는지 그림을 직접 본다. 그림을 커밋 메시지 대신 작업 기록에 남긴다.
- [ ] **Step 7: Commit** — `git add scripts shared/kicad && git commit -m "sch_block: 전원 심볼 라이브러리, 블록 등록, 첫 블록 ldo_rail"`

---

### Task 4: `sch_check.py` — 회로도 규칙 검사

**Files:**
- Create: `scripts/sch_check.py`
- Test: `scripts/test_sch_check.py`

**Interfaces:**
- Produces:
  - `export(root_sch: Path, out_dir: Path) -> tuple[Path, Path]` — `kicad-cli sch export netlist --format kicadxml`과 `kicad-cli sch erc --format json --severity-all`을 돌려 `(netlist.xml, erc.json)` 경로를 돌려준다.
  - `load_netlist(xml: Path) -> dict` — `{"parts": {ref: {"value": str, "footprint": str, "lib": str}}, "nets": {이름: [(ref, pin)]}}`
  - `evaluate(net: dict, erc: dict | None, approved: set[str], passives: list[dict] = (), rails: dict[str, float] = {}) -> dict` — `{"pass": bool, "items": [{"rule": str, "status": "L1" | "L2" | "info", "msg": str, "refs": [str]}]}` (`mech_check.evaluate`와 같은 모양). `pass`는 L1·L2가 하나도 없을 때만 True.
  - CLI: `python scripts/sch_check.py <root.kicad_sch> --approved <specs 폴더> [--passives passives.yaml] [--spec spec.yaml] -o <결과.json>` — 종료 코드 0 통과 / 1 실패.

판정 규칙:

| rule | 조건 | status |
|---|---|---|
| `ERC` | `erc`가 None이거나 오류(severity error) 1건 이상 | L1 |
| `NET` | `parts`가 비어 있음 | L1 |
| `FP` | 풋프린트가 빈 부품 | L1 |
| `SCH-S08` | 접두어가 `U J L MIC D`인데 값이 `approved`에 없음. `D`·`Q`는 `passives`의 mpn에 있으면 통과. 값이 `TBD-`로 시작하면 status `info`("승인 대기") | L2 |
| `SCH-S02` | 이름이 `VDD_`로 시작하거나 `VBUS`·`+BAT`인 넷에 붙은 `C` 부품이 3개 미만 (`N.C` 값 제외) | L2 |
| `SCH-S09` | 같은 (접두어, 값)인데 풋프린트가 2종 이상 | L2 |
| `SCH-S09` | 한 번만 쓰인 (접두어, 값) — `R`·`C`만 | info |
| `SCH-S13` | 값이 `R: ^\d+(\.\d+)?[RKM]$`, `C: ^\d+(\.\d+)?[pnu]F$`, `^N\.C(\(.+\))?$`, `^TBD-` 중 어느 것도 아님 / 접두어가 허용 목록 밖 | L2 |
| `RATING` | `rails[넷]`이 있고 그 넷의 캐패시터 값·크기가 `passives`에 있는데 정격 전압 < 레일 × 2 | L2 |

`approved`는 `<P>/02-PCB/05-Datasheet/specs/*.yaml`의 `mpn`·`order_mpn` 모음. 정격 전압은 `passives[].rating`의 첫 `(\d+(\.\d+)?)V`.

- [ ] **Step 1: 실패하는 시험 작성**

```python
def net(parts, nets): return {"parts": parts, "nets": nets}
P = lambda v, fp="Capacitor_SMD:C_0603_1608Metric": {"value": v, "footprint": fp, "lib": "Device"}
OK_ERC = {"sheets": []}

def test_missing_erc_is_L1(self):                      # Review Focus 5
    r = sc.evaluate(net({"R1": P("10K")}, {}), None, set())
    self.assertFalse(r["pass"]); self.assertEqual(by(r, "ERC")[0]["status"], "L1")

def test_empty_netlist_is_L1(self):                    # Review Focus 5
    self.assertEqual(by(sc.evaluate(net({}, {}), OK_ERC, set()), "NET")[0]["status"], "L1")

def test_rail_needs_three_caps(self):
    n = net({"C1": P("10uF"), "C2": P("100nF"), "C3": P("N.C(1nF)")},
            {"VDD_ESP32": [("C1", "1"), ("C2", "1"), ("C3", "1")]})
    self.assertEqual(by(sc.evaluate(n, OK_ERC, set()), "SCH-S02")[0]["refs"], ["VDD_ESP32"])

def test_same_value_two_sizes_fails(self):
    n = net({"R1": P("10K", "Resistor_SMD:R_0603_1608Metric"), "R2": P("10K", "Resistor_SMD:R_0402_1005Metric")}, {})
    self.assertEqual(by(sc.evaluate(n, OK_ERC, set()), "SCH-S09")[0]["status"], "L2")

def test_unapproved_ic_fails_and_tbd_is_info(self):
    n = net({"U1": P("XYZ123", "x:y"), "U2": P("TBD-load_switch", "x:y")}, {})
    it = by(sc.evaluate(n, OK_ERC, {"TLV75533PDQNR"}), "SCH-S08")
    self.assertEqual({(i["refs"][0], i["status"]) for i in it}, {("U1", "L2"), ("U2", "info")})

def test_value_format(self):
    n = net({"R1": P("10k"), "C1": P("0.1uF"), "R2": P("33R")}, {})
    self.assertEqual([i["refs"] for i in by(sc.evaluate(n, OK_ERC, set()), "SCH-S13")], [["R1"]])

def test_cap_rating_margin(self):
    n = net({"C1": P("10uF"), "C2": P("100nF"), "C3": P("1nF")}, {"VBUS": [("C1", "1"), ("C2", "1"), ("C3", "1")]})
    pas = [{"value": "10uF", "size": "0603", "rating": "6.3V X5R"}]
    self.assertEqual(by(sc.evaluate(n, OK_ERC, set(), pas, {"VBUS": 5.0}), "RATING")[0]["refs"], ["C1"])

def test_clean_passes(self): ...   # 위 조건을 모두 만족하는 회로 → pass True, L1·L2 없음
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest scripts.test_sch_check`
- [ ] **Step 3: `scripts/sch_check.py` 구현** — XML은 `xml.etree.ElementTree`. `0.1uF`는 형식상 허용(정규식 통과)이고 통합은 S09가 본다.
- [ ] **Step 4: 통과 확인** — Run: `python -m unittest scripts.test_sch_check -v`
- [ ] **Step 5: 실제 파일로 확인** — Run: `python scripts/sch_check.py "<주 체크아웃>/projects/interview-test/02-PCB/_temp/SPIKE-sch-ldo/spike_ldo.kicad_sch" --approved "<주 체크아웃>/projects/interview-test/02-PCB/05-Datasheet/specs" -o <임시>/check.json` / Expected: 종료 코드 1, `ERC` L1(전원 구동원 등 4건)이 보이고 `SCH-S08`은 통과.
- [ ] **Step 6: Commit** — `git add scripts/sch_check.py scripts/test_sch_check.py && git commit -m "sch_check: 넷리스트·ERC 규칙 검사 (S02·S08·S09·S13·정격)"`

---

### Task 5: `spice_run.py` — ngspice 실행기와 모델 등록

**Files:**
- Create: `scripts/spice_run.py`, `shared/spice/README.md`(등록 형식 설명)
- Test: `scripts/test_spice_run.py`

**Interfaces:**
- Produces:
  - `run(deck: Path, out_dir: Path, cmd: list[str] | None = None, timeout: int = 600) -> dict` — `{"ok": bool, "errors": [str], "log": str, "outputs": [str], "seconds": float}`. `cmd` 기본값은 `[NGSPICE, "-b", "-o", <out_dir>/run.log, <deck>]`, 작업 디렉터리는 `out_dir`.
  - `register_model(mpn: str, model_file: Path, url: str, official: bool, spiceinit: str = "", root: Path = Path("shared/spice")) -> Path` — `<root>/<mpn>/`에 모델을 복사하고 `source.yaml`(`mpn, file, url, official, fetched(오늘), spiceinit, check: null`)을 쓴다.
  - `find_model(mpn: str, root: Path = Path("shared/spice")) -> dict | None` — `source.yaml` 내용 + `path`.
  - CLI: `python scripts/spice_run.py run <deck> -o <out_dir>` / `register …` / `find <mpn>` (JSON 한 줄, 실패면 종료 코드 1)

`run` 규칙: `out_dir`가 있고 비어 있지 않으면 실행하지 않고 `ok False`, 오류 `"출력 폴더가 비어 있지 않음"`. `ok`는 ① 종료 코드 0, ② 로그에 `(?i)\b(error|singular matrix|timestep too small|no such|unknown subckt)\b`가 없음, ③ `out_dir`에 로그 말고 파일이 하나 이상 있고 모두 시작 시각 이후에 만들어짐 — 셋 다 만족할 때만 True. 모델의 `spiceinit`이 있으면 호출자가 `out_dir/.spiceinit`에 써 둔다(덱이 든 폴더가 아님).

- [ ] **Step 1: 실패하는 시험 작성** — 가짜 ngspice는 `[sys.executable, "-c", "<파이썬 한 줄>"]`로 준다.

```python
def test_success(self):
    r = sr.run(self.deck, self.out, cmd=py("open('v.csv','w').write('1'); open('run.log','w').write('done')"))
    self.assertTrue(r["ok"]); self.assertEqual([Path(p).name for p in r["outputs"]], ["v.csv"])

def test_nonempty_out_dir_refused(self):               # Review Focus 4
    self.out.mkdir(); (self.out / "old.csv").write_text("x")
    r = sr.run(self.deck, self.out, cmd=py("pass"))
    self.assertFalse(r["ok"]); self.assertIn("비어 있지 않음", r["errors"][0])

def test_error_in_log_fails_even_with_exit_0(self):
    r = sr.run(self.deck, self.out, cmd=py("open('v.csv','w').write('1'); open('run.log','w').write('Error: unknown subckt: x1')"))
    self.assertFalse(r["ok"])

def test_no_output_fails(self):
    self.assertFalse(sr.run(self.deck, self.out, cmd=py("open('run.log','w').write('ok')"))["ok"])

def test_nonzero_exit_fails(self):
    self.assertFalse(sr.run(self.deck, self.out, cmd=py("import sys; sys.exit(3)"))["ok"])

def test_register_and_find(self):
    sr.register_model("TLV9042", self.lib_file, "https://www.ti.com/x", True, "set ngbehavior=ps", root=self.root)
    m = sr.find_model("TLV9042", root=self.root)
    self.assertEqual((m["official"], m["spiceinit"]), (True, "set ngbehavior=ps"))
    self.assertIsNone(sr.find_model("NOPE", root=self.root))

@unittest.skipUnless(Path(sr.NGSPICE).exists(), "ngspice 없음")
def test_real_rc_divider(self):   # 10V, 10K/10K → out 5V. 덱이 wrdata로 out.csv를 쓴다. 값 4.99~5.01
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest scripts.test_spice_run`
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — Run: `python -m unittest scripts.test_spice_run -v`
- [ ] **Step 5: TI TLV9042 모델 등록** — 사용자 기존 검증 폴더의 `tlv9042.lib`를 **복사**해 등록한다(원본은 건드리지 않음): `python scripts/spice_run.py register --mpn TLV9042 --file "C:/Users/Jacker_Desk/Desktop/Project/02-0. Node/02. ver2.0/01. PCB/02. Project/node_ver2.0/sim/sound_trigger/tlv9042.lib" --url <TI 제품 페이지의 모델 URL을 찾아 넣는다, 못 찾으면 등록하지 않고 보고> --official --spiceinit "set ngbehavior=ps"`
- [ ] **Step 6: Commit** — `git add scripts/spice_run.py scripts/test_spice_run.py shared/spice && git commit -m "spice_run: ngspice 실행기(이전 결과 오인 방지)와 모델 등록"`

---

### Task 6: `sch_symbol_check.py` — 새 심볼 비교 그림 (SCH-S16)

**Files:**
- Create: `scripts/sch_symbol_check.py`
- Test: `scripts/test_sch_symbol_check.py`

**Interfaces:**
- Produces:
  - `make(mpn: str, datasheet: Path, page: int, fig_rect: tuple[float, float, float, float], table_rect: tuple | None, symlib: Path, symbol: str, out: Path, placed_pdf: Path | None = None, placed_page: int = 1, placed_rect: tuple | None = None, rotation: int = 0, source: str = "") -> Path`
  - CLI: `python scripts/sch_symbol_check.py --mpn … --datasheet … --page 3 --fig 55,95,305,230 --table 55,392,560,590 --symlib … --symbol … -o shared/kicad/symbol_check/<mpn>.png [--placed-pdf … --placed-page 2 --placed-rect … --rotation 180] --source "SBVS320D p.3 Figure 4-1"`
- 사각형은 PDF 포인트(왼쪽 위 원점), 쪽 번호는 1부터.

그림 구성(고정): 왼쪽 폭 900px에 ① 제목 `① 데이터시트 (<source>)`, 핀 배치 그림, 핀 표. 회색 세로선. 오른쪽 폭 440px에 `② 만든 심볼 (라이브러리 원본)`(`kicad-cli sym export svg` → PyMuPDF로 렌더), 있으면 `③ 회로도에 놓은 모습 (<rotation>도 회전)`. 글꼴 `C:/Windows/Fonts/malgunbd.ttf` 26pt. 2026-12-14에 손으로 만든 예시와 같은 모양: `projects/interview-test/02-PCB/_temp/SPIKE-sch-ldo/symbol_compare_TLV75533PDQNR.png`.

- [ ] **Step 1: 실패하는 시험 작성**

```python
@unittest.skipUnless(KICAD_CLI.exists() and DS.exists(), "kicad-cli 또는 데이터시트 없음")
def test_makes_side_by_side_image(self):
    out = ssc.make("TLV75533PDQNR", DS, 3, (55, 95, 305, 230), (55, 392, 560, 590),
                   Path("shared/kicad/hw.kicad_sym"), "TLV75533PDQN", self.tmp / "a.png", source="SBVS320D p.3")
    w, h = Image.open(out).size
    self.assertGreater(w, 1300); self.assertGreater(h, 600)

def test_unknown_symbol_raises(self):
    with self.assertRaisesRegex(ValueError, "심볼 없음"):
        ssc.make("X", DS, 3, (0, 0, 10, 10), None, Path("shared/kicad/hw.kicad_sym"), "NOPE", self.tmp / "b.png")
```

`DS`는 주 체크아웃의 `projects/interview-test/02-PCB/05-Datasheet/TLV75533PDQNR/LDO_TexasInstruments_TLV75533PDQNR.pdf`.

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest scripts.test_sch_symbol_check`
- [ ] **Step 3: 구현** — `import pymupdf` (옛 이름 `fitz`는 경고가 난다).
- [ ] **Step 4: 통과 확인 + 그림을 직접 열어 예시와 비교**
- [ ] **Step 5: `shared/kicad/symbol_check/TLV75533PDQNR.png` 생성·커밋** — `git add scripts/sch_symbol_check.py scripts/test_sch_symbol_check.py shared/kicad/symbol_check && git commit -m "sch_symbol_check: 새 심볼과 데이터시트 핀 배치·핀맵 비교 그림 (SCH-S16)"`

---

### Task 7: 에이전트 정의와 게시판 등록

**Files:**
- Create: `.claude/agents/sch-pcb.md`, `shared/bus/mcp/sch-pcb.json`
- Modify: `shared/bus/agents.yaml`, `shared/bus/topics.yaml`, `shared/bus/bus.md`, `README.md`, `docs/HANDOFF.md`
- Test: `scripts/test_bus.py` (추가)

**Interfaces:**
- Consumes: Task 2~6의 CLI 전부.
- Produces: 주제 `sch.netlist`(needs `[spec, interface]` 그대로), `sch.revise`(owner sch-pcb, needs `[netlist]`). 결과 산출물 type: `kicad_sch`, `kicad_netlist`, `sch_check_json`, `blocks_yaml`.

- [ ] **Step 1: 실패하는 시험 추가** (`test_bus.py`, 등록부 검사 묶음에)

```python
def test_sch_pcb_agent_registered(self):
    ag = yaml.safe_load(Path("shared/bus/agents.yaml").read_text(encoding="utf-8"))["agents"]["sch-pcb"]
    mcp = json.loads(Path(ag["mcp_config"]).read_text(encoding="utf-8"))
    self.assertEqual(list(mcp["mcpServers"]), ["kicad"])
    self.assertIn("Bash(python scripts/sch_block.py:*)", ag["allowed_tools"])
    self.assertTrue(Path(".claude/agents/sch-pcb.md").exists())
    self.assertEqual(self.reg["topics"]["sch.revise"]["owner"], "sch-pcb")
```

- [ ] **Step 2: 실패 확인** — Run: `python scripts/test_bus.py`
- [ ] **Step 3: `shared/bus/mcp/sch-pcb.json`**

```json
{"mcpServers": {"kicad": {"type": "stdio", "command": "C:\\Program Files\\nodejs\\node.exe", "args": ["C:\\Users\\Jacker_Desk\\tools\\KiCAD-MCP-Server"]}}}
```

- [ ] **Step 4: `agents.yaml`의 sch-pcb** — `mcp_config: "shared/bus/mcp/sch-pcb.json"`, `tools: [Read, Write, Edit, Grep, Glob, Bash]`, `allowed_tools`: `mcp__kicad`, `Bash(python scripts/sch_block.py:*)`, `Bash(python scripts/sch_check.py:*)`, `Bash(python scripts/spice_run.py:*)`, `Bash(python scripts/sch_symbol_check.py:*)`, `Bash(python scripts/ds_figure.py:*)`, `Bash(python scripts/backup.py:*)`, `Bash("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe":*)`. 파일 머리의 "sch-pcb: 에이전트를 만들 때…" 주석은 지운다.
- [ ] **Step 5: `.claude/agents/sch-pcb.md` 작성** — `mech.md`와 같은 틀(머리말 `name`·`description`·`tools`). 본문에 들어갈 것, 이 순서로:
  1. 먼저 읽을 것: 요청 파일, `shared/contracts/sch.md`, `rules/soft-rules.md`의 SCH·PCB 절, 승인 부품의 `specs/<mpn>.yaml`(데이터시트 PDF는 필요한 쪽만).
  2. 원칙: KiCad 파일이 원본, 수정 전 `backup.py`, 잠금 파일이 있으면 `blocked`, 사용자 기존 프로젝트 폴더에 쓰지 않음, 수치·핀은 출처(쪽 번호)와 함께, 추측 금지.
  3. `sch.netlist` 절차: 스펙 6.2의 1~8과 10 (9의 일괄 승인은 다음 계획 — 지금은 `parts_needed.yaml`을 쓰고 `TBD-` 임시 심볼을 둔 채 `done`).
  4. 도구 쓰는 법: 블록은 `sch_block.py stamp`가 먼저, 없는 블록만 MCP로 그린 뒤 `register`. MCP로 부품을 넣은 뒤에는 `list_schematic_components`로 개수 확인. `search_symbols`가 타임아웃이면 `shared/kicad/*.kicad_sym`과 `C:/Program Files/KiCad/10.0/share/kicad/symbols/`를 Grep. 전원 레일 심볼은 `sch_block.py power`. 새 심볼은 `sch_symbol_check.py`로 비교 그림.
  5. 검사: MCP 가독성 검사 0건 → `sch_check.py`. 실패하면 고치고 다시, 3회까지. 그 뒤에도 실패면 `failed`가 아니라 실패 항목을 결과에 그대로 싣는다.
  6. 검증: `spice_run.py find` → 없으면 제조사 공식 사이트에서 찾아 `register` → `run`. 결과는 `blocks.yaml`의 `verify`에. `ok`가 False인 실행의 수치는 쓰지 않는다.
  7. 결과 JSON(`schemas/agent-result.schema.json`)과 산출물 type 목록.
- [ ] **Step 6: `topics.yaml`에 `sch.revise` 추가, `bus.md`·`README.md`에 sch-pcb 줄과 시험 명령 4개 추가, `HANDOFF.md` 4·5장 갱신**
- [ ] **Step 7: 전체 시험** — Run: `python scripts/test_bus.py && python -m unittest scripts.test_sch_block scripts.test_sch_check scripts.test_spice_run scripts.test_sch_symbol_check` / Expected: 전부 통과
- [ ] **Step 8: Commit** — `git commit -m "sch-pcb 에이전트 정의, 게시판 등록 (kicad MCP 하나)"`

---

### Task 8: 실사용 시험 1 — interview-test Power 시트 (사용자 비용 승인 필요)

**Files:**
- Create: `docs/evaluations/2026-12-XX_sch-pcb-run.md`
- 프로젝트 산출물: 주 체크아웃 `projects/interview-test/02-PCB/04-Project/interview-test/`, `02-PCB/_temp/<req_id>/`

**Interfaces:**
- Consumes: Task 7의 에이전트. `python scripts/bus.py post --project interview-test --topic sch.netlist …`, `bus.py run --agents sch-pcb`.

- [ ] **Step 1: 사용자에게 예상 비용을 알리고 승인받는다.** 근거: 도구 시험에서 블록 하나를 MCP로 그리는 데 약 20만 토큰. Power 시트는 새 블록 3~4개(전원 차단, USB-C 입력, 충전, 배터리 입력) + `ldo_rail` 찍기 2~3회. 승인 없이는 진행하지 않는다.
- [ ] **Step 2: 수정 전 백업** — `python scripts/backup.py`로 `02-PCB/01-Backup/YYMMDD_PCB.zip` (04-Project가 비어 있어도 규칙대로).
- [ ] **Step 3: 요청 올리고 실행** — goal: "interview-test의 Power 시트만 그린다. 범위: USB-C 입력, 충전(BQ25185), 배터리 커넥터, 레일(TLV75533 등 승인된 LDO), 부하별 전원 차단. 다른 시트는 계층 라벨만 낸다."
- [ ] **Step 4: 결과 확인 (직접 본다, 에이전트 보고를 믿지 않는다)**
  - `kicad-cli sch export pdf`로 뽑은 그림: 겹침·꼬인 선 없음, 블록 경계가 보임, 메모 없음.
  - `sch_check.py` 결과: `SCH-S08`의 L2는 `parts_needed.yaml`에 적힌 `TBD-`뿐. `ERC` 오류는 다른 시트가 없어서 생기는 것(계층 핀 미연결)만 남고 사유가 적혀 있음.
  - `blocks.yaml`: 블록마다 `purpose`·`basis`(쪽 번호)·`verify`가 있고, `verify.result`가 `pass`인 것은 `sim/<블록>/run.log`가 실제로 있음.
  - 새로 등록된 블록·심볼·SPICE 모델이 `shared/`에 있고, 새 심볼마다 비교 그림이 있음.
- [ ] **Step 5: 미정 항목 확인** — KiCad 앱을 끈 상태에서 한 번 더 실행해 MCP가 도는지 본다(스펙 14장 첫 항목). 결과를 기록.
- [ ] **Step 6: `docs/evaluations/…_sch-pcb-run.md` 작성** — 비용, 시간, MCP 호출 수, 도구 부족·오류, 고친 것, 사용자에게 보여 줄 그림. HANDOFF 갱신.
- [ ] **Step 7: 사용자에게 그림과 함께 보고** — 회로도 그림, 심볼 비교 그림, 검사표. 피드백은 블록 파일·규칙에 반영한다.
- [ ] **Step 8: Commit** — `git add docs shared && git commit -m "sch-pcb 실사용 시험 1: interview-test Power 시트"`

---

## 이 계획에 없는 것 (다음 계획)

- 보고서 HTML(`sch_report.py`), `codex.sch_review`, 부품 일괄 승인 묶음, 심볼 핀 배치 Codex 대조, 저항 소비 전력 검사 → 1차-B
- 배치(`place_check.py`, `pcb.place`), PCB STEP, `mech.fit` 연결 → 1차-C
