# mech.fit — 실제 PCB와 간섭 검사 (설계 5.3, 단계 `mech_fit`)

입력(라벨 고정): `interface`(interface.yaml)와 `pcb_step`(sch-pcb가 `pcb` 단계에서 함께 내보낸 부품 포함 PCB 조립 STEP, `01-Case/03-PCB/`). 파이프라인 단계 요청은 `case_step`도 함께 준다. 승인된 케이스 STEP은 `01-Case/05-Parts/`. 없으면 `blocked` + `missing`.
sch-pcb가 배치 끝(배선 전)에 요청하는 중간 확인도 같은 절차다 [D27].

1. `<P>/01-Case/_temp/<task_id>/steps.json`에 케이스(`CASE_<이름>`)·PCB(`PCB_<이름>`)·표준 부품(`BOLT_...`)을 올린다.
2. `python scripts/fusion/measure.py <steps.json> <measure.json>` → `python scripts/mech_check.py <measure.json> <check.json>`. 종료 코드 3(사용자 문서 열림)은 `blocked`.
3. `fit_report.json`을 `<P>/01-Case/03-PCB/`에 쓴다: `check.json`의 요약(겹침 쌍, 틈, L1·L2 목록)과 입력 파일 경로.
4. **통과(L1 없음)**: `status: done`, `artifacts[]`에 `{type: fit_report, path: 01-Case/03-PCB/fit_report.json, summary}`.
5. **실패 = 조립 이슈**: 한쪽을 자동으로 고치지 않는다 [D11]. 간섭 위치 이미지와 원인, 두 안과 영향을 `approvals[]`(`id: fit-decision`)로 올리고 `needs_approval`:
   - 안 A — PCB 배치 변경: 바뀌는 파일(`interface.yaml` 좌표, `placement.dxf`, PCB), 재검증 대상(sch-pcb 배치·DRC, `mech_fit` 재실행).
   - 안 B — 기구 변경: 바뀌는 파일(케이스 STEP, `check.json`), 재검증 대상(`mech_check`).
6. **재개**: A면 `requests[{topic: sch-pcb 수정 요청, ...}]` + `waiting` (물린 쌍 `mech↔sch-pcb`, 왕복 3회 한도). B면 `shared/mech/detail.md` 절차로 케이스를 고치고 다시 검사한다.
