# PCB 아트워크 에이전트(`pcb`) 설계 — 첫 판: 배치

- 날짜: 2026-12-17, 브랜치 `pcb-core`
- 앞선 설계: `2026-12-15-sch-pcb-4split-design.md`(4분할). 이 문서는 그 10장 3번(`pcb` 배치와 재배정 제안)의 상세다. 거기서 정한 것(파일 소유, KiCad 묶음, 하위 요청 흐름, 백업 시점)은 그대로 따른다.
- 상태: 사용자 검토 전

## 1. 인터뷰로 정한 것 (사용자 2026-12-17)

| # | 질문 | 결정 |
|---|---|---|
| D1 | 첫 판 범위 | **배치까지.** 배치 → 핀 재배정 제안 → PCB STEP → `mech.fit`. 배선은 하지 않는다 |
| D2 | 배선 가능 판정 | **간격 + 연결선 지표.** 시험 자동 배선은 하지 않는다 |
| D3 | 기준값 출처 | **일반 기준으로 시작**, 첫 배치 결과의 피드백으로 고친다. 기존 보드 측정은 하지 않는다 |
| D4 | 배치 단위 | **블록 단위 2단계.** 블록 덩어리를 만들고, 덩어리를 보드에 놓는다. 블록 배치 라이브러리는 만들지 않는다 |

## 2. 하는 일과 하지 않는 일

**한다**
1. 넷리스트의 부품을 `.kicad_pcb`에 올린다(풋프린트·넷).
2. 기구가 정한 부품은 `interface.yaml` 좌표 그대로 놓고 잠근다.
3. 블록마다 덩어리를 만든다: IC를 중심으로 `blocks.yaml`의 `place_near` 쌍을 붙인다.
4. 덩어리를 PCB-S09 순서(기구 고정 → MCU → 전원 → 나머지)로 놓는다.
5. 검사 도구로 판정하고, 통과할 때까지 고친다.
6. MCU 핀 재배정 제안을 `sch.revise` 하위 요청으로 올린다(후보 안에서만).
7. 확정되면 PCB STEP과 `pinmap`을 내고 `mech.fit`을 올린다.

**하지 않는다**: 배선, GND Pour, DRC 판정(`pcb-verify` 몫, 다음 판), 회로도 수정, 부품 변경(필요하면 사용자에게 묻는다).

**실패로 보는 것**
- 기구 고정 부품이 `interface.yaml`과 다른 자리에 있는 것.
- 간격 L1(아래 4장) 위반이 남았는데 `done`을 내는 것.
- 보드에 다 안 들어가는데 간격을 줄여서 끼워 넣는 것. 이때는 멈추고 사용자에게 묻는다: 부품 변경 먼저, 그래도 안 되면 필요한 최소 크기를 계산해 승인받는다(기존 사용자 규칙).

## 3. 입력과 출력

| 입력 | 어디서 |
|---|---|
| 넷리스트 | `sch` 단계 산출물 `netlist` |
| `blocks.yaml`, `passives.yaml` | `<K>/agent/` (`<K>` = `02-PCB/04-Project/<프로젝트명>/`) |
| `interface.yaml`, `pcb_outline.dxf` | `01-Case/03-PCB/` |
| `pin_candidates.yaml` | `sch`가 만든다. **지금 interview-test에는 없다**(9장) |

| 출력 | 어디에 |
|---|---|
| `.kicad_pcb` | `<K>/` (산출물 `kicad_pcb`) |
| `placement.yaml` — 덩어리와 부품별 좌표·회전·면·이유 | `<K>/agent/` |
| `place_check.json` — 검사 결과 | `02-PCB/_temp/<req_id>/` |
| 배치 그림(부품 번호·연결선 표시) | `02-PCB/_temp/<req_id>/` |
| 핀 재배정 제안(넷, 이전 핀, 새 핀, 이유) | `sch.revise` 요청의 입력 |
| `pinmap.yaml`, PCB STEP | 산출물 `pinmap`, `pcb_step` |

## 4. 검사 기준 (시작값)

기준값은 D3에 따라 일반 값으로 시작한다. **"시작값"이라고 적은 수치는 외부 출처가 없는 출발점이고, 첫 배치 결과를 본 사용자 피드백으로 고친다.** 확정되면 `rules/soft-rules.md`에 PCB-S11부터 등록한다.

