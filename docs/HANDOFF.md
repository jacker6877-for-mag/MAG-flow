# HANDOFF — claude.ai 대화에서 Claude Code로 이관

> 이전 기록 전체는 `docs/handoff-archive/HANDOFF-2026-12-26.md`에 있다. 아래 (L123) 표기는 그 파일의 줄 번호다. 갱신: 2026-12-26.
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
- 대시보드: 로컬 PC를 서버로 사용, 외부 접속은 DDNS + **포트 8443 하나 개방, HTTPS(자체 서명) + 로그인**(사용자 결정 2026-12-17, 이전의 'VPN 경유·포트 개방 금지'를 바꿈). 읽기 전용, 자유 입력 명령창 없음.
- 승인: Task 경계에서 `needs_approval`로 종료 → 사용자 선택 → `--resume`으로 재개.

## 3. 미정 항목
- 부품 자동 대체 허용 범위 (결정 전까지 모든 대체는 승인 필요)
- 형상관리: 에이전트 vs 하네스 (추천: 기본 하네스 자동 커밋, 판단 필요 시에만 에이전트)
- 충돌 우선순위 (제안: 안전 > DFM > 기구 기능 > 디자인 > 단가)
- PART-S01에 "재고 충분 + JLCPCB Basic 우선" 추가 여부

## 4. 현재 단계 (2026-12-26, master = origin/master)
| 에이전트 | 상태 · 병합 | 핵심 한계 |
|---|---|---|
| 요구사항 | 완료 11-28, `interview-test` spec v2(계약 v6) 승인 12-26 | 스킬 4단계(`functions[]` 초안 → 승인 표)는 실측함. 새 인터뷰 전체를 v6으로 돌려 본 적은 없음 |
| 버스 | 완료 11-30 | 같은 프로젝트에 `bus.py run` 하나만(잠금), `--once` 중 다른 주제 요청은 `unhandled` (L145, L326) |
| 부품 parts | 실측 5차 완료, master af8ccda (12-04) | 근거 묶음(`parts_ref`)·Codex 독립 추출 미구현(L171), 풋프린트를 패키지 이름으로만 고름(L395) |
| 기구 mech | PR #1·#2(12-11), #3(12-12), #4(12-15), 12-23 bde9e43 | Fusion에 사용자 문서가 열려 있으면 러너 멈춤(L91), 간섭 검사는 구간 분할 필수(L232) |
| 회로 sch | PR #5(12-17) | 시트 병렬 실행 안 됨(L207), `pin_candidates` 내는 절차가 정의에 없음(L246) |
| 회로 검증 sch-verify | PR #10(12-22), 12-23 병합 | 항목 묶음이 실행마다 달라져 조건 목록으로 고정 중(L461~464), C08·중복 미수정(L467) |
| PCB pcb | pcb-core, 12-23 병합·push 44f1cb1(PR 없음) | `pcb.route` 게시판 실행 안 해 봄(L334), 자동 배선은 전원–신호 이격을 모름(L293) |
| PCB 검증 | 같은 병합. 마지막 pcb.verify R-20261222-0039 pass 48(L407) | 풋프린트 랜드 대조가 sch-verify와 겹침(L455) |
| 감시 watch | PR #9(12-22), 12-24 `watch` 에이전트 제거(담당 main) | 디스코드 웹훅·`stages.yaml` 초안 사용자 확인 전(L441, L471) |
| 대시보드 | PR #7(12-17)·#8(12-18), 12-23 1bf1e87 병합 | 외부 접속·휴대폰 실물 미확인(L429) |
| 메인 감독 main | PR #11(12-25)·#12 | 하위 에이전트 포함 실행 안 해 봄, 카드가 열려 있으면 다른 단계 확인이 멈춤(L504) |
| BOM·펌웨어 | 미구현(메인은 "담당 없음, 보류", L484) | 펌웨어 요구사항은 메인이 모아 둠 |

