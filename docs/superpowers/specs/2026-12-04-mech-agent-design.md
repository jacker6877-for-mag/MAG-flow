# 기구 설계 에이전트 (mech) 설계

> 상태: 설계 인터뷰 완료 (2026-12-04) + 사용자 추가 요구(D8~D12) + 역할 브레인스토밍(D13~D16, 12장), 같은 날, 사용자 검토 전. 근거: HANDOFF 5장, `docs/architecture.md` 2·5장, 에이전트 버스 설계 `2026-11-29-agent-bus-design.md`,
> 요구사항 스킬의 콘셉트 절차(`.claude/skills/requirements-interview/SKILL.md` 48~82행), interview-test 콘셉트 시험(`projects/interview-test/00-Spec/01-Concept/`).

## 1. 의도와 이유

확정된 기구 콘셉트와 1차 부품 후보를 받아 **PCB 주요 부품의 STEP·footprint DXF** 를 만들어 PCB 위에 배치하고, 그 배치로 **기구 ↔ PCB 계약(`interface.yaml`)** 을 만들고, 그 계약으로 **제작할 케이스 STEP** 을 만든다.
PCB 배치가 끝나면 실제 PCB 조립 STEP과 케이스의 **간섭을 확인**한다.
architecture.md 2장 지적 3번("기구 ↔ PCB 사이 인터페이스 정의 없음 → 충돌의 대부분")을 이 에이전트가 맡는다.

## 2. 목표 / 비목표 / 실패 조건

**목표**
- 게시판 주제 `mech.interface`, `mech.detail`, `mech.fit`, `mech.revise`를 처리한다.
- **PCB 주요 부품**(외부 노출 부품, 크고 높은 부품, 보드 간 커넥터, 안테나 영역)마다 STEP과 footprint DXF를 만든다 [D8]. 이 STEP은 KiCad PCB 3D 모델로도 쓴다.
- 부품 위치는 **DXF 중심점(= 패드 패턴 중심)** 기준이며, sch-pcb는 이 좌표를 그대로 이어받아 설계한다 [D9·D10].
- 케이스는 그 부품을 배치한 PCB 조립체를 기준으로 설계한다 [D8].
- 형상은 **Fusion API 스크립트**(`scripts/fusion/run_fusion.py`)로 만든다 [결정 D1].
- MECH-S04·S07·S08·S09·S11은 **스크립트로 자동 검사**하고 수치를 결과에 남긴다 [결정 D4]. 나머지 MECH 규칙은 에이전트가 점검해 규칙 ID로 기록한다.
- 케이스 상세 결과는 MECH-S14 이미지와 함께 **승인 카드**로 끝난다 [결정 D6].

**비목표**
- 기구 콘셉트 3안 생성 실행 — 요구사항 스킬이 대화 중 실행한다. 단 **절차와 스크립트는 mech 소유** [결정 D2].
- 구배·사출 금형 설계 (금형 업체 담당, MECH-S10).
- 구속조건 있는 하이브리드 모델. 히스토리 모델(`--history`)은 사용자 요청 시에만.
- 표준 부품 제조사 STEP 내려받기 [결정 D5].

**실패 조건 (동작해도 실패로 본다)**
- `interface.yaml`의 외곽과 `03-PCB/` DXF가 다른데 검사를 통과한다.
- 간섭(겹침 또는 MECH-S07 틈 부족)이 있는데 `mech_fit`이 통과한다.
- 외부 노출 부품 위치가 사용자 승인(MECH-S12, `gate_1`) 없이 바뀐다.
- 부품 STEP·DXF 치수에 데이터시트 출처(쪽)가 없거나, STEP 원점·DXF 중심·`interface.yaml` 좌표가 서로 어긋난다.
- 조립 이슈를 사용자 결정 없이 PCB 배치 변경 또는 기구 변경으로 처리한다 [D11].
- 저장 안 한 사용자 Fusion 작업이 강제 종료로 사라진다 (실행 전 확인 절차를 건너뜀).

## 3. 설계 인터뷰 결과 (2026-12-04, 사용자 결정)

