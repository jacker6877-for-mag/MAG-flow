# 조사 — 하드웨어 개발 에이전트 워크플로우에 맞는 멀티 에이전트 협업 패턴 (2026-11-29)

> 목적: 에이전트 간 통신 게시판 설계(`docs/superpowers/specs/2026-11-29-agent-bus-design.md`)에 쓸 패턴 선정.
> 사용자 지시: "fan-in/out은 예시일 뿐, 우리 워크플로우 에이전트 구조에 맞는 것을 조사하고 적용. 조사 결과는 Codex와 교차 검증."
> 교차 검증: `docs/evaluations/2026-11-29_multi-agent-patterns_codex.md`
> 출처 조회일: 모두 2026-11-29

## 1. 우리 워크플로우의 성질 (패턴을 고르는 기준)

| # | 성질 | 근거 |
|---|---|---|
| W1 | 큰 순서는 정해져 있음: 부품1차∥기구콘셉트 → 게이트1 → interface → 회로∥기구상세 → 부품2차 → PCB → 핀맵 동결 → 펌웨어∥BOM → 검증 → 최종 승인 | architecture 4장 |
| W2 | 일부 작업은 **서로 물려 있음**(coupled): 기구↔PCB(외곽·커넥터·높이), 회로↔부품(선정↔검증), PCB↔펌웨어(핀맵) | architecture 1장 위험 2·3, PCB-S07 |
| W3 | 여러 에이전트가 같은 **공유 산출물**을 본다: spec.yaml, interface.yaml, 핀맵, BOM | architecture 5장 |
| W4 | 역할(담당)은 고정돼 있다: mech / sch-pcb / parts / bom / fw | spec 계약 route owner |
| W5 | 품질이 비용·시간보다 우선. 결정적 게이트(ERC/DRC/DFM) → Codex 교차 검증 → 사람 승인 | 사용자 결정 2026-11-29, architecture 2장 B3 |
| W6 | 에이전트는 한 번 실행하고 끝남(`claude -p`), 실행 중 사람에게 질문 불가 | 0장, 요구사항 스킬 |
| W7 | 하위 에이전트를 **개별로**도 쓴다 | 사용자 요구 2026-11-29 |
| W8 | 하나가 바뀌면 다른 쪽 재작업이 생긴다 (예: 핀맵 변경 → 펌웨어 재작업) | PCB-S07 |

## 2. 조사한 패턴

