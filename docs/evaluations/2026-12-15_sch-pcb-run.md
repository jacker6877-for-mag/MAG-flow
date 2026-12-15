# sch-pcb 실사용 시험 (2026-12-15)

`bus.py run --agents sch-pcb --once`로 무인 실행(`claude -p`). 비용은 게시판 기록에 남지 않아 모른다(미해결).

## 1차: 도구 확인 (연습 프로젝트 `projects/sch-smoke`, R-20261215-0001, 약 1분 40초)
- 범위: 프로젝트·하위 시트 만들기, 라이브러리 등록, `ldo_rail` 한 번 찍기, 검사 1회.
- 결과: `kicad` MCP 도구, `kicad-cli`, `sch_block.py`, `sch_check.py` 모두 동작. 검사는 예상대로 실패(시트 핀·PWR_FLAG 없음, 정격 목록 없음).
- 고친 것(3c290ce): Bash 명령을 `;`로 이으면 거부 → 정의에 "하나씩". `ldo_rail` 입력 넷 고정 → 변수 `IN`. 초안 위치가 정의 안에서 어긋남 → `_temp/<req_id>/kicad/`로 통일.

## 2차: interview-test Power 시트 (R-20261215-0003, 27분 11초)
산출물: `projects/interview-test/02-PCB/_temp/R-20261215-0003/` (`04-Project/`에는 쓰지 않음 — 확인함).

| 항목 | 결과 | 확인 방법 |
|---|---|---|
| 블록 | 7개 (`ldo_rail` 2회 찍기 + 새로 그린 5개: USB-C 입력, eFuse, 충전, 배터리, LED 스위치), 부품 55개 | 그림 `view_2.png` 직접 확인 |
| `sch_check.json` | pass, L1 0·L2 0, info 8 (ERC 경고 7, 승인 대기 4분류, 한 번만 쓰인 값 3) | 파일 직접 읽음, 시각 09:07 > 회로도 09:03 |
| 새 심볼 | BQ25185DLH, TPS26621DRC | 비교 그림 2장을 데이터시트 p.4와 직접 대조: 핀 1~10 위치·이름 일치 |
| 전원 심볼 | `hw_power`에 6개 추가 | diff |
| 검증 | 전형 회로 대조 4블록, 계산 3블록. SPICE 0블록 | `blocks.yaml` |
| 임시 심볼 | D1(ESD), J4(배터리 커넥터), Q1·Q2(MOSFET) | `parts_needed.yaml` |

### 드러난 문제 (다음에 고칠 것)
1. **웹 도구 없음** → SPICE 모델을 못 받고, 범용 소자 품번·MOSFET을 못 고름. `passives.yaml` 품번이 전부 빈칸이고 정격은 요구값. `agents.yaml`의 sch-pcb 도구에 웹 조회를 넣거나, 품번·모델 조회를 parts에 요청으로 넘겨야 한다.
2. **새 블록 5개를 라이브러리에 등록하지 않음** (`shared/kicad/blocks/`에 `ldo_rail`만 있음). 재사용이 안 된다.
3. **`ldo_rail` 블록**: 비드 뒤 넷에 PWR_FLAG가 없어 ERC 오류 → 에이전트가 시트에 직접 추가. 블록 원본에 넣어야 한다.
4. **MCP 약점**: `batch_add_components` 누락(WinError 5, 37개 중 4개), `autoplace_schematic_fields`가 찍어 둔 블록 글자를 흩뜨림(글자 170건을 손으로 옮김), `add_sheet_pin` 글자 정렬 반대, `check_schematic_legibility`가 이를 못 잡음.
5. **가독성**: 검사는 0건이지만 그림에서 C11~C13, C15~C26의 값 글자가 세로로 부품에 붙어 있고 R3·R4 값이 가깝다. 새 심볼은 Value 글자가 핀 이름과 겹친다. 사람이 보기엔 정리가 더 필요하다.
6. **권한**: KiCad 표준 심볼 폴더 Grep·Glob 거부, `Read`의 PDF 쪽 읽기 실패(pdftoppm 없음) → `ds_figure.py`로 대신함.
7. **specs 요약 없음**: TPD4E05U06DQAR, 530470210은 interface.yaml에 품번이 있으나 `specs/*.yaml`이 없어 임시 심볼로 남음.
8. 시간 27분 중 글자 위치 고치기와 ERC 3회 반복이 큰 몫으로 보인다(에이전트 보고 기준, 구간별 시간 기록은 없음).