| # | 질문 | 결정 |
|---|---|---|
| D1 | CAD 엔진 | **Fusion API** (기존 `run_fusion.py`). architecture.md의 build123d 서술은 고친다 |
| D2 | 콘셉트 담당 | **절차는 mech, 실행은 스킬**. 콘셉트 절차를 `shared/mech/concept.md`로 옮기고 스킬은 그 문서를 읽어 대화 중 실행(5초, 추가 `claude -p` 없음). 이유: 콘셉트는 선택·수정 왕복이 많아 게시판 경유 시 왕복마다 수 분·1~3 USD |
| D3 | 외곽 원본 | **`interface.yaml` 좌표(선·호, mm)가 원본**, DXF는 Fusion에서 파생해 `01-Case/03-PCB/`에 두고 일치 검사 |
| D4 | 자동 검사 | 간섭·공차(S07), 벽 두께(S04), 볼트 통일·접시머리(S08·S09), 고정 홀 위치(S11) |
| D5 | 표준 부품 | **규격 치수로 직접 생성** (예: ISO 10642 접시머리). 치수 출처는 규격 번호. 쓴 것만 `04-Components/`에 STEP |
| D6 | 승인·수정 | `mech.detail` 끝에 승인 카드(S14 이미지 + 검사 결과). 3D 출력 뒤 문제는 `mech.revise`(실측값·사진 메모)로 같은 절차 재실행 |
| D7 | 간섭 검사 시점 | 파이프라인에 **`mech_fit` 단계 추가** (pcb 뒤, `gate_pinmap` 앞) |
| D8 | PCB 주요 부품 모델 [사용자 요구] | 외부 노출 부품·크고 높은 부품·보드 간 커넥터·안테나 영역을 mech가 STEP으로 만들고 PCB에 배치한 뒤 기구 설계. STEP은 KiCad 3D 모델로 재사용 |
| D9 | 부품 footprint DXF [사용자 요구] | 부품마다 DXF. 레이어: `BODY`(바디 외형 투영) · `PADS`(데이터시트 권장 랜드 패턴) · `CENTER`(중심 십자) · `PIN1` · `HOLES`(고정 홀·보스) |
| D10 | 기준점 | **패드 패턴 중심**(모든 패드를 감싼 사각형의 중심). STEP 원점도 같은 점, Z=0은 PCB 윗면 → KiCad 3D offset 0. 위치값·회전은 이 점 기준 |
| D11 | 조립 이슈 [사용자 요구] | 자동으로 한쪽을 고치지 않는다. 원인·두 안(PCB 배치 변경 / 기구 변경)을 승인 카드로 올려 **사용자가 결정** |
| D13 | 검증 강화 [브레인스토밍] | 공차 누적, 사출 성형성(살두께·언더컷), 조립 순서, 안테나 keepout 안 금속 — 12.1 |
| D14 | 시제품·양산 패키지 [브레인스토밍] | 3D 프린트 STL·출력 방향, 금형 업체 STEP + 2D 도면(Fusion 스케치에 정확한 치수 입력 → DXF), 재질 제안, 기구 BOM → bom — 12.2 |
| D15 | 기능 부위 패턴 라이브러리 [브레인스토밍] | 버튼·도광·음향 포트·스냅핏·배터리 공간·통기구 표준 형상 — 12.3 |
| D16 | 인증·출하 [브레인스토밍] | 라벨·마킹 위치, 포장, 조립 지침서 (ESD 연면 거리는 다루지 않음 — 사용자 결정 2026-12-04) — 12.4 |
| D17 | 공차 기준 [인터뷰 2026-12-04] | MECH-S07을 **사출 기준 맞물림 종류별 표**로 (상·하 케이스·PCB 안착 0.2/0.1mm, 개구부·움직이는 부품 0.2mm). 3D 프린트에도 같은 값 |
| D18 | 케이스 자동 추종 [인터뷰] | 보스·개구부·PCB 안착 리브·부품 회피 포켓을 `interface.yaml` 좌표에서 계산하는 함수로 만든다. 배치가 바뀌면 스크립트 재실행으로 케이스 갱신 + 전후 비교 이미지 — 12.7 |
| D19 | 출력 확인 지원 [인터뷰] | 부분 시험 출력물(개구부·스냅핏·버튼·PCB 안착부만 자른 STL) + 확인 체크리스트(잴 치수·확인 동작·설계값, 실측값 칸 → `mech.revise` 입력) — 12.7 |
| D20 | 부품 치수 확인 [인터뷰] | 데이터시트 도면 crop ↔ 모델 렌더·DXF 나란히 + **Codex 독립 치수 추출 대조**(parts 비교표 18.1 방식). 불일치만 사용자 확인 — 12.7 |
| D21 | 부품 공용 라이브러리 [인터뷰] | D20 검증을 통과한 부품 STEP·DXF·dims를 `shared/mech/parts/<order_mpn>/`에 모아 다음 프로젝트에서 복사 재사용 — 12.8 |
| D22 | 피드백 학습 [인터뷰] | `mech.revise` 수정 이력에서 같은 종류가 2회 이상이면 MECH-S·MECH-P 값 변경을 근거와 함께 **제안**. 적용은 사용자 승인 후 — 12.8 |
| D23 | Fusion 사용 중 충돌 [인터뷰] | 시작 전 사용자 문서가 열려 있으면 실행하지 않고 승인 카드('Fusion 사용 중, 저장 후 재개')로 멈춤. 강제 종료는 에이전트가 연 문서만 있을 때만 — 12.8 |
| D24 | 외관 이미지 [인터뷰] | 색상안 2~4개를 같은 시점으로 비교하는 시트. 사실적 렌더는 하지 않음 — 12.8 |
| D25 | 무게·강도 [인터뷰] | **보스 강도만**: 보스 벽 두께·리브를 인서트·나사 제조사 가이드 권장값과 대조. 무게·스냅핏 변형률·낙하 해석은 다루지 않음 — 12.8 |
| D26 | 사용자 직접 수정 [인터뷰 3차] | 요청하면 해당 부품을 `--history` 모델로 넘기고, 그 뒤로는 **사용자 파일이 원본**(그 부품은 D18 자동 재생성 중단, mech는 검사만) — 12.9 |
| D27 | 배치 중간 확인 [인터뷰 3차] | sch-pcb가 배치 끝(배선 전)에 `mech.fit`을 게시판으로 요청할 수 있다. PCB 완료 후 `mech_fit`은 그대로 — 12.9 |
| D28 | 내부 배선 [인터뷰 3차] | 케이스 안 케이블(배터리·스피커·보드 간)은 다루지 않는다 |
| D29 | 다중 보드 [인터뷰 3차] | `interface.yaml`을 `boards:` 목록으로. 보드마다 외곽·홀·부품·케이스 안 위치(3D 자세). 1장이면 목록에 하나 — 12.9 |
| D30 | Fusion 파일 구조 [스타일 분석 인터뷰 2026-12-05] | 평소엔 STEP(부품별 + 조립). 히스토리 모델로 넘길 때(D26)는 **사용자 구조**: 클라우드 프로젝트에 `01. 부품 / 02. PCB / 03. 기구` 폴더, 부품·케이스·PCB 별도 파일(부품 파일명 = 제조사 품번), `<제품>_assembly`가 외부 참조, 케이스는 조립에서 Derive — 12.10 |
| D31 | 치수 기본값 [스타일 분석] | MECH-S15(M2 구멍 Ø2.3/Ø4.0 접시머리, 자가탭 하혈 Ø1.8), MECH-S16(상·하 겹침 1.2mm) 규칙 등록. 필렛은 0.5/1/2mm **선호값**이되 설계에 따라 에이전트가 자율 지정(위반 기록 없음). PCB 여유 1.0mm는 등록하지 않음 — 12.10 |
| D32 | 모듈 패턴 [스타일 분석] | MAG 계열 측면 연결부(접점 6핀 열 + 양옆 자석 2개)와 88/44mm 격자를 패턴 라이브러리(MECH-P)에 등록, MAG 계열 프로젝트에서 기본 적용 — 12.10 |
| D12 | 사용자 보유 파일 [사용자 요구] | **요구사항 인터뷰 시작 때** 기존 기구 설계 파일·PCB 주요 부품 배치 파일이 있는지 묻는다. 있으면 `00-Spec/02-Input/`에 등록하고 콘셉트 3안 대신 그 파일에서 출발 |

