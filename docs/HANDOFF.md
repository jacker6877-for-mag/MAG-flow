# HANDOFF — claude.ai 대화에서 Claude Code로 이관

> 작성: 2026-11-18, 갱신: 2026-12-15 (interview-test C2 기구 상세 확정, USB Dock 기준 MECH-S44). claude.ai 채팅에서 진행한 설계 논의를 요약한 문서.
> Claude Code 세션은 이 문서와 `docs/architecture.md`를 기준으로 이어서 작업한다.

## 1. 지금까지의 흐름
1. 멀티 에이전트 구조 결정: 메인 감독 에이전트가 Task를 서브에이전트에 분배하고, 검증된 결과를 받아 통합.
2. 하네스 설계 질문 리스트(A~J) 작성 → 사용자 답변 및 아키텍처 초안 수령 (`harness-questions-answered.md`).
3. 검토 v0.2 → 사용자 결정 반영 v0.3 → 실행 환경 결정 v0.4 → 에이전트 간 통신 게시판 v0.5 (`architecture.md`).

## 2. 확정된 결정
- 규칙 우선순위: **DFM(Hard) > 사용자 개발 관점(Soft)**. Soft 규칙은 사용하며 피드백으로 수정.
- 기구: 3D프린터로 확인 → 사출. 구배 등은 금형 업체가 변경 → 에이전트는 구배 설계 안 함.
- Fusion 360: STEP만 출력. 특정 요청 시에만 구속 없는 히스토리 모델로 변환.
- 회로: 전원 **레일당** 벌크 캡 3개 이상.
- PCB: GND Pour Outline 이격 **0.3mm 이상**. 규칙 6번(종단 Top/횡단 Bottom) 우선 → 1번(레이어 변경 최소화).
- 서브에이전트 출력: md 필수 아님. 대시보드가 현황·결과물·검증 데이터를 보여줄 수 있으면 됨 → 공통 JSON(`schemas/agent-result.schema.json`).
- 실행 환경: Claude Code CLI. **Claude Agent SDK 미사용.**
- 대시보드: 로컬 PC를 서버로 사용, 외부 접속은 DDNS가 있으나 **VPN 경유** 권장(포트 직접 개방 금지). 자유 입력 명령창 없음.
- 승인: Task 경계에서 `needs_approval`로 종료 → 사용자 선택 → `--resume`으로 재개.

## 3. 미정 항목
- 부품 자동 대체 허용 범위 (결정 전까지 모든 대체는 승인 필요)
- 형상관리: 에이전트 vs 하네스 (추천: 기본 하네스 자동 커밋, 판단 필요 시에만 에이전트)
- 충돌 우선순위 (제안: 안전 > DFM > 기구 기능 > 디자인 > 단가)
- PART-S01에 "재고 충분 + JLCPCB Basic 우선" 추가 여부

## 4. 현재 단계: 1단계 요구사항 에이전트 완료 (2026-11-28) · 에이전트 버스 완료 (2026-11-30) · 부품 검증 에이전트 구현 (2026-12-01) · 기구 에이전트 구현·실사용, interview-test C2 상세 확정 (2026-12-05~14, 브랜치 `mech-core`) · 회로·PCB 에이전트 1차-A (2026-12-15)
- 구현: `.claude/skills/requirements-interview/` (`/requirements-interview`). 스킬로 만든 이유: 서브에이전트는 실행 중 사용자에게 질문할 수 없음
- 체크리스트 87항목 (`checklist.yaml`): 일반 하드웨어 설계 착수 정보 조사(`docs/research/2026-11-27_hw-design-inputs.md`) + 1·2·3순위 보완 반영
- 전달 계약 v5 (`shared/contracts/spec.contract.yaml`, 설명 `spec.md`, 검사 `scripts/check_spec_contract.py`, 자체 시험 15건)
  - block: 보호 회로, 센서별 범위·정확도·주기, PCB 특수 신호·최대 전압, 고장 대응·디버그 출하, 적용 규격·법정 인증(판매 제품), 부품 정책 등
  - route: 전원 트리, PCB 외곽, 커넥터, 제조·분해·외관, 펌웨어 모드, 수용 기준·생산 테스트·교정 등 → 담당 에이전트
- 기구 콘셉트: Fusion 360 시안(STEP, 약 5초) → 확정안만 히스토리 모델(`--history`). `scripts/fusion/run_fusion.py`
  - Fusion 멈춤 시 강제 종료·재실행·1회 재시도, 시작 메뉴 바로가기 런처 사용, MCP 호출 시간 제한
- 시험 프로젝트:
  - `projects/test-product` spec v5 (계약 v5, 부품 정책 JLCPCB·LCSC 5단계)
  - `projects/interview-test` spec v1 — 처음부터 끝까지 시험 인터뷰 (질문 11회, 콘셉트 3안 + 부품·PCB 피드백 + 분해도·간섭 검사). 찾은 문제 6건 수정 완료
- 에이전트 버스 구현 완료 (2026-11-29): 서브에이전트가 메인을 거치지 않고 게시판으로 요청을 주고받음
  - `scripts/bus.py`(post·run·status·answer·provide·next·start·cancel), 등록부 `shared/bus/`, 프로젝트 폴더 `98-Bus/`
  - 설명 `shared/bus/bus.md`, 설계 `docs/superpowers/specs/2026-11-29-agent-bus-design.md`
  - 2026-11-30: 실제 `claude -p` 2회 실측(설계 7.1·7.2에 기록), 최종 검토 지적 수정(`run --agents` 실행 시점 적용, 사용자 요청 blocked/failed 확인 카드, 재개 시 입력 변경 허용, 고아 claim 잠금 정리)
  - 2026-11-30: 토큰 절감 코드·문서 완료 (설계 13장, 계획 `docs/superpowers/plans/2026-11-30-bus-token.md`): 입력 색인(`98-Bus/index/`), 결과 `summary/index`, `agents.yaml` + 요청 `launch` 고정. 설명 `shared/bus/bus.md` "토큰 절감"
- 부품 검증 에이전트(parts) 구현 (2026-12-01, 브랜치, 설계 `docs/superpowers/specs/2026-12-01-parts-verifier-design.md`) — 실제 `claude -p` 실행은 아직 (5장 1번)
  - 정의 `.claude/agents/parts.md` (주제 `parts.verify`·`parts.select`), 결과 계약 `shared/contracts/parts.md`, 검사 `scripts/check_parts_verified.py`, 판정 기준 `rules/parts-criteria.md`(PART-C), `rules/soft-rules.md` PART-S04~S08
  - 게시판: `returns` 산출물 강제, `parts_verified_yaml` 검사, `parts.select` Codex 동반 하위 요청(`scripts/codex_agent.py`), 승인 부품 데이터시트 내려받기(`02-PCB/05-Datasheet/`), KiCad 풋프린트 이름 목록 `shared/kicad/footprints.txt`. 설명 `shared/bus/bus.md` "부품 검증 연동"
  - codex 실행 파일: PATH에 없으면 `%LOCALAPPDATA%/OpenAI/Codex/bin/<hash>/codex.exe`(가장 새 것)
- 회로·PCB 에이전트(sch-pcb) 1차-A 구현 (2026-12-14~15, 브랜치 `claude/awesome-austin-937c7d`, 설계 `docs/superpowers/specs/2026-12-14-sch-pcb-agent-design.md`, 계획 `docs/superpowers/plans/2026-12-14-sch-pcb-agent.md`) — 실제 `claude -p` 실행은 아직
  - 규칙 SCH-S09~S16·PCB-S10, 결과 계약 `shared/contracts/sch.md` (ad403ba)
  - `scripts/sch_block.py`: 블록 찍기(`stamp`)·등록(`register`)·전원 심볼(`power`)·목록(`list`), 전원 심볼 라이브러리 `shared/kicad/hw_power.kicad_sym`, 첫 블록 `shared/kicad/blocks/ldo_rail` (f94fe47, 6682a4c)
  - `scripts/sch_check.py`: kicad-cli 넷리스트·ERC로 SCH-S02·S08·S09·S13·정격 판정, 레일 전압은 `--rail NAME=전압` (44301bc, 79e016b)
  - `scripts/spice_run.py`: ngspice 실행기(빈 출력 폴더 강제, 실패를 성공으로 보고하지 않음)·모델 등록 `shared/spice/` (fe7c83c)
  - `scripts/sch_symbol_check.py`: 새 심볼과 데이터시트 핀 배치·핀맵 비교 그림 (SCH-S16) (3643f2d)
  - 에이전트 정의 `.claude/agents/sch-pcb.md`, 게시판 등록: `agents.yaml`(MCP `shared/bus/mcp/sch-pcb.json`의 `kicad` 하나, 도구 허용 목록), 주제 `sch.revise` 추가

