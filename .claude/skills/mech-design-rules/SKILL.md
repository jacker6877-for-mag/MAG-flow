---
name: mech-design-rules
description: 사용자의 기구 설계 원칙(MECH-S01~S42)으로 Fusion 360 기구를 설계하거나 검토한다. 케이스·하우징·결합부·나사 체결·공차·힌지·버튼·스냅·기어를 새로 만들거나, 사용자가 열어 둔 기존 모델의 치수·간극이 원칙에 맞는지 확인할 때 사용한다.
---

# 기구 설계 원칙 적용

사용자 기구 설계 원칙을 설계와 검토에 적용한다. 상세 원칙은 사용자 인터뷰(2026-12-11, 사용자가 직접 설계한 MAG 모듈 5종)에서 나왔다.
게시판으로 뜬 `mech` 에이전트는 `.claude/agents/mech.md` 절차를 따르고, 이 스킬은 같은 규칙을 대화형 작업(사용자와 함께 모델을 보며 설계·검토)에 쓴다.

## 먼저 읽을 것
1. `rules/mech-rules.md` — MECH-S27~S42. 맨 위 "핵심 원칙 10개"를 먼저 적용한다.
2. `rules/soft-rules.md` — MECH-S01~S26 (기본·배치·출력 규칙).
3. 판단이 애매할 때만 `docs/research/2026-12-11_mech-design-interview.md` (원본 답·측정값·모듈별 사례).

## 설계할 때
- 치수를 숫자로 박지 말고 **기준 부품/벽 두께 + 공차** 식으로 만든다 (MECH-S27). Fusion 사용자 파라미터나 수식으로 남긴다.
- 간극은 MECH-S28 표에서 고른다. 표에 없는 상황이면 MECH-S07 기본값(끼움 0.2·적층 0.1)을 쓰고 `checks[]`에 "규칙에 없는 상황"으로 남긴다.
- 새 모듈의 결합부는 `Case_Magnetic_Guide`를 그대로 가져온다 (MECH-S35). 새로 그리지 않는다.
- 부품을 추가하기 전에 기존 부품에 역할을 겹칠 수 있는지 먼저 본다 (MECH-S39).
- 체결은 M2×8 접시머리. 머리 통로 깊이는 "상판 태핑홀에 약 4mm 물림"에서 역산한다 (MECH-S30 계산식).

## 검토할 때
- **에이전트가 만든 STEP** (게시판 작업): `mech.md`·`shared/mech/detail.md` 절차대로 `measure.py` → `mech_check.py`, 단면도는 `scripts/fusion/section.py <조립 STEP>`. 사용자 문서를 건드리지 않는다 (D23).
- **사용자가 Fusion에 열어 둔 기존 모델** (대화형 검토, 사용자가 요청할 때만): 읽기 전용 도구 `scripts/fusion/model_review.py`.
  1. 구조: `python scripts/fusion/model_review.py structure --out <작업폴더>/structure.json` — 부품, 피처, 스케치 치수, 홀.
  2. 맞닿는 곳마다 단면: `python scripts/fusion/model_review.py section --axis x --at <mm> --out <작업폴더>/sec.json [--match 이름1,이름2]`
     → `python scripts/fusion/model_review.py plot <작업폴더>/sec.json <작업폴더>/sec.png --xlim a b --ylim c d`
     단면 좌표에서 간극을 직접 계산한다 (선끼리의 거리). 스크린샷만 보고 판단하지 않는다.
- 간극마다 MECH-S07·S28과 비교한다. 다르면 표의 예외 이유에 해당하면 pass(이유 기록), 아니면 `checks[]`에 `{name: <MECH ID>, level: L2, result: warn, detail: "<위치>: 측정 <값> / 규칙 <값>"}`.
- 주의 (인터뷰에서 확인된 함정):
  - **구성선 원·선**은 형상이 아니다 (MECH-S34).
  - **모델링되지 않은 부품**(택트 스위치 등)이나 **임의 치수로 만든 부품**(카메라 모듈 등)이 있을 수 있다. 그 주변 치수는 확정으로 단정하지 말고 사용자에게 확인한다.
  - 수식 안의 숫자(예: `-4 mm + 0.35 mm + 2.05 mm`)는 의미가 드러나지 않을 수 있다. 결과값과 목적(예: 나사 물림 4mm)으로 판단한다.
- 사용자에게 물을 때는 단면 그림에 번호를 붙여 보여 주고(MECH-S26), "제 추측은 (a)… (b)…" 식의 선택형으로 묻는다 (휴대폰 답변 기준).

## 알려진 수정 대상 (사용자 MAG 모듈, 2026-12-11)
- 카메라 힌지 반경 간극 0.15 → 0.2 (MECH-S38)
- LCD 유리 – 프레임 옆 간극 0.05 → 0.15 (MECH-S28)
- 배터리 커버 내경·카메라 구멍/돌출: 실물 확인 후 확정
- Dock 앞쪽 커넥터 1개 → 2개 여부 검토 중
- LCD 열림 65°: 모델에서 스토퍼 각도 미확인

## 규칙에 아직 없는 것 (사용자에게 물을 것)
- MECH-S37 "화면·렌즈 면 평평"이 다른 노출 커버(스피커 그릴 등)에도 적용되는지
- MECH-S40 택트 스위치를 3개로 늘리는 "넓은 캡"의 지름 기준
- MECH-S30 M2×8 통일이 모든 제품 기본인지 MAG 시리즈만인지 (interview-test 탑캡은 M2×16 승인)
- MECH-S32 범폰 포켓: 얕게(0.3, MAG) / 깊게(1.5, interview-test) 중 기본