## 4. 구성 요소

| 파일 | 역할 | 상태 |
|---|---|---|
| `.claude/agents/mech.md` | 에이전트 정의·프롬프트 (주제 4개 절차) | 신규 |
| `shared/mech/concept.md` | 콘셉트 3안 절차 (스킬 48~82행에서 이동) | 이동 |
| `shared/contracts/interface.md` + `scripts/check_interface.py` | `interface.yaml` 계약과 검사 | 신규 |
| `scripts/fusion/run_fusion.py` | Fusion 실행·멈춤 복구·STEP/PNG 출력 | 기존, 내보내기(DXF·다중 시점 이미지) 추가 |
| `scripts/fusion/parts_lib.py` | 규격 치수 표준 부품(접시머리 볼트 M2/M3, 인서트 너트) 생성 함수 | 신규 |
| `scripts/fusion/pcb_part.py` | 치수 파일(`<order_mpn>.dims.yaml`)로 PCB 부품 STEP + footprint DXF 생성 (기본형: 상자·원통·핀 열 조합) | 신규 |
| `scripts/check_pcb_part.py` | 치수 출처, DXF 레이어, 중심 = 패드 패턴 중심, STEP 원점·높이 = 치수 파일 일치 | 신규 |
| `scripts/fusion/mech_check.py` | Fusion 안에서 도는 검사: 간섭(`analyzeInterference`), 틈, 벽 두께, 볼트 목록 → JSON | 신규 |
| `shared/bus/topics.yaml`·`pipeline.yaml`·`artifacts.yaml`·`agents.yaml` | 주제·단계·산출물·도구 등록 | 수정 |
| `.claude/skills/requirements-interview/SKILL.md` | 콘셉트 절차를 `shared/mech/concept.md` 참조 한 줄로 | 수정 |

## 5. 동작

