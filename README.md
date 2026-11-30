# HW Agent — AI 하드웨어 개발 에이전트 하네스

하드웨어 개발(기구·회로·PCB·부품·BOM·펌웨어)을 여러 Claude 에이전트가 나눠 맡아 진행하도록 만드는 하네스다.
실행 환경은 로컬 Windows PC의 **Claude Code CLI**(`claude -p`)이고, Claude Agent SDK는 쓰지 않는다.

> 새 세션은 [`docs/HANDOFF.md`](docs/HANDOFF.md)부터 읽는다. 현재 단계와 다음 할 일이 거기 있다.

## 구조

```
사용자 ─ 요구사항 에이전트(/requirements-interview) ─ spec.yaml
                                                     │  (전달 계약 검사)
                     메인 감독 에이전트 (마지막에 만듦: 최초 분할·감시·종합)
                                                     │
        ┌──────────── 요청 게시판 (Agent Bus, 98-Bus/) ────────────┐
        │  기구(mech) · 회로/PCB(sch-pcb) · 부품(parts) · BOM · 펌웨어(fw) │
        └──────────────────────────────────────────────────────────┘
```

- 서브에이전트는 메인을 거치지 않고 **게시판**으로 서로 요청을 주고받는다. 메인은 중계하지 않는다.
- 각 에이전트의 결과는 공통 JSON(`schemas/agent-result.schema.json`)으로 `projects/<p>/99-Agent/<task_id>.json`에 저장한다. 대시보드(추후)가 이것을 읽는다.

## 규칙 우선순위

1. **L1 Hard**: DFM(JLCPCB 공정 능력), 데이터시트 절대 최대 정격, ERC/DRC. 위반하면 반드시 고친다.
2. **L2 Soft**: 사용자 개발 관점 규칙 [`rules/soft-rules.md`](rules/soft-rules.md)(ID: `MECH-S04` 등). 위반할 수는 있지만 규칙 ID와 사유를 기록한다.

수치·부품번호·핀 정보에는 출처(데이터시트 URL·쪽, 조회일)를 남기고, 추측으로 채우지 않는다.

## 지금까지 만든 것

| 구성 | 상태 | 위치 |
|---|---|---|
| 요구사항 에이전트 (인터뷰 → `spec.yaml`) | 완료 | `.claude/skills/requirements-interview/` |
| spec 전달 계약·검사 | 완료 (v5) | `shared/contracts/`, `scripts/check_spec_contract.py` |
| 기구 콘셉트 (Fusion 360 STEP) | 완료 | `scripts/fusion/` |
| **Agent Bus** (요청 게시판) | 완료 | `scripts/bus*.py`, `shared/bus/` |
| **토큰 절감** (색인·요약·실행 설정) | 완료, 측정·승인 반영 | 설계 13장, `shared/bus/agents.yaml` |
| 부품 검증·회로·기구·BOM·펌웨어 에이전트 | 다음 | `.claude/agents/` (예정) |
| 메인 감독 에이전트 | 마지막 | — |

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
python scripts/bus.py run    --project <p> --agents sch-pcb,parts
python scripts/bus.py status --project <p>
python scripts/bus.py answer <req_id> <선택> --project <p>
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

## 폴더

| 경로 | 내용 |
|---|---|
| `CLAUDE.md` | 에이전트 공통 규칙 (규칙 우선순위, 작업 원칙, 프로젝트 폴더 트리) |
| `docs/` | `HANDOFF.md`(진행 상황), `architecture.md`(v0.5), `superpowers/specs·plans`(설계·구현 계획), `evaluations/`(평가·측정) |
| `rules/` | L2 Soft 규칙 |
| `schemas/` | 에이전트 결과 JSON 스키마 |
| `shared/bus/` | 게시판 등록부(topics·artifacts·pipeline·agents), 요청 스키마, 설명서 |
| `shared/contracts/` | 요구사항 → 메인 전달 계약 |
| `scripts/` | `bus.py`·`bus_core.py`·`bus_flow.py`·`bus_pipeline.py`·`bus_index.py`, `init_project.py`, `check_spec_contract.py`, `measure_baseline.py`, 시험 |
| `.claude/skills/` | `/requirements-interview` |
| `templates/` | 프로젝트 템플릿 |

개별 하드웨어 프로젝트(`projects/`)와 관리용 폴더(`_backup/`, `_trash/`, `_archive/`)는 git에 넣지 않는다. 새 프로젝트 트리는 `python scripts/init_project.py <프로젝트명>`으로 만든다.

## 시험

```
python scripts/test_bus.py                  # Agent Bus 152개 (가짜 에이전트, 비용 0)
python scripts/test_check_spec_contract.py  # 전달 계약 검사
python scripts/measure_baseline.py --dry-run  # 측정 명령만 출력 (실제 호출은 --run, 비용 발생)
```

## 개발 방식

- 설계 → 사용자 승인 → 구현 계획 → 작업별 구현의 순서로 진행한다.
- 구현은 작업마다 새 에이전트가 맡고, 검토 에이전트와 Codex(`codex exec -s read-only`)가 교차 검증한다. 마지막에 전체 검토를 한 번 더 한다.
- 정확도를 우선한다. 기존 파일은 고치기 전에 백업하고, 삭제 대신 `_trash/`로 옮긴다.
- 외부 주문·결제는 하지 않는다. 비용이 드는 실제 호출은 실행하기 전에 사용자 확인을 받는다.
