# HW Agent — AI 하드웨어 개발 에이전트 하네스

하드웨어 개발(기구·회로·PCB·부품·BOM·펌웨어)을 여러 Claude 에이전트가 나눠 맡아 진행하도록 만드는 하네스다.
실행 환경은 로컬 Windows PC의 **Claude Code CLI**(`claude -p`)이고, Claude Agent SDK는 쓰지 않는다.

> 새 세션은 [`docs/HANDOFF.md`](docs/HANDOFF.md)부터 읽는다. 현재 단계와 다음 할 일이 거기 있다.

## 구조

```
사용자 ─ 요구사항 에이전트(/requirements-interview) ─ spec.yaml
                                                     │  (전달 계약 검사)
                     메인 감독 에이전트 (최초 분할·감시·종합)
                                                     │
        ┌──────────── 요청 게시판 (Agent Bus, 98-Bus/) ────────────┐
        │  기구(mech) · 회로/PCB(sch) · 부품(parts) · BOM · 펌웨어(fw) │
        └──────────────────────────────────────────────────────────┘
```

- 서브에이전트는 메인을 거치지 않고 **게시판**으로 서로 요청을 주고받는다. 메인은 중계하지 않는다.
- 각 에이전트의 결과는 공통 JSON(`schemas/agent-result.schema.json`)으로 `projects/<p>/99-Agent/<task_id>.json`에 저장한다. 모니터링 대시보드(`dashboard/`, 사용법 `dashboard/README.md`)가 이것을 읽는다.

## 규칙 우선순위

1. **L1 Hard**: DFM(JLCPCB 공정 능력), 데이터시트 절대 최대 정격, ERC/DRC. 위반하면 반드시 고친다.
2. **L2 Soft**: 사용자 개발 관점 규칙 [`rules/soft-rules.md`](rules/soft-rules.md)(ID: `MECH-S04` 등). 위반할 수는 있지만 규칙 ID와 사유를 기록한다.

수치·부품번호·핀 정보에는 출처(데이터시트 URL·쪽, 조회일)를 남기고, 추측으로 채우지 않는다.

## 지금까지 만든 것

| 구성 | 상태 | 위치 |
|---|---|---|
| 요구사항 에이전트 (인터뷰 → `spec.yaml`) | 완료. 계약 v6 `functions[]` 승인 흐름은 `interview-test`로 확인(2026-12-26) | `.claude/skills/requirements-interview/` |
| spec 전달 계약·검사 | 완료 (v6) | `shared/contracts/`, `scripts/check_spec_contract.py` |
| 기구 콘셉트 (Fusion 360 STEP) | 완료 | `scripts/fusion/` |
| **Agent Bus** (요청 게시판) | 완료 | `scripts/bus*.py`, `shared/bus/` |
| **감시·성능 측정 (watch)** | 구현·실제 실행 확인 완료 (진행률·남은 시간·지연 진단·개입 카드·교훈), 웹훅 알림·단계 목록 확인 전 | `scripts/watch.py`, `.claude/agents/main.md`(진단·분석), 아래 절 |
| **토큰 절감** (색인·요약·실행 설정) | 완료, 측정·승인 반영 | 설계 13장, `shared/bus/agents.yaml` |
| **부품 검증 에이전트 (parts)** | 구현 완료, 실측 5차 완료 (승인·비교표·사양 요약) | `.claude/agents/parts.md`, 아래 절 |
| **기구 설계 에이전트 (mech)** | 구현 완료, interview-test 케이스 C2 상세 설계 확정 (2026-12-14: 엔코더 EC21A1540401, PCB R31.45, USB 구멍 Dock 방식 MECH-S44, Codex 교차 검증) | `.claude/agents/mech.md`, `shared/mech/`, `scripts/fusion/` |
| 공용 부품 라이브러리 (STEP·DXF·dims) | 20종 등록 (원본 STEP 우선, MECH-S23) | `shared/mech/parts/` |
| **회로·PCB 에이전트 (sch)** | 1차-A 도구·정의·게시판 등록 완료, 실사용 시험 전 (블록 찍기·규칙 검사·ngspice·심볼 비교 그림, MCP는 `kicad` 하나) | `.claude/agents/sch.md`, `shared/contracts/sch.md`, `shared/kicad/` |
| **회로 검증 에이전트 (sch-verify)** | 구현·실제 실행 확인 (2026-12-22: 풋프린트 랜드 패턴을 데이터시트와 대조 `kind: footprint`, 핀 항목은 넷마다 하나, erc·rule 항목은 `sch_check.json` 줄마다 하나, L1 정격 초과는 사용자 `waiver`만 예외, 필수 검사 조건 13개) | `.claude/agents/sch-verify.md`, `scripts/sch_verdict.py`, `scripts/sch_fp.py`, `shared/contracts/sch_verify_conditions.yaml` |
| BOM·펌웨어 에이전트 | 다음 | `.claude/agents/` (예정) |
| 메인 감독 에이전트 (`main`: 계약 검사 → spec `functions[]`로 단계 계획 → 승인 카드 → 단계 시작·범위 확인·게이트 보고) | 구현 완료, `main.start`·`main.step` 실제 실행 확인. 하위 에이전트까지 넣은 전체 실행과 계약 v6 실제 실행은 확인 전 | `.claude/agents/main.md`, `scripts/bus_main.py`, `docs/evaluations/2026-12-23_main-agent-run.md` |

