# 근거 대조 시험: TLV75533PDQNR와 interview-test Power 시트 (2026-12-15)

설계 `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` 11.6의 1번 두 번째 작업. 질문: 시뮬레이션 모델 없이 데이터시트·참고 자료 대조(R1~R4)로 실제 회로의 LDO 둘레를 판정할 수 있는가.

## 0. 회로에서 나온 문제 (먼저 볼 것)

회로도·부품은 고치지 않았다. 판정 파일은 `docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml`. 독립 검토 반영(수정 1차, 8장) 뒤의 값이다.

`calc`는 위반 9개를 세지만, **실질적으로 다른 문제는 3개**다. 같은 사실을 R2(전형 회로와 다름)와 R3(지침 문장 여러 개)가 각각 세서 수가 늘었다.

**위반**
1. **배터리 낮을 때 VDD_ESP32가 ESP32 권장 범위 아래** (`u5_r4_rail_dropout`, 1개). 배터리만일 때 VDD_SYS ≈ VBAT, 하한 3.0V(spec.yaml). 3.3V LDO라 VBAT < 약 3.54V부터 드롭아웃이다 — 드롭아웃 자체는 데이터시트 표 6-1의 동작 모드라 위반이 아니다(`u5_r3_dropout_bat`, 사실 기록 통과 — 개정 뒤 `info`, 9장). 문제는 그때의 레일 값: TX 피크 355mA에서 VDD_ESP32 ≈ 3.0 − 0.14×0.355 − 0.238×0.71 = **2.78V < 3.0V**(ESP32-S3-MINI-1U VDD33 최소). 3.0V를 지키는 배터리 하한은 약 3.22V. 비드 DCR과 다른 부하의 BATFET 강하를 넣으면 더 나빠진다. U8은 부하가 정해지지 않아 판정 못 함(`u8_r3_dropout_bat` 근거 없음).
2. **반응성 입력(비드)인데 비드 뒤 CIN이 1µF 하나** (7개: `u5/u8_r2_in`, `u5/u8_r3_supply_direct`, `u5/u8_r3_cin_reactive`, `u5_r3_cin_load_transient`). 회로는 VDD_SYS → 120R 비드(B1·B2, 품번 없음) → IN, 비드 뒤 캐패시터는 1µF 하나. 데이터시트 p20 7.3은 저임피던스 전원을 IN에 직접 연결하고, 입력이 반응성이면 1µF와 병렬로 입력 캐패시터를 더하라고 한다. p15는 크고 빠른 부하 과도(ESP32 TX 버스트)면 더 큰 입력 캐패시터를 쓰라고 한다. **고칠 방향: 비드 뒤 IN에 캐패시터 추가(또는 비드 제거).** L2 성격(사유 기록). 영향 크기는 비드 품번이 없어 모른다.
3. **대기 전류 예산 문서가 최악을 반영하지 않음** (`u5_r4_ignd_budget`, 1개 — 회로가 아니라 `runtime.md` 문제). 예산은 IGND 전형 25µA. 정상 조정 최악은 40µA(표), 더 큰 것은 드롭아웃: 그림 5-19(p10, 전형 곡선, 눈 근사)에서 VIN이 약 3.3V 아래면 IQ가 150~285µA로 오른다 — 배터리만이고 VBAT < 약 3.35V이면 25µA의 약 6~11배. U8 줄도 예산 표에 없다.

첫 판에서 위반으로 셌다가 내린 것: U5 EN을 IN이 아닌 VDD_SYS(비드 앞)에 연결(`u5_r2_en`, `u5_r3_en_to_in`, `u5_r3_en_above_vin`) — p13이 EN은 IN과 독립이라 하고 EN > VIN의 결과는 EN 전류 증가뿐(조건부)이며 그림 5-23에서 EN−VIN 0.5V에도 1µA 이하라 **통과(전형 회로와 다름, 사유 기록)**. 드롭아웃 자체(`u5/u8_r4_dropout_bat`) — 허용 모드라 사실 기록(U5 통과)·근거 없음(U8)으로 재분류.

