# 데이터시트 모델 시험: TLV75533PDQNR (2026-12-15)

설계 `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` 7장 1번의 시험이다. 질문은 하나다: 데이터시트 표만으로 회로 증명에 쓸 만한 ngspice 모델이 나오는가.

- 대상: TLV75533PDQNR (TI, 500mA LDO, 3.3V 고정, 능동 방전, DQN X2SON-4)
- 데이터시트: SBVS320D (2017-11 초판, 2024-09 개정 D), PDF 51쪽
- 산출물: `shared/spice/TLV75533PDQNR/ds/` (`extract.yaml`, `model.lib`, `model.yaml`, `checks.yaml`, `checks/*.cir` 23개)
- 최종 결과(검토 반영 뒤):
  - `lint`: 정상.
  - `check`: **fail** — behavior 1/4 일치, input 24/26 일치, error 0.
  - `status`: **fail**.
- 새 검수 형식으로 다시 판정한 결과는 10장: `fail` — budget 분류만 fail(iq_max), rail·protection·startup은 limited, threshold는 input_only, pass 분류 없음.

"실행해 확인"은 도구나 ngspice를 실제로 돌린 결과이고, "읽음"은 PDF나 코드를 읽고 판단한 것이다. 독립 검토(검토 1회)를 받아 그래프 점을 다시 읽고, 항목 분류와 빠진 검수를 고쳤다. 바뀐 것은 9장에 모았다.

## 1. 추출

| 표 | 줄 수 | 쪽 |
|---|---|---|
| 핀 기능 (표 4-1) | 20 | 3 |
| 절대 최대 정격 (5.1) | 5 | 4 |
| 권장 동작 조건 (5.3) | 8 | 4 |
| 열 정보 (5.4) | 29 | 5 |
| 전기 특성 (5.5) | 61 | 5–6 |
| 합계 | 123 | |
| 그래프 곡선 (`curves`) | 7 | 8–11 |

- 전기 특성은 품번과 관계없이 표 전체를 옮겼다(다른 출력 전압의 드롭아웃 30줄 포함). 이 품번에 해당하지 않는 줄은 `conditions`에 그렇게 적었다.
- 옮기지 않은 것:
  - ESD 등급 표(5.2). 이번 범위의 다섯 표가 아니다.
  - 열 패드 줄. 칸이 숫자가 아니라 `Pad`/`—`다.
  - 출력 전압 절대 최대의 MAX 칸. `VIN + 0.3`이라 숫자가 아니어서 null로 두고 조건에 적었다.
- 그래프 7개는 모델과 검수가 쓰는 것만 옮겼다.
  - 그림 5-9·5-11: 켜짐.
  - 그림 5-13: 드롭아웃.
  - 그림 5-22: EN 문턱(상승·하강 두 곡선).
  - 그림 5-25: 방전 저항.
  - 그림 5-26: 폴드백.
- **그래프 읽는 방법**:
  - 첫 판은 그림을 렌더링해 눈으로 읽었다. 검토에서 그림 5-26의 점 일부가 25°C가 아닌 다른 온도 곡선에 붙었다는 지적을 받았다.
  - 다시 읽을 때는 PDF 안의 벡터 경로를 PyMuPDF `get_drawings()`로 색별로 꺼냈다. 축은 눈금 글자 위치를 격자선에 붙여 선형으로 맞췄다. 맞춤 잔차는 그림 5-26 기준 가로 0.06mA, 세로 0.0005V였다(실행해 확인). 읽기 도구는 `scripts/ds_curve.py`다(시험 `scripts/test_ds_curve.py`). `extract.yaml`의 각 곡선 `read:`에 축 상자, 선 색, 눈금 글자 → 격자선 위치를 적어 같은 점을 다시 낼 수 있다(검토 뒤 이 도구로 7개 곡선을 다시 돌려 같은 값이 나옴을 확인).
  - 남은 불확실도는 선 굵기 반(약 0.45pt)을 축 배율로 나눈 값이다(드롭아웃 ±0.75mV, 폴드백 ±2.1mA, EN ±1.1mV, 방전 ±2.3mV, 켜짐 시각 그림 5-11 ±5µs·그림 5-9 ±13µs).
- 걸린 시간(제어 세션 기록 기준): 첫 판(추출~커밋, 중간 중단 포함) 약 55분, 검토 반영 약 12분, 독립 PDF 대조 검토 약 12분, 최종 검토는 별도. 마지막 `lint → check → crosscheck → status` 실행은 약 10초였다(실행해 확인).
- 토큰·금액은 재지 않았다. 다음 시험에서는 게시판 실행으로 돌리면 `events.jsonl`의 `cost_usd`로 잴 수 있다.
- 설계 4.1의 Codex 독립 추출 대조는 이번 시험에서 하지 않았다(계획상 2번 단계). 대신 독립 검토자가 표 전체와 그래프를 PDF와 대조했고, 최종 검토자가 그림 5-9·5-11, TDLY·TRAMP, 새 검수 항목을 PDF 벡터로 다시 읽어 맞다고 확인했다.
- 쓴 비율(직접 셈):
  - 표 123줄 중 모델 파라미터가 참조한 줄은 15줄(12%)이다. 검수 기대값이 참조한 줄까지 합치면 16줄(13%)이다.
  - 데이터시트 그림은 캡션 `Figure N-M.` 기준 39개(핀 4개, 특성 그래프 5-1~5-26 26개, 응용 9개)다. 그중 6개(5-9, 5-11, 5-13, 5-22, 5-25, 5-26)에서 곡선 7개를 추출했다. 특성 그래프 기준으로는 26개 중 6개(23%)다. 모델 파라미터가 참조한 곡선은 4개(EN 문턱 2, 켜짐 2)이고, 나머지 3개는 검수 기대값에만 쓴다.

### 그래프 점: 내 첫 읽기, 다시 읽은 값, 검토자 읽기

| 그림·점 | 첫 읽기(눈) | 다시 읽음(벡터, 25°C) | 검토자(1200dpi 픽셀) |
|---|---|---|---|
| 5-26, VOUT 3.0V | 668mA | 667mA | 약 667mA |
| 5-26, 2.0V | 663mA | 658mA | 약 658mA |
| 5-26, 1.5V | 637mA | 626mA | 약 626mA |
| 5-26, 1.0V | 507mA | **466mA** | 약 465mA (455~473) |
| 5-26, 0.6V | 324mA | 315mA | 약 315mA |
| 5-26, 0V 근처 | 308mA | 303mA (0.05V) | 약 303mA |
| 5-13, 10mA | 27mV | 24.1mV | — |
| 5-13, 100mA | 37mV | 37.6mV | — |
| 5-13, 200mA | 60mV | 60.6mV | — |
| 5-13, 500mA | 148mV | 147.7mV (498.7mA) | — |
| 5-22 상승, 25°C | 702mV | 701.9mV | — |
| 5-22 하강, 25°C | 676mV | 675.9mV | — |
| 5-25, 5mA | 497mV | 496.8mV (4.99mA) | — |

- 첫 읽기의 5-26, 1.0V 507mA는 85°C(515mA)·125°C(518mA) 곡선 쪽이었다.
- 첫 읽기의 1.5V 637mA는 −40°C 곡선(638mA) 값이었다.
- 벡터로 읽은 다른 온도 곡선의 1.0V 값: −40°C 441, 0°C 450, 85°C 515, 125°C 518mA.

