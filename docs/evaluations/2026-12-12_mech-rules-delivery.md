# 기구 사용자 설계 원칙 전달 확인 (2026-12-11~12)

목적: `rules/mech-rules.md`(MECH-S27~S42)를 mech 에이전트가 정의 파일 절차만으로 찾아 읽고, 수치까지 맞게 적용하는지 확인.
방법: 인터뷰 내용을 모르는 새 에이전트에게 측정값 10개(가상 모듈 MAG_Module_Speaker) 검토를 맡김. 정답표는 실행 전에 따로 작성. 게시판 `claude -p` 대신 같은 저장소 맥락의 새 에이전트(실제 Fusion·요청 파일 없음, 읽기만).

## 1차 (2026-12-11, mech.md 없던 브랜치, 옛 번호 S15~S31)
- CLAUDE.md → HANDOFF → 스킬 → mech-rules.md 자력 도달. 판정 가능한 9건 일치.
- 빈틈 발견: 노출 면 평평 범위, 넓은 캡 기준 → 규칙에 "미확인"으로 표시. 물림 계산식이 규칙에 없어 에이전트가 유도 → 식 추가.
- 이후 `mech-core`에 이미 MECH-S15~S26·`section.py`가 있음을 확인 → 번호를 S27~S42로, 도구를 `model_review.py`로 바꿔 mech-core 위에 다시 작성.

## 2차 (2026-12-12, mech-core + 이 변경, `.claude/agents/mech.md` 절차 그대로, 주제 mech.detail)
읽은 순서: mech.md → shared/mech/detail.md(주제 파일만) → contracts/interface.md·pcb_part.md → soft-rules.md → **mech-rules.md**(4번 추가 줄로 도달). 인터뷰 기록·HANDOFF는 읽지 않음(절차에 없음).

| # | 측정값 | 정답 | 에이전트 | 일치 |
|---|---|---|---|---|
| 1 | 범폰 포켓 Ø9.4×0.3 | warn S32 (Ø9.2), 깊이 기본 미확인 | warn S32 Ø9.2 + 깊이 ask_user(⚠ interview-test 1.5) | O |
| 2 | 힌지 반경 0.15 | warn S38 | warn S38, 예외표에 이유 없음 | O |
| 3 | USB-C 규격 치수 기준 | warn S27 | warn S27(+S23), 위치는 S12 승인 | O |
| 4 | M3×6 | warn S30/S08 | warn S30 + 길이 ask_user(⚠), M3면 물림 1.6 | O |
| 5 | 보스 6.4·통로 1.7 | warn 물림 3.6 → 2.2 | warn, 3.6 → 2.2 | O |
| 6 | 살두께 0.8 | warn S04/S29 | warn | O |
| 7 | 자석 홀 새로 그림 Ø5.6 | warn S35 | warn ×2 (공통 부품, Ø5.4) | O |
| 8 | 그릴 커버 0.5 낮음 | 사용자 확인 S37 | ask_user S37(+S13) | O |
| 9 | 리브–보스 1.7 | ok S31 | ok | O |
| 10 | Ø30 캡 스위치 1개 | warn/확인 S40 | ask_user S40 | O |

결과: 10/10 일치, 옛 번호 사용 없음, ⚠ 표시 항목은 단정하지 않고 질문으로 올림.
에이전트가 추가로 짚은 것: S08(M2 또는 M3) ↔ S30(M2 하나)의 범위 차이 → 미확인 질문(S30 범위)에 포함.

## 3차 (2026-12-12, 사용자 답 4건 반영 후, **실제 `mech` 에이전트 타입**(`.claude/agents/mech.md` 정의·도구 제한 그대로))
읽은 순서: shared/mech/detail.md → contracts/interface.md·pcb_part.md → soft-rules.md → mech-rules.md. 파일 쓰기·스크립트 실행 없음.

| # | 측정값 | 정답 | mech 에이전트 | 일치 |
|---|---|---|---|---|
| A1 | MAG 범폰 포켓 Ø9.4×0.3 | 지름 warn S32(Ø9.2), 깊이는 상황별 | warn Ø9.2, 깊이 0.3은 MAG 사례와 같아 문제 없음·이유 기록 | O |
| A4 | MAG M3×6 | warn S30 → M2×8 (질문 아님) | warn S30, M2×8 + 통로 재계산 | O |
| A8 | 그릴 커버 0.5 낮음 | warn S37 (질문 아님) | warn S37 (의도였다면 S13 승인) | O |
| A10 | Ø30 캡 스위치 1개, 가이드 없음 | 지름 기준 없음 → 설계 판단 | 기준 없음을 적용, 측정값만으론 판단 불가 → 구성 3안으로 질문 | O |
| B11 | 비MAG 제품 M2×10·M2×6 혼용 | warn S30 (제품 안 통일) | 위반 판정 + 어느 길이로 통일할지 질문 | O |
| A12 | 힌지 반경 0.15 | warn S38 | warn S38 | O |

결과: 6/6. 바뀐 규칙 4건이 모두 새 내용대로 적용됨(옛 '미확인' 근거 사용 없음).

## 남은 확인
- 게시판(`bus.py`)으로 띄운 `claude -p` mech 실행(로컬 PC, 다음 mech.detail 요청 때) — 3차에서 같은 에이전트 정의로는 확인됨
- `model_review.py`를 로컬 Fusion MCP(127.0.0.1:27182)에서 실행 (Fusion 쪽 스크립트는 2026-12-11 원격 연결로 실행 확인)
