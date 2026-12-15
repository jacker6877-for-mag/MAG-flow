# 데이터시트 모델 시험: TLV75533PDQNR (2026-12-15)

설계 `docs/superpowers/specs/2026-12-15-sch-verify-proof-design.md` 7장 1번의 시험이다. 질문은 하나다: 데이터시트 표만으로 회로 증명에 쓸 만한 ngspice 모델이 나오는가.

- 대상: TLV75533PDQNR (TI, 500mA LDO, 3.3V 고정, 능동 방전, DQN X2SON-4)
- 데이터시트: SBVS320D (2017-11 초판, 2024-09 개정 D), PDF 51쪽
- 산출물: `shared/spice/TLV75533PDQNR/ds/` (`extract.yaml`, `model.lib`, `model.yaml`, `checks.yaml`, `checks/*.cir` 22개)
- 최종 결과: `lint` 정상, `check` **fail** (behavior 2/4 일치, input 20/22 일치, error 0), `status` **fail**

아래에서 "실행해 확인"은 도구나 ngspice를 실제로 돌린 결과이고, "읽음"은 PDF나 코드를 읽고 판단한 것이다.

## 1. 추출

| 표 | 줄 수 | 쪽 |
|---|---|---|
| 핀 기능 (표 4-1) | 20 | 3 |
| 절대 최대 정격 (5.1) | 5 | 4 |
| 권장 동작 조건 (5.3) | 8 | 4 |
| 열 정보 (5.4) | 29 | 5 |
| 전기 특성 (5.5) | 61 | 5–6 |
| 합계 | 123 | |
| 그래프 곡선 (`curves`) | 5 | 9–11 |

- 전기 특성은 품번과 관계없이 표 전체를 옮겼다(다른 출력 전압의 드롭아웃 30줄 포함). 이 품번에 해당하지 않는 줄은 `conditions`에 그렇게 적었다.
- 옮기지 않은 것: ESD 등급 표(5.2, 이번 범위의 다섯 표가 아님), 열 패드 줄(칸이 숫자가 아니라 `Pad`/`—`), 출력 전압 절대 최대의 MAX 칸(`VIN + 0.3`, 숫자가 아니라 null로 두고 조건에 적음).
- 그래프는 모델과 검수가 쓰는 5개만 옮겼다. 그림 5-13 드롭아웃, 그림 5-22 EN 문턱(상승·하강), 그림 5-25 방전 저항, 그림 5-26 폴드백이며, 모두 25°C 곡선의 눈금을 눈으로 읽었다.
- 걸린 시간은 정확히 재지 않았다. 추출·모델·검수 회로·디버깅을 합쳐 한 세션(수 시간)이 들었다. 마지막 `lint → check → crosscheck → status` 실행 자체는 8초였다(실행해 확인).

### 읽기가 불확실했던 곳
1. **출력 정확도**: "VOUT ≥ 1.0V, DQN package ±1.2%" 줄에는 온도 범위가 없다. 바로 위 줄은 −40~85°C다. 표 머리의 −40~125°C로 읽었지만 확실하지 않다. 그래서 모델은 패키지와 관계없는 "VOUT ≥ 1V ±1.5%" 줄(더 넓은 쪽)을 썼다.
2. **VLO**: 표 문구가 "EN pin low voltage (enabled)"이다. 핀 표와 6.3.2 설명으로 보아 꺼짐 문턱(MAX 0.3V)으로 읽었다.
3. **드롭아웃 측정 조건**: 표에 VIN을 얼마로 두고 재는지 없다. 검수에서는 VIN = VOUT(NOM) = 3.3V로 두었다(조절 목표보다 낮아 반드시 드롭아웃).
4. **tSTR 550µs**: 시작·끝 기준이 없다. "EN 0.5V 상승부터 VOUT 99%까지"로 정했다(내 해석).
5. **그림 5-26 세로축**: 단위가 "mV"로 인쇄되어 있으나 눈금(0~3.5)으로 보아 V다.
6. **그림 조건의 VIN**: 그림 5-25·5-26의 VIN은 그림 머리 조건 VOUT(NOM)+0.5V = 3.8V로 읽었다. 그림 자체에는 VIN이 적혀 있지 않다.
7. **추출 중 잘못 쓴 주석**: 처음에 "DQN에는 열 패드가 없다"는 주석을 썼다. 직접 대조에서 표 4-1의 DQN 칸이 `Pad`임을 확인하고 고쳤다. 값이 아니라 주석이었다.