### 읽기가 불확실했던 곳
1. **출력 정확도**: "VOUT ≥ 1.0V, DQN package ±1.2%" 줄에는 온도 범위가 없다. 표 머리의 −40~125°C로 읽었지만 확실하지 않다. 그래서 모델은 패키지와 관계없는 "VOUT ≥ 1V ±1.5%" 줄(더 넓은 쪽)을 썼다.
2. **VLO**: 표 문구가 "EN pin low voltage (enabled)"이다. 핀 표와 6.3.2 설명으로 보아 꺼짐 문턱(MAX 0.3V)으로 읽었다.
3. **드롭아웃 측정 조건**: 표에 VIN이 없다. 검수에서는 VIN = VOUT(NOM) = 3.3V로 두었다.
4. **tSTR 550µs**: 시작·끝 기준이 없다(3장 tstr_typ).
5. **그림 5-26 세로축**: 단위가 "mV"로 인쇄되어 있으나 눈금으로 보아 V다.
6. **그림 5-25·5-26의 VIN**: 그림에 적혀 있지 않다. 5.6절 머리 조건(VOUT(NOM)+0.5V = 3.8V)으로 읽었지만 확실하지 않다.
7. **폴드백 문턱**: 본문 6.3.3(13쪽)의 원문은 "brick wall until the output voltage is less than 0.4V × VOUT(NOM)"이다. 'V'를 빼고 배수 0.4로 읽었다(0.4×3.3V = 1.32V). 그림 5-26의 25°C 곡선이 1.5V에서 626mA, 1.32V에서 596mA로 급히 꺾이는 것이 이 읽기를 뒷받침한다.

## 2. 모델이 담은 것 / 담지 못한 것

담은 것 (파라미터 16개, 각각 최소·전형·최대를 따로 고를 수 있음):

| 동작 | 파라미터 | 출처 |
|---|---|---|
| 출력 전압·정확도 | VOUT_NOM 3.3V, VOUT_ACC ±1.5% | 표 8-1 품번 규칙(derive), 전기 특성 5쪽 |
| 드롭아웃 | RDO typ 0.3Ω, max 0.476Ω | VDO 150/238mV ÷ 0.5A (derive) |
| 부하 레귤레이션 | ROUT 0.036V/A | 전기 특성 5쪽 (DQN) |
| 전류 제한·폴드백 | ICL 0.56/0.72/0.865A, ISC 0.355A, VFB_KNEE 0.4 | 전기 특성 5쪽, 본문 6.3.3(derive) |
| 대기·셧다운 전류 | IQ 14/25/40µA, ISHDN 0.1/1µA | 전기 특성 5쪽 |
| EN 문턱·히스테리시스 | VEN_ON 0.702V(max 1.0V), VEN_OFF 0.676V(min 0.3V) | 그림 5-22(typ) + VHI/VLO(한계) |
| UVLO | VUVLO 1.21/1.3/1.44V, 히스테리시스 40mV | 전기 특성 6쪽 |
| 켜짐 지연·상승 | TDLY 0.206ms, TRAMP 0.313ms (0→100% 선형) | 그림 5-9·5-11 (derive) |
| 능동 방전 | RPD 120Ω | 전기 특성 6쪽 |

**켜짐 모양을 바꾼 이유**:
- 첫 판은 표 tSTR 550µs를 "0부터 550µs 선형 상승"(6V/ms)으로 넣었다. 이것은 정의 없는 숫자에 모양을 가정한 것이었다.
- 그림 5-11(EN 켜기, VIN 5V, IOUT 100mA)과 그림 5-9(VIN=VEN 켜기)를 벡터로 읽었다(실행해 확인).
  - 지연: EN(또는 VIN) 2.5V에서 VOUT 0.1V까지 0.2185ms / 0.1939ms.
  - 상승: 10→90% 0.2507ms / 0.2505ms, 기울기 약 10.5V/ms.
  - 시각 불확실도(선 굵기 0.91pt의 반 ÷ 축 배율): 그림 5-11 약 ±5µs(85.5pt/ms), 그림 5-9 약 ±13µs(34.3pt/ms).
  - 지연은 VOUT 0.1V 도달 시각으로 쟀다. 모델은 TDLY에 0V에서 오르기 시작하므로 모델의 0.1V 도달은 0.1/3.3×TRAMP ≈ 9.5µs 늦다(limits에 적음).
- 그래서 지연 0.206ms + 상승 0.313ms로 바꿨다. 두 값은 추출한 곡선 줄(`startup_en_25c`, `startup_vin_25c`)에서 derive로 온다.
- 표 tSTR 550µs는 모델에 넣지 않고 검수 항목의 기대값으로만 쓴다.
- 돌입 전류는 COUT×dV/dt = 1µF × 10.5V/ms = **약 10.5mA**(부하 전류 별도)가 된다. 첫 판의 6mA보다 크다. 이 값은 25°C 그림 두 개의 한 조건씩에서 나왔다.

담지 못한 것 (`model.yaml`의 `limits` 13개):
- 저전류 드롭아웃
- 폴드백 곡선 모양
- 열 차단·접합 온도
- PSRR·잡음·과도 응답
- 라인 레귤레이션
- 접지 전류의 부하 의존
- EN 핀 전류
- 역전류
- 낮은 VIN에서 방전 스위치
- 켜짐 끝의 둥근 모양(그림은 90% 위에서 늦어져 3.25V까지 EN 뒤 약 0.59ms, 모델은 직선으로 0.52ms에 끝남)과 온도·VIN·COUT 의존
- 보조값 누설 55nA
- 켜짐 지연 측정 기준 차이(0.1V 도달, 약 9.5µs)
- 정전류 부하 기동 실패(모델도 그렇게 동작함)

### 본문 숫자 목록 (lint가 보지 않는 곳)
`model.lib` 본문에 직접 쓴 숫자는 다음뿐이다. 모두 파일 머리 주석에 적었다.
- 0과 1.
- 히스테리시스 가운데를 구하는 `/2` 세 곳(SWEN vt·vh, SWUV vt·vh).
- 아래 보조값.

| 표시 | 값 | 이유 |
|---|---|---|
| 보조1 | 스위치 ron=1, roff=1e12 | EN·UVLO 논리 신호 enx를 0/1로 만듦 |
| 보조2 | RENX 1e6 | enx 노드 기준 저항. 켜짐 0.999998, 꺼짐 1e-6. 부작용: 켜짐에서 방전 경로로 약 55nA가 새어 IN 전류가 IQ보다 약 0.06µA 큼 |
| 보조3 | BTM 추종 컨덕턴스 1e6 | 켜짐 타이머가 목표를 약 1µs 시정수로 따라감 |
| 보조4 | RLEAK 1e9 | OUT 누설. 무부하 DC에서 패스 전류가 0 꺾임점에 걸려 행렬이 특이해지는 것을 막음 |
| 보조5 | RTM 1e6 | 타이머 노드의 DC 경로. 기울기 0인 가지에서 행렬이 특이해지는 것을 막음 |
| 보조6 | 역방향 기울기 1e-6 | 패스 전류 max(x, x·1e-6). 0 꺾임점의 기울기 0을 없앰 |

보조4~6은 첫 시험에서 DC 해석이 수렴하지 않아 넣었다(4장 결함 a). 이 수정 동안 기대값과 허용 오차는 바꾸지 않았다.

보조2 누설의 영향(실행해 확인):
- `iq_max`는 40.058µA로, 기대 40µA를 1% 허용 오차(+0.4µA) 안에서 넘어 통과했다. 허용 오차에 기대어 통과한 것이다.
- `iq_min`도 14.058µA로 누설만큼 위로 치우쳤다.
- `en_off_ge_vlo`는 0.29995V로 0.3V보다 0.05mV 작다. 램프 0.1V/ms를 5µs 간격으로 나눠 생기는 측정 오차이며, 1% 허용 오차 안에서 통과했다.

## 3. 검수 결과 (실행해 확인)

