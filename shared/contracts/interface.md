# interface.yaml 계약 (기구 ↔ 회로·PCB)

기구 에이전트가 쓰고 sch-pcb·mech_fit가 읽는다. **yaml이 원본**, DXF·STEP은 파생물이다 (`mech_dxf.py`가 yaml에서 DXF를 쓴다).
검사: `python scripts/check_interface.py <interface.yaml> [--root 프로젝트루트]` (오류 있으면 종료 1, 경고만이면 0).
단위 mm, 각도 도(반시계), 경로는 프로젝트 루트 기준 상대 경로. 메시지 형식 `<board>/<항목>: <이유>`.

## 형식
```yaml
version: 1
boards:                      # 보드 목록 (1장이면 하나)
- id: main
  pose: {origin: [0,0,0], rot_deg: [0,0,0]}  # 케이스 좌표계에서 보드 원점·자세
  thickness_mm: 1.6
  outline:                   # 원본. 닫힌 경로, 원점 = PCB 좌하단. 호는 start_deg→end_deg 반시계
    - {line: [[3,0],[47,0]]}
    - {arc: {center: [47,3], r: 3, start_deg: -90, end_deg: 0}}
  max_height_top_mm: 8.0
  max_height_bottom_mm: 2.0
  dxf: 01-Case/03-PCB/pcb_outline.dxf          # 파생물
  mounting_holes: [{x: 3, y: 3, dia: 2.2, screw: M2}]
  fixed_parts:               # 위치 = 부품 DXF 원점 = 패드 패턴 중심 (모든 패드를 감싼 사각형 중심)
    - {ref: J1, mpn: ..., type: USB-C, x: 24.0, y: 0.0, side: top|bottom, rot: 0, approved: gate_1,
       step: .../J1.step, dxf: .../J1.dxf, mate: J5}   # mate(선택): 다른 보드에 있는 상대 부품 ref
  placement_dxf: 01-Case/03-PCB/placement.dxf   # CENTER 레이어에 부품마다 POINT
  keepouts: [{name: antenna, polygon: [[38,40],[48,40],[48,48]], layers: all}]
```

## 필드별 규칙
| 필드 | 필수 | 검사 |
|---|---|---|
| outline | 예 | 이어지는 선분 끝점 간격 ≤ 0.01 (닫힘) |
| dxf | 예 | 파일 존재, yaml 끝점과 DXF 끝점의 최근접 거리 ≤ 0.01 (양방향) |
| mounting_holes | 아니오 | 중심이 외곽 안. MECH-S11(L2 경고): 가장 가까운 외곽 변에서 5mm 이내 + 보드 중앙 1/3 영역 밖 |
| fixed_parts | 아니오 | `expose`(선택, `top`): 외곽 변 근처가 아니어도 케이스 윗면에 개구부를 낸다 (`case_features.py`). `dxf` 존재. 같은 면 부품끼리 BODY·PADS 바운딩 박스 겹침 금지 (bottom은 x 반전 → rot → 이동). `mate`는 다른 보드에 있어야 함 |
| placement_dxf | 예 | 각 부품 (x, y)에 가장 가까운 CENTER 점과 차이 ≤ 0.01 |

부품 DXF 레이어: `BODY`, `PADS`, `CENTER`, `PIN1`, `HOLES`. 부품 원점 = 패드 패턴 중심, Z=0 = PCB 윗면.
