# A. 리턴 전류 경로·스택업·GND — EMI/EMC 배선 규칙 후보

- 조사일: 2026-12-18. 담당 주제 A(리턴 전류 경로, 4층 스택업, GND Pour, 논란 규칙, 전원↔고속·아날로그 분리).
- 대상: interview-test (Ø55 mm 원형, 4층 L1 신호+부품 / L2 GND / L3 GND / L4 신호, 1.6T, 외층 1 oz·내층 0.5 oz, GND Pour 외곽 이격 0.3 mm). 사용자 규칙 원문은 `00_user-rules.md`.
- 표기: "확인한 구절"은 실제로 연 문서(PDF는 내려받아 글자를 뽑아 대조)에서 옮긴 15단어 이하 원문이다. "도출"이라고 적은 수치는 출처의 식·값에 이 보드 수치를 넣어 내가 계산한 값이며 출처의 문장이 아니다.
- 신뢰도: **강함** = 서로 다른 발행처 1차 자료가 같은 결론 + 물리 근거 명확. **조건부** = 원리는 맞지만 수치·적용 범위가 조건에 따라 다르거나 출처끼리 다름. **약함** = 측정·모델로 반박됐거나 근거가 거의 없음(미신).

## 0. 이 보드 공통 계산값 (뒤 규칙이 참조)

| 항목 | 값 | 근거·조건 |
|---|---|---|
| L1→L2, L4→L3 거리 h (JLC04161H-7628, JLC 기본) | 0.2104 mm (7628 프리프레그, εr 4.4) | JLC 임피던스 템플릿 API에서 자동 생성된 스택업 파일(아래 A-10). JLC 공식 페이지에서 직접 확인 못 함 |
| L2→L3 거리 (7628 판) | 1.065 mm 코어 (εr 4.43) | 같은 파일 |
| h (JLC04161H-3313 / -2116 / -1080) | 0.0994 / 0.1164 / 0.0764 mm, 코어 1.265 mm | 같은 저장소의 해당 파일 |
| 리턴 전류가 신호 중심에서 ±x 안에 드는 비율 | (2/π)·atan(x/h). 50 %: ±1h, 80 %: ±3.1h, 90 %: ±6.3h, 97 %: ±20h | 도출. 전류 밀도식 i ∝ 1/(1+(D/h)²)는 TI SLYT499 4쪽·Johnson "Return Current in a Plane"의 식 |
| 위 비율을 7628(h 0.21 mm)에 넣으면 | 80 % ±0.65 mm, 90 % ±1.33 mm, 95 % ±2.67 mm | 도출 |
| 같은 값을 3313(h 0.10 mm)에 넣으면 | 80 % ±0.31 mm, 90 % ±0.63 mm, 95 % ±1.26 mm | 도출 |
| 결합(크로스토크) 크기 ∝ 1/(1+(s/h)²) → −20 dB 간격 s | 3h = 0.63 mm (7628) / 0.30 mm (3313). −30 dB는 약 5.5h = 1.15 / 0.54 mm | LearnEMC QOTW 2025-09-29의 근사식, 도출 |
| 2.45 GHz(ESP32-S3 Wi-Fi·BLE) 안내 파장 λg | 코어 εr 4.43 기준 58 mm → λg/10 = 5.8 mm, λg/20 = 2.9 mm. 마이크로스트립 εeff≈3.3 가정 시 67 mm → 6.7 / 3.4 mm | 도출. εeff 3.3은 가정 |
| 디지털 가장자리의 상한 주파수 fc = 1/(π·tr) | tr 1 ns → 318 MHz, λ(εr 4.4) 449 mm, λ/10 45 mm. tr 0.5 ns → 637 MHz, λ/10 22 mm | 식은 TI Precision Labs "Crosstalk on PCB Layouts" 14쪽, 값은 도출 |

결론: 이 보드에서 가장 엄한 파장 조건은 2.45 GHz RF다. 디지털 신호만 보면 λ/10은 수십 mm라 Ø55 mm 보드에서는 거의 제약이 아니다.

---