## 2. 모델이 담은 것 / 담지 못한 것

담은 것 (파라미터 15개, 각각 최소·전형·최대를 따로 고를 수 있음):

| 동작 | 파라미터 | 출처 |
|---|---|---|
| 출력 전압·정확도 | VOUT_NOM 3.3V, VOUT_ACC ±1.5% | 표 8-1 품번 규칙(derive), 전기 특성 5쪽 |
| 드롭아웃 | RDO typ 0.3Ω, max 0.476Ω | VDO 150/238mV ÷ 0.5A (derive) |
| 부하 레귤레이션 | ROUT 0.036V/A | 전기 특성 5쪽 (DQN) |
| 전류 제한·폴드백 | ICL 0.56/0.72/0.865A, ISC 0.355A, VFB_KNEE 0.4 | 전기 특성 5쪽, 본문 6.3.3(derive) |
| 대기·셧다운 전류 | IQ 14/25/40µA, ISHDN 0.1/1µA | 전기 특성 5쪽 |
| EN 문턱·히스테리시스 | VEN_ON 0.702V(max 1.0V), VEN_OFF 0.676V(min 0.3V) | 그림 5-22(typ) + VHI/VLO(한계) |
| UVLO | VUVLO 1.21/1.3/1.44V, 히스테리시스 40mV | 전기 특성 6쪽 |
| 켜짐 시간 | TSTR 550µs (선형 상승) | 전기 특성 6쪽 (정의는 해석) |
| 능동 방전 | RPD 120Ω | 전기 특성 6쪽 |

담지 못한 것 (`model.yaml`의 `limits` 11개):
- 저전류 드롭아웃 모양과 실제 폴드백 곡선 모양
- 열 차단과 접합 온도(열 모델 없음)
- PSRR·잡음·과도 응답(내부 보상 미공개)
- 라인 레귤레이션
- 접지 전류의 부하 의존
- EN 핀 전류
- 역전류
- 낮은 VIN에서 방전 스위치가 꺼지는 것
- tSTR 정의가 해석이라는 점
- 정전류 부하 기동 실패(모델도 그렇게 동작함)

### 본문 숫자 목록 (lint가 보지 않는 곳)
`model.lib` 본문에 직접 쓴 숫자는 0·1과 아래 보조값뿐이다. 모두 파일 머리 주석에 `[보조n]`으로 적었다.

| 표시 | 값 | 이유 |
|---|---|---|
| 보조1 | 스위치 ron=1, roff=1e12 | EN·UVLO 논리 신호 enx를 0/1로 만듦 |
| 보조2 | RENX 1e6 | enx 노드 기준 저항. 켜짐 0.999998, 꺼짐 1e-6. 부작용: 켜짐 상태에서 방전 경로로 약 55nA가 새어 IQ가 25.058µA로 측정됨(+0.23%) |
| 보조3 | BSS 추종 컨덕턴스 1e6 | 소프트 스타트 노드가 enx를 약 1µs 시정수로 따라감 |
| 보조4 | RLEAK 1e9 | OUT 누설. 무부하 DC에서 패스 전류가 0 꺾임점에 걸려 행렬이 특이해지는 것을 막음 |
| 보조5 | RSS 1e6 | 소프트 스타트 노드의 DC 경로. 기울기 0인 가지에서 행렬이 특이해지는 것을 막음 |
| 보조6 | 역방향 기울기 1e-6 | 패스 전류 max(x, x·1e-6). 0 꺾임점의 기울기 0을 없앰 |

보조4~6과 보조3의 현재 형태는 첫 시험에서 DC 해석이 수렴하지 않아 넣었다(4장 결함 a). 이 수정 동안 기대값과 허용 오차는 바꾸지 않았다.

## 3. 검수 결과 (실행해 확인)

허용 오차는 실행 전에 정했다: 표 값 eq 2%, 표 한계 le/ge 1%, 그래프 점 10%.

