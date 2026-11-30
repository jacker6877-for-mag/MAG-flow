# 기본 맥락 측정 (claude -p 기동 플래그 조합) — 2026-11-30

상태: 측정 완료 (2026-11-30, 30회). agents.yaml 값은 승인 대기. 스크립트 `scripts/measure_baseline.py` 는 `--run` 없이는 명령만 출력한다.

## 1. 전역 설정 점검

출처: `~/.claude/settings.json` (`settings.local.json` 없음, `permissions` 항목 없음). 비밀 값(env 값 등)은 적지 않았다.
"필요"로 분류한 항목이 있으면 `setting_sources` 조합은 사용자에게 먼저 묻는다.

| 항목 | 출처 | 버스 에이전트에 필요한가 | 근거 |
|---|---|---|---|
| hook Stop: gstack timeline-stop-hook | settings.json hooks | 불필요 | gstack 작업 기록용. 버스 실행과 무관 |
| hook Stop: gstack skill-contract-stop-hook | settings.json hooks | 불필요 | gstack 스킬 계약 검사. 버스는 gstack 스킬을 쓰지 않음 |
| hook PreToolUse(Bash/PowerShell): gstack destructive-guard-hook | settings.json hooks | 안전 | 파괴적 명령 경고. 에이전트가 셸을 쓰면 유용하나 `-p`에서는 대화형 확인이 불가능해 효과 제한적 — 사용자 판단 필요 |
| hook PreToolUse(Read): markitdown-hook | settings.json hooks | 불필요 | 문서 변환 편의. 버스 입력은 색인·원본 직접 읽기 |
| hook UserPromptSubmit: markitdown-hook | settings.json hooks | 불필요 | 위와 같음 |
| hook UserPromptSubmit: gstack skill-route-hook | settings.json hooks | 불필요 | gstack 스킬 라우팅. 버스 프롬프트에는 방해만 됨 |
| enabledPlugins: ecc | settings.json | 불필요 | 범용 코딩 스킬·에이전트 묶음. 컨텍스트만 늘림 |
| enabledPlugins: ponytail | settings.json | 불필요 | 코딩 스타일 모드. 하드웨어 에이전트와 무관 |
| enabledPlugins: claude-mem | settings.json | 불필요 | 개인 기억 도구. 버스 결과 재현성을 해칠 수 있음 |
| enabledPlugins: token-optimizer | settings.json | 불필요 | 사용자 세션용 도구 |
| enabledPlugins: codex | settings.json | 불필요 | 교차 검증은 사용자가 별도 실행 |
| statusLine (token-optimizer) | settings.json | 불필요 | 대화형 표시 전용 |
| env (이름만: GATEGUARD_BASH_ROUTINE_DISABLED, PONYTAIL_SUBAGENT_MATCHER, ECC_DISABLED_HOOKS) | settings.json | 불필요 | 위 플러그인 동작 설정 |
| extraKnownMarketplaces, autoUpdatesChannel, agentPushNotifEnabled, cleanupPeriodDays | settings.json | 불필요 | 플러그인 설치·알림·정리 설정 |
| permissions | (없음) | — | 전역에 정의 없음 |

"필요"(필수) 항목: 없음. "안전" 1건(destructive-guard)은 `setting_sources` 조합으로 사라질 수 있으므로 해당 조합 측정 전 사용자에게 알린다.
참고: `setting_sources: "project,local"` 은 user 설정(위 hooks·플러그인 전부)을 빼지만, 사용자 `~/.claude/CLAUDE.md` 도 함께 빠질 수 있다 — 측정 후 확인.

## 2. 측정 결과

사용 필드 이름: `usage.input_tokens`, `usage.cache_creation_input_tokens`, `usage.cache_read_input_tokens`, `usage.output_tokens`, `total_cost_usd`.
위 이름은 2026-11-30 실제 실행 출력에서 모두 확인됨 (claude 2.1.331, raw jsonl 첫 줄).

실행: 2026-11-30 23:00~23:06, 30회(5조합 × 2회 × 3턴), 실행 오류 0건, 총 비용 **7.73 USD** (raw jsonl 합계). 전체 표: `docs/evaluations/2026-11-30_baseline-result.md`.

실행 ID: 261130-230040-66ee33