**근거 없음 (판정 못 함 — 통과 아님)**
- 두 LDO 모두: 캐패시터 유전체(품번 없음), 접합 온도(주변 온도 `temp_range` 빈 값, 평균 부하 미정), 역전류(BQ25185가 SYS를 20Ω으로 내릴 때 VOUT > VIN+0.3V가 되는지), 시작 오버슈트, 정전류 부하 시작, 비드 인덕턴스와 전류 제한 발진, **드롭아웃 중 USB 연결 때 출력 오버슈트**(VDD_SYS가 VBAT→4.5V로 뛴다. 크기 수치가 데이터시트에 없어 ESP32 절대 최대 3.6V를 넘는지 모름 — 측정·보조 시뮬레이션 필요), PCB 배치 3항목.
- U5: 드롭아웃 중 부하 과도 편차 크기.
- U8: **EN 구동원이 없다** — 계층 라벨 `PWR_CTRL_AUDIO`가 루트 시트에서 어디에도 이어지지 않는다. **VDD_AUDIO 부하가 확정되지 않음** — 후보는 blocks.yaml `pwr_audio`의 "오디오(코덱·마이크)용"(ES8311, IM73A135 데이터시트가 05-Datasheet에 있음). 전류·레일 요구·열·드롭아웃 영향·부하 과도 판정 못 함.
- 참고 계산(판정 아님): U5가 355mA를 연속으로 내면 PD ≈ 0.48W, RθJA 168.4°C/W(JEDEC, 전형)로 상승 80°C → 주변 45°C 이하여야 함. TX 피크는 연속이 아니다.

**여유 0인 통과**: CIN 공칭 1µF = 권장 최소 1µF(`u5/u8_r4_cin_nom`), LDO 최대 500mA = ESP32가 요구하는 전원 능력 0.5A(`u5_r4_supply_capability`). CIN 실효는 데이터시트의 일반 50% 감소로 0.5µF > 0.47µF(여유 0.03µF) — 실제 감소는 캐패시터 품번이 정해져야 안다.

## 1. 만든 것

| 파일 | 내용 |
|---|---|
| `shared/ds/TLV75533PDQNR/extract.yaml` | `shared/spice/TLV75533PDQNR/ds/extract.yaml` 그대로 복사(값 수정 없음) |
| `shared/ds/TLV75533PDQNR/ref.yaml` | 문서 2개(데이터시트 SBVS320D, EVM 사용 설명서 SBVU083), 전형 회로 1개(그림 7-4: 부품 2, 핀 5), 지침 26개(수치 9, 수치 없음 17 — 검토 반영으로 6개 추가) |
| `docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml` | U5·U8 판정 74항목 |

회로 읽기: 주 체크아웃 `projects/interview-test/02-PCB/_temp/R-20261215-0003/kicad/interview-test/`의 루트 회로도를 `kicad-cli sch export netlist`로 작업 공간에 내보내 읽었다(지시서의 `04-Project/`는 비어 있음). VDD_SYS 범위는 BQ25185 데이터시트(p7 VSYS_REG·ACC·VMINSYS·RON_BAT, p16 표 6-1 — 18kΩ → VBATREG 4.2V는 합친 칸이라 그림으로 확인), 부하는 ESP32-S3-MINI-1U 데이터시트(p27 권장 조건, p28 TX 피크)에서 가져왔다. 회로도에는 ESP32 모듈이 없다 — VDD_ESP32의 부하가 이 모듈이라는 것은 넷 이름과 `runtime.md`(같은 모듈로 예산을 냄)에 기댄 것이다.

## 2. 명령과 결과 (실행해 확인) — 개정 전

> 이 절의 숫자는 **형식 개정 전**(2026-12-15)이다. 개정 뒤 다시 낸 판정은 9장.

```
python scripts/ds_ref.py lint shared/ds/TLV75533PDQNR --pdf ds=<데이터시트> --pdf evm=<작업 공간 sbvu083.pdf>
문제 없음
미확인 quote 0개
```
(첫 실행은 quote 두 개가 80자를 넘어 종료 1 → 짧게 고침.)

```
python scripts/ds_ref.py calc docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml --ds shared/ds
통과 41, 위반 9, 근거 없음 24, 전형값 사용 3      (개정 전. 종료 0, 수정 1차 뒤. 첫 판: 통과 37, 위반 10, 근거 없음 18)
```

아래 두 표도 개정 전 숫자다.

| 근거 | 통과 | 위반 | 근거 없음 |
|---|---|---|---|
| R1 정격 | 8 | 0 | 4 |
| R2 전형 회로 | 12 | 2 | 0 |
| R3 설계 지침 | 6 | 5 | 20 |
| R4 계산 | 15 | 2 | 0 |
| 합 | 41 | 9 | 24 |