| 항목 | 종류 | 코너 | 기대 | 측정 | 판정 |
|---|---|---|---|---|---|
| acc_min | input | VOUT_ACC min | ≥ −1.5% | −1.50127% | match |
| acc_max | input | VOUT_ACC max | ≤ 1.5% | 1.49869% | match |
| vdo_500_typ | input | typ | 150mV | 150.0mV | match |
| vdo_500_max | input | RDO max | ≤ 238mV | 238.0mV | match |
| vdo_200_graph | behavior·graph | typ | 60mV | 60.0mV | match |
| vdo_100_graph | behavior·graph | typ | 37mV | 30.0mV | **mismatch** |
| icl_typ | input | typ | 720mA | 720.0mA | match |
| icl_min | input | ICL min | ≥ 560mA | 560.0mA | match |
| icl_max_rdo_max | behavior | ICL max + RDO max | 865mA | 865.0mA | match |
| icl_graph_3v0 | input·graph | typ | 668mA | 720.0mA (+7.8%) | match |
| isc_typ | input | typ | 355mA | 355.0mA | match |
| isc_graph | input·graph | typ | 308mA | 355.0mA (+15%) | **mismatch** |
| foldback_1v_graph | behavior·graph | typ | 507mA | 631.5mA (+25%) | **mismatch** |
| iq_typ | input | typ | 25µA | 25.06µA | match |
| iq_max | input | IQ max | ≤ 40µA | 40.06µA | match |
| ishdn_typ | input | typ | 0.1µA | 0.1001µA | match |
| ishdn_max | input | ISHDN max | ≤ 1µA | 1.0001µA | match |
| en_on_le_vhi | input | VEN_ON max | ≤ 1.0V | 0.99964V | match |
| en_on_graph | input·graph | typ | 0.702V | 0.70164V | match |
| en_off_ge_vlo | input | VEN_OFF min | ≥ 0.3V | 0.29995V | match |
| en_off_graph | input·graph | typ | 0.676V | 0.67595V | match |
| uvlo_typ | input | typ | 1.3V | 1.29964V | match |
| tstr_typ | input | typ | 550µs | 544.6µs | match |
| rpd_tau | input | typ | 120Ω | 119.96Ω | match |
| rpd_graph_5mA | input·graph | typ | 497mV | 600.0mV (+21%) | **mismatch** |
| loadreg_typ | input | typ | 0.036V/A | 0.0360V/A | match |

어긋난 4개의 원인:
- **vdo_100_graph**: 모델 쪽 잘못이다. 드롭아웃을 저항 하나로 두어 100mA에서 30mV가 나오지만, 그림 5-13은 37mV다. 그림은 10mA에서도 27mV이므로 저전류에 저항으로 표현되지 않는 오프셋이 있다.
- **foldback_1v_graph**: 모델 쪽 잘못이다. 본문은 폴드백이 "0.4×VOUT(NOM) 아래에서 시작한다"고만 하고 모양을 주지 않는다. 모델은 ISC까지 직선으로 두었다.
- **isc_graph, rpd_graph_5mA**: **데이터시트 안에서 표와 그래프가 어긋난다**. 표는 ISC 355mA, 그림 5-26은 25°C에서 약 308mA다. 표는 RPULLDOWN 120Ω(VIN = 5.5V), 그림 5-25는 25°C에서 약 99Ω(497mV/5mA, VIN은 3.8V로 읽음)이다. 모델은 표 값을 정확히 되돌려 주고 있으므로 모델의 잘못이 아니다. 그러나 지금의 도구는 이것을 "모델이 틀림"과 같은 `mismatch`로 낸다.

같은 성질로, icl_graph_3v0(표 720mA 대 그림 668mA, 7.8%)은 허용 10% 안이라 통과했다.

명령과 출력:
```
python scripts/spice_model.py lint shared/spice/TLV75533PDQNR/ds        → 정상 (종료 0)
python scripts/spice_model.py check shared/spice/TLV75533PDQNR/ds --work <scratch>/t4/tlv_check   → 종료 1, ok=false, behavior {total 4, match 2}, problems []
python scripts/spice_model.py crosscheck shared/spice/TLV75533PDQNR/ds --work <scratch>/t4/tlv_cross → 종료 0 (아래 표)
python scripts/spice_model.py status shared/spice/TLV75533PDQNR/ds      → fail (종료 1)
```

## 4. 도구 결함 (`scripts/spice_model.py`는 고치지 않음)