| 항목 | 기준 | 등급 | 출처 |
|---|---|---|---|
| 부품 겹침(courtyard) | 0건 | L1 | 제조 불가 |
| 부품이 PCB 외곽 밖 | 0건(USB만 예외) | L1 | MECH-S18 |
| 기구 고정 부품 좌표·회전 | `interface.yaml`과 같음 | L1 | 4분할 설계 |
| 부품 간 간격 | 0.5mm 바닥, 1.0mm 목표 | L2 | MECH-S46(기존 `part_spacing.py`와 같은 값) |
| 부품–외곽 간격 | 0.5mm 바닥, 1.0mm 목표 | L2 | MECH-S46 |
| `place_near` 쌍 거리 | 패드 중심 간 2.0mm 이하 | L2 | 시작값 |
| 디커플링 | 같은 핀의 캡은 작은 값이 더 가깝다 | L2 | PCB-S10 |
| 회전 | 0·90·180·270도만(기구 고정 부품 제외) | L2 | 시작값 |
| 실장 면 | Top. Bottom은 사유 기록 + 사용자 승인 | L2 | PCB-S08 |
| 블록 뭉침 | 블록 부품이 다른 블록 덩어리 사이에 끼지 않음 | L2 | PCB-S10 |

**연결선 지표**(교차 수, 총 길이, MCU 넷 중 "핀이 놓인 변 = 상대 부품 방향"인 비율)는 절대 기준 없이 숫자로만 낸다. 쓰는 곳은 둘이다: 핀 재배정 전후 비교(나빠지면 제안하지 않는다), 사용자 보고.

L2 위반은 규칙 ID와 사유를 `placement.yaml`에 적으면 통과할 수 있다. 0.5mm 바닥 아래는 자리와 이유를 반드시 남긴다.

## 5. 도구

새 스크립트 하나 `scripts/pcb_place.py`. KiCad에 딸린 파이썬(`C:\Program Files\KiCad\10.0\bin\python.exe`, `pcbnew` 10.0.0 불러오기 확인함)으로 돈다.

| 명령 | 하는 일 |
|---|---|
| `load <netlist> <pcb>` | 넷리스트의 풋프린트·넷을 PCB에 올린다. 있는 부품은 자리를 지킨다 |
| `fixed <interface.yaml> <pcb>` | 기구 고정 부품과 외곽을 놓고 잠근다 |
| `apply <placement.yaml> <pcb>` | 좌표·회전·면을 적용한다. 덩어리는 기준 부품 + 상대 좌표라서 덩어리째 옮길 수 있다 |
| `check <pcb> --blocks … --interface …` | 4장 검사 + 연결선 지표 → `place_check.json` |
| `pins <pcb> --candidates …` | 후보 안에서 핀 재배정 제안을 계산한다 |
| `draw <pcb> -o <png>` | 부품 번호와 연결선이 보이는 배치 그림 |

- KiCad MCP는 싣지 않는다. 필요한 조작이 위 여섯 가지뿐이고, 도구 설명 약 250개를 빼면 실행이 가볍다. `load`가 `pcbnew`만으로 안 되면 그때 MCP를 싣는다(9장).
- PCB STEP은 `kicad-cli pcb export step`.
- 잠금 파일(`~*.lck`)이 있으면 쓰지 않고 `blocked`(회로 쪽 `sch_block.py`와 같은 동작).
- 좌표를 정하는 판단은 에이전트가 하고, 스크립트는 적용과 검사만 한다.

## 6. 게시판 등록

- 에이전트 `pcb`: 모델 `opus`, 도구 `Read, Write, Edit, Grep, Glob, Bash`, 허용 `pcb_place.py`·`kicad-cli`·`backup.py`·`ds_figure.py`, MCP 없음.
- 주제 `pcb.place`(담당 `pcb`). 파이프라인 `pcb` 단계의 담당을 `sch` → `pcb`로 바꾼다.
- 묶음 `groups.kicad: [sch, pcb]` — 동시에 돌지 않는다.
- 쌍 `pairs`에 `[sch, pcb]`, `[mech, pcb]`를 넣는다. `pinmap`의 담당을 `pcb`로 옮긴다.
- 정의 `.claude/agents/pcb.md`.

## 7. 만드는 순서

