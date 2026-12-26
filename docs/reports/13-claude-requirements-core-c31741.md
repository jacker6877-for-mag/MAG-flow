# 완료 보고서 — PR 13 (요구사항, `claude/requirements-core-c31741`)

병합: 2026-12-26, 병합 커밋 `9eef8c3`. 커밋 `71aeee4`, `c80b9c9`, HANDOFF 병합 기록 1건.

## 목표
`docs/HANDOFF.md` 5번의 1번: `interview-test` spec(계약 v5)을 요구사항 스킬 흐름으로 `functions[]`를 채워 계약 v6으로 올리고, 그 흐름이 실제로 도는지 확인한다.

## 만든 것
- `interview-test` spec v2 (T-REQ-002): `functions[]` 16개(`function`·`from`·`needs`). `projects/`는 git 제외라 PR에는 없고, 워크트리와 주 체크아웃 사본을 모두 바꿨다. 수정 전 백업 `00-Spec/_archive/261226_spec.yaml`.
- `.claude/skills/requirements-interview/SKILL.md` 4단계: 기능 합침·나눔 기준(원천 항목 하나 = 기능 하나가 기본, 같은 부품의 같은 동작만 합침).
- `docs/HANDOFF.md`: 5번의 1번 삭제, 5-1 기록, 2번 선행 조건 해제. `README.md` 요구사항 상태 한 칸.

## 검증 결과
| 검사 | 결과 |
|---|---|
| `check_spec_contract.py` (계약 v6) | 수신 가능, block 0 |
| 기능 원천 경로 | 16개 모두 `functions[].from`에 있음 |
| 사용자 승인 | 16개 최종 승인, 스피커 용도 "알림음, 음성, 음악" |

## 실패했다 고친 것
- 1차 제안은 원천 17개를 11개로 합쳤는데 사용자가 "더 잘게 나눔"으로 되돌렸다(WiFi/BLE, 마이크 2개/음성 명령, USB 충전/데이터, 포고핀 충전/감지). 스킬에 기준이 없던 것이 원인이라 기준을 추가했다.

## 남은 한계
- 새 인터뷰 전체(0~3단계)를 v6으로 돌려 본 적은 없다. 고친 스킬 문구로 다시 실행하지도 않았다.
- 기능 이름이 바뀌어 기구 `interface.yaml`과 어긋났다(`check_interface.py` 오류 13건) → PR 14에서 처리.
- 스피커 용도가 넓어져 기존 앰프·스피커 선정 확인이 필요하다(부품).
- Codex 교차 검증과 `test_check_spec_contract.py`는 돌리지 않았다(검사 코드 변경 없음).