### 5.0 시작점: 콘셉트 또는 사용자 파일 [D12]
요구사항 인터뷰 시작 때 기존 기구 설계(STEP 등)·PCB 주요 부품 배치 파일을 묻는다. 받은 파일은 `00-Spec/02-Input/`에 두고 spec `mechanical.inputs`에 경로·종류·좌표 원점을 적는다.
있으면 콘셉트 3안을 건너뛰고 5.1이 그 파일에서 출발한다(배치 파일의 원점이 D10과 다르면 변환하고 변환값을 기록). 없으면 콘셉트 절차(`shared/mech/concept.md`).

### 5.1 `mech.interface` — 주요 부품 모델·배치·계약 (단계 `interface`, `gate_1` 뒤)
입력: spec(`mechanical.concept`·`mechanical.inputs`), 확정 콘셉트 또는 사용자 파일, `gate_1`에서 승인된 1차 부품 후보와 노출 부품 위치, 승인 부품 사양 요약(`02-PCB/05-Datasheet/specs/<order_mpn>.yaml`).
1. **주요 부품 모델** [D8·D9·D10]: 부품마다 데이터시트 기구 도면(외형·권장 랜드 패턴)에서 치수를 읽어 `<order_mpn>.dims.yaml`(값 | 쪽)을 쓰고, `pcb_part.py`로
   `01-Case/03-PCB/parts/<order_mpn>.step`·`.dxf`를 만든다. 도면이 없으면 제조사 공식 STEP을 찾되 내려받기는 사용자 승인. `check_pcb_part.py` 통과 필수.
   데이터시트 쪽 확인은 parts와 같은 `scripts/ds_figure.py`(page·crop)를 쓴다. 안테나 영역은 모듈 데이터시트의 keepout을 `keepouts`로 옮긴다.
2. **PCB 배치**: 콘셉트(또는 사용자 배치 파일)에 맞춰 부품을 PCB 위에 놓고 PCB 조립체(`03-PCB/pcb_assy.step`)와 배치 DXF(`03-PCB/placement.dxf`, 부품 DXF를 위치·회전대로 합친 것)를 만든다.
3. 콘셉트 형상과 배치에서 PCB 외곽·두께·위/아래 높이 한도·고정 홀·노출 부품 좌표·keepout을 뽑아 `interface.yaml`을 쓴다.
4. Fusion으로 외곽 스케치를 만들어 `03-PCB/pcb_outline.dxf`를 내보낸다.
5. `check_interface.py`: 형식, 외곽 닫힘, 홀·부품이 외곽 안, S11, 외곽 DXF↔yaml 일치, `placement.dxf` 중심점↔`fixed_parts` 좌표 일치(허용 0.01mm), 부품 간 겹침(BODY·PADS).

### 5.2 `mech.detail` — 케이스 상세 (단계 `mech_detail`)
입력: `interface.yaml`, 콘셉트 스크립트.
1. 콘셉트 스크립트를 `_temp/<task_id>/`로 복사해 상세화(셸 두께, 리브 S05, 보스·인서트 S03, 숨김 볼트 S06).
2. 표준 부품은 `parts_lib.py`로 생성. PCB는 5.1의 PCB 조립체(주요 부품 실장)를 쓰고, 모델 없는 부품 영역은 `max_height_*` 상자로 둔다.
3. `mech_check.py` 실행 → `_temp/<task_id>/check.json`. L2 위반은 규칙 ID·사유 기록.
4. MECH-S14 이미지 6장(정면·후면·상단·3각도·분해도) → 승인 카드.
5. 승인 후 최종 STEP을 `05-Assembly/`(부품별 + 조립), 표준 부품 STEP을 `04-Components/`에 둔다.

### 5.3 `mech.fit` — 실제 PCB와 간섭 검사 (새 단계 `mech_fit`)
입력: sch-pcb가 내보낸 부품 포함 PCB 조립 STEP(`01-Case/03-PCB/`), 승인된 케이스 STEP.
1. Fusion에 둘을 불러와 `mech_check.py`의 간섭·틈 검사.
2. 통과 → `fit_report`. 실패(조립 이슈) → **승인 카드로 사용자 결정** [D11]: 간섭 위치 이미지와 두 안(PCB 배치 변경 / 기구 변경)·각 영향(바뀌는 파일, 재검증 대상)을 보인다.
   PCB 배치 변경을 고르면 게시판으로 sch-pcb에 수정 요청(물린 쌍 `mech↔sch-pcb`, 왕복 3회 한도), 기구 변경을 고르면 5.2 절차로 케이스 수정. 5.1·5.2에서 생긴 조립 이슈도 같은 방식.

