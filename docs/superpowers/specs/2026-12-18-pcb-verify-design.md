# pcb-verify — PCB 검증 에이전트 설계

2026-12-18. 사용자 인터뷰 7문항의 결정을 정리한 설계다. 앞선 설계: 4분할 `2026-12-15-sch-pcb-4split-design.md`(⑦ PCB 검증), `pcb` 에이전트 `2026-12-17-pcb-agent-design.md`(8장 고도화 경로의 판 2).

## 1. 사용자 결정 (인터뷰 2026-12-18)

| # | 질문 | 결정 |
|---|---|---|
| 1 | 판정 범위 | **배선 후 전체 검증**으로 설계한다 (배치만 보는 판을 따로 만들지 않는다) |
| 2 | JLCPCB DFM 기준 | **KiCad 규칙 파일 + DRC**. 공정 능력을 출처와 함께 공용 파일 하나에 적고, 그것으로 프로젝트 설계 규칙을 만들어 `kicad-cli` DRC가 판정 |
| 3 | DRC 밖의 판정 | 넷 다: 풋프린트↔데이터시트, 전원·중요 넷 배선, 조립(PCBA) 가능성, 실크·표기 |
| 4 | 실패 처리 | `sch-verify`와 같게. 판정만 내고 고치지 않는다. L1은 `pcb`가 고쳐 다시 올리고, L2는 사유가 있으면 통과, 왕복 3회를 넘으면 사용자 카드 |
| 5 | 제작 사양 | **4층·1.6T·외층 1oz 기본**, 프로젝트마다 배선 시작 전에 사용자 카드로 확인 |
| 6 | 실사용 시험 | 둘 다: 지금은 배선이 끝난 사용자 기존 보드의 복사본, interview-test 배선이 끝나면 한 번 더 |
| 7 | Codex 대조 | 기구가 이미 Codex로 대조한 부품은 그 결과를 재사용, 빠진 부품만 `pcb-verify`가 읽고 Codex로 대조. 표준 칩은 크기 코드만. (2026-12-22 켬: `pcb_verify.py fpreq`로 보드 패드를 `<T>/fp/`에 쓰고 `codex.footprint` 하위 요청, 기구 dims 출처가 KiCad라 Codex 기록이 없는 부품도 대상) |

## 2. 하는 일과 하지 않는 일

- 한다: 배선이 끝난 `.kicad_pcb`를 읽어 항목별 `pass / fail / unknown`과 근거를 `pcb_verdict.yaml`로 낸다.
- 하지 않는다: KiCad 파일 수정(`.kicad_pcb`·`.kicad_pro`·`.kicad_dru` 포함), 배치·배선, 회로도 수정 제안(원인이 회로도여도 `fail`로 적고 `pcb`가 `sch.revise`를 올린다), 주문·견적.
- 믿지 않는다: `pcb`가 낸 `place_check.json`·`placement.yaml`의 사유·요청 goal의 주장. 보드와 데이터시트만 보고 다시 판정한다. `placement.yaml`의 `deviations`는 L2 사유가 적혀 있는지 보는 데만 쓴다.

## 3. 입력과 산출물

| 입력 | 어디서 |
|---|---|
| `.kicad_pcb`, 넷리스트 | `pcb`(요청 `inputs`) |
| `blocks.yaml`, `passives.yaml`, `placement.yaml` | `<K>/agent/` |
| `interface.yaml`, `parts/<mpn>.dims.yaml`·`codex_fp.yaml`·`fp_diff.json` | 기구 `01-Case/03-PCB/` |
| 데이터시트 | `02-PCB/05-Datasheet/` (`ds_figure.py`) |
| 제작 사양 | `<K>/agent/fab.yaml` (5장) |
| 공정 능력 | `shared/pcb/jlcpcb_capability.yaml` (4장) |

산출물: `<T>/pcb_verdict.yaml`, `<T>/drc.json`, `<T>/place_check.json`(다시 돌린 것), 결과 JSON. 쓰는 곳은 `<T>`와 `99-Agent/`뿐이다.

## 4. 기준값: `shared/pcb/jlcpcb_capability.yaml`