**(a) DC 수렴 실패 뒤의 값이 `error`가 아니라 `match`/`mismatch`로 판정된다.**
ngspice 47은 `op`가 수렴하지 못하면 "transient op"로 넘어가 값을 낸다. 그 값은 정상 상태가 아니다. 그런데 `spice_run.LOG_ERR`(`error|singular matrix|timestep too small|no such|unknown subckt`)는 이 로그를 잡지 않는다. 첫 시험의 `iq_typ` 로그(실행해 확인)를 그대로 옮긴다:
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
도구는 이것을 `mismatch`(측정 6.02mA, 기대 25µA)로 냈다. Review Focus 3번(어긋남과 실행 오류의 혼동)에 해당한다.

재현 방법:
1. `model.lib`의 패스 소자를 `BPASS IN OUT I=V(enx,GND)*max(0,min(...))` 한 줄로 되돌리고, `RLEAK`·`RSS`를 뺀다(첫 판).
2. `check`를 실행하면 `iq_typ`가 위 로그와 함께 `mismatch`가 된다.

**(b) le/ge 한쪽 비교가 고장 난 모델을 통과시킨다.**
같은 수렴 실패 상태(중간 판, `BSS`만 바꾼 뒤)에서 `acc_max`는 측정 −98.15%(VOUT 약 0.06V, 출력이 켜지지 않음)였다. `le 1.5%`이므로 판정은 **match**였다. 같은 실행에서 `acc_min`은 −98.21%로 `mismatch`였다. 한계 하나만 보는 항목은 "그 쪽으로 넘지 않았다"만 보고 동작했는지는 보지 않는다.

재현 방법:
1. 위 (a)의 첫 판에서 `BSS GND ss I=min(V(enx,GND)/TSTR,(V(enx,GND)-V(ss,GND))*1e6)`만 바꾼 판으로 `check`를 실행한다.
2. 로그는 (a)와 같은 "Transient op" 줄이고, 결과는 `acc = -9.81545e+01`이며 판정은 `match`다.

제안:
- (a) "stepping failed"와 "Transient op started"를 오류로 보거나, 적어도 `detail`에 경고로 남긴다.
- (b) le/ge 항목도 반대쪽 넓은 범위를 함께 검사하거나, 같은 회로의 typ 항목이 match일 때만 의미가 있다고 적는다.

## 5. 교차 확인 (실행해 확인, 데이터시트 모델은 모든 파라미터 typ)

| 항목 | 데이터시트 모델 | 공식 모델 | 차이 % | 데이터시트와 맞는 쪽 |
|---|---|---|---|---|
| acc_min (오차 %) | −0.0013 | +0.432 | −100.3 | 둘 다 ±1.5% 안. 기준이 0에 가까워 %가 의미 없음 |
| vdo_500_typ | 150.0mV | 161.4mV | −7.0 | 둘 다 표 typ 150 / max 215 안 |
| vdo_200_graph | 60.0mV | 138.3mV | −56.6 | 데이터시트 모델 (그림 60mV) |
| vdo_100_graph | 30.0mV | 130.5mV | −77.0 | 그림 37mV. 데이터시트 모델이 더 가까움 |
| icl_typ | 720.0mA | 720.0mA | 0.0 | 같음 |
| icl_graph_3v0 | 720.0mA | 720.0mA | 0.0 | 둘 다 표 typ. 그림 668mA와 7.8% |
| isc_typ | 355.0mA | 355.0mA | 0.0 | 같음 (표). 그림 308mA와는 둘 다 다름 |
| foldback_1v_graph | 631.5mA | 720.0mA | −12.3 | 그림 507mA. 둘 다 다름 |
| iq_typ | 25.06µA | 1.73µA | +1352 | 데이터시트 모델 (표 typ 25, min 14µA). 공식 모델은 표 min보다 작음 |
| ishdn_typ | 0.100µA | 0.496µA | −79.8 | 둘 다 표 max 1µA 안 |
| en_on_graph | 0.702V | 0.900V | −22.0 | 데이터시트 모델 (그림 0.702V). 공식 모델도 표 한계 1V 안 |
| en_off_graph | 0.676V | (측정 실패) | — | 공식 모델 IQ가 10µA보다 작아 전류 문턱 측정이 성립하지 않음 |
| uvlo_typ | 1.2996V | 0.0509V | (무의미) | 같은 이유로 측정 방법이 공식 모델에서 깨짐. 출력 파형으로 따로 보면 공식 모델도 VIN 1.2999V에서 출력이 오름 → 둘 다 표 1.3V와 맞음 |
| tstr_typ | 544.6µs | 42.3µs | +1188 | 데이터시트 모델. 공식 모델은 90%까지 6.8µs, 99%까지 42.7µs로 표 550µs와 크게 다름 |
| rpd_tau | 119.96Ω | 120.45Ω | −0.4 | 같음 (표) |
| rpd_graph_5mA | 600.0mV | 600.0mV | 0.0 | 둘 다 표 120Ω. 그림 497mV와 다름 |
| loadreg_typ | 0.0360 | 0.0410 | −12.2 | 데이터시트 모델 (표 0.036) |