| 패턴 | 요점 | 출처 |
|---|---|---|
| Orchestrator–subagent (중앙 분배) | 리더가 나누고 맡기고 합침. 단순하지만 리더가 정보 병목, 하위 간 발견이 중계 중 유실 | Anthropic [1], 실무 정리 [2] |
| Generator–verifier | 생성 → 기준으로 검증 → 반려 시 피드백 반복. 기준이 명확해야 하고 반복 상한·대안(사람에게) 필요 | Anthropic [1] |
| Agent teams (공유 큐 + 상주 작업자) | 작업자가 큐에서 가져가 오래 작업. 중간 발견 공유가 어려워 충돌을 놓침 | Anthropic [1] |
| Message bus (pub/sub) | 주제 구독, 라우터가 전달. 에이전트 추가가 쉬움. 연쇄 추적이 어렵고 라우팅 실수로 조용히 유실 → 로그·상관 ID 필수 | Anthropic [1], Microsoft [3] |
| Shared state / Blackboard | 공유 저장소에 읽고 씀(HEARSAY-II 유래). 중복 작업·동시 쓰기(잠금·버전·분할로 해결), **서로 반응하며 끝나지 않는 루프**가 핵심 위험 → 수렴 조건·결정자 필요 | Anthropic [1], arXiv 2507.01701 [4] |
| SOP + 산출물 구독 (MetaGPT) | 표준 절차 순서대로 역할이 산출물(PRD, 설계서…)을 내고, 다른 역할은 공유 메시지 풀에서 **역할 프로필에 따라 구독**해 반응(3.2절, 예: Architect는 PRD). 선행 의존이 모두 오면 실행. 단점: SOP를 순차로 따르고 역할 간 재계획 수단이 없음. [6]은 이를 "static assignments may struggle when new dependencies emerge"로 지적 | arXiv 2308.00352 [5], arXiv 2605.06320 [6] |
| Task / Progress ledger (Magentic-One) | 감독이 **Task ledger**(계획, 확인된 사실, 찾을 사실, 추정)와 **Progress ledger**(완료 여부, 진척 없음·반복 감지, 다음 담당)를 유지. 진척이 없으면 계획을 다시 세움 | Microsoft Research [7], arXiv 2411.04468 [8] |
| Contract Net (공고–입찰–낙찰) | 관리자가 작업을 공고하면 가능한 에이전트가 입찰, 최적 입찰자에게 낙찰. 수행 불가 시 취소 통보 | Smith 1980 [9], Wikipedia [10] |
| Sequential / Concurrent / Group chat / Handoff | 고정 순서 파이프라인 / 같은 작업 병렬 / 관리자 주재 대화 / 문맥에 따라 제어권 이양 | Microsoft Learn [3][11] |
| DSM (설계 구조 행렬) | 작업 간 정보 의존을 행렬로. **물린(coupled) 작업 묶음**은 반복이 필연 → 묶음 안에서만 반복을 허용하고 늦은 피드백을 줄이도록 순서 배치 | MIT [12], Browning [13], UMD [14] |
| ECAD–MCAD 협업 (IDX) | 기준선(baseline)을 먼저 맞추고, 이후 변경은 **제안(proposal) → 상대가 수락/거절 → 응답 파일**. 변경마다 메모·이력 | Altium [15], PTC [16], Siemens [17] |

Anthropic [1]은 패턴을 "서로 배타적이지 않은 구성 요소"로 보고 **가장 단순한 것으로 시작해 한계가 보일 때 바꾸라**고 권한다. 정해진 순서는 orchestrator, 사건에 따라 경로가 달라지면 bus, 발견을 쌓아 가면 shared state.

## 3. 우리 워크플로우에 대응 (적용안)

| 층 | 적용 패턴 | 맞는 성질 | 적용 방식 |
|---|---|---|---|
| ① 큰 흐름 | **SOP 단계 + 게이트** (MetaGPT SOP / Sequential) | W1, W5 | 파이프라인 단계와 게이트 1~3을 그대로 SOP로. 메인(나중)이 단계 시작 요청을 올림. 메인 없이 쓸 때는 사용자가 단계 요청을 직접 올림 |
| ② 작업 배정 | **고정 주제 등록부** (pub/sub의 구독). Contract Net 입찰은 **쓰지 않음** | W4, W7 | 역할이 고정이라 입찰이 줄 이점이 없고, 입찰마다 LLM 호출 + 비결정성이 생김. 대신 Contract Net의 "수행 불가 통보"만 가져와 `blocked`/`unhandled`로 |
| ③ 중간 요청 | **Message bus (요청–응답)** | W2, W6 | 작업 중 다른 담당 값이 필요하면 요청을 올리고 `waiting`으로 끝남 → 답이 오면 재개. 상관 ID(`root`/`parent`)와 이벤트 로그로 추적성 보완 [1] |
| ④ 공유 산출물 | **Blackboard + 단일 작성자 + 제안/수락 (IDX 방식)** | W3 | 산출물마다 작성자 1명. 다른 담당은 변경 **제안**을 올리고 작성자가 수락/거절 + 사유. 기준선 버전(해시) 기록 |
| ⑤ 변경 전파 | **산출물 구독 (MetaGPT식)** | W8 | "핀맵 변경됨", "interface.yaml 변경됨" 같은 산출물 갱신 사건을 구독한 담당에게 재확인 요청 자동 생성 (예: 핀맵 → fw, interface → sch-pcb·mech) |
| ⑥ 물린 작업 반복 | **DSM 묶음 + 수렴 조건** | W2 | 물린 쌍(기구↔PCB, 회로↔부품, PCB↔펌웨어)만 서로 요청을 주고받는 반복 허용. 끝나는 조건: 상대가 수락 / 같은 제안이 다시 나옴(진척 없음) / 왕복 3회 → **결정자 = 사용자**(충돌 우선순위 안전>DFM>기구 기능>디자인>단가를 근거로 제시) [1] |
| ⑦ 품질 | **Generator–verifier** | W5 | 각 Task 끝: 결정적 게이트(L1) → Codex 교차 검증 → 사람 승인. 검증 기준 = L1 규칙 + L2 규칙 ID. 반려는 피드백과 함께 같은 담당에게 재요청(attempt 상한 3) |
| ⑧ 감시·종합 (메인, 나중) | **Task ledger + Progress ledger** (Magentic-One) | W1, W5 | Task ledger = 계획(단계·요청 목록) + 확인된 사실 + 미확인(`open_items`, `inferred`) — spec 등록부와 그대로 연결. Progress ledger = `events.jsonl`에서 진척 없음·반복 감지 → 사용자에게 보고·계획 수정 |