## 5. 다음 할 일 (미완만. 항목 번호는 아래 표시의 기준)
2. **메인 감독을 하위 에이전트와 함께 실행** — 사용자 결정 필요(유료·승인). `--agents main,parts,…`로 범위 확인·게이트 보고서·사건 조치 확인, 카드가 열려 있을 때 멈춤 한계도 본다. 파일: `.claude/agents/main.md`, `scripts/bus_main.py`. 선행: 없음(spec v6 승격은 12-26 완료). 같은 spec을 두 번 돌려 결과가 같은지도 비교한다(6차 실행은 1회뿐). 시험용 `projects/main-run6`의 승인 카드는 답하지 않은 채 남아 있다. 완료: 게이트 보고서와 사건 조치가 기록됨. (L503~504, 12-25 메인 세션 마지막 보고)
3. **interview-test 회로 검증 잔여 닫기 (상태 불확실: 12-23 이후 진행 기록 없음)** — 사용자 결정 필요. 순서: ①자료 내려받기(승인됨) ②`parts.select` 비드 교체 조사 ③`sch.revise` 배터리 전압 감지 추가 → 소규모 재배선 ④`blocks.yaml`에 waiver·사유 ⑤`sch.verify` 재실행, 열린 카드 `R-20261222-0033`·`R-20261221-0011`·`R-20261222-0018` 답. 파일: `projects/interview-test/02-PCB/_temp/TRIAGE-0007/triage.md`, `04-Project/interview-test/agent/blocks.yaml`. 선행: ④의 문구는 사용자에게 보여 준 뒤. 완료: 카드 3장 닫힘, fail 0·unknown은 시제품 항목으로만. (L465~467, L407)
4. **회로 정의·도구 소정리** — `sch-verify`: 조건 C08(VOL) 수정, 블록·조건 중복 항목은 조건만 판정(사용자 결정 완료). `sch.md`: `check`에 `--pins` 추가, `pin_candidates.yaml` 내는 절차 추가. 파일: `.claude/agents/sch.md`·`sch-verify.md`, `scripts/sch_verdict.py`, `shared/contracts/sch_verify_conditions.yaml`. PR #10 병합 뒤 `master`에서 sch-verify 단위 시험을 다시 돌린 적이 없으니 먼저 돌린다. 선행: 없음. 완료: 시험 통과 + 실행 1회로 `check --pins --rules --conds` 정상. (L467, L401, L246)
5. **부품 에이전트 확장 (`parts-core`)** — 사용자 결정 필요(`ds_figure.py` 결함 중 고칠 것). ①`parts_ref`(근거 묶음 `ref.yaml`) 만들기 + Codex 독립 대조, BQ25185·ESP32 우선 ②시작 전 R4 규칙(`expr`·`limit` 이름 영향 검사) ③풋프린트는 제조사 권장 랜드 우선 문구 ④`parts.md`·`mech.md`의 데이터시트 읽기 순서를 CLAUDE.md ①~④ 참조로. 파일: `.claude/agents/parts.md`·`mech.md`, `scripts/ds_ref.py`, `shared/bus/pipeline.yaml`. 선행: 없음. 완료: BQ25185 `ref.yaml`이 `lint --strict` 통과. (L171, L183, L195, L202, L395, L455)
6. **PCB 풋프린트·검증 잔여** — 사용자 결정 필요. ①U4 BQ25185가 KiCad 표준 풋프린트라 TI 권장보다 0.175mm 길다 → `hw` 풋프린트로 교체할지 ②CC1 비아 0.5/0.3 유지 여부 ③J5 Codex 재대조 ④`pcb-verify` 랜드 대조 제거 여부(sch-verify와 중복, 상태 불확실) ⑤새 `hw` 풋프린트 3D 모델 없음 ⑥디버그 패드(TP-M1~M4: EN·BOOT·TXD0·RXD0) 옆에 3.3V·GND 패드 추가, 지그 배열 확정(spec `mcu.debug_connector`). 파일: `shared/kicad/hw.pretty`, `.claude/agents/pcb-verify.md`, `scripts/footprint.py`. 선행: 3(회로가 바뀌면 넷리스트 다시 `load`). 완료: `pcb_verify.py footprint` 불일치 0. (L480, L408, L409, L455, L352)
7. **`pcb.route` 게시판 실제 실행** — 사용자 결정 필요(유료). 지금 배선은 손 수정 1~44로 끝났고, `pcb.md` 절차 자체는 무인 실행으로 확인한 적 없음. 파일: `.claude/agents/pcb.md`, `shared/bus/topics.yaml`. 선행: 6 이후 권장. 완료: 사본 보드에서 L1 0건. (L334)
8. **시제품 확인 목록** — 사용자 작업. 제작·주문 때 적층 7628/7628A를 두께 값으로 확인. 측정: I2S_MCLK 잡음, 마이크 잡음·직렬 22K 필요 여부(감도·THD), C409·C416 사이 GND 비아 납 흐름, ESP32 꺼지는 전압, 3.0~3.7V LED 색·밝기, 전원 끌 때 MIC1P/N 파형, LED 켤 때 +BAT·VDD_SYS 파형, 배터리 플러그 실물. 선행: 주문 결정. 완료: 결과를 5-1에 적음. (L407, L467, L131, L259)
9. **대시보드 외부 개방** — 사용자 작업. `python dashboard/server.py --setup`, 공유기 8443 포트포워딩·방화벽, 인증서 기기별 설치(`dashboard/README.md`), 휴대폰·폴드 확인. 남은 소항목: 요금제 한도 표시 없음, 안 쓰는 `/api/agent`. 선행: 없음. 완료: `https://jacker1418.iptime.org:8443` 접속. (L423~431)
10. **감시 설정 확인** — 사용자 결정 필요. `shared/bus/stages.yaml` 단계 목록(초안, `pcb.*` 포함) 확인, 디스코드 웹훅 주소를 `shared/bus/watch.local.json`(`discord_webhook`)에 사용자가 직접 넣기(에이전트는 안 만듦). 선행: 없음. 완료: 알림 1건 수신. (L441, L471)
11. **설계 사유 보고서·시트 병렬 실행 결정** — 사용자 결정 필요. ①보고서(`scripts/sch_report.py`) 위치, 그림·계산표 추가 여부, `basis[].refs`를 `sch.md`에 적을지 ②시트 병렬 실행(부품 번호 잠금, 장부, 공용 라이브러리 쓰기, MCP 동시 사용 시험). 파일: `scripts/sch_report.py`, `scripts/bus_flow.py`, `scripts/sch_block.py`. 선행: 4와 `sch.md`를 같이 건드림. 완료: 결정이 기록됨. (L136~142, L207)
12. **회로 잔여 소항목 (상태 불확실)** — `codex.sch_review`, `parts_needed` 일괄 승인, `sch_check`가 오류로 끝나면 이전 결과 파일이 남음, 연습 폴더 `projects/sch-smoke`·`SPIKE-sch-ldo` 정리, 상위 시트 외부 커넥터 도형 표시·장부 위치 `<K>/agent/`·TLV75533 `pinmap` 5번 핀 확인. 12-16 이후 기록 없음. 선행: 없음. 완료: 항목별로 처리하거나 삭제 결정. (L112~113, L208~209)
13. **기구 interview-test 잔여 (상태 불확실)** — 공용 라이브러리 EC21A STEP이 외곽 모델인지(L93은 Alps 원본 등록, L231은 외곽 모델이라 어긋남, 뒤쪽 L231을 따름), 파생 파일(`placement.dxf` 등)·Fusion 부품 이름이 옛 번호, 디버그 패드 위치를 `interface.yaml` `fixed_parts`에 넣기(지금 `check_interface.py` 오류 1건), 12-14 목록(배터리 리드, 530470210 드릴, ES8311 대기 전류, 막힌 요청 R-20261209-0006). 파일: `shared/mech/parts/EC21A1540401/`, `projects/interview-test/01-Case/`. 선행: 없음. 완료: 확인 뒤 해당 줄 정리. (L98, L218, L231, L416)
14. **정리 소항목** — 루트 `fusion_hang_*.png` 5개(삭제는 사용자 승인), 프롬프트 감사 잔여 2건(`parts.md:82`의 형식 기준 파일이 git 제외 `projects/`에 있음, 사용자 수준 kicad 서브에이전트와 sch의 잠금 파일 규칙 충돌 가능), 체크리스트 보류 6항목(IP 시험·EVT/DVT/PVT·안전·수명·보안·유해물질, 필요할 때 추가). 선행: 없음. 완료: 항목별 처리. (L474, L508, L506)