| 분류 | 통과 | 위반 | 근거 없음 |
|---|---|---|---|
| rating | 10 | 0 | 1 |
| rail | 20 | 8 | 8 |
| startup | 2 | 0 | 5 |
| threshold | 2 | 0 | 0 |
| protection | 0 | 0 | 4 |
| setting | 3 | 0 | 0 |
| budget | 2 | 1 | 1 |
| power | 2 | 0 | 5 |

시험: `python -m unittest scripts.test_ds_ref scripts.test_spice_model scripts.test_ds_figure` → 119개 OK.

## 3. quote 대조에서 실제로 본 글자 문제

> 개정 전 (2026-12-15) 기록 — 지금 상태는 9장

도구는 공백·대소문자만 정규화한다. 작업 공간 사본으로 일부러 바꿔 돌려 거짓 불일치를 확인했다(`quote가 ds p.N에 없음`, 종료 1).

| 사례 | 데이터시트 글자 | 사람이 칠 글자 | 결과 |
|---|---|---|---|
| 마이크로 기호 | p3·p15·p20 `µ`(U+00B5), p4 표 `μ`(U+03BC), p1·5·6은 둘이 섞임 | 다른 쪽 기호 | 거짓 불일치 |
| 그림 글자 | p19 그림 7-4의 `1 µF`가 `1 …F`(U+2026)로 뽑힘 | `1 µF` | 거짓 불일치 |
| 줄 끝 하이픈 | p18 `junction-to-` + 줄바꿈 + `ambient` → `junction-to- ambient` | `junction-to-ambient` | 거짓 불일치 |
| 음수 부호 | p4·5·6 `−`(U+2212) | `-` | (quote로 안 써 시험 안 함, 같은 문제) |
| 합자 | 51쪽 전체에 ﬁ·ﬂ 없음 | — | 해당 없음 |

피한 방법: quote를 `ds_figure.py text` 출력에서 그대로 복사했다(그림 7-4의 quote는 `1 …F` 그대로 — `ref.yaml` 머리 주석에 적음). 사람이 손으로 quote를 치면 µ/μ에서 자주 걸린다. 도구는 고치지 않았다.

## 4. 걸린 시간·조회·읽은 쪽

- 시간: 첫 판 약 25분(23:12 시작 ~ 평가 작성 끝, 이 세션 시계), 검토 반영 약 15분. **이미 독립 검토된 `extract.yaml`을 재사용한 시간**이다 — 표 추출·대조(모델 시험에서 가장 오래 걸린 부분)를 다시 하지 않았다. 그 조건에서 모델 방식(첫 판 약 55분 + 검토 반영 12분 + 독립 대조 12분, 이 부품 하나·회로 없음)보다 짧고, 실제 회로 판정까지 했다.
- 웹 조회 2회, 내려받기 1회(SBVU083, 작업 공간에만, sha256은 `ref.yaml`).
- 읽은 PDF 쪽(`ds_figure.py text`·`tables`, PDF를 Read로 읽지 않음): TLV755P 14쪽(3·4·6 일부·10 그림·12~21), BQ25185 7쪽(1·5·6·7·16·17, 16쪽은 표 그림 1장), ESP32-S3-MINI-1U 2쪽(27·28), EVM 9쪽. 정격·전기 특성 값은 이미 검토된 `extract.yaml`을 썼다.

## 5. 모델 방식과 비교

> 개정 전 (2026-12-15) 기록 — 지금 상태는 9장

- 더 알게 된 것: 모델 시험은 부품 혼자 맞는지만 봤다. 이번에는 회로 쪽 사실(입력이 배터리까지 내려감, 입력 앞 비드와 CIN, 예산 문서의 전형값)을 데이터시트 문장·표·그림과 맞대어 **실질 문제 3개**가 나왔다(첫 판은 4종이었으나 EN 배선은 검토에서 통과로 내림). 모델 방식에서 이것들은 모델이 아무리 맞아도 회로 입력 범위를 넣지 않으면 보이지 않는다.
- 판정 근거가 짧다: R4 17항목은 식 한 줄과 표 칸이라 검토자가 바로 다시 계산할 수 있다(도구가 재계산함). 모델 방식은 "모델이 맞다"는 전제부터 검토해야 했다.
- 못 보는 것: 시작 과도(오버슈트·돌입), 역전류의 시간 경쟁, 비드+캐패시터 공진, 열(주변 온도가 없으면 둘 다 못 봄)은 문장 대조로는 "근거 없음"으로만 남는다. 근거 없음 24개 중 startup 5개·protection 4개(9개)가 이쪽이다 — 설계 11장대로 S(보조 시뮬레이션)나 시험 측정이 필요한 곳이다.
- 검증 한계: 이 근거 묶음은 독립 검토자 대조만 거쳤고 Codex 독립 대조(설계 11.3)는 하지 않았다.