## Agent Bus (요청 게시판)

설계: [`docs/superpowers/specs/2026-11-29-agent-bus-design.md`](docs/superpowers/specs/2026-11-29-agent-bus-design.md) · 사용법: [`shared/bus/bus.md`](shared/bus/bus.md)

- 요청은 파일이다: `projects/<p>/98-Bus/01-Open → 02-Claimed → 03-Waiting → 04-Closed`. 상태를 바꾸는 쪽은 `scripts/bus.py` 하나뿐이다.
- 배정 스크립트가 담당 에이전트를 `claude -p --agent <담당>`으로 실행한다. 하위 요청이 끝나거나 사용자가 답하면 `--resume`으로 같은 세션을 이어 간다.
- 에이전트는 요청 파일을 직접 쓰지 않는다. 결과 JSON의 `requests[]`에 적고 `status: waiting`으로 끝내면 스크립트가 하위 요청을 만든다.
- 안전장치:
  - 상한: 재시도 3회, 깊이 3, 물린 쌍 왕복 3회.
  - 순환 요청을 막는다.
  - 입력 해시가 바뀌면 `blocked`로 멈춘다.
  - 공유 산출물은 쓰기 담당을 강제한다.
  - claim은 배타 생성으로 잡고, 재시작하면 복구한다.
- 개별 사용: `--agents`에 없는 담당으로 가는 요청은 사용자 카드가 된다. 사용자는 파일을 지정하거나, 보류하거나, 취소할 수 있다. 메인 없이도 돌아간다.

```
python scripts/bus.py post   --project <p> --topic sch.netlist --from user --goal "회로 작성" --input spec=00-Spec/spec.yaml
python scripts/bus.py run    --project <p> --agents sch,sch-verify,parts
python scripts/bus.py status --project <p>
python scripts/bus.py answer <req_id> <선택> --project <p>
```

## 감시·성능 측정 (watch)

설계: [`docs/superpowers/specs/2026-12-21-watch-agent-design.md`](docs/superpowers/specs/2026-12-21-watch-agent-design.md) · 운영법: [`shared/bus/bus.md`](shared/bus/bus.md) "감시·개입" · 실제 실행 기록: [`docs/evaluations/2026-12-21_watch-run.md`](docs/evaluations/2026-12-21_watch-run.md)

