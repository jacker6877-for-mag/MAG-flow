# 기본 맥락 측정 (claude -p 기동 플래그 조합) — 2026-11-30

상태: 측정 전. 스크립트 `scripts/measure_baseline.py` 는 `--run` 없이는 명령만 출력한다.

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
`usage.*` 이름은 [확인 필요 — 첫 실제 실행 출력으로 확정]. (`total_cost_usd`는 claude 2.1.331에서 확인됨)

측정 전.

표 읽는 법: 기준선(기본 맥락) 행 = ok 턴(첫 턴)의 비용·토큰. 비용·토큰 칸은 `ok/task/resume` 순. 조합별 합계 표 별도.
판정 열(자동): 수치 일치(3개), L2 규칙 인용(rule_id+문구), L1 항목(DFM), 도구·MCP 일치와 재개 후 설정 유지(resume 응답 JSON `{"model","tools","mcp_servers"}`을 조합 기대값과 비교; 제한 없는 조합은 판정불가). 실행 오류 턴은 답으로 판정하지 않고 "실행 오류: 사유".
실행 기록은 `docs/evaluations/<날짜>_baseline-raw.jsonl`에 한 건씩 즉시 추가되며, `--from-raw`로 표를 다시 만든다.

## 3. 탈락 조합과 사유

측정 전.

## 4. agents.yaml 값 제안

측정 전.