## 6. 형식이 불편했거나 담지 못한 것

> 개정 전 (2026-12-15) 기록 — 지금 상태는 9장

1. **R4 항목은 `no_basis`를 적을 수 없다.** `calc`가 R4면 항상 식을 다시 계산하고 판정을 덮어쓰기 때문이다. 열·부하 미정처럼 계산 근거가 없는 항목은 R1(`tj_roc`, `iout_roc`)·R3(`tj_limit`)로 옮겨 적었다. 원래는 "R4인데 입력 값 근거 없음"이 맞는 분류다.
2. **회로 쪽 값의 전형값은 세지 않는다.** `전형값 사용 3`은 추출 줄의 `typ` 칸만 센다. BQ25185 VMINSYS(TYP 칸만)를 쓴 `u5_r4_dropout_adapter`는 세어지지 않아 `what`에 손으로 적었다. 다른 부품의 값을 `{value, source}`로 넣으면 같은 문제가 생긴다 — 다른 부품도 `shared/ds/<품번>/extract.yaml`이 있으면 `{mpn,row,col}`로 쓸 수 있으니, BQ25185·ESP32 묶음이 생기면 해결된다.
3. 데이터시트 일반 지침 값(50% 감소, 0.47µF)을 식에 쓸 길이 `{value, source}`뿐이라 지침 id를 문자열로 적었다. `{mpn, guideline, field}` 같은 참조가 있으면 도구가 값을 대조할 수 있다.
4. 여러 부품이 같은 지침을 쓰는 항목(PCB 배치)은 `part: "U5, U8"`으로 한 항목에 묶었다 — 형식은 허용하지만 부품별 집계가 흐려진다.
5. `ds_figure.py crop`은 `projects/` 아래로만 써서 작업 공간에 그림을 만들 수 없었다(BQ25185 표 확인은 PyMuPDF를 직접 불러 작업 공간에 그림을 만듦).
6. 도구가 확인하지 못하는 것(README대로): `same` 판단, 지침을 빠짐없이 뽑았는지, 코너가 최악인지. 이번에 고른 코너: VDO는 −40~125°C 최대, 정확도는 DQN 줄(±1.2%)보다 넓은 패키지 무관 줄(±1.5%), IGND는 125°C 최대, VSYS 상한은 4.5V×1.02.

## 7. 다음 단계 제안 (부품 에이전트 확장)

> 개정 전 (2026-12-15) 기록 — 지금 상태는 9장

- 부품 에이전트가 `extract.yaml`과 함께 `ref.yaml`을 만들게 한다. 이번 순서(응용 절 `find` → `text` → quote 복사 → `lint --pdf`)가 그대로 절차가 된다. quote는 반드시 `text` 출력에서 복사하도록 규칙에 적는다(3장).
- 회로 판정이 다른 부품 값을 많이 썼다(BQ25185 VSYS, ESP32 VDD33·전류). 전원 경로에 있는 부품(BQ25185, ESP32 모듈)의 근거 묶음을 먼저 만들면 `{value, source}`가 `{mpn,row,col}`로 바뀌어 도구가 대조할 수 있다.
- 회로 쪽 미정 값(주변 온도, 부하, 캐패시터·비드 품번)이 근거 없음의 대부분이다 — 회로도 에이전트가 수동 부품에도 품번을 붙이고, 요구사항에 동작 온도를 받도록 하면 줄어든다.
- 도구 결함 6장 1·2번은 사용자가 고를 때 고친다.

## 8. 이번 검토에서 드러난 것 (수정 1차)

독립 검토자가 인용·산수·회로 값은 모두 맞다고 확인했고, 도구(`lint`·`calc`)가 구조적으로 볼 수 없는 것 세 종류를 잡았다.