해석:
- 공식 모델은 전류 제한·방전 저항·UVLO에서 표와 맞는다.
- 공식 모델은 대기 전류(1.7µA 대 표 25µA, 표 min 14µA보다 작음), 켜짐 시간(약 43µs 대 550µs), EN 상승 문턱(0.90V 대 그림 0.70V)에서 데이터시트와 다르다. 공식 모델의 머리 주석은 2018년 "Transient" 모델이고, 대기 전류와 켜짐 시간을 표에 맞추지 않은 것으로 보인다(읽음).
- 설계 5.3대로 "판정이 갈리면 통과가 아님"을 적용하면, 대기 전류·켜짐 시간이 낀 항목은 공식 모델 쪽이 데이터시트와 어긋나 늘 갈린다. 교차 확인의 판정 규칙을 다시 정해야 한다(7장).
- 전류 문턱으로 EN·UVLO를 재는 방법은 대기 전류가 10µA보다 작은 모델에서 깨진다. 측정 회로가 모델의 특정 값에 기대고 있었다.

## 6. 직접 대조 10줄 (PDF 쪽을 다시 그림으로 렌더링해 읽음)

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

전기 특성 10줄과 다른 표 2줄이다. 모델이 쓴 줄(1·2·3·4·5·6·7·8·9·10)을 포함한다.

## 7. 판단

### 설계 5.2의 아홉 분류 중 이 모델로 판정할 수 있는 것

| 분류 | 판정 | 이유 |
|---|---|---|
| 정격 | 일부 가능 | 절대 최대·권장 조건은 추출되어 한계값 출처로 쓸 수 있다. 다만 핀 전압은 회로가 정하고 모델은 정격 위반을 스스로 알리지 않는다. 역전류(VOUT > VIN+0.3V)는 모델에 없다 |
| 레일 | 가능(표 범위 안) | 출력 정확도·드롭아웃(500mA 최대)·부하 레귤레이션이 코너별로 들어 있다. 저전류(<200mA) 드롭아웃은 그림보다 작게 나와 낙관적이다 |
| 전원 투입 | 약함 | UVLO·EN 문턱·히스테리시스는 표 한계로 판정 가능하다. 켜짐 파형은 tSTR 정의가 없어 선형 상승을 가정했다. 돌입 전류 = COUT×3.3V/550µs는 그 가정에서 나온 값이다 |
| 문턱 | 가능 | EN 문턱 한계(≤1V 켜짐, ≥0.3V 꺼짐)를 코너로 돌릴 수 있다 |
| 보호 | 일부 | 전류 제한 값은 가능하다. 폴드백 모양이 그림과 25% 다르고, 열 차단이 없어 단락 지속은 판정하지 못한다 |
| 설정값 | 해당 없음 | 고정 출력 LDO라 저항으로 정하는 값이 없다 |
| 전류 예산 | 가능(대기·셧다운) | IQ·ISHDN 코너가 있다. 부하에 따른 접지 전류 증가는 없다 |
| 전력 | 불가(시뮬레이션) | 열 모델이 없다. (VIN−VOUT)×IOUT과 RθJA로 손 계산하는 대체 근거만 가능하다 |
| 신호 | 해당 없음 / 불가 | PSRR·잡음·과도 응답이 없다 |

### 과도 항목을 믿을 수 있는 정도
낮다.
- 켜짐 시간 550µs는 정의 없는 숫자 하나다. 모델의 선형 상승 모양은 가정이다.
- 공식 모델은 같은 회로에서 약 43µs로 올라온다.
- 돌입 전류와 투입 순서를 이 모델로 "증명"하면 근거가 내 해석에 있다.
- 부하 과도·라인 과도는 아예 없다. 조절 소자가 즉시 응답한다.

설계 9장의 첫 질문에 대한 이번 답: 표만으로는 과도 항목을 증명할 수 없고, 대체 근거(5.4)로 돌려야 한다.