### 5.4 `mech.revise` — 3D 출력 피드백
입력: 사용자 메모(실측값·문제 위치·사진 경로). 5.2 절차를 해당 부품만 다시 실행하고 승인 카드로 끝낸다. 노출 부품 위치나 외곽이 바뀌면 `interface.yaml` 개정 → sch-pcb 재검증 요청 + 사용자 승인 (architecture 5장).

## 6. 파이프라인 변경

```yaml
mech_fit:    {owner: mech, needs: [kicad_pcb, case_step], gives: [fit_report]}
gate_pinmap: {gate: user,  needs: [pinmap, fit_report]}
```
`topics.yaml`: `mech.outline`(returns dxf) → `mech.interface`(returns interface_yaml). `mech.detail`·`mech.fit`·`mech.revise` 추가.
`agents.yaml` mech 도구: `Read, Write, Grep, Glob, Bash(python scripts/fusion/run_fusion.py:*), Bash(python scripts/check_interface.py:*)` (parts처럼 Bash 범위 제한).

## 7. `interface.yaml` 형식 (계약 요지)

```yaml
version: 1
boards:                    # D29: 보드 목록. 1장이면 하나
- id: main
  pose: {origin: [0,0,0], rot_deg: [0,0,0]}   # 케이스 좌표계에서 보드 원점·자세
  thickness_mm: 1.6
  outline:                 # 원본. 닫힌 경로, mm, 원점 = PCB 좌하단
    - {line: [[0,0],[50,0]]}
    - {arc: {center: [50,3], r: 3, start_deg: -90, end_deg: 0}}
  max_height_top_mm: 8.0
  max_height_bottom_mm: 2.0
  dxf: 01-Case/03-PCB/pcb_outline.dxf   # 파생물
  mounting_holes: [{x: 2.5, y: 2.5, dia: 2.2, screw: M2}]
  fixed_parts:   # 위치 = 부품 DXF 중심점(패드 패턴 중심, D10). sch-pcb는 이 좌표·회전을 그대로 쓴다
    - {ref: J1, mpn: TYPE-C-31-M-12, type: USB-C, x: 24.0, y: 0.0, side: top, rot: 0, approved: gate_1,
       step: 01-Case/03-PCB/parts/TYPE-C-31-M-12.step, dxf: 01-Case/03-PCB/parts/TYPE-C-31-M-12.dxf}
  placement_dxf: 01-Case/03-PCB/placement.dxf
  keepouts:      [{name: antenna, polygon: [[38,40],[48,40],[48,48],[38,48]], layers: all}]
```

## 8. 검사 규칙

| 규칙 | 방법 | 판정 |
|---|---|---|
| MECH-S07 | Fusion `analyzeInterference` (겹침) + 면 간 최소 거리(`measureMinimumDistance`)로 맞물림 종류별 틈(`rules/soft-rules.md` MECH-S07 표: 상·하 케이스·PCB 안착 0.2/0.1, 개구부·움직이는 부품 0.2mm). 면 쌍의 종류는 부품 이름·역할로 정한다 | 겹침 = L1급 수정 필수, 틈 부족 = L2 기록 |
| MECH-S04 | 셸 두께 파라미터 + 구멍·리브 주변 최소 거리 샘플링 | < 1mm면 L2 기록 |
| MECH-S08·S09 | 표준 부품 이름 규약(`BOLT_M2x6_ISO10642`)으로 목록 확인 | 지름 2종 이상 또는 접시머리 아님 → L2 |
| MECH-S11 | `interface.yaml` 홀 좌표 vs 외곽 | 미정 기준(11장) |

## 9. 시험

- `check_interface.py` 자체 시험: 정상 1, 열린 외곽, 외곽 밖 홀, DXF 불일치 (parts 검사처럼 실패 사례 위주).
- `check_pcb_part.py`: 정상 1, 출처 없는 치수, 중심 ≠ 패드 패턴 중심, PIN1 레이어 누락.
- 실제 부품 2개(USB-C, ESP32-S3 모듈)로 STEP·DXF를 만들어 KiCad에 3D 모델 offset 0으로 붙여 위치가 맞는지 확인.
- `mech_check.py`: 일부러 겹친 상자 2개, 0.1mm 틈 상자로 간섭·틈 검출 확인.
- 실측: interview-test 콘셉트 C2로 `mech.interface` → `mech.detail` 실제 `claude -p` 1회 (비용 실행 전 승인).

## 10. 빌더에게 남긴 것 (다른 에이전트 요구)

- **sch-pcb**: `fixed_parts` 부품은 좌표·회전·면을 그대로 배치하고, KiCad footprint 원점을 패드 패턴 중심에 맞춘 뒤 `PADS` 레이어와 패드를 대조한다. 3D 모델은 `step` 경로를 offset 0으로 연결한다.
  pcb 단계 끝에 부품 포함 PCB 조립 STEP을 `01-Case/03-PCB/`에 내보낸다(`mech_fit` 입력). `interface.yaml` 외곽·홀·노출 부품·keepout을 지킨다.