1. **지침 누락**: 드롭아웃 중 과도(p14 6.4.2, p16 7.1.3 그림 7-2), 반응성 입력이면 병렬 입력 캐패시터(p20 7.3의 둘째 문장 — 첫 문장만 옮겼음), 부하 과도면 더 큰 CIN(p15), 인덕턴스와 전류 제한 발진(p13). `lint`는 적힌 quote가 쪽에 있는지만 보고 빠진 문장은 모른다. 6개 지침을 더했다(`dropout_mode`·`dropout_transient`·`dropout_line_overshoot`·`cin_reactive_source`·`cin_load_transient`·`current_limit_inductance`).
2. **그림에만 있는 최악 조건**: 드롭아웃에서 IQ가 150~285µA로 오르는 것(p10 그림 5-19)은 전기 특성 표에 없다. 온도 칸만 최악으로 골라 IGND 예산을 판정했었다. `calc`의 `전형값 사용` 표시는 표의 칸만 보므로 이것을 알려 주지 못한다. 그림 값은 눈으로 읽은 근사로 `{value, source}`에 적었다.
3. **분류 과대**: 드롭아웃(허용 동작 모드)을 위반으로, EN을 비드 앞에 묶은 것(데이터시트가 EN은 IN과 독립이라 함)을 위반으로 셌다. 같은 사실을 R2·R3에 이중으로 센 곳도 있었다. 도구는 판정의 뜻을 보지 않는다.

교훈: 근거 묶음을 만드는 쪽은 절 전체를 문장 단위로 훑어 지침을 뽑고(첫 문장만 옮기지 않기), 그림 절(전형 특성)에서 표에 없는 최악 조건(드롭아웃·저전압 영역)을 따로 찾아야 한다. 판정 쪽은 "같은 사실 하나에 위반 하나"로 정리해 보고해야 한다. 이 셋은 독립 검토가 계속 필요한 곳이다.

## 9. 형식 개정 뒤 다시 판정 (2026-12-16)

`scripts/ds_ref.py` 형식 개정(설계 11.8, 기준 `shared/ds/README.md`)에 맞춰 `ref.yaml`과 `calc.yaml`을 옮기고 다시 돌렸다. 판정 내용은 그대로 두고 형식만 옮겼으며, 바뀐 판정은 아래 목록뿐이다.

옮긴 것:
- `ref.yaml` 전형 회로 `fig7_4`: `conditions`를 숫자 매핑 `VIN {min 4.3, max 4.3} V`, `IOUT {max 250} mA`, `TA {max 70} °C`로(p19 표 7-1을 `ds_figure.py tables … 19`로 다시 확인). 원문은 `conditions_note`. VOUT 3.3V(품번 고정)·입력 전류 500mA 최대(공급 쪽 요구)는 조건에 넣지 않았다.
- R4 손 값에 `kind`: 회로도·spec 값 `circuit`(CIN, COUT, VIN_MIN, VEN_MIN, R2), 다른 부품 표 칸대로 ESP32 VDD33 MIN·IVDD MIN `min`, VDD33 MAX·BQ25185 RON_BAT MAX `max`, BQ25185 VMINSYS(TYP 칸만) `typ`. 애매해서 약한 쪽으로 고른 것: VOUT_NOM 3.3V(품번 규칙) `typ`, ESP32 TX 피크 355mA(p28 "Peak" 칸, MIN/MAX 칸이 아님) `typ`, VDO 시험 조건 IOUT 500mA `typ`, runtime.md 예산 25µA `typ`(문서가 typ으로 적음), 그림 5-19 IQ 285µA `curve`.
- `ref.yaml` 지침 값(50% 감소, 0.47µF)은 `{mpn, guideline, field}`로 — 6장 3번이 풀림.
- R1 숫자: IN·EN 6항목(U5 vin·ven의 absmax·roc, U8 vin의 absmax·roc)을 `observed_min 3.0`, `observed_max 4.59`로. IN 하한은 VDD_SYS 하한 그대로다(비드 강하는 DCR을 몰라 빼지 않음 — `observed_source`에 적음). `OUT ≤ VIN + 0.3V`(상대 한계) 2항목은 글로 둠.
- R2마다 `at`(회로 범위, `calc.yaml` 머리 주석): VIN [3.0, 4.59] V, IOUT U5 [0, 355] mA·U8 [0, 500] mA(부하 미정이라 권장 최대까지), TA [−40, 125] °C(주변 온도 미정이라 TJ 권장 범위 전체). 좁혀 전형 조건 안에 넣지 않았으므로 R2 14항목 모두 세 조건이 전형 밖이다.
- `u5_r3_dropout_bat` → `info`. `u8_r2_en` → `same: false`(R2 100kΩ 풀다운은 전형 회로에 없음).

