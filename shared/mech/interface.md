# mech.interface — 주요 부품 모델·배치·계약 (설계 5.0·5.1)

입력: spec(`mechanical.concept`·`mechanical.inputs`), 확정 콘셉트(`00-Spec/01-Concept/`) 또는 사용자 파일(`00-Spec/02-Input/`), `gate_1`에서 승인된 부품 후보와 노출 부품 위치, 승인 부품 사양 `02-PCB/05-Datasheet/specs/<order_mpn>.yaml`.

0. **시작점 [D12]**: `mechanical.inputs`에 파일이 있으면 콘셉트 3안은 건너뛰고 그 파일에서 출발한다. 배치 파일 원점이 D10과 다르면 변환하고 변환값을 기록한다. 파일이 없으면 `00-Spec/01-Concept/`의 확정 콘셉트에서 시작하고, 콘셉트도 없으면 `blocked` + `missing[{kind: concept, why}]` (콘셉트 절차는 `shared/mech/concept.md`, 요구사항 스킬이 실행한다).
1. **부품 목록**: 요구사항 `functions[]`에서 `needs`에 `hw`가 있는(또는 `needs`가 없는) 기능마다 그 기능을 맡는 부품(MCU·USB-C·JST·LDO·센서·스위치·커넥터 등 PCB에 실장되는 모든 기능 부품)을 정해 `interface.yaml` `functions: [{function, refs}]`에 쓴다. 노출 부품만이 아니다 (MECH-S22, 검사가 막는다).
2. **부품 모델** [D8·D9·D10, MECH-S23] — 부품마다 (`<mpn>` = 주문 품번 `order_mpn`, 작업은 `<P>/01-Case/03-PCB/parts/`, 형식 `shared/contracts/pcb_part.md`):
   1. **라이브러리 먼저**: `python scripts/check_pcb_part.py find <mpn>` — exit 0이면 출력된 `shared/mech/parts/<mpn>/` 파일을 복사하고 6번(검사)으로 간다.
   2. **원본 랜드 패턴**: `python scripts/footprint.py find <제조사 품번 일부>` → 있으면 `python scripts/footprint.py kicad <라이브러리:이름> <mpn>.dims.yaml`. 없으면 제조사 웹에서 랜드 패턴·STEP을 찾는다(내려받기는 사용자 승인 `approvals[]`). 원본 값은 손으로 고치지 않는다.
   3. **body**: 데이터시트 외형 도면(`python scripts/ds_figure.py` page·crop)에서 `body[]`(쪽 번호 `p`)를 쓴다. 원본이 없을 때만 패드·구멍도 도면에서 읽는다 — 도면 치수가 패드 **중심 간격**인지 **바깥 끝**인지 치수선을 확인한다(2026-12-08 MINI 패드 열 ±6.6 오판 원인). 그 뒤 게시판 `codex.footprint`(needs: dims)를 요청한다. 불일치·미추출마다 도면을 다시 보고, Codex가 맞으면 dims를 고쳐 다시 요청하고, 우리 값이 맞으면 `fp_diff.json` `resolved[]`에 계산식 근거(why)를 적는다. 승인 카드에 판정 목록을 붙인다. 안테나 영역은 모듈 데이터시트 keepout을 `interface.yaml` `keepouts`로 옮긴다.
   4. DXF: `python scripts/mech_dxf.py part <mpn>.dims.yaml <mpn>.dxf` (패드 실제 모양·드릴·실크·1번 핀).
   5. STEP: `python scripts/fusion/make_part.py <mpn>.dims.yaml <mpn>.step` (원본 STEP이 있으면 그것을 옮겨 쓰고, PCB 접촉면에 랜드 패턴 스케치). 종료 코드 0 정상 / 1 bbox 불일치(dims 확인) / 2 Fusion 실패(원인 보고) / 3 사용자 문서 열림(blocked, 사용자에게 묻기).
   6. 검사: `python scripts/check_pcb_part.py <mpn>.dims.yaml <mpn>.dxf` — exit 1이면 고친다.
   7. 확인 그림: `python scripts/mech_dxf.py svg <_temp/<task_id>/<mpn>.svg> <mpn>.dxf`와 데이터시트 랜드 패턴 crop 이미지를 `<P>/01-Case/_temp/<task_id>/`에 만들어 `artifacts[]`에 첨부한다.
   8. **라이브러리 등록은 사용자가 승인 카드에서 부품 모델을 승인한 뒤에만** 한다. 카드(`id: part-model-approval`, 선택지 `승인`/`수정 요청`)에 SVG·crop 이미지와 6번 검사 결과, 출처(source.kind)를 붙이고 `needs_approval`로 끝낸다. `승인`이면 `python scripts/check_pcb_part.py register <mpn> <P>/01-Case/03-PCB/parts`(fp_diff도 함께 복사, 옛 것은 라이브러리 `_trash/`), `수정 요청`이면 2번부터.