- JLCPCB 공정 능력 페이지에서 읽은 값을 항목마다 `{값, 단위, 출처 주소, 조회일}`로 적는다. 층수·구리 두께별로 나눈다(2층/4층, 1oz/2oz).
- 항목: 최소 선폭·간격, 비아 드릴·지름·애뉴러 링, 구멍–구멍, 구리–외곽, 솔더 마스크 다리, 실크 최소 선폭·글자 높이, 조립(부품–부품, 부품–보드 끝, 기준 마크·툴링 홀 조건, 양면 실장).
- **값을 추측으로 채우지 않는다.** 구현 때 페이지를 실제로 조회해 넣고, 조회가 안 된 항목은 빈칸 + `unknown` 판정이 된다.
- 이 파일 + `fab.yaml` → 도구가 `<T>/verify.kicad_dru`와 제약 값을 만든다. 프로젝트의 `.kicad_dru`는 `pcb`가 같은 도구로 만들어 둔다(검증은 자기가 만든 것으로 DRC를 돌려, `pcb`가 느슨하게 바꾼 규칙을 따르지 않는다).
- `PCB-H05`(GND Pour–외곽 0.3mm)처럼 사용자 Hard 규칙도 같은 규칙 파일에 넣는다.

## 5. 제작 사양: `fab.yaml`

`{layers: 4, thickness: 1.6, outer_copper_oz: 1, inner_copper_oz: 0.5, finish: …, assembly: {sides: top}, approved: "user <날짜>"}`. 기본값은 4층·1.6T·1oz. `pcb`가 배선(판 3)을 시작하기 전에 사용자 카드로 확인받아 쓴다. `approved`가 비어 있으면 `pcb-verify`는 `unknown`(need: 제작 사양 승인)을 낸다. 안쪽 구리 두께·표면 처리 기본값은 4장 조회 때 JLCPCB 표준 사양으로 정한다.

## 6. 판정 항목

| kind | 무엇을 | 어떻게 | 수준 |
|---|---|---|---|
| `drc` | 선폭·간격·비아·구리–외곽·미연결·단락 | `kicad-cli pcb drc --format json` + 4장의 규칙. 위반 0, 미연결 0 | L1 |
| `parity` | 보드 ↔ 넷리스트(부품·풋프린트·넷) | DRC의 schematic parity 또는 넷리스트 직접 비교 | L1 |
| `place` | 배치 규칙 | `pcb_place.py check` 다시 실행(결과를 `pcb`의 것과 대조하지 않고 그대로 판정) | L1/L2 |
| `footprint` | 랜드 패턴 = 데이터시트 권장 치수, 핀 1, 핀 번호↔기능 | 기구 `dims.yaml`·`fp_diff.json`이 있으면 보드 풋프린트와 비교. 없으면 데이터시트 표를 읽고 Codex로 한 번 더 대조. 저항·캡은 `passives.yaml` 크기 코드 = 풋프린트 | L1 |
| `power` | 전원 선폭 ≥ 전류 계산값, 비아 수 | spec 전원 트리의 전류 + IPC-2221 식(온도 상승은 기준 파일에) → 구간별 최소 폭 측정 | L2 `PCB-S03` |
| `critical` | USB 차동쌍 길이 차·폭, 안테나 주변 구리 금지, 오디오·마이크 넷 분리, 디커플링 캡 경유 | 넷 등급(`sch_plan.yaml`)별 측정. 기준값은 데이터시트·모듈 설계 지침의 쪽 번호와 함께 | L1(데이터시트 필수 조건) / L2 |
| `assembly` | 부품 간격·보드 끝 거리·기준 마크·실장 면, BOM·좌표 파일이 나오는지 | 4장 조립 항목 + `kicad-cli pcb export pos`·BOM을 `<T>`에 내 보기 | L1 |
| `silk` | 글자↔패드·글자↔글자 겹침, 최소 크기, 극성·핀 1 표시, 보드 이름·버전 | DRC 실크 항목 + 도구 측정 | L2 (패드 위 실크는 L1) |
| `fit` | 기구 간섭 | 하지 않는다. `pcb`가 `mech.fit`을 따로 올린다(4분할 ⑦) | — |

판정 형식은 `sch_verdict.yaml`과 같다(`items[]: id, kind, target, expected, actual, result, basis, files, note, need`, `hashes.before/after`, `summary`, `verdict`). 블록이 없는 항목은 `block: board`. 계약은 `shared/contracts/pcb.md`에 쓴다.

## 7. 도구

새 스크립트 `scripts/pcb_verify.py`(KiCad 파이썬). 판정 계산은 스크립트가, 데이터시트 읽기와 종합은 에이전트가 한다.