- 에이전트가 단계마다 `python scripts/bus.py stage <단계>`로 보고한다(`98-Bus/progress.jsonl`). 단계 목록은 `shared/bus/stages.yaml`.
- 모델 없는 `scripts/watch.py run`이 30초마다 진행률·남은 예상 시간·지연을 계산해 `98-Bus/watch/status.json`(대시보드가 읽음)에 쓰고 디스코드 웹훅(`shared/bus/watch.local.json`, git 제외)으로 알린다. 지연 기준은 `shared/bus/watch.yaml`.
- 지연이면 `main` 에이전트가 원인을 진단해 개입 카드를 낸다. 사용자가 `멈추고 피드백으로 재개`를 골라야만 실행기가 대상을 멈추고 같은 세션을 피드백과 함께 다시 연다.
- 늦게 끝난 요청은 분석해 교훈을 `projects/_watch/lessons/<에이전트>.md`에 쌓고, 실행기가 다음 실행 지시문에 붙인다. 정의·스크립트 변경은 제안만 하고 자동으로 적용하지 않는다.

```
python scripts/watch.py run --projects-root <주 체크아웃>/projects   # 감시 루프 (실행기는 --agents …,main)
python scripts/watch.py stats                                       # 주제·단계별 소요·비용 통계
```

## 토큰 절감 (설계 13장)

실측해 보니 에이전트 한 번 실행의 기본 맥락이 약 7.4만 토큰이었고, 파일 한 번 읽기는 600~1,500 토큰이었다. 낭비의 대부분은 기본 맥락이었다. 그래서 LLM 게시판 요약 에이전트는 두지 않았다. 호출할 때마다 기본 맥락 비용이 들고, 요약 과정에서 L1 수치가 빠질 위험이 있기 때문이다. 대신 아래 세 가지를 넣었다.

1. **결정적 색인** (`scripts/bus_index.py`, LLM 없음)
   - 입력 파일마다 크기, 줄 수, 목차(md 제목, yaml·json 최상위 키와 줄 범위, KiCad 항목 수)를 `98-Bus/index/<sha256>.json`에 저장한다.
   - 지시문에는 "목차로 필요한 부분만 읽되, **수치·핀·정격·규칙 판단은 원본을 직접 읽어 확인**"을 항상 넣는다.
2. **산출물 요약·근거 위치**: 결과 JSON의 `artifacts[].summary`·`index[{topic, loc}]`. 부모 에이전트를 재개할 때 지시문에 하위 결과 요약이 들어간다. 원본 확인을 대신하지는 않는다.
3. **에이전트별 실행 설정** (`shared/bus/agents.yaml`)
   - 에이전트마다 모델, 도구, MCP, 설정 출처를 정한다.
   - 첫 실행 때 요청의 `launch`에 기록하고, 재시도·재개 때도 같은 값을 쓴다.
   - `--bare`는 쓰지 않는다. CLAUDE.md(규칙)를 읽지 않게 되기 때문이다.

측정 결과 ([`docs/evaluations/2026-11-30_baseline-tokens.md`](docs/evaluations/2026-11-30_baseline-tokens.md), `claude -p` 30회, 총 7.73 USD):

| 조합 | 첫 턴 비용(기본 맥락) | 정확도 |
|---|---|---|
| 현행 | 0.362 USD | 수치·L2 규칙·L1 항목 모두 정답 |
| MCP 없음 | 0.250 USD (−31%) | 모두 정답 |
| 설정 축소(`setting_sources: project,local`) | 0.077 USD (−79%) | 모두 정답 |
| 모두 적용 | **0.031 USD (−91%)** | 모두 정답, `--resume` 뒤에도 설정 유지 |

## 부품 검증 에이전트 (parts)

설계: [`docs/superpowers/specs/2026-12-01-parts-verifier-design.md`](docs/superpowers/specs/2026-12-01-parts-verifier-design.md) · 결과 형식: [`shared/contracts/parts.md`](shared/contracts/parts.md) · 판정 기준: [`rules/parts-criteria.md`](rules/parts-criteria.md)