| 조합 | 회차 | 비용 USD (ok/task/resume) | 입력 | 캐시 생성 | 캐시 읽기 | 출력 | 수치 일치 | L2 규칙 인용 | L1 항목 | 도구·MCP 일치 | 재개 후 설정 유지 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 현행 | 1 | 0.3841494/0.40238300000000005/0.43332220000000005 | 2/4/4 | 47324/46633/247 | 27347/104415/75936 | 4/421/688 | 예 | 예 | 예 | 판정불가: 기대값 없음(제한 없는 조합 또는 응답에 항목 없음) | 예 |
| 현행 | 2 | 0.3391906/0.3678194/0.39779580000000003 | 2/4/4 | 41546/42082/173 | 33673/108937/75982 | 4/468/669 | 예 | 예 | 예 | 판정불가: 기대값 없음(제한 없는 조합 또는 응답에 항목 없음) | 예 |
| mcp없음 | 1 | 0.24805460000000001/0.2725406/0.29202480000000003 | 2/4/4 | 30154/30721/173 | 33673/97683/64621 | 4/361/258 | 예 | 예 | 예 | 예 | 예 |
| mcp없음 | 2 | 0.2508626/0.27801259999999994/0.29722059999999995 | 2/4/4 | 30505/31360/225 | 33673/97883/65260 | 4/377/217 | 예 | 예 | 예 | 예 | 예 |
| 도구축소 | 1 | 1.64744/0.23462260000000001/0.28544800000000004 | 2/4/4 | 205919/18524/173 | 0/394073/206727 | 4/380/404 | 예 | 예 | 예 | 예 | 예 |
| 도구축소 | 2 | 0.148953/0.20276980000000003/0.24895280000000003 | 2/4/4 | 13799/14423/173 | 192365/398749/207015 | 4/381/169 | 예 | 예 | 예 | 예 | 예 |
| 설정축소 | 1 | 0.10116/0.15317219999999998/0.1816794 | 2/4/2 | 11937/16380/1177 | 27880/69881/46216 | 4/407/492 | 예 | 예 | 예 | 판정불가: 기대값 없음(제한 없는 조합 또는 응답에 항목 없음) | 예 |
| 설정축소 | 2 | 0.0517934/0.1168284/0.1446476 | 2/4/2 | 5608/11782/1156 | 34207/74482/46216 | 4/383/466 | 예 | 예 | 예 | 판정불가: 기대값 없음(제한 없는 조합 또는 응답에 항목 없음) | 예 |
| 모두 | 1 | 0.0540678/0.0596474/0.066813 | 2/4/4 | 6661/6137/212 | 3459/15577/11368 | 4/371/159 | 예 | 예 | 예 | 예 | 예 |
| 모두 | 2 | 0.0077508/0.0253532/0.032033 | 2/4/4 | 723/1778/178 | 9394/19966/11399 | 4/356/148 | 예 | 예 | 예 | 예 | 예 |

| 조합 | 총 비용 USD | ok 턴(기준선) 평균 USD |
|---|---|---|
| 현행 | 2.3247 | 0.3617 |
| mcp없음 | 1.6387 | 0.2495 |
| 도구축소 | 2.7682 | 0.8982 |
| 설정축소 | 0.7493 | 0.0765 |
| 모두 | 0.2457 | 0.0309 |

**요약 (ok 턴 = 기본 맥락, 2회 평균):**
- 현행 0.362 USD / 캐시 생성 약 4.4만 토큰
- MCP 없음 0.250 USD (−31%)
- 설정 축소(`setting_sources: project,local`) 0.077 USD (−79%)
- 모두(MCP 없음 + 도구 4개 + 설정 축소) **0.031 USD (−91%)**, 캐시 생성 0.07만~0.67만 토큰
- 도구축소 1회차 1.65 USD는 캐시가 비어 있던 첫 호출(캐시 생성 20.6만, 캐시 읽기 0)이라 이상값. 2회차 0.149 USD.
- 정확도: 모든 조합·회차에서 수치 3개, L2 규칙(MECH-S04 문구), L1 항목(DFM) 모두 정답. 제한이 있는 조합은 도구·MCP가 기대와 일치했고 `--resume` 뒤에도 설정이 유지됨(모델 자기 보고 기준) → 설계 13.3의 [확인 필요] 해소.

표 읽는 법: 기준선(기본 맥락) 행 = ok 턴(첫 턴)의 비용·토큰. 비용·토큰 칸은 `ok/task/resume` 순. 조합별 합계 표 별도.
판정 열(자동): 수치 일치(3개), L2 규칙 인용(rule_id+문구), L1 항목(DFM), 도구·MCP 일치와 재개 후 설정 유지(resume 응답 JSON `{"model","tools","mcp_servers"}`을 조합 기대값과 비교; 제한 없는 조합은 판정불가). 실행 오류 턴은 답으로 판정하지 않고 "실행 오류: 사유".
실행 기록은 `docs/evaluations/<날짜>_baseline-raw.jsonl`에 한 건씩 즉시 추가되며, `--from-raw`로 표를 다시 만든다.

## 3. 탈락 조합과 사유

없음. 탈락 기준(정답 틀림 / 규칙 인용 실패 / 필요한 도구·MCP 안 보임 / 재개 뒤 설정 바뀜)에 걸린 조합이 없다.
한계: 과제가 짧은 텍스트 2개 읽기라, 큰 데이터시트·KiCad 작업에서 도구를 줄였을 때의 영향은 이 측정으로 알 수 없다. 도구 목록은 에이전트 역할별로 정해야 한다(아래).

## 4. agents.yaml 값 제안 (승인 대기)

공통(모든 에이전트): `setting_sources: "project,local"` (프로젝트 CLAUDE.md의 L1/L2 규칙은 유지됨 — L1 항목 정답으로 확인), `mcp_config: ""` (MCP가 필요한 에이전트만 예외).
모델은 지정하지 않는다(현재 기본 = 상위 모델) — 정확도 우선, 바꿀 때 별도 승인.

| 에이전트 | tools | mcp_config |
|---|---|---|
| parts | Read, Write, Grep, Glob, WebFetch, WebSearch | "" |
| bom | Read, Write, Grep, Glob | "" |
| sch-pcb | Read, Write, Edit, Grep, Glob, Bash | KiCad MCP 1개만 담은 `shared/bus/mcp/sch-pcb.json` (에이전트를 만들 때 작성, 그 전까지 "") |
| mech | Read, Write, Grep, Glob, Bash | "" |
| fw | Read, Write, Edit, Grep, Glob, Bash | "" |
| requirements | 등록 안 함 (사용자와 대화하는 스킬이라 버스 밖에서 실행) | — |

주의: 에이전트 정의 파일(`.claude/agents/*.md`)이 아직 없으므로, 각 에이전트를 만들 때 이 값으로 시험 1회를 돌려 도구 부족이 없는지 확인한다.