## 5. 다음 할 일
0. **토큰 절감 측정 — 완료 (2026-11-30)** — `scripts/measure_baseline.py`로 실제 `claude -p` 30회(7.73 USD), 결과 `docs/evaluations/2026-11-30_baseline-tokens.md`. 정확도 탈락 없음, 기본 맥락 최대 −91%. `shared/bus/agents.yaml` 값 사용자 승인·반영(공통 `setting_sources: project,local`, `mcp_config: ""`, 역할별 도구, 모델 미지정). 다음: 각 에이전트를 만들 때 이 값으로 시험 1회(도구 부족 확인), sch-pcb는 KiCad MCP 1개짜리 `shared/bus/mcp/sch-pcb.json` 작성
1. **부품 검증 에이전트(parts) — 구현 완료(브랜치), 실제 실행 시험 남음** (`.claude/agents/parts.md`, 이름은 등록부 owner `parts`와 같아야 해서 `parts-verifier.md` 대신) — 남은 일(계획 Task 9): interview-test의 I2S 앰프 비교(MAX98357A vs NS4168)를 `parts.verify`로 올려 실제 `claude -p` 1회 끝까지 실행(도구 부족 확인), 비용은 실행 전 사용자 승인
   - 2026-12-03: 설계 17장(계획 Task 10~14) 완료 — 결과 형식 v2(분류·주문 품번·구매처 4곳·환율), 단가 계산 `scripts/parts_cost.py`(done 때 `parts_cost_<req_id>.yaml`), 데이터시트 파일명 `<분류>_<제조사>_<주문품번>.pdf`·사본 `_copy` 대체·`status` 표시, 프롬프트 갱신, `--resume` 비용은 누적값 → 실행분으로 기록. 이 브랜치는 아직 master에 병합 전
   - 2026-12-03: 실제 실행 4차(R-20261203-0001, LDO 2개 verify) 완료 2.75 USD — v2 형식·승인·데이터시트·단가 파일 모두 동작. 사용자 피드백: 승인에는 그림 포함 비교표 필수(전형 회로·핀맵·패키지 이미지) → 자동화 설계 필요, 카드 답 메모 칸 필요, PDF 본문은 Read(pages)로 읽게 할 것. 기록 `docs/evaluations/2026-12-01_parts-agent-run.md` 4차
   - 2026-12-03: **비교표 자동화 구현(설계 18·18.1장) 완료, 실측 전** — 항목표 `rules/parts-compare.md`(PART-K v1, 사용자 승인), 도구 `scripts/ds_figure.py`(fetch·page·text·find·crop·verify·diff·html, 시험 `scripts/test_ds_figure.py`, PyMuPDF 필요), 계약 `considered[]`·`approval.note`, `bus.py answer --note`, 게시판 비교표·검증 기록 검사, Codex 독립 추출 `codex.parts_compare`, parts 프롬프트 "비교표" 절, `agents.yaml` parts에 `Bash(python scripts/ds_figure.py:*)`. R-20261203-0001 표를 새 도구로 다시 만듦(원문 확인 26칸 ok, Codex 대조는 skip): `projects/interview-test/02-PCB/05-Datasheet/compare_R-20261203-0001.html`
   - 2026-12-03: 실측 5차(R-20261203-0002) 승인 카드까지 동작 — PDF 받기·verify·Codex 독립 추출(R-20261203-0003, 같음 15·불일치 11 → 원문 재확인, TLV 노이즈 71.5→143 수정)·HTML. 본 실행 2.74 USD. Bash 패턴 동작 확인
   - 2026-12-03: 사용자 피드백으로 **비교표 형식 v2** (설계 18장 '표 형식 v2', `rules/parts-compare.md` v2) — 추천 맨 위, 조건 영어 표, 검토 부품 3~5개, 불일치 링크·맨 아래 사유, 패키지 L·W·H+도면, 계산·θJA 행·검증 기록 제거, 양산 100개. 5차 표를 v2로 다시 만듦(원 파일 `compare.v1.yaml`·`diff.v1.json` 보관)
   - 2026-12-03: 피드백 2차로 **표 v3** — 표 안 글은 데이터시트 영어 원문(항목 이름 영어), 쪽 번호 클릭 → 05-Datasheet PDF 그 쪽, 조건 표 삭제, 패키지 칸은 값만(조건·쪽 생략)·도면은 mm 표 없이 다시 자름, 데이터시트 못 찾으면 제조사 공식 사이트 검색. AP2112K 공식 데이터시트(DS39724) 확인: IQ 55µA typ/80 max로 탈락 사유 수정
   - 2026-12-03: 피드백 3차 **표 v4** — 쪽 링크를 공식 데이터시트 URL `#page=N`으로(로컬 상대 경로는 앱·휴대폰에서 안 열림), 검토 부품은 공식 데이터시트 URL 필수(없으면 빼고 새 부품). 5차 표: HT7833·AP2213K(공식 DS42665에 K 품번 없음) 제외 → MCP1700T-3302E/TT·TPS7A2033PDBVR
   - 2026-12-04: 쪽 링크는 로컬 PDF + 폰용 `web` 링크. **사양 요약(설계 18.2)** — done 때 승인 부품마다 `05-Datasheet/specs/<order_mpn>.yaml`(약 25줄, `값 | 조건 | p.쪽`), 다른 에이전트는 이것만 먼저 읽는다. 5차는 승인 전이라 아직 파일 없음(승인 답 후 재개 done 때 생성)
   - 2026-12-04: 5차 완료 — 두 부품 승인(RT9080 5V 상시 전원용, TLV75533 배터리 전원용), 총 6.25 USD, 사양 요약은 옛 코드 루프라 수동 생성. 기록 `docs/evaluations/2026-12-01_parts-agent-run.md` 5차
   - 2026-12-04: 브랜치 master 병합·push 완료(af8ccda)