명령과 출력:
```
python scripts/ds_ref.py lint shared/ds/TLV75533PDQNR --pdf ds=<데이터시트> --pdf evm=<작업 공간 sbvu083.pdf> --strict
문제 없음
미확인 quote 0개                (종료 0)

python scripts/ds_ref.py calc docs/evaluations/2026-12-15_ds-ref-trial/calc.yaml --ds shared/ds
통과 31 (도구 재판정 21, 약한 근거 12: 전형·곡선 9, 대조 안 됨 7), 위반 9, 근거 없음 33, 사실 기록 1, 검사 실패 0      (종료 0)
```
(전체 검토 뒤 고친 것까지 반영한 출력. 처음 개정 때는 `통과 29 (약한 근거 12: 전형·곡선 9, 대조 안 됨 7), 위반 9, 근거 없음 35, 사실 기록 1, 검사 실패 0` — 차이는 GND 2항목, 이 장 끝 소절.)
EVM PDF는 지난 작업 공간에 남은 사본(sha256이 `ref.yaml`과 같음)을 썼다. 정규화 뒤에도 그림 7-4의 quote는 `1 …F` 그대로 둔다 — PDF 글자 층 자체가 U+2026이라(NFKC로 `...`) `1 µF`는 맞지 않는다.

| 근거 | 통과 | 위반 | 근거 없음 | 사실 기록 |
|---|---|---|---|---|
| R1 정격 | 8 | 0 | 4 | 0 |
| R2 전형 회로 | 3 | 2 | 9 | 0 |
| R3 설계 지침 | 5 | 5 | 20 | 1 |
| R4 계산 | 15 | 2 | 0 | 0 |
| 합 | 31 | 9 | 33 | 1 |

**판정이 바뀐 항목 (10개 — 처음 개정 때 12개였고, GND 2개는 전체 검토 뒤 되돌림)**
- `info`로(통과에서): `u5_r3_dropout_bat` — 사실 기록(지시대로).
- `no_basis`로(통과에서), 전형 조건 밖인데 그 핀의 그 조건을 다루는 R3·R4 통과 항목이 없음:
  - `u5_r2_cin` — 부하 조건은 `u5_r3_cin_load_transient` 위반, 온도는 `u5_r3_cap_dielectric` 근거 없음.
  - `u5_r2_cout` — VIN·부하는 `u5_r4_cout_eff`·`u5_r4_cout_max`가 다루나 온도(유전체)는 근거 없음.
  - `u5_r2_out` — 조정 구간은 R4 통과가 다루나 VIN 3.0~3.54V 드롭아웃은 `u5_r4_rail_dropout` 위반, TA는 근거 없음.
  - (되돌림) `u5_r2_gnd`, `u8_r2_gnd` — 처음 개정 때는 GND 핀을 다루는 R3·R4 항목이 없다고 no_basis로 내렸으나, 전체 검토 뒤 GND 핀을 `conditions_apply: false`(조건과 무관한 핀)로 표시해 `at` 없이 개정 전 pass로 되돌렸다.
  - `u5_r2_pad`, `u8_r2_pad` — 열 항목(`*_tj`, `u5_r3_thermal_pad`)이 모두 근거 없음.
  - `u8_r2_cin`, `u8_r2_cout`, `u8_r2_out` — 부하 미정·유전체 미정.
  - `u8_r2_en` — 구동원·켜짐 전압(`u8_r1_ven`)·EN>VIN(`u8_r3_en_above_vin`)이 근거 없음. `same`도 true → false.
