# B. 전원 배선·디커플링·고속 디지털·차동쌍 — EMI/EMC 규칙 후보

- 작성: 2026-12-18, 조사 담당 B (PCB 배선 에이전트 규칙 후보)
- 대상: interview-test (Ø55mm, 4층 L1 신호 / L2 GND / L3 GND / L4 신호, 외층 1oz, 1.6T, JLCPCB)
- 원칙: 실제로 열어 본 문서의 문장만 근거로 적었다. 인용은 규칙당 15단어 이하 한 구절. 열지 못한 자료는 맨 끝 "미확인"에 적었다.
- 단위: 1 mil = 0.0254 mm. 미국 자료의 mil 값은 mm로 함께 적었다.

## 이 문서에서 쓰는 기준 수치 (JLCPCB 4층 1.6T 표준 적층)

| 항목 | 값 | 출처 |
|---|---|---|
| 적층 | L1 35µm / 7628 프리프레그 0.2104mm(εr 4.4) / L2 15.2µm / 코어 1.065mm(εr 4.6) / L3 / 프리프레그 0.2104mm / L4 35µm | [JLCPCB Impedance 페이지](https://jlcpcb.com/impedance) JLC04161H-7628 (2026-12-18 조회) |
| 다른 4층 1.6T 적층 | 3313(0.0994mm, εr 4.1), 1080(0.0764mm, εr 3.91), 2116(0.1164mm, εr 4.16) | 같은 페이지 |
| 솔더마스크 (계산기 입력값) | 구리 위 0.6mil, 트레이스 사이 1.2mil, εr 3.8 | [JLCPCB Impedance Calculator 사용 안내](https://jlcpcb.com/help/article/User-Guide-to-the-JLCPCB-Impedance-Calculator) |
| 공정 최소 | 트레이스/간격 0.09/0.09mm(1oz 외층), 비아 드릴 0.15mm·패드 0.25mm, 비아 도금 평균 18µm, 비아 구멍–트레이스 0.2mm | [JLCPCB PCB Capabilities](https://jlcpcb.com/capabilities/pcb-capabilities) (2026-12-18 조회) |
| L1 기준면 높이 H | 0.2104mm (L1→L2), L4→L3도 같음 | 위 적층 |

### 90Ω 차동·50Ω 단일 임피던스 계산값 (L1 마이크로스트립, L2 기준)

JLCPCB 계산기는 웹 앱이라 이번 조사에서 결과를 받지 못했다. 대신 위 적층값으로 2D 준정적 유한차분 계산(자체 스크립트, 균일 격자 0.005mm, 닫힌 상자 경계)을 했다. 검산: 같은 조건 단일 50Ω 폭이 0.36mm로 나왔고, IPC-2141 근사식(49.1Ω @0.36mm)과 Hammerstad 근사식(t=0, 약 53Ω)의 사이에 있다. 오차는 ±5% 정도로 본다. **주문 전 JLCPCB 계산기로 반드시 다시 확인한다.**

계산 조건: 구리 35µm, H 0.2104mm, εr 4.4, 솔더마스크 "있음"은 εr 3.8·구리 위 0.015mm(트레이스 사이 채움) 모델. 계산 스크립트: 스크래치 `B_fd_microstrip.py`(보관 필요 시 결과물 폴더로 옮김).

| 폭 W (mm) | 쌍 안 간격 S (mm) | Zdiff 마스크 없음 (Ω) | Zdiff 마스크 있음 (Ω) | 비고 |
|---|---|---|---|---|
| 0.20 | 0.15 | 104.8 | — | |
| 0.20 | 0.20 | — | 101.3 | |
| 0.22 | 0.15 | — | **90.8** | 후보 1 (좁음) |
| 0.24 | 0.15 | — | 88.0 | |
| 0.25 | 0.20 | 102.0 | 93.2 | |
| 0.27 | 0.20 | — | **90.3** | 후보 2 (권장, 간격 0.2mm로 공정 여유) |
| 0.28 | 0.15 | 91.5 | 83.1 | |
| 0.30 | 0.15 | 88.7 | 80.8 | |
| 0.30 | 0.20 | 93.9 | — | |
| 0.33 | 0.20 | 89.8 | — | 마스크 없이 90Ω |
| 0.27 | 0.54 (=2W) | 112.9 | — | 쌍 안 2W |
| 0.30 | 0.60 (=2W) | 107.9 | — | 쌍 안 2W |
| 0.33 | 0.66 (=2W) | 103.2 | — | 쌍 안 2W |
| 0.40 | 0.80 (=2W) | — | **89.2** | 쌍 안 2W로 90Ω 가능한 폭 |
| 0.45 | 0.90 (=2W) | 87.7 | — | |

- 단일 50Ω: W ≈ 0.36mm(마스크 없음 50.3Ω, 0.38mm 48.8Ω).
- 솔더마스크가 간격을 채우면 Zdiff가 약 6~8Ω 내려간다(이 모델 기준). 마스크 모델이 실제보다 두꺼울 수 있어 JLCPCB 계산기 확인이 필요하다.
- 쌍 안 간격 = 2W로 90Ω을 맞추려면 W ≈ 0.40mm, 쌍 전체 폭 약 1.6mm가 된다(느슨한 결합). 가능은 하지만 공통 모드 억제가 약하고 자리를 많이 쓴다(B-23).

---

## 1. 디커플링 배선

## B-01 디커플링 캡은 "전원 → 캡 패드 → IC 핀" 순서로 지나가게 하고, 가장 작은 값을 핀에 가장 가깝게 둔다
- 내용: 전원 트레이스(또는 Pour)는 먼저 캡의 전원 패드에 닿고, 그 패드에서 IC 전원 핀으로 간다. 값이 여러 개면 가장 작은 값(예: 100nF)이 핀에 가장 가깝고, 그 다음 1µF, 10µF 순서로 멀어진다. 캡–핀 사이 트레이스는 짧고 넓게 한다(전원·접지 트레이스 길이:폭 3:1 이하, SZZA009 2층 기준 권장).
- 이유: 캡은 IC가 순간적으로 끌어 쓰는 고주파 전류를 대 주는 곳이고, 전원선은 캡을 다시 채우는 저주파 전류만 흘러야 한다. 캡이 핀과 전원 사이 경로 밖(가지 끝)에 있으면 트레이스 인덕턴스가 캡과 핀 사이에 끼어 고주파 전류가 전원선에서 흐르고, 그 전원선이 루프 안테나가 된다. 작은 캡은 자기 공진 주파수가 높아 몇 nH의 트레이스 인덕턴스로도 효과가 크게 줄므로 가장 가까이 둔다.
- 근거: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 2.4절 Decoupling Capacitors(p13–14, Figure 12 Poor/Good Bypassing), "Make sure that the signal must flow along the capacitor."
- 근거 2: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.1절(p4) 전원선은 캡 재충전 전류만, 2.2.4절(p10) 바이패스 루프 3:1 길이·폭, "bypassing capacitor should supply all currents at or above the oscillator frequency"
- 신뢰도: 강함 — TI 두 문서가 같은 내용이고 사용자 기존 규칙 PCB-S10과 일치.
- 이 보드 적용: ESP32-S3-MINI-1U 3V3, ES8311 DVDD/AVDD/PVDD, MAX98357A VDD, OPA2320 V+, SN74LVC1T45 VCCA/VCCB, SK6812 VDD(LED마다), TPD4E05U06은 해당 없음.
- 검사 방법: 스크립트. 전원 넷에서 IC 전원 패드까지의 경로 그래프를 만들어, 같은 넷의 캡 패드가 "전원 입력 → IC 패드" 최단 경로 위에 있는지(캡 패드를 지나지 않고 IC 핀으로 가는 갈래가 없는지) 확인한다. 캡 패드 중심–IC 핀 중심 거리를 재어 값 순서와 거리 순서가 같은지 본다.

## B-02 캡 GND 패드 바로 옆에 GND 비아를 두고, 비아를 여러 캡이 나눠 쓰지 않는다
- 내용: 캡의 GND 패드는 L1 GND 구리에 직접 붙이고, 패드 바로 옆(패드와 비아 사이 트레이스가 거의 없게)에 L2/L3 GND로 내려가는 비아를 둔다. 선호 순서는 비아 인 패드(JLCPCB 추가 공정) > 패드 양옆 비아 2개 > 패드 옆 비아 1개 > 짧은 트레이스 > 긴 트레이스. 패드당 비아 1개 이상(핀:비아 1:1), 2~3개면 더 좋다. 한 비아를 여러 캡이 같이 쓰지 않는다. 전원 쪽 패드도 Pour/트레이스 연결이 짧아야 한다.
- 이유: 캡이 고주파에서 효과를 내는 정도는 캡 자체 ESL보다 "패드–트레이스–비아" 실장 인덕턴스로 정해지는 경우가 많다. 비아가 패드에서 멀면 그 사이 트레이스가 루프 면적과 인덕턴스를 늘린다. 비아를 나눠 쓰면 여러 캡의 전류가 한 비아 인덕턴스를 공유해 효과가 줄어든다.
- 근거: [Sitara Processor Power Distribution Networks: Implementation and Analysis, TI, SPRAC76H](https://www.ti.com/lit/pdf/sprac76) — 3절(p5) "Do not share vias among multiple capacitors.", p7 Figure 3-4 실장 형상 선호 순서, "minimize the trace by locating vias near the solder pad landing"
- 근거 2: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 2.4절 p13 "Use two or three vias to get a low-impedance connection to ground."
- 근거 3: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Power Supply 절, 캡 GND 패드 가까이 GND 비아로 짧은 귀환 경로 (2026-12-18 조회)
- 신뢰도: 강함 — 서로 다른 두 발행처(TI, Espressif)가 같은 방향. 단 "몇 mm 이내" 수치는 어느 문서에도 없다.
- 이 보드 적용: 모든 디커플링 캡. 특히 ESP32 3V3 10µF/100nF, 코덱 AVDD, 앰프 VDD 10µF/100nF. 1608 캡은 패드 옆 비아 2개(양옆)가 비아 인 패드 없이 가능한 최선.
- 검사 방법: 스크립트. 캡 GND 패드 가장자리에서 가장 가까운 GND 비아 중심까지 거리(권장 기본값 ≤ 0.5mm, 출처 없는 사내 제안값), 패드별 비아 수, 같은 비아가 두 개 이상 캡의 GND 패드에서 최근접 비아로 잡히는지(공유) 확인.

## B-03 디커플링 루프 면적(캡 전원 패드–IC 전원 핀–IC GND 핀–캡 GND 패드)을 최소로 한다
- 내용: 캡은 IC의 전원 핀과 GND 핀 둘 다에 가깝게 놓는다. IC GND 핀도 바로 옆 비아로 L2에 붙인다. 캡을 IC 반대면(L4)에 두지 않는다(부품은 Top 실장이므로 자동 충족).
- 이유: 루프 면적이 곧 루프 인덕턴스이고 방사 안테나 크기다. IC GND 핀과 캡 GND 패드가 각각 바로 아래 GND 면으로 내려가면 귀환 전류가 면을 통해 짧게 닫힌다.
- 근거: [TPS2662x Datasheet, TI, SLVSDT4F](https://www.ti.com/lit/ds/symlink/tps2662.pdf) — 12.1 Layout Guidelines(p35), "minimize the loop area formed by the bypass-capacitor connection"
- 근거 2: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.2.4절(p10) "Make the bypassing loops as small as possible in area and length."
- 신뢰도: 강함
- 이 보드 적용: TPS26621 IN 캡, BQ25185 IN/SYS/BAT 캡, LDO CIN/COUT, ESP32 3V3, 코덱·앰프.
- 검사 방법: 스크립트. (캡 전원 패드–IC 전원 핀 거리) + (IC GND 핀–최근접 GND 비아 거리) + (캡 GND 패드–최근접 GND 비아 거리)를 루프 길이 지표로 합산해 부품별로 보고한다. 절대 한계값은 근거 없음, 상대 비교용.

## B-04 전원 입구에 벌크 캡(10µF급), 각 IC 핀에는 작은 캡을 둔다 — 부품별 값과 위치
- 내용:
  - ESP32-S3 모듈 3V3: 전원이 모듈로 들어가기 직전에 10µF, 디지털 전원 핀 가까이 0.1µF. 주 전원 입구에 ESD 다이오드와 10µF 이상.
  - MAX98357A VDD: 0.1µF + 10µF를 GND로. 전원원에서 트레이스가 길면 벌크 추가.
  - ES8311: 전원 핀마다 0.1µF, 10µF 병렬 권장(데이터시트 p4 그림 주석).
  - OPA2320: 0.1µF를 전원 핀 가까이.
- 이유: 큰 캡은 낮은 주파수(부하 과도), 작은 캡은 높은 주파수를 맡는다. 값이 비는 구간이 있으면 병렬 임피던스가 그 주파수에서 올라간다.
- 근거: [ESP32-S3 Hardware Design Guidelines — Schematic Checklist, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — Power Supply 절, "at least 10 μF capacitor at the main power entrance" (2026-12-18 조회)
- 근거 2: [MAX98357A/B Datasheet, Analog Devices(Maxim)](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) — Power-Supply Input(p33), "Bypass VDD with a 0.1µF and 10µF capacitor"; 로컬 사본 `05-Datasheet/MAX98357AETE+T/` p33
- 근거 3: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 2.4절 p13 Figure 11, 여러 값의 병렬로 넓은 주파수 범위
- 신뢰도: 조건부 — 값은 회로도 단계에서 정해지므로 배선 에이전트는 "있는 캡을 어디 두는가"만 검사한다.
- 이 보드 적용: ESP32 모듈 3V3 입구, MAX98357A, ES8311, OPA2320, SK6812(LED마다 디커플링 필수 — LED 데이터시트 p10).
- 검사 방법: 스크립트. 각 IC 전원 핀에 대해 같은 넷의 캡 중 가장 작은 값의 거리 순위가 1위인지, 벌크 캡이 전원 입구(레귤레이터 출력 또는 커넥터) 쪽에 있는지 확인.

## B-05 LDO의 CIN·COUT은 LDO 핀에 가장 가깝게, 두 캡의 GND는 LDO GND 핀으로 짧게 모은다
- 내용: TLV75733P(DRV)·TPS7A20(DBV)·TPS7A8101(DRB): CIN은 IN–GND 핀에, COUT은 OUT–GND 핀에 가장 가깝게 둔다. 구리 면(Pour)으로 핀을 연결하고, 열 비아를 소자 주변에 둔다. TPS7A8101은 바이패스 캡 GND를 소자 GND 핀에 직접 연결한다(데이터시트는 VIN·VOUT 접지면을 나누고 GND 핀에서만 잇기를 권하지만, 이 보드는 내층 GND 전면이므로 L1에서 두 캡 GND를 LDO GND 핀/열패드로 먼저 모은 뒤 그 자리에서 비아로 내린다 — 아래 논란 표 참조).
- 이유: LDO의 안정성·PSRR·과도 응답은 캡까지의 인덕턴스와 저항에 민감하다. 입력 캡 귀환 전류와 출력 캡 귀환 전류가 넓은 GND 면에서 섞이면 입력 잡음이 출력 기준에 실린다.
- 근거: [TLV757P Datasheet, TI, SBVS322C](https://www.ti.com/lit/ds/symlink/tlv757p.pdf) — 7.4.1 Layout Guidelines(p21), "Place input and output capacitors as close as possible to the device."
- 근거 2: [TPS7A8101 Datasheet, TI, SBVS179B](https://www.ti.com/lit/ds/symlink/tps7a8101.pdf) — 10.1.1절(p16) 별도 접지면·GND 핀 한 점 연결, 바이패스 캡 GND를 GND 핀에 직결
- 근거 3: [TPS7A20 Datasheet, TI, SBVS338H](https://www.ti.com/lit/ds/symlink/tps7a20.pdf) — 7.4.1(p31) 같은 내용, DQN 패키지는 열패드 바로 아래 비아 금지(이 보드는 DBV라 해당 없음)
- 신뢰도: 강함(가까이 배치) / 조건부(TPS7A8101 접지 분리 방법)
- 이 보드 적용: TLV75733P, TPS7A20285P, TPS7A8101 세 LDO 전부. 오디오 아날로그 전원 LDO(TPS7A8101 추정)는 특히 중요.
- 검사 방법: 스크립트. CIN 패드–IN 핀, COUT 패드–OUT 핀 중심 거리(권장 기본값 ≤ 2mm, 출처 없음, 데이터시트 Layout Example 그림 수준), 두 캡 GND 패드에서 LDO GND 핀까지 L1 구리 경로 존재 여부.

## B-06 충전 IC BQ25185: IN·SYS·BAT 캡을 소자에 가장 가깝게, 열패드·GND 핀을 GND 면에, 큰 전류 경로는 충전 전류에 맞는 폭으로
- 내용: IN–GND, SYS–GND, BAT–GND 캡을 소자에 가장 가깝게. GND 핀과 열패드는 끊기지 않은 GND 면에(열패드 아래 비아 배열). 누름 스위치(TS/MR) GND는 소자 가까이에서 연결. IN·SYS·BAT 경로는 최대 충전 전류에서 전압 강하가 없도록 폭을 정한다(B-08 표).
- 이유: 리니어 충전기는 열을 열패드로 빼고, 충전 전류가 흐르는 경로의 저항은 배터리 전압 감지 오차와 발열로 이어진다. 캡 루프가 길면 입력 플러그 시 과도 전압이 커진다.
- 근거: [BQ25185 Datasheet, TI, SLUSF65B](https://www.ti.com/lit/ds/symlink/bq25185.pdf) — 7.4.1 Layout Guidelines(p23), "must be sized appropriately for the maximum charge current"; 로컬 사본 `05-Datasheet/BQ25185DLHR/` p23
- 신뢰도: 강함 (해당 부품 데이터시트)
- 이 보드 적용: BQ25185 (VBUS/포고 입력 → IN, SYS, BAT, 배터리 커넥터).
- 검사 방법: 스크립트. 캡–핀 거리, 열패드 비아 수(풋프린트 확인), IN/SYS/BAT 넷의 최소 트레이스 폭이 B-08 표의 값 이상인지(DRC 넷 클래스 폭 규칙).

## B-07 eFuse TPS26621: IN 캡 최근접, 전력 경로는 전부하 전류의 2배 이상 용량, R(ILIM) 배선은 짧고 스위칭 신호와 결합 금지, 보호 소자는 보호 대상 가까이
- 내용: IN–GND에 0.1µF 이상 세라믹을 IN·GND 단자에 가장 가깝게. 전력 경로(IN→OUT)는 가능한 짧게, 전부하 전류의 2배 이상을 흘릴 수 있는 폭. RTN은 구리 면/섬. R(ILIM)·C(dVdT)·UVLO·OVP 저항은 핀 가까이, 다른 끝은 RTN으로 최단. R(ILIM) 배선은 짧고 스위칭 신호와 결합 금지. TVS·쇼트키 등 보호 소자는 보호 대상 핀 가까이 짧은 배선으로.
- 이유: 전류 제한 정확도는 ILIM 핀 노드의 잡음에 직접 영향을 받고, 보호 소자는 배선 인덕턴스만큼 과도 전압을 못 막는다.
- 근거: [TPS2662x Datasheet, TI, SLVSDT4F](https://www.ti.com/lit/ds/symlink/tps2662.pdf) — 12.1 Layout Guidelines(p35), "sized to carry at least twice the full-load current"; 로컬 사본 `05-Datasheet/TPS26621DRCR/` p35
- 신뢰도: 강함
- 이 보드 적용: TPS26621 (USB VBUS·포고 입력 보호).
- 검사 방법: DRC 넷 클래스(전력 넷 폭 ≥ 2×전류 기준 폭) + 스크립트(R(ILIM) 넷 길이, R(ILIM) 넷과 클록·LED 데이터 넷 사이 최소 간격 ≥ 3H=0.63mm).

---

## 2. 전원 넷 배선

## B-08 전원 트레이스 폭은 IPC-2221 외층 식으로 계산하고(ΔT 10°C), IPC-2152는 공간이 모자랄 때만 쓴다
- 내용: 외층 1oz(35µm) 기준, IPC-2221 곡선 맞춤식 I = k·ΔT^0.44·A^0.725 (외층 k=0.048, 내층 0.024, A[mil²], ΔT[°C])으로 계산한 최소 폭:

  | 전류 | ΔT 10°C 최소 폭 | ΔT 20°C 최소 폭 |
  |---|---|---|
  | 0.3 A | 0.06 mm | 0.04 mm |
  | 0.5 A | 0.12 mm | 0.08 mm |
  | 1.0 A | 0.30 mm | 0.20 mm |
  | 1.5 A | 0.53 mm | 0.35 mm |
  | 2.0 A | 0.78 mm | 0.51 mm |
  | 3.0 A | 1.37 mm | 0.90 mm |

  이 값은 "온도 상승"만 본 하한이다. 실제 폭은 (1) 전압 강하, (2) 인덕턴스(EMI)를 같이 보아 더 넓게 한다. eFuse 경로는 B-07에 따라 전부하 2배 전류로 계산한다. ESP32 주 3.3V 같은 부품 지침 폭(B-09)이 더 넓으면 그것을 따른다.
- 이유: IPC-2221은 판에서 떼어 낸 도체를 공기 중에서 시험한 옛 자료로 보수적이다. IPC-2152는 판 안 시험 자료로 다시 만든 것이며, 근처에 구리 면이 있으면 같은 온도 상승에서 훨씬 많은 전류가 흐른다(이 보드는 L2/L3가 GND 면이므로 실제 온도 상승은 표보다 낮다). IPC-2152 작업반 출신 Jouppi는 "전력 손실을 줄이려면 2221 쪽"을 권한다.
- 근거: [IPC 2221 vs. 2152: The Truth About PCB Trace Current Ratings, Altium(Zach Peterson·Mike Jouppi 대담)](https://resources.altium.com/p/ipc-2221-vs-2152-truth-about-pcb-trace-current-ratings) — 2221은 "too conservative", 2152도 여전히 보수적, 구리 면 유무 예시(5A·1oz·10°C에서 2221 내층 390mil² vs 2152+면 86mil²)
- 근거 2: [PCB Trace Width Calculator, DigiKey](https://www.digikey.ca/en/resources/conversion-calculators/conversion-calculator-pcb-trace-width) — IPC-2221 곡선 맞춤 상수 k=0.048(외층)/0.024(내층), b=0.44, c=0.725 (검색 결과 요약으로 확인, 페이지 본문은 열지 않음)
- 신뢰도: 조건부 — IPC 원문은 유료라 미확인. 상수는 2차 자료(계산기)에서 확인. 표는 그 식으로 계산한 값.
- 이 보드 적용: VBUS(포고·USB) → TPS26621 → BQ25185 IN, BQ25185 SYS/BAT, VBAT_LED(SK6812 7개), LDO 입력·출력, 앰프 VDD(MAX98357A 전류 제한 2.8A typ — 데이터시트 p28, 피크 고려). 피크 전류는 spec.yaml에서 아직 미정(power.peak_current_mA).
- 검사 방법: DRC. 넷 클래스별 최소 트레이스 폭(KiCad Net Class "Track Width" + Custom rule `(constraint track_width (min X))`). 전류값은 회로 에이전트가 넷별 최대 전류를 넘겨 주어야 한다.

## B-09 전원은 외층(L1 우선)의 넓은 트레이스나 국부 Pour로 분배하고, 전원 트레이스 양옆을 GND 구리로 감싼다 — ESP32 전원 폭 지침
- 내용: 내층은 GND 전용이므로 전원은 L1(필요하면 L4)의 넓은 트레이스나 국부 Pour로 보낸다. 전원 트레이스/Pour 양옆은 L1 GND Pour로 감싸고, 그 GND Pour는 비아로 L2/L3에 촘촘히 묶는다. ESP32-S3 지침 폭: 주 3.3V ≥ 25mil(0.635mm), VDD3P3(아날로그·RF 전원 핀) ≥ 20mil(0.51mm), 그 밖 전원 ≥ 10mil(0.25mm). 전원 바로 아래 층(L2)이 GND 면이므로 "전원 위·아래로 GND가 붙는" 조건은 자동 충족된다.
- 이유: 전원 트레이스와 바로 아래 GND 면 사이가 0.21mm로 가까워 전원–GND 루프 인덕턴스가 작고 그 사이 용량이 생긴다. 옆을 GND로 감싸면 전원 트레이스에 실린 고주파 잡음이 이웃 신호로 결합하는 것을 줄인다.
- 근거: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Power Supply(4층) 절, "no less than 25 mil", 전원 트레이스를 GND 구리로 감쌈 (2026-12-18 조회)
- 근거 2: [Sitara PDN, TI, SPRAC76H](https://www.ti.com/lit/pdf/sprac76) — 3절(p5–6) 외부 전원 배선은 가능한 넓게, 서로 다른 전원 넷 사이 GND guard-band("co-planar shielding")
- 근거 3: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.1.1절(p4) "Power and ground should be run directly over each other"
- 신뢰도: 강함(폭·GND 감싸기) — 단 Espressif는 "전원을 내층으로" 권하는데 이 보드는 내층 GND 전용이라 외층으로 바꿔 적용(논란 표).
- 이 보드 적용: ESP32-S3-MINI-1U 3V3(주 전원 → 0.635mm 이상), 다른 3.3V/2.8V 레일, VBAT, VBUS.
- 검사 방법: DRC(넷 클래스 폭) + 스크립트(전원 넷 트레이스 양쪽 0.5mm 안에 GND 구리가 있는 길이 비율).

## B-10 전원이 층을 바꿀 때 비아는 2개 이상, 비아 수는 전류로 계산한다
- 내용: 주 전원이 L1↔L4로 바뀌는 곳에는 비아를 최소 2개. 전류가 크면 아래 추정으로 개수를 늘린다. JLCPCB 비아 도금 평균 18µm 기준, 비아 통을 도체 단면(π·d·t)으로 보고 IPC-2221 식을 대입한 추정(ΔT 10°C): 드릴 0.2mm ≈ 0.5A(내층 상수)~1.0A(외층 상수), 0.3mm ≈ 0.7~1.4A, 0.4mm ≈ 0.9~1.7A. 보수적으로 낮은 값(내층 상수)을 쓴다. 또 Espressif는 그 밖 전원선의 비아 드릴 지름을 트레이스 폭보다 작게 하지 말라고 한다.
- 이유: 비아 하나는 인덕턴스와 저항을 더하고, 전류가 몰리면 발열·전압 강하가 생긴다(TI는 이를 "via starvation"이라 부른다). 비아를 둘 이상 나란히 두면 인덕턴스·저항이 나뉜다.
- 근거: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Power Supply 절, "at least two vias if the main power traces need to cross layers"
- 근거 2: [Sitara PDN, TI, SPRAC76H](https://www.ti.com/lit/pdf/sprac76) — 3절(p5) 각 전환 비아의 전류 용량을 평가해 비아 수 결정("via starvation")
- 근거 3: [JLCPCB PCB Capabilities](https://jlcpcb.com/capabilities/pcb-capabilities) — 비아 도금 평균 18µm
- 신뢰도: 조건부 — "2개 이상"은 강함. 전류 추정값은 비아를 트레이스로 보는 근사이고 이를 직접 말한 1차 자료는 못 찾았다(미확인).
- 이 보드 적용: 전원이 L4로 내려가는 모든 곳(VBUS, VBAT, VSYS, 3V3).
- 검사 방법: 스크립트. 전원 넷에서 층 전환 지점(같은 넷 비아 군)마다 비아 수 ≥ 2와 ≥ ceil(I/I_via) 확인.

## B-11 전원 분배는 레귤레이터(벌크 캡)에서 부하별로 갈라지는 스타형을 기본으로 하고, 데이지 체인으로 큰 부하와 민감한 부하를 잇지 않는다
- 내용: 각 레귤레이터 출력(벌크 COUT)에서 부하마다 따로 갈래를 낸다. 특히 잡음이 큰 부하(MAX98357A, SK6812, ESP32 RF 송신)와 민감한 부하(ES8311 아날로그, OPA2320, 마이크)가 한 트레이스를 이어서 나눠 쓰지 않게 한다. 전원 넷이 서로 다른 레일이면 같은 Pour로 잇지 않는다.
- 이유: 데이지 체인은 앞 부하의 전류가 뒤 부하 공급 경로의 공통 임피던스를 지나므로 그 전압 변동이 뒤 부하에 실린다(공통 임피던스 결합). 스타형은 공통 구간을 레귤레이터 출력 한 점으로 줄인다.
- 근거: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Power Supply 절, "branch out in a star-shaped layout to reduce coupling"
- 근거 2: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.2.1절(p7) 다점(데이지) 분배의 공통 임피던스 결합, RF 발생 소자는 단일점
- 신뢰도: 조건부 — 두 문서 모두 2층·칩 전원 핀 수준 이야기이며, GND 면이 두 장인 이 보드에서는 "전원 쪽"의 공통 구간만 해당한다(GND는 면).
- 이 보드 적용: VBAT(BQ25185 BAT·SYS → LDO들, VBAT_LED), 3.3V(ESP32 / 코덱 DVDD / 레벨 시프터), 오디오 아날로그 레일.
- 검사 방법: 스크립트. 전원 넷을 그래프로 만들어 "레귤레이터 출력 노드 → 부하 패드" 경로에 다른 부하 패드가 끼어 있는지(데이지) 확인. 잡음 부하–민감 부하 쌍이 공통 구간을 갖는지 보고.

## B-12 페라이트 비드는 잡음원 쪽 전원에만 넣고, 캡은 비드의 부하 쪽에 두며, LC 공진과 DC 바이어스를 확인한다
- 내용: 비드는 전원(+V) 쪽에만, GND에는 넣지 않는다. 부하의 바이패스 캡(0.1µF/0.01µF)은 비드 안쪽(부하 쪽)에. 비드 바깥쪽 작은 캡(1000pF)은 π 필터용 선택. 비드와 캡이 만드는 LC 공진은 보통 0.1~10MHz에 생기며 이득이 생길 수 있다(예시 2.5MHz에서 최대 10dB). 정격 전류의 50%에서 인덕턴스가 최대 90%까지 줄 수 있으므로 실제 부하 전류에서의 임피던스를 본다. 감쇠가 필요하면 부하 쪽에 큰 캡+직렬 저항(예시 1µF + 2Ω)을 단다.
- 이유: 비드는 고주파에서 저항성 손실로 잡음을 막지만, 저주파에서는 인덕터라 캡과 공진한다. 공진 주파수에 앰프 스위칭(330kHz)이나 LED 데이터 등 잡음 성분이 있으면 오히려 증폭된다.
- 근거: [Ferrite Beads Demystified, Analog Devices(Aldrick Limjoco), Analog Dialogue / AN-1368 재게재](https://www.allaboutcircuits.com/industry-articles/ferrite-beads-demystified/) — "Resonance peaking is possible when implementing a ferrite bead together with a decoupling capacitor." (analog.com 원문은 접속 실패, 재게재본 확인)
- 근거 2: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.2.4절(p10) 캡을 비드 안쪽, 비드는 +V에만, Figure 9 잡음원 가까이 비드
- 신뢰도: 조건부 — 비드를 쓸지 여부는 회로 단계에서 결정.
- 이 보드 적용: 회로도에 비드가 있다면 ES8311 AVDD, 마이크·OPA2320 전원, MAX98357A VDD 분리용이 후보. 없으면 해당 없음.
- 검사 방법: 스크립트. 비드(FB*) 양쪽 넷을 보고, 바이패스 캡이 부하 쪽 넷에 있는지, 비드가 GND 넷에 걸려 있지 않은지 확인. 공진·DC 바이어스는 회로 검증 에이전트 몫(배선 검사 아님).

## B-13 D급 앰프(MAX98357A) 출력·전원·GND는 넓고 짧게, 신호 주변은 GND로 채운다
- 내용: OUTP/OUTN 스피커 출력은 넓고 저항이 작게(예: 4Ω 부하에 2W일 때 배선 100mΩ이면 1.904W, 10mΩ이면 1.951W 전달). 출력 배선의 기생 용량은 정지 전류를 VDD×330kHz×C만큼 늘린다(5V, 100pF이면 165µA). VDD·GND도 넓게. 상·하층 신호 주변을 GND로 채운다. 출력은 330kHz 중심 확산 스펙트럼 스위칭 노드이므로 B-31·B-32에서 잡음원으로 취급한다.
- 이유: 필터 없는 D급 출력은 스피커 선까지 사각파 전류가 흐르므로 루프와 길이가 곧 방사원이다.
- 근거: [MAX98357A/B Datasheet, Analog Devices(Maxim)](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) — Layout and Grounding(p33), "add ground fills around all signal traces"; Ultra-Low EMI(p28) 330kHz ±20kHz 확산; 로컬 사본 p28·p33
- 신뢰도: 강함 (해당 부품 데이터시트)
- 이 보드 적용: MAX98357A OUTP/OUTN → 스피커 커넥터, VDD, GND.
- 검사 방법: DRC(OUTP/OUTN 넷 클래스 폭, 예 ≥0.4mm — 값은 출처 없는 제안) + 스크립트(OUTP·OUTN 길이 차와 총 길이, 두 선 간격 — 서로 붙여 루프를 줄였는지).

---

## 3. USB 2.0 차동쌍 (ESP32-S3 ↔ USB4105-GF-A, ESD TPD4E05U06)

참고: ESP32-S3의 USB는 USB 2.0 Full-Speed(12Mbps)다(모듈 데이터시트 v1.7 5.2.1.7절 p21 "full-speed USB OTG interface"). 아래 TI 수치는 High-Speed(480Mbps) 기준이라 FS에는 여유가 크다. 그래도 Espressif가 90Ω을 요구하고, 커넥터가 외부와 닿는 EMC·ESD 경로이므로 HS 기준을 그대로 쓴다.

## B-14 USB D+/D−는 L1에서 L2 GND를 기준으로 90Ω 차동(±10%)으로 배선한다
- 내용: 목표 차동 임피던스 90Ω, 허용 ±10%(Espressif·TI TUSB4020BI). USB 2.0 표준값은 ±15%(TI SLLA414, Microchip AN4451). 이 보드 L1(H=0.2104mm, εr 4.4) 계산값은 맨 위 표 참조 — 솔더마스크 포함 기준으로 고른다. 폭은 쌍 전 구간 일정하게.
- 이유: 임피던스가 맞지 않으면 반사로 신호가 흐트러지고, 두 선의 불균형은 공통 모드 전류가 되어 케이블로 방사된다.
- 근거: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, "differential pair impedance of 90 Ω with a tolerance of ±10%"
- 근거 2: [High-Speed Layout Guidelines for Signal Conditioners and USB Hubs, TI, SLLA414A](https://www.ti.com/lit/pdf/slla414) — 2.1 USB 2.0 표(p3) 90Ω ±15% 차동, 45Ω ±15% 단일
- 근거 3: [SAMA5D2 Hardware Design Considerations, Microchip, AN4451 3.2.1](https://onlinedocs.microchip.com/oxy/GUID-427BCBFD-A226-4F83-B3F3-271022BB7651-en-US-1/GUID-B83DDC10-4ECE-498D-9749-BCC17496B705.html) — "USB lines should have 90Ω ±15% differential impedance."
- 신뢰도: 강함 (세 발행처 일치, 허용 오차만 ±10%/±15% 차이)
- 이 보드 적용: USB_D+/USB_D− (ESP32 GPIO19/20 → 직렬 R → TPD4E05U06 → USB4105).
- 검사 방법: DRC. KiCad 차동쌍 넷 클래스(폭·간격 고정) + 스크립트(쌍 구간의 폭·간격이 클래스 값과 같은지, 기준층 L2 아래 공백이 없는지).

## B-15 쌍 안 길이 차는 1.27mm(50mil) 이하, 보정은 길이가 어긋난 끝 가까이에서
- 내용: D+와 D− 길이 차 ≤ 50mil(1.27mm). 길이를 맞추는 구불(serpentine)은 어긋남이 생긴 끝(커넥터 핀 쪽 또는 칩 핀 쪽) 가까이에 둔다. Espressif는 수치 없이 "같은 길이, 나란히".
- 이유: 길이 차는 두 신호의 도착 시간 차(skew)가 되고, 그만큼 차동 신호가 공통 모드로 바뀌어 방사·수신 잡음이 된다. 어긋난 곳 가까이서 보정해야 쌍 대부분 구간이 같은 위상으로 진행한다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 부록 Table A-1(p16) "Skew within any USB2.0 differential pair" 50mil, 2.3절(p6) 어긋난 끝 가까이 보정
- 근거 2: [TUSB4020BI Datasheet, TI, SLLSEI0E](https://www.ti.com/document-viewer/TUSB4020BI/datasheet/GUID-3B45B710-FCCC-4277-B899-908971F65414) — 7.4.1.3 Differential Pairs, DP/DM 50mil 이내
- 신뢰도: 강함 (HS 기준이라 FS에는 보수적)
- 이 보드 적용: USB_D+/USB_D−.
- 검사 방법: DRC. KiCad 차동쌍 "max uncoupled length / skew" 규칙 `(constraint skew (max 1.27mm))` + 스크립트(구불 위치가 끝에서 몇 mm 안인지).

## B-16 USB 쌍과 다른 신호 사이 간격: 일반 ≥ 0.76mm(30mil), 클록·주기 신호 ≥ 1.27mm(50mil), 쌍 주변은 GND 구리로 감싼다
- 내용: 쌍 바깥 가장자리에서 다른 신호 가장자리까지 ≥ 30mil(0.76mm), I2S MCLK/BCLK·LED 데이터 같은 주기 신호와는 ≥ 50mil(1.27mm). 다른 차동쌍과는 5W 이상(이 보드에는 다른 차동쌍 없음). 그 사이 L1은 GND Pour로 채우고 비아로 L2에 묶는다(B-33).
- 이유: 차동쌍도 이웃 단일 신호에서 오는 결합이 두 선에 똑같지 않으면 차동 잡음이 된다. 주기 신호는 고조파가 한 주파수에 몰려 있어 방사 검사에서 눈에 띈다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 3.1절(p9) 5W, 다른 신호 30mil, 클록·주기 신호 50mil; Table A-1(p16) 같은 값
- 근거 2: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, 트레이스 주변을 GND 구리로 감쌈
- 근거 3: [TUSB4020BI Datasheet, TI](https://www.ti.com/document-viewer/TUSB4020BI/datasheet/GUID-3B45B710-FCCC-4277-B899-908971F65414) — 쌍 사이 신호 폭의 5배 이상
- 신뢰도: 강함 (수치는 TI, 감싸기는 Espressif)
- 이 보드 적용: USB_D± 와 I2S(MCLK/BCLK/LRCK/DIN/DOUT), LED_DATA, I2C, 엔코더 신호.
- 검사 방법: DRC. KiCad Custom rule `(rule usb_clear (condition "A.NetClass=='USB' && B.NetClass!='USB'") (constraint clearance (min 0.76mm)))`, 클록 넷 클래스와는 1.27mm.

## B-17 USB 쌍의 비아는 최소(가능하면 0개, 최대 선당 4개), 두 선 같은 수, 비아마다 GND 귀환 비아 한 쌍
- 내용: USB4105는 표면 실장 신호 핀이므로 L1에서만 배선해 비아 0개를 목표로 한다. 불가피하면 D+·D− 비아 수를 같게, 같은 위치에 대칭으로. 각 전환점에 GND 귀환 비아 한 쌍을 신호 비아 가까이(TI 기준 중심 간 200mil=5.08mm 이내, 가까울수록 좋음). 이 보드는 L1→L4로 가면 기준이 L2→L3로 바뀌므로 귀환 비아가 꼭 필요하다(B-29).
- 이유: 비아는 임피던스 불연속이고, 층을 바꾸면 귀환 전류도 다른 면으로 건너가야 한다. 가까운 GND 비아가 없으면 귀환 전류가 먼 곳을 돌아 루프가 커지고 공통 모드 방사가 는다.
- 근거: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, "add a pair of ground return vias at each transition point"
- 근거 2: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 2.4절(p8) 스티칭 비아 200mil 이내, 3.5절(p10) 표면 실장 리셉터클은 상층 연결, 3.9절(p12) 비아 수 동일, Table A-1 USB2.0 선당 비아 4개 이하
- 신뢰도: 강함
- 이 보드 적용: USB_D±.
- 검사 방법: 스크립트. 쌍 넷의 비아 수(선별·합계), D+/D− 비아 수 같음, 각 신호 비아에서 가장 가까운 GND 비아 거리(목표 ≤ 1mm, 한계 5.08mm).

## B-18 USB 쌍 아래 기준면(L2)은 끊김 없이 연속, 공백에서 1.5W 이상, 면 가장자리에서 떨어뜨린다
- 내용: 쌍 전 구간 아래 L2가 끊기지 않게(분할·슬롯·비아 반공(antipad) 줄 금지). 기준면 공백에서 ≥ 1.5W. TI는 면 가장자리에서 ≥ 90mil(2.29mm)을 요구하나, 이 보드는 커넥터가 판 가장자리에 있고 GND Pour가 외곽에서 0.3mm 물러나므로 커넥터 패드 직후 구간만 예외로 두고 그 밖은 지킨다. 전원면 기준은 쓰지 않는다(이 보드는 내층이 GND뿐이라 자동 충족).
- 이유: 기준면에 틈이 있으면 귀환 전류가 틈을 돌아가며 루프가 커져 방사·지연·이웃 결합이 생긴다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 2.4절(p6) 분할·공백 위 배선의 네 가지 문제, 3.2절(p9) "≥ 90 mils from the edge of the reference plane", 1.5W
- 근거 2: [ESP32-S3 Hardware Design Guidelines, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, 연속 기준층(GND 권장)
- 근거 3: [TS5USBC400 Datasheet 11.1 Layout Guidelines, TI, SCDS374A](https://ti.com/document-viewer/TS5USBC400/datasheet/layout) — 끊김 없는 GND 면 위, 분할 횡단 금지
- 신뢰도: 강함(연속) / 조건부(90mil 가장자리 — 작은 원형 판·가장자리 커넥터에서는 전 구간 충족 불가)
- 이 보드 적용: USB_D± 전 구간 아래 L2, 커넥터 근처 외곽.
- 검사 방법: 스크립트. 쌍 트레이스를 L2에 투영해 아래 구리가 없는 구간 길이(0이어야 함), 트레이스–L2 공백 최소 거리 ≥ 1.5W, 트레이스–판 외곽 거리(2.29mm 미만 구간 길이 보고).

## B-19 USB 쌍에는 스텁·테스트포인트를 두지 않고, 꺾임은 135° 이상 또는 원호, 쌍은 끝까지 나란히
- 내용: 쌍 위 테스트포인트·분기 0개. 부품(직렬 R, ESD)은 쌍 위에 직렬로 지나가게(flow-through). 꺾임은 135° 이상(두 번의 45°) 또는 원호, 좌우 꺾임 수를 비슷하게. 패키지 탈출·커넥터 진입 외 구간에서 두 선은 대칭·평행.
- 이유: 스텁은 반사·공진을 만들고, 비대칭 구간은 차동→공통 모드 변환을 일으킨다. 참고로 Bogatin 경험칙은 허용 스텁 길이 Len[in] < 0.3/BR[Gbps]이라 FS 12Mbps에서는 길이 문제는 작지만, 테스트포인트 패드는 ESD 주입점이 되므로 두지 않는다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 3.2절(p9) "Do not place probe or test points on any high-speed differential signal.", 3.3절 대칭, 3.11절(p13) 135°, Table A-1 스텁 0개
- 근거 2: [TUSB4020BI Datasheet, TI](https://www.ti.com/document-viewer/TUSB4020BI/datasheet/GUID-3B45B710-FCCC-4277-B899-908971F65414) — 90° 금지, 135° 이상, 좌우 꺾임 균형
- 근거 3: [How long a stub is too long? Rule of Thumb #18, Eric Bogatin, EDN 2014-10-23](https://www.edn.com/electronics-blogs/all-aboard-/4436423/how-long-a-stub-is-too-long--rule-of-thumb--18)
- 신뢰도: 강함
- 이 보드 적용: USB_D±.
- 검사 방법: 스크립트. 쌍 넷의 패드 수(직렬 부품·커넥터·ESD·칩 외 패드 0), T자 분기 0, 각 꺾임 각도 ≥ 135°.

## B-20 USB 직렬 저항(22/33Ω)은 ESP32 쪽 가까이, 두 선 대칭으로
- 내용: Espressif 권장 직렬 저항(초기값 22/33Ω)과 예비 캡 자리를 칩 쪽 가까이 둔다. 두 저항은 쌍 간격을 유지한 채 나란히(대칭). 쌍 위 SMD는 0603(인치)=1608(미터) 이하, TI는 0402(인치)=1005 권장.
- 이유: 직렬 저항은 구동단 임피던스를 보정하고 에지를 조금 늦춰 방사를 줄인다. 대칭이 깨지면 공통 모드가 생긴다. 패드가 클수록 용량성 불연속이 크다.
- 근거: [ESP32-S3 Hardware Design Guidelines — Schematic Checklist, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — USB 절, "initial value can be 22/33 Ω", 칩 가까이
- 근거 2: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 3.10절(p12) SMD 최대 0603, 0402 이하 강력 권장, 대칭 배치
- 신뢰도: 조건부 — 저항 유무·값은 회로 단계 결정. TI 0402 권장은 사용자 1608 기본 규칙과 부딪힌다(논란 표).
- 이 보드 적용: USB_D± 직렬 R(있으면).
- 검사 방법: 스크립트. 직렬 R 패드–ESP32 USB 핀 거리(직렬 R–ESD 거리보다 작아야 함), 두 R의 중심 좌표가 쌍 방향으로 정렬(어긋남 ≤ 0.1mm).

## B-21 ESD(TPD4E05U06)는 커넥터에 가장 가깝게, 신호는 커넥터→TVS 핀으로 곧게 지나가고(flow-through), 그 구간에 비아·분기·보호 안 된 신호를 두지 않으며, TVS GND 핀 바로 옆에 GND 비아
- 내용:
  - TPD4E05U06은 USB4105 D± 핀에 가장 가깝게, 보호 대상(ESP32)은 TVS보다 훨씬 멀리(L4 ≫ L1).
  - D±는 커넥터 핀에서 TVS 보호 핀으로 바로 지나간다(TVS를 가지 끝에 다는 스텁 금지). DQA 패키지는 NC 핀(6, 7, 9, 10)을 이용한 직선 관통 배선을 지원한다.
  - 커넥터–TVS 구간에는 비아를 두지 않는다. 불가피하면 TVS를 먼저 거친 뒤 비아.
  - 커넥터–TVS 구간 옆으로 보호 안 된 신호를 지나가게 하지 않는다(그 구간이 ESD 방사원).
  - 그 구간 꺾임은 원호, 불가하면 45°까지.
  - TVS GND 핀(3, 8)은 L1 GND Pour에 직접, 바로 옆에 L2/L3로 가는 비아(TI 예시는 4개). 비아 지름·드릴은 가능한 크게.
- 이유: 8kV 접촉 방전에서 di/dt ≈ 30A/0.8ns = 4×10¹⁰A/s라 0.25nH만 있어도 10V가 더해진다. 스텁·비아·GND 경로 인덕턴스가 그대로 보호 대상에 걸리는 전압이 된다. 꺾인 모서리는 전계가 몰려 결합·방사가 커진다.
- 근거: [ESD Protection Layout Guide, TI, SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) — 2.1~2.4절(p4–8), "Place the TVS as near to the connector as design rules allow", 0.25nH→10V 예시, 4개 스티칭 비아 그림
- 근거 2: [TPD4E05U06 Datasheet, TI, SLVSBO7O](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf) — 7.4.1 Layout Guidelines(p16) 커넥터 가까이·보호 안 된 신호 분리·둥근 모서리, 4.2 Pin Functions(p4) NC는 직선 관통용, 6.3.9 Easy Flow-Through Routing(p12); 로컬 사본 `05-Datasheet/TPD4E05U06DQAR/`
- 근거 3: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 3.13·3.14절(p14–15) flow-through 소자 선택, 커넥터 가까이, ESD 패드 아래 60% 공백(HS 이상 고속용 — 이 보드 FS에는 적용 안 함, 논란 표)
- 근거 4: [Introduction to USB hardware and PCB guidelines using STM32 MCUs, ST, AN4879 Rev 13](https://www.st.com/resource/en/application_note/an4879-introduction-to-usb-hardware-and-pcb-guidelines-using-stm32-mcus-stmicroelectronics.pdf) — 3.1.1절(p14) ESD 보호 칩을 USB 커넥터에 가능한 가깝게
- 신뢰도: 강함 (TI·ST 일치, 해당 부품 데이터시트 포함)
- 이 보드 적용: TPD4E05U06 ↔ USB4105-GF-A D±. 4채널 중 2채널은 USB D±, 남는 채널은 CC1/CC2 등에 쓸지 회로 확인 필요.
- 검사 방법: 스크립트. (1) TVS 패드–커넥터 D± 패드 경로 길이 < TVS–ESP32 경로 길이의 1/3(사내 제안 비율, 출처 없음), (2) 커넥터 패드–TVS 패드 사이 쌍 넷에 비아 0, (3) TVS 보호 핀에 붙는 트레이스가 관통형인지(패드에 들어오는 트레이스와 나가는 트레이스가 같은 패드/같은 넷 핀 쌍), (4) 커넥터–TVS 구간 0.76mm 안에 다른 넷 트레이스 없음, (5) TVS GND 패드에서 최근접 GND 비아 ≤ 0.5mm·개수 ≥ 2.

## B-22 USB-C 리셉터클 쉘은 여러 점에서 PCB GND 면에 짧게 연결한다
- 내용: USB4105-GF-A 쉘 탭 전부를 GND Pour에 직접 납땜·연결하고 각 탭 옆에 L2/L3 GND 비아를 여러 개 둔다. 미드플레이트(있다면)는 3개 이상의 다리로 GND. 금속 케이스가 있으면 쉘을 케이스에 연결(이 제품 케이스는 플라스틱으로 추정 — 해당 없음 가능).
- 이유: 케이블 차폐 전류가 쉘에서 PCB GND로 넓게 들어가야 케이블이 안테나가 되지 않는다. 연결점이 적으면 그 점의 인덕턴스로 쉘과 GND 사이에 전압이 생겨 공통 모드 방사가 된다.
- 근거: [USB Type-C Cable and Connector Specification R2.0, USB-IF, 2019-08](https://www.usb.org/document-library/usb-type-cr-cable-and-connector-specification-revision-20-august-2019) — 3.10.1 EMC Management(Informative)(p134–135), "sufficient connection points to the system PCB GND plane"; 로컬 사본 `05-Datasheet/USB-TypeC-Spec/` p134–135
- 근거 2: [ESD Protection Layout Guide, TI, SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) — 3절(p9) 커넥터 접지 쉴드 가까이 섀시 나사
- 신뢰도: 강함 (USB-IF 규격, 단 "Informative" 절)
- 이 보드 적용: USB4105-GF-A 쉘 탭 4개.
- 검사 방법: 스크립트. 쉘 패드가 GND 넷인지, 쉘 패드별 1mm 안 GND 비아 수 ≥ 2.

---

## 4. 사용자 규칙 "differential pair는 2W rule" — 정의 정리

## B-23 이 하네스에서 "2W"는 쌍 바깥 간격(쌍 ↔ 다른 신호, 가장자리 간 ≥ 2W)으로 정의하고, 쌍 안 간격은 90Ω 임피던스로 정한다
- 내용: 출처마다 nW의 기준이 다르다(아래 표). 이 보드에서 "쌍 안 간격 = 2W"로 하면 보통 폭(W 0.27~0.33mm)에서는 103~113Ω이 되어 90Ω에서 벗어나고, 90Ω을 맞추려면 W ≈ 0.40mm·S 0.80mm(마스크 포함 89.2Ω, 쌍 전체 폭 약 1.6mm)로 커진다(맨 위 계산표). 그래서 다음처럼 정한다.
  - 쌍 안 간격 S: 90Ω 계산값(권장 W 0.27 / S 0.20mm, 마스크 포함 90.3Ω)으로 고정. 사용자가 "쌍 안 2W"를 뜻했다면 W 0.40 / S 0.80mm 안을 쓴다.
  - 쌍 ↔ 다른 신호: 가장자리 간 ≥ max(2W, 0.76mm[TI 30mil]) — 권장 W 0.27mm면 0.76mm가 지배(같은 폭 이웃이면 중심 간 약 1.0mm ≈ 4.9H, Johnson 식 K ≈ 4%).
  - 쌍 ↔ 클록·주기 신호: ≥ 1.27mm(TI 50mil).
  - 쌍 ↔ 다른 차동쌍(생기면): ≥ 5W(TI).
- 출처별 정의 비교:

  | 출처 | 규칙 | 기준 | 대상 |
  |---|---|---|---|
  | Bogatin, EDN RoT #20 (2014) | 가장자리 간 > 2×선폭 → 이웃 하나당 NEXT ≈ 2.5% | 가장자리 간(gap) | 50Ω 단일 신호 사이 |
  | TI SCAA082A 1.4절(p8) | 이웃 트레이스를 선폭 2배 이상 떨어뜨림, 2.5절(p17) "2~3배" | 기준 명시 없음 | 일반 트레이스 사이 |
  | TI SPRAAR7J 3.1절 | 5W | 쌍과 쌍 사이 | 고속 차동쌍 사이 |
  | Altium 시뮬레이션(Z. Peterson) | 1W·2W·3W | 가장자리 간 | 쌍과 쌍 사이(쌍 안 S=W) |
  | JLCPCB 블로그(2차) | 3W = 중심 간 3W(가장자리 2W) | 중심 간 | 일반 |
  | impedancecalculator.com(2차) | 3W = 가장자리 3W(중심 4W) | 가장자리 간 | 일반 |
  | LearnEMC QOTW 2025-09-29 | 3W는 오해 소지, 3H가 낫다(최악 −20dB 이하) | 높이 기준 | 일반 |
  | Johnson, Noise Isolation | K = 1/(1+(D/H)²) | 중심 간 D, 기준면 높이 H | 평행 트레이스 |
- 이유: 크로스토크는 선폭이 아니라 "간격 / 기준면 높이"에 좌우된다(Johnson, LearnEMC). 마이크로스트립에서 50Ω 선폭은 높이의 약 1.7~2배라 "2W 가장자리 간격"은 대략 "중심 간 3W ≈ 5H"에 해당해 크로스토크가 몇 % 수준으로 떨어진다. 쌍 안 간격은 결합도(임피던스·공통 모드 억제)를 정하는 값이라 크로스토크 규칙과 섞으면 안 된다.
- 근거: [How far is far enough? Rule of Thumb #20, Eric Bogatin, EDN 2014-11-24](https://www.edn.com/electronics-blogs/all-aboard-/4437717/how-far-is-far-enough--signal-line-spacing-for-acceptable-near-end-crosstalk--rule-of-thumb--20) — "keep the edge-to-edge spacing greater than two times the line width"
- 근거 2: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 3.1절(p9) 5W·30mil·50mil
- 근거 3: [EMC Question of the Week 2025-09-29, LearnEMC](https://learnemc.com/qotw-250929) — "3H is a much better guideline."
- 근거 4: [Differential Crosstalk and Differential Pair Spacing, Altium (Z. Peterson)](https://resources.altium.com/p/differential-crosstalk-and-spacing-between-differential-pairs) — 가장자리 간 1W/2W/3W 비교(2차, 시뮬레이션)
- 신뢰도: 조건부 — "2W"가 사용자의 의도(쌍 안인지 쌍 바깥인지)와 같은지 사용자 확인이 필요하다.
- 이 보드 적용: USB_D± (이 보드 유일한 차동쌍). 스피커 OUTP/OUTN도 차동 출력이지만 임피던스 제어 대상은 아님.
- 검사 방법: DRC. 쌍 클래스 내부 간격은 차동쌍 규칙(gap 고정), 쌍 ↔ 타 넷 clearance는 Custom rule로 max(2W, 0.76mm).

## B-24 일반 신호 간 크로스토크 간격은 기준면 높이 H(0.21mm) 기준으로 정한다 — 3H 이상, 민감 신호는 10H
- 내용: Johnson의 최악 결합 계수 K = 1/(1+(D/H)²) (D: 중심 간 거리, H: 기준면까지 높이). 이 보드 H = 0.2104mm에서:

  | 중심 간 D | D/H | K | dB |
  |---|---|---|---|
  | 0.42mm (2H) | 2 | 20% | −14 |
  | 0.63mm (3H) | 3 | 10% | −20 |
  | 1.05mm (5H) | 5 | 3.8% | −28 |
  | 2.1mm (10H) | 10 | 1.0% | −40 |
  | 4.2mm (20H) | 20 | 0.25% | −52 |

  기본: 고속·클록 신호와 다른 신호 중심 간 ≥ 3H(0.63mm). 아날로그(마이크·OPA2320 입력)와 잡음원(클록, D급 출력, 전원) 사이 ≥ 10H(2.1mm) 목표.
- 이유: 간격이 H보다 커지면 크로스토크는 간격의 제곱에 반비례해 빠르게 준다(간격 2배 → 1/4). 기준면이 가까운 4층 판(H 0.21mm)은 2층 판(H 1.5mm)보다 같은 거리에서 크로스토크가 훨씬 작다.
- 근거: [Noise Isolation, Howard Johnson, High-Speed Digital Design Online Newsletter Vol.2 Issue 13](https://sigcon.com/Pubs/news/2_13.htm) — 공식 K = 1/(1+(D/H)²), D/H=100에서 1/10,000(80dB)
- 근거 2: [Mitigating Crosstalk, Howard Johnson, Vol.6 Issue 01](https://sigcon.com/Pubs/news/6_01.htm) — S > H에서 "roughly quadratically" 감소
- 근거 3: [EMC Question of the Week 2025-09-29, LearnEMC](https://learnemc.com/qotw-250929) — 3H에서 최악 −20dB 이하
- 신뢰도: 강함(경향·식) / 조건부(−40dB 목표는 사내 제안값)
- 이 보드 적용: I2S, LED_DATA, I2C, 엔코더, 마이크 아날로그, OPA2320 입력·출력, 앰프 출력.
- 검사 방법: DRC. 넷 클래스 쌍별 clearance(가장자리 간 = D − W)로 변환해 Custom rule로 넣는다. 예: W 0.2mm면 3H 중심 간 → 가장자리 0.43mm.

---

## 5. 고속 단일 종단 신호 (I2S MCLK·BCLK, SK6812 데이터, SPI급)

## B-25 배선이 전기적으로 길면 구동단 바로 옆에 직렬 종단 저항을 둔다 — 임계 길이 = 상승 시간 기준
- 내용: Bogatin 기준 "전송선으로 다뤄야 하는 길이": TD > RT/3 ⇔ Len[in] > 2×RT[ns] (εr≈4 기준 6in/ns). 이 보드 L1 마이크로스트립(계산 εeff ≈ 3.05, 속도 ≈ 172mm/ns)으로 바꾸면 Len[mm] > 57×RT[ns]. Johnson은 지연이 상승 시간을 넘으면 거의 항상 종단이 필요하고, 보수적으로 1/4~1/6에서 종단한다고 정리한다.

  | 구동 상승 시간 RT | Bogatin 임계(RT/3) | 보수적(RT/6) |
  |---|---|---|
  | 1 ns | 57 mm | 29 mm |
  | 2 ns | 115 mm | 57 mm |
  | 5 ns | 287 mm | 143 mm |

  ESP32-S3 GPIO의 상승 시간은 데이터시트에서 찾지 못했다(미확인). 판 지름이 55mm이므로 RT ≤ 1ns급 구동(MCLK·BCLK, SN74LVC1T45 출력)에서 30mm 넘는 배선은 직렬 종단 대상으로 본다. 직렬 저항(보통 22~33Ω급, 값은 회로 단계)은 구동 핀 가까이. 몇 mm 이내라는 수치는 1차 자료에서 찾지 못했다 — 사내 기본값으로 "구동 핀–저항 패드 ≤ 3mm(=RT 1ns 임계의 약 1/20)"을 제안한다.
- 이유: 저항이 수신단 쪽에 있으면 구동 핀–저항 사이가 종단 안 된 전송선으로 남아 반사가 그대로 일어난다. 구동단 바로 옆 저항은 구동 임피던스를 선로 임피던스에 맞춰 반사를 흡수하고, 에지를 조금 늦춰 고조파(방사)를 줄인다.
- 근거: [The Critical Length of a Transmission Line, Eric Bogatin, 2004-10-01](https://www.polarinstruments.com/support/cits/Critical_length.pdf) — 초록·결론(p1, p8) "longer than 2 x the rise time"
- 근거 2: [Terminator Crazy, Howard Johnson, Electronic Design 1996-10](https://sigcon.com/Pubs/straight/termcraz.htm) — 지연이 상승 시간을 넘으면 종단, 보수적으로 1/4·1/6
- 근거 3: [AM2752-Q1/AM2754-Q1 (SDAA014) 4.2 McASP Topology, TI](https://www.ti.com/document-viewer/lit/html/SDAA014/GUID-B8B98DC4-5C04-439E-BD60-91EE11B6E8B0) — "series termination resistor on all McASP signals in close proximity the driver"
- 근거 4: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.2.5절(p11) 출력 직렬 저항을 마이컴 가까이, 2.4.3절(p13) 직렬 저항이 마이컴 시스템의 선호 방법
- 신뢰도: 조건부 — 위치 원칙은 강함(TI 두 문서 + Bogatin·Johnson). 거리 수치와 상승 시간은 미확인.
- 이 보드 적용: ESP32 → ES8311 MCLK·BCLK·LRCK·DSDIN, ESP32 → MAX98357A BCLK·LRCLK·DIN, ES8311 → ESP32 ASDOUT(구동은 코덱), ESP32 → SN74LVC1T45 → SK6812 DIN(구동은 레벨 시프터 출력).
- 검사 방법: 스크립트. 넷별 총 길이(구동 핀 → 가장 먼 수신 핀)와 임계 길이 비교, 직렬 R이 있으면 구동 핀–R 패드 거리 ≤ 3mm와 R이 구동 쪽 절반에 있는지.

## B-26 클록(MCLK·BCLK)은 점대점, 분기·스텁 없이, 비아 최소, 가장자리·결정(크리스털)·커넥터에서 멀리, 주변을 GND로 감싼다
- 내용:
  - 한 클록을 두 수신단(ES8311, MAX98357A)에 줄 때 T 분기 금지. 체인(fly-by)으로 차례로 지나가며 가지(스텁)는 짧고 같게, 또는 따로따로 두 개의 직렬 R로 나눈다. TI는 여러 기기 공유에 클록 버퍼를 권한다.
  - 비아는 최소. 층을 바꾸면 GND 귀환 비아(B-29).
  - 판 바깥 가장자리를 따라 잡음 신호를 배선하지 않는다.
  - 커넥터·발진기 주변 같은 곳에서 떨어뜨린다. (모듈 내부 크리스털이라 기판 크리스털 없음.)
  - 클록 주변 L1은 GND 구리로 감싸고 비아로 촘촘히 묶는다(Espressif는 크리스털 클록선에 촘촘한 GND 스티칭, UART도 GND 구리·비아로 감쌈).
  - 꺾임은 45° 두 번 또는 원호(제어 임피던스·빠른 에지 선로에서 직각 금지).
- 이유: 분기마다 임피던스가 바뀌어 반사가 생기고, 클록은 한 주파수에 고조파가 몰려 방사 시험에서 가장 먼저 걸린다. 가장자리 배선은 기준면 가장자리 효과로 전계가 판 밖으로 퍼진다.
- 근거: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 2.6 Clock Distribution(p17–18) "Avoid branches to reduce reflections.", 2.5절(p14, p17) 꺾임·비아
- 근거 2: [PCB Design Guidelines for Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — 2.4.1절(p13) "Never run noisy traces on the outside edge of the board."
- 근거 3: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Crystal·UART 절, 클록선 주변 촘촘한 GND 스티칭 비아, 클록선 비아 없음
- 근거 4: [AM2752-Q1 SDAA014 4.2절, TI](https://www.ti.com/document-viewer/lit/html/SDAA014/GUID-B8B98DC4-5C04-439E-BD60-91EE11B6E8B0) — fly-by 스텁 짧고 균일, 클록 버퍼 권장
- 신뢰도: 강함 (분기 금지·가장자리 회피) / 조건부(직각 금지는 이 속도에서 효과 작음 — 논란 표)
- 이 보드 적용: I2S MCLK(ES8311용, 보통 12.288MHz급), BCLK(ES8311·MAX98357A 공유 가능성), LRCK.
- 검사 방법: 스크립트. 클록 넷의 T 분기(트레이스 노드 차수 ≥ 3) 수, 스텁 길이, 비아 수, 트레이스–판 외곽 최소 거리(제안 ≥ 2mm, 출처 없음), 꺾임 각도.

## B-27 SK6812 데이터선: 각 LED DIN/DOUT에 보호 직렬 저항(데이터시트 권장 약 500Ω), LED마다 디커플링 캡, 레벨 시프터 출력은 짧게
- 내용: SK6812MINI-RGBW 데이터시트는 핫 플러그 보호를 위해 DIN·DOUT에 직렬 저항(LED 간 거리가 짧은 경우 약 500Ω, 실측으로 조정)과 LED마다 디커플링 캡을 요구한다. 데이터 속도 800kbps. SN74LVC1T45 출력선은 짧게(부하 과다 방지), 전원 바이패스 캡.
- 이유: 직렬 저항은 핀 보호와 함께 에지를 늦추어 LED 체인을 따라 도는 데이터선의 고조파 방사를 줄인다. LED는 PWM으로 전류를 크게 바꾸므로 LED마다 캡이 없으면 VBAT_LED가 출렁여 데이터 오류와 방사를 만든다.
- 근거: [SK6812MINI-RGBW Datasheet Rev A/1, OPSCO](http://www.opscoled.com) — 14. 응용 회로(p10) R1·R2 약 500Ω, LED 간 디커플링 필수; 로컬 사본 `05-Datasheet/SK6812MINIRGBW-WS-P6-A/` p10 (웹 URL은 제조사 홈페이지, 문서 직접 링크 미확인)
- 근거 2: [SN74LVC1T45 Datasheet, TI, SCES515N](https://www.ti.com/lit/ds/symlink/sn74lvc1t45.pdf) — 8.4.1 Layout Guidelines(p17) 바이패스 캡, 짧은 트레이스
- 신뢰도: 조건부 — 저항값은 회로 단계 결정이고, 500Ω은 B-25의 22~33Ω 직렬 종단과 목적이 다르다(논란 표).
- 이 보드 적용: SN74LVC1T45 B 출력 → SK6812 ×7 체인, VBAT_LED.
- 검사 방법: 스크립트. 각 LED VDD 패드에서 같은 넷 캡까지 거리, LED DIN 넷에 직렬 R이 있으면 R–LED DIN 거리.

## B-28 꺾임은 45° 두 번 또는 원호로 한다 (EMC 효과는 작다)
- 내용: 고속·제어 임피던스 선로에서 90° 꺾임 대신 45° 두 번 또는 원호. ESD 경로(커넥터–TVS)는 원호 우선(B-21).
- 이유: 모서리는 국부 용량이 늘어 임피던스가 바뀌고 전계가 몰린다. 다만 이 보드의 신호 속도(최대 수십 MHz)에서 직각 모서리 자체의 SI·EMI 영향은 작다고 보는 견해가 있다(Bogatin RoT #24 제목만 확인). ESD 이벤트에서는 TI가 90° 모서리의 전계 집중을 보였다.
- 근거: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 2.5절(p14) "A right angle in a trace can cause more radiation."
- 근거 2: [ESD Protection Layout Guide, TI, SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) — 2.2절(p5) 90° 모서리 전계 7kV 이상
- 신뢰도: 약함(일반 신호) / 강함(ESD 경로)
- 이 보드 적용: 전체. KiCad 기본 45° 배선이면 자동 충족.
- 검사 방법: 스크립트. 트레이스 세그먼트 사이 각도 < 135°(=직각 포함 급꺾임) 개수 보고.

## B-29 신호가 L1↔L4로 층을 바꾸면 신호 비아 가까이에 L2–L3 GND 스티칭 비아를 둔다 (모든 고속 신호)
- 내용: L1 신호의 기준은 L2, L4 신호의 기준은 L3다. 신호 비아로 층을 바꾸면 귀환 전류는 L2에서 L3로 건너가야 하므로 신호 비아 옆에 GND 비아를 둔다. TI 기준 중심 간 200mil(5.08mm) 이내 대칭, 가까울수록 좋다. 고속·클록·USB는 신호 비아 하나당 GND 비아 1~2개를 1mm 안(사내 제안값). 비아를 줄지어 놓아 GND 면에 슬롯(긴 틈)을 만들지 않는다.
- 이유: 두 GND 면 사이를 이어 주는 비아가 멀면 귀환 전류가 면 사이 용량이나 먼 비아를 돌아가며 루프가 커지고, 두 면 사이 공동(cavity) 공진을 자극해 판 전체 잡음이 된다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 2.4절(p8) "within 200 mils (center-to-center, closer is better)"
- 근거 2: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 2.5절(p15–17) 신호 비아 주변 GND 비아(동축 유사 구조), 비아 줄로 GND 면 슬롯 금지
- 근거 3: [ESP32-S3 Hardware Design Guidelines, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, 전환점마다 GND 귀환 비아 한 쌍
- 신뢰도: 강함
- 이 보드 적용: 층을 바꾸는 모든 I2S·LED_DATA·USB·SPI급 신호. 사용자 규칙 PCB-S06(종단 Top/횡단 Bottom)으로 L4 사용이 늘면 이 규칙이 자주 걸린다.
- 검사 방법: 스크립트. 신호 비아마다 최근접 GND 비아 거리(고속 넷 ≤ 1mm 제안, 전체 ≤ 5.08mm), 같은 줄로 늘어선 비아 반공이 겹쳐 L2/L3에 슬롯을 만드는지(반공 간 거리 < 0 검사).

---

## 6. 전원 넷 근처에 고속·아날로그 신호를 두지 않기

## B-30 아날로그 입력(마이크 → OPA2320 입력, 코덱 아날로그 핀)은 전원선·스위칭 노드에서 최대한 멀리 — 목표 중심 간 ≥ 10H(2.1mm)
- 내용: OPA2320 입력 트레이스는 전원선에서 가능한 멀리, 부품은 소자 가까이 모아 기생 오차를 줄인다. ES8311은 레이아웃에서 아날로그 소자로 다룬다(아날로그 영역에 둠). 거리 목표: 전원선·D급 출력·클록과 아날로그 입력 사이 중심 간 ≥ 2.1mm(10H, K≈1%, −40dB). 공간이 없으면 최소 0.63mm(3H, −20dB) + GND 가드(B-32).
- 이유: 마이크 신호는 mV급이고 OPA2320은 광대역 증폭기라 전원선의 리플·과도(LED PWM, 앰프 330kHz, Wi-Fi 송신 버스트)가 용량·유도 결합으로 그대로 증폭된다. 결합량은 (D/H)²에 반비례하므로 거리가 가장 싸고 확실한 대책이다.
- 근거: [OPA320/OPA2320 Datasheet, TI, SBOS513F](https://www.ti.com/lit/ds/symlink/opa320.pdf) — 10.2 Layout Example(p28) Figure 49 주석 "Run the input traces as far away from the supply lines as possible."; 로컬 사본 `05-Datasheet/OPA2320AIDGKT/` p28
- 근거 2: [ES8311 Datasheet, Everest Semiconductor](http://www.everest-semi.com) — p4 전원 주석 "In the layout, chip is treated as a analog device"; 로컬 사본 `05-Datasheet/ES8311/` p4 (웹 문서 직접 링크 미확인)
- 근거 3: [Noise Isolation, Howard Johnson](https://sigcon.com/Pubs/news/2_13.htm) — K = 1/(1+(D/H)²)
- 신뢰도: 조건부 — "멀리"는 강함(부품 데이터시트). 2.1mm 수치는 Johnson 식으로 만든 사내 목표값.
- 이 보드 적용: IM73A135 출력 → OPA2320 입력(+IN/−IN, RF/RG 노드), OPA2320 출력 → ES8311 아날로그 입력, ES8311 마이크 바이어스·VMID.
- 검사 방법: DRC. 아날로그 넷 클래스 ↔ 전원·클록·앰프 출력 넷 클래스 clearance Custom rule(가장자리 간 = 2.1mm − 선폭, 최소 3H).

## B-31 고속 신호를 스위칭 소자·자성 소자·장착 구멍·클록 IC 밑이나 옆으로 지나가게 하지 않는다
- 내용: 고속 차동쌍·클록은 크리스털, 발진기, 스위칭 레귤레이터(이 보드에는 없음), 장착 구멍, 자성 소자(스피커 자석·인덕터), 클록을 쓰는 IC 밑·근처를 피한다. 이 보드에서 스위칭 잡음원은 MAX98357A 출력(330kHz), LED 전류 스위칭, ESP32 모듈(RF 송신)이다. 자석 2개(거치용)도 자성 소자로 본다.
- 이유: 스위칭·자성 소자 주변은 근접장이 강해 지나가는 선에 직접 유도되고, 장착 구멍 주변은 기준면이 끊긴다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 3.2절(p9) "Do not route high-speed traces under or near crystals, oscillators, ..."
- 근거 2: [TS5USBC400 Datasheet 11.1, TI](https://ti.com/document-viewer/TS5USBC400/datasheet/layout) — 공급 바이패스 캡을 D± 트레이스에서 떨어뜨림
- 신뢰도: 강함
- 이 보드 적용: USB_D±, I2S, LED_DATA ↔ MAX98357A 출력·스피커 커넥터, 거치 자석 위치, 나사 구멍, ESP32 모듈 밑.
- 검사 방법: 스크립트. 고속 넷 트레이스와 지정 금지 영역(장착 구멍 둘레, 앰프 출력 넷 둘레 B-24 거리, 모듈 풋프린트) 겹침 검사. KiCad Rule Area(keepout) + DRC로도 가능.

## B-32 전원 넷 옆을 지나야 하면 그 사이에 GND 구리(가드)를 넣고 비아로 L2/L3에 촘촘히 묶는다
- 내용: 사용자 규칙 "배치해야 한다면 gnd shield via 배치"의 구체화. 전원 넷과 고속·아날로그 신호가 L1에서 나란히 가야 하면 그 사이에 L1 GND Pour(가드)를 넣고 GND 비아를 가드 길이 따라 일정 간격으로 둔다. 간격 수치는 1차 자료에서 찾지 못했다 — 사내 제안: ≤ 3mm(=1GHz 공기 중 파장의 1/100, 판 내 파장 기준 약 λ/60) 또는 최소 가드 양끝+중간. 끝이 떠 있는(비아 없는) 가드는 만들지 않는다.
- 이유: 비아로 잘 묶인 GND 가드는 전계를 끊고 귀환 전류를 신호 가까이에 붙인다. 하지만 효과의 상당 부분은 가드를 넣느라 늘어난 간격에서 오며, 비아 없이 떠 있는 가드는 오히려 공진해 결합을 키울 수 있다는 견해가 있다.
- 근거: [Sitara PDN, TI, SPRAC76H](https://www.ti.com/lit/pdf/sprac76) — 3절(p6) 전원 넷 사이 GND guard-band "co-planar shielding" (Figure 3-3)
- 근거 2: [ESP32-S3 Hardware Design Guidelines, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — UART "surrounded by ground copper and ground vias stitching", 크리스털 클록 주변 촘촘한 GND 비아
- 근거 3(반론, 2차): [What Are Guard Traces in PCB Design and Do They Work?, Altium](https://resources.altium.com/p/guard-traces-hit-or-myth) — 효과는 늘어난 간격 덕분이라는 주장 (검색 요약으로만 확인, 본문 미열람)
- 신뢰도: 조건부 — 가드 자체는 두 발행처가 권하지만, 비아 간격 수치는 근거 없음.
- 이 보드 적용: VBAT_LED·VBUS·3V3 옆을 지나는 I2S·마이크·OPA2320 신호.
- 검사 방법: 스크립트. 전원 넷과 고속/아날로그 넷이 B-24 거리 안에서 나란한 구간을 찾고, 그 사이에 GND 구리가 있는지, 그 GND 구리에 비아가 간격 ≤ 3mm로 있는지, 비아 없는 GND 섬(고립 구리)이 없는지.

## B-33 전원 넷 전환·분기 구간, 커넥터–보호 소자 구간을 "보호 안 된 신호 금지 구역"으로 지정한다
- 내용: VBUS(USB·포고) 커넥터 → TPS26621 → BQ25185 IN 구간, USB D± 커넥터 → TPD4E05U06 구간 근처(0.76mm 안)에 다른 신호(특히 아날로그·I2C·엔코더)를 지나가게 하지 않는다.
- 이유: 외부에서 들어오는 ESD·서지·EFT 전류가 보호 소자에 닿기 전 구간을 흐르며 방사하므로, 옆 선은 보호 소자를 거치지 않은 채 그 잡음을 받는다.
- 근거: [ESD Protection Layout Guide, TI, SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) — 2.2절(p5) 커넥터–TVS 구간은 "Keep-Out area for unprotected PCB traces"
- 근거 2: [TPS2662x Datasheet, TI](https://www.ti.com/lit/ds/symlink/tps2662.pdf) — 12.1절(p35) 보호 소자는 보호 대상 가까이·짧게
- 신뢰도: 강함
- 이 보드 적용: USB4105 VBUS·D±, 포고핀 VBUS·GND, 배터리 커넥터.
- 검사 방법: KiCad Rule Area(신호 배선 금지, 해당 넷 예외) 또는 Custom rule(커넥터 패드–보호 소자 패드 사이 다각형 안 타 넷 금지).

---

## 논란 있는 규칙

| 주제 | 주장 A | 주장 B | 이 문서의 선택 |
|---|---|---|---|
| "2W rule"의 뜻 (B-23) | 쌍 안 간격 = 2W (사용자 문구를 그대로 읽은 해석) | 쌍 바깥 가장자리 간격 ≥ 2W (Bogatin RoT #20은 단일 신호 간 가장자리 2W) / 중심 간 3W(=가장자리 2W, JLCPCB 2차) / 가장자리 3W(impedancecalculator 2차) | 쌍 바깥으로 정의. 쌍 안 2W는 보통 폭에서 103~113Ω, 90Ω을 맞추려면 W 0.40/S 0.80mm(폭 1.6mm)가 필요. **사용자 확인 필요** |
| 크로스토크 간격 기준 | nW(선폭 배수, TI 5W·SCAA082 2~3W) | nH(기준면 높이 배수, LearnEMC 3H, Johnson D/H) | H 기준(B-24)으로 계산하고 W 기준 수치는 하한으로만 사용 |
| USB 차동 임피던스 허용 오차 | ±10% (Espressif, TI TUSB4020BI) | ±15% (TI SLLA414A, Microchip AN4451) | ±10%로 설계, ±15%는 판정 한계 |
| USB 쌍 안 길이 차 | 50mil(1.27mm) (TI SPRAAR7 Table A-1, TUSB4020BI) | Espressif 수치 없음, 다른 TI 문서 150mil (검색 요약만, 원문 미확인) | 1.27mm (FS에는 보수적) |
| 기준면 가장자리에서 거리 | ≥ 90mil(2.29mm) (TI SPRAAR7) | 가장자리 커넥터·Ø55 판·외곽 0.3mm Pour 이격으로 커넥터 근처는 불가 | 커넥터 진입 구간만 예외로 보고 |
| ESD 패드 아래 기준면 60% 공백 | TI SPRAAR7 3.14절(USB3 등 수 Gbps용 손실 저감) | 사용자 규칙 "GND Pour는 끊기지 않게", FS 12Mbps에는 이득 없음 | 공백 만들지 않음 |
| 쌍 위 SMD 크기 | TI: 0603(인치) 이하, 0402(인치) 강력 권장 | 사용자 규칙: 1608(=0603인치) 기본 | 1608 허용(TI 한계 안), FS라 영향 작음 |
| TPS7A8101 접지 | 데이터시트: VIN·VOUT 접지면을 나누고 GND 핀에서만 연결 | 사용자 규칙: GND Pour는 끊지 않음, 내층 GND 전면 | 내층은 안 나눔. L1에서 CIN·COUT GND를 LDO GND 핀으로 먼저 모은 뒤 비아 (B-05) |
| 전원 배선 층 | Espressif: 전원은 내층(4층 예 L3 POWER)으로 | 사용자 사양: 내층 GND 전용 | 외층 넓은 트레이스·국부 Pour + GND 감싸기 (B-09) |
| 트레이스 전류 기준 | IPC-2221(보수적, Jouppi가 전력 관점에서 권장) | IPC-2152(판 내 시험, 면이 있으면 훨씬 큰 전류) | 2221 외층 ΔT 10°C를 기본, 공간 부족 시 2152 검토 |
| 직렬 저항 값 | 직렬 종단 22~33Ω급(TI·Espressif USB) | SK6812 데이터시트 보호 저항 약 500Ω | 회로 단계 결정 사항. 배선은 위치만 검사 |
| 종단이 필요한 길이 | Bogatin: TD > RT/3 (Len[in] > 2·RT[ns]) | Johnson: TD > RT면 거의 항상, 보수적으로 RT/4~RT/6 | 표에 둘 다, 30mm(RT 1ns, RT/6)를 검사 기준 |
| 직각 꺾임 | TI SCAA082: 방사 증가, 피하라 | 수십 MHz 이하에서는 영향 미미하다는 SI 견해(Bogatin RoT #24, 제목만 확인) | 약함으로 분류, ESD 경로만 강함 |
| GND 가드 트레이스 | TI SPRAC76·Espressif: GND 구리+비아로 감쌈 | Altium: 효과는 간격 덕, 떠 있는 가드는 역효과 | 비아로 묶은 Pour만 허용, 떠 있는 가드 금지 |

## 미확인·못 찾은 것

- USB 2.0 규격 원문(90Ω ±15% 원 문장)과 USB-IF "High Speed USB Platform Design Guidelines" 원문 — usb.org 링크 404, Scribd 사본만 있음. 90Ω ±15%는 TI·Microchip 문서로만 확인.
- IPC-2221·IPC-2152 원문 — 유료. 상수(0.048/0.024, 0.44, 0.725)는 계산기 2차 자료(DigiKey 검색 요약)로 확인, 페이지 본문은 열지 못함.
- 비아 전류 용량 — 비아 통을 트레이스로 보고 IPC-2221을 적용한 추정 방법을 직접 서술한 1차 자료를 못 찾음.
- Microchip AN26.2 / AN26.21(USB 허브 레이아웃) — microchip.com 403, 대학 미러는 봇 차단 페이지. "다른 신호는 차동 간격의 3배 이상"(AN26.21) 문장은 검색 요약으로만 봄.
- ADI MT-101(Decoupling Techniques), AN-1368 원문 — analog.com 접속 실패(응답 없음). 페라이트 비드 내용은 AllAboutCircuits 재게재본(ADI 저자)으로 확인.
- Intel AN 958 / 683624(크로스토크 6H·7H, 실장 인덕턴스 표) — 페이지가 404로 리디렉트.
- Henry Ott 기술 팁(hottconsultants.com) — 다른 도메인(hotelelconsultants.net)으로 리디렉트되어 안전을 위해 따라가지 않음.
- Howard Johnson 가드 트레이스 글, Bogatin RoT #24(모서리)·#21(FEXT) 본문 — 열지 못함(제목만).
- 직렬 종단 저항을 "구동 핀에서 몇 mm 안"에 둘지에 대한 1차 수치 — TI SDAA014·SZZA009·SNAA377 모두 "가깝게"만 있음. 3mm는 사내 제안값.
- ESP32-S3 GPIO 상승·하강 시간 — 모듈 데이터시트에서 찾지 못함. 임계 길이 판단에 필요하므로 측정 또는 Espressif 문의 필요.
- JLCPCB 임피던스 계산기의 실제 결과 — 웹 앱이라 받지 못함. 맨 위 표는 자체 2D 유한차분 계산(±5% 추정)이며 주문 전 계산기로 확인해야 함.
- USB4105-GF-A 쉘 탭 개수·미드플레이트 유무 — 커넥터 도면 확인 안 함(B-22 검사 전에 풋프린트로 확인).
- Codex 교차 검증 — 이 담당(B) 범위에서는 수행하지 않음. 메인에서 일괄 수행 필요.