허용 오차는 첫 실행 전에 정했다: 표 값 eq 2%, 표 한계 le/ge 1%, 그래프 점 10%. 예외: `en_on_graph`·`en_off_graph`는 첫 판에서 2%로 두었던 것을 검토 뒤 규칙(그래프 10%)에 맞췄다(9장).

| 항목 | 종류 | 코너 | 기대 | 측정 | 차이 | 판정 |
|---|---|---|---|---|---|---|
| acc_min | input | VOUT_ACC min | ≥ −1.5% | −1.5014% | | match (허용 오차 안) |
| acc_max | input | VOUT_ACC max | ≤ 1.5% | 1.4986% | | match |
| vdo_500_typ | input | typ | 150mV | 150.0mV | 0% | match |
| vdo_500_max | input | RDO max | ≤ 238mV | 238.001mV | | match (허용 오차 안) |
| vdo_200_graph | behavior·graph | typ | 60.6mV | 60.0mV | −1.0% | match |
| vdo_100_graph | behavior·graph | typ | 37.6mV | 30.0mV | −20.2% | **mismatch** |
| icl_typ | input | typ | 720mA | 720.0mA | 0% | match |
| icl_min | input | ICL min | ≥ 560mA | 559.999mA | | match (허용 오차 안) |
| icl_max_rdo_max | input | ICL max + RDO max | 865mA | 865.0mA | 0% | match |
| icl_graph_3v0 | input·graph | typ | 667mA | 720.0mA | +7.9% | match |
| isc_typ | input | typ | 355mA | 355.0mA | 0% | match |
| isc_graph | input·graph | typ | 303mA | 355.0mA | +17.2% | **mismatch** |
| foldback_1v_graph | behavior·graph | typ | 466mA | 631.5mA | +35.5% | **mismatch** |
| iq_typ | input | typ | 25µA | 25.06µA | +0.2% | match |
| iq_min | input | IQ min | ≥ 14µA | 14.06µA | | match |
| iq_max | input | IQ max | ≤ 40µA | 40.06µA | | match (허용 오차 안) |
| ishdn_typ | input | typ | 0.1µA | 0.1000µA | 0% | match |
| ishdn_max | input | ISHDN max | ≤ 1µA | 1.00002µA | | match (허용 오차 안) |
| en_on_le_vhi | input | VEN_ON max | ≤ 1.0V | 0.99984V | | match |
| en_on_graph | input·graph | typ | 0.7019V | 0.70184V | 0% | match |
| en_off_ge_vlo | input | VEN_OFF min | ≥ 0.3V | 0.29995V | | match (허용 오차 안) |
| en_off_graph | input·graph | typ | 0.6759V | 0.67595V | 0% | match |
| uvlo_min | input | VUVLO min | ≥ 1.21V | 1.20984V | | match (허용 오차 안) |
| uvlo_max | input | VUVLO max | ≤ 1.44V | 1.43984V | | match |
| uvlo_hyst_typ | input | typ | 40mV | 39.97mV | −0.1% | match |
| uvlo_typ | input | typ | 1.3V | 1.29984V | 0% | match |
| tstr_typ | behavior | typ | 550µs | 515.9µs | −6.2% | **mismatch** |
| rpd_tau | input | typ | 120Ω | 119.96Ω | 0% | match |
| rpd_graph_5mA | input·graph | typ | 496.8mV | 600.0mV | +20.8% | **mismatch** |
| loadreg_typ | input | typ | 0.036V/A | 0.0360V/A | 0% | match |

"허용 오차 안"은 한계를 아주 조금 넘었지만 le/ge 1% 허용으로 통과한 항목이다(7개: acc_min, vdo_500_max, icl_min, iq_max, ishdn_max, en_off_ge_vlo, uvlo_min). 코너 = 한계인 le/ge 항목은 측정이 한계 바로 위아래에 놓이므로, 수치 오차(측정 시간 간격, 보조값 누설)만으로 경계를 넘는다. iq_max만 누설 55nA로 0.06µA를 넘고, 나머지는 0.01% 아래다.

개수: 30개 = behavior 4(그래프 3 + tstr 1) + input 26(그래프 5 포함). error 0.

어긋난 5개의 원인:
- **vdo_100_graph — 모델 한계**: 드롭아웃을 저항 하나로 두었다. 그림 5-13은 10mA에서도 24mV라 저전류에 저항으로 표현되지 않는 오프셋이 있다.
- **foldback_1v_graph — 모델 한계**: 본문은 폴드백이 0.4×VOUT(NOM) 아래에서 시작한다고만 하고 모양을 주지 않는다. 모델은 ISC까지 직선으로 두었다. 그림의 25°C 곡선은 1.0V에서 466mA로 직선(631mA)보다 훨씬 낮다.
- **tstr_typ — 정의 없음**: 모델의 켜짐은 그림에서 온 지연+상승이다. EN 0.5V부터 VOUT 99%까지 515.9µs로, 표 550µs와 6.2% 다르다. 그림 자체도 EN 뒤 3.25V(98.5%)까지 약 0.59ms다. 모델은 그림의 끝부분을 직선으로 줄였으므로 모델 한계가 일부 섞였다. tSTR의 정의가 없어 어느 쪽이 맞는지 판정할 수 없다.
- **isc_graph — 데이터시트 안의 실제 불일치**: 표 ISC 355mA(VOUT = 0V)와 그림 5-26 25°C 0.05V에서 303mA가 같은 양을 가리킨다. 그림의 VIN이 적혀 있지 않지만, 표 머리 조건(VIN = 3.8V)과 그림 머리 조건이 같은 값이다.
- **rpd_graph_5mA — 조건이 달라 모순이라 단정할 수 없음**: 표 RPULLDOWN 120Ω은 VIN = 5.5V 조건이다. 그림 5-25(약 99Ω)에는 VIN이 적혀 있지 않다. 방전 스위치 저항은 VIN에 따라 달라질 수 있으므로 두 값이 모순이라고 할 수 없다.

같은 성질로 **ICL**(표 720mA, 그림 5-26 25°C 2.97~3.0V에서 667mA, 7.9%)도 실제 불일치다. 다만 그래프 허용 10% 안이라 통과했다.

지금 도구는 데이터시트 안의 불일치를 "모델이 틀림"과 구분하지 못하고 같은 `mismatch`로 낸다.

명령과 출력:
```
python scripts/spice_model.py lint shared/spice/TLV75533PDQNR/ds        → 정상 (종료 0)
python scripts/spice_model.py check shared/spice/TLV75533PDQNR/ds --work <scratch>/t4/tlv_check   → 종료 1, behavior {total 4, match 1}, input {total 26, match 24}, problems []
python scripts/spice_model.py crosscheck shared/spice/TLV75533PDQNR/ds --work <scratch>/t4/tlv_cross → 종료 0 (아래 표)
python scripts/spice_model.py status shared/spice/TLV75533PDQNR/ds      → fail (종료 1)
```

## 4. 도구 결함과 형식의 빈칸 ((a)는 `f9c5c94`에서 고쳐짐, 나머지는 고치지 않음)