### 사용자 확인이 필요한 설계 가정
- 충전 전류 250mA (0.5C 가정, 배터리 최대 충전 전류 자료 없음)
- 배터리 커넥터 핀 1 = +BAT (극성 미확인)
- 오디오용 LDO U8 추가 (interface.yaml에 없음)
- 배터리 전압 측정·USB 연결 감지, 포고 입력은 넣지 않음

### KiCad 앱 없이 실행
에이전트는 두 번 모두 KiCad 앱을 띄우지 않았고 MCP는 동작했다. 그 시각에 사용자가 KiCad를 열어 두었는지는 확인하지 않았다.

## 3차: Power 시트 수정 (R-20261215-0004, `sch.revise`, 모델 opus, 23분 52초)
사용자 지시(SCH-S17~S19, 웹 조회 `agent-browser`)를 반영해 2차 초안을 같은 폴더에서 고침. 백업 `01-Backup/261215_PCB.zip`.

| 항목 | 결과 | 확인 방법 |
|---|---|---|
| 충전 전류 | R11 1.2K → 910R, 330mA (500mAh×0.7=350mA, 계산값 857Ω, 넘지 않는 E24 값) | 그림에서 R11 910R 확인. 식은 에이전트 보고(SLUSF65B p.7·p.12) |
| 블록 등록 | 새 블록 5개(`usb_c_in`, `efuse_ovp`, `charger_bq25185`, `battery_conn`, `led_power_switch`) | `sch_block.py list` 6개 확인. 다른 시트에 다시 찍어 보는 시험은 안 함 |
| 글자 겹침 | 캐패시터 간격 벌림, 값 글자 이동, 새 심볼 2개의 Reference·Value를 몸체 위로 | `view_2.png` 직접 확인: 겹침 없음 |
| SPICE | TLV75533P 모델(TI SBVM831) 등록, `ldo_rail` 검증 통과(에이전트 보고: 500mA 3.303V, 계단 최저 3.264V) | 결과 파일·모델 `source.yaml` 존재 확인. 수치는 직접 재계산하지 않음 |
| 품번 | 범용 소자 13종 LCSC 품번 채움 | `passives.yaml` 읽음. 품번을 LCSC에서 다시 대조하지 않음 |
| `sch_check` | 통과 (L1 0, L2 0) | 에이전트 보고 |

### 드러난 문제
1. TI 사이트가 자동 브라우저를 사람 확인 화면으로 막아 `agent-browser` 자체 브라우저로는 내려받기 실패. 9222 디버그 Chrome에 붙어 페이지 안에서 압축을 풀어 글자를 옮겨 적음 → 모델 파일이 원본과 줄 끝 공백이 다르다(`check: null`). 디버그 Chrome이 떠 있지 않으면 이 길도 막힌다.
2. TPS26621 모델은 PSpice 암호화라 ngspice에서 못 쓴다. BQ25185는 모델 없음.
3. `spice_run.py run`이 상대 경로 `-o`에서 오류(고칠 것).
4. `python -c`·`awk` 거부로 블록 원본을 잘라 내지 못해 MCP로 다시 그림(등록에 시간이 가장 많이 듦). 시트의 한 영역을 블록 원본으로 잘라 내는 기능이 `sch_block.py`에 필요하다.
5. 충전 전류 공차(±10%)까지 350mA 이하로 묶으려면 1.0K(300mA) — 사용자 결정 필요.

## 정정: 비용은 기록되어 있었다 (Task 6 조사, 2026-12-15)

위 "비용은 게시판 기록에 남지 않아 모른다"는 틀렸다. 주 체크아웃의 `events.jsonl`을 `running -> done` 줄로 다시 읽으면 세 실행 모두 `cost_usd`가 있다.

| 실행 | 에이전트 | 비용(USD) |
|---|---|---|
| sch-smoke R-20261215-0001 | sch-pcb | 3.1972688 |
| interview-test R-20261215-0003 | sch-pcb | 18.2138506 |
| interview-test R-20261215-0004 | sch-pcb | 16.6623412 |

`null`이 보이는 줄은 `open→claimed`, `claimed→running`처럼 프로세스가 끝나기 전의 전이다. 비용은 실행이 끝나 `transition(..., cost)`를 부르는 전이에만 붙는다(`scripts/bus_flow.py` `_finish`). 코드 결함은 없어 고치지 않았다. 12월 초 기록도 같은 모양이다(`running -> waiting/needs_approval` 줄에만 값).