## A-01 100 kHz 이상 신호의 리턴 전류는 바로 아래 인접 GND 면으로 흐른다고 보고 배선한다
- 내용: L1 배선의 리턴은 L2, L4 배선의 리턴은 L3의 신호 바로 아래로 흐른다. 리턴 경로가 끊기지 않게 하는 것이 모든 리턴 규칙(A-03~A-08, A-19)의 전제다. 경계 주파수: Hubing은 100 kHz 이상은 인덕턴스 최소 경로, 수 kHz(슬라이드는 10 kHz) 이하는 저항 최소 경로로 적는다. Archambeault의 PEEC 계산(9"×4" U자 배선)에서는 1 kHz부터 전환이 시작되고 50 kHz에서는 두 경로로 나뉘며 1 MHz에서는 배선 아래로 흐른다. TI Precision Labs는 "100 kHz 이상" 또는 "수백 kHz 이상"으로 적는다. 경계는 형상에 따라 수 kHz~수백 kHz 사이에서 달라진다.
- 이유: 고주파에서 임피던스는 루프 인덕턴스가 지배하고, 인덕턴스는 왕복 경로가 둘러싼 면적에 비례한다. 신호 바로 아래 면으로 돌아오는 경로가 면적이 가장 작다. 전류 밀도는 1/(1+(D/h)²)로 줄어들어 h가 작을수록 좁게 모인다(0절 표).
- 근거: [Circuit Board Layout for Automotive Electronics, T. Hubing, 2007 IEEE EMC Symp.](https://cecas.clemson.edu/cvel/pdf/EMCS07-05.pdf) — 2쪽 III절, "above 100 kHz, the path of least impedance is generally the path of least inductance"
- 근거 2: [Grounding in mixed-signal systems demystified, Part 1, TI Analog Applications Journal, SLYT499](https://www.ti.com/lit/pdf/slyt499) — PDF 4쪽, "The smallest inductance path is directly next to the trace."
- 근거 3: [Design Tips: Resistive vs. Inductive Return Current Paths, B. Archambeault, IEEE EMC Society Newsletter 2008 (제3자 게시 사본)](https://fabacademy.org/2022/labs/fct/students/ricardo-marques/images/week13/BruceArchambeault-ReturnCurrentPaths.pdf) — 2쪽, "the transition from the low frequency path begins at 1 KHz!"
- 신뢰도: 강함 — 세 발행처가 같은 결론, 전환 주파수만 형상 의존.
- 이 보드 적용: 모든 넷. 특히 USB D+/D−(TPD4E05U06 경유), I2S BCLK·LRCK·DOUT(ES8311·MAX98357A), SK6812 데이터, I2C, 엔코더 입력.
- 검사 방법: 원리 규칙이라 직접 재지 않는다. A-03·A-04·A-06·A-19의 검사로 확인한다.

## A-02 오디오 대역(수십 Hz~20 kHz) 대전류 리턴은 저항 경로로 퍼지므로, 배치로 아날로그 영역을 그 경로에서 뺀다
- 내용: 저주파 전류는 배선 아래가 아니라 저항이 가장 작은 경로(대개 소스와 부하를 잇는 직선 근처)로 GND 면 전체에 퍼진다. 스피커 앰프 전원 전류, 충전 전류, LED 전류의 "전원 GND 핀 → 부하 GND 핀" 직선 경로 위에 마이크·프리앰프·코덱 아날로그 입력과 그 GND 핀을 두지 않는다. GND 면은 나누지 않는다(A-05). Hubing은 고전류·저전류 장치의 리턴을 저주파에서 분리하라고 하면서도 고주파 GND는 하나여야 한다고 적는다.
- 이유: 1 kHz 이하에서는 리턴이 배선을 따라가지 않으므로 "배선 아래 GND"만 지켜서는 공통 임피던스 결합을 막지 못한다. 0.5 oz 내층 GND 면에도 저항이 있어 큰 전류가 지나는 곳에서는 수 mV 전위차가 생기고, 마이크 신호(수 mV 수준)에 직접 더해진다.
- 근거: [Hubing 2007, EMCS07-05](https://cecas.clemson.edu/cvel/pdf/EMCS07-05.pdf) — 2쪽 III절, "isolate the return paths of high-current and low-current devices at low frequencies"
- 근거 2: [Circuit Board Layout for Automotive Electronics(슬라이드), T. Hubing, 2007 IEEE EMC Symp.](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 6쪽, "< 10 kHz this is generally the path(s) of least resistance"
- 근거 3: [Archambeault 2008](https://fabacademy.org/2022/labs/fct/students/ricardo-marques/images/week13/BruceArchambeault-ReturnCurrentPaths.pdf) — 2쪽 그림 3(1 kHz에서 리턴이 부하→소스 직선으로 가로지름)
- 신뢰도: 조건부 — 원리는 강하지만 얼마나 떨어뜨려야 하는지는 전류 크기·GND 면 저항에 달렸고 수치 근거는 없다.
- 이 보드 적용: MAX98357A VDD·GND와 배터리/LDO 사이, BQ25185 충전 경로(USB VBUS→BQ25185→배터리), TPS26621, SK6812MINI LED 전원 ↔ IM73A135 마이크, OPA2320, ES8311 아날로그 입력·AVDD/AGND 핀.
- 검사 방법: 스크립트로 근사 가능 — 대전류 넷(앰프·충전·LED 전원)마다 전원 쪽 GND 핀과 부하 GND 핀을 잇는 선분을 만들고, 그 선분 주변 폭 w(예: 5 mm, 제안값) 띠가 아날로그 부품 외곽(마이크·OPA2320·ES8311 아날로그 핀 영역)과 겹치는지 본다. 최종 판정은 사람 검토.

## A-03 기준면(L2·L3)의 분할·슬롯·보이드 위로 신호를 지나가게 하지 않는다
- 내용: L1 배선 아래 L2, L4 배선 아래 L3에 구리가 연속해야 한다. 내층은 GND Pour만 있으므로(사용자 규칙) 분할은 없어야 하지만, 비아 안티패드 줄(A-19), THT 커넥터 핀, 실장 구멍, 존 채움 실패로 생기는 틈을 확인한다. 피할 수 없으면 TI는 1 µF 이하 스티칭 커패시터를 넘는 곳에 두라고 하지만, 이 보드는 두 면이 모두 GND이므로 커패시터 대신 틈을 없애는 것이 맞다.
- 이유: 틈을 만나면 리턴이 틈을 돌아가 루프 면적과 인덕턴스가 커지고, 틈은 슬롯 안테나가 된다. TI 측정에서 틈 위 배선의 RF 방사는 연속 면 대비 56배(−4 dBm 대 −39 dBm), 크로스토크는 280 mVpp → 527 mVpp로 늘었다.
- 근거: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 6쪽 2.4절, "not across a plane split or a void in the reference plane"
- 근거 2: [Crosstalk on PCB Layouts, TI Precision Labs – ADCs (Art Kay)](https://www.ti.com/content/dam/videos/external-videos/ja-jp/9/3816841626001/6307563213112.mp4/subassets/crosstalk-on-pcb-layouts-presentation-quiz.pdf) — 10~11쪽, "RF emissions for the circuit with a ground discontinuity were 56 times larger"
- 근거 3: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 46쪽 가장 중요한 지침, "Never cut gaps in a solid return plane"
- 근거 4: [EMC design guide for MCU based applications, ST, AN1709 Rev5](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-stm8-stm32-and-legacy-mcus-stmicroelectronics.pdf) — 27쪽, 평면 틈은 안테나가 될 수 있음
- 신뢰도: 강함 — TI·ST·Clemson 모두 같은 결론, TI 측정값 있음.
- 이 보드 적용: 전 신호. 특히 USB4105-GF-A 쉘 THT 핀과 포고핀 주변, ESP32-S3-MINI-1U 팬아웃 비아 열 근처를 지나는 USB D+/D−·I2S·I2C.
- 검사 방법: 스크립트 — L1 트랙 세그먼트마다 트랙 폭만큼의 띠가 L2 채움 폴리곤 안에 완전히 들어가는지(L4는 L3) 확인. KiCad 존 채움 결과(`zone.GetFilledPolysList(layer)`)와 트랙 형상을 shapely로 비교. 위반은 좌표·넷 이름으로 보고.

## A-04 배선을 기준면 보이드·면 끝에서 떼어 놓는다 (최소 1.5W, 가능하면 리턴 분포 ±3h 밖)
- 내용: 고속 차동선은 기준면 보이드에서 트랙 폭의 1.5배 이상(TI) 떨어뜨린다. 이 보드는 h가 작아 리턴 전류 80 %가 ±3h(7628: ±0.65 mm) 안에 든다(0절, 도출). 따라서 "트랙 가장자리에서 L2 보이드 가장자리까지 max(1.5W, 3h)"를 권장 하한으로 둔다(제안). 면 끝(가장자리) 이격은 A-18.
- 이유: 리턴 전류 분포가 보이드에 잘리면 그만큼 리턴이 돌아가며 임피던스가 흔들린다. TI는 보이드를 돌아가는 리턴이 다른 신호 장과 섞여 크로스토크를 만든다고 적는다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 9쪽 3.2절, "at least 1.5 W (calculated trace-width × 1.5) away from voids"
- 근거 2: [TI SLYT499](https://www.ti.com/lit/pdf/slyt499) — PDF 4쪽, "clearance sections of vias do not interfere with the return current's path"
- 신뢰도: 조건부 — 1.5W는 TI 고속 차동 기준이고, 3h 값은 식에서 도출한 것이라 직접 출처 문장은 없다.
- 이 보드 적용: USB D+/D−(우선), I2S BCLK, SK6812 데이터, ESP32 RF 급전부(U.FL 커넥터 쪽은 모듈 내부라 해당 적음).
- 검사 방법: 스크립트 — 트랙 가장자리와 같은 쪽 기준면(L2/L3) 채움 폴리곤의 내부 구멍·외곽 경계까지 최소 거리. 기준 넷클래스별로 다르게(HS: max(1.5W, 3h)).

## A-05 GND는 하나로 둔다: AGND/DGND로 면을 나누지 않고 배치(floor planning)로 분리한다
- 내용: L2·L3는 한 GND 넷의 연속면. 아날로그 GND 핀(코덱 AGND, 마이크·OPA2320 GND)도 같은 면에 바로 비아로 연결. 분리는 부품 위치와 배선 경로(A-02, A-24)로 한다. TI 실험 비교: 분할+페라이트/0 Ω 연결이 최악, 다리(bridge)를 둔 분할은 차선, 연속면이 최선.
- 이유: 분할을 넘는 신호는 리턴이 연결점까지 돌아가 큰 루프·방사를 만들고, 나뉜 두 면은 다이폴 안테나처럼 동작한다. 페라이트는 스위칭 전류가 넘어갈 때 큰 과도 전압을 만든다(TI).
- 근거: [TI Precision Labs, Crosstalk on PCB Layouts](https://www.ti.com/content/dam/videos/external-videos/ja-jp/9/3816841626001/6307563213112.mp4/subassets/crosstalk-on-pcb-layouts-presentation-quiz.pdf) — 12~13쪽, "The best grounding choice is to simply use a solid plane"
- 근거 2: [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-stm8-stm32-and-legacy-mcus-stmicroelectronics.pdf) — 25쪽 5.1.3절, "The split of analog and digital ground is not recommended."
- 근거 3: [High-Speed Layout Guidelines, TI, SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 10~12쪽, 분할면은 슬롯 안테나처럼 방사, 가능하면 연속면
- 신뢰도: 강함.
- 이 보드 적용: ES8311 AGND·DGND, IM73A135, OPA2320, MAX98357A, ESP32 모듈 GND 모두 한 GND.
- 검사 방법: 넷리스트 검사(GND 계열 넷이 하나뿐인지, AGND·DGND 넷이 0 Ω·페라이트로만 이어지지 않는지) + L2·L3 존이 한 넷·한 덩어리인지(존 채움 폴리곤 개수 1, 또는 섬 제거 후 1).

## A-06 신호가 L1↔L4로 층을 바꾸면 신호 비아 바로 옆에 GND 비아를 둔다
- 내용: 이 스택업에서 L1→L4 전환은 리턴이 L2 윗면에서 L3 아랫면으로 옮겨 가야 한다. 두 면을 잇는 GND 관통 비아가 신호 비아 가까이에 있어야 리턴이 짧게 건너간다. TI 수치: 스티칭 비아는 신호 비아에서 중심간 200 mil(5.08 mm) 이내, 가까울수록 좋음. 2.45 GHz 부근 신호는 λg/20(2.9 mm, 도출) 이내를 권장. 실무 목표는 DFM이 허락하는 가장 가까운 위치(신호 비아 패드 옆 1개 이상, 제안).
- 이유: 가까운 GND 비아가 없으면 리턴이 L2–L3 사이 공간(1.065 mm 코어)을 변위 전류로 건너거나 먼 비아까지 돌아가 루프가 커진다. Carrier(Siemens)는 스티칭 비아가 멀수록 더 많이 방사한다고 적는다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 8쪽 2.4절·그림 2-11, "Place these stitching vias symmetrically within 200 mils (center-to-center, closer is better)"
- 근거 2: [TI SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 15·17쪽, "Use ground vias around the signal via"
- 근거 3: [ESP32-S3 PCB Layout Design, Espressif Hardware Design Guidelines (latest, 2026-12-18 열람)](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, "add a pair of ground return vias at each transition point"
- 근거 4: [Manage reference plane changes for quiet boards, P. Carrier, Siemens EDA 블로그, 2013-01-04](https://blogs.sw.siemens.com/electronic-systems-design/2013/01/04/manage-reference-plane-changes-for-quiet-boards/) — "The further away the stitching via (or cap), the more energy that will radiate."
- 신뢰도: 강함(원칙) — 200 mil은 TI 한 곳의 수치라 상한으로만 쓴다.
- 이 보드 적용: L4로 내려가는 모든 신호(PCB-S06 횡단 배선), 특히 USB D+/D−, I2S, SK6812 데이터(레벨 시프터 SN74LVC1T45 출력), ESP32 GPIO.
- 검사 방법: 스크립트 — GND가 아닌 넷의 비아마다 가장 가까운 GND 비아의 중심간 거리. 오류 > 5.08 mm, 경고 > 2.9 mm(HS·RF 넷클래스). pcbnew Python으로 비아 목록을 읽어 계산.

## A-07 차동쌍이 비아를 쓰면 두 선의 비아 수를 같게 하고 GND 비아를 대칭으로 둔다
- 내용: D+와 D−는 같은 위치에서 같은 수의 비아로 층을 바꾸고, 리턴 GND 비아를 쌍 양쪽에 대칭으로 둔다(Espressif: 전환점마다 GND 리턴 비아 한 쌍). 가능하면 비아 없이 한 층에서 끝낸다.
- 이유: 비아 수나 위치가 다르면 두 선의 지연·임피던스가 달라져 차동 신호 일부가 공통 모드로 바뀌고, 공통 모드 전류는 케이블 방사의 주원인이다. Hubing 지침 모음도 차동쌍의 불균형은 단일 신호와 비슷한 방사를 낸다고 적는다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 12쪽 3.9절, "ensure that the via count on each member of the differential pair is equal"
- 근거 2: [Espressif ESP32-S3 PCB Layout Design](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, "Minimize via transitions"
- 근거 3: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 3쪽 지침 모음, 차동쌍 불균형 시 단일 신호와 비슷한 방사
- 신뢰도: 강함.
- 이 보드 적용: USB D+/D− (USB4105 → TPD4E05U06 → ESP32-S3).
- 검사 방법: 스크립트 — 차동쌍 넷 두 개의 비아 수 비교, 각 비아의 최근접 GND 비아 거리 차이(대칭) ≤ 제안 0.3 mm.

## A-08 고속·민감 신호는 출발부터 도착까지 한 층(가능하면 L1)에서 끝낸다
- 내용: 기존 PCB-S01(층 변경 최소화)을 리턴 관점에서 보강. USB D+/D−, I2S BCLK, 마이크 아날로그 출력, RF 관련 선은 L1에서 끝낸다. PCB-S06(종단 Top·횡단 Bottom)이 이 신호들을 L4로 보내게 만들면 이 규칙을 우선할지 사용자 결정이 필요하다(제안: 고속·아날로그 넷클래스는 PCB-S06 예외).
- 이유: 층을 바꾸면 비아의 인덕턴스·커패시턴스, 리턴 전환(A-06)이 추가된다. TI는 기준면을 바꾸지 말라고 하고, Hubing 모음도 고주파 넷의 비아 수 최소화를 든다.
- 근거: [High-Speed Layout Guidelines for Signal Conditioners and USB Hubs, TI, SLLA414](https://www.ti.com/lit/pdf/slla414) — 8쪽, "Do not change the reference plane of the high speed signal trace"
- 근거 2: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 3쪽 지침 모음, 고주파 넷의 비아 수 최소화
- 신뢰도: 조건부 — 이 보드는 두 기준면이 모두 GND라 A-06을 지키면 층 전환 손해가 작다. 수 MHz 이하 신호에는 영향이 작다.
- 이 보드 적용: USB, I2S, IM73A135→OPA2320→ES8311 아날로그 경로.
- 검사 방법: 넷클래스(HS, ANALOG)별 비아 수 집계, 0이 아니면 경고와 함께 A-06 결과 첨부.

## A-09 SIG/GND/GND/SIG 스택업의 성질을 알고 쓴다: 리턴은 유리, 전원 분배는 불리
- 내용: 장점 — L1·L4 모두 인접 면이 GND라 모든 신호의 기준이 GND이고, 층 전환 리턴은 GND 비아로 해결된다(전원면을 기준으로 하면 커패시터를 거쳐야 함). TI는 고속 신호의 기준을 전원면에 두지 말라고 한다. 단점 — 전원면이 없어 전원–GND 면 사이 용량(스택업 용량)이 없다. ST AN1709는 내층을 GND와 PWR로 두면 그 용량이 고주파 성능을 돕는다고 적는다. 따라서 전원 임피던스는 각 IC 옆 국부 디커플링과 그 연결 인덕턴스(A-12)가 전부 정한다. 이 보드는 스위칭 레귤레이터가 없고 전원 수가 여럿(LDO 3종, 배터리, VBUS)이라 Hubing의 "전원 연결이 많을 때만 전원면" 기준으로도 전원면 이득이 크지 않다.
- 이유: 전원면이 리턴 기준이면 층 전환 리턴은 가장 가까운 디커플링 커패시터를 거쳐야 한다(SLLA414 10쪽). GND/GND는 이 문제가 없다. 대신 Hubing 측정 연구대로 면 간격이 0.5 mm 이상이면 면이 있어도 국부 커패시터가 전류를 대고, 면이 없으면 더욱 그렇다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 6쪽 2.4절, "TI does not recommend high-speed signal references to power planes."
- 근거 2: [Hubing 2007, EMCS07-05](https://cecas.clemson.edu/cvel/pdf/EMCS07-05.pdf) — 3쪽 VI절, "it is not always necessary or desirable to provide solid planes for power distribution"
- 근거 3(반대 측면): [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-stm8-stm32-and-legacy-mcus-stmicroelectronics.pdf) — 27쪽, "(GND and PWR planes) create stack-up capacitance"
- 신뢰도: 조건부 — 리턴 측면은 강함, 전원 분배 측면은 설계 의존(트레이드오프).
- 이 보드 적용: 보드 전체. 전원 넷(VBAT, VBUS, 3V3 계열 LDO 출력, 앰프 VDD)은 L1·L4 트레이스/Pour로 분배.
- 검사 방법: 문서 규칙(스택업 고정). 내층에 GND 외 넷이 없는지 스크립트로 확인(L2·L3의 트랙·존 넷 = GND만).

## A-10 JLC 스택업을 명시하고, 외층–기준면 거리 h를 규칙 수치의 입력으로 쓴다 (얇은 프리프레그 검토)
- 내용: JLC 4층 1.6 mm 1 oz/0.5 oz 템플릿 값(JLC API에서 자동 생성된 파일): JLC04161H-7628 = 외층 Cu 0.035 / 7628 프리프레그 0.2104 mm(εr 4.4) / 내층 Cu 0.0152 / 코어 1.065 mm(εr 4.43) / 대칭. JLC04161H-3313 = 프리프레그 0.0994 mm(εr 4.1), 코어 1.265 mm. -2116 = 0.1164 mm(εr 4.16). -1080 = 0.0764 mm(εr 3.91). JLC 도움말 검색 결과 요약에는 "7628 0.2 mm, 코어 1.065 mm"가 보였으나 그 페이지는 열지 못했다. 얇은 프리프레그(3313 등)를 고르면 리턴 분포가 절반 폭이 되고(0절) 크로스토크가 줄어든다. TI 측정: 같은 배선에서 유전체 14.3 mil → 4.3 mil로 바꾸자 크로스토크 0.45 Vpp → 0.2 Vpp. 단, 임피던스 맞춘 배선 폭(USB 90 Ω 차동)이 바뀌고 비용·가용성은 확인하지 못했다. 제작 노트에 층 순서와 템플릿 이름을 적는다(TI AN098: 층 순서 뒤바뀜 사고 예방).
- 이유: 크로스토크와 리턴 퍼짐은 h에 비례해 커지므로 h가 거의 모든 간격 규칙(A-04, A-22, A-24)의 단위가 된다.
- 근거: [jlcpcb_autogenerated_stackups, G. Suberland, GitHub (JLC API 기반 자동 생성, 저장소가 정확성 미검증이라 명시)](https://github.com/gsuberland/jlcpcb_autogenerated_stackups) — `kicad_stackups/jlcpcb_4L_1.6mm_outer1oz_inner0.5oz_JLC04161H-7628.kicad_pcb`의 `dielectric 1 (thickness 0.2104)`, README "The primary data source was JLCPCB's web API for impedance templates."
- 근거 2: [TI Precision Labs, Crosstalk on PCB Layouts](https://www.ti.com/content/dam/videos/external-videos/ja-jp/9/3816841626001/6307563213112.mp4/subassets/crosstalk-on-pcb-layouts-presentation-quiz.pdf) — 6~7쪽, "decreasing the dielectric thickness significantly reduced crosstalk"
- 근거 3: [CC1xxx/CC2xxx RF PCB checklist, TI AN098, SWRA367A](https://www.ti.com/lit/pdf/swra367) — 12쪽 6.5절, 제작사에 층 배치를 명확히 전달
- 신뢰도: 조건부 — 스택업 수치는 2차 자료(JLC 공식 페이지 미확인, 주문 화면에서 최종 확인 필요). h가 작을수록 좋다는 효과는 강함.
- 이 보드 적용: 보드 전체, 특히 USB 90 Ω 차동 폭 계산과 모든 h 기반 간격.
- 검사 방법: KiCad 보드 설정의 스택업(`(stackup ...)`)이 선택한 템플릿과 같은지 스크립트로 대조. 규칙 수치는 h를 변수로 넣어 계산.

## A-11 전원은 외층 트레이스·Pour로 돌리되 GND 면 위에서, 가장자리를 피하고, 가능한 한 한 층에 모은다
- 내용: (1) 전원 배선도 신호처럼 연속 GND 위(L1↔L2, L4↔L3)로만 지나게 한다. (2) 전원 넷을 보드 가장자리에 돌리지 않는다(ST: VDD 선이 가장자리에서 수신 안테나가 됨). (3) Hubing 지침 모음은 모든 전원 배선을 한 층에 두라고 한다(전원끼리 결합·불필요한 확산 감소). 이 보드에서는 PCB-S06과 충돌할 수 있으니 "전원 주 간선은 L4(또는 한 층)에 모으고 분기만 다른 층" 같은 방식을 사용자에게 묻는다(제안). (4) Espressif: 주 3.3 V 배선 폭 25 mil(0.635 mm) 이상, 층을 바꾸면 비아 2개 이상, 칩 진입 전 10 µF, 전원 배선을 GND 구리로 둘러쌈.
- 이유: 전원 트레이스의 고주파 잡음 전류도 아래 GND 면으로 돌아오므로 면 위에 있어야 루프가 작다. 가장자리 근처에서는 장이 면에 덜 붙잡혀 방사·수신이 커진다.
- 근거: [How to optimize the RF board layout for STM32WL3x MCUs, ST, AN5923 Rev1](https://www.st.com/resource/en/application_note/an5923-how-to-optimize-the-rf-board-layout-for-stm32wl3x-mcus-stmicroelectronics.pdf) — 24쪽 11절, "do no route VDD lines on the PCB edge" (원문 오타 그대로)
- 근거 2: [Espressif ESP32-S3 PCB Layout Design](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Power Supply 4층 절, "Ensure the power traces are surrounded by ground copper."
- 근거 3: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 3쪽 지침 모음, "All power planes and traces should be routed on the same layer."
- 신뢰도: 조건부 — (1)(2)는 강함, (3)은 지침 모음 항목이고 LearnEMC가 SMPS 관련 비슷한 규칙을 "오해의 소지"로 분류(논란 표), (4)는 ESP32 칩 설계용 수치라 모듈 보드에는 참고값.
- 이 보드 적용: VBAT, VBUS, TPS26621 출력, TLV75733P·TPS7A20·TPS7A8101 출력, MAX98357A VDD, SK6812 전원.
- 검사 방법: A-03 스크립트를 전원 넷에도 적용, KiCad 커스텀 DRC `edge_clearance`로 전원 넷클래스 가장자리 이격(A-18 수치), 전원 넷이 쓴 층 수 집계.

## A-12 디커플링 커패시터는 "IC 핀 → 커패시터 → 비아" 순서로, 커패시터 GND 패드 바로 옆에 전용 GND 비아를 둔다
- 내용: 전원면이 없는 이 보드에서는 국부 디커플링 루프(IC 전원 핀 → 커패시터 → GND 비아 → L2 → IC GND 비아 → IC GND 핀)의 면적이 고주파 전원 임피던스를 정한다. 커패시터와 IC 사이에 비아를 넣지 않는다. 커패시터 GND 패드 옆에 전용 GND 비아. 면이 0.5 mm 이상 떨어진 보드에서는 커패시터를 IC에 붙여야 한다(Hubing). 이 보드에서 부품은 Top뿐이고 L2가 0.21 mm 아래라 Top 커패시터의 GND 비아는 L2까지 짧다.
- 이유: 디커플링의 고주파 효과는 연결 인덕턴스가 정하며, 비아를 사이에 두면 IC가 커패시터보다 비아 인덕턴스를 먼저 본다.
- 근거: [TI AN098, SWRA367A](https://www.ti.com/lit/pdf/swra367) — 7쪽 체크리스트 5, "Ensure that decoupling is done pin<>capacitor<>via."
- 근거 2: [Espressif ESP32-S3 PCB Layout Design](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Power Supply 절, "Ground vias should be added close to the capacitor's ground pad"
- 근거 3: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 39쪽, "The inductance of the connection is the most important parameter"
- 신뢰도: 강함.
- 이 보드 적용: ESP32-S3-MINI-1U 3V3, ES8311 DVDD/AVDD/PVDD, OPA2320, MAX98357A VDD, LDO 입출력, BQ25185, TPS26621, SN74LVC1T45, SK6812. 기존 PCB-S10과 함께 적용.
- 검사 방법: 스크립트 — 디커플링 커패시터(넷이 전원·GND인 2핀 C)마다 GND 패드에서 가장 가까운 GND 비아 거리(경고 > 0.5 mm, 제안값), 전원 패드와 IC 전원 핀 사이 경로에 비아가 끼어 있는지(트랙 연결 그래프에서 핀→캡 경로의 비아 수 0).

## A-13 모든 GND 핀은 핀 바로 옆 자기 비아로 L2에 직결한다 (외층 Pour나 트레이스를 거쳐 공용 비아로 가지 않는다)
- 내용: 부품 GND 패드마다 전용 GND 비아를 패드 옆에 둔다. 외층 GND Pour에만 닿고 비아가 먼 연결, 여러 IC GND 핀이 비아 하나를 나눠 쓰는 연결을 금지한다.
- 이유: 외층 Pour를 거치면 리턴이 Pour를 따라 먼 비아까지 가야 해 인덕턴스가 늘고, 공용 비아는 그 비아를 쓰는 회로끼리 그라운드 바운스로 결합시킨다(LearnEMC). 오토라우터·Pour 연결이 이런 연결을 자동으로 만들기 쉽다.
- 근거: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 3쪽 지침 모음, "Connections should be made using a via adjacent to the power or ground pad"
- 근거 2: [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-stm8-stm32-and-legacy-mcus-stmicroelectronics.pdf) — 25쪽, "through the vias placed as close as possible to the device VSS pins"
- 근거 3: [LearnEMC EMC Question of the Week 2025-05-05](https://learnemc.com/qotw-250505) — 정답 "Inductance of connections to ground", 핀마다 자기 비아를 두면 Pour가 인덕턴스를 더하지 않음
- 신뢰도: 강함.
- 이 보드 적용: 전 부품. 특히 ESP32 모듈 GND 패드, ES8311, MAX98357A, TPD4E05U06 GND, USB4105 쉘·GND 핀, 포고핀 GND.
- 검사 방법: 스크립트 — GND 넷 패드마다 가장 가까운 GND 비아(또는 비아-인-패드) 거리, 경고 > 0.5 mm(제안), 비아 하나에 연결된 IC GND 패드 수 > 1이면 경고(트랙 연결 그래프로 판정).

## A-14 외층(L1·L4) GND Pour는 "쓰면 반드시 촘촘히 스티칭"하고, 인접 GND 면이 있으니 EMC 효과를 크게 기대하지 않는다
- 내용: 바로 아래 GND 면이 있으면 외층 Pour의 EMC 이득은 작다(TI·LearnEMC). Pour를 쓴다면 (1) 모든 Pour 조각을 비아로 L2/L3에 연결, (2) Pour 가장자리·끝마다 비아, (3) 비아 간격 λ/10 이하(A-16), (4) 부품 GND 핀 연결은 Pour가 아니라 자기 비아(A-13). Espressif는 USB·UART·전원 배선을 GND 구리와 스티칭 비아로 둘러싸라고 권한다. 사용자 규칙 "GND Pour 최대한 끊기지 않고 연결"은 L2·L3 면에 최우선으로 적용하고, 외층 Pour는 끊긴 조각을 만들지 않는 쪽으로 해석한다(제안).
- 이유: TI 측정(평면 없는 보드, 3700 mil 평행선, 34 mil 간격): Pour 없음 41 mVpp, 떠 있는 Pour 60 mVpp, 한쪽만 접지 85 mVpp(공진), 양끝 접지·다수 비아 ≈ 4 mVpp. 즉 연결이 나쁘면 Pour가 없느니만 못하다. LearnEMC는 면이 0.25 mm 이내 아래에 있으면 Pour가 크로스토크를 의미 있게 줄이지 않는다고 본다.
- 근거: [TI Precision Labs, Crosstalk on PCB Layouts](https://www.ti.com/content/dam/videos/external-videos/ja-jp/9/3816841626001/6307563213112.mp4/subassets/crosstalk-on-pcb-layouts-presentation-quiz.pdf) — 14쪽, "If signal layer is adjacent to GND plane pour may not be needed."; 16~19쪽 측정
- 근거 2: [LearnEMC QOTW 2025-05-05](https://learnemc.com/qotw-250505) — Layer 2가 GND 면이면 Layer 1 GND fill은 보통 권하지 않음
- 근거 3: [Espressif ESP32-S3 PCB Layout Design](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, "Surround the USB traces with ground copper."
- 신뢰도: 조건부 — 출처끼리 권고 방향이 다르다(TI AN098·Espressif는 채우라, LearnEMC는 보통 불필요). 공통점은 "쓰면 반드시 스티칭".
- 이 보드 적용: L1·L4 빈 공간, USB D+/D− 양옆, 포고핀·USB 커넥터 주변. 0.3 mm 외곽 이격(PCB-H05)은 그대로.
- 검사 방법: A-15·A-16 스크립트.

## A-15 고립된 구리 섬, 한 점만 연결된 Pour, 비아 없는 Pour 손가락을 남기지 않는다
- 내용: 외층 Pour 조각마다 GND 비아 2개 이상(양 끝), 길쭉한 손가락은 끝에 비아. 연결되지 않은 섬은 삭제(KiCad 존 설정 "섬 제거: 항상"). 내층은 한 덩어리.
- 이유: 떠 있는 구리나 한 점만 연결된 구리는 공진하는 안테나·결합 경로가 된다(A-14 TI 측정: 한쪽 접지 85 mVpp 공진). TI SZZA009: 한 점 연결 Pour는 실드일 뿐, 두 점 이상이면 도체 격자가 된다.
- 근거: [PCB Design Guidelines For Reduced EMI, TI, SZZA009](https://www.ti.com/lit/pdf/szza009) — PDF 12쪽(본문 8쪽) 2.2.3절, "A ground-fill-pattern geometry connected at only one point is just a ground shield"
- 근거 2: [TI Precision Labs, Crosstalk on PCB Layouts](https://www.ti.com/content/dam/videos/external-videos/ja-jp/9/3816841626001/6307563213112.mp4/subassets/crosstalk-on-pcb-layouts-presentation-quiz.pdf) — 14쪽, "all edges of a pour should have a via"
- 근거 3: [LearnEMC, Bad EMC Design Guidelines](https://learnemc.com/not-so-good-emc-design-guidelines) — 큰 IC 아래 GND 섬은 대체로 나쁜 생각
- 신뢰도: 강함.
- 이 보드 적용: 외층 Pour 전체, 원형 외곽 근처 좁은 조각, 부품 사이 틈 Pour.
- 검사 방법: KiCad 존 "섬 제거" 설정 확인 + 스크립트 — 채움 폴리곤 조각마다 안에 든 GND 비아 수(≥2), 폭이 좁고(예: < 1 mm) 길이가 긴(예: > λ/20 = 2.9 mm, 도출) 손가락 끝 반경 안 비아 유무.

## A-16 스티칭 비아 간격은 최고 관심 주파수의 안내 파장 λg/10 이하, RF 주변은 λg/20 수준으로 한다
- 내용: 출처별 값 — TI AN098: 보드 나머지 비아 λ/10 이하. TI Precision Labs: Pour 비아 λ/10 이하, 디지털 최대 주파수 fc = 1/(π·tr). ST AN5923·AN5407: 비아 간격 D가 λg/20 ≤ D ≤ λg/10, λg = c/(f·√εeff), f는 RF 최고 동작 주파수. Hubing 지침 모음: 가드 트레이스 비아는 λ/4 미만. Johnson: 면 사이 비아 펜스 1/4"(6.35 mm) 간격. 이 보드 도출값: 2.45 GHz에서 λg/10 = 5.8 mm, λg/20 = 2.9 mm(코어 εr 4.43). 제안: 보드 전체 GND 스티칭 ≤ 5.8 mm, ESP32 모듈·U.FL 주변과 USB 커넥터 주변 ≤ 2.9 mm.
- 이유: 비아 사이 틈의 길이가 파장에 비해 작아야 틈이 슬롯처럼 공진·누설하지 않는다. 기준이 되는 파장(자유공간 vs 유전체 안)을 출처마다 다르게 쓰므로 유전체 안 파장(더 짧음, 보수적)을 쓴다.
- 근거: [TI AN098, SWRA367A](https://www.ti.com/lit/pdf/swra367) — 7쪽 체크리스트 11, "Vias on the rest of the board should be no more than λ/10 apart."
- 근거 2: [ST AN5923](https://www.st.com/resource/en/application_note/an5923-how-to-optimize-the-rf-board-layout-for-stm32wl3x-mcus-stmicroelectronics.pdf) — 25쪽 11절, 식 λg/20 ≤ D ≤ λg/10 및 λg = c/(f·√εeff)
- 근거 3: [Noise Isolation, H. Johnson, High-Speed Digital Design Online Newsletter Vol.2 Iss.13](https://sigcon.com/Pubs/news/2_13.htm) — 1/4" 간격 제안, 저자 스스로 "엄밀한 연구를 모른다"고 적음
- 신뢰도: 조건부 — λ/10 대 λ/20, 파장 기준이 출처마다 다르고 실험 근거가 약하다.
- 이 보드 적용: L1·L4 Pour, L2·L3 면 잇기(A-17), 보드 가장자리(A-18), USB·RF 주변.
- 검사 방법: 스크립트 — Pour 영역을 격자(예: 0.5 mm)로 샘플링해 각 점에서 가장 가까운 GND 비아 거리의 최대값 ≤ D/2(경고), 또는 Pour 가장자리를 따라 연속 비아 간격 ≤ D.

## A-17 L2·L3 두 GND 면은 보드 전체에 고르게 분포한 관통 GND 비아로 묶는다 (가장자리 줄만으로 끝내지 않는다)
- 내용: 이 보드의 L2·L3는 1.065 mm 떨어진 두 금속판이다. 신호 비아가 둘 사이를 지나며 리턴이 옮겨 가므로(A-06), 두 면을 A-16 간격으로 고르게 잇는다. LearnEMC는 "가장자리 2 cm마다 비아로 패러데이 케이지" 지침을 나쁜 지침으로 분류하며, 가장자리 비아는 공진 공동을 만들 수 있으니 연결을 보드 전체에 분포하라고 한다. 관통 비아 하나가 L1~L4 GND 전부를 잇는다.
- 이유: 두 면 사이가 드문드문 연결되면 그 사이 공간이 평행판 공동이 되어 신호 비아가 넣은 에너지가 공진 주파수에서 커질 수 있다(물리 도출, 두 GND 면 사이 공동에 대한 직접 측정 자료는 찾지 못함). TI는 기준 GND가 바뀌면 두 GND 면을 비아로 묶으라고 한다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 8쪽 2.4절, "via-stitch both GND planes together to ensure continuous grounding"
- 근거 2: [LearnEMC, Bad EMC Design Guidelines](https://learnemc.com/not-so-good-emc-design-guidelines) — 5번, "It is better to distribute these connections throughout the board."
- 신뢰도: 조건부 — 고르게 묶으라는 방향은 두 출처가 일치하나 간격 수치·공진 억제 효과는 이 구조에 대해 직접 확인하지 못했다.
- 이 보드 적용: 보드 전체(Ø55 mm). 부품 밀도가 높은 곳(150개)은 부품 GND 비아(A-13)가 스티칭을 겸한다.
- 검사 방법: A-16 격자 스크립트를 보드 전체(L2·L3 공통 영역)에 적용 — 모든 점에서 가장 가까운 GND 관통 비아까지 거리 최대값.

## A-18 고속·클록·전원 배선은 보드 가장자리(GND 면 끝)에서 떨어뜨린다
- 내용: 출처별 값 — TI: 고속 차동선은 기준면 가장자리에서 90 mil(2.29 mm) 이상. Hubing 지침 모음: 중요 넷은 가장자리에서 리턴 경로 거리 X의 2배 이상(이 보드 h 0.21 mm → 0.42 mm, 도출). ST: 고주파 신호·VDD를 가장자리에 두지 말 것(수치 없음). TI SZZA009: 잡음 있는 배선을 가장자리에 두지 말 것. LearnEMC: 가장자리에서 떨어뜨리면 근처 물체와의 근거리 결합을 줄이는 데 도움. 이 보드: GND Pour가 외곽에서 0.3 mm 안쪽에서 끝나므로, 고속 넷은 외곽선에서 0.3 + 2.29 = 2.6 mm 이상(제안), 그 밖의 신호·전원은 최소 2h = 0.42 mm보다 넉넉히.
- 이유: 면 끝에서는 장이 면에 붙잡히지 않고 바깥으로 휘어(fringing) 방사·수신이 커진다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 9쪽 3.2절, "routed ≥ 90 mils from the edge of the reference plane"
- 근거 2: [ST AN5923](https://www.st.com/resource/en/application_note/an5923-how-to-optimize-the-rf-board-layout-for-stm32wl3x-mcus-stmicroelectronics.pdf) — 3쪽, "Do not route high-frequency signals on the edges of the board."
- 근거 3: [TI SZZA009](https://www.ti.com/lit/pdf/szza009) — PDF 17쪽 2.4.1절, "Never run noisy traces on the outside edge of the board."
- 신뢰도: 조건부 — 원칙은 강하나 수치가 출처마다 2h~2.29 mm로 크게 다르다.
- 이 보드 적용: 원형 외곽 근처 배치되는 USB4105(가장자리 커넥터라 D+/D− 시작점은 예외 불가피 — 커넥터에서 안쪽으로 바로 들어오게), 포고핀, 엔코더, 택트 스위치 배선, VBAT 배선.
- 검사 방법: KiCad 커스텀 DRC — `(rule "HS edge" (constraint edge_clearance (min 2.6mm)) (condition "A.NetClass == 'HS'"))`, 전원 넷클래스도 별도 규칙.

## A-19 비아·THT 핀의 안티패드가 이어져 내층 GND에 긴 슬롯이 생기지 않게 한다 (커넥터·모듈 팬아웃·비아 열)
- 내용: 내층 GND 면에서 GND가 아닌 비아·핀 둘레는 구리가 빠진다(안티패드). 비아를 촘촘히 한 줄로 세우면 이 구멍들이 이어져 슬롯이 된다. 비아 사이에 구리 띠가 남도록 간격을 벌리거나 엇갈려 놓고, 그 슬롯을 신호가 가로지르지 않게 한다(A-03). TI SZZA009: 100 mil 간격 핀 열 사이로 면이 이어지게(한 줄 구멍이 긴 슬롯보다 훨씬 낫다). 반대 방향 고려: TI는 고속 신호 비아 안티패드를 30 mil(0.76 mm)로 크게 하라고 하므로, 크게 할수록 이 규칙과 부딪힌다(논란 표).
- 이유: 구멍이 이어진 슬롯은 리턴을 돌아가게 하고 슬롯 안테나가 된다. ST는 비아가 리턴 경로의 슬롯처럼 작용한다고 그림으로 보인다.
- 근거: [TI SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 17쪽, "Do not create slots, for example in the ground plane, by using closely placed vias"
- 근거 2: [TI SZZA009](https://www.ti.com/lit/pdf/szza009) — PDF 10쪽(본문 6쪽) 2.1.7절·그림 5, "a row of holes is much better than having a long slot"
- 근거 3: [How to optimize the RF board layout for STM32WL5x/Ex MCUs, ST, AN5407 Rev4](https://www.st.com/resource/en/application_note/an5407-how-to-optimize-the-rf-board-layout-for-stm32wl5xex-mcus-stmicroelectronics.pdf) — 14쪽 그림 13, "Vias act like slots in return path"
- 신뢰도: 강함.
- 이 보드 적용: USB4105-GF-A THT 쉘 고정 핀과 그 옆 신호 비아, 포고핀(THT면 해당), ESP32-S3-MINI-1U 패드에서 L4로 내려가는 팬아웃 비아 열, 엔코더 THT 핀, 배터리 커넥터.
- 검사 방법: 스크립트 — L2·L3 채움 폴리곤의 내부 구멍(interior ring)마다 최대 길이 측정. 하나의 구멍이 둘 이상의 비아/핀을 포함하거나 길이 > 제안 2 mm이면 경고, 그 구멍 위 ±3h 띠 안을 지나는 신호 트랙이 있으면 오류. 인접 안티패드 사이 남은 구리 폭(웹)도 측정.

## A-20 열 릴리프는 전기적 이유로 피할 필요는 작다; 열 비아·전력 패드는 solid, 작은 수동 부품 패드는 릴리프 허용
- 내용: LearnEMC: 열 릴리프가 더하는 인덕턴스는 부품 연결 전체 인덕턴스에 비해 무시할 만해 고주파 연결에도 피할 필요 없음. TI SLVA959B: 열 비아는 열 릴리프 금지, 내층 GND와 둘레 전체로 연결. 정리: (1) GND 비아·열 비아는 solid 연결, (2) 노출 패드(EPAD) IC의 GND·열 패드와 그 비아는 solid, (3) 0402/0603 수동 부품 SMD 패드는 납땜 품질을 위해 열 릴리프 허용(제안).
- 이유: 스포크가 전류 흐름을 좁히는 길이는 짧아 인덕턴스 증가가 작고, 열 저항은 크게 늘어난다.
- 근거: [LearnEMC QOTW 2023-04-24](https://learnemc.com/qotw-230424) — 열 릴리프는 "negligible inductance", "no need to avoid them"
- 근거 2: [Best Practices for Board Layout of Motor Drivers, TI, SLVA959B](https://www.ti.com/lit/pdf/slva959) — 9쪽 2.4절, "Thermal relief connections should not be used for thermal vias"
- 신뢰도: 조건부 — 전기 측면과 열 측면 결론이 다르다. 오래된 지침은 고주파 연결에 릴리프를 피하라고 했다(LearnEMC가 언급).
- 이 보드 적용: BQ25185, TPS26621, TPS7A20·TLV75733P·TPS7A8101(패키지에 열 패드가 있으면), MAX98357A, ES8311 EPAD(있으면) → solid. 디커플링·저항 패드 → 릴리프 허용.
- 검사 방법: KiCad 존의 패드 연결 설정과 커스텀 DRC `zone_connection` 제약으로 지정(예: EPAD 패드 solid). 스크립트로 EPAD·열 비아의 연결 방식 확인.

## A-21 20H 규칙(전원면을 GND면보다 20h 안쪽으로)은 쓰지 않는다 — 이 보드는 전원면이 없어 해당 없음
- 내용: 20H 규칙은 전원면 가장자리를 GND면보다 20×(면 간격)만큼 들여 방사를 줄인다는 규칙이다. Shim·Hubing의 측정·모델에서 20H 보드의 방사는 오히려 약간 높았다(2~3 dB 계산, 공진에서 최소 3.6 dB). LearnEMC는 이를 미신으로 분류하고, 전원면이 두 GND면 사이에 있으면 가장자리 방사는 무시할 만하다고 한다. 이 보드는 내층이 GND/GND라 대상이 없다. 남는 교훈은 "배선과 면을 가장자리에서 떼면 근거리 결합에 도움"(A-18).
- 이유: 전원면을 줄이면 공진 주파수만 옮겨 갈 뿐 최대 방사는 줄지 않는다(LearnEMC).
- 근거: [20-H Rule Modeling and Measurements, H. Shim·T. Hubing, IEEE EMC Symp. 2001](https://cecas.clemson.edu/cvel/pdf/EMCS01-939.pdf) — 초록, "the radiation from a board implementing the 20-H rule is actually slightly higher"
- 근거 2: [LearnEMC, Common EMC Design Myths](https://learnemc.com/emc-design-myths) — 20-H 항목, "there is no data that generally supports"
- 신뢰도: 약함(미신).
- 이 보드 적용: 해당 없음(전원면 없음). 외층 전원 Pour에 같은 논리를 적용할 이유도 찾지 못했다.
- 검사 방법: 없음.

## A-22 평행 배선 간격은 "3W"가 아니라 기준면 높이 h 기준으로 정한다 (최소 3h, 민감선은 더)
- 내용: LearnEMC: −20 dB 이하 크로스토크를 원하면 간격 ≥ 3H(H는 기준면 위 높이), 폭은 결합에 거의 영향 없음, 3W는 오해. 이 보드: 3h = 0.63 mm(7628) / 0.30 mm(3313). 출처별 다른 값 — TI SPRAAR7: 고속 차동쌍 사이 5W(6 mil 폭이면 30 mil), 다른 신호와 30 mil(0.76 mm), 클록·주기 신호와 50 mil(1.27 mm). TI SCAA082A: 폭의 2~3배. TI Precision Labs 측정: 얇은 유전체(4.3 mil)에서는 간격을 8→16 mil로 늘린 뒤로는 더 늘려도 거의 변화 없음, 두꺼운 유전체(14.3 mil)는 32 mil까지 계속 감소. 결합은 평행 길이에 비례하므로 짧은 병행은 완화 가능.
- 이유: 결합은 리턴 전류·장의 퍼짐(h에 비례)과 간격의 비 s/h로 정해진다(0절 1/(1+(s/h)²)).
- 근거: [LearnEMC, Common EMC Design Myths](https://learnemc.com/emc-design-myths) — 3W 항목, "setting the spacing based on the trace width makes no sense"
- 근거 2: [LearnEMC QOTW 2025-09-29](https://learnemc.com/qotw-250929) — 정답 Height(3H)
- 근거 3: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 9쪽 3.1절, "This spacing is referred to as the 5W rule."
- 신뢰도: 조건부 — 3W의 근거는 약하지만(LearnEMC), 이 보드처럼 W≈h 이상이면 3W가 3h를 대개 만족해 결과는 비슷하다. 실제 허용 크로스토크는 회로마다 다르다.
- 이 보드 적용: I2S BCLK ↔ 마이크 아날로그선, SK6812 데이터 ↔ 오디오, USB D+/D− ↔ 다른 신호, 엔코더 입력.
- 검사 방법: KiCad 넷클래스 간 커스텀 clearance 규칙, 예: `(rule "CLK to ANALOG" (constraint clearance (min 1.2mm)) (condition "A.NetClass == 'CLK' && B.NetClass == 'ANALOG'"))`. 병행 길이는 스크립트로(간격 < 기준인 구간 길이 합).

## A-23 가드 트레이스·GND 실드 비아는 기본으로 쓰지 않고, 쓸 때는 양끝 + 길이를 따라 λ/10 이하 간격 비아로 L2에 묶는다
- 내용: 사용자 규칙 "전원 근처에 둬야 하면 GND shield via"의 올바른 구성. (1) 먼저 간격을 늘린다 — 가드를 넣으려고 간격을 줄이면 손해(Johnson: 고속 판에서 간격·높이가 가장 큰 무기). (2) 가드는 떠 있으면 효과 없음, 한쪽만 접지하면 원단 크로스토크가 커지고 공진, 양끝 접지에서만 근단·원단 모두 감소(Adamczyk 측정). (3) 길이를 따라 GND 비아: TI는 λ/10, Hubing 지침 모음은 λ/4 미만. 이 보드는 λg/10 = 5.8 mm(2.45 GHz) 또는 디지털만이면 그보다 넓어도 되나, 짧은 보드라 간격 ≤ 5 mm(제안)로 통일. (4) 가드 트레이스 대신 비아가 박힌 GND Pour 띠로 구현해도 같다(A-14 조건). (5) LearnEMC·Johnson: 견고한 GND 면 위 마이크로스트립에서는 효과가 작거나 오히려 나빠질 수 있다 — 오디오 대역 아날로그처럼 저주파·고임피던스 신호에서만 의미가 클 수 있다(Johnson: 2층 오디오 보드에서 한 자릿수 이상 감소).
- 이유: 가드가 리턴 경로를 신호 가까이에 만들어야 효과가 있는데, 바로 아래 0.21 mm에 GND 면이 이미 있으므로 가드의 추가 이득이 작다. 비아 간격이 길면 가드 자체가 공진하는 안테나가 된다.
- 근거: [Guard Traces, H. Johnson, High-Speed Digital Design Online Newsletter Vol.15 Iss.02](https://www.sigcon.com/Pubs/news/15_02.htm) — "the guard trace provides almost no benefit" (면이 있는 디지털 보드)
- 근거 2: [Crosstalk between PCB Traces – Part 2: Impact of a Guard Trace, B. Adamczyk 외, In Compliance Magazine 2024](https://digital.incompliancemag.com/issue/july-2024/crosstalk-between-pcb-traces-time-and-frequency-domain-measurements/) — "Grounding the shield at both ends reduces both the near-end and far-end induced voltages."
- 근거 3: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 3쪽 지침 모음, "vias located less than one-quarter wavelength apart at the highest frequency"
- 근거 4: [LearnEMC QOTW 2023-12-25](https://learnemc.com/qotw-231225) — 클록 가드 레일은 논문으로 반박된 지침, 마이크로스트립 결합을 오히려 나쁘게 할 수 있음
- 신뢰도: 조건부 — 효과는 구조·주파수 의존. 쓴다면 구성법(양끝·비아)은 측정 근거가 있다.
- 이 보드 적용: 전원 넷(VBAT, LDO 출력, MAX98357A VDD) 옆을 지나야 하는 IM73A135→OPA2320→ES8311 아날로그선, I2S 선. 이 보드 Pour 이격 규칙과 함께.
- 검사 방법: 스크립트 — GND 가드 트랙·Pour 띠마다 양끝 반경 0.5 mm(제안) 안 GND 비아 유무, 길이를 따라 비아 간격 최대값 ≤ 5 mm, 떠 있는 GND 조각 없음(A-15).

## A-24 전원 넷과 고속·아날로그 신호는 거리로 먼저 떼고, 가까이 지나야 하면 직각 교차·다른 층·실드 순으로 대응한다
- 내용: 순서 — (1) 배치로 분리(floor planning, TI). (2) 같은 층 평행 간격: 최소 3h(−20 dB 추정), 아날로그 마이크선처럼 민감하면 5.5h 이상(−30 dB 추정, 도출: 7628 기준 1.15 mm) 또는 TI 일반 keep-out 30 mil(0.76 mm)·클록 50 mil(1.27 mm) 중 큰 값. (3) 교차가 필요하면 직각으로 — Johnson: 직각 교차에서는 자기 결합이 상쇄되고 1 GHz에서도 1 % 수준(거친 상한). (4) 이 보드는 L1과 L4 사이에 GND 면 두 장(L2·L3)이 있으므로, 민감선(L1)과 전원선을 서로 다른 외층에 두면 면이 차폐한다(물리 도출, 이 구조의 결합량을 측정한 자료는 찾지 못함). (5) 그래도 같은 층에서 가까이 가야 하면 A-23 구성의 GND 실드. TPD4E05U06: ESD 보호 전(커넥터 쪽) 배선과 보호 후 배선을 떼라. TI: 스위칭 레귤레이터 근처로 고속선 금지(이 보드는 스위칭 레귤레이터 없음).
- 이유: 크로스토크는 간격/높이 비, 병행 길이, 가장자리 속도에 따른다(TI 측정). 전원 넷은 부하 전류 잡음과 앰프 PWM 잡음을 넓게 실어 나르므로 피해자 쪽 임피던스가 높은 아날로그 입력에 특히 위험하다.
- 근거: [TI SPRAAR7J](https://www.ti.com/lit/pdf/spraar7) — 9쪽 3.1절, "maintain a minimum keep-out area of 30 mils to any other signal"
- 근거 2: [Crosstalk at Right Angles, H. Johnson, HSDD Newsletter Vol.2 Iss.06](https://sigcon.com/Pubs/news/3_6.htm) — 직각 교차 시 자기 결합 상쇄, 1 GHz에서 약 1 % 추정
- 근거 3: [TPD4E05U06 데이터시트, TI, SLVSBO7O](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf) — 16쪽 7.4.1절, "keeping any unprotected traces away from the protected traces"
- 근거 4: [LearnEMC QOTW 2025-09-29](https://learnemc.com/qotw-250929) — 3H에서 −20 dB 이하
- 신뢰도: 조건부 — 방향은 강하나 "몇 mm"는 허용 크로스토크·병행 길이에 따라 다르고, 수치 일부는 도출이다.
- 이 보드 적용: VBAT·VBUS·LDO 출력·MAX98357A VDD·SK6812 전원 ↔ IM73A135 출력, OPA2320 입력·출력, ES8311 MIC 입력, I2S, USB D+/D−. USB 커넥터 → TPD4E05U06 구간.
- 검사 방법: KiCad 넷클래스(PWR, ANALOG, HS, CLK) 간 커스텀 clearance(A-22 형식) + 스크립트로 병행 길이 집계, 다른 층 교차는 각도(80~100° 허용, 제안) 확인.

## A-25 직각 굽힘 금지는 EMI 근거로는 약하다 — 다만 RF·고속 차동·ESD 보호 구간은 제조사 권고(135° 이상·둥근 모서리)를 따른다
- 내용: Johnson: 8 mil 50 Ω 마이크로스트립 직각은 지연 약 1 ps, 여분 용량 약 0.012 pF, 2 Gbps까지 문제 없음, 모서리가 작아 원거리 방사에 영향 못 줌. LearnEMC: 90° 모서리가 방사를 늘린다는 것은 미신, 신호 무결성은 매우 높은 속도에서만. 반대 주장 — TI SCAA082A는 직각이 방사를 늘릴 수 있다며 45° 두 번 이상을 권한다. 조건부 적용 — Espressif RF 배선 135°, TI 고속 차동 > 135°, TPD4E05U06 보호 배선은 둥근 모서리(ESD의 높은 전압에서 모서리 전계가 결합을 키움). 정리: 일반 신호는 45°로 그려도 되지만 위반이 오류는 아니다(제안: 경고 없음). USB D+/D−, RF, ESD 보호 구간만 규칙화.
- 이유: 모서리의 여분 구리는 파장에 비해 아주 작아 수 GHz 이하에서는 임피던스 변화와 방사가 무시할 만하다.
- 근거: [Who's Afraid of the Big Bad Bend?, H. Johnson, EDN 2000-05](https://www.sigcon.com/Pubs/edn/bigbadbend.htm) — "cannot noticeably affect the far-field radiation"
- 근거 2: [LearnEMC QOTW 2023-12-25](https://learnemc.com/qotw-231225) — 90° 굽힘 회피 지침은 반박됨, 방사 차이 없음
- 근거 3(반대·조건): [TI SCAA082A](https://www.ti.com/lit/pdf/scaa082) — 14쪽 2.5절, "A right angle in a trace can cause more radiation." / [TPD4E05U06](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf) — 16쪽, "Electric fields tend to build up on corners, increasing EMI coupling."
- 신뢰도: 약함(EMI 근거) — 단 RF·고속 차동·ESD 보호 구간은 제조사 권고라 조건부로 유지.
- 이 보드 적용: USB D+/D−(TPD4E05U06 전후), ESP32 모듈 RF(U.FL은 모듈에 있어 기판 RF 배선은 없을 수 있음 — 확인 필요).
- 검사 방법: 스크립트 — 해당 넷클래스 트랙의 연속 세그먼트 사이 꺾임 각도(내각 < 135°면 경고).

## A-26 디커플링은 "작은 값 병렬"보다 연결 인덕턴스가 성능을 정한다 — PCB-S10을 이 관점으로 해석한다
- 내용: LearnEMC: 큰 세라믹 커패시터에 작은 값 커패시터를 병렬로 더해도 유효 주파수가 넓어지지 않으며(최고 유효 주파수는 연결 인덕턴스가 정함), 값 차이가 큰 세라믹 병렬은 반공진을 만들 수 있다. Hubing(전원면 없는 보드): 낮은 인덕턴스 전원 분배, 국부 디커플링은 장치 요구에 맞춰, "커패시터 두 개가 하나보다 훨씬 나을 수 있다", 인덕턴스를 줄여 공진 회피. 기존 PCB-S10 "작은 값부터 핀 가까이"는 "가장 낮은 인덕턴스로 연결할 커패시터를 핀에 가장 가깝게"로 읽는 것이 근거에 맞다(제안, 사용자 확인 필요). 같은 값·같은 크기 부품 통일(사용자 메모리 규칙)과도 맞는다.
- 이유: MLCC의 고주파 임피던스는 패키지·패드·비아 루프 인덕턴스가 정하고, 같은 크기(예: 0402)면 값이 달라도 그 영역 임피던스는 비슷하다.
- 근거: [LearnEMC, Common EMC Design Myths](https://learnemc.com/emc-design-myths) — 병렬 디커플링 항목, "virtually no situation" (작은 값 병렬이 좋은 경우)
- 근거 2: [Hubing 2007 슬라이드](https://cecas.clemson.edu/cvel/Presentation_Slides/Automotive-Circuit-Board-Layout.pdf) — 41쪽 "With no power plane", 두 커패시터가 하나보다 나을 수 있음·L 최소화
- 신뢰도: 조건부 — 두 출처 모두 "인덕턴스가 핵심"에 동의하나, 작은 값 병렬의 득실은 출처·조건마다 다르다. IC 데이터시트가 특정 값 조합을 요구하면 그것이 우선.
- 이 보드 적용: 모든 IC 전원 핀 디커플링(A-12와 함께).
- 검사 방법: 배치 규칙은 A-12 스크립트로. 값 조합은 회로도 검토 항목(배선 DRC 아님).

---

## 논란 있는 규칙

| 규칙 | 지지 자료 | 반박·제한 자료 | 판정 | 이 보드 처리 |
|---|---|---|---|---|
| 20H 규칙 | (지지 1차 자료 못 찾음. 원 제안자 King 문헌은 미확인) | Shim·Hubing 2001 측정: 오히려 방사 약간 증가. LearnEMC 미신 분류 | 약함(미신) | 해당 없음(전원면 없음), A-21 |
| 3W 규칙(크로스토크) | TI SCAA082A 2~3W, TI SPRAAR7 5W(차동쌍 사이) | LearnEMC: 폭은 무관, 3H가 맞음 | 조건부 | h 기준으로 대체, A-22 |
| 3W 규칙(전원·GND 배선 폭을 신호의 3배) | Hubing 지침 모음 항목 | LearnEMC: "필요하지도 충분하지도 않음", 실제 필요로 크기 결정 | 약함 | PCB-S03(전류 계산)로 대체 |
| 가드 트레이스 | Johnson(2층·오디오에서 큼), Adamczyk(양끝 접지 시 감소), Hubing 지침 모음 | Johnson(면 있는 디지털 보드에서 거의 무익), LearnEMC(반박·악화 가능), Adamczyk(근거리 측정 효과 작음) | 조건부 | 간격 우선, 쓰면 양끝+λ/10 비아, A-23 |
| 직각 굽힘 금지 | TI SCAA082A(방사 증가 주장), TPD4E05U06(ESD 모서리 전계), TI SPRAAR7·Espressif(고속·RF 135°) | Johnson(2 Gbps까지 무해, 방사 무영향), LearnEMC(미신) | 약함(EMI) / 조건부(RF·ESD·고속) | A-25 |
| 스티칭 간격 λ/10 대 λ/20 | TI AN098·TI PL: λ/10. ST AN5923·AN5407: λg/20~λg/10 | 파장 기준(자유공간/유전체) 불일치, 실험 근거 약함(Johnson도 연구 부재 언급) | 조건부 | 유전체 안 λg로 계산, 전체 λg/10·RF 주변 λg/20, A-16 |
| 가장자리 비아 펜스 | ST AN5923(가장자리 비아 고리로 fringing 방사 감소) | LearnEMC(가장자리만 박으면 공진 공동, 전체에 분포가 낫다) | 조건부 | 전체 분포 + 가장자리 포함, A-17·A-18 |
| 외층 GND Pour | TI AN098(빈 곳 채우고 스티칭), Espressif(USB·UART·전원 둘레 GND 구리), TI PL(잘 접지하면 감소) | LearnEMC(L2가 GND면이면 보통 불필요, 인덕턴스 연결 유발), TI PL(인접 면 있으면 불필요할 수 있음, 접지 나쁘면 악화) | 조건부 | 쓰면 스티칭·섬 제거 필수, A-14·A-15 |
| 열 릴리프 금지(고주파) | 오래된 지침(LearnEMC가 언급), TI SLVA959B(열 비아는 solid, 열 이유) | LearnEMC(인덕턴스 무시할 만함) | 조건부 | 열·전력 패드 solid, 작은 패드 허용, A-20 |
| AGND/DGND 분할 | 일부 ADC 데이터시트·옛 관행(TI PL이 "30년 전 권장"이라 언급) | TI PL(분할+페라이트 최악), ST AN1709, TI SCAA082A, Hubing | 약함(분할 쪽) | 단일 GND, A-05 |
| 내층 GND/GND 대 GND/PWR | TI SPRAAR7(고속 기준을 전원면에 두지 말라), Hubing(전원면 항상 필요하지 않음) | ST AN1709(GND·PWR 면이 스택업 용량 제공) | 조건부(트레이드오프) | 사용자 결정(GND/GND) 유지, 국부 디커플링 강화, A-09·A-12 |
| 작은 값 디커플링 병렬(PCB-S10) | 널리 퍼진 관행, Hubing(커패시터 2개가 나을 수 있음) | LearnEMC(값이 아니라 연결 인덕턴스가 결정, 반공진 위험) | 조건부 | PCB-S10 해석 변경 제안, A-26 |
| 고속 비아 안티패드 크게(30 mil) / SMD 패드 아래 기준면 보이드(60 %·100 %) | TI SPRAAR7·SLLA414(USB3급 손실·용량 감소) | 면 연속성·슬롯 위험(A-19), TI SZZA009 | 조건부 | USB 2.0(480 Mbps)에 필요한지 근거 미확인 — 기본은 보이드 만들지 않음 |
| 전원 배선을 한 층에 모으기 | Hubing 지침 모음, Hubing 2007 논문 VI절 | LearnEMC(SMPS 관련 유사 지침은 오해 소지, 스위칭 루프에 집중), 기존 PCB-S06과 충돌 | 조건부 | 사용자에게 선택 질문, A-11 |

## 미확인·못 찾은 것

- Henry Ott, *Electromagnetic Compatibility Engineering*(Wiley 2009): 책을 열지 못했다. TI Precision Labs 4쪽이 리턴 분포 그림의 출처로 인용한 것만 확인. Ott 웹사이트(hottconsultants.com)는 다른 도메인으로 넘어가 열리지 않았고, 보관본 열람은 이 환경에서 허용되지 않았다. Ott의 4층 스택업 글(SIG/GND/GND/SIG 평가)은 미확인.
- Analog Devices 자료 전부(MT-031, MT-101, Analog Dialogue "Staying Well Grounded", "Passing EMI Compliance Testing the First Time Part 4", Maxim "Follow the Path of Least Impedance"): analog.com이 응답하지 않아 열지 못함. 미확인.
- IPC-2221/IPC-2141: 유료 표준, 미확인. 열 릴리프·임피던스 규칙에 IPC 근거를 적지 않았다.
- NXP AN2321·AN12298: 내려받기가 HTML로 막혀 미확인.
- Microchip AT11309(Altium RF 레이아웃, 50 mil 둘레 스티칭 예): 검색 요약만 봤고 문서는 열지 않음. 미확인.
- Würth Elektronik 응용 노트: 이 주제(리턴·스티칭·Pour)로 찾은 1차 자료 없음.
- Eric Bogatin 1차 자료(리턴 비아 거리, 3W): 저자 확인되는 문서를 찾지 못함.
- Hubing, "PCB EMC Design Guidelines: A Brief Annotated List"(2003): core.ac.uk 사본이 봇 차단으로 열리지 않음. 대신 2007 슬라이드의 지침 모음(Hubing이 "지침에 의존하지 말라"고 함께 경고)을 인용했다.
- JLCPCB 공식 스택업 페이지: `jlcpcb.com/quote/pcbOrderFaq/PCB Stackup`은 404, 도움말 문서들은 수치가 그림이라 텍스트로 확인 불가. 수치는 JLC API에서 자동 생성했다고 밝힌 GitHub 저장소(정확성 미검증 명시) 값이다. 주문 화면의 스택업 표시로 최종 확인 필요. 3313 등 얇은 프리프레그의 추가 비용·리드타임도 미확인.
- 두 GND 면(L2·L3) 사이 평행판 공동 공진과, L1↔L4 사이 두 GND 면의 차폐량: 이 구조를 직접 측정·모델한 자료를 찾지 못함. A-17·A-24의 해당 설명은 물리 도출.
- 리턴 비아를 신호 비아에서 "몇 mm 이내"로 둘지에 대한 TI 200 mil 외의 1차 수치: 못 찾음(2차 자료의 "20 mil 이내" 등은 출처 불명이라 쓰지 않음).
- In Compliance의 Ott 인용 기사("Alternative Paths of the Return Current", "PCB Return-Current Distribution in a Microstrip Line"): 본문이 비어 있거나 숫자가 뒤섞여 사용하지 않음. 리턴 분포는 TI SLYT499·Johnson의 식에서 직접 계산했다.
- 이 보드 부품별 배치 권고: ES8311 AGND/DGND 연결 권고, MAX98357A·BQ25185·TPS26621 레이아웃 절, ESP32-S3-MINI-1U 모듈 아래 GND 비아 권고는 이 문서 범위(A)에서 확인하지 않음. OPA2320 데이터시트 레이아웃 절은 바이패스를 핀 가까이 두라는 일반 문장뿐이었다.
- USB 2.0 HS에서 ESD 패드 아래 기준면 보이드(TI 60 %)가 필요한지: 근거 미확인.