- **requirements-interview 스킬**: 콘셉트 절차를 `shared/mech/concept.md`로 옮긴 뒤 참조만 한다. 시작 질문에 기존 기구 설계·부품 배치 파일 유무를 추가하고(D12), 받으면 `00-Spec/02-Input/` + spec `mechanical.inputs`. spec 계약에 `mechanical.inputs` 항목 추가.
- **폴더 트리**(`scripts/init_project.py`, CLAUDE.md): `00-Spec/02-Input/`, `01-Case/03-PCB/parts/` 추가.

## 11. 미정

- MECH-S11 "외곽 쪽" 수치 기준 (제안: 홀 중심이 가장 가까운 외곽 변에서 5mm 이내, 중앙 1/3 영역 밖).
- 벽 두께 국부 측정의 샘플링 방법 — 구현 계획에서 시험으로 확정.
- 데이터시트에 기구 도면이 없는 부품(일부 모듈·커넥터)의 처리 — 제조사 STEP 사용 시 원점을 D10으로 옮기는 변환 규칙.

## 12. 개발 전 과정 역할 확장 (브레인스토밍 2026-12-04, 사용자 선택: 4묶음 모두)

사용자 공정(3D 프린트 확인 → 금형 업체 사출)의 두 전환점에서 손작업을 줄이는 것이 목적이다.

### 12.1 검증 강화 [D13] — `mech_check.py` 확장, 5.2·5.3에서 실행
| 항목 | 방법 | 판정 |
|---|---|---|
| 공차 누적 | `_temp/<task_id>/stackup.yaml`에 치수 사슬(버튼 돌출, USB 개구부 정렬, 커버 맞물림 등)을 적고 worst-case·RSS 계산. 공차는 **사출 기준 MECH-S07 표 값**을 쓰고 3D 프린트에도 같은 값을 적용한다 (사용자 결정 2026-12-04: 두 공정 공차 차이가 크지 않음) | 기능 한계 초과 시 L2 기록 + 승인 카드에 표시 |
| 사출 성형성 | 살두께 분포(최대/최소 비, 두꺼운 국부), 사출 방향 기준 광선 샘플링으로 언더컷 감지(S10 자동화). 구배는 검사·설계 안 함 | 언더컷 = L2(S10), 두께 비 기준은 미정 |
| 조립 순서 | 분해도 순서대로 부품 경로·볼트 축 위 드라이버 원통(지름·길이) 접근 간섭 | 막히면 조립 이슈 → D11 사용자 결정 |
| 안테나 주변 | `keepouts`(antenna) 부피 안 금속(볼트·인서트·자석) 유무 | 있으면 L1급 수정 필수 |

### 12.2 시제품·양산 패키지 [D14] — 새 주제
- `mech.proto` (승인 뒤): 부품별 STL, 추천 출력 방향(서포트 최소·외관 면 위), 오버행 경고, 슬라이서 메모, 내부 버전 각인. 위치 `01-Case/05-Parts/proto/v<N>/`.
- `mech.release` (`mech_fit` 통과·사용자 확정 뒤): 금형 업체 전달 패키지 — STEP + 2D 도면. 위치 `01-Case/05-Parts/release/`.
  - **2D 도면은 반드시 Fusion 스케치로 그리고 정확한 치수를 입력한 뒤 DXF로 내보낸다** [사용자 결정 2026-12-04]. 치수는 스케치 치수(`sketchDimensions`)로 넣어 형상과 값이 묶이게 하고, 손으로 적은 글자 치수는 쓰지 않는다.
  - 부품마다 정면·평면·측면 투영 스케치(`project`/`intersect`로 3D 모델에서 투영) + 중요 치수. 재질·색상·표면 텍스처(VDI)·희망 파팅라인·게이트·외관 면은 스케치 텍스트로 표기.
  - 검사: 내보낸 DXF의 치수 값 ↔ 모델 측정값 일치(허용 0.01mm), 중요 치수 누락 없음.
- 재질 제안: 요구(온도·난연 UL94·내화학)에 맞춰 후보 2~3개를 출처(재질 데이터시트) 붙여 비교 → 사용자 승인.
- 기구 BOM: 볼트·인서트·고무발·스티커·도광·개스킷 목록 `mech_bom.yaml` → bom 에이전트 입력 (`artifacts.yaml` 등록).

### 12.3 기능 부위 패턴 라이브러리 [D15]
`scripts/fusion/patterns.py`(형상 함수) + `shared/mech/patterns.md`(각 패턴의 파라미터·권장값·근거). 대상: 버튼(스트로크·키캡·러버돔/택트), LED 도광(라이트 파이프), 마이크·스피커 음향 포트, 스냅핏(형상 패턴만, 변형률 계산은 하지 않음 — D25), USB 개구부 여유, 배터리 공간(리튬 폴리머 팽창 여유·케이블 길), 통기구.
권장값은 출처를 붙이고, 사용자가 쓰며 고치는 값은 MECH-S 규칙처럼 ID를 붙여 관리한다(예: `MECH-P01`).