**(a) DC 수렴 실패 뒤의 값이 `error`가 아니라 `match`/`mismatch`로 판정되었다.**
ngspice 47은 `op`가 수렴하지 못하면 "transient op"로 넘어가 값을 낸다. 그 값은 정상 상태가 아니다. 첫 시험의 `iq_typ` 로그(실행해 확인):
```
Note: Starting dynamic gmin stepping
Warning: Dynamic gmin stepping failed
Note: Starting true gmin stepping
Warning: True gmin stepping failed
Note: Starting source stepping
Warning: source stepping failed
Note: Transient op started
Note: Transient op finished successfully
...
iq = 6.024785e-03
```
- 당시 `spice_run.LOG_ERR`(`error|singular matrix|timestep too small|no such|unknown subckt`)가 이 로그를 잡지 않았다. 그래서 도구는 이것을 `mismatch`(측정 6.02mA, 기대 25µA)로 냈다.
- 재현 방법: `model.lib`의 패스 소자를 `BPASS IN OUT I=V(enx,GND)*max(0,min(...))` 한 줄로 되돌리고, `RLEAK`·소프트 스타트 DC 경로를 빼면 같은 로그가 나온다.
- 이 작업 중 다른 작업에서 `f9c5c94 spice_model check: DC 수렴 실패 뒤 값은 error`가 들어왔다. 최종 검토 뒤 판정 문구를 줄 머리의 `Warning: source stepping failed` / `Note: Transient op started`로 좁혔다. 전에는 제목 줄(`Circuit: * …`)에 "transient op"가 들어간 deck이나 동적 gmin만 실패하고 다음 단계가 성공한 실행도 error가 되었다(시험 추가, 실행해 확인). 최종 교차 확인에서는 공식 모델의 `isc_typ`가 "DC 수렴 실패(로그: Warning: source stepping failed)"로 error가 되었다(실행해 확인).
- 첫 교차 확인에서는 같은 공식 모델 실행이 355mA로 받아들여졌다. 그 값은 수렴 실패 뒤의 값이었다.
- 데이터시트 모델의 최종 검수에는 수렴 경고가 없다.

**(b) le/ge 한쪽 비교가 고장 난 모델을 통과시킨다.**
- 수렴 실패 상태(중간 판)에서 `acc_max`는 측정 −98.15%(VOUT 약 0.06V, 출력이 켜지지 않음)였다. `le 1.5%`이므로 판정은 **match**였다. 같은 실행에서 `acc_min`은 −98.21%로 `mismatch`였다.
- 재현 방법: (a)의 첫 판에서 소프트 스타트 줄만 `min(V(enx)/TSTR,(V(enx)-V(ss))*1e6)`로 바꾼 판으로 check를 실행하면 `acc = -9.81545e+01`, 판정 `match`가 나온다.
- 지금 검수의 le/ge 항목(icl_min, iq_min/max, uvlo_min/max, ishdn_max, en_on_le_vhi, en_off_ge_vlo, vdo_500_max, acc_min/max)은 모두 이 약점을 가진다.
- 제안: le/ge 항목에도 반대쪽 한계(같은 줄의 다른 칸)를 함께 두거나, 측정값이 "동작했다"는 조건을 따로 검사한다.

**(c) 형식의 빈칸 — 계산된 기대값을 담을 수 없다.**
- 검토에서 요청한 최악 코너 behavior를 만들지 못했다. 출력 정확도 최소 + 드롭아웃 최대, 입력 최소·부하 최대일 때 출력이 식대로 나오는지 보는 항목이다.
- 기대값은 추출 줄에서 계산된다. 예: VIN = VOUT(NOM)+VDO(max) = 3.538V, IOUT = 500mA에서 VOUT = min(VOUT_NOM×(1+ACC_min) − ROUT×IOUT, VIN − RDO_max×IOUT) = min(3.3×0.985 − 0.036×0.5, 3.538 − 0.238) = min(3.2325, 3.300) = **3.2325V**. 사용한 줄은 `vout_acc_1v`, `loadreg_dqn`, `vdo_125_3v3`이다.
- 그러나 `expect`는 표 한 줄의 한 칸(`{row, col}`)이나 graph 항목의 `value`만 받는다. 이 값을 담을 형식이 없어 항목을 만들지 않았다(`checks.yaml` 머리 주석에 같은 계산을 적음).
- 여러 값이 얽힌 동작이 behavior의 본체인데, 그 기대값은 대개 계산된 값이다. 따라서 이 빈칸은 behavior 항목을 만드는 데 직접 막힌다.

## 5. 교차 확인 (실행해 확인, 데이터시트 모델은 모든 파라미터 typ)

| 항목 | 데이터시트 모델 | 공식 모델 | 차이 % | 데이터시트와 맞는 쪽 |
|---|---|---|---|---|
| acc_min (오차 %) | −0.0014 | +0.432 | −100.3 | 둘 다 ±1.5% 안. 기준이 0에 가까워 %가 의미 없음 |
| vdo_500_typ | 150.0mV | 161.4mV | −7.0 | 둘 다 표 typ 150 / max 215 안 |
| vdo_200_graph | 60.0mV | 138.3mV | −56.6 | 데이터시트 모델 (그림 60.6mV) |
| vdo_100_graph | 30.0mV | 130.5mV | −77.0 | 그림 37.6mV. 데이터시트 모델이 더 가까움 |
| icl_typ | 720.0mA | 720.0mA | 0.0 | 같음 (표) |
| icl_graph_3v0 | 720.0mA | 720.0mA | 0.0 | 둘 다 표 typ. 그림 667mA와 7.9% |
| isc_typ | 355.0mA | (error) | — | 공식 모델 DC 수렴 실패 — 첫 교차 확인에서는 355mA로 받아들여졌던 값 |
| foldback_1v_graph | 631.5mA | 720.0mA | −12.3 | 그림 466mA. 둘 다 다름 |
| iq_typ | 25.06µA | 1.73µA | +1352 | 데이터시트 모델 (표 typ 25, min 14µA). 공식 모델은 표 min보다 작음 |
| ishdn_typ | 0.100µA | 0.496µA | −79.8 | 둘 다 표 max 1µA 안 |
| en_on_graph | 0.702V | 0.900V | −22.0 | 데이터시트 모델 (그림 0.702V). 공식 모델도 표 한계 1V 안 |
| en_off_graph | 0.676V | (측정 실패) | — | 공식 모델 IQ가 10µA보다 작아 전류 문턱 측정이 성립하지 않음 |
| uvlo_typ | 1.2998V | 0.0509V | (무의미) | 같은 이유로 측정 방법이 공식 모델에서 깨짐. 출력 파형으로 따로 보면 공식 모델도 VIN 1.2999V에서 출력이 오름 → 둘 다 표 1.3V와 맞음 |
| tstr_typ | 515.9µs | 42.3µs | +1120 | 데이터시트 모델이 그림 5-9·5-11에 가까움. 공식 모델은 90%까지 6.8µs, 99%까지 42.7µs |
| rpd_tau | 119.96Ω | 120.45Ω | −0.4 | 같음 (표) |
| rpd_graph_5mA | 600.0mV | 600.0mV | 0.0 | 둘 다 표 120Ω. 그림(조건 불명) 497mV와 다름 |
| loadreg_typ | 0.0360 | 0.0410 | −12.2 | 데이터시트 모델 (표 0.036) |

해석:
- 공식 모델은 전류 제한·방전 저항·UVLO에서 표와 맞는다.
- 공식 모델은 다음 세 가지에서 데이터시트와 다르다. 공식 모델의 머리 주석은 2018년 "Transient" 모델이고, 이 값들을 표·그림에 맞추지 않은 것으로 보인다(읽음).
  - 대기 전류: 1.7µA (표 25µA, 표 min 14µA보다도 작음).
  - 켜짐 시간: 약 43µs (그림 약 0.5ms).
  - EN 상승 문턱: 0.90V (그림 0.70V).
- 설계 5.3대로 "판정이 갈리면 통과가 아님"을 적용하면, 대기 전류·켜짐이 낀 항목은 공식 모델 쪽이 데이터시트와 어긋나 늘 갈린다.
- 전류 문턱 10µA로 EN·UVLO를 재는 방법은 대기 전류가 10µA보다 작은 모델에서 깨진다. 측정 회로가 모델의 특정 값에 기대고 있었다.