1. `pcb_place.py load`·`fixed` — interview-test의 빈 PCB에 부품이 올라오고 기구 부품이 제자리에 놓이는지 본다. 가장 불확실한 곳이라 먼저 한다.
2. `check`·`draw` + 시험.
3. `apply`, 에이전트 정의, 게시판 등록.
4. 실사용 시험 1: interview-test 배치(핀 재배정 없이). 무인 실행은 비용 승인 뒤.
5. `pins` + `sch.revise` 왕복 — `pin_candidates.yaml`이 생긴 뒤(판 2).

## 8. 고도화 경로 (사용자 2026-12-17)

첫 판은 단계별 개발이라 간소하게 만든다. **PCB 설계는 여기서 끝나지 않고 계속 고도화한다.** 아래는 지금 뺀 것과, 그것을 넣을 때를 정한 것이다.

| 판 | 넣는 것 | 넣는 때 |
|---|---|---|
| 1 (이번) | 배치, 간격·연결선 지표, PCB STEP | — |
| 2 | 핀 재배정 왕복(`pins` + `sch.revise`), `pcb-verify`(DRC·JLCPCB DFM) | `pin_candidates.yaml`이 나오고 판 1 실사용 시험이 끝난 뒤 |
| 3 | 전원·중요 넷 배선(PCB-S03·S04·S06), GND Pour(외곽 이격 0.3mm) | 판 2의 배치가 사용자 검토를 통과한 뒤 |
| 4 | 전체 배선, 시험 자동 배선으로 배선 가능 판정 | 판 3 뒤 |
| 3·4 반영 (2026-12-21) | 주제 `pcb.route`: 전원·중요 넷 손배선 → 나머지 자동(Freerouting) → GND 리턴 비아·스티칭·외층 Pour → `pcb_verify.py emc` → `pcb.verify`·최종 `mech.fit`. 사용자 결정: 배치 통과 뒤 자동 시작, E11은 손배선 2회 → 배치 수정 → 카드, 전원 핀 진입은 패드 폭·핀당 1.0mm, 종료는 L1 0건 + L2 사유 카드(그림 필수). 절차는 `.claude/agents/pcb.md` | interview-test 실사용(수정 1~13)으로 확인 |
| 계속 | 기준값 보정(사용자 피드백 → PCB-S 규칙), 기존 보드 측정, 블록 배치 라이브러리 | 같은 지적이 두 번 나오거나 두 번째 프로젝트에서 같은 블록을 다시 놓을 때 |

나중 판을 막지 않도록 첫 판에서 지키는 것:
- `placement.yaml`은 부품별 좌표와 **이유**를 남긴다 — 배선 에이전트와 블록 배치 라이브러리가 그대로 읽는다.
- `place_check.json`은 항목마다 `{id, level, target, value, limit, pass}` 한 줄이다 — 검사가 늘어도 형식이 안 바뀐다.
- 기준값은 스크립트 안에 박지 않고 `shared/pcb/place_limits.yaml` 한 파일에 둔다 — 피드백은 이 파일만 고친다.
- 판정은 스크립트(`check`)가 하고 에이전트 정의에는 절차만 적는다 — 배선이 들어와도 정의를 다시 쓰지 않는다.

## 9. 아직 모르는 것

- **넷리스트를 PCB에 올리는 방법.** `kicad-cli`에는 "회로도에서 PCB 갱신"이 없다. `pcbnew` 파이썬으로 풋프린트를 불러 넷을 붙이는 방식이 되는지 7장 1번에서 확인한다. interview-test의 `.kicad_pcb`는 지금 비어 있다(풋프린트 0개).
- **`pin_candidates.yaml`이 없다.** 4분할 설계 10장 2번(`sch`가 MCU 시트에서 낸다)이 아직 안 됐다. 이것은 `sch` 쪽 일(`sch-pcb-core`)이라 여기서는 형식만 맞추고, 핀 재배정은 7장 5번으로 미룬다.
- 레이어 수(2층/4층)가 spec에 칸이 없다. 배치만 하는 첫 판에는 영향이 작아 넘긴다.
- U403의 UUID가 바뀌었고 U5 패키지가 WSON 2×2로 바뀌었다(HANDOFF 12-17). `load`와 `interface.yaml` 대조 때 확인한다.
