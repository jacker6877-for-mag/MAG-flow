# 부품 치수 파일 (`<mpn>.dims.yaml`)

기구 에이전트가 부품 STEP·DXF를 만드는 원본(D3). 검사: `python scripts/check_pcb_part.py <dims.yaml> [<part.dxf>]`.
예시: `scripts/fixtures/pcb_part/TYPE-C-31-M-12.dims.yaml`.

| 필드 | 내용 |
|---|---|
| `mpn`, `datasheet` | 부품번호, 데이터시트 경로(프로젝트 루트 기준). 필수 |
| `body[]` | `{box: {x:[a,b], y:[a,b], z:[a,b]}, p}` 또는 `{cyl: {x, y, r, z:[z0,z1]}, p}` |
| `pads[]` | `{name, x, y, w, h, p}` 패드 중심·크기 |
| `holes[]` | `{x, y, dia, p}` |
| `openings[]` | 선택. `{x, y, dia, p}` 부품 안 빈 관통 구멍(링 엔코더 가운데 등) → DXF `OPENING` 원. 그 안에 다른 부품을 두면 `check_interface` 겹침에서 빠진다 |
| `pin1` | 1번 핀 패드 이름 (pads에 있어야 함) |

규칙
- 모든 항목에 데이터시트 쪽 번호 `p` 필수. 없으면 `<항목>: 출처 쪽 없음`.
- 원점 = 패드 패턴 중심(모든 패드를 감싼 사각형 중심, 허용 0.005mm), Z=0 = PCB 윗면, 단위 mm.
- DXF 레이어: `BODY`, `PADS`, `CENTER`(원점 십자 1mm), `PIN1`(pin1 패드 중심 원 Ø0.3), `HOLES`. DXF는 `mech_dxf.part_dxf`가 yaml에서 쓴다.
- 배치 변환: side=bottom이면 x 반전 → rot° 반시계 → (x, y) 이동 (`mech_dxf.place_point`).

KiCad 연결 (2026-12-05 KiCad 10.0.0 렌더로 확인, TYPE-C-31-M-12)
- STEP은 footprint에 offset 0 / rotate 0 / scale 1 그대로 붙인다. 모델을 미리 뒤집지 않는다 (뒷면 배치도 KiCad가 footprint와 함께 뒤집음).
- 이 문서·interface.yaml·DXF의 2D 좌표는 Y 위쪽, KiCad 보드·footprint 좌표는 Y 아래쪽이다. 패드·구멍·외곽·keepout을 KiCad로 옮길 때 (x, y) → (x, -y).
- 회전: 기구 각도는 Y 위 기준 반시계다. rot ≠ 0이면 KiCad 렌더(`kicad-cli pcb render`)로 모델과 패드가 함께 돌았는지 확인한다.