## 6. 직접 대조 12줄 (전기 특성 10줄 + 다른 표 2줄, PDF 쪽을 다시 그림으로 렌더링해 읽음)

| # | id | 표 | 쪽 | extract 값 | PDF 값 | 조건·단위 | 결과 |
|---|---|---|---|---|---|---|---|
| 1 | vdo_85_3v3 | electrical | 6 | typ 150, max 215 mV | 150 / 215 | IOUT=500mA, −40~85°C, 3.3V≤VOUT<5.0V, mV | 일치 |
| 2 | vdo_125_3v3 | electrical | 6 | max 238 mV | 238 | −40~125°C, mV | 일치 |
| 3 | icl_hi | electrical | 5 | 560/720/865 mA | 560/720/865 | VIN=VOUT+VDO(MAX)+0.25V, VOUT=0.9×VOUT, mA | 일치 |
| 4 | isc | electrical | 5 | typ 355 mA | 355 | VOUT=0V, mA | 일치 |
| 5 | ignd_25 | electrical | 5 | 14/25/31 µA | 14/25/31 | TJ=25°C, IOUT=0mA, µA | 일치 |
| 6 | ishdn | electrical | 5 | typ 0.1, max 1 µA | 0.1 / 1 | VEN≤0.4V, 1.4V≤VIN≤5.5V, µA | 일치 |
| 7 | loadreg_dqn | electrical | 5 | typ 0.036 V/A | 0.036 | 0.1mA≤IOUT≤500mA, DQN, V/A | 일치 |
| 8 | uvlo | electrical | 6 | 1.21/1.3/1.44 V | 1.21/1.3/1.44 | VIN rising, V | 일치 |
| 9 | rpd | electrical | 6 | typ 120 Ω | 120 | VIN=5.5V, Ω | 일치 |
| 10 | vhi | electrical | 6 | min 1 V | 1 (MIN 칸) | 조건 없음, V | 일치 |
| 11 | vin_absmax | abs_max | 4 | −0.3 / 6.0 V | −0.3 / 6.0 | V | 일치 |
| 12 | pin_out_dqn | pin | 3 | 1 | 1 | DQN 열 | 일치 (같은 대조에서 열 패드 주석 오류를 발견해 고침) |

독립 검토자도 PDF와 대조해 표 값 추출이 모두 일치한다고 확인했다.

## 7. 판단

### 설계 5.2의 아홉 분류 중 이 모델로 판정할 수 있는 것

| 분류 | 판정 | 이유 |
|---|---|---|
| 정격 | 일부 가능 | 절대 최대·권장 조건은 추출되어 한계값 출처로 쓸 수 있다. 모델은 정격 위반을 스스로 알리지 않고, 역전류는 모델에 없다 |
| 레일 | 가능(표 범위 안) | 출력 정확도·드롭아웃(500mA 최대)·부하 레귤레이션이 코너별로 들어 있다. 저전류(<200mA) 드롭아웃은 그림보다 작게 나와 낙관적이다. 최악 코너 항목은 형식 빈칸(4장 c) 때문에 검수로 확인하지 못했다 |
| 전원 투입 | 약함 | UVLO·EN 문턱·히스테리시스는 표 한계로 판정 가능하다. 켜짐 지연·기울기는 25°C 그림 두 개의 한 조건씩에서 왔다. 돌입 전류(약 10.5mA + 부하)는 그 조건 밖에서 근거가 없다 |
| 문턱 | 가능 | EN 문턱 한계(≤1V 켜짐, ≥0.3V 꺼짐)를 코너로 돌릴 수 있다 |
| 보호 | 일부 | 전류 제한 값은 가능하다. 폴드백 모양이 그림과 36% 다르고, 열 차단이 없어 단락 지속은 판정하지 못한다 |
| 설정값 | 해당 없음 | 고정 출력 LDO라 저항으로 정하는 값이 없다 |
| 전류 예산 | 가능(대기·셧다운) | IQ·ISHDN 코너가 있다. 부하에 따른 접지 전류 증가는 없다 |
| 전력 | 불가(시뮬레이션) | 열 모델이 없다. (VIN−VOUT)×IOUT과 RθJA로 손 계산하는 대체 근거만 가능하다 |
| 신호 | 해당 없음 / 불가 | PSRR·잡음·과도 응답이 없다 |

### 과도 항목을 믿을 수 있는 정도
낮다.
- 표에는 정의 없는 tSTR 550µs 하나뿐이다.
- 켜짐 모양은 그림 두 개(25°C, 각각 한 조건)에서 읽은 지연과 기울기다. 온도·VIN·COUT·부하에 따른 변화는 데이터가 없다.
- 표 tSTR과 그림에서 온 모델은 6.2% 다르다. tSTR의 정의가 없어 이 차이가 틀린 것인지 알 수 없다.
- 공식 모델은 같은 회로에서 약 43µs로 올라와, 데이터시트 그림과 10배 넘게 다르다.
- 부하 과도·라인 과도는 아예 없다. 조절 소자가 즉시 응답한다.

설계 9장의 첫 질문에 대한 이번 답: 돌입 전류·투입 순서는 그림이 있는 조건에서만 근거가 있고, 그 밖은 대체 근거(5.4)로 돌려야 한다.

### 부품 하나에 드는 일의 양
- 표 123줄과 곡선 7개를 옮겼다. 그래프는 처음에 눈으로 읽어 오류가 났고, 벡터 경로로 다시 읽었다. 벡터가 없는 그림(스캔·래스터)이면 이 방법은 쓸 수 없다.
- 모델 16개 파라미터, 검수 회로 12개(+공식 11개), 항목 30개를 만들었다.
- 시간이 가장 많이 든 곳은 ngspice DC 수렴 디버깅(min/max 꺾임점, 스위치, 켜짐 타이머 노드)과 검토 반영이었다. 정확한 시간은 재지 않았다.

### 사실대로 정리한 것
1. **표의 줄은 거의 모두 input이 된다.**
   - 표의 줄 하나는 조건 하나에 값 하나다. 그래서 그 값을 파라미터로 넣고 같은 조건으로 재면 넣은 값이 나온다. 30개 중 26개가 input이다.
   - behavior 4개 중 3개는 그래프 점이다.
   - 나머지 1개(tstr_typ)도 그래프에서 만든 모델을 정의 없는 표 숫자에 대는 것이다.
   - 첫 판에서 behavior로 둔 icl_max_rdo_max는 시험 VIN에서 드롭아웃 항이 걸리지 않아 ICL max가 그대로 나오는 input이었다(검토 지적).
   - 여러 값이 얽힌 진짜 behavior(최악 코너 출력 전압)는 기대값이 계산값이라 지금 형식으로 만들 수 없었다.
   - "behavior가 검수의 본체"라는 설계의 전제는 이 부품에서 그래프와 형식 확장 없이는 성립하지 않는다.
2. **데이터시트 안에서 같은 조건의 표와 그래프가 어긋난다.**
   - ISC: 표 355 대 그림 303mA, 17%.
   - ICL: 표 720 대 그림 667mA, 7.9%.
   - 방전 저항: 표 120Ω(VIN 5.5V) 대 그림 약 99Ω. 그림에 VIN이 없어 모순이라 단정할 수 없다.
   - 지금 도구는 이런 불일치를 "모델이 틀림"과 구분하지 못하고 둘 다 `mismatch`로 낸다.
3. **표 밖에서 온 값은 `derive`로만 담기고 lint가 대조하지 못한다.**
   - 해당 값: 3.3V(표 8-1 품번 규칙), 폴드백 시작 0.4배(본문 6.3.3), 켜짐 지연·상승(그림), 단위 변환(mA→A, µA→A, %→비율, mV→V).
   - 16개 중 13개 파라미터가 `derive`다. lint가 값을 대조한 것은 ROUT·VUVLO·RPD 3개뿐이다.
