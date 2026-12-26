# 완료 보고서 — PR 14 (요구사항, `claude/requirements-core-c31741`)

병합: 2026-12-26, 병합 커밋 `45893a6`. 커밋 `30a6870`, `6e11c02`, HANDOFF 병합 기록 1건.

## 목표
① spec v2 기능 이름에 기구 `interface.yaml`을 맞춘다. ② 사용자 규칙(2026-12-26) "디버그 커넥터는 필수이고, 제공 형태도 요구사항 항목"을 요구사항 단계에 넣는다.

## 만든 것
- `checklist.yaml`: `debug_connector`(형태·신호, 필수) 추가, `debug`를 필수로.
- `templates/spec.template.yaml`: `mcu.debug_connector {form, signals, position}`.
- `SKILL.md` 3단계: 디버그 커넥터 점검 한 줄. 전달 계약은 v6 그대로(사용자 선택).
- `interview-test` spec v3 (T-REQ-003): 테스트 패드 + 포고 지그, 신호 UART TX·RX, EN·IO0, 3V3·GND. 백업 `00-Spec/_archive/261226_spec_2.yaml`. (git 제외)
- 기구 `01-Case/03-PCB/interface.yaml`의 `functions[]`를 spec 이름으로 교체. 백업 `01-Backup/261226_Case.zip`. (git 제외)
- `docs/HANDOFF.md`: 5-1 기록, 6번(PCB)·13번(기구)에 후속 추가.

## 검증 결과
| 검사 | 결과 |
|---|---|
| `check_spec_contract.py` (spec v3) | 수신 가능, block 0 |
| `check_interface.py` 기능 오류 | 13건 → 1건 (디버그 패드가 `fixed_parts`에 없음) |
| 체크리스트·템플릿 YAML | 읽힘 |

## 실패했다 고친 것
- UART 디버그 기능을 MCU 모듈 U301에 묶어 검사를 통과시켰다가 사용자 지적으로 되돌렸다. 실제 디버그 패드 TP-M1~M4로 바꾸고, 빠진 것은 오류로 남겼다.
- 템플릿이 CRLF라 첫 치환이 실패해 줄바꿈을 맞춰 다시 적용했다.

## 남은 한계
- PCB에는 EN·BOOT·TXD0·RXD0 패드 4개뿐이다. 3.3V·GND 패드 추가와 지그 배열 확정이 필요하다(HANDOFF 6번).
- 디버그 패드 위치가 `interface.yaml` `fixed_parts`에 없다(HANDOFF 13번). 조립 상태에서 지그가 닿는지 확인하지 않았다.
- 깨우기 마이크는 MIC401·U401로 묶었지만(사용자 결정) 저전력 소리 감지가 그 부품으로 되는지는 확인하지 않았다.
- 계약 수준 강제는 없다: 기존 spec에 `mcu.debug_connector`가 없어도 메인은 되돌리지 않는다.
