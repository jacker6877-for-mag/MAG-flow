# 부품 치수 파일 (`<mpn>.dims.yaml`)

기구 에이전트가 부품 STEP·DXF를 만드는 원본(D3). 검사: `python scripts/check_pcb_part.py <dims.yaml> [<part.dxf>]`.
예시: `scripts/fixtures/pcb_part/TYPE-C-31-M-12.dims.yaml`.

## 원본 우선 (MECH-S23, 2026-12-08 사용자)
1. **KiCad 설치 라이브러리**: `python scripts/footprint.py find <검색어>` → `python scripts/footprint.py kicad <라이브러리:이름> <mpn>.dims.yaml`. pads·holes·silk·pin1·pin1_mark·origin_shift·source를 원본에서 채운다 (body·mpn·datasheet는 그대로).
2. **제조사 파일**(웹에서 먼저 찾는다: 랜드 패턴 `.kicad_mod`/DXF, STEP). `.kicad_mod`면 1과 같은 명령, source.kind를 `vendor`로 바꾼다. STEP은 `step_source`.
3. **데이터시트 치수** (원본이 없을 때만): 값마다 쪽 번호 `p`. 그 뒤 게시판 `codex.footprint`로 Codex가 따로 읽어 `<mpn>.fp_diff.json`을 만든다(쪽 그림을 함께 받는다). Codex 판독도 틀릴 수 있으므로(2026-12-08 SKRP: Codex가 패드 안쪽 끝을 중심으로 읽음) 불일치·미추출마다 `resolved: [{name, key(미추출이면 생략), why}]`에 도면 치수 계산식 근거를 적어야 통과한다. Codex 쪽이 맞으면 dims를 고치고 다시 요청한다. 판정은 부품 모델 승인 카드에 모두 보여 사용자가 최종 확인한다 (2026-12-08 사용자 결정).

## 필드

| 필드 | 내용 |
|---|---|
| `mpn`, `datasheet` | 부품번호, 데이터시트 경로(프로젝트 루트 기준). 필수 |
| `source` | 필수. `{kind: kicad\|vendor\|datasheet, file, footprint?, model?, url?, date}`. kicad·vendor `.kicad_mod`이면 검사가 다시 가져와 패드를 0.01mm로 대조 |
| `body[]` | `{box: {x:[a,b], y:[a,b], z:[a,b]}, p}` 또는 `{cyl: {x, y, r, z:[z0,z1]}, p}` (원본 STEP이 있어도 겹침·높이 검사용으로 둔다) |
| `pads[]` | `{name, x, y, w, h, shape: rect\|roundrect\|oval\|circle, rot(°), type: smd\|tht\|npth, drill?: {dia} 또는 {w, h}(슬롯), rratio?, p?}` |
| `holes[]` | `{x, y, dia, p?}` 원형 NPTH |
| `silk[]` | 필수. `{line: [[x,y],[x,y]]}` / `{poly: [...], closed}` / `{circle: {x,y,r}}` / `{arc: {start, mid, end}}`. 선폭 0.2 |
| `pin1`, `pin1_mark` | 1번 핀 패드 이름, 실크 표시 원 `{x, y, r}` (패드 밖) |
| `openings[]` | 선택. `{x, y, dia, p}` 부품 안 빈 관통 구멍(링 엔코더 가운데 등) → DXF `OPENING` 원 |
| `origin_shift` | 원본 원점 → 우리 원점 (x, y). 원본 STEP도 이만큼 옮긴다 |
| `step_source` | 선택. 제조사 STEP 경로(dims 폴더 기준). 없으면 KiCad 모델(.wrl → .step) |

규칙
- 원점 = 랜드 패턴(패드·드릴·구멍) 가장 바깥 사각형의 정가운데 (허용 0.005mm), Z=0 = PCB 윗면, 단위 mm, Y 위 +.
- source가 datasheet면 모든 패드·구멍에 `p` 필수.
- DXF 레이어(`mech_dxf.part_dxf`가 yaml에서 씀): `BODY`, `PADS`(실제 모양·회전), `DRILL`(tht 드릴·슬롯), `HOLES`, `SILK`(선폭 0.2), `PIN1`, `CENTER`(원점 십자 1mm), `OPENING`(있을 때).
- STEP(`make_part.py`): 원본 STEP을 origin_shift만큼 옮기거나 body로 만들고, PCB 접촉면(z=0)에 스케치 `LAND_<mpn>`(패드·드릴·구멍·실크)와, STEP에 남도록 같은 모양의 두께 0 면 컴포넌트 `LAND_<mpn>`(실크는 폭 0.2 띠). 원본 STEP의 핀(z<0)도 body에 넣어야 bbox 검사(0.1mm)를 통과한다.
- 확인 그림: `python scripts/mech_dxf.py svg <out.svg> <dxf...>`.
- 배치 변환: side=bottom이면 x 반전 → rot° 반시계 → (x, y) 이동 (`mech_dxf.place_point`).

KiCad 연결 (2026-12-05 KiCad 10.0.0 렌더로 확인, TYPE-C-31-M-12)
- KiCad 모델은 footprint 원점 기준이다. 우리 원점은 origin_shift만큼 옮긴 점이므로 KiCad로 되돌릴 때 (x − dx, y − dy) 뒤 (x, −y).
- 이 문서·interface.yaml·DXF의 2D 좌표는 Y 위쪽, KiCad 보드·footprint 좌표는 Y 아래쪽이다.
- 회전: 기구 각도는 Y 위 기준 반시계다. rot ≠ 0이면 KiCad 렌더(`kicad-cli pcb render`)로 모델과 패드가 함께 돌았는지 확인한다.