**쓰지 않는 것**: Group chat (Microsoft [3]은 오히려 투명성·감사성이 좋다고 본다. 제외 이유는 대화 루프 제어가 어렵고, 3개 이하 권장, 완료 판단 기준이 없다는 점이며, 우리 흐름처럼 결정적인 경우 "deterministic workflows"를 권한다), Handoff(제어권 이양 — 우리 에이전트는 실행 단위로 끝남), Agent teams의 상주 작업자(W6와 맞지 않음), Contract Net 입찰(②).

## 4. 남는 위험

- 산출물 구독(⑤)은 연쇄 재작업을 부를 수 있음 → 구독 반응도 같은 `root`·깊이·순환 규칙 적용
- SOP 고정 순서의 약점(중간 계획 수정 어려움 [6]) → Progress ledger(⑧)의 "진척 없음 → 재계획"으로 보완. 메인이 없는 동안에는 사용자가 결정
- 시간·비용 상한 보류(사용자 결정) → 반복 종료는 ⑥의 수렴 조건과 attempt 상한에만 의존. `usage` 기록으로 나중에 상한 결정

## 5. Codex 교차 검증 결과와 반영 (원문: `docs/evaluations/2026-11-29_multi-agent-patterns_codex.md`)

| 지적 | 반영 |
|---|---|
| 가장 큰 누락: **워크플로우 DAG(의존성 스케줄링) + stage-gate**. W1은 직렬 SOP가 아니라 병렬·의존이 섞인 흐름 | ①을 "SOP"에서 **단계 DAG + 게이트**로 바꿈. 단계마다 필요한 선행 산출물을 적어, 단독 실행도 "선행 산출물이 있으면 시작, 없으면 blocked" |
| DSM은 실행 패턴이 아니라 분석 기법 | ⑥은 "DSM으로 물린 쌍을 정하고, 그 쌍에만 반복 허용"으로 표현 정리 |
| ⑤ 변경마다 자동 재작업 요청은 연쇄·중복 위험 | 첫 구현은 **영향 받는 담당에 "재검토 필요" 표시만**, 실행은 사람이 결정. 자동 생성은 영향 분석·중복 병합·오래된 요청 취소 규칙이 생긴 뒤 |
| ⑥ 왕복 3회는 그 반복만 끝낼 뿐 **전체 종료를 보장하지 않음** (시간·비용 상한 없음) | root 단위 전체 실행 횟수 상한 — 사용자 결정 필요(시간·비용 보류와 관계). 사용자 답을 기다리는 상태는 "멈춤(paused)"으로 명시해 무한 루프와 구분 |
| ⑧ ledger를 메인 전용으로 두면 개별 사용과 충돌 | ledger = **게시판 상태 자체**(요청 파일 + 단계 DAG 상태). 메인 없이도 상태 확인·재개 가능. 메인은 나중에 판단·요약만 얹음 |
| `events.jsonl`만으로는 이벤트 소싱이 아님 | 상태 원천은 요청 파일, `events.jsonl`은 **감사 로그**로 정의 |
| ⑦ 모든 작업에 L1→Codex→사람은 과함 | 산출물 유형별 필수 검사를 각 에이전트를 만들 때 정함 |
| Set-based concurrent engineering(후보를 여럿 유지) — 적합성은 추측 | 부품 1차 선정에서 후보 여럿 유지는 parts 에이전트 설계 때 검토 |
| 2장 일부 설명 과장(bus 유실은 구현 위험, Group chat 판단은 우리 선택) | 해당 표현은 이 문서 기준 "우리 판단"으로 읽음 |