## 5-1. 완료 이력
- 11-28 요구사항 에이전트 1단계, 계약 v5, 체크리스트 87항목 (L28~L35)
- 11-29~30 게시판(버스)·토큰 절감 실측 30회 7.73 USD, git init e6519d0 (L39~L43, L57, L505)
- 12-01~04 parts 구현·실측 5차·비교표 v4·사양 요약, master af8ccda (L44~L68)
- 12-05~10 mech 1단계(`mech-core`), 방식 카드, 부품 DXF·배치 전면 수정, `backup.py` (L69~L88)
- 12-11~12 MECH-S15~S42 규칙·스킬 PR #1·#2·#3, 배터리 교체·PART-S12·S13 (L89~L92)
- 12-13~15 USB 기준 MECH-S44, C2 확정 133329b, PR #4 mech-core (L93~L99)
- 12-15 sch-pcb 1차-A, 4분할 설계, 회로 검증 방향 확정(근거 묶음 `ref.yaml`) (L100, L157, L174~L196)
- 12-16 회로 계획·시트 4장·통합, 검증 pass 88까지, J4·마이크·U8 결정 (L108~L141)
- 12-17 PR #5 sch-pcb-core(579b725), 설계 사유 보고서 3판, 대시보드 PR #7, pcb.place 설계 승인·시험 1 (L141, L136~L139, L215~L230)
- 12-18 PR #8 대시보드 디자인, 간섭 검사 통과, pcb-verify 구현, 핀 재배정 12건, EMC 규칙 초안, Freerouting 설치 (L231~L260)
- 12-19~21 `pcb_route.py`·배선 수정 1~38, 미연결 0, `pcb.route` 주제, pcb.verify L1 0 (L261~L376)
- 12-21 watch 구현 PR #9(12-22 병합), 에이전트 모델·effort 고정 (L432~L441, L468)
- 12-22 PR #10 sch-verify 풋프린트·항목 고정·조건 13개, 수정 38~44, pcb.verify R-20261222-0039 pass 48 (L442~L464, L395~L407)
- 12-23 전체 브랜치 master 병합·push 44f1cb1, 기구 dims 랜드 갱신 bde9e43, J5 대조 실패 원인 수정, 프롬프트 감사 반영 (L469~L480, L508)
- 12-23~24 메인 감독 설계·구현·실행 2~5차, `watch` 제거 (L483~L501)
- 12-25 spec 계약 v6, 메인 PR #11·#12 병합(236fa65, 5b237db) (L502~L503)
- 12-25~26 graphify 규칙·훅(6b0bba1, 97566ff), PR 병합 보고서 훅 db1091f (git log, HANDOFF 밖 기록)
- 12-26 `interview-test` spec v2 승인(계약 v6, T-REQ-002): `functions[]` 16개, 사용자 승인(네 묶음 나눔, 스피커 용도 알림음·음성·음악). 워크트리·주 체크아웃 사본 모두 교체, 백업 `00-Spec/_archive/261226_spec.yaml`. 스피커 용도가 넓어져 기존 앰프·스피커 선정 확인 필요(부품). 요구사항 스킬 4단계에 기능 합침·나눔 기준 추가(원천 항목 하나 = 기능 하나가 기본). PR #13으로 `master` 병합(사용자 승인)
- 12-26 기구 `interface.yaml` `functions[]` 이름을 spec 기능 이름에 맞춤(오류 13 → 1, 백업 `01-Backup/261226_Case.zip`), 깨우기 마이크는 MIC401·U401(사용자 결정)
- 12-26 디버그 커넥터 필수(사용자 규칙): 체크리스트 `debug_connector`·템플릿·스킬 추가, `interview-test` spec v3(T-REQ-003, 테스트 패드 + 지그, UART·EN·IO0·3V3·GND)
- 12-26 HANDOFF 정리: 원본 225 KB를 `docs/handoff-archive/HANDOFF-2026-12-26.md`로 옮기고 이 문서를 미완 항목 중심으로 다시 씀

## 6. 참고: 사용자 환경
- Windows PC, KiCad 10.0, Fusion 360, ESP-IDF, VS Code, GitHub, Notion, Synology NAS(Git 활용 검토), DDNS 보유
- 부품 구매: 엘레파츠, LCSC / 제작: JLCPCB (SMT 포함)
- 로컬 MCP: kicad, kicad-mcp-pro, Autodesk Fusion

## 7. 평가 기록
- 2026-11-20 요구사항 에이전트 골든 레퍼런스 비교: `docs/evaluations/2026-11-20_requirements-agent.md`
- 이후 평가는 `docs/evaluations/`의 날짜별 파일(예: 2026-11-30 토큰 측정, 2026-12-15 ds 시험, 2026-12-23 메인 실행) (L57, L146, L499)

## 이 문서의 작성 규칙
1. 작업을 마치면 5번에서 그 항목을 지우고 5-1에 한 줄을 더한다.
2. 자세한 경과는 이 문서가 아니라 `docs/handoff-archive/`의 날짜별 파일에 덧붙인다.
3. 이 문서는 15 KB를 넘기지 않는다.
