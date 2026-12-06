# mech.interface — 주요 부품 모델·배치·계약 (설계 5.0·5.1)

입력: spec(`mechanical.concept`·`mechanical.inputs`), 확정 콘셉트(`00-Spec/01-Concept/`) 또는 사용자 파일(`00-Spec/02-Input/`), `gate_1`에서 승인된 부품 후보와 노출 부품 위치, 승인 부품 사양 `02-PCB/05-Datasheet/specs/<order_mpn>.yaml`.

0. **시작점 [D12]**: `mechanical.inputs`에 파일이 있으면 콘셉트 3안은 건너뛰고 그 파일에서 출발한다. 배치 파일 원점이 D10과 다르면 변환하고 변환값을 기록한다. 파일이 없으면 `00-Spec/01-Concept/`의 확정 콘셉트에서 시작하고, 콘셉트도 없으면 `blocked` + `missing[{kind: concept, why}]` (콘셉트 절차는 `shared/mech/concept.md`, 요구사항 스킬이 실행한다).
1. **주요 부품 모델** [D8·D9·D10] — 외부 노출 부품·크고 높은 부품·보드 간 커넥터·안테나 영역마다 (`<mpn>` = 주문 품번 `order_mpn`, 작업은 `<P>/01-Case/03-PCB/parts/`):
   1. **라이브러리 먼저**: `python scripts/check_pcb_part.py find <mpn>` — exit 0이면 출력된 `shared/mech/parts/<mpn>/`의 세 파일을 `<P>/01-Case/03-PCB/parts/`로 복사하고 2~5번을 건너뛴다. exit 1이면 없음.
   2. 데이터시트 기구 도면(외형·권장 랜드 패턴)을 `python scripts/ds_figure.py`(page·crop)로 보고 치수를 읽어 `<mpn>.dims.yaml`을 쓴다. 값마다 데이터시트 쪽 번호 `p` 필수(형식 `shared/contracts/pcb_part.md`). 도면이 없으면 제조사 공식 STEP을 찾되 내려받기는 사용자 승인(`approvals[]`). 안테나 영역은 모듈 데이터시트 keepout을 `interface.yaml`의 `keepouts`로 옮긴다.
   3. DXF: `python scripts/mech_dxf.py part <mpn>.dims.yaml <mpn>.dxf` (레이어 `BODY`·`PADS`·`CENTER`·`PIN1`·`HOLES`).
   4. STEP: `python scripts/fusion/make_part.py <mpn>.dims.yaml <mpn>.step`. 종료 코드 0 정상 / 1 bbox 불일치(dims 확인) / 2 Fusion 실패(원인 보고) / 3 사용자 문서 열림(blocked, 사용자에게 묻기).
   5. 검사: `python scripts/check_pcb_part.py <mpn>.dims.yaml <mpn>.dxf` — exit 1이면 고친다. 통과해야 다음으로 간다.
   6. 사용자 확인용으로 데이터시트 도면 crop 이미지를 `<P>/01-Case/_temp/<task_id>/`에 만들어 결과 `artifacts[]`에 첨부한다. (나란히 보는 확인 HTML과 Codex 치수 대조는 2단계 — 이번엔 하지 않는다.)
   7. **라이브러리 등록은 사용자가 승인 카드에서 부품 모델을 승인한 뒤에만** 한다. 승인 전에는 파일이 `01-Case/03-PCB/parts/`에만 있고 `shared/mech/parts/`는 건드리지 않는다. 카드(`id: part-model-approval`, 선택지 `승인`/`수정 요청`)에 crop 이미지와 5번 검사 결과를 붙이고 `needs_approval`로 끝낸다. 재개 후 `승인`이면 `python scripts/check_pcb_part.py register <mpn> <P>/01-Case/03-PCB/parts` (덮어쓰면 옛 것은 라이브러리 `_trash/`로 이동), 그 뒤 8번을 이어 간다. `수정 요청`이면 2번부터 다시.
   8. 모든 부품이 승인되면 아래 단계 2로 진행한다.
2. **PCB 배치**: 콘셉트(또는 사용자 배치 파일)에 맞춰 부품 위치·회전·면을 정해 `interface.yaml`의 `fixed_parts`에 쓴다. 배치 DXF: `python scripts/mech_dxf.py placement <interface.yaml> <board_id> <P>/01-Case/03-PCB/placement.dxf --root <P>`. (PCB 조립체 STEP `pcb_assy.step`은 1단계 도구가 없어 만들지 않는다. 결과 summary에 "pcb_assy.step 미생성(2단계)"라고 적는다.)
3. 콘셉트 형상과 배치에서 PCB 외곽·두께·위/아래 높이 한도·고정 홀(MECH-S11)·노출 부품 좌표·keepout을 뽑아 `interface.yaml`을 쓴다 (형식 `shared/contracts/interface.md`, 경로는 프로젝트 루트 기준). 위치는 부품 DXF 중심점(패드 패턴 중심)이다.
4. 외곽 DXF: `python scripts/mech_dxf.py outline <interface.yaml> <board_id> <P>/01-Case/03-PCB/pcb_outline.dxf`.
5. 검사: `python scripts/check_interface.py <interface.yaml> --root <P>` — exit 1이면 오류를 고치고 다시 한다. 결과를 `checks[]`에 적는다.
5-1. parts에 배터리 조사(parts.select)를 요청할 때는 goal에 `battery_envelope_mm: [L, W, H]`(mm)를 넣는다. 없으면 parts가 배터리만 조사에서 뺀다. 외장 안테나도 같다: 배치 뒤 안테나 자리를 정하고 goal에 `antenna_envelope_mm: [L, W, H]`와 모듈 안테나 커넥터 종류를 넣어 안테나만 parts.select로 요청한다.
6. 결과: `artifacts[]`에 `{type: interface_yaml, path: 01-Case/03-PCB/interface.yaml, summary}`와 `placement.dxf`. summary에 부품 좌표 요약.