게시판 주제 `parts.verify`(받은 후보 판정)와 `parts.select`(후보 찾기 + 판정)를 처리한다. 결과는 부품마다 판정(pass·conditional·fail), 정책 단계(JLCPCB Basic~위탁 1~5), 출처가 붙은 정격·사양, 패키지·KiCad 풋프린트, 시제품·양산 가격, 대체 부품, 승인 상태를 담은 `02-PCB/05-Datasheet/parts_verified_<req_id>.yaml` 하나다.

- **신뢰는 코드가 지킨다.** `scripts/check_parts_verified.py`가 결과를 받을 때 검사한다. 출처(URL·위치·조회일) 없는 값, 그래프에서 읽거나 가정한 조건으로 받은 `pass`, 절대 최대 정격 위반인데 `pass`, 단종·NRND인데 `pass`, 핵심 부품의 무단 승인은 받지 않고 재시도시킨다.
- **조건에 따른 판정** (`rules/parts-criteria.md`, PART-C): 판정에 쓴 조건마다 출처(요청 / spec에서 유도 / 가정)를 적는다. 검사를 전원 종류로 켜고 끄지 않고 항상 최악 조건에서 계산한다. 예를 들어 LDO는 최저 입력에서 최대 전류일 때의 드롭아웃을 보고, 배터리 전원이면 대기 전류를 본다. 처음 범위는 전원 IC(LDO·벅·부스트·충전)와 스위칭·보호(MOSFET·다이오드·TVS)다.
- **디레이팅 (L2, `rules/soft-rules.md` PART-S04~S08)**:
  - 수동 소자는 0603이 기본이다.
  - IC는 권장 동작 조건 안에서 쓴다.
  - 커패시터 정격은 동작 전압의 2배 이상이다.
  - MLCC는 DC 바이어스 실효 용량을 기록한다.
  - 저항 전력은 정격의 50% 이하다.
- **Codex 동시 탐색**: `parts.select`를 띄우는 순간 게시판이 Codex 하위 요청(`codex.parts_select`, `scripts/codex_agent.py` → `codex exec` 읽기 전용 + 웹 검색)을 함께 띄운다.
  - 두 쪽은 서로의 결과를 보지 않고 독립 탐색한다. 끝나면 parts가 두 후보를 비교해 `found_by`·순위를 정한다.
  - 값이 서로 다르면 원본을 다시 읽고, 못 정하면 `unresolved`로 남긴다.
  - Codex를 못 쓰면 Claude 후보만으로 진행하고 그 사실을 표시한다. 부모 요청이 끝나면 남은 Codex 작업은 취소한다.
- **승인**: 핵심 부품(MCU·전원 IC·커넥터·센서·보호 소자 등)은 사용자 승인 카드로 묻는다. 질문 하나에 복수 선택이고, 순위대로 보여 준다. 그 밖의 부품은 에이전트 판정이 곧 승인이다. 이전 프로젝트에서 승인된 부품도 추천 보기에 넣는다.
- **승인 비교표** (설계 18장, 규칙 [`rules/parts-compare.md`](rules/parts-compare.md), 도구 `scripts/ds_figure.py`):
  - parts가 후보 비교 내용을 `compare.yaml`로 쓰면, 스크립트가 데이터시트 원문과 값을 기계로 대조(`verify`)한다. Codex가 같은 데이터시트에서 값을 독립 추출(`codex.parts_compare`)하고, 두 값을 비교(`diff`)한다. 한쪽 숫자 집합이 다른 쪽을 포함하면 같은 값으로 본다.
  - 결과는 `05-Datasheet/compare_<req_id>.html` 한 장이다. 최상단에 최종 추천 부품이 있고, 검토한 부품 3~5개(이름·제조사·사유, 공식 데이터시트 필수)가 이어진다. 비교표 항목·조건은 데이터시트 영어 원문을 그대로 쓴다. 패키지는 L/W/H(mm)와 도면을 함께, 전형 회로는 외부 부품과 함께 보여 준다. 단가는 시제품 5개·양산 100개 기준이다.
  - 쪽 번호를 누르면 로컬 PDF의 그 쪽이 열린다. 폰에서는 옆의 `web` 링크로 공식 데이터시트의 그 쪽이 열린다.
  - Codex와 값이 다른 칸만 "불일치"로 표시하고, 누르면 문서 맨 아래 불일치 사유로 이동한다.
  - 승인 카드에서 부품마다 용도 메모를 남길 수 있다(`bus.py answer ... --note`).