4. **공식 모델은 기준이 되지 못한다.** 대기 전류·켜짐 시간·EN 문턱이 데이터시트와 크게 다르다.

### 설계를 바꿔야 할 점 (제안)
1. **추출 출처 종류를 넓힌다**: `table`에 `text`(본문 문장)와 `ordering`(품번 규칙)을 더해, 표 밖 값도 쪽 번호와 함께 `extract`에 들게 한다.
2. **`model.yaml` 파라미터에 단위 배율(`scale`)을 둔다**: 단위 변환만 하는 값은 `derive` 없이 lint가 대조하게 한다. 곡선 점을 쓰는 파라미터는 "곡선 id와 점 번호, 계산식"을 기계가 다시 계산할 수 있는 형식으로 둔다.
3. **계산된 기대값을 허용한다**: `expect: {formula: "...", rows: [...]}`처럼 추출 줄과 파라미터 코너로 계산한 기대값을 쓸 수 있어야 진짜 behavior(최악 코너)를 만들 수 있다.
4. **"표와 그래프 일치" 단계를 모델 검수 전에 둔다**: 같은 양을 같은 조건에서 표와 그래프가 둘 다 주면 차이를 따로 기록한다. 허용보다 크면 그 그래프 점은 모델 판정에서 빼고 "데이터시트 내부 불일치"로 보고한다. 조건이 다르거나 불명이면(방전 저항) 그렇다고 적는다.
5. **통과 기준을 다시 정한다**: 전부 match만 통과로 두면 limits에 적은 동작의 그래프 항목 하나로 모델 전체를 못 쓴다. 항목마다 "어긋나면 막히는 증명 분류"를 적고, status를 분류별로 내는 방식을 검토한다.
6. **le/ge 항목을 양쪽으로 묶는다**: 4장 (b).
7. **교차 확인 규칙을 다시 정한다**: 공식 모델이 데이터시트와 다를 때는 "판정이 갈림"이 아니라 공식 모델 쪽 불일치로 기록한다.
8. **측정 회로가 모델 값에 기대지 않게 한다**: EN·UVLO는 IN 전류가 아니라 출력 전압으로 잰다.
9. **필수 항목 규칙을 둔다**: 지금 도구에서는 `checks.yaml`에서 어긋난 항목을 지우기만 하면 흔적 없이 `pass`가 된다. 최종 검토자가 복사본에서 확인했다(어긋난 5개를 지우면 behavior 1/1로 pass). min/max가 있는 파라미터마다 코너 항목, 모델이나 검수가 쓴 곡선마다 점 항목을 필수로 하고, 제외는 사유와 함께 해시 대상에 기록해야 한다.
10. **실패를 성격별로 나눈다**: 결과 종류를 `mismatch` 하나가 아니라 "데이터시트 내부 불일치"(isc_graph), "정의 없는 규격"(tstr_typ), "밝힌 한계"(vdo_100_graph, foldback_1v_graph — limits에 적은 동작), "조건 불명"(rpd_graph_5mA)으로 나눈다. status도 설계 5.2의 분류(정격, 레일, 전원 투입, 문턱, 보호, 전류 예산 …)별로 내어, 레일·문턱이 pass면 그 분류의 증명에는 쓸 수 있게 한다.
11. **그래프는 벡터 경로로 읽는다**: 눈으로 읽은 점은 다른 온도 곡선에 붙는 실수가 났다. 벡터가 없는 PDF는 색별 픽셀 읽기로 대신하고, 두 방법 모두 불확실도를 적는다.

결론: 표만으로 만든 모델은 정상 상태의 "레일·문턱·전류 예산" 판정에 쓸 만하다. 이번 검수에서 바로 쓸 수 있는 것은 그 범위다. 과도·열·보호 동작은 그래프나 대체 근거 없이는 증명하지 못한다. 검수 통과 표시까지 가려면 위 1~5, 9, 10의 형식·규칙 변경이 먼저 필요하다. 이 제안들은 적기만 했고 구현하지 않았다.

## 8. 첫 판 결과 (기록)
- 첫 판 check: behavior 2/4, input 20/22, error 0, fail. 커밋 `c85ba9a`.
- 그 판의 behavior 2 일치 중 icl_max_rdo_max는 input이었고, vdo_200_graph만 진짜 그래프 behavior 일치였다.

## 9. 검토 반영으로 바뀐 것 (전·후)
| 무엇 | 전 | 후 | 이유 |
|---|---|---|---|
| foldback_1v_graph 기대 | 507mA | 466mA | 85·125°C 곡선을 읽었음. 벡터로 다시 읽음 |
| isc_graph 기대 | 308mA | 303mA | 다시 읽음 |
| icl_graph_3v0 기대 | 668mA | 667mA | 다시 읽음 |
| vdo_100/200_graph 기대 | 37 / 60mV | 37.6 / 60.6mV | 다시 읽음 |
| rpd_graph_5mA 기대 | 497mV | 496.8mV | 다시 읽음 |
| en_on/off_graph 기대·허용 | 0.702/0.676V, 2% | 0.7019/0.6759V, 10% | 다시 읽음, 그래프 규칙(10%)에 맞춤 |
| icl_max_rdo_max 종류 | behavior | input | 드롭아웃 항이 걸리지 않음 |
| tstr_typ 종류 | input | behavior | 모델이 tSTR 대신 그림의 지연+상승을 씀 |
| 켜짐 모델 | TSTR 550µs 선형(0→1) | TDLY 0.206ms + TRAMP 0.313ms | 그림 5-9·5-11 |
| 더한 항목 | — | uvlo_min, uvlo_max, uvlo_hyst_typ, iq_min | 빠진 코너·하강 문턱 |
| 만들지 못한 항목 | — | 최악 코너 behavior | 형식 빈칸 4장 (c) |
| 방전 저항 서술 | "표와 그래프가 어긋남" | "조건이 달라 모순이라 단정할 수 없음" | 그림에 VIN 없음 |

## 10. 새 검수 형식으로 다시 판정 (2026-12-15, 실행해 확인)

계획 `.superpowers/sdd/2026-12-15-ds-check-format/` 작업 2다. 작업 1(`70c5e76`)에서 넓힌 `checks.yaml` 형식(증명 분류, 계산된 기대값, 미리 선언하는 불일치 성격, 필수 항목 규칙, le/ge 양쪽 범위)으로 같은 모델을 옮기고 다시 돌렸다. **모델 값(`model.lib`, `model.yaml` params, `extract.yaml`)은 바꾸지 않았다.** `model.yaml`에서 바뀐 것은 `limits`를 `{id, text}`로 바꾼 것과 새 한계 하나, 그리고 도구가 다시 쓴 `check` 기록뿐이다.

### 10.1 실행 전에 정한 것
아래는 첫 `check` 실행 전에 정해 작업 보고(`task-2-report.md` 1장)에 먼저 적었다. 실행 뒤에 바꾼 것은 없다.