### 12.4 인증·출하 [D16]
- 라벨(KC/FCC/CE)·로고·인쇄·레이저 마킹 자리: spec 인증 항목에서 필요한 라벨 크기를 받아 외관 면에 영역 확보, S14 이미지에 표시.
- 포장: 제품 외형 + 완충 여유로 박스 내부 치수 제안 (`mech.release`에 포함).
- 조립 지침서: 12.1 조립 순서대로 단계별 분해도 이미지 + 볼트·토크 메모 HTML.

### 12.5 구현 순서 (제안)
1. 핵심: 5.1~5.3 (주요 부품 STEP·DXF, interface, 케이스 상세, mech_fit) + S04·S07·S08·S09·S11
2. 검증 강화(12.1) + 패턴 라이브러리(12.3) — 상세 설계 품질에 직결
3. 시제품 패키지 `mech.proto` (12.2 앞부분)
4. 양산 패키지 `mech.release`·재질·기구 BOM·인증·출하(12.2 뒷부분, 12.4)

### 12.6 위험·미정
- 2D 도면은 Fusion Drawing(도면 작업 공간) API가 아니라 **스케치 + 스케치 치수 → DXF**로 만든다. 스케치 DXF 내보내기에 치수 객체가 그대로 실리는지 구현 첫 단계에서 시험한다(안 실리면 치수 값을 DXF DIMENSION 엔티티로 보강하되 값은 Fusion 스케치 치수에서만 가져옴).
- 살두께 비 기준.
- 이 확장으로 `mech.md` 프롬프트가 커진다 → 주제별 절차를 `shared/mech/*.md`로 나누고 요청 주제에 맞는 파일만 읽게 한다(토큰 절감, 버스 설계 13장 방식).

### 12.7 사용자 손작업 줄이기 (브레인스토밍 인터뷰 2026-12-04)
사용자가 꼽은 시간 많이 드는 일: **부품 치수 모델링, 케이스 수정 반복, 3D 출력 후 맞춤 확인** (금형 업체 전달은 해당 없음).
- **부품 치수 확인 [D20]**: 5.1-1의 `<order_mpn>.dims.yaml`마다 데이터시트 도면 crop(`ds_figure.py crop`)과 Fusion 렌더·DXF를 나란히 놓은 확인 HTML을 만든다.
  Codex가 같은 도면에서 치수를 따로 뽑아(`codex.mech_dims`, `codex.parts_compare`와 같은 방식) 대조하고, 불일치 칸만 원문 재확인 → 남은 불일치는 승인 카드로 사용자 확인.
- **케이스 자동 추종 [D18]**: 상세 스크립트는 형상을 `interface.yaml`에서 계산한다 — 보스(`mounting_holes`), 개구부(`fixed_parts` + S07 개구부 틈), PCB 안착 리브(외곽 + S07 안착 틈), 부품 회피 포켓(부품 STEP 외형 + 틈).
  배치가 바뀌면 같은 스크립트를 재실행하고, 바뀐 부위를 표시한 전후 비교 이미지를 승인 카드에 붙인다. 손으로 고친 형상(스크립트 밖 수정)은 두지 않는다.
- **부분 시험 출력물 [D19]**: `mech.proto`가 전체 STL과 함께 맞춤 부위(개구부·스냅핏·버튼·PCB 안착부)만 상자로 잘라낸 작은 STL을 만든다(`proto/v<N>/coupons/`).
- **확인 체크리스트 [D19]**: `proto/v<N>/checklist.yaml` — 항목마다 잴 치수 또는 확인 동작, 설계값, 실측값 빈칸, 관련 부위 이미지. 사용자가 실측값을 채워 `mech.revise`에 그대로 넣는다.

