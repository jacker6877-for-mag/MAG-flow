# 새 세션 브리프 — 메인 감독 에이전트 설계 (2026-11-28)

> 사용법: Jacker_Desk PC에서 이 저장소를 연 Claude Code 세션에 아래 "프롬프트"를 붙여 넣는다.
> 먼저 `CLAUDE.md` → `docs/HANDOFF.md`를 읽게 되어 있다.

## 프롬프트

메인 감독 에이전트를 설계하자. 구현 전에 설계부터 함께 정한다(superpowers:brainstorming → 설계 문서 승인 → writing-plans).

**만들 것**: 승인된 `projects/<프로젝트>/00-Spec/spec.yaml`을 받아
1. 전달 계약 검사(`python scripts/check_spec_contract.py <spec.yaml> --json <out>`, 규칙 `shared/contracts/spec.md`, 계약 v5),
2. 담당 에이전트(기구 mech / 회로·PCB sch-pcb / 부품 parts / BOM bom / 펌웨어 fw)별 Task 분배 — block이면 요구사항 에이전트로 되돌림, route 항목은 owner별 "미정 해결" Task, 그 값에 기대는 Task는 보류,
3. 각 Task 결과 JSON(`schemas/agent-result.schema.json`, `projects/<프로젝트>/99-Agent/<task_id>.json`)을 모아 진행·게이트를 관리한다.

**먼저 읽을 것**: `docs/HANDOFF.md`(현재 단계), `docs/architecture.md` 4장 파이프라인(부품 1차 ∥ 기구 콘셉트 → 게이트1 → interface.yaml → 회로도 ∥ 기구 상세 → 부품 2차 → PCB → 핀맵 동결 → 펌웨어 ∥ BOM → 결정적 검증 → Codex 교차 검증 → 최종 승인), 2장 C(충돌 우선순위, Task별 최대 반복 3회), 0장(승인은 `needs_approval` 종료 → `--resume` 재개, Claude Code CLI, Agent SDK 미사용), `shared/contracts/spec.md`.

**시험 데이터**: 승인된 spec 2개 — `projects/test-product/00-Spec/spec.yaml`(v5), `projects/interview-test/00-Spec/spec.yaml`(v1). 둘 다 계약 v5 통과(block 0).

**설계에서 먼저 정할 것 (사용자에게 물을 것)**
- 메인을 지금 만들려는 이유와 당장 할 수 있어야 하는 일: 담당 에이전트는 아직 하나도 없다(`.claude/agents/` 비어 있음). 계획(Task 목록·의존성·보류)만 세우는 메인인지, 담당 에이전트를 실제로 실행하는 메인인지.
- 실행 형태: 대화창 스킬(사용자 질문 가능) vs `claude -p` 헤드리스(추후 대시보드가 호출, 서브에이전트는 사용자에게 질문 불가).
- 형상관리: 하네스 자동 커밋 vs 에이전트 (git은 아직 init 안 됨, 백업은 `_backup/YYMMDD*/` 폴더 복사).

**지킬 것**: `CLAUDE.md`의 규칙(L1 Hard > L2 Soft, 출처 필수, 수정 전 백업, 삭제 대신 `_trash/`, 외부 주문 금지, 한국어, 질문은 선택형).

## 배경 (이 세션 밖에서 정해진 것)
- 요구사항 에이전트(`/requirements-interview`)는 2026-11-28 완료: 체크리스트 87항목, 계약 v5, Fusion 콘셉트 시안·분해도·간섭 검사, 시험 인터뷰로 찾은 문제 6건 수정.
- Fusion 360은 멈추면 강제 종료 후 재실행해 작업을 계속한다(`scripts/fusion/run_fusion.py`에 구현, 사용자 지시).
- 이전 세션에서 부품 검증·PCB 피드백 서브에이전트 결과가 `projects/interview-test/00-Spec/01-Concept/parts_feedback.md`, `pcb_feedback.md`에 남아 있다 — 부품 검증 에이전트를 만들 때 출발점.

## Jacker_Desk에서 필요한 준비
- 이 저장소 폴더 전체가 그 PC에 있어야 한다(현재 git 없음 → 폴더 복사 또는 NAS 공유).
- 시험 데이터만 읽는 설계 단계에는 KiCad·Fusion이 필요 없다. 계약 검사기는 Python + PyYAML 필요.