## 출처
1. Anthropic, "Multi-agent coordination patterns: Five approaches and when to use them" (2026-04-10) — https://claude.com/resources/articles/multi-agent-coordination-patterns
2. DEV Community, "Multi-agent orchestration patterns: a practical guide" — https://dev.to/rosgluk/multi-agent-orchestration-patterns-a-practical-guide-2ap7
3. Microsoft Azure Architecture Center, "AI agent orchestration patterns" — https://learn.microsoft.com/azure/architecture/ai-ml/guide/ai-agent-design-patterns
4. "Exploring Advanced LLM Multi-Agent Systems Based on Blackboard Architecture" — https://arxiv.org/pdf/2507.01701
5. Hong et al., "MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework" (ICLR 2024) — https://arxiv.org/pdf/2308.00352
6. "Improving the Efficiency of Language Agent Teams with Adaptive Task Graphs" — https://arxiv.org/pdf/2605.06320
7. Microsoft Research, "Magentic-One: A Generalist Multi-Agent System for Solving Complex Tasks" — https://www.microsoft.com/en-us/research/articles/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks
8. Fourney et al., Magentic-One — https://arxiv.org/html/2411.04468v1
9. R. G. Smith, "The Contract Net Protocol" (IEEE Trans. Computers, 1980) — https://www.cs.ucf.edu/~lboloni/Teaching/EEL6788_2008/papers/The_Contract_Net_Protocol_Dec-1980.pdf
10. Wikipedia, "Contract Net Protocol" — https://www.Wikipedia.org/wiki/Contract_Net_Protocol
11. Microsoft Learn, Agent Framework orchestrations — https://learn.microsoft.com/agent-framework/workflows/orchestrations
12. Eppinger et al., MIT Sloan WP 3569 (DSM) — https://dspace.mit.edu/bitstream/handle/1721.1/2468/swp-3569-29894176.pdf?sequence=1
13. Browning, CERA 1998 — https://dspace.mit.edu/bitstream/handle/1721.1/84143/CP_cera98.pdf?sequence=1
14. UMD, Design Structure Matrices Tutorial — https://user.eng.umd.edu/~austin/nsf-crcd/ds-matrices.html
15. Altium, IDX Support — https://altium.com/documentation/altium-designer/idx-support?version=17
16. PTC Creo, Proposing Incremental Changes from ECAD — https://support.ptc.com/help/creo/creo_plus/usascii/electrical_design/ecad/Proposing_Incremental_Changes_from_ECAD.html
17. Siemens, "Closing the loop: ECAD-MCAD collaboration" (2025-11-17, 마케팅 자료) — https://blogs.sw.siemens.com/electronic-systems-design/2025/11/17/closing-the-loop-ecad-mcad-collaboration/

> 주의: [2][17]은 실무 블로그·벤더 마케팅 자료라 주장 강도를 낮춰 읽음. [1]·[3]·[5]·[6]은 원문을 읽음(2026-11-29 재검증, [6]은 LATTE: 의존성 DAG를 실행 중 수정. 단 구조를 미리 아는 과제에서는 정적 그래프와 비슷 → 우리는 정적 DAG로 충분). 나머지는 검색 결과 요약 기준. 재검증: `docs/evaluations/2026-11-29_codex-findings_recheck.md`.