3. **PCB 배치** (MECH-S17 우선순위): MCU → USB-C → 조립 홀 → JST → 기타 IC 순서로 놓는다. PCB 안테나 모듈은 keepout 때문에 가장 먼저 둔다.
   - USB-C 앞면은 케이스 외벽에서 1mm 안쪽(MECH-S18). `interface.yaml` `case.outer`(케이스 좌표 외곽 선분)를 써야 검사된다.
   - 조립 홀 지름 = 볼트 + 3.4 (M2 → Ø5.4, MECH-S19). PCB 두께 1.6 (MECH-S20). JST 피치 = 배터리 커넥터 피치, 공간에 따라 세로/가로(MECH-S21).
   - **PCB 외곽은 배치에서 정한다**: 케이스 안쪽 공간 한도 안에서 배치된 부품을 감싸도록 정하고, 콘셉트 형상을 그대로 PCB 외곽으로 쓰지 않는다.
   - **공간이 모자라면 (MECH-S22)**: ① 부품마다 더 작은 부품을 parts.select로 다시 찾기 ② PCB 2장으로 나눠 재배치 ③ 그래도 안 되면 기구 크기 확대 — ③은 승인 카드로 사용자에게 묻는다.
   - 배치 DXF: `python scripts/mech_dxf.py placement <interface.yaml> <board_id> <P>/01-Case/03-PCB/placement.dxf --root <P>`, 확인 그림 `python scripts/mech_dxf.py svg <placement.svg> <placement.dxf>`. (PCB 조립체 STEP `pcb_assy.step`은 도구가 없어 만들지 않는다. summary에 "pcb_assy.step 미생성"이라고 적는다.)
4. 외곽·두께·위/아래 높이 한도·고정 홀·부품 좌표·keepout·`case`·`functions`로 `interface.yaml`을 쓴다 (형식 `shared/contracts/interface.md`, 경로는 프로젝트 루트 기준). 위치는 부품 DXF 원점(랜드 패턴 바깥 사각형 중심)이다.
5. 외곽 DXF: `python scripts/mech_dxf.py outline <interface.yaml> <board_id> <P>/01-Case/03-PCB/pcb_outline.dxf`.
6. 검사: `python scripts/check_interface.py <interface.yaml> --root <P>` — exit 1이면 오류를 고치고 다시 한다. 결과를 `checks[]`에 적는다.
   - 부품 간격(MECH-S46): `python scripts/part_spacing.py <interface.yaml> <P>` (기본 0.5 미만 출력, 0.5는 바닥값). 수동 부품·배선 자리가 없는 곳은 위치·이유를 `checks[]`에 남기고, 배치가 불가능하면 MECH-S22 순서로 부품 변경(parts 요청)을 먼저, 그래도 안 되면 최소 크기를 계산해 승인 카드로 올린다.
6-1. parts에 배터리 조사(parts.select)를 요청할 때는 goal에 `battery_envelope_mm: [L, W, H]`(mm)와 커넥터 피치를 넣는다. 외장 안테나도 같다: 배치 뒤 안테나 자리를 정하고 goal에 `antenna_envelope_mm: [L, W, H]`와 모듈 안테나 커넥터 종류를 넣는다.
7. 결과: `artifacts[]`에 `{type: interface_yaml, path: 01-Case/03-PCB/interface.yaml, summary}`, `placement.dxf`, SVG 확인 그림. summary에 부품 좌표 요약.
