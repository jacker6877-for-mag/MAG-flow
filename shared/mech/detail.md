# mech.detail — 케이스 상세 (설계 5.2, 단계 `mech_detail`)

입력: `interface.yaml`, spec, 콘셉트 스크립트(`00-Spec/01-Concept/`). 하나라도 없으면 `blocked`.

1. 작업 폴더 `<P>/01-Case/_temp/<task_id>/`를 만들고 `python scripts/check_interface.py <interface.yaml> --root <P>`가 통과하는지 먼저 확인한다 (실패하면 `blocked`, 사유 보고).
2. **형상 계산**: `python scripts/case_features.py <interface.yaml> <_temp/<task_id>/features.json> --root <P>` [D18]. 보스는 PCB 조립 홀(Ø 볼트+3.4)을 지나 PCB 윗면까지 올라오고, 외경 = 홀 − 0.4. PCB는 보스 둘레 십자 리브(홀 반지름+1.5, 폭 1.0) 위에 얹힌다(MECH-S19). 구멍·체결은 MECH-S15·S16·S08·S09(M2 접시머리 하나).
3. **모델링**: 콘셉트 스크립트(`00-Spec/01-Concept/concepts.py`)를 `_temp/<task_id>/case.py`로 복사해 케이스 형상 함수를 쓴다. 스크립트 규칙:
   - **Fusion 문서 규칙(D23)**: 에이전트가 쓰거나 복사한 모든 Fusion 스크립트는 문서를 `# __LIB:agent_doc__` + `new_agent_doc()`로만 만든다(`app.documents.add` 직접 호출 금지 — 소유 표시가 없으면 guard가 사용자 문서로 보고 이후 모든 실행을 막는다). 내보내기·스크린샷이 끝나면 `try/finally`에서 `doc.close(False)`(저장 안 함)로 닫는다. 뒤따르는 explode·views 단계가 같은 문서를 써야 하면 열어 두고 마지막 단계가 닫는다.
   - 맨 위에 `# __LIB:agent_doc__`(문서는 `new_agent_doc()`로 만든다)와 `# __LIB:case_lib__` 줄 — `run_fusion.py`가 이 줄을 `scripts/fusion/*.py` 내용으로 바꿔 넣는다.
   - 특징 목록은 `params.json`에 경로로 넘긴다: `params.json`에 `"features_json": "<features.json 절대경로>", "floor_z": <바닥 윗면 z mm>`를 쓰고, 스크립트는 `P = json.load(open(PARAMS)); features = json.load(open(P["features_json"]))`로 읽는다 (`PARAMS`는 `__PARAMS__`가 치환됨). `run_fusion.py` 수정은 필요 없다.
   - 케이스 본체는 컴포넌트(occurrence) 이름 `CASE_<이름>` 안에서 벽을 돌출로 만들고(Shell 금지) `apply_features(comp, features, floor_z, wall=1.0)`를 부른다(내부 순서 보스 → pcb_rib → 개구부 → 포켓). 루트 직속 바디는 측정되지 않는다.
   - 접두사: `CASE_`·`PCB_`·`PART_`·`MOVE_`·`BOLT_M<d>x<l>_<규격>`. PCB는 부품 STEP, 모델 없는 영역은 `max_height_*` 상자.
   - 콘셉트의 분할·체결은 유지하고 셸 두께·리브(MECH-S05)·보스(MECH-S03)·숨김 볼트(MECH-S06)만 상세화한다. 수정 전 기존 파일은 `01-Case/01-Backup/YYMMDD_Case.zip`으로 백업한다.
   - 실행: `python scripts/fusion/run_fusion.py <_temp/<task_id>/case.py> <params.json> <콘셉트이름> build <_temp/<task_id>/images/case.png> --views` → 같은 이름 `case.step`이 함께 나온다. (인자 5개 고정 + `--views`, `--history`는 쓰지 않는다.) 종료 코드 3(사용자 문서 열림)은 `blocked`.
4. **검사**: `steps.json`(`[{"name": "CASE_TOP", "step": "..."}, ...]`)을 만들어
   `python scripts/fusion/measure.py <steps.json> <_temp/<task_id>/measure.json>` → `python scripts/mech_check.py <measure.json> <_temp/<task_id>/check.json>`. exit 1(L1 있음)이면 형상을 고쳐 다시 한다. L2는 규칙 ID·사유를 `checks[]`에 남긴다. 종료 코드 3(사용자 문서 열림)은 `blocked`.
5. **이미지 (MECH-S14)**: 3번 빌드 명령 끝에 `--views`를 붙이면 `case.png`(등각)에 더해 `case_top|bottom|front|back|left|right|iso.png` 7장이 `_temp/<task_id>/images/`에 함께 나온다(같은 모델에서 카메라 방향만 바꿔 캡처, 추가 빌드 없음). 분해도가 필요하면 `explode` 모드(`<콘셉트> explode <png>`, 스크립트가 `explode`를 지원할 때)를 따로 실행한다. 7장을 직접 열어 깨짐·가림을 확인한다. Fusion이 멈추거나 닫을 수 없어 중단되면 `fusion_hang_<시각>.png`(Fusion 화면)가 같은 폴더에 저장되므로 `blocked` 보고에 그 경로를 적는다.
6. **승인 카드**: 확정 STEP을 작업 폴더에 먼저 두고 `status: needs_approval`. `approvals` 첫 질문(`id: case-approval`): 이미지(위 5번에서 만든 것) 경로, `check.json`의 L1·L2 요약(L2 규칙 ID와 사유), 선택지 `승인` / `수정 요청`. 수정 요청 내용은 같은 절차로 다시 실행한다. 사용자가 따로 정할 설계 결정이 있으면 질문을 더 붙인다(질문마다 `id`가 달라야 하고 카드에 모두 표시된다).
5-1. **조립도 (MECH-S24)**: 케이스·PCB(부품 STEP 포함)·볼트·범폰 등을 한 조립체로 놓고 기구↔PCB 조립이 가능한지 확인한다(볼트가 들어갈 길, PCB를 넣는 방향·순서에 걸리는 곳). 조립 순서 예시 그림(단계별 `explode` 캡처 또는 단계마다 부품을 더한 `case_step<N>.png`)을 `_temp/<task_id>/images/`에 만들어 승인 카드에 붙인다.
   - **조립 과정 검증 (MECH-S45)**: 부품마다 넣는 동선(비스듬 조립이면 회전 동선 전체)에 걸리는 곳, 고정 근거(나사·스냅·누름·압입), 움직이는 부품의 빠짐 방지, 커넥터 꽂고 뺄 때 힘을 받는 곳을 단면도로 확인해 `checks[]`에 `{name: MECH-S45, ...}`로 남긴다. 고정 근거가 없으면 fail. 옆면 커넥터 개구부는 MECH-S44 방식 1·2 중 하나(분할은 최후 수단).
   - **Codex 교차 검증**: 같은 STEP·단면도·조립 순서를 Codex에게 Claude 판단 없이 독립 검토시켜 대조하고, 다른 항목은 승인 카드에 둘 다 적는다. (자동 게시판 주제는 아직 없음 — 지금은 `codex exec`로 직접 실행)
7. **재개**(사용자 답이 `승인`): 최종 STEP을 `01-Case/05-Assembly/`(부품별 + 조립), 표준 부품(볼트 등) STEP을 `04-Components/`에 두고 `status: done`. `artifacts[]`에 `{type: case_step, path: 01-Case/05-Assembly/..., summary}`와 `check.json`.
