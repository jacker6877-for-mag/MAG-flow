# mech.detail — 케이스 상세 (설계 5.2, 단계 `mech_detail`)

입력: `interface.yaml`, spec, 콘셉트 스크립트(`00-Spec/01-Concept/`). 하나라도 없으면 `blocked`.

1. 작업 폴더 `<P>/01-Case/_temp/<task_id>/`를 만들고 `python scripts/check_interface.py <interface.yaml> --root <P>`가 통과하는지 먼저 확인한다 (실패하면 `blocked`, 사유 보고).
2. **형상 계산**: `scripts/case_features.py`의 `case_features(iface, root)`로 보스·PCB 안착 리브·개구부·회피 포켓 목록을 얻는다 [D18]. 보스 외경은 `하혈 Ø + 2 × 벽 1.0mm`(MECH-S04), 구멍·체결은 MECH-S15·S16·S08·S09(M2 접시머리 하나).
3. **모델링**: Fusion 스크립트에 `# __LIB:case_lib__`, 문서 생성 `# __LIB:agent_doc__` + `new_agent_doc()`를 넣어 `scripts/fusion/case_lib.py`의 `apply_features(comp, features, floor_z, wall=1.0)`를 쓴다. 규칙:
   - 벽은 돌출로 만든다(Shell 금지). 적용 순서는 보스 → pcb_rib → 개구부 → 포켓.
   - 케이스 본체는 반드시 컴포넌트(occurrence)이며 이름 `CASE_<이름>`. 루트 직속 바디는 측정되지 않는다.
   - 접두사: `CASE_`·`PCB_`·`PART_`·`MOVE_`·`BOLT_M<d>x<l>_<규격>`.
   - PCB는 `interface`의 PCB 조립체와 부품 STEP, 모델 없는 영역은 `max_height_*` 상자.
   - 콘셉트의 형상(분할·체결)은 유지하고 셸 두께·리브(MECH-S05)·보스(MECH-S03)·숨김 볼트(MECH-S06)만 상세화한다.
   - 수정 전 기존 파일은 `01-Case/01-Backup/YYMMDD_Case.zip`으로 백업한다.
4. **검사**: `steps.json`(`[{"name": "CASE_TOP", "step": "..."}, ...]`)을 만들어
   `python scripts/fusion/measure.py <steps.json> <_temp/<task_id>/measure.json>` → `python scripts/mech_check.py <measure.json> <_temp/<task_id>/check.json>`. exit 1(L1 있음)이면 형상을 고쳐 다시 한다. L2는 규칙 ID·사유를 `checks[]`에 남긴다. 종료 코드 3(사용자 문서 열림)은 `blocked`.
5. **이미지 6장 (MECH-S14)**: 정면·후면·상단·3각도·분해도를 `run_fusion.py` 화면 캡처 기능으로 `_temp/<task_id>/images/`에 만든다. 직접 열어 깨짐·가림을 확인한다.
6. **승인 카드**: 확정 STEP을 작업 폴더에 먼저 두고 `status: needs_approval`. `approvals`에 질문 하나(`id: case-approval`): 이미지 6장 경로, `check.json`의 L1·L2 요약(L2 규칙 ID와 사유), 선택지 `승인` / `수정 요청`. 수정 요청 내용은 같은 절차로 다시 실행한다.
7. **재개**(사용자 답이 `승인`): 최종 STEP을 `01-Case/05-Parts/`(부품별 + 조립), 표준 부품(볼트 등) STEP을 `04-Components/`에 두고 `status: done`. `artifacts[]`에 `{type: case_step, path: 01-Case/05-Parts/..., summary}`와 `check.json`.