- **class**: 출력 정확도·드롭아웃·부하 레귤레이션·최악 코너 → `rail`(8개), EN·UVLO 문턱 → `threshold`(8개), 전류 제한·단락·폴드백 → `protection`(7개), 켜짐·방전 → `startup`(4개), 접지·셧다운 전류 → `budget`(5개). 능동 방전(`rpd_tau`, `rpd_graph_5mA`)은 꺼질 때의 동작이라 켜짐과 같지 않다. 그래도 투입·차단 순서를 보는 분류가 `startup`뿐이라 그곳에 두었다.
- **band_pct**: le/ge 항목 11개(acc_min, acc_max, vdo_500_max, icl_min, iq_min, iq_max, ishdn_max, en_on_le_vhi, en_off_ge_vlo, uvlo_min, uvlo_max)는 모두 코너 값이 기대 칸 값과 같다(코너가 한계를 그대로 냄). 그래서 모두 `band_pct: 1`이다. 표의 min~max 폭으로 계산해야 하는 항목은 없었다.
- **그래프 항목 8개**는 `expect: {curve, value}`로 바꿨다. 값은 그대로다. en_on_graph·en_off_graph만 곡선 단위(mV)에 맞춰 `value: 701.9`/`675.9`, `scale: 0.001`로 적었다. 비교되는 기대값(0.7019V/0.6759V)은 같다.
- **on_mismatch 5개** (브리프대로, 그 밖에는 선언하지 않음):
  - vdo_100_graph → `known_limit: dropout_single_r`
  - foldback_1v_graph → `known_limit: foldback_shape`
  - tstr_typ → `undefined_spec` (row `tstr`, "표에 시작·끝 정의 없음, 켜짐은 그림 5-9·5-11이 기준")
  - isc_graph → `ds_conflict` (row `isc` typ 355mA, curve `foldback_25c`, curve_value 303)
  - rpd_graph_5mA → `known_limit: discharge_curve_vin_unknown` (새 한계: 그림 5-25에 VIN이 없음)
- **iq_max에는 선언하지 않았다.** 이전 측정 40.058µA는 새 한계 쪽 고정 폭(40µA의 0.1% = 40.04µA)을 넘으므로 `mismatch`가 될 것으로 실행 전에 예상했다. 원인은 이미 limits에 적힌 RENX 누설(`renx_leak`)이다. 하지만 모델이 데이터시트 최대값을 넘는 것은 모델 쪽 오류이고 브리프의 선언 목록에도 없어서, 성격을 붙여 넘기지 않았다.
- **새 항목 2개**:
  - `vout_worst` (rail, behavior): 4장 (c)에서 만들지 못했던 최악 코너. 식 `min(VNOM*(1+ACC/100) - LR*IOUT, VIN - RDO*IOUT)`, ACC = `vout_acc_1v` min −1.5%, LR = `loadreg_dqn` typ 0.036V/A, RDO = 파라미터 RDO max 0.476Ω, VNOM 3.3V, VIN 3.538V, IOUT 0.5A → 기대 3.2325V. 코너 `{VOUT_ACC: min, RDO: max}`, eq 2%. 회로 틀 `checks/vout.cir`(dropout.cir과 같은 회로, 측정만 VOUT).
  - `startup_en_90` (startup, input): 필수 곡선 `startup_en_25c`의 항목. 그림 5-11 조건(VIN 5V, IOUT 100mA = 33Ω, EN 1V/µs, COUT은 그림에 없어 1µF)에서 EN이 그림과 같이 0.7929ms에 2.5V를 지나게 두고, VOUT 90%(2.97V) 시각을 그림 점 1.2851ms와 비교한다. TDLY+0.9×TRAMP를 되돌리므로 input이다. eq **2%**: 절대 시각에 그래프 10%를 쓰면 ±128µs로 너무 느슨하다. 모델 TDLY는 두 그림 지연(0.2185·0.1939ms)의 평균이라 이 그림보다 약 12µs 이르게 나올 것을 실행 전에 알았다. 2%(±25.7µs)는 그 차이와 읽기 불확실도 ±5µs를 덮는 폭이다. 예상 1.2788ms.
- **excluded 1개**: `{curve: startup_vin_25c}` — 그림 5-9는 VIN=VEN 계단의 기울기와 IOUT이 그림·extract에 없다. 모델이 켜지는 시각은 VIN이 UVLO 1.3V를 지나는 시각이라 기울기에 달린다. 그래서 같은 조건의 회로를 만들 수 없다. 같은 TDLY·TRAMP를 쓰는 startup_en_90으로 대신한다.
- 필수 항목 규칙이 요구하는 나머지(VOUT_ACC·ICL·IQ·VUVLO의 min·max, RDO·ISHDN·VEN_ON의 max, VEN_OFF의 min, 곡선 `en_thr_pos`·`en_thr_neg`)는 기존 항목이 이미 덮고 있었다.
- 모델 머리 주석의 "만들지 못한 항목" 문단은 지웠다(vout_worst를 만들었으므로).

### 10.2 결과
명령과 종료 코드:
```
python scripts/spice_model.py lint shared/spice/TLV75533PDQNR/ds                          → 정상 (종료 0)
python scripts/spice_model.py check shared/spice/TLV75533PDQNR/ds --work <scratch>/chk2/chk → 결과: fail, 제외 1개 (종료 1)
python scripts/spice_model.py status shared/spice/TLV75533PDQNR/ds                        → fail (종료 1)
python scripts/spice_model.py status shared/spice/TLV75533PDQNR/ds --class rail,threshold,budget → fail (종료 1)
python scripts/spice_model.py crosscheck shared/spice/TLV75533PDQNR/ds --work <scratch>/chk2/cross → 종료 0 (10.4)
python -m unittest scripts.test_spice_model scripts.test_spice_run scripts.test_ds_curve   → 85개 OK
```

분류별 상태 (`check` 출력):

| 분류 | status | behavior 맞음/전체 | input 맞음/전체 | ds_conflict | undefined_spec | known_limit | mismatch | error |
|---|---|---|---|---|---|---|---|---|
| rail | limited | 2/3 | 5/5 | 0 | 0 | 1 | 0 | 0 |
| protection | limited | 0/1 | 5/6 | 1 | 0 | 1 | 0 | 0 |
| budget | **fail** | 0/0 | 4/5 | 0 | 0 | 0 | 1 | 0 |
| threshold | input_only | 0/0 | 8/8 | 0 | 0 | 0 | 0 | 0 |
| startup | limited | 0/1 | 2/3 | 0 | 1 | 1 | 0 | 0 |

- 전체 `result: fail`. `status`는 `fail`(분류: rail limited, protection limited, budget fail, threshold input_only, startup limited). `--class rail,threshold,budget`도 `fail`이다.
- 항목 32개 = behavior 5 + input 27. error 0.
- 새 항목과 바뀐 판정:
  - vout_worst: 측정 3.23249V, 기대 3.2325V → match. 최악 코너의 레일 동작이 식대로 나왔다(모델이 같은 식이므로 예상한 결과다).
  - startup_en_90: 측정 1.27906ms, 기대 1.2851ms(−0.47%) → match. 예상대로 약 6µs 이르다(EN 문턱 0.702V가 2.5V보다 1.8µs 이르고, 지연이 평균값이라 그 나머지).
  - isc_graph: 측정 355.0mA, 기대(그림) 303mA → **ds_conflict**. 표 355와 그림 303이 10% 밖으로 다르고 측정이 표와 맞아서 인정되었다.
  - vdo_100_graph(30.0 대 37.6mV), foldback_1v_graph(631.5 대 466mA), rpd_graph_5mA(600.0 대 496.8mV) → **known_limit**.
  - tstr_typ: 515.9 대 550µs → **undefined_spec**.
  - iq_max: 측정 40.058µA, 상한 40.04µA → **mismatch**. 이전 형식(le 1%)에서는 match였다. 한계 쪽 폭이 0.1%로 고정되면서 RENX 누설 58nA가 걸렸다.
- 한계 쪽 0.1% 폭에 가까웠던 항목: acc_min −1.5014%(하한 −1.5015%, 여유 0.0001%p), en_off_ge_vlo 0.299948V(하한 0.2997V), vdo_500_max 238.001mV(상한 238.238mV), ishdn_max 1.000024µA(상한 1.001µA). 모두 통과했다.