- **게시판이 해 주는 일** (요청이 done일 때):
  - 승인된 부품의 데이터시트 PDF를 `05-Datasheet/<분류>_<제조사>_<주문품번>.pdf`로 내려받는다(http/https만, 경로 탈출 차단, 게시판 잠금 밖에서). 공식 링크가 실패하면 사본으로 대체한다.
  - 수량별 단가를 계산해 `parts_cost_<req_id>.yaml`을 쓴다(`scripts/parts_cost.py`).
  - **사양 요약** (설계 18.2): 승인 부품마다 `05-Datasheet/specs/<주문품번>.yaml`을 쓴다. 검증된 비교표에서 만든 파일로, 항목당 한 줄(`값 | 조건 | p.쪽`), 부품당 약 24줄이다. 다른 에이전트는 데이터시트나 비교표 대신 이 파일을 먼저 읽어 토큰을 아낀다.
  - KiCad 풋프린트 이름 목록 `shared/kicad/footprints.txt`(15,428개)를 만들어 둔다.
- **무인 실행 권한**: 게시판은 `--setting-sources project,local`로 실행하므로 사용자 전역 권한 규칙이 빠진다. 그래서 `agents.yaml`의 `allowed_tools`로 에이전트별 허용 목록을 준다(parts: WebSearch·WebFetch).

실측 ([`docs/evaluations/2026-12-01_parts-agent-run.md`](docs/evaluations/2026-12-01_parts-agent-run.md), 2026-12-01):
- **I2S 앰프**: 완료. Claude와 Codex가 함께 MAX98357A를 1순위로 골랐고, 값 충돌 2건은 `unresolved`로 남겼다.
- **3.3V LDO**: "Li-Po 최저 3.0V에서는 어떤 LDO도 3.3V를 유지할 수 없다"를 스스로 짚었다.
- **5차 (2026-12-03~04, ESP32-S3용 3.3V LDO)**: 비교표 자동화가 끝까지 동작했다. 원문 대조 30칸 통과, Codex 대조 불일치 0건. 사용자가 비교표를 4번 피드백해 형식을 확정했고, RT9080-33GJ5(5V 상시 전원용)와 TLV75533PDBVR(배터리 전원용)을 승인했다. 비용 6.25 USD(Codex 제외).
- **남은 보정**: 승인 뒤 재개 비용(2.17 USD)이 큰 원인 확인. 다른 에이전트를 만들 때 `specs/*.yaml`을 먼저 읽는 규칙 추가.

## 폴더