1-1. **기구 설계 에이전트(mech) — 구현 완료, interview-test C2 기구 상세 확정 (2026-12-14, master 병합 전)** (설계 `docs/superpowers/specs/2026-12-04-mech-agent-design.md`)
   - 결정: Fusion API 유지, 콘셉트 절차는 mech 소유·실행은 스킬, `interface.yaml` 외곽 좌표가 원본(DXF 파생), MECH-S04·S07·S08·S09·S11 자동 검사, 표준 부품은 규격 치수로 생성, 승인 카드 + `mech.revise`, 새 단계 `mech_fit`(pcb 뒤 간섭 검사)
   - 추가 요구(D8~D12): 주요 부품(노출·대형·보드 간 커넥터·안테나) STEP + footprint DXF(BODY·PADS·CENTER·PIN1·HOLES) 생성, 기준점 = 패드 패턴 중심(STEP 원점 같음, KiCad offset 0), PCB 배치 후 기구 설계, 조립 이슈는 사용자가 PCB/기구 변경 결정, 기존 기구·배치 파일은 요구사항 인터뷰 시작 때 질문
   - 역할 확장(D13~D16, 설계 12장): 검증 강화(공차 누적·사출 성형성·조립 순서·안테나 금속), `mech.proto`(STL)·`mech.release`(금형 업체 STEP + 2D 도면은 Fusion 스케치 정확 치수 → DXF, 재질·기구 BOM), 기능 부위 패턴 라이브러리, 인증·출하(ESD 연면 거리는 다루지 않음). MECH-S07을 사출 기준 맞물림 종류별 표로 변경(4종 모두 0.2/0.1mm, 3D 프린트도 같은 값)
   - 브레인스토밍 인터뷰(D18~D20, 설계 12.7): 케이스를 interface.yaml에서 계산해 배치 변경 시 재생성, 부분 시험 출력물 + 확인 체크리스트, 부품 치수는 도면 나란히 + Codex 대조
   - 2차(D21~D25, 설계 12.8): 부품 공용 라이브러리 `shared/mech/parts/`, 반복 수정 → 규칙 변경 제안(승인 후 적용), Fusion에 사용자 문서 열려 있으면 실행 대기, 색상안 비교 시트, 보스 강도만 검사
   - 3차(D26~D29, 설계 12.9): 사용자 직접 수정은 히스토리 모델로 넘기고 그 부품은 사용자 파일이 원본, sch-pcb가 배치 중간 mech.fit 요청 가능, 내부 배선 제외, interface.yaml `boards:` 목록(다중 보드)
   - 2026-12-05 사용자 Fusion 파일 69개 스타일 분석(`docs/research/2026-12-04_mech-style/`) + 인터뷰(D30~D32): 히스토리 넘김 때 사용자 파일 구조, MECH-S15(M2 구멍 Ø2.3/Ø4.0·자가탭 Ø1.8)·S16(상·하 겹침 1.2mm) 등록, 필렛 0.5/1/2 선호값, MAG 측면 연결부·88/44 격자 패턴. 구현 순서 4단계 제안
   - 다음: 설계 검토 → 구현 계획 → 구현. 미정 3건(설계 11장)
   - 2026-12-05~06 **기구 에이전트 1단계 구현(브랜치 `mech-core`, 계획 `docs/superpowers/plans/2026-12-05-mech-agent-core.md`)** — Task 1~8·10 완료(interface·DXF·부품 STEP·케이스 기능·측정·버스 주제·에이전트 정의, 6면 이미지·Fusion 멈춤 캡처, KiCad offset 0 확인). Task 9 실측은 **보류**: parts.select 승인 단계에서 사용자 피드백(약 18.3 USD 사용). 기록 `docs/evaluations/2026-12-05_mech-agent-run.md`. 카드 R-20261205-0003은 답하지 않은 채 대기
   - 2026-12-06 **부품 방식 카드·분류 세분화(계획 `docs/superpowers/plans/2026-12-06-method-card.md`, 인터뷰 `docs/design/2026-12-06_method-selection-interview.md`)** — 요구사항은 기능만, parts.select가 부품 조사 전 방식 카드(`rules/parts-methods.md` PART-M, `methods.yaml`), 분류별·커넥터 중분류별 비교 문서, 조합(pair: 스피커+앰프·로터리+택트), 배터리 공간·용량 이중 비교(PART-K-BAT01), 인터페이스 부품 치수 필수·도면 값 Codex 일치, `bus.py revise`. 실측 전
   - 2026-12-07 **Task 9 실측 완료**: 방식 카드 → 부품 승인 → mech.interface(PCB R31, ø68) → mech.detail 승인(`01-Case/05-Parts/`). 외장 안테나는 두께 미표기로 보류. 프로젝트 누계 약 94.7 USD. 남은 문제는 평가 기록 "재실행" 절. ESP32 모듈 전체 비교 문서 `projects/ref-esp32-modules/` 완료
   - 2026-12-07~08 카드 여러 질문 표시(8610ca3), 브랜치 전체 검토(`.superpowers/sdd/2026-12-05-mech-agent-core/branch-review.md`) 지적 I1~I3·M1~M8 반영(3ad3e32 외)
   - 2026-12-08 **사용자 피드백: 부품 DXF·배치 전부 틀림** → 계획 `docs/superpowers/plans/2026-12-08-footprint-placement.md`. 원인: 원본 라이브러리 대신 도면 손 판독(USB4105 신호 패드 y 0.53→0.575, MINI 패드 열 ±6.6→±7.0), 검사가 자기 일관성만 봄, 노출 부품 6개만 배치, 두께 1.0·홀 Ø2.3·USB 벽에서 3.4mm 안쪽, PCB 외곽을 콘셉트에서 가져옴.
     고친 것: `footprint.py`(KiCad 원본 가져오기), 실제 패드 모양·드릴·실크 0.2 DXF, 원본 대조·Codex 대조(`codex.footprint`) 검사, 원본 STEP + 랜드 스케치, SVG 확인 그림, MECH-S17~S24 규칙·검사(두께·홀·USB 1mm·기능 커버), 보스가 홀을 지나고 리브가 PCB 받침, `05-Assembly`, 데이터시트 부품명 폴더, PART-S02 Digikey·Mouser·PART-S09 배터리 출처 (c7a67c2, eae1737)
     interview-test: 옛 배치·부품 모델은 `_trash/261208_old-placement`, 라이브러리 옛 모델은 `shared/mech/parts/_trash/261208_old-handread`, 백업 `01-Case/01-Backup/261208_Case.zip`·`02-PCB/01-Backup/261208_PCB.zip`
   - 2026-12-08 이후: Fusion 로그인 후 make_part 생성 시험 → mech.interface 재실행 → mech.detail까지 진행(아래). spec에 `functions[]`가 없어 기능 커버 검사는 여전히 건너뜀(요구사항 보강 필요)
   - 2026-12-08 랜드 패턴을 STEP에 두께 0 면(`LAND_<mpn>`)으로(Fusion STEP 내보내기가 스케치를 뺌), Codex 랜드 패턴 대조 수정(경로·그림 첨부·근거 판정), check_interface 겹침을 BODY·PADS 도형별로, `bus.py note`
   - 2026-12-09 정중앙 단면도 도구 `scripts/fusion/section.py` + 규칙 MECH-S25(DXF 결과물)·S26(기구 변경 질문엔 단면도)·PART-S11(데이터시트 없는 부품 제외), 배치 DXF에 PCB 외곽·부품 이름·중심 좌표표, **공용 부품 라이브러리 16종 등록**(사용자 승인). mech.detail 카드 R-20261209-0008 승인(M2×16 탑캡 보스 체결) → `01-Case/05-Assembly`·`02-STEP` 최종 배치
   - 2026-12-10 `scripts/backup.py`(에이전트용 `01-Backup/YYMMDD_<이름>.zip`·`_archive` 압축 + `_trash` 이동), `bus.py retry`가 blocked 요청도 같은 세션으로 재시작. interview-test: 범폰 Ø8.6×1.8을 볼트 머리 포켓(Ø9.0×1.5)에 붙이는 안 승인·05-Assembly 교체(백업 `261210_Case_2.zip`)
   - 2026-12-11 **배터리 교체**: 원래 PTHAUS 판매 링크(LP503030)가 오류 → 대체 조사 후 사용자 선택 DZ603030 3.7V 500mAh 30×30×6.0(데이터시트 없음, PART-S11 예외 사용자 승인). 규칙 PART-S12(배터리 후보는 용량별 동작시간을 크기와 같이 제시, `02-PCB/05-Datasheet/_listing_pthaus_261211/runtime.md`). 케이스: EC28A 탭 끝 z 7.0 − 0.2 → 배터리 바닥 z 0.8, 바닥 덧살은 사용자 거부 → **트레이 바닥 전체 0.2 내림(평평, 배터리 아래 1.0, 높이 25.2 사용자 허용)**, 05-Assembly 교체(백업 `261211_Case.zip`)
   - 2026-12-11 **배터리 커넥터 규칙 PART-S13**: 1.25 피치 보드 커넥터는 Molex 530470210(수직)·530480210(앵글). parts.verify R-20261211-0001(1.0 A, 짝 하우징 51021-0200, 스루홀) → mech.interface R-20261211-0003으로 J4 BM02B-GHS-TBT → 530470210 교체(간섭 0). 처음엔 내가 요청에 "데이터시트 치수로 제작"을 지시해 MECH-S23 위반 → 사용자 지적 → R-20261211-0004로 **Molex 공식 STEP(STEP AP242)**으로 교체, 530480210도 등록(라이브러리 18종)
   - 2026-12-11 운영 메모: 웹 검색용 Chrome은 에이전트가 직접 `chrome.exe --remote-debugging-port=9222 --user-data-dir=%TEMP%\chrome-debug`로 띄우고 `agent-browser --cdp 9222`로 연결. Fusion에 사용자 문서가 열려 있으면 러너가 멈추고, 문서를 모두 닫으면 작업용 모델도 닫혀 explode·step 그림 전에 build를 다시 해야 함
   - 2026-12-11~12 **사용자 설계 원칙 인터뷰(claude.ai)** — 사용자가 직접 설계한 MAG 모듈 5종(Battery·LCD·Camera·Dock·Node) Fusion 모델을 짚으며 설계 이유를 물음. 규칙 `rules/mech-rules.md` MECH-S27~S42(soft-rules에서 연결, mech.md '먼저 읽을 것' 4번에 detail·fit·revise 때 읽도록 추가), 원본 `docs/research/2026-12-11_mech-design-interview.md`, 스킬 `.claude/skills/mech-design-rules/`, 사용자 모델 읽기 전용 도구 `scripts/fusion/model_review.py`. 미확인 4건은 2026-12-12 사용자 답으로 확정: S30 M2×8은 MAG만(다른 제품은 제품 안 통일), S32 포켓 깊이 상황별, S37 모든 노출 커버, S40 지름 기준 없음
   - 2026-12-13 규칙 MECH-S43(언더컷 최소화)·S45(조립 동선·고정 근거 검증)·S46(부품–PCB 외곽 간격은 부품 간 기준), `scripts/part_spacing.py`(부품 간·PCB 외곽 간격 검사), `mech_measure.py` 작은 면 얇은 막 누락 수정, 로터리 엔코더 EC21A1540401 공용 부품 등록(Alps 원본 STEP·데이터시트, 라이브러리 20종)
   - 2026-12-13 **USB 구멍 반복 지적(3회 이상) → 기준 설계 고정**: 학습 데이터(2026-12-04/11)에 USB 형상이 없던 것이 원인. 사용자 `Case_Dock_Top` USB 자리를 기준으로 MECH-S44 보강 — 슬롯 옆면은 USB와 평행한 일자·간극 0.2, 구멍 둘레는 한 파트 벽(분할선·턱이 밖에서 안 보임), 구멍 위 벽·외피 ≥1.0(가장 얇은 곳), 벽이 얇으면 국부가 아니라 **분할선 전체를 높임**. 틀린 예 R-20261213-0007. 캡처·비교 그림 `shared/mech/reference/usb_dock_261213/`, S18에 같은 내용 연결
   - 2026-12-14 **C2 상세 설계 확정(R-20261214-0001, R-0008 이어받기)**: PCB R31.45·J1 앞면 −32.45·벽 안쪽 R31.65, USB 외피 구멍 9.34×3.56 R1.48(zc 12.23)·안쪽 슬롯 ±4.67 일자·탑캡 누름 탭은 슬롯 안에만. mech_check L1 0건, 최소 벽 TRAY·TOPCAP 1.0, 단면 y0 구멍 위 1.04·y4.5 외피 1.05. Codex 교차 검증 "확인 불가" 4건(구멍 위 1.04가 Dock보다 얇음, USB 하중 지지 = 탑캡 탭·보스 안착·볼트) 설명 후 사용자 승인. 남은 L2: MECH-S07 접촉 0.0(BUMPON·TOPCAP↔PCB·LEDRING), PCB–DIAL 0.1
     최종: `01-Case/05-Assembly/`(C2_ASSEMBLY·EXPLODE·TRAY·TOPCAP·DIAL·BUTTON·LEDRING STEP, 조립 그림, `C2_USB_변경설명.svg`), 볼트 STEP `04-Components`, interface.yaml·placement.dxf·pcb_outline.dxf 갱신, 백업 `01-Backup/261214_Case.zip`, 작업 폴더 `_archive/261214_*.zip`. Dock 비교 자료로 `_temp/R-20261213-0007.1`은 남겨 둠. 커밋 133329b(push 완료)
   - 운영 메모: Fusion이 멈추면 스크립트가 빈 메시지를 돌려줌 → 사용자 재시작 후 `ping`으로 확인. 에이전트가 입력 파일을 스스로 고치면 `retry`가 "입력이 바뀜"으로 막힘 → 이어받기 요청을 새로 올림. mech 에이전트는 Codex 권한이 없어 Codex 교차 검증은 메인 세션이 직접 실행
   - 다음(interview-test): 배터리 리드 실물 확인(PicoBlade 여부·극성), PCB 1.6T에서 530470210 드릴(권장 구멍은 t=0.8 기준), 레벨 시프터 선정, 소리 깨움 마이크(VM3011 단종) 결정, LED 대기 2.03 mA 차단 회로, ES8311 대기 전류, spec.md 갱신, 막힌 요청 R-20261209-0006
   - `mech-core`는 master에 병합됨(PR #4, 2026-12-15). sch-pcb는 브랜치 `sch-pcb-core`에서 따로 진행
1-2. **회로·PCB 에이전트(sch-pcb) — 1차-A 구현 완료, 실사용 시험 1 완료, 4분할 재설계 예정** (4장 마지막 항목)
   - **목표 재정리 (사용자 2026-12-16) — 이 항목이 회로 에이전트 개발의 기준이다. 검증 도구를 더 깊게 파지 않는다.**
     - 흐름: ① 요구사항 에이전트가 기능 명세 확정 → ② 부품 에이전트가 부품 선정 → ③ 회로 에이전트가 명세와 선정 부품으로 회로도 작성 → ④ 회로 검증 에이전트가 데이터시트·응용 노트·웹의 참고 회로로 검증. 검증 자료는 부품 에이전트가 이미 찾은 것을 쓴다(부품 에이전트는 부품이 확정되면 회로 에이전트용 자료를 찾는다). ⑤ 에이전트끼리는 게시판으로만 요청을 주고받는다.
     - 회로 에이전트 도구: 웹 검색, PDF 데이터 추출, KiCad.
     - 목표: (1) 부품 심볼을 그려 공용 라이브러리로 관리 (2) 상위 시트로 전체 시스템을 간단히 설명 (3) 하위 시트로 블록별 회로 구현 (4) EMI/EMC 대책을 반영한 부품 배치·회로 설계 (5) BOM 간소화를 위한 부품 중복 사용.
     - 현재 대비: (1) 있음(`shared/kicad/hw*.kicad_sym`, 블록 6개, SCH-S16·S17) (2) 없음 — 상위 시트를 실제로 만든 적 없음(규칙 SCH-S10만) (3) Power 시트 하나만 초안(`interview-test/02-PCB/_temp/R-20261215-0003/`, `04-Project`는 비어 있음) (4) 규칙 SCH-S01·S02·S04·S05만 있고 초안에서 확인한 적 없음 (5) 규칙 SCH-S03·S09, 범용 소자 13종 품번. 검증 쪽은 근거 묶음 형식·도구(`scripts/ds_ref.py`)까지 됐고 부품 에이전트가 묶음을 만드는 연결과 `sch-verify` 개정이 남음 — 최소한으로만 한다.
     - 다음: interview-test 전체 회로도(상위 시트 + 블록별 하위 시트)를 `sch`로 끝까지 그려 목표 (1)~(5)를 실제 결과로 확인한다. 무인 실행은 비용 승인 뒤.
     - **설계 항목 교차 분석(2026-12-16, 감독 세션 + Codex): `docs/superpowers/specs/2026-12-16-sch-agent-design-items.md`** — 정할 항목 17개(지금/완주 뒤/나중), 설계 사유 보고서(블록별·부품별, 나중 개발, 사유 데이터는 `blocks.yaml`에 지금부터)를 설계 항목에 추가. 가장 큰 어긋남: `shared/bus/pipeline.yaml`이 회로 → 부품 확정 순서라 목표와 반대. **사용자 결정 4개 완료(같은 문서 3절)**: 상위 시트는 전원 흐름·데이터 라인 흐름·외부 커넥터까지 / EMI는 회로도 배치 + PCB로 '붙여 놓을 부품 쌍' 전달, 점검 목록을 도구 검사와 검증 에이전트 판단 둘 다로 / 계획 요청 하나 + 시트별 요청, 실행 중 비용 상한 없음(실행 전 예상·승인) / 부품 → 회로 자료는 기존 형식, 토큰 소비 최소. **다음: 이 결정을 반영한 구현 계획(파이프라인 순서, SCH-S10 개정과 상위 시트, EMI 점검 도구, 심볼 핀 기계 대조, 글자 겹침 검사, `blocks.yaml`의 부품별 사유·붙여 놓을 쌍, `sch-verify` 개정, 부품 에이전트의 자료 만들기는 `parts-core`) → 사용자 검토 → 전체 회로도.**
     - **구현 완료(2026-12-16, 계획 `.superpowers/sdd/2026-12-16-sch-agent-goals/`, 작업 1~4)**
       - 도구 4개: `scripts/sch_text_overlap.py`(글자끼리·글자와 도형·배선 겹침), `scripts/sch_plan.py`(`check [--root-sch]`·`inputs`), `scripts/sch_check.py --plan --blocks`(EMI-ESD·DEC·FILT·SER, REPORT, 사유 `deviations`), `scripts/sch_pin_check.py`(심볼 핀 ↔ 근거 묶음 `pinmap`). 형식은 `shared/contracts/sch.md` 2·2-1절, 규칙 SCH-S01·S10 개정.
       - 게시판: 주제 `sch.sheet`(needs `sch_plan`, 하위 시트 한 장), 파이프라인 단계 `parts_ref`(부품 → 회로용 자료, `schematic`이 기다림, 지금은 `bus.py provide`로 넣음), `sch`·`sch-verify` 허용 도구에 새 도구 3개. `sch → sch.sheet` 하위 요청은 같은 담당이라 `pairs` 밖이고 왕복 상한도 없다(시트 4장 시험 통과, `pairs`는 바꾸지 않음). 같은 주제·같은 입력 해시의 열린 요청은 게시판이 하나로 합치므로, 부모가 시트마다 작은 파일 `<T>/sheet_<id>.yaml`(`id`, `file`)을 써서 입력 `{kind: sheet}`로 넣는다(시트 `.kicad_sch`는 해시가 바뀌므로 넣지 않음).
       - 정의 `.claude/agents/sch.md`: `sch.netlist` = 계획(`<K>/agent/sch_plan.yaml`) + 상위 시트 + 시트별 `sch.sheet` 요청 + 통합 점검·검증 요청. 승인 부품은 `specs/<mpn>.yaml`과 `shared/ds/<mpn>/ref.yaml`만, PDF는 읽지 않는다. 사양 요약이 없으면 `blocked`(`missing` kind `parts_ref`), 근거 묶음만 없으면 사양 요약으로 그리고 `summary`에 표시. 글자 겹침 기준은 `sch_text_overlap.py` 0(가독성 검사처럼 3회까지 고치고 남으면 보고). 새 심볼 핀 확인은 `pinmap`이 있으면 `sch_pin_check.py`, 없을 때만 비교 그림을 Read. `sch.sheet`는 계획 파일을 고치지 않는다. 장부 위치 `<K>/agent/`(백업 대상 아님). `sch_plan.py`는 `sheets[].parts`가 품번 글자 목록인지도 검사.
       - 알려진 한계: 글자 겹침 검사는 맞닿은 것도 잡는다(정리 뒤 Power 시트에서도 15개). 글자 바로 아래 붙은 배선은 못 잡는다. 기존 Power 시트 초안을 새 검사로 돌리면 EMI-ESD 7건·EMI-FILT 4건(구현자 보고, 계획 파일은 임시로 만든 것).
       - **사용자 확인 필요**: ① 상위 시트의 외부 커넥터를 실제 심볼이 아니라 도형과 이름표로 표시(ESD가 커넥터 옆 하위 시트에 그려져야 해서) ② 장부 위치를 `<K>/agent/`로 옮긴 것 ③ TLV75533 `pinmap`의 5번 핀 이름.
       - 남은 확인: `sch_text_overlap.py --page`에 넣는 쪽 번호(최상위 파일의 `(page "N")`)가 PDF 쪽 순서와 같은지는 첫 실행에서 확인.
       - 남은 확인: 근거 묶음이 없는 부품은 사양 요약만으로 그리고 `summary`에 표시(부품 에이전트의 `parts_ref`가 생기면 그때 막는 쪽으로).
       - 2026-12-16 첫 무인 실행(`R-20261216-0001`, 약 2.7달러): ① 워크트리에서 주 체크아웃의 프로젝트로 돌리면 에이전트가 프로젝트 폴더를 못 읽어 '결과 JSON 없음' → 실행기가 저장소 밖 프로젝트를 `--add-dir`로 더하게 고침(`8ad1a7c`). `--once`는 1시간에 강제 종료되니 긴 실행은 `--once` 없이 띄우고 끝나면 멈춘다. ② 계획(`04-Project/interview-test/agent/sch_plan.yaml`: 시트 power·mcu·audio·ui, 외부 커넥터 J1·J2·J4·J5)까지 만들고 `blocked`: 승인 부품 5개의 사양 요약이 없음 — ESP32-S3-MINI-1U-N4R2(specs에는 이전 후보 WROOM-1U만), ES8311, TPD4E05U06DQAR, 530470210, SK6812MINIRGBW-WS-P6-A. 네 시트 모두 하나 이상 걸린다. ③ `sch_plan.py inputs`가 사양 요약 파일 이름 규칙(`ds_figure.write_specs`: 글자·숫자·`._-` 밖은 `-`)을 몰라 3개를 '없음'으로 냄 → 고침. **이어가려면**: 부품 에이전트로 위 5개의 사양 요약을 만든 뒤 `bus.py retry --project-dir <주 체크아웃>/projects/interview-test R-20261216-0001` → `bus.py run … --agents sch,sch-verify`.
      - **다음**: ① interview-test 전체 회로도 무인 실행(실행 전 예상 비용 승인, 이 브랜치 워크트리에서 `--project-dir`) ② `sch-verify` 개정(근거 묶음 형식 + EMI 판단 — 이 계획에서 안 함) ③ 부품 에이전트의 `parts_ref` 만들기(`parts-core`) ④ 설계 사유 보고서 만들기(나중).
   - 2026-12-15: 브랜치를 `mech-core`에 병합(빨리 감기). 제조사 SPICE 모델 파일과 심볼 비교 그림은 재배포 조건이 불확실해 git에서 제외(`.gitignore`, 파일은 로컬에만, 출처는 `source.yaml`)
   - 2026-12-15 짧은 확인 실행(연습 프로젝트 `projects/sch-smoke`, R-20261215-0001, 약 1분 40초): 무인 실행에서 `kicad` MCP 도구·`kicad-cli`·심볼 라이브러리 등록·`ldo_rail` 찍기·`sch_check.py` 모두 동작. 드러난 것 → 고침(3c290ce): Bash 명령을 `;`로 이으면 거부됨(정의에 '하나씩' 추가), `ldo_rail` 입력 넷 고정(변수 `IN` 추가), 프로젝트 뼈대 위치가 정의 안에서 어긋남(초안은 `_temp/<req_id>/kicad/`, 최종 확인 뒤 `04-Project/`). 게시판 기록에 비용이 남지 않음(미해결)
   - 실행 방법: `python scripts/bus.py post --project <p> --topic sch.netlist --from main --input spec=00-Spec/spec.yaml --input interface=01-Case/03-PCB/interface.yaml --goal "…"` → `python scripts/bus.py run --project <p> --agents sch-pcb --once`. 입력 두 개를 안 붙이면 `blocked`. 같은 프로젝트에 다른 `bus.py run`이 돌고 있으면 잠금(`98-Bus/bus.lock`) 때문에 시작되지 않는다
   - 2026-12-15 실사용 시험 1 완료(interview-test Power 시트, R-20261215-0003, 27분): 블록 7개·부품 55개, `sch_check` 통과, 새 심볼 2개(BQ25185DLH, TPS26621DRC, 비교 그림을 데이터시트와 대조함). 초안은 `projects/interview-test/02-PCB/_temp/R-20261215-0003/`에 있고 사용자 검토 전. 기록 `docs/evaluations/2026-12-15_sch-pcb-run.md`
   - 사용자 확인 대기(설계 가정): 충전 전류 250mA, 배터리 커넥터 극성, 오디오용 LDO U8 추가, 배터리 전압 측정·USB 감지·포고 입력 미포함
   - 다음(고칠 것, 기록 문서의 1~7): sch-pcb에 웹 조회가 없어 SPICE 모델·범용 소자 품번·MOSFET을 못 구함(도구 추가 또는 parts 요청으로), 새 블록 5개 라이브러리 미등록, `ldo_rail`에 PWR_FLAG, MCP 글자 자동 배치가 블록 글자를 흩뜨림, 가독성 검사가 못 잡는 글자 겹침, specs 요약 2건(TPD4E05U06DQAR, 530470210)
   - 사용자 지시 반영(2026-12-15): 모든 에이전트 실행 모델 `opus`(`agents.yaml`, 최상위 모델은 설계 단계에서만), sch-pcb 웹 조회는 `agent-browser`(허용 목록 추가, 무인 실행에서 아직 시험 안 함), 규칙 SCH-S17(새 블록 공용 라이브러리 등록 필수)·S18(글자 겹침 0)·S19(충전 전류 = 용량의 0.7C, 저항은 E24 근사)
   - 2026-12-15 Power 시트 수정 완료(R-20261215-0004, opus, 24분): 충전 전류 R11 910R(330mA), 새 블록 5개 공용 등록(`shared/kicad/blocks/` 6개), 글자 겹침 정리(그림 확인), TLV75533 SPICE 모델 등록·`ldo_rail` ngspice 통과, 범용 소자 13종 LCSC 품번. 초안 위치는 그대로 `02-PCB/_temp/R-20261215-0003/kicad/interview-test/`, 중간 산출물 `_temp/R-20261215-0004/`. 기록은 같은 평가 문서 3차
   - 다음: 사용자 검토(Power 시트 그림, 충전 전류 910R/1.0K 선택, 오디오 LDO U8, 배터리 극성). 고칠 것: `spice_run.py run` 상대 경로 `-o` 오류, 시트 일부를 블록 원본으로 잘라 내는 기능, TI 내려받기가 디버그 Chrome(9222)에 의존, 글자 겹침 검사 도구 없음, TPS26621·BQ25185는 쓸 수 있는 SPICE 모델 없음
   - **브랜치: sch-pcb 작업은 `sch-pcb-core`** (CLAUDE.md 규칙, 원격에 있음). 2026-12-15 `mech-core`에서 sch-pcb 커밋을 뺌: `mech-core` = master + 기구 HANDOFF 커밋 1개(f4ac839, 강제 push). 주 체크아웃(`mech-core`)에 남아 있던 sch-pcb 파일은 `_trash/261215_sch-pcb_from_mech-core/`로 옮김. `mech-core` → master는 PR #4로 병합 완료(GitHub CLI `C:\Program Files\GitHub CLI\gh.exe` 설치·로그인됨, 새 셸에서는 `gh`로 실행). sch-pcb 무인 실행은 이제 주 체크아웃에 코드가 없으므로 이 브랜치의 워크트리에서 `bus.py --project-dir <주 체크아웃>/projects/<p>`로 돌린다(아직 시험 안 함). `sch-pcb-core`에 master를 병합해 HANDOFF 충돌을 풀어 둠(sch-pcb-core → master PR은 사용자 확인 뒤)
   - Node ver2.0 핀 배정 분석(읽기 전용, 임시 스크립트): MCU 신호 넷 30개 중 23개가 '핀이 놓인 변 = 상대 부품 방향'. 어긋난 것은 주로 전원 제어 넷. 4분할 설계의 핀 배정 제안·검사 도구의 바탕
   - 작업 폴더 요구(사용자 2026-12-15, 4분할 설계에 반영): 회로도 에이전트와 PCB 에이전트는 같은 작업 폴더(KiCad 프로젝트 하나)를 공유한다. 요청마다 따로 만드는 `_temp/<req_id>/kicad/`는 공유가 깨지므로 KiCad 프로젝트 위치를 한 곳으로 고정해야 한다. 중간 산출물(그림·검사 결과·시뮬레이션)만 요청별 임시 폴더. 중간 압축 백업 시점은 두 에이전트가 합의한 시점(한쪽이 끝내고 다른 쪽이 받아들였을 때)
   - **4분할 설계 문서(2026-12-15, 사용자 인터뷰 완료, 검토 대기): `docs/superpowers/specs/2026-12-15-sch-pcb-4split-design.md`** — 에이전트 `sch`/`sch-verify`/`pcb`/`pcb-verify`, 핀은 회로도에서 임시 배정+후보 목록 → 배치 뒤 일괄 재배정, KiCad 프로젝트는 처음부터 `04-Project`, 검증은 판정만, 승인은 마지막 한 번, 자동 배선은 나중. 가장 중요한 것은 데이터시트 근거 검증. 비용이 과하면 실제로 돌려 본 뒤 줄인다. **4분할 1번 구현 완료(2026-12-15, 서브에이전트 방식, 작업 1~6, 커밋 `cda1ecb`~`40f123b`, push 안 함)**: `sch-pcb`→`sch` 이름 변경, `spice_run` 상대 경로 수정, 판정 파일 검사 `scripts/sch_verdict.py`(근거 PDF·쪽 번호·해시·블록별 항목·보낸 해시 대조, 시험 28개), 게시판에 `sch-verify`·`sch.verify` 등록, `sch`의 done+netlist에 통과 판정 산출물 강제(`bus_flow._check_result`), 정의 `.claude/agents/sch.md`·`sch-verify.md`. 시험: `test_sch_verdict` 28, `test_bus` 246, 도구 56 모두 통과(직접 실행). 실행 예: `--agents sch,sch-verify,parts`.
   - **정정: 게시판 비용 기록은 정상이다.** `events.jsonl`의 종료 전이(`running -> done`) 줄에 `cost_usd`가 있다(0001 $3.20, 0003 $18.21, 0004 $16.66). 아래 문단들의 "비용이 남지 않음"은 틀린 기록이다.
   - **작업 7(실사용 시험)은 보류.** 사용자 방향 변경(2026-12-15): 검증은 데이터시트에서 데이터를 모두 추출해 ngspice 모델을 만들고, PCB 특성을 뺀 회로가 전기적으로 문제없음을 증명해야 한다. 인터뷰 결과: 데이터시트 모델 기준+공식 모델 교차 확인, 모델은 부품 에이전트가 추출·제작·검수·등록, 전기적으로 동작하는 부품 전부(MCU·모듈은 핀 모델), 증명 못 한 항목은 대체 근거로 통과+따로 보고. **설계 문서(검토 대기): `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md`**. 사용자 승인(2026-12-15), `f767f7f`까지 push함. **7장 1번 구현 계획: `docs/superpowers/plans/2026-12-15-ds-model-contract.md`**(작업 4개: `ds/` 폴더·`find --kind`, `scripts/spice_model.py` lint, check·status·crosscheck, TLV75533PDQNR로 끝까지). 계획 작업 1~4 실행 완료(아래 작업 4 기록). 다음: 평가 문서 7장 제안을 사용자가 검토.
   - **작업 4 완료(2026-12-15): TLV75533PDQNR 데이터시트 모델 시험.**
     - 한 일: `shared/spice/TLV75533PDQNR/ds/`에 추출(표 123줄, 곡선 7개), 모델(파라미터 16개, limits 12개), 검수 항목 30개(behavior 4·input 26)와 회로 틀 23개를 만들었다. 평가 `docs/evaluations/2026-12-15_ds-model-trial.md`.
     - 검토 1회 반영: 그래프 점을 PDF 벡터 경로로 다시 읽음(폴드백 1.0V 507→466mA, 첫 판은 다른 온도 곡선), icl_max_rdo_max를 input으로, UVLO min·max·히스테리시스와 IQ min 추가, 켜짐을 그림 5-9·5-11의 지연 0.206ms+상승 0.313ms로 바꿈. 최악 코너 behavior는 계산된 기대값을 담을 형식이 없어 만들지 못함(평가 4장 c).
     - 결과: lint 정상, check **fail**(behavior 1/4, input 24/26, error 0), status **fail**.
       - 모델 한계 3개: 저전류 드롭아웃, 폴드백 모양(+35.5%), 켜짐 tSTR(정의 없음, −6.2%).
       - 데이터시트 안의 불일치: ISC 표 355 대 그림 303mA, ICL 720 대 667mA(허용 안이라 통과). 방전 저항 120 대 약 99Ω은 그림에 VIN이 없어 모순이라 단정할 수 없음.
       - 공식 모델은 대기 전류(1.7µA)·켜짐(약 43µs)·EN 문턱(0.90V)이 데이터시트와 다르다. 최종 교차 확인에서 공식 모델 isc_typ는 `f9c5c94` 덕에 DC 수렴 실패 error로 나옴.
       - 도구 결함·빈칸(평가 4장): le/ge 한쪽 비교가 고장 모델을 통과, 계산된 기대값 형식 없음. 고치지 않았다.
     - 최종 검토 반영: 그래프 읽기 도구 `scripts/ds_curve.py`(+시험)를 넣고 `extract.yaml` 곡선마다 재현 인자(`read:`)를 적음. `spice_model.py`의 DC 수렴 실패 판정을 줄 머리 문구로 좁힘(제목 줄 오탐 수정). 평가에 시간·쓴 비율·필수 항목 규칙 제안을 더함.
     - 판단: 표만으로는 behavior 항목이 거의 나오지 않는다(그래프에서만). 정상 상태의 레일·문턱·전류 예산 판정에는 쓸 수 있고, 과도·열·보호는 대체 근거가 필요하다.
     - **사용자 결정(2026-12-15, 설계 문서 10장에 기록)**: ① 검수 형식 확장(실패를 성격별로 구분, 증명 분류별 status, 필수 항목 규칙, 계산된 기대값, 한계 비교는 양쪽 범위) ② 켜짐 같은 과도 값은 파형 그림이 기준, 정의 없는 표 값은 '정의 없는 규격'으로 기록 ③ 공식 모델 교차 확인은 데이터시트가 기준, 차이는 기록만 ④ 데이터시트 표를 스크립트로 뽑는 도구를 먼저 만든다(여러 에이전트가 PDF를 직접 읽어 토큰을 씀).
     - **다음(순서)**: ① 표 추출 도구 — 계획 `docs/superpowers/plans/2026-12-15-ds-tables.md`(`ds_figure.py`에 `tables`·`extract`, 실제 데이터시트 7개로 품질 확인, `sch`·`sch-verify` 정의 반영) ② 검수 형식 확장(TLV75533 모델을 새 형식으로 다시 판정) ③ 부품 에이전트 확장(`parts-core`, Codex 독립 추출) ④ 넷리스트 → 시뮬레이션 회로 도구 ⑤ 회로 검증 에이전트 개정과 실사용 시험.
     - **표 추출 도구 작업 2 완료(2026-12-15)**: 실제 데이터시트 7개(TI 4·Maxim·Infineon·Espressif)로 `extract`를 돌리고 정확도를 그림과 대조했다. 평가 `docs/evaluations/2026-12-15_ds-tables-trial.md`. `CLAUDE.md`에 "데이터시트 읽기 (모든 에이전트)" 규칙(① `<이름>.tables.yaml` → ② `extract` → ③ `find`·`tables`·`text` → ④ 그림만 `page`·`crop`, PDF Read는 마지막), `.claude/settings.json`(`Bash(python scripts/ds_figure.py:*)` 허용), `shared/bus/agents.yaml`의 `bom`·`fw`에 `Bash`와 `allowed_tools`(+`test_bus.py`의 `bom` 허용 도구 단정을 새 값으로 고침, 246개 시험 OK), `sch.md`·`sch-verify.md`의 읽기 부분을 CLAUDE.md 가리키기로 줄였다.
     - **방향 재검토 중 (2026-12-15, 사용자 결정 대기)**: 사용자 질문 — ngspice 모델 검증이 맞는가, 잘못된 모델로 통과하면 더 위험하다, 전형 회로·참고 설계·응용 노트 지침 대조가 낫지 않은가. 감독 세션 권고: 데이터시트·참고 자료 대조(정격, 전형 회로 대조, 설계 지침, 계산 검사, 참고 설계)를 주 검증으로 하고 시뮬레이션은 여러 부품이 얽힌 질문에만 보조로. 근거: TLV75533 검수 33항목 중 27개가 표 값 되읽기, 최종 검토(`70c5e76..c5ce6e6`)가 틀린 측정이 통과하는 길 5개를 재현(Fix first, 미수정). `c5ce6e6`까지 로컬, 검수 형식 수정 회차는 보내지 않음. `model.lib` [보조7] 수정은 사용자 승인 기록이 없다. **다음: 사용자 답에 따라 설계 문서 개정(주 검증 변경) 또는 검수 형식 수정 회차.**
     - **방향 확정 (2026-12-15, 사용자 결정)**: 데이터시트·참고 자료 대조가 주 검증, 시뮬레이션은 보조. 설계 문서 11장에 기록(근거 R1 정격·R2 전형 회로 대조·R3 설계 지침·R4 계산 검사·R5 참고 설계, S 보조 시뮬레이션). 데이터시트 모델을 부품마다 만드는 단계는 없앰. `spice_model.py`의 status는 통과 근거로 쓰지 않고, 미수정 결함 5개는 `shared/spice/README.md`에 적음. **다음: 11.6의 1번 — 근거 묶음 형식·검사 도구·계산 검사 도구의 구현 계획(사용자의 11장 검토 뒤). 그 뒤 2번 부품 에이전트 확장은 `parts-core` 브랜치.**
     - 11.6의 1번 구현 계획 작성: `docs/superpowers/plans/2026-12-15-ds-ref-evidence.md`(작업 2개: `scripts/ds_ref.py` — 근거 묶음 `shared/ds/<품번>/ref.yaml` 검사·인용 문구를 PDF 쪽과 대조·회로 쪽 `calc.yaml`의 식 재계산 / TLV75533PDQNR 근거 묶음과 interview-test Power 시트 판정 시험). **다음: 사용자 계획 검토 → 실행.**
     - **근거 대조 작업 2 완료(2026-12-15): TLV75533PDQNR 근거 묶음과 interview-test Power 시트 판정.** `shared/ds/TLV75533PDQNR/`(`extract.yaml` 복사, `ref.yaml` 문서 2·전형 회로 1·지침 26), 판정 `docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml`(U5·U8 74항목), 평가 `docs/evaluations/2026-12-15_ds-ref-trial.md`. `lint --pdf` 문제 없음(미확인 quote 0), `calc` 통과 41·위반 9·근거 없음 24·전형값 사용 3(종료 0, 독립 검토 반영 뒤), 시험 119개 OK.
       - **회로 문제(사용자 확인 필요, 회로도는 안 고침) — 실질 3개(위반 9개는 R2·R3 이중 집계 포함)**: ① 배터리 3.0V에서 VDD_ESP32 약 2.78V < ESP32 3.0V(드롭아웃 때 레일, 3.0V를 지키는 배터리 하한 약 3.22V. 드롭아웃 자체는 허용 모드) ② 비드(반응성 입력) 뒤 CIN이 1µF 하나 — 비드 뒤에 캐패시터 추가 또는 비드 제거 ③ `runtime.md` 대기 예산이 IGND 전형 25µA, 최악은 드롭아웃 IQ 150~285µA(그림 5-19 눈 근사)·정상 40µA, U8 빠짐. EN을 비드 앞에 묶은 것은 검토에서 통과로 내림. 근거 없음: 드롭아웃 중 USB 연결 오버슈트(ESP32 3.6V), U8 EN 구동원 없음·VDD_AUDIO 부하 미확정(후보 코덱·마이크), 캐패시터·비드 품번 없음, 주변 온도 미정(열), 역전류·시작 과도, PCB 배치.
       - 도구 한계(고치지 않음): R4 항목에 `no_basis`를 못 적음, 회로 쪽 `{value}`의 전형값은 `전형값 사용`에 안 셈, quote 대조가 µ/μ·그림 글리프(`1 …F`)·줄 끝 하이픈에서 거짓 불일치(quote를 `text` 출력에서 복사해 피함).
       - **다음**: 사용자가 회로 문제 ①~③(배터리 낮을 때 VDD_ESP32 약 2.78V / 비드 뒤 CIN 1µF 하나 / 대기 전류 예산 문서)과 도구 한계 처리를 정함 → 11.6의 2번 부품 에이전트 확장(`parts-core`, `ref.yaml`도 만들게, BQ25185·ESP32 근거 묶음 우선).
       - (2026-12-16) 사용자 "진행해" → 설계 11.8(형식 개정)과 계획 `docs/superpowers/plans/2026-12-16-ds-ref-format-v2.md` 작성, 실행 시작. 아래 목록이 그 계획의 범위다.
       - **형식 개정 완료(2026-12-16, 작업 1 도구 `d423a22`~`c3a81ab`, 작업 2 판정 옮기기)** — 아래 "고칠 것" 6줄은 모두 한 일이 됐다(기준 `shared/ds/README.md`). 작업 2: `ref.yaml` 전형 회로 조건을 숫자 매핑(VIN 4.3V, IOUT ≤ 250mA, TA ≤ 70°C, 원문은 `conditions_note`), `calc.yaml` 74항목을 새 형식으로(R4 손 값 `kind`, 지침 값 `{mpn,guideline,field}`, R1 숫자 6항목, R2 `at`·`backed_by`, `u5_r3_dropout_bat` `info`, `u8_r2_en` `same: false`). `lint --strict`(ds·evm PDF) 문제 없음·미확인 quote 0, `calc` **통과 29 (약한 근거 12: 전형·곡선 9, 대조 안 됨 7), 위반 9, 근거 없음 35, 사실 기록 1, 검사 실패 0**(종료 0). 판정이 바뀐 것: R2 11항목 pass → no_basis(회로 조건 VIN 3.0~4.59V·부하·주변 온도 미정이 모두 전형 조건 밖인데 그 핀의 그 조건을 다루는 R3·R4 통과가 없음, R2 통과는 `u5_r2_en` 하나만 받침 4개로 남음), `u5_r3_dropout_bat` → info. 도구가 다시 낸 판정이 적힌 것과 다른 항목은 없음. 평가 `docs/evaluations/2026-12-15_ds-ref-trial.md` 9장. **사용자 확인 필요**: 받침 기준(조건마다 다뤄야 한다고 엄격히 봄 — 느슨하게 보면 CIN·COUT·OUT 5항목은 통과로 남음), 주변 온도 미정이라 `at.TA`를 TJ 권장 범위 −40~125°C로 적은 것. **다음**: 11.6의 2번 — 부품 에이전트 확장(`parts-core` 브랜치, `ref.yaml`도 만들게, BQ25185·ESP32 근거 묶음 우선, Codex 독립 대조).
       - **형식 개정 전체 검토 뒤 수정(2026-12-16)** — 위 줄의 "고칠 것 6줄은 모두 한 일"은 형식 쪽만 맞았고, 전체 검토가 도구가 대조하지 못한 근거로 통과가 나는 길을 더 찾았다. 이번에 형식으로 닫은 것: 식의 손 상수(`unchecked`), 결과에 영향이 없는 이름(문제), `scale`은 10의 거듭제곱, 숫자 R1은 정격·권장 표 줄과 `observed_unit` 일치·한쪽만이면 `unchecked`, 요약에 `도구 재판정` 수, 받침의 표시 전파, 전형 회로마다 `conditions`/`conditions_none`, 조건과 무관한 핀 `conditions_apply: false`, 묶음 `mpn` = 폴더 이름. 독립 대조에 남는 것(`kind` 선택의 정직성, `conditions_apply` 표시, R2·R3 판정 자체 등)은 `shared/ds/README.md` "도구가 확인하지 못하는 것". 판정 파일은 숫자 R1에 단위, `u5/u8_r2_gnd`를 `at` 없이 pass로 되돌림, `u5_r4_ignd_budget`의 영향 없는 이름 제거 → `calc` **통과 31 (도구 재판정 21, 약한 근거 12: 전형·곡선 9, 대조 안 됨 7), 위반 9, 근거 없음 33, 사실 기록 1, 검사 실패 0**(종료 0), `lint --strict` 문제 없음. 새로 표시가 붙은 항목 없음. 평가 9장 끝 소절. 받침 기준은 **엄격 유지(검토자 둘 의견 일치), 사용자에게 보고함**.
       - **재검토 Ready(2026-12-16, `ce8be1e`)** — 남은 것은 Minor뿐. **부품 에이전트 확장(11.6의 2번) 시작 전에 넣을 것**: R4의 `expr`·`limit` 각각에 결과에 영향 있는 이름이 하나도 없으면 `unchecked`(이름마다 문제를 내는 지금 규칙을 대신함 — `limit: "10 - 1 - 1 - 1"` 같은 손 한계를 잡고, 정직한 `min()`·`max()` 식을 다시 허용. `u5_r4_ignd_budget` 한계는 그때 `max(IGND_MAX, IQ_DROPOUT)`으로 되돌린다). 그 밖의 Minor: README "확인하지 못하는 것"에 두 줄(단위만 맞추고 값은 다른 단위, 같은 표의 다른 핀 줄), 거듭제곱 지수 2·0.5에 붙는 과한 `unchecked`, `도구 재판정` 수가 약한 근거 수와 겹친다는 설명. 근거 묶음의 Codex 독립 대조는 아직 안 함.
       - **사용자 결정 대기**: (1) 회로 문제 ①~③(배터리 낮을 때 VDD_ESP32 약 2.78V / 비드 뒤 CIN 1µF 하나 / 대기 전류 예산 문서) (2) 주변 온도 범위(spec의 `temp_range`가 빈 값 — 지금 `at.TA`는 TJ 권장 범위 −40~125°C) (3) `sch-pcb-core`의 master 병합과 push는 사용자 확인 뒤.
       - **다음**: 11.6의 2번 — 부품 에이전트 확장(`parts-core` 브랜치).
       - (한 일) 부품 에이전트 확장 전에 형식에서 고칠 것(전체 검토 결과) — 2026-12-16 형식 개정으로 모두 반영:
         - R4 이름의 출처 종류 구분: 지침 값은 `{mpn, guideline, field}`, 다른 부품의 표 값은 그 부품의 `{mpn,row,col}`, `{value, source}`는 회로 값에만 쓰고 종류 표시(회로/전형/곡선/min/max) 필수. R4 항목에 묶음 참조(추출 줄·지침)가 하나도 없으면 문제로 처리. 지금은 데이터시트 한계를 `{value, source}`로 적으면 추출 줄 대조를 우회한다(재현: CEFF_MIN 0.047로 적어도 통과).
         - R1을 숫자로: 관측 최소·최대를 숫자로 받아 정격 줄과 자동 비교. 지금은 가리킨 줄이 있는지만 본다.
         - 사실 기록용 판정 값을 따로 두거나 통과 수에서 뺀다.
         - 요약 분리: 전형값·곡선값으로 낸 통과를 따로 세고, 다시 계산하지 못한 항목은 판정을 비운다.
         - R2 전형 조건 대조: 전형 회로의 조건을 숫자 범위로, 벗어나면 R3/R4 항목 연결 필수.
         - lint 강도: 절차에서 `lint --pdf`로 미확인 quote 0개를 요구, `calc` 전에 `lint`. 값 5가 quote "-5"에 통과, µ/μ·하이픈·U+2212 거짓 불일치도 여기서.
     - 표 추출 도구 검토 반영(`211f669`): 낱말을 자르지 않고 열에 배정, 열 배치를 믿을 수 없는 표에 `unreliable` 경고, 표는 쪽마다 한 번(`pages`/`sections`), 목차류 제외. 추출 결과는 같은 쪽 `text`보다 1.3~1.5배 크다 — 절감은 절 쪽만 읽는 것과 쪽 그림 읽기를 줄이는 데서 나온다. 남은 것: 수정분의 독립 재검토, 실제 토큰 수 측정.
     - **측정 결과**: 대조한 값은 TLV75533·TPS26621·IM73A135·ESP32에서 전부 맞았고 틀린 값은 BQ25185 6쪽 한 곳(`125 °C`→`12 | 5 °C`). 열 구분이 안 되는 표는 Maxim MAX98357(머리가 `MIN TYP MAX` 한 칸)과 TPD4E05U06의 ESD·RDYN(줄이 한 칸에 합쳐짐). `merged` 표시는 7개 어디에도 안 붙었다. 글자 수는 전체 `text`의 0.15~0.33배지만 절 쪽만 읽는 것보다는 커서 이득은 "열이 맞춰진 표와 재사용"이다(토큰 수는 안 쟀다).
     - **다음**: ① 검수 형식 확장(TLV75533 모델을 새 형식으로 다시 판정, 위 ② 항목) ② `ds_figure.py` 결함 정리는 평가 6장 목록(MAX98357 한 칸 합침 감지, BQ25185 값 쪼개짐, 목차·이어짐·복사 문제)에서 사용자가 고른 것만.
     - **검수 형식 확장 작업 2 완료(2026-12-15): TLV75533PDQNR 모델을 최종 검수 형식으로 다시 판정, 접지 전류 누설 수정.** 계획 `.superpowers/sdd/2026-12-15-ds-check-format/`(도구 `70c5e76`·검토 반영 `3f20987`). 1차 판정(`791cfeb`)은 pass 분류가 없었고 iq_max(40.058µA > 40.04µA)가 수렴 보조값 누설을 드러냈다. 그 뒤 형식이 바뀌어(곡선 값은 도구가 points에서 읽음, 불일치 성격 근거를 도구가 확인, `--accept-limits`) 다시 옮겼다.
       - 한 일: `checks.yaml` 곡선 기대값 → `{curve, x|y}`(값은 모두 옛 값과 같은 점), isc_graph `ds_conflict`(표 isc ↔ 곡선 y 0.05), tstr_typ `undefined_spec`(+`extract.yaml` tstr 줄 `undefined` 사유, 유일한 extract 변경), 문턱 behavior 항목 `uvlo_fall`(표 uvlo·uvlo_hyst로 하강 문턱 1.26V, eq 0.5%). `model.lib`: BPD 개폐 계수를 `max(0,1-2*enx)`로 바꿔 켜짐에서 방전 경로 누설 약 55nA를 없앰([보조7]), limits `renx_leak` → `aux_leak`(RLEAK 3.3nA 남음). 선언은 첫 실행 전에 작업 보고 Round 2에 적었다.
       - 결과(실행해 확인): lint 정상, check **pass**(종료 0), 제외 1개. threshold **pass**(behavior 1/1, input 8/8), rail limited(2/3, 5/5, `dropout_single_r`), protection limited(0/1, 5/6, ds_conflict 1, `foldback_shape`), startup limited(0/1, 2/3, undefined_spec 1, `discharge_curve_vin_unknown`), budget input_only(input 5/5, iq_max 40.003µA). status pass, `--class rail,threshold,budget` fail, `--accept-limits` 세 id → pass, `--class rail --accept-limits dropout_single_r` → pass. 33개 결과가 모두 실행 전 예상과 같았다. 시험 91개 OK.
       - 교차 확인: 공식 모델 쪽 불일치 11개(acc_min은 코너라 n/a). 평가 `docs/evaluations/2026-12-15_ds-model-trial.md` 10장(한계마다 영향 범위).
       - **사용자 결정 필요**: `input_only` 분류(이 부품 budget)를 증명으로 셀 것인가.
       - **다음**: ③ 부품 에이전트 확장(`parts-core` 브랜치, Codex 독립 추출).
     - **다른 브랜치 할 일**: `parts-core` — `.claude/agents/parts.md`의 데이터시트 읽기 순서(PDF를 Read로 읽는 문구)를 CLAUDE.md "데이터시트 읽기" ①~④를 가리키는 한두 줄로 바꾼다(`parts`는 이미 `ds_figure.py` 허용). `mech-core` — `.claude/agents/mech.md`도 같은 방식으로 바꾼다. 두 정의 파일은 이 브랜치에서 고치지 않았다.
     - 진행 장부: `.superpowers/sdd/2026-12-15-ds-model-contract/progress.md`(git 제외). 열린 위험: 지금 도구는 `checks.yaml`에서 어긋난 항목을 지우면 흔적 없이 `pass`가 된다(②에서 막음).
   - 실사용을 돌릴 때 주의(최종 검토): 에이전트 cwd가 워크트리라 주 체크아웃의 `projects/`를 못 읽고 쓸 수 있고 `ds_figure.py`는 `<저장소>/projects/` 아래로만 쓴다 → 프로젝트를 워크트리 `projects/`로 복사해 돌리고 결과를 되돌려 복사. 진행 장부와 미룬 지적·결정 목록: `.superpowers/sdd/2026-12-15-sch-verify-split/progress.md`(git 제외).
   - (이전 기록) 사용자가 설계 승인(비용이 과하면 실제로 돌려 본 뒤 줄임, 데이터시트 근거는 유지). 1번 구현 계획 작성 완료: `docs/superpowers/plans/2026-12-15-sch-verify-split.md`(작업 7개: 이름 변경 `sch-pcb`→`sch`, `spice_run` 상대 경로, 판정 파일 검사 `sch_verdict.py`, 게시판 등록, 에이전트 정의 둘, 비용 기록 누락 원인, 실사용 시험). 다음: 사용자 계획 검토·실행 방식 선택 → 구현(Task 7 실사용 시험은 비용 승인 뒤)
   - **구조 결정(사용자 2026-12-15): 회로·PCB를 4개 에이전트로 나눈다** — 회로도 / 회로 검증 / PCB 아트워크 / PCB ERC·DFM 검증. 교차 수정이 있다: PCB에서 배선을 최적화하다가 MCU 핀 배정을 바꾸면 회로도를 다시 고친다. 사용자 스타일은 배선 우선(관련 부품이 놓인 방향의 MCU 핀에 넷을 배정), Node ver2.0을 참고. 풀어야 할 것: 회로도 에이전트와 PCB 에이전트가 같은 KiCad 프로젝트를 동시에 건드리지 않게 하는 방법(제안은 이 날 세션 보고 참고: 게시판 `groups.kicad` 동시 실행 1개 유지 + 핀 교체는 PCB가 `sch.revise` 요청으로만). 설계 인터뷰부터 다시 시작(1차-B 계획의 뼈대)
   - 넘긴 것: `ldo_rail` 부품 값의 데이터시트 근거·비드 품번, MCP 도구 수 줄이기, `sch_check`가 YAML·옵션 오류로 끝나면 이전 결과 파일이 남음, 연습 폴더 `projects/sch-smoke`·`SPIKE-sch-ldo` 정리
   - 아직 안 한 것: 1차-B(보고서 `sch_report.py`, Codex 검토 `codex.sch_review`, `parts_needed` 일괄 승인), 1차-C(배치 `place_check.py`, `pcb.place`, PCB STEP → `mech.fit`)
2. **메인 감독 에이전트**: 하위 에이전트를 모두 만든 뒤 마지막에 만든다. 승인된 spec을 받아 계약 검사 → 최초 분할·감시·종합
   — 새 세션(Jacker_Desk PC)에서 진행: 브리프 `docs/briefs/2026-11-28_main-supervisor.md`
3. ~~`git init`~~ — 완료 (2026-11-29, 커밋 e6519d0). `projects/`·`_backup/`·`_trash/`는 git에서 제외(.gitignore)되어 기존 백업 폴더 규칙은 그대로 쓴다
4. 체크리스트에서 보류한 항목(IP 시험 조건, EVT/DVT/PVT, 안전 요구, 수명·신뢰성, 보안, 유해물질)은 사용하다 필요하면 추가 (사용자 결정 2026-11-28)

## 6. 참고: 사용자 환경
- Windows PC, KiCad 10.0, Fusion 360, ESP-IDF, VS Code, GitHub, Notion, Synology NAS(Git 활용 검토), DDNS 보유
- 부품 구매: 엘레파츠, LCSC / 제작: JLCPCB (SMT 포함)
- 로컬 MCP: kicad, kicad-mcp-pro, Autodesk Fusion

## 7. 평가 기록
- 2026-11-20 요구사항 에이전트 골든 레퍼런스 비교: `docs/evaluations/2026-11-20_requirements-agent.md`