### 10.3 선언과 다르게 나온 항목
없다. 32개 항목과 5개 분류의 결과가 모두 실행 전 예상(10.1, 작업 보고 1.8)과 같았다. `ds_conflict`로 선언한 isc_graph도 조건을 채워 `ds_conflict`로 나왔다. 실행 뒤에 고친 형식 오류도 없다(첫 `lint`·`check`에서 형식 문제 0개).

### 10.4 교차 확인 (데이터시트 모델·공식 모델 모두 typ)

| 항목 | 데이터시트 모델 | 공식 모델 | official_status |
|---|---|---|---|
| acc_min (%) | −0.0014 | +0.432 | mismatch (아래 주의) |
| vdo_500_typ | 150.0mV | 161.4mV | mismatch |
| vdo_200_graph | 60.0mV | 138.3mV | mismatch |
| vdo_100_graph | 30.0mV | 130.5mV | mismatch |
| loadreg_typ | 0.0360V/A | 0.0410V/A | mismatch |
| icl_typ | 720.0mA | 720.0mA | match |
| icl_graph_3v0 | 720.0mA | 720.0mA | match |
| isc_typ | 355.0mA | — | error (공식 모델 DC 수렴 실패) |
| foldback_1v_graph | 631.5mA | 720.0mA | mismatch |
| iq_typ | 25.06µA | 1.73µA | mismatch |
| ishdn_typ | 0.100µA | 0.496µA | mismatch |
| en_on_graph | 0.702V | 0.900V | mismatch |
| en_off_graph | 0.676V | — | error (공식 모델 측정 실패: `find(AT) out of interval`) |
| uvlo_typ | 1.2998V | 0.0509V | mismatch (측정 방법이 공식 모델에서 깨짐, 5장) |
| tstr_typ | 515.9µs | 42.3µs | mismatch |
| rpd_tau | 119.96Ω | 120.45Ω | match |
| rpd_graph_5mA | 600.0mV | 600.0mV | mismatch |

출력 끝 줄 "공식 모델 쪽 불일치": acc_min, vdo_500_typ, vdo_200_graph, vdo_100_graph, loadreg_typ, foldback_1v_graph, iq_typ, ishdn_typ, en_on_graph, uvlo_typ, tstr_typ, rpd_graph_5mA (12개).

주의할 점(읽음 + 실행 결과로 확인):
- **acc_min의 공식 모델 쪽 불일치는 공식 모델 탓이 아니다.** 이 항목은 `corner: {VOUT_ACC: min}`, `ge`, 기대 −1.5%, band 1%라 −1.5015 ~ −1.485%만 맞는다. 교차 확인은 두 모델을 모두 typ로 돌리므로, 정상인 모델은 0% 근처가 나와 반드시 `mismatch`가 된다(같은 기준이면 데이터시트 모델 −0.0014%도 mismatch다). 코너 항목에 `official_deck`을 붙이면 `official_status`가 뜻이 없어진다. 작업 보고에 도구 결함 후보로 적었다(고치지 않음).
- uvlo_typ는 5장에서 본 대로 측정 회로(IN 전류 10µA 문턱)가 대기 전류가 작은 공식 모델에서 깨진 것이다. 공식 모델의 UVLO가 틀렸다는 뜻이 아니다.
- vdo_500_typ(161.4mV)·ishdn_typ(0.496µA)는 표 typ와 2% 밖으로 다르지만 표 max(215mV, 1µA) 안이다.
- 나머지(저전류 드롭아웃, 부하 레귤레이션, 폴드백, 대기 전류, EN 문턱, 켜짐 시간, 방전 그림)는 5장의 해석과 같다. 공식 모델도 그림 5-25(496.8mV)와 다르게 표 120Ω대로 600mV를 낸다.

### 10.5 이전 판정과의 차이
| | 이전 (2026-12-15, 옛 형식) | 지금 |
|---|---|---|
| 항목 | 30 (behavior 4, input 26) | 32 (behavior 5, input 27), 제외 1 |
| behavior 맞음 | 1/4 | 2/5 (vout_worst 추가) |
| input 맞음 | 24/26 | 24/27 |
| mismatch | 5 | 1 (iq_max) |
| 판정 | fail (전체 하나) | fail (budget 분류만 fail, 나머지 limited 3·input_only 1) |

- 어긋났던 5개는 모두 선언대로 성격이 붙었다(ds_conflict 1, undefined_spec 1, known_limit 3). 그래서 그 항목들이 다른 분류를 막지 않는다.
- 대신 iq_max가 새로 `mismatch`가 되었다. 옛 형식의 le 1% 허용이 숨기고 있던 것(2장 "허용 오차에 기대어 통과")을 양쪽 범위 규칙이 드러냈다.

### 10.6 이 모델로 회로 검증이 증명할 수 있는 것
도구 규칙("status가 pass가 아닌 분류는 회로 증명에 쓰지 않는다")대로 보면, **지금 이 모델로 pass인 분류는 하나도 없다.** 분류마다 이유와 필요한 것은 다음과 같다.

| 분류 | 상태 | 막는 것 | 회로 검증에 쓰려면 |
|---|---|---|---|
| rail | limited | vdo_100_graph(저전류 드롭아웃, 모델이 30 대 37.6mV로 낙관적) | 드롭아웃 여유가 큰 회로라도 도구는 limited로 낸다. 저전류 드롭아웃을 담도록 모델을 고치거나(값 변경이라 사용자 승인), 드롭아웃 여유를 손 계산(VIN−VOUT ≥ 그림 5-13 값)으로 대체 근거 처리 |
| threshold | input_only | behavior 항목이 없음. 문턱은 표 값 그대로라 본래 input이다 | EN 분압 회로처럼 문턱이 다른 값과 얽히는 behavior 항목을 만들거나, 표 한계 대조를 대체 근거로 |
| budget | fail | iq_max: RENX 수렴 보조값 누설 58nA로 IQ max 40µA를 0.06µA 넘음 | 모델 수정(보조값을 누설이 IN 전류에 안 잡히게)이 필요. 모델 값 변경이라 이번 작업에서 하지 않음. known_limit로 선언해도 limited이지 pass가 아니다 |
| protection | limited | 폴드백 모양(known_limit), ISC 표·그림 불일치(ds_conflict는 막지 않음) | 전류 제한 값 자체는 input으로 맞는다. 단락·폴드백 동작은 대체 근거(그림 5-26 직접 대조) |
| startup | limited | 방전 그림 VIN 불명(known_limit), tSTR 정의 없음(undefined_spec는 막지 않음) | 켜짐 시각은 그림 5-11 조건에서만 맞음을 확인(startup_en_90). 다른 조건·방전은 대체 근거 |
| rating·power·setting·signal | 항목 없음 | 열 모델·루프 동특성 없음, 고정 출력 | 손 계산(정격 표 대조, (VIN−VOUT)×IOUT×RθJA) |

정리:
- 새 형식은 "어긋난 그래프 항목 하나가 모델 전체를 막는" 문제(7장 제안 5)를 풀었다. 성격이 붙은 항목은 개수로 남고 다른 분류를 막지 않았다.
- 그러나 분류 상태 규칙상 known_limit가 하나라도 있으면 그 분류는 `limited`이고, 표 줄만으로 된 분류는 `input_only`다. 이 부품에서는 레일·보호·켜짐이 limited, 문턱이 input_only라, 모델 값을 바꾸지 않는 한 `pass`에 이르는 분류가 없다. 레일에서 "저전류 드롭아웃 밖에서는 맞다"처럼 범위를 좁혀 통과시키는 방법은 지금 형식에 없다.
- budget의 fail은 진짜 모델 결함(수렴 보조값의 누설)이다. 고치는 것은 모델 값 변경이므로 사용자 판단이 필요하다.