| 명령 | 하는 일 |
|---|---|
| `rules <fab.yaml> -o <.kicad_dru>` | 4·5장으로 설계 규칙 파일을 만든다 (`pcb`와 `pcb-verify`가 같이 쓴다) |
| `drc <pcb> --rules … -o drc.json` | 복사본에 규칙을 붙여 `kicad-cli` DRC, 위반을 항목으로 |
| `measure <pcb> --nets …` | 넷별 선폭(최소)·길이·비아 수·레이어, 차동쌍 길이 차 |
| `footprint <pcb> <ref> --dims <dims.yaml>` | 보드 풋프린트 패드 ↔ dims 패드(위치·크기·번호) 차이 |
| `silk <pcb>` | 실크 겹침·크기 |
| `check <pcb_verdict.yaml>` | 형식·근거·해시 검사 (`sch_verdict.py check`와 같은 역할, 가능하면 그 코드를 같이 쓴다) |

- DRC는 원본을 건드리지 않게 `<T>`의 복사본으로 돌린다.
- 해시: 시작과 끝에 KiCad 파일 해시를 적고 `pcb`가 이어받을 때 대조한다(4분할 9장).
- `kicad-cli`의 DRC 옵션·규칙 문법은 구현 때 KiCad 10 문서로 확인한다(지금은 확인 안 함).

## 8. 게시판

- 에이전트 `pcb-verify`: 모델 `opus`, 도구 `Read, Write, Grep, Glob, Bash`(Edit 없음), 허용 `pcb_verify.py`·`pcb_place.py check`·`ds_figure.py`·`kicad-cli`·Codex 실행, MCP 없음.
- 주제 `pcb.verify`(담당 `pcb-verify`). 쌍 `[pcb, pcb-verify]` 왕복 3회.
- `pcb`는 배선 뒤 `pcb.verify`와 `mech.fit`을 하위 요청으로 올리고 `waiting`. 둘 다 통과해야 단계 백업을 남기고 `done`. `fail`이면 `pcb`가 고쳐 다시 올린다. `unknown`이 사용자 자료 때문이면 카드.
- KiCad 묶음(`groups.kicad`)에는 넣지 않는다(읽기만).

## 9. 시험

1. 단위 시험: 작은 보드를 `pcbnew`로 만들어 규칙 위반(좁은 선, 외곽 가까운 구리, 패드 위 실크, 풋프린트 패드 어긋남)이 각각 한 항목으로 나오는지.
2. 실사용 1: 사용자 기존 보드(Node ver2.0 등)를 임시 폴더에 **복사해** 읽기 전용으로 돌린다. 원본은 건드리지 않는다. 실제로 제작한 보드이므로 `fail`은 오탐인지 실제 문제인지 하나씩 가린다. 데이터시트·dims가 없는 부품은 `unknown`이 정상이다.
3. 실사용 2: interview-test 배선(판 3·4)이 끝난 뒤.

## 10. 만드는 순서

1. `jlcpcb_capability.yaml`(조회·출처) + `rules` + `drc` — 기존 보드 복사본으로 DRC가 도는지 먼저 본다. 가장 불확실한 곳.
2. `measure`·`silk`·`footprint` + 단위 시험.
3. 판정 계약(`shared/contracts/pcb.md`)·`check`, 에이전트 정의, 게시판 등록.
4. 실사용 1. 무인 실행은 비용 승인 뒤.
5. `pcb` 정의에 `fab.yaml` 카드·`pcb.verify` 요청 절차 추가(판 3과 함께).

## 11. 아직 모르는 것

- JLCPCB 공정 능력의 실제 값(조회 전). 조립 한계는 Economic/Standard PCBA에 따라 다르다 — 어느 쪽을 기본으로 할지는 조회 뒤 사용자에게 묻는다.
- 사용자 기존 보드가 KiCad 10에서 그대로 열리는지, 데이터시트가 얼마나 있는지.
- `critical` 항목의 기준값은 부품마다 다르다(ESP32 모듈 안테나 금지 영역, USB 임피던스). 첫 판은 interview-test에 있는 부품의 것만 넣는다.
- 4층 스택업의 임피던스 계산(USB 90Ω)은 JLCPCB 스택업 값이 필요하다 — 조회 뒤 정한다.
- 브랜치: `pcb-verify`는 새 에이전트이므로 규칙대로면 `pcb-verify-core`. `pcb_place.py`와 얽혀 있어 `pcb-core`에서 이어 갈지는 사용자에게 확인한다.