### 12.8 운영·재사용·외관·강도 (브레인스토밍 인터뷰 2026-12-04, 2차)
- **부품 공용 라이브러리 [D21]**: `shared/mech/parts/<order_mpn>/`(`.step`, `.dxf`, `.dims.yaml`, 확인 HTML). 5.1-1은 먼저 여기를 찾고, 있으면 복사(모델링·Codex 비용 0). 없을 때만 새로 만들고 D20 통과 후 등록. parts의 이전 승인 부품 재사용(parts 설계 15장)과 같은 방식.
- **피드백 학습 [D22]**: `shared/mech/revise_log.yaml`에 `mech.revise`마다 (부위 종류, 규칙 ID, 바꾼 값, 이유)를 쌓는다. 같은 종류·같은 방향 수정이 2회 이상이면 결과에 규칙 변경 제안(근거 이력 포함)을 넣고 승인 카드로 묻는다. 규칙 파일은 사용자 승인 뒤에만 고친다.
- **Fusion 사용 중 [D23]**: `run_fusion.py` 시작 시 Fusion 문서 목록을 확인한다. 에이전트가 만든 문서(이름 접두 `AGENT_`) 외의 문서가 열려 있으면 실행하지 않고 `needs_approval`로 끝낸다. 멈춤 복구의 강제 종료도 같은 조건일 때만 한다(요구사항 스킬의 콘셉트 실행에도 적용).
- **색상안 비교 [D24]**: 승인 카드 또는 `mech.release` 전에, 외관 부품에 색 2~4안을 입힌 같은 시점 이미지를 한 시트(HTML)로 만든다. 색 값은 사용자 입력 또는 spec 외관 항목.
- **보스 강도 [D25]**: 보스 외경·벽 두께·리브 수를 인서트 너트·나사 제조사 설계 가이드 권장값(출처 쪽 기록)과 대조해 `mech_check.py` 결과에 넣는다. 부족하면 L2 기록. 12.1의 다른 검사와 함께 실행.
- 다루지 않음(사용자 결정): 무게·무게중심, 스냅핏 변형률 계산, 낙하 해석, 사실적 제품 렌더.

### 12.9 직접 수정·중간 확인·다중 보드 (브레인스토밍 인터뷰 2026-12-04, 3차)
- **사용자 직접 수정 [D26]**: 사용자가 부품 하나를 Fusion에서 고치겠다고 하면 그 부품만 `--history` 모델로 만들어 넘긴다(저장은 사용자). 이후 그 부품은 `interface.yaml`의 `user_owned: [<부품>]`에 올라 자동 재생성(D18)에서 빠지고, 사용자가 `01-Case/05-Parts/`에 둔 STEP이 원본이다. mech는 검사(12.1·S07·D25)와 다른 부품의 추종만 한다. 배치가 바뀌어 사용자 부품에 영향이 있으면 바뀔 부위를 이미지로 알려 사용자가 고치게 한다.
- **배치 중간 확인 [D27]**: `mech.fit`은 단계 밖에서도 sch-pcb가 요청할 수 있다(입력: 배치만 끝난 PCB 조립 STEP). 결과·조립 이슈 처리는 5.3과 같다(D11 사용자 결정). 물린 쌍 왕복 한도(3회)에 포함.
- **다중 보드 [D29]**: 7장 형식의 `board`를 `boards:` 목록으로 바꾼다. 보드마다 `id`, `pose`(케이스 좌표계 원점·회전), 외곽·두께·높이 한도·홀·`fixed_parts`·keepout. 부품 DXF 좌표는 각 보드 좌표계 기준(D10 그대로). 보드 간 커넥터는 양쪽 보드의 `fixed_parts`에 짝(`mate: <ref>`)으로 적는다.
- 다루지 않음(사용자 결정): 케이스 안 배선 경로·케이블 고정 구조 [D28].

### 12.10 사용자 설계 스타일 반영 (분석 `docs/research/2026-12-04_mech-style/README.md`, 인터뷰 2026-12-05)
- **파일 구조 [D30]**: 히스토리 모델 넘김(D26) 때 `run_fusion.py --history`가 클라우드 프로젝트·폴더·부품별 파일을 만들고 조립 파일에서 외부 참조로 넣는다. 케이스 형상은 조립 컨텍스트에서 Derive한 기준(PCB·부품)으로 만든다. 클라우드 저장은 사용자 확인 후(문서 저장은 되돌리기 어려움).
- **형상 습관**: 벽은 셸 대신 돌출로 만들고, 대칭(Mirror)·원형 패턴을 쓰며, 스케치는 완전 구속한다(사용자 파일 82%). 재질은 지정하지 않는 습관이라 재질은 12.2 재질 제안 때 처음 정한다.
- **치수 [D31]**: MECH-S15·S16(`rules/soft-rules.md`). 볼트 체결은 자가탭 하혈 Ø1.8이 기본, 인서트 너트는 MECH-S03(강도 필요 위치)일 때만 — 인서트 구멍 치수는 인서트 제조사 가이드에서 가져온다. 필렛 선호값 0.5/1/2mm(외곽 세로 모서리 2, 일반 1, 작은 곳 0.5)는 패턴 문서의 권장값.
- **모듈 패턴 [D32]**: `shared/mech/patterns.md`에 `MECH-P` 항목으로 MAG 측면 연결부(접점 피치·위치, 자석 Ø·간격)와 88/44 격자를 등록. 값은 사용자 파일(예: `MAG_Module_Camera_assembly`)에서 측정해 출처(파일·버전)를 붙인다 — 구현 때 측정.

