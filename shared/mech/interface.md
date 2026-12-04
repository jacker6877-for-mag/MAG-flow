# mech.interface — 주요 부품 모델·배치·계약 (설계 5.0·5.1)

입력: spec(`mechanical.concept`·`mechanical.inputs`), 확정 콘셉트(`00-Spec/01-Concept/`) 또는 사용자 파일(`00-Spec/02-Input/`), `gate_1`에서 승인된 부품 후보와 노출 부품 위치, 승인 부품 사양 `02-PCB/05-Datasheet/specs/<order_mpn>.yaml`.

0. **시작점 [D12]**: `mechanical.inputs`에 파일이 있으면 콘셉트 3안은 건너뛰고 그 파일에서 출발한다. 배치 파일 원점이 D10과 다르면 변환하고 변환값을 기록한다. 파일이 없으면 `00-Spec/01-Concept/`의 확정 콘셉트에서 시작하고, 콘셉트도 없으면 `blocked` + `missing[{kind: concept, why}]` (콘셉트 절차는 `shared/mech/concept.md`, 요구사항 스킬이 실행한다).
1. **주요 부품 모델** [D8·D9·D10] — 외부 노출 부품·크고 높은 부품·보드 간 커넥터·안테나 영역마다:
   1. **라이브러리 먼저**: `scripts/check_pcb_part.py`의 `find_library(order_mpn)`로 `shared/mech/parts/<order_mpn>/`를 찾는다. 있으면 `<P>/01-Case/03-PCB/parts/`로 복사해 쓰고 2번부터 다시 하지 않는다 (복사본도 `check`는 통과해야 한다).
   2. 없으면 데이터시트 기구 도면(외형·권장 랜드 패턴)을 `python scripts/ds_figure.py`(page·crop)로 보고 치수를 읽어 `<mpn>.dims.yaml`을 쓴다. 값마다 데이터시트 쪽 번호 `p` 필수(형식은 `shared/contracts/pcb_part.md`). 도면이 없으면 제조사 공식 STEP을 찾되 내려받기는 사용자 승인(`approvals[]`). 안테나 영역은 모듈 데이터시트 keepout을 `interface.yaml`의 `keepouts`로 옮긴다.
   3. DXF는 Fusion 내보내기가 아니라 `scripts/mech_dxf.py`의 `part_dxf`가 dims.yaml에서 쓴다 (레이어 `BODY`·`PADS`·`CENTER`·`PIN1`·`HOLES`).
   4. STEP: `python scripts/fusion/make_part.py <mpn>.dims.yaml <mpn>.step`. 종료 코드 0 정상 / 1 bbox 불일치(dims 확인) / 2 Fusion 실패(원인 보고) / 3 사용자 문서 열림(blocked, 사용자에게 묻기).
   5. `check_pcb_part.py`의 `check(dims, dxf)` 통과 필수. 통과한 부품은 `register(mpn, src_dir)`로 `shared/mech/parts/<order_mpn>/`에 등록한다(덮어쓰면 옛 것은 `_trash/`로 이동). 단 데이터시트 도면과 모델의 사용자 확인(D20, 2단계)이 끝나기 전에는 등록 사유를 결과 summary에 적는다.
   6. 사용자 확인용으로 데이터시트 도면 crop 이미지를 `<P>/01-Case/_temp/<task_id>/`에 만들어 결과 `artifacts[]`에 첨부한다. (나란히 보는 확인 HTML과 Codex 치수 대조는 2단계 — 이번엔 하지 않는다.)
2. **PCB 배치**: 콘셉트(또는 사용자 배치 파일)에 맞춰 부품을 PCB 위에 놓는다. 배치 DXF `01-Case/03-PCB/placement.dxf`는 `mech_dxf.py`의 `placement_dxf`로 부품 DXF를 위치·회전대로 합쳐 만든다. PCB 조립체 `03-PCB/pcb_assy.step`도 만든다.
3. 콘셉트 형상과 배치에서 PCB 외곽·두께·위/아래 높이 한도·고정 홀(MECH-S11)·노출 부품 좌표·keepout을 뽑아 `interface.yaml`을 쓴다 (형식 `shared/contracts/interface.md`, 경로는 프로젝트 루트 기준). 위치는 부품 DXF 중심점(패드 패턴 중심)이다.
4. 외곽 DXF: `mech_dxf.py`의 `outline_dxf`로 `01-Case/03-PCB/pcb_outline.dxf`를 yaml에서 쓴다.
5. 검사: `python scripts/check_interface.py <interface.yaml> --root <P>` — exit 1이면 오류를 고치고 다시 한다. 검사 결과를 결과 `checks[]`에 적는다.
6. 결과: `artifacts[]`에 `{type: interface_yaml, path: 01-Case/03-PCB/interface.yaml, summary}`와 `placement.dxf`. 노출 부품 위치·외곽이 sch-pcb와 맞물리므로 summary에 부품 좌표 요약을 적는다.