- 전형 조건 밖인데 통과로 남은 R2는 `u5_r2_en` 하나다(나머지 R2 통과 둘은 조건과 무관한 GND 핀): `backed_by: [u5_r3_en_to_in, u5_r3_en_above_vin, u5_r3_en_range, u5_r4_en_high]`(VIN 하한 켜짐은 VHI 최소로 표 머리 TJ −40~125°C, 상한은 EN 범위, 부하에 따른 EN−VIN은 그림 근사).
- 도구가 다시 낸 판정이 적힌 것과 다른 항목: 없음(R1 숫자 6항목, R4 17항목 모두 일치).

받침 판단의 기준: 받침 항목이 VIN·IOUT·TA 세 조건 각각을 그 핀에 대해 다뤄야 한다고 보았다. TA는 주변 온도가 미정이라, 표 머리가 TJ −40~125°C인 한계(VHI, 정확도, VDO)를 쓴 항목만 온도를 다룬다고 쳤다(TJ ≤ 125°C 자체는 `*_tj` 근거 없음으로 따로 남음). 더 느슨하게(그 부품·핀의 R3·R4 통과면 받침) 보면 `u5_r2_cin`·`u5_r2_cout`·`u8_r2_cin`·`u8_r2_cout`·`u5_r2_out`은 통과로 남는다. 도구는 이 차이를 보지 못한다(README "확인하지 못하는 것").

**통과 가운데 약한 근거 (12개)**

| id | 표시 | 기댄 것 |
|---|---|---|
| `u5_r1_vout_absmax`, `u8_r1_vout_absmax` | unchecked | 글로 적은 관측(`OUT ≤ VIN + 0.3V`, 출력 레일에 다른 전원 없음) |
| `u5_r4_dropout_adapter` | typ, unchecked | BQ25185 VMINSYS 3.8V(TYP 칸만), VOUT_NOM(품번 규칙) |
| `u5_r4_rail_min_reg` | typ, unchecked | 부하·입력 변동 typ 칸, ESP32 TX 피크 355mA, VOUT_NOM, ESP32 VDD33 MIN 손 값 |
| `u5_r4_rail_max` | typ, unchecked | 입력 변동 typ 칸, VOUT_NOM, ESP32 VDD33 MAX 손 값 |
| `u5_r4_iout` | typ, unchecked | ESP32 TX 피크 355mA 손 값 |
| `u5_r4_supply_capability` | unchecked | ESP32 IVDD MIN 0.5A 손 값(여유 0) |
| `u5_r4_cin_eff`, `u8_r4_cin_eff` | typ | 지침 `cap_derate` 50%(typ) — 여유 0.03µF |
| `u5_r4_cout_eff`, `u8_r4_cout_eff` | typ | 지침 `cap_derate` 50%(typ) |
| `u8_r4_en_low` | typ | IEN 10nA(typ 칸, EN=5.5V 조건) |

약한 근거가 아닌 통과 19개: R1 숫자 6(IN·EN 범위), R2 3(`u5_r2_en` 받침 4개, `u5/u8_r2_gnd`), R3 글 5(`u5_r3_en_*` 4, `u5_r3_vin_range`), R4 5(`u5_r4_en_high`, `u5/u8_r4_cin_nom`, `u5/u8_r4_cout_max`). 이 가운데 R2·R3 8개는 도구가 표시를 붙이지 않을 뿐 판정 자체는 대조되지 않는다(아래). 도구가 판정을 다시 낸 통과는 21개(R1 숫자 6, R4 15)다.

**R1에서 도구가 다시 낸 여유 가운데 가장 작은 것**: 0.91V — `u5_r1_vin_roc`·`u5_r1_ven_roc`·`u8_r1_vin_roc`(권장 최대 5.5V − VDD_SYS 상한 4.59V). 절대 최대 쪽은 1.41V.

**개정 뒤에도 도구가 못 보는 것**
- R3 항목은 글로 적은 관측과 판정이라 표시가 붙지 않는다. `u5_r3_en_above_vin`은 그림 5-23을 눈으로 읽은 근사에 기대는데 통과 수에 약한 근거로 잡히지 않는다(README가 정한 동작 — R3 판정 자체는 대조 대상 아님).
- `at`에 적은 범위가 회로와 맞는지, `backed_by` 항목이 그 조건을 실제로 다루는지. 위 받침 기준은 사람이 정한 것이다.
- `kind`를 정직하게 골랐는지. `circuit`으로 적으면 표시가 사라지므로 `circuit`은 회로도·spec 값에만 썼다.
- R1 숫자는 줄의 min·max와만 비교한다. IN 하한처럼 관측값이 근사(비드 강하 제외)인지는 `observed_source` 글로만 남는다.
- 같은 사실의 이중 집계(예: 비드 문제가 R2 `*_in`·R3 `supply_direct`·`cin_reactive`에 각각 위반), 코너 선택, 지침 누락(8장).