| 경로 | 내용 |
|---|---|
| `CLAUDE.md` | 에이전트 공통 규칙 (규칙 우선순위, 작업 원칙, 프로젝트 폴더 트리) |
| `docs/` | `HANDOFF.md`(진행 상황), `architecture.md`(v0.5), `superpowers/specs·plans`(설계·구현 계획), `evaluations/`(평가·측정) |
| `rules/` | L2 Soft 규칙, 부품 판정 기준(`parts-criteria.md`), 비교표 항목(`parts-compare.md`) |
| `.claude/agents/` | 하위 에이전트 정의 (`parts.md`, `mech.md`, `sch.md`, `sch-verify.md`) |
| `schemas/` | 에이전트 결과 JSON 스키마 |
| `shared/bus/` | 게시판 등록부(topics·artifacts·pipeline·agents), 요청 스키마, 설명서 |
| `shared/contracts/` | 요구사항 → 메인 전달 계약, 부품 결과 형식(`parts.md`), 기구 `interface.md`·`pcb_part.md` |
| `shared/kicad/` | KiCad 풋프린트 이름 목록 |
| `shared/mech/` | 기구 주제별 작업 설명(interface·detail·fit·revise), 공용 부품 라이브러리 `parts/`, 사용자 기준 설계 그림 `reference/` (예: USB 구멍 `usb_dock_261213/`) |
| `scripts/` | `bus.py`·`bus_core.py`·`bus_flow.py`·`bus_pipeline.py`·`bus_index.py`·`bus_datasheet.py`, `watch.py`(감시), `codex_agent.py`, `check_parts_verified.py`, `parts_cost.py`, `ds_figure.py`(비교표·사양 요약), `kicad_footprints.py`, 기구(`fusion/`·`mech_check.py`·`check_interface.py`·`part_spacing.py`(부품 간격·PCB 외곽 간격, MECH-S46)·`check_pcb_part.py`·`mech_dxf.py`·`case_features.py`·`footprint.py`), `backup.py`, `init_project.py`, `check_spec_contract.py`, `measure_baseline.py`, 시험 |
| `.claude/skills/` | `/requirements-interview`, `/mech-design-rules` |
| `templates/` | 프로젝트 템플릿 |

개별 하드웨어 프로젝트(`projects/`)와 관리용 폴더(`_backup/`, `_trash/`, `_archive/`)는 git에 넣지 않는다. 새 프로젝트 트리는 `python scripts/init_project.py <프로젝트명>`으로 만든다.

## 시험

```
# 의존성: pyyaml, ezdxf (pip install ezdxf)
python scripts/test_bus.py                  # Agent Bus·parts 246개 (가짜 에이전트·가짜 Codex, 네트워크 없음, 비용 0)
python scripts/test_watch.py                # 감시 87개 (모델·네트워크 없음)
python scripts/test_ds_figure.py            # 비교표·사양 요약 12개
python scripts/test_check_spec_contract.py  # 전달 계약 검사
python scripts/test_check_parts_verified.py # 부품 결과 검사기
python -m unittest scripts.test_check_interface  # 기구 interface.yaml 검사 (USB 돌출 1.0·외벽에서 1.2 안쪽, MECH-S18·S44)
python -m unittest scripts.test_mech_check       # 기구 측정 결과 판정 (벽 1.0 미만 L1)
python -m unittest scripts.test_sch_block        # 회로도 블록 찍기 (kicad-cli 없으면 일부 건너뜀)
python -m unittest scripts.test_sch_check        # 회로도 규칙 검사 (넷리스트·ERC 판정)
python -m unittest scripts.test_spice_run        # ngspice 실행기 (실패를 성공으로 보고하지 않음)
python -m unittest scripts.test_sch_symbol_check # 새 심볼 비교 그림 (SCH-S16)
python scripts/measure_baseline.py --dry-run  # 측정 명령만 출력 (실제 호출은 --run, 비용 발생)
```

## 개발 방식

- 설계 → 사용자 승인 → 구현 계획 → 작업별 구현의 순서로 진행한다. 하위 에이전트를 설계할 때는 사용자와 인터뷰하며 놓친 판정 기준·개선점을 찾는다(parts: 데이터시트 보관, 패키지·풋프린트, 가격 기준, 디레이팅, 조건별 판정을 이 과정에서 정함).
- 구현은 작업마다 새 에이전트가 맡고, 검토 에이전트와 Codex(`codex exec -s read-only`)가 교차 검증한다. 마지막에 전체 검토를 한 번 더 한다.
- 정확도를 우선한다. 기존 파일은 고치기 전에 백업하고, 삭제 대신 `_trash/`로 옮긴다.
- 외부 주문·결제는 하지 않는다. 비용이 드는 실제 호출은 실행하기 전에 사용자 확인을 받는다.
