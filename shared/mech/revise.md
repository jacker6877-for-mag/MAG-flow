# mech.revise — 3D 출력 피드백 수정 (설계 5.4)

입력: 기존 케이스 STEP(`case_step`)과 사용자 메모(goal 또는 입력 파일: 실측값·문제 위치·사진 경로). 메모가 없으면 `blocked`.

1. 수정 전 `01-Case/01-Backup/YYMMDD_Case.zip`으로 백업한다.
2. 메모를 해당 부품·치수에 대응시킨다. 실측값은 설계값과 함께 `checks[]`에 기록한다.
3. `shared/mech/detail.md` 절차를 **해당 부품만** 다시 실행한다 (case_features 재계산 → 모델링 → measure → mech_check → 등각 이미지 → 승인 카드).
4. 노출 부품 위치나 PCB 외곽이 바뀌면 `interface.yaml`을 개정하고(`check_interface.py` 통과), `requests[]`로 sch-pcb에 재검증을 요청하며 승인 카드에 이 영향(바뀌는 파일, 재검증 대상)을 적는다 — 사용자 승인 필요.
5. 승인되면 갱신된 STEP을 `05-Assembly/`에 둔다. 완료 `artifacts[]`는 `{type: case_step, path, summary}`.