### 전체 검토 뒤 고친 것 (2026-12-16)

도구(`scripts/ds_ref.py`, 시험 `scripts/test_ds_ref.py`)와 형식(`shared/ds/README.md`):
- A1 식 상수: `expr`·`limit`에 0과 10의 거듭제곱이 아닌 숫자 상수가 있으면 `unchecked`(문제 아님, `ast`로 찾음).
- A2 영향 없는 이름: 이름 값을 1%(0이면 +1) 흔들어 `value`·`limit_value`가 둘 다 그대로면 문제. 예전 "식에 글자로 안 나오는 이름" 검사는 이것으로 대신했다.
- A3 `scale`은 10의 거듭제곱만.
- A4 R1: 가리킨 줄의 `table`이 `abs_max`·`recommended`여야 함(글 R1도), 숫자 R1은 `observed_unit` 필수·줄 `unit`과 같아야 함(공백 제거, µ/μ 같게), 줄이 양쪽 한계인데 한쪽만 적으면 `unchecked`.
- A5 요약에 `도구 재판정`(`pass_tool`, 통과 가운데 R4·숫자 R1의 수).
- A6 `backed_by` 받침 항목의 `flags`를 받쳐진 R2 항목에 더함.
- A7 `lint`: 전형 회로마다 `conditions`(비어 있지 않은 매핑) 또는 `conditions_none`(사유) 필수.
- A8 전형 회로 핀의 `conditions_apply`(bool, 기본 true). `false`인 핀을 가리키는 R2는 `at`을 요구하지 않고 `outside`도 내지 않음.
- A9 `lint`: `ref.yaml`·`extract.yaml`의 `mpn`이 묶음 폴더 이름과 같아야 함.

실제 파일: `ref.yaml` 그림 7-4의 GND 핀에 `conditions_apply: false`(PAD는 열 조건과 관계가 있어 그대로). `calc.yaml`은 숫자 R1 6항목에 `observed_unit: V`, `u5/u8_r2_gnd`를 `at` 없이 개정 전 pass로, `u5_r4_ignd_budget`의 한계 `max(IGND_MAX, IQ_DROPOUT)`에서 결과에 영향이 없는 `IGND_MAX`(표 최대 40µA < 그림 285µA)를 빼고 `IQ_DROPOUT`만 남겼다(값·판정·표시 같음, `what`에 표 최대 값을 적음). `scale`은 모두 10의 거듭제곱이라 고칠 곳이 없었다. 그 밖의 판정은 바꾸지 않았다.

새 요약 줄: `통과 31 (도구 재판정 21, 약한 근거 12: 전형·곡선 9, 대조 안 됨 7), 위반 9, 근거 없음 33, 사실 기록 1, 검사 실패 0` (종료 0). `lint --strict`: 문제 없음, 미확인 quote 0개.

표시가 새로 붙은 항목: **없음(0개)**. 식 상수 — R4 식의 상수는 모두 1·100(`1+ACC/100`, `1-DERATE/100`)뿐. R1 한쪽만 — 숫자 R1 6항목 모두 `observed_min`·`observed_max` 양쪽을 적었다. 받침 전파 — 유일한 받침 묶음(`u5_r2_en`)의 받침 4개가 모두 표시 없음(R3 글 3개는 표시가 붙지 않는 종류, `u5_r4_en_high`는 회로 값과 VHI 최소 칸).

하나뿐인 전형 조건 밖 R2 통과 `u5_r2_en`의 받침은 약하다:
- 비드 B1의 품번·DCR이 미정이라 EN−VIN(부하 전류 × DCR)의 크기를 모른다(`u5_r3_en_above_vin`은 "수십~수백 mV 크기"로 짐작).
- EN 전류는 그림 5-23을 눈으로 읽은 전형 곡선 근사다(R3 글이라 표시가 안 붙는다).
- 온도는 주변 온도(TA)가 미정이라 표 머리의 TJ −40~125°C 범위(VHI 최소)로 TA를 대신했다 — TJ는 TA보다 높으므로 엄밀한 대체가 아니다.
