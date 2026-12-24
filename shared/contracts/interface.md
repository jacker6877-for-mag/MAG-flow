# interface.yaml 계약 (기구 ↔ 회로·PCB)

기구 에이전트가 쓰고 sch·mech_fit가 읽는다. **yaml이 원본**, DXF·STEP은 파생물이다 (`mech_dxf.py`가 yaml에서 DXF를 쓴다).
검사: `python scripts/check_interface.py <interface.yaml> [--root 프로젝트루트]` (오류 있으면 종료 1, 경고만이면 0).
단위 mm, 각도 도(반시계), 경로는 프로젝트 루트 기준 상대 경로. 메시지 형식 `<board>/<항목>: <이유>`.

## 형식
```yaml
version: 1
boards:                      # 보드 목록 (1장이면 하나)
- id: main
  pose: {origin: [0,0,0], rot_deg: [0,0,0]}  # 케이스 좌표계에서 보드 원점·자세
  thickness_mm: 1.6          # MECH-S20 고정
  outline:                   # 원본. 닫힌 경로, 원점 = PCB 좌하단. 호는 start_deg→end_deg 반시계
    - {line: [[3,0],[47,0]]}
    - {arc: {center: [47,3], r: 3, start_deg: -90, end_deg: 0}}
  max_height_top_mm: 8.0
  max_height_bottom_mm: 2.0
  dxf: 01-Case/03-PCB/pcb_outline.dxf          # 파생물
  mounting_holes: [{x: 3, y: 3, dia: 5.4, screw: M2}]   # MECH-S19 지름 = 볼트 + 3.4
  fixed_parts:               # 위치 = 부품 DXF 원점 = 랜드 패턴(패드·드릴) 가장 바깥 사각형 중심
    - {ref: J1, mpn: ..., type: USB-C, x: 24.0, y: 0.0, side: top|bottom, rot: 0, approved: gate_1,
       step: .../J1.step, dxf: .../J1.dxf, mate: J5}   # mate(선택): 다른 보드에 있는 상대 부품 ref
  placement_dxf: 01-Case/03-PCB/placement.dxf   # CENTER 레이어에 부품마다 POINT
  keepouts: [{name: antenna, polygon: [[38,40],[48,40],[48,48]], layers: all}]
case:                        # 케이스 좌표계 외곽(바깥면). USB 위치 검사(MECH-S18)에 쓴다
  outer: [{arc: {center: [0,0], r: 34, start_deg: 0, end_deg: 360}}]
functions:                   # spec functions[]마다 그 기능을 맡는 부품 ref (MECH-S22)
  - {function: 무선, refs: [U1]}
```

## 필드별 규칙
| 필드 | 필수 | 검사 |
|---|---|---|
| thickness_mm | 예 | MECH-S20: 1.6 (오류) |
| outline | 예 | 이어지는 선분 끝점 간격 ≤ 0.01 (닫힘) |
| dxf | 예 | 파일 존재, yaml 끝점과 DXF 끝점의 최근접 거리 ≤ 0.01 (양방향) |
| mounting_holes | 아니오 | MECH-S19: dia = 볼트(M2·M3) + 3.4 (오류). 중심이 외곽 안. MECH-S11(L2 경고): 가장 가까운 외곽 변에서 5mm 이내 + 보드 중앙 1/3 영역 밖 |
| fixed_parts | 아니오 | `expose`(선택, `top`): 외곽 변 근처가 아니어도 케이스 윗면에 개구부를 낸다 (`case_features.py`). `dxf` 존재. 같은 면 부품끼리 BODY·PADS 바운딩 박스 겹침 금지 (bottom은 x 반전 → rot → 이동). 단, 한 부품의 바운딩 박스가 다른 부품의 `OPENING` 원(빈 관통 구멍, 예: 링 엔코더 가운데) 안에 네 모서리가 모두 들어가면 겹침이 아니다. `mate`는 다른 보드에 있어야 함 |
| placement_dxf | 예 | 각 부품 (x, y)에 가장 가까운 CENTER 점과 차이 ≤ 0.01 |
| case.outer | USB 부품이 있으면 예 | MECH-S18: `type`에 usb가 들어간 부품의 몸체 변 중점 중 외벽에 가장 가까운 것이 케이스 안, 외벽까지 1.0±0.1 (오류) |
| functions | spec `functions[]`에 `needs`에 `hw`가 있는(또는 `needs`가 없는) 기능이 있으면 예 | 기능마다 refs가 있고 모두 `fixed_parts`에 있어야 함 (오류) |

부품 DXF 레이어는 `shared/contracts/pcb_part.md`. 부품 원점 = 랜드 패턴 가장 바깥 사각형 중심, Z=0 = PCB 윗면.

## 케이스 형상 항목 (`scripts/case_features.py` → `scripts/fusion/case_lib.py`)
케이스 좌표계(보드 `pose` 적용), 단위 mm. 목록은 boss → pcb_rib → opening → pocket 순서이고 `apply_features(comp, features, floor_z, wall=1.0)`도 이 순서로 적용한다 (`floor_z` = 케이스 바닥 윗면 z).
| kind | 필드 |
|---|---|
| boss | board, x, y, od(= PCB 홀 − 2×0.2), hole(1.8), `z_top`(PCB 윗면 z: 홀을 지난다), `rest_z`(PCB 아래면 z), `rest_r`(홀 반지름+1.5), `rest_w`(1.0) — 십자 리브가 PCB를 받침, rule MECH-S15/S19 |
| pcb_rib | board, offset(0.2), `z`[PCB 아래면, PCB 윗면], `inner`·`outer`(외곽 오프셋 다각형, 볼록·단순 오목만; 오프셋이 자기교차하면 ValueError), `width`(1.0, MECH-S04), rule MECH-S07/S04 |
| opening | board, ref, face(+x/-x/+y/-y/top), rect[u0,v0,u1,v1](부품 BODY 투영 + gap), `at`(변 위치 좌표: 면 법선축 값, top이면 부품 윗면 z), `depth`(외곽~벽 안쪽면 = 틈+리브 폭, top은 0), gap, rule MECH-S07 |
| pocket | board, ref, box[[x0,y0,z0],[x1,y1,z1]], gap |
부품 높이는 부품 `dxf`와 같은 경로의 `.dims.yaml`에서 읽는다 (없으면 오류). bottom 부품의 dims z는 PCB면에서 멀어지는 높이(양수).