### 부품 하나에 드는 일의 양
- 표 123줄과 곡선 5개를 손으로 옮겼다.
- 모델 15개 파라미터, 검수 회로 11개(+공식 11개), 항목 26개를 만들었다.
- 실제로 시간이 든 곳은 ngspice DC 수렴 디버깅이었다(min/max 꺾임점, 스위치, 소프트 스타트 노드). 정확한 시간은 재지 않았다.
- LDO 하나가 이 정도라면 MCU 핀 모델이나 충전 IC는 더 크다.

### 사실대로 정리한 것
1. **표의 줄은 거의 모두 input이 된다.** 표의 줄 하나는 조건 하나에 값 하나다. 그래서 그 값을 파라미터로 넣고 같은 조건으로 재면 넣은 값이 나온다. 26개 중 22개가 input이다. behavior 4개 중 3개는 그래프 점이고, 1개(icl_max_rdo_max)는 두 파라미터가 시험 조건에서 서로 막지 않는지만 보는 약한 항목이다. "behavior가 검수의 본체"라는 설계의 전제는 이 부품에서 그래프 없이는 성립하지 않았다.
2. **데이터시트 안에서 표와 그래프가 어긋난다.** ISC는 15%, 방전 저항은 21%다. ICL은 7.8%로 허용 안에 들었다. 지금 도구는 이것과 "모델이 틀림"을 구분하지 못하고 둘 다 `mismatch`로 낸다. 그 결과 모델은 표에 정확히 맞는데도 `fail`이다.
3. **표 밖에서 온 값은 `derive`로만 담기고 lint가 대조하지 못한다.** 3.3V(표 8-1 품번 규칙), 폴드백 시작 0.4배(본문 6.3.3), 단위 변환(mA→A, µA→A, %→비율, µs→s)이 그렇다. 15개 중 12개 파라미터가 단위 변환이나 출처 때문에 `derive`이고, lint가 값을 대조한 것은 ROUT·VUVLO·RPD 3개뿐이다.
4. **공식 모델은 기준이 되지 못한다.** 대기 전류와 켜짐 시간이 데이터시트와 크게 다르다.

### 설계를 바꿔야 할 점 (제안)
1. **추출 출처 종류를 넓힌다**: `table`에 `text`(본문 문장)와 `ordering`(품번 규칙)을 더해, 표 밖 값도 쪽 번호와 함께 `extract`에 들게 한다.
2. **`model.yaml` 파라미터에 단위 배율(`scale`)을 둔다**: 단위 변환만 하는 값은 `derive` 없이 lint가 대조하게 한다.
3. **그래프 검수에 "표와 그래프 일치" 단계를 먼저 둔다**: 같은 양을 표와 그래프가 둘 다 주면, 모델 검수 전에 둘의 차이를 따로 기록한다. 차이가 허용보다 크면 그 그래프 점은 모델 판정에서 빼고 "데이터시트 내부 불일치"로 보고한다. 지금 형식으로는 그 그래프 항목을 지우는 수밖에 없는데, 그것은 맞추기와 구별되지 않는다.
4. **통과 기준을 다시 정한다**: 전부 match만 통과로 두면 limits에 적은 동작(저전류 드롭아웃 등)의 그래프 항목 하나로 모델 전체를 못 쓴다. 항목마다 "이 항목이 어긋나면 막히는 증명 분류"를 적고, status를 분류별로 내는 방식을 검토한다.
5. **도구 결함 (a)(b)를 고친다**: 4장 참고.
6. **교차 확인 규칙을 다시 정한다**: 공식 모델이 데이터시트와 다를 때는 "판정이 갈림"이 아니라 공식 모델 쪽 불일치로 기록한다.
7. **측정 회로가 모델 값에 기대지 않게 한다**: 전류 문턱 10µA로 EN을 재는 방식은 공식 모델에서 깨졌다. 출력 전압으로 재는 것이 맞다.

결론: 표만으로 만든 모델은 정상 상태의 "레일·문턱·전류 예산" 판정에 쓸 만하다. 이번 검수에서 바로 쓸 수 있는 것은 그 범위다. 과도·열·보호 동작은 그래프나 대체 근거 없이는 증명하지 못한다. 검수 통과 표시까지 가려면 위 1~4의 형식·규칙 변경이 먼저 필요하다.
