# C. 아날로그·오디오·혼성 신호, RF, ESD·커넥터, 스위칭 부하 — EMI/EMC 배선 규칙 후보

- 조사일: 2026-12-18. 조사자: 조사 에이전트 C.
- 범위: 혼성 신호 접지, 저레벨 아날로그(마이크·OP앰프·코덱), D급 앰프, RF(ESP32-S3-MINI-1U), ESD·커넥터, 스위칭 부하·기계 접점·민감 핀, 클록·테스트 포인트, 인증 점검표.
- 전제: `00_user-rules.md`의 4층(L1 신호 / L2 GND / L3 GND / L4 신호), 내층 GND Pour만, 부품 Top 실장.
- 이 보드의 넷·부품은 `projects/interview-test/02-PCB/04-Project/interview-test/` 회로도에서 `kicad-cli sch export netlist`로 뽑은 넷리스트로 확인했다(2026-12-18).
- 인용은 규칙마다 15단어 이하 한 구절. 나머지는 요약. "확인한 구절"은 원문 PDF 텍스트에서 직접 복사했거나(로컬 데이터시트·내려받은 PDF), 웹 페이지는 WebFetch 추출 결과에서 옮겼다(웹 페이지 구절은 도구가 옮긴 것이라 한 글자 차이가 있을 수 있음).
- 접속 실패: analog.com(ADI MT-031, Analog Dialogue), mouser.com의 Infineon AN558, TDK InvenSense, FCC KDB 원문은 열지 못했다. "미확인·못 찾은 것"에 정리.

### 이 보드에서 먼저 알아야 할 회로도 사실 (넷리스트 확인)
- **GNDA가 별도 넷이다.** GNDA(21개 노드: U401 ES8311 5·10·20·21번, U404 OPA2320 4번, MIC401 4·5번, U403 TPS7A20 2번, C401~C415 일부)와 GND가 **R401(0R)** 하나로 이어져 있다. KiCad에서 GND Pour는 GNDA 패드에 붙지 않으므로, 그대로 배선하면 L2·L3 GND면이 아날로그 부품 아래에서 사실상 분할된다(C-01, C-06).
- **VDD_AUDIO 한 레일이 ES8311 AVDD(11번)·DVDD(4번)와 MAX98357A VDD(7·8번)를 함께 먹인다**(출처 U8 TPS7A8101). D급 전원 전류가 코덱 아날로그 전원과 같은 넷을 쓴다(C-05, C-15).
- 마이크 경로: MIC401 OUT+/OUT− → U404 3·5번(비반전 입력, 전압 추종) → U404 1·7번 → C407/C408(1µF) → ES8311 MIC1P(18)/MIC1N(17).
- I2S BCLK·WS·DOUT은 ESP 쪽 직렬 저항(R307·R308·R309, 33Ω) 뒤에서 U401과 U402 두 곳으로 갈라진다.
- USB-C J1 셸(SH)은 GND에 직결. D1(TPD4E05U06)이 USB_DP/DN/CC1/CC2, D4(TSD05C)가 VBUS, D3(TSD05C)가 VBUS_POGO, D2(TPD4E05U06 1채널)가 J2 4번(FPC, 포고 쪽)을 보호.
- ESP_EN: R301 10kΩ, C303 1µF, TP-M1. ESP_BOOT(IO0): TP-M2. ESP_TXD0/RXD0: TP-M3/TP-M4.
- 엔코더 SW501 A/B: R501·R502(10kΩ 풀업) → R503·R504(10kΩ 직렬) → ESP 핀, C501 등 필터 캡은 ESP 핀 쪽. SW502(버튼) ENC_SW: R505/R506.
- LED: U501(SN74LVC1T45) B → R507(470Ω) → D501 DIN, D501~D507 줄, 각 LED에 100nF(C507~C513), VDD_LED에 10µF(C506).

---

## 1. 혼성 신호 접지

## C-01 GND면은 하나로 둔다. AGND/DGND로 면을 나누지 않는다
- 내용: L2·L3는 GND 넷 하나의 연속된 면으로 만든다. 아날로그와 디지털은 면을 자르지 않고 **부품 배치 구역(partition)**으로 나눈다(C-02). 회로도의 GNDA를 별도 Pour 섬으로 만들지 않는다. 권장: 회로도에서 GNDA를 GND로 합치거나(회로 에이전트·사용자 승인 필요), 합치지 못하면 C-06의 다리 방식을 쓴다.
- 이유: 면을 자르면 경계를 넘는 신호의 귀환 전류가 다리까지 돌아가 루프 면적이 커지고, 이 루프가 방사와 수신 안테나가 된다. 두 면이 전원에서만 만나면 서로 다른 RF 전위의 두 판이 다이폴 안테나가 된다. 하나의 면에서는 귀환 전류가 신호선 바로 아래로 흘러 디지털 귀환 전류가 아날로그 구역을 지나지 않는다(구역이 지켜질 때).
- 근거: [Grounding in mixed-signal systems demystified, Part 2, TI Analog Applications Journal 2Q 2013, SLYT512 (Pithadia, More)](https://www.ti.com/lit/pdf/slyt512) — p.5, "It is preferred to have a continuous ground plane to avoid such long ground loops"
- 근거 2: [EMC design guide for STM8, STM32 and legacy MCUs, ST, AN1709 Rev 5](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) — §5.1.3 Ground connections, "The split of analog and digital ground is not recommended."
- 근거 3: [Introduction to Printed Circuit Board Layout for EMC, LearnEMC](https://learnemc.com/pcb-layout) — "The guideline to gap ground planes between analog and digital components is usually terrible advice"
- 신뢰도: 강함 — TI·ST·LearnEMC(Hubing)가 같은 결론. ADI(Bryant)도 변환기 두 접지핀을 같은 면에 붙이라고 해 반대하지 않는다(C-03). Hubing은 "Having more than one ground"를 흔한 실패 원인으로 꼽는다(C-48).
- 이 보드 적용: GNDA 넷(U401·U404·MIC401·U403·C4xx)과 R401(0R). 지금 회로도대로면 GNDA Pour가 따로 생긴다.
- 검사 방법: 스크립트로 L2·L3 zone의 넷이 모두 `GND`인지, 층마다 zone 덩어리 수가 1인지(KiCad zone filled polygon 개수) 확인. GNDA zone이 있으면 경고. KiCad DRC의 "isolated copper" 검사도 함께 본다.

## C-02 아날로그 구역과 디지털 구역을 나누고, 각 신호는 자기 구역 안에서만 배선한다
- 내용: 배치 단계에서 아날로그 구역(MIC401, U404, U403, U401의 아날로그 핀 쪽, 관련 C4xx)과 디지털 구역(U301, U501, LED, USB)을 정하고, 아날로그 넷은 아날로그 구역에서만, 디지털 넷은 디지털 구역에서만 배선한다. 경계를 넘는 넷은 코덱 바로 위(C-03)에서만 넘는다. 이 규칙은 L1·L4 **모든 층**에 적용한다(C-13).
- 이유: 단일 GND면에서 귀환 전류는 신호선 바로 아래로 모인다. 디지털 신호가 아날로그 구역을 지나면 그 귀환 전류도 아날로그 구역의 GND면을 지나가 아날로그 기준 전위에 잡음을 얹는다. 구역 분리는 면을 자르지 않고 같은 효과를 얻는 방법이다.
- 근거: [SLYT512, TI](https://www.ti.com/lit/pdf/slyt512) — p.6, "partition it into analog and digital sections, and apply discipline in routing"
- 근거 2: [PCB Design Guidelines For Reduced EMI, TI, SZZA009 (1999)](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.3 Board Zoning, 같은 기능끼리 모으고 고속 로직은 전원 가까이, 아날로그는 그보다 더 멀리 두라는 배치 원칙. 확인 구절: "analog components even farther still"
- 신뢰도: 강함 — 두 문서와 Ott(2001, SLYT512가 인용)가 같은 방식. 구역 경계 위치는 보드마다 다르다.
- 이 보드 적용: 아날로그 넷 = Net-(MIC401-OUT±), Net-(U404A−/B−), ES8311_MIC1P/N, ES8311_ADCVREF/DACVREF/VMID, VDD_MIC. 디지털 넷 = ESP_I2S_*, ESP_I2C_*, ESP_LED_DIN, LED*_DIN, USB_DP/DN, ESP_ENC_*.
- 검사 방법: KiCad rule area(구역)를 그리고 커스텀 DRC 규칙(`.kicad_dru`)으로 `A.NetClass == 'Analog' && !A.insideArea('ANALOG')` 같은 조건의 트랙·비아를 위반으로 낸다. 디지털 넷클래스도 반대로 건다.

## C-03 ES8311은 아날로그 부품으로 다루고, 모든 접지핀을 칩 바로 아래 GND면에 직결한다
- 내용: ES8311을 아날로그/디지털 구역 경계에 걸쳐 놓되 아날로그 핀(10 AGND, 11 AVDD, 12·13 OUTP/N, 14~16 기준 전압, 17·18 MIC) 쪽을 아날로그 구역으로, 디지털 핀(1 CCLK, 2 MCLK, 6 SCLK, 7 ASDOUT, 8 LRCK, 9 DSDIN, 19 CDATA) 쪽을 디지털 구역으로 향하게 둔다. DGND(5)·AGND(10)·노출 패드(21)는 칩 아래 같은 GND면에 비아로 바로 잇는다(서로 다른 면에 나눠 잇지 않음).
- 이유: 변환기의 DGND 핀은 칩 내부 디지털 회로의 귀환 경로일 뿐이다. 이것을 칩 밖 다른 접지에 잇거나 임피던스를 두고 이으면, 칩 안 디지털 잡음 전압이 아날로그 회로에 대해 커져 성능이 나빠진다. 전류가 작은 변환기는 두 핀을 아날로그 면에 함께 붙이는 것이 최선이다.
- 근거: [ES8311 Datasheet Rev 7.0, Everest Semiconductor](projects/interview-test/02-PCB/05-Datasheet/ES8311/Other_EverestSemiconductor_ES8311_copy.pdf) — p.4 전형 회로 주석, "In the layout, chip is treated as a analog device"
- 근거 2: [Grounding ADCs & DACs, James M. Bryant, Analog Devices (강의 자료, BME 대학 사본)](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) — p.2, "AGND and DGND should both be connected to the analog ground plane of the system". p.7: 연산이 없거나 공급 전류 30mA 미만인 변환기에 이 방식을 쓰라고 함.
- 근거 3: [TLV320ADC3120 Datasheet, TI, SBASA91A](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) — §11.1, "Treat the area directly under the device as a central ground area"
- 신뢰도: 강함 — 제조사 데이터시트와 ADI·TI 일반 지침이 일치. 핀 방향 배치는 핀 번호에서 나온 적용 판단.
- 이 보드 적용: U401(ES8311). 회로도에서 5·10·20·21번이 GNDA라 C-01 결정과 묶여 있다.
- 검사 방법: U401 접지 패드 각각에서 가장 가까운 GND 비아까지 거리(스크립트), 노출 패드 비아 수. 디지털 넷(ESP_I2S_*, ESP_I2C_*)이 U401 아날로그 쪽 반을 지나지 않는지 rule area로.

## C-04 디지털 오디오 신호(I2S·I2C·MCLK)는 디지털 구역에서 갈라 코덱 디지털 핀으로 바로 넣고, 구동단 직렬 저항으로 엣지를 늦춘다
- 내용: ESP_I2S_BCLK·WS·DOUT은 U401과 U402로 갈라지므로 분기점(T)을 디지털 구역에 둔다. 직렬 저항(R307~R309, 33Ω)은 구동단(ESP) 핀 가까이 둔다. 타이밍이 허락하면 저항값을 키우거나 RC로 엣지를 늦춘다(값은 회로 에이전트 결정).
- 이유: 빠른 엣지는 고조파와 크로스토크의 원인이다. 엣지를 늦추면 같은 배선에서도 아날로그로 넘어가는 잡음과 방사가 준다. 분기를 아날로그 구역에 두면 두 가지 모두 아날로그 구역 위를 지나게 된다.
- 근거: [Grounding ADCs & DACs, Bryant, ADI](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) — p.6 SLOW DOWN!, "Slowing them down with RC networks can reduce this noise" (타이밍 주의도 함께 적음)
- 근거 2: [TLV320ADC3120 Datasheet, TI, SBASA91A](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) — §11.1, "Avoid crossing digital and analog signals to prevent undesirable crosstalk."
- 신뢰도: 조건부 — 엣지 늦추기는 I2S 타이밍 여유가 있을 때만.
- 이 보드 적용: ESP_I2S_BCLK/WS/DOUT/DIN/MCLK, ESP_I2C_SCL/SDA, R307·R308·R309·R311.
- 검사 방법: 직렬 저항 패드와 구동 핀 패드 거리(스크립트). 분기점(트랙 T 접점) 좌표가 디지털 rule area 안인지.

## C-05 아날로그 전원은 디지털 쪽에서 들어와 필터·LDO를 거친 뒤 아날로그로 간다. D급 전원 가지는 코덱 아날로그 전원 가지와 나눈다
- 내용: 전원 레일은 디지털 구역에서 들어와 LDO(U403 VDD_MIC)나 필터를 거쳐 아날로그 구역으로 들어간다. VDD_AUDIO는 U8 출력에서 **코덱(U401 11·4번)으로 가는 가지와 D급(U402 7·8번)으로 가는 가지를 따로** 뽑고(별 모양), 각 가지 끝에 자기 디커플링을 둔다. 코덱 디지털 전원에 작은 임피던스(비드나 저저항)를 넣을지는 회로 에이전트 판단.
- 이유: D급 앰프는 330kHz로 스위칭하며 큰 펄스 전류를 레일에서 끌어간다. 이 전류가 코덱 AVDD와 같은 배선을 공유하면 배선 임피던스에 걸린 전압이 코덱 아날로그 전원에 그대로 얹힌다(공통 임피던스 결합).
- 근거: [SLYT512, TI](https://www.ti.com/lit/pdf/slyt512) — p.7, "The power should enter the board in the digital partition"
- 근거 2: [Grounding ADCs & DACs, Bryant, ADI](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) — p.4, 변환기 디지털 전원은 아날로그·디지털 어느 레일에서 받아도 되나 페라이트 비드나 작은 저항으로 분리하라. 확인 구절: "should be isolated by a small impedance in either case"
- 신뢰도: 조건부 — 원칙은 두 출처가 같지만 "가지 나누기"는 이 보드 회로(VDD_AUDIO 공유)에 맞춘 적용이다.
- 이 보드 적용: VDD_AUDIO(U8 → U401, U402, U403 입력), VDD_MIC(U403 → MIC401, U404).
- 검사 방법: VDD_AUDIO 트랙 그래프에서 U402 VDD 패드와 U401 AVDD 패드 사이 경로가 U8 출력 근처에서만 만나는지(공유 구간 길이) 스크립트로 계산.

## C-06 (차선책) 면을 꼭 나눠야 하면 다리 한 곳만 두고, 경계를 넘는 모든 배선을 다리 위로 지나게 한다
- 내용: GNDA를 별도 Pour로 남겨야 한다면 L2·L3까지 자르지 말고 L1 국부 Pour에만 쓴다. 나눌 수밖에 없으면 GNDA와 GND의 연결(R401 0R 또는 net-tie)을 코덱 바로 아래 한 곳에 두고, 경계를 넘는 모든 신호를 그 다리 위로 지나게 한다.
- 이유: 다리 위로 지나면 귀환 전류가 신호 바로 아래 다리를 타고 흘러 루프가 작다. 다리 밖에서 넘으면 귀환 전류가 다리까지 돌아가며 큰 루프를 만든다.
- 근거: [SLYT512, TI](https://www.ti.com/lit/pdf/slyt512) — p.5 Figure 3, "the planes should first be connected at one location to form a bridge"
- 근거 2: 없음(다른 발행처는 분할 자체를 권하지 않음: C-01 근거 2·3).
- 신뢰도: 조건부 — TI도 "꼭 필요할 때"만이라고 한정. 4층 GND 두 장이 있는 이 보드에서는 C-01이 우선.
- 이 보드 적용: R401(0R) 위치, GNDA.
- 검사 방법: GNDA zone 외곽을 지나는 모든 트랙의 교차점이 다리 폭 안에 있는지 스크립트로.

---

## 2. 저레벨 아날로그 (MEMS 마이크 → OPA2320 → ES8311)

## C-07 마이크 차동 출력은 차동쌍으로 나란히, 같은 길이, 같은 층(L1), 비아 없이 짧게 배선한다
- 내용: MIC401 OUT+/OUT− → U404 3·5번, U404 출력 → C407/C408 → ES8311 18·17번을 각각 두 선이 붙어 가는 쌍으로 배선한다. 두 선의 길이·폭·주변(GND 거리)을 같게 하고 층을 바꾸지 않는다.
- 이유: 차동 입력은 두 선에 똑같이 들어온 잡음(공통 모드)을 지운다. 두 선이 붙어 같은 경로로 가야 외부 자기장·전기장이 두 선에 같은 크기로 결합한다. 길이·주변이 다르면 공통 모드 잡음 일부가 차동 신호로 바뀐다.
- 근거: [TLV320ADC3120 Datasheet, TI, SBASA91A](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) — §11.1, "Route the analog differential audio signals differentially on the PCB for better noise immunity."
- 근거 2: [TPA2005D1 Datasheet, TI, SLOS369G](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) — §12.1.2 Trace Width, "The input traces do not need to be wide, but do need to run side-by-side"
- 신뢰도: 강함 — 두 TI 오디오 부품 데이터시트가 같은 방식. (Infineon AN558도 같은 내용일 가능성이 높으나 문서를 열지 못해 미확인.)
- 이 보드 적용: Net-(MIC401-OUT+)/Net-(MIC401-OUT−), Net-(U404A−)/Net-(U404B−)(C407/C408 앞), ES8311_MIC1P/ES8311_MIC1N.
- 검사 방법: `python scripts/pcb_verify.py measure <board> --nets ...`로 넷별 길이·비아 수·층. 쌍 이름이 규칙(_P/_N 등)에 안 맞으므로 넷 이름을 직접 짝지어 길이 차를 계산. 비아 수 0, 층 L1만.

## C-08 마이크 출력 노드의 부하는 C ≤ 100pF, R ≥ 25kΩ를 지킨다
- 내용: MIC401 출력 각 선의 대지 용량(Ca, Cb)과 선간 용량(Cd)은 각각 최대 100pF, 부하 저항(Rp, Rn)은 최소 25kΩ. 배선 기생 용량과 필터 캡의 합이 이를 넘지 않도록 배선을 짧게 한다.
- 이유: 마이크 출력 임피던스(보통 모드 250Ω)에 큰 용량이 걸리면 고역이 깎이고 출력단이 불안정해질 수 있다. 긴 배선은 그 자체로 용량을 늘린다.
- 근거: [IM73A135V01 Datasheet V1.20, Infineon](projects/interview-test/02-PCB/05-Datasheet/IM73A135V01XTSA1/Microphone_InfineonTechnologies_IM73A135V01XTSA1_copy.pdf) — p.8 Table 6 Output load: Cload(Ca, Cb) 최대 100pF, Cd 최대 100pF, Rload(Rp, Rn) 최소 25kΩ. p.10 Zout 250Ω(보통 모드)/500Ω(저전력). 확인 구절: "Output load"
- 근거 2: 없음.
- 신뢰도: 강함 — 부품 데이터시트 정격.
- 이 보드 적용: Net-(MIC401-OUT±). 현재 회로는 U404 비반전 입력(고임피던스)으로 바로 들어가 저항 조건은 맞음. 배선 용량만 관리.
- 검사 방법: 회로도 캡 합 + 배선 길이 × 단위 길이 용량(KiCad 계산기·필드 솔버로 이 적층에서 구한 값) ≤ 100pF인지 스크립트로.

## C-09 마이크 VDD 100nF는 마이크 VDD 핀 바로 옆에 둔다
- 내용: VDD_MIC의 100nF를 MIC401 2번 핀 옆에, 캡 GND는 마이크 GND 패드(4·5번) 쪽으로 짧게 이어 같은 비아로 L2에 내린다.
- 이유: 마이크 내부 증폭기 전원에 실린 고주파 잡음은 출력으로 새어 SNR을 깎는다. 캡이 멀면 배선 인덕턴스 때문에 고주파에서 캡이 일을 못 한다.
- 근거: [IM73A135V01 Datasheet V1.20, Infineon](projects/interview-test/02-PCB/05-Datasheet/IM73A135V01XTSA1/Microphone_InfineonTechnologies_IM73A135V01XTSA1_copy.pdf) — p.8 Table 6 Supply voltage 주석, "A 100nF bypass capacitor(CVDD) should be placed close to the microphone VDD pin"
- 근거 2: [OPA320/OPA2320 Datasheet, TI, SBOS513F](projects/interview-test/02-PCB/05-Datasheet/OPA2320AIDGKT/Other_TexasInstruments_OPA2320AIDGKT.pdf) — §10.1, 바이패스 캡을 전원 핀과 접지 사이에 최대한 가깝게, 저인덕턴스로(OPA2320 8번 핀 쪽 적용). 확인 구절: "as close to the device as possible"
- 신뢰도: 강함 — 데이터시트 지시.
- 이 보드 적용: VDD_MIC(C409 100nF, C415 100nF 등 중 마이크용), MIC401 2번. U404 8번 바이패스도 같은 방식.
- 검사 방법: 캡 패드 중심과 MIC401 2번 패드 중심 거리(스크립트). 수치 상한은 출처에 없으므로 프로젝트 값으로 정한다.

## C-10 OP앰프 입력(고임피던스 노드)은 짧게: 관련 부품을 핀 옆에 모으고 입력선은 전원선에서 멀리 둔다
- 내용: U404 입력(3·5번)과 귀환(1–2, 6–7) 배선을 최소 길이로 하고, 결합 캡 C407/C408도 U404 출력 바로 옆에 둔다. 입력선은 VDD_MIC·VDD_AUDIO·VDD_LED 등 전원선과 평행하지 않게, 최대한 떨어뜨린다.
- 이유: 고임피던스 노드는 작은 결합 용량으로도 큰 잡음 전압이 생긴다. 노드 길이(=결합 면적)를 줄이는 것이 가장 직접적인 대책이다.
- 근거: [OPA320/OPA2320 Datasheet, TI, SBOS513F](projects/interview-test/02-PCB/05-Datasheet/OPA2320AIDGKT/Other_TexasInstruments_OPA2320AIDGKT.pdf) — p.28 Figure 49 Layout Example 주석, "Run the input traces as far away from the supply lines as possible."
- 근거 2: [TPA2005D1 Datasheet, TI, SLOS369G](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) — §12.1.1, 입력 저항을 입력 핀 가까이 두어 고임피던스 노드에 잡음이 붙지 않게. 확인 구절: "noise does not couple on the high impedance nodes"
- 신뢰도: 강함 — 원칙. 길이 상한 수치는 출처에 없음.
- 이 보드 적용: U404, Net-(MIC401-OUT±), Net-(U404A−), Net-(U404B−), C407, C408.
- 검사 방법: `pcb_verify.py measure`로 넷 길이. 입력 넷과 전원 넷의 평행 구간 길이·간격을 스크립트로(두 트랙 세그먼트 사이 최소 거리와 평행 길이).

## C-11 코덱 기준 전압·VMID·결합 캡은 해당 핀 옆에, 캡 접지는 코덱 접지핀으로 짧게 잇는다
- 내용: ES8311_ADCVREF(15), DACVREF(14), VMID(16) 캡과 MIC1P/N 결합 캡(C407/C408)을 해당 핀 옆에 둔다. 기준 전압 캡의 GND 단자는 코덱 AGND(10)/노출 패드로 짧게(가능하면 비아 없이 같은 층) 잇는다.
- 이유: 기준 전압 핀의 잡음은 변환 결과에 그대로 나타난다. 캡과 핀 사이, 캡 GND와 칩 GND 사이 배선이 길면 그 인덕턴스와 다른 전류와의 공통 경로로 잡음이 들어온다.
- 근거: [ES8311 Datasheet Rev 7.0, Everest](projects/interview-test/02-PCB/05-Datasheet/ES8311/Other_EverestSemiconductor_ES8311_copy.pdf) — p.4, "decoupling and filtering capacitors should be located as close to the device package as possible"
- 근거 2: [TLV320ADC3120 Datasheet, TI, SBASA91A](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) — §11.1, "Directly short the VREF and MICBIAS external capacitors ground terminal to the AVSS pin" (같은 절에 "without using any vias")
- 신뢰도: 강함 — "가까이"는 두 제조사 일치. "비아 없이"는 TI 다른 부품 기준이라 ES8311에는 권장 수준.
- 이 보드 적용: U401 14·15·16·17·18번과 그 캡(C4xx), C407/C408.
- 검사 방법: 캡 패드–핀 패드 거리, 캡 GND 패드–U401 접지 패드 사이 경로 길이와 비아 수.

## C-12 아날로그 배선을 디지털 클록·D급 출력·LED 데이터·전원선과 평행하게 두지 않는다 (거리 수치는 출처 없음)
- 내용: 아날로그 넷(C-02 목록)과 다음 넷의 평행 배선을 금지하고 최대한 떨어뜨린다: ESP_I2S_BCLK/MCLK/WS, ESP_LED_DIN·LED*_DIN, Net-(J5-Pin_1/2)(D급 출력), USB_DP/DN, VDD_LED·VDD_AUDIO. 부득이 가까이 지나면 사용자 규칙대로 사이에 GND 실드 비아를 둔다.
- 이유: 크로스토크 잡음은 평행 길이·주파수·소스 진폭·피해 선 임피던스에 비례하고 간격에 반비례한다. 아날로그 마이크 신호는 mV 이하라 디지털 3.3V 엣지에 비해 결합 여유가 매우 작다.
- 근거: [SZZA009, TI](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.4.1, 크로스토크 크기가 평행 길이·주파수·진폭·피해 임피던스에 비례, 간격에 반비례. 확인 구절: "inversely proportional to the separation distance"
- 근거 2: [OPA2320 Datasheet, TI, SBOS513F](projects/interview-test/02-PCB/05-Datasheet/OPA2320AIDGKT/Other_TexasInstruments_OPA2320AIDGKT.pdf) — Figure 49, 입력선을 전원선에서 최대한 멀리(C-10과 같은 구절).
- 신뢰도: 조건부 — 원칙은 강하지만 아날로그–디지털 최소 간격 수치를 준 1차 자료를 찾지 못했다. 참고로 TI는 USB2 차동쌍에 대해 클록·주기 신호와 50mil, 그 밖 신호와 30mil 간격을 부품별 표로 준다(SPRAAR7J Table A-1, AM335x 기준) — 아날로그 규칙의 근거로 쓰지는 않는다.
- 이 보드 적용: 위 넷 목록.
- 검사 방법: 넷클래스 간 clearance 커스텀 DRC(`(constraint clearance (min <사용자 값>))`, 조건 `A.NetClass=='Analog' && B.NetClass=='Digital'`). 평행 길이는 스크립트로.

## C-13 아날로그 구역 아래 다른 층(L4)으로도 디지털 신호를 지나게 하지 않는다
- 내용: 구역 분리는 모든 층에 적용한다. 아날로그 구역 바로 아래 L4에 디지털·전원 배선을 두지 않는다. 피할 수 없으면 아날로그 배선과 직각으로만 지나고, 아날로그 비아(층을 바꾸는 지점) 근처에서는 금지한다.
- 이유: L4 디지털 배선의 귀환 전류는 L3 GND면에 흐르고, L3와 L2는 비아로 묶여 있어 같은 GND를 공유한다. 이 보드는 L2·L3 두 장의 GND면이 L1과 L4 사이를 가려 결합이 작지만, 비아와 Pour 틈이 있는 곳에서는 결합이 생긴다.
- 근거: [SLYT512, TI](https://www.ti.com/lit/pdf/slyt512) — p.6, 아날로그 신호는 아날로그 구역에만, 디지털은 디지털 구역에만 배선하되 모든 층에서. 확인 구절: "with both on all layers"
- 근거 2: [TLV320ADC3120 Datasheet, TI, SBASA91A](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) — §11.1, "Avoid crossing digital and analog signals to prevent undesirable crosstalk."
- 신뢰도: 조건부 — 두 GND면이 있는 이 적층에서는 다른 층 교차의 영향이 2층 보드보다 훨씬 작다(논란 표 참조). 같은 층·인접 층 교차는 강하게 금지.
- 이 보드 적용: 아날로그 구역 rule area 아래 L4.
- 검사 방법: 아날로그 rule area에 L4 디지털 넷 금지 커스텀 DRC.

---

## 3. D급 앰프 MAX98357A 출력

## C-14 MAX98357A VDD에 0.1µF와 10µF를 핀 바로 옆에 둔다(0.1µF는 핀에서 2mm 이내 목표)
- 내용: U402 VDD(7·8번)에 0.1µF를 가장 가까이, 10µF를 그 다음에 둔다. 캡 GND는 U402 GND/노출 패드와 같은 비아로 L2에 내린다. TI 동급 필터리스 D급 앰프는 0.1µF를 VDD 핀에서 2mm 이내에 두라고 한다.
- 이유: D급 출력단은 스위칭마다 큰 펄스 전류를 뽑는다. 이 전류 루프(VDD 캡–출력단–GND)가 작아야 전원 레일로 퍼지는 잡음과 루프 방사가 준다.
- 근거: [MAX98357A/B Datasheet, Maxim(ADI), 19-6779 Rev 7](projects/interview-test/02-PCB/05-Datasheet/MAX98357AETE+T/AudioAmp_AnalogDevices(Maxim)_MAX98357AETE+T_copy.pdf) — p.33 Power-Supply Input, "Bypass VDD with a 0.1µF and 10µF capacitor to GND." 긴 전원선이면 앰프 쪽에 bulk 추가.
- 근거 2: [TPA2005D1 Datasheet, TI, SLOS369G](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) — §11.1, 0.1µF 세라믹을 VDD 핀 가까이. 확인 구절: "typically 0.1 µF, within 2 mm of the VDD pin"
- 신뢰도: 강함 — 값은 MAX98357A 데이터시트, 2mm는 TI 다른 부품(조건부 수치).
- 이 보드 적용: U402, VDD_AUDIO의 U402 쪽 캡(C413 10µF, C414 100nF로 보임 — 회로 에이전트 확인).
- 검사 방법: 0.1µF 캡 패드–U402 VDD 패드 거리 ≤ 2mm(스크립트).

## C-15 스피커 출력(OUTP/OUTN → J5)은 넓고 짧게, 두 선을 붙여 나란히 배선한다
- 내용: Net-(J5-Pin_1), Net-(J5-Pin_2)를 쌍으로 붙여 L1에서 최단으로 J5까지 보낸다. 폭은 저항이 작게 넓게(참고: TI TPA2005D1은 VDD·GND·VO± 최소 0.7mm). 단 출력선 기생 용량은 정지 전류를 늘리므로 면적을 불필요하게 키우지 않는다.
- 이유: 출력선 저항은 스피커 전력을 깎는다(예: 4Ω 2W에서 출력선 합계 100mΩ면 1.904W, 10mΩ면 1.951W). 두 선을 붙이면 반대 방향 전류가 만드는 자기장이 서로 상쇄되어 루프 방사가 준다. 기생 용량은 VDD × 330kHz × C만큼 정지 전류를 늘린다(5V, 100pF → 165µA).
- 근거: [MAX98357A Datasheet, 19-6779 Rev 7](projects/interview-test/02-PCB/05-Datasheet/MAX98357AETE+T/AudioAmp_AnalogDevices(Maxim)_MAX98357AETE+T_copy.pdf) — p.33 Layout and Grounding, "Use wide, low-resistance output traces."
- 근거 2: [TPA2005D1 Datasheet, TI, SLOS369G](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) — §12.1.2, 고전류 배선(VDD, GND, VO+, VO−) 최소 폭 0.7mm. 확인 구절: "have a minimum width of 0,7 mm"
- 신뢰도: 강함(넓고 짧게) / 조건부(0.7mm는 TI 1.4W 부품 기준).
- 이 보드 적용: U402 9·10번 → J5(BM02B-GHS-TBT).
- 검사 방법: `pcb_verify.py measure --nets "Net-(J5-Pin_1),Net-(J5-Pin_2)"`로 최소 폭·길이·비아 수. `--current`로 IPC-2221 필요 폭 비교(MAX98357A 전류 제한 2.8A typ, 실제 부하 전류는 회로 에이전트 값).

## C-16 필터리스 출력의 스피커 선은 짧게 한다(TI 근거 100mm 이하). 길어지거나 방사 시험에 떨어지면 비드+캡 필터를 쓴다
- 내용: J5에서 스피커까지 전선 길이를 짧게 한다. TI는 필터리스 D급이 차폐 없이 스피커 선 100mm 이하로 FCC·CE 방사 시험을 통과했다고 적었다. 30MHz 이상 방사(FCC·CE 시험 대역)가 문제면 페라이트 비드+캡, 1MHz 미만 민감 회로가 있거나 선이 길면 LC 필터를 쓴다.
- 이유: 필터리스 출력은 330kHz 스위칭 파형이 그대로 스피커 선에 실리고 선이 안테나가 된다. MAX98357A는 확산 스펙트럼(330kHz ±20kHz)과 엣지 제어로 이를 줄이지만, 선 길이가 길수록 방사 효율이 커진다.
- 근거: [TPA2005D1 Datasheet, TI, SLOS369G](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) — §9.3.3.6 When to Use an Output Filter, "with speaker trace wires 100 mm long or less"
- 근거 2: [MAX98357A Datasheet, 19-6779 Rev 7](projects/interview-test/02-PCB/05-Datasheet/MAX98357AETE+T/AudioAmp_AnalogDevices(Maxim)_MAX98357AETE+T_copy.pdf) — p.28, 확산 스펙트럼으로 10MHz 이상에서 광대역 잡음처럼 보이게 함. 확인 구절: "Above 10MHz, the wideband spectrum looks like noise for EMI purposes". Figure 14는 스피커 선 12in(약 305mm), 출력 필터 없음 조건의 방사 그래프(합격 여부 문장은 없음).
- 신뢰도: 조건부 — 100mm는 TI 다른 부품의 시험 결과.
- 이 보드 적용: J5 → 스피커 전선(기구 배치 결정).
- 검사 방법: 기구 조립도에서 전선 길이 확인(PCB DRC 대상 아님). PCB에서는 비드·캡 미실장 자리 유무만 확인.

## C-17 출력 EMI 필터를 둔다면 비드는 출력 핀 쪽 직렬, 캡은 비드 뒤에서 GND로, 컷오프는 1.5MHz 이상, 출력 핀에 직접 큰 캡을 달지 않는다
- 내용: (자리만 두는 경우 포함) OUTP·OUTN 각각에 페라이트 비드를 직렬로, 그 뒤(스피커 쪽)에 캡을 GND로 둔다(TI 예: 1nF). 비드는 고주파 고임피던스·저주파 저임피던스, 정격 전류 ≥ 스피커 최대 전류. 출력 핀에 직접 붙는 캡은 TI 기준 최대 200pF. 캡 GND는 짧은 비아로 L2.
- 이유: 출력 임피던스가 약 0.5Ω인 D급 출력에 캡만 달면 필터 효과는 거의 없고 스위칭 때 큰 충전 전류만 흘러 효율 저하·보호 동작을 부른다. 비드–캡 공진이 스위칭 주파수 근처에 오면 과전류가 생기므로 컷오프를 충분히 높인다.
- 근거: [EMI Filter Selection in Class-D Amplifier, TI, SLOA339 (2024-07)](https://www.ti.com/lit/pdf/sloa339) — §2.1, "use a filter with cutoff frequency (ω0) greater than 1.5MHz". §1.1에 출력 직결 캡 최대 200pF, §2.3에 비드 정격 전류.
- 근거 2: [TPA2005D1 Datasheet, TI, SLOS369G](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) — §9.3.3.6·Figure 35(비드 직렬 + 1nF), "choose one with high impedance at high frequencies, but low impedance at low frequencies"
- 신뢰도: 조건부 — 두 출처 모두 TI, 다른 부품(TAS27xx, TPA2005D1). 비드 위치(앰프 쪽 vs 커넥터 쪽)를 정한 1차 문장은 찾지 못함 — 앰프 쪽은 스위칭 전류 루프를 짧게 한다는 물리 판단.
- 이 보드 적용: U402 9·10번과 J5 사이(현재 회로도에 필터 없음 — 자리 추가는 회로 에이전트·사용자 결정).
- 검사 방법: 회로도 확인. PCB에서는 캡 GND 패드–GND 비아 거리.

## C-18 스피커 출력선과 J5는 안테나·U.FL 케이블, 마이크·아날로그 구역에서 떨어뜨리고, 출력선 아래 GND면을 끊지 않는다
- 내용: J5와 출력선을 아날로그 구역 반대편(디지털·전원 쪽) 보드 가장자리 가까이 두되 안테나 케이블 경로와 겹치지 않게 한다. 출력선 바로 아래 L2는 연속이어야 한다.
- 이유: 스피커 선은 330kHz 스위칭과 그 고조파를 방사한다. 마이크 입력은 고임피던스라 전기장 결합에 약하고, 수신 RF 경로는 광대역 잡음에 감도가 떨어질 수 있다. 출력선 아래 면이 끊기면 귀환 경로가 돌아가 루프 방사가 커진다.
- 근거: [SLOA339, TI](https://www.ti.com/lit/pdf/sloa339) — 초록, 스위칭 주파수가 스피커까지 가는 긴 배선에서 방사 문제를 일으킴. 확인 구절: "concerns with EMI radiation due to long traces running to speaker loads"
- 근거 2: [ESP32-S3 Hardware Design Guidelines — PCB Layout Design, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — RF 절, "The RF antenna should be placed away from high-frequency components."
- 신뢰도: 조건부 — 방향은 분명하나 거리 수치 출처 없음.
- 이 보드 적용: Net-(J5-Pin_1/2), J5, MIC401, U.FL 케이블 경로.
- 검사 방법: J5 패드–MIC401 패드, J5–아날로그 rule area 최소 거리(스크립트). 값은 사용자 결정.

## C-19 MAX98357A 주변 신호선 둘레를 Top/Bottom GND 채움으로 감싼다 (논란 있음)
- 내용: 데이터시트는 RF 내성을 위해 위·아래 층 모든 신호선 둘레에 GND 채움을 권한다. 이 보드는 사용자 규칙상 내층이 GND 면이므로, 외층 채움은 반드시 GND 비아로 L2에 촘촘히 묶고, 고립된 채움 조각은 만들지 않는다(C-38).
- 이유: 신호선 옆 GND 채움은 외부 RF가 신호선에 결합하는 것을 줄이고 귀환 경로를 가깝게 한다. 하지만 비아로 묶지 않은 채움 조각은 공진·안테나가 될 수 있다.
- 근거: [MAX98357A Datasheet, 19-6779 Rev 7](projects/interview-test/02-PCB/05-Datasheet/MAX98357AETE+T/AudioAmp_AnalogDevices(Maxim)_MAX98357AETE+T_copy.pdf) — p.33, "add ground fills around all signal traces on top or bottom PCB planes."
- 근거 2 (반대): [LearnEMC](https://learnemc.com/pcb-layout) — 단단한 GND면이 있는 보드는 다른 층에 GND 배선·채움을 두지 않는 편이 보통이라고 함. 확인 구절: "should usually not have ground traces or ground fill on other layers"
- 신뢰도: 조건부 — 출처끼리 다름(논란 표).
- 이 보드 적용: U402 주변 L1.
- 검사 방법: 외층 GND zone 조각마다 비아 수 ≥ 1, 조각 면적 대비 비아 간격(C-25).

---

## 4. RF — ESP32-S3-MINI-1U (모듈에 U.FL)

## C-20 MINI-1U 아래·둘레는 PCB 안테나 금지 구역이 필요 없다. 모듈 아래 L1은 GND Pour, L2·L3는 연속 GND로 둔다
- 내용: MINI-1U는 PCB 안테나가 없으므로 MINI-1처럼 안테나 금지 구역(구리·배선 금지)을 두지 않는다. 모듈 아래 L1에는 신호 배선을 두지 않고(모듈 바닥 패드와 단락 위험) GND Pour + 비아로 채운다. L4 배선은 L2·L3가 연속이면 허용.
- 이유: 금지 구역은 PCB 안테나의 근접장을 지키기 위한 것이다. 외부 안테나형은 RF가 U.FL→케이블로 나가므로 모듈 아래 GND는 오히려 모듈 접지를 좋게 한다.
- 근거: [ESP32-S3-MINI-1 & MINI-1U Datasheet v1.7, Espressif](projects/interview-test/02-PCB/05-Datasheet/ESP32-S3-MINI-1U-N4R2/Module_EspressifSystems_ESP32-S3-MINI-1U-N4R2.pdf) — §11 PCB Land Pattern: Figure 11-1(MINI-1)에는 "Antenna Area" 표시가 있고 Figure 11-2(MINI-1U)에는 없음(텍스트 추출 기준). 확인 구절: "Antenna Area"
- 근거 2: [ESP32-S3 HW Design Guidelines — PCB Layout, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — 모듈 배치 절은 PCB 안테나 모듈만 다루고 -U 변형은 다루지 않음(페이지 확인). 칩 설계 4층 권장: L2는 신호 없는 완전한 GND면. 확인 구절: "No signal traces here to ensure a complete GND plane."
- 신뢰도: 조건부 — 간접 근거(그림 차이, 지침의 적용 범위).
- 이 보드 적용: U301.
- 검사 방법: U301 외곽 안 L1에 GND 외 트랙 없음(커스텀 DRC: `A.insideCourtyard('U301') && A.Type=='track' && A.NetName!='GND'`), L2·L3 zone이 U301 아래에서 끊김 없음.

## C-21 모듈 GND 패드와 노출 패드(EPAD)에는 바로 옆에 GND 비아를 둔다. EPAD를 납땜하면 비아 격자 + 페이스트 양 조절
- 내용: 모듈 GND 핀 패드 가까이 L2/L3로 가는 비아를 두고, EPAD 랜드에는 데이터시트 그림처럼 열·접지용 비아를 배열한다. EPAD 납땜은 필수가 아니지만 하면 페이스트가 많아 모듈이 뜨지 않게 한다.
- 이유: 모듈 GND의 인덕턴스가 작을수록 RF·디지털 귀환 전류가 국부적으로 닫히고 모듈과 보드 GND 사이 RF 전위차가 준다.
- 근거: [ESP32-S3-MINI-1U Datasheet v1.7](projects/interview-test/02-PCB/05-Datasheet/ESP32-S3-MINI-1U-N4R2/Module_EspressifSystems_ESP32-S3-MINI-1U-N4R2.pdf) — §9 Peripheral Schematics 주석: EPAD 납땜은 필수 아님(열 성능 향상), 페이스트 과다 주의. Figure 11-2 "Via for thermal pad". 확인 구절: "Soldering the EPAD to the ground of the base board is not a must"
- 근거 2: [ESP32-S3 HW Design Guidelines — PCB Layout, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — 칩 바닥 GND 패드는 비아 9개 이상(칩 직접 설계 기준, 모듈 아님 — 참고값). 확인 구절: "through at least nine ground vias"
- 신뢰도: 조건부 — 모듈용 비아 수치는 없음. 9개는 칩 기준.
- 이 보드 적용: U301 GND 핀·EPAD.
- 검사 방법: U301 GND 패드별 반경 r 안 GND 비아 수, EPAD 영역 비아 수(스크립트).

## C-22 외부 안테나·U.FL 케이블은 USB 커넥터, UART, 스피커 선, LED 줄에서 최대한 멀리 둔다
- 내용: 안테나 위치와 U.FL 케이블 경로를 J1(USB-C), ESP_TXD0/RXD0, J5·스피커 선, D501~D507·VDD_LED에서 멀리 둔다. 케이블이 보드 위 잡음원 바로 위로 지나지 않게 기구와 맞춘다.
- 이유: 안테나는 근처 고주파 잡음을 그대로 받아 수신 감도가 떨어진다(desense). Espressif의 고장 사례에서 TX는 정상인데 RX 감도가 낮을 때 해결책이 안테나를 고주파 부품·배선에서 떼는 것이다.
- 근거: [ESP32-S3 HW Design Guidelines — PCB Layout, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — Interference Sources 절, USB 포트·USB-UART 칩·UART 선에 대해 "must be as far away from the antenna as possible."
- 근거 2: [SZZA009, TI](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.3, 케이블이 조립 후 잡음원 위로 접혀 지나가지 않게 하라. 확인 구절: "Do not design in cable assemblies that fold over the oscillator"
- 신뢰도: 조건부 — 거리 수치 없음(15mm 이격은 PCB 안테나 모듈의 하우징 여유라 여기 적용 안 함).
- 이 보드 적용: U301 U.FL, 외부 안테나, J1, J5, D501~D507.
- 검사 방법: 기구 조립 모델에서 안테나·케이블과 각 잡음원 사이 최소 거리(기구 에이전트 measure).

## C-23 사용자가 안테나에 닿을 수 있으면 안테나 ESD를 고려한다
- 내용: 외부 안테나가 케이스 밖이거나 손에 닿으면 안테나 경로 ESD 대책이 필요하다. 이 보드는 U.FL이 모듈 위에 있어 보드에 소자를 넣을 자리가 없으므로, 안테나를 케이스 안에 두는 것을 기본으로 한다.
- 이유: 안테나로 들어온 ESD는 RF 프런트엔드를 직접 친다. 모듈의 ESD 내성은 HBM ±2000V로 IEC 61000-4-2 시험 수준(접촉 8kV)보다 낮다.
- 근거: [ESP32-S3 Schematic Checklist, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — RF 절, 정전기 간섭 완화를 위한 안테나 ESD 소자 권장. 확인 구절: "ESD protection devices for the antenna"
- 근거 2: [ESP32-S3-MINI-1U Datasheet v1.7](projects/interview-test/02-PCB/05-Datasheet/ESP32-S3-MINI-1U-N4R2/Module_EspressifSystems_ESP32-S3-MINI-1U-N4R2.pdf) — §12 Product Handling, HBM ±2000V, CDM ±500V. 확인 구절: "Human body model (HBM): ±2000 V"
- 신뢰도: 약함 — 이 구성(모듈 U.FL)에서 보드 쪽 할 수 있는 일이 없다. 기구 결정 사항.
- 이 보드 적용: 외부 안테나 위치(기구).
- 검사 방법: 해당 없음(기구 검토).

## C-24 GND 스티칭 비아 간격은 λ/20 이하를 목표로 한다(2.4GHz, FR-4 안에서 약 3mm) — 1차 칩 제조사 수치 없음
- 내용: 외층 GND Pour를 L2·L3에 묶는 비아, 보드 가장자리 비아 울타리, 차폐용 GND 비아(사용자 규칙)를 λ/20 이하 간격으로 둔다. 계산(이 문서 작성자): 2.4GHz 자유공간 λ ≈ 125mm → λ/20 ≈ 6.2mm. FR-4(εr ≈ 4.3, 내층 기준) 안 λ ≈ 60mm → λ/20 ≈ 3.0mm. 2차 고조파 4.8GHz까지 보려면 약 1.5mm.
- 이유: 비아 사이 틈이 파장에 비해 크면 그 틈이 슬롯 안테나처럼 동작하거나 두 면 사이 공진을 막지 못한다. 촘촘할수록 외층 채움이 내층 GND와 같은 전위가 된다.
- 근거: [Via Stitching and Via Shielding, Altium 문서 (Armstrong, "PCB design techniques for lowest-cost EMC compliance: part 1", IEE ECEJ 1999 인용)](https://altium.com/documentation/altium-nexus/via-stitching-via-shielding-pcb) — "no further apart than λ/10 and preferably as often as λ/20"
- 근거 2: [ESP32-S3 HW Design Guidelines — PCB Layout, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — RF 배선 둘레에 촘촘한 GND 비아(수치 없음). 확인 구절: "dense ground vias around for interference shielding"
- 신뢰도: 약함 — 수치는 2차 인용(Armstrong 원문 미확인), 칩 제조사 1차 수치 없음. λ 계산은 작성자 계산이며 유효 유전율은 적층·층 위치에 따라 다름.
- 이 보드 적용: 외층 GND Pour 전체, U301 둘레, 보드 외곽, 사용자 규칙의 "gnd shield via".
- 검사 방법: 스크립트로 각 외층 GND zone 안 비아 위치를 모아 최근접 이웃 간격 최대값과 "비아에서 가장 먼 zone 점" 거리 계산, 사용자 상한(예: 3mm)과 비교.

---

## 5. ESD·커넥터

## C-25 사람이 닿는 모든 외부 단자에 시스템 수준 ESD 보호를 둔다
- 내용: USB-C(J1) D+/D−/CC/VBUS, FPC(J2, 포고 쪽) 신호·전원, 엔코더·버튼(SW501·SW502)까지 사용자가 닿는 경로마다 TVS 또는 직렬 저항+캡 보호가 있어야 한다. IEC 61000-4-2는 접촉 8kV·기중 15kV 시험을 요구한다(레벨 4 기준).
- 이유: IC·모듈의 ESD 정격(HBM ±2kV)은 공장 취급용이고 시스템 시험(8kV 접촉, 상승 0.8ns, 최대 약 30A)을 견디지 못한다.
- 근거: [AM335x and AM43xx USB Layout Guidelines, TI, SPRABT8A (2014)](https://www.ti.com/lit/pdf/sprabt8) — §3, 61000-4-2는 접촉 8kV, 기중 15kV 통과를 요구. 확인 구절: "requires that the products/systems pass contact discharge at 8 kV"
- 근거 2: [ESP32-S3-MINI-1U Datasheet v1.7](projects/interview-test/02-PCB/05-Datasheet/ESP32-S3-MINI-1U-N4R2/Module_EspressifSystems_ESP32-S3-MINI-1U-N4R2.pdf) — §12, HBM ±2000V. TPD4E05U06은 IEC 접촉 ±12kV·기중 ±15kV(SLVSBO7O §6.3.1).
- 신뢰도: 강함.
- 이 보드 적용: D1(USB_DP/DN/CC1/CC2), D4(VBUS), D3(VBUS_POGO), D2(J2 4번). SW501·SW502 경로에는 TVS 없음 — C-35 참조.
- 검사 방법: 넷리스트 스크립트: 커넥터·스위치 핀에 붙은 넷마다 TVS 또는 직렬 R이 있는지.

## C-26 TVS는 커넥터 바로 옆에 두고, 신호는 커넥터 → TVS 핀 → 보호 IC 순서로 지나게 한다. 가지(스텁)와 그 사이 비아는 금지
- 내용: 보호선은 커넥터 패드에서 TVS 보호 핀으로 바로 들어가고, TVS를 지난 뒤에 보호 IC 쪽으로 간다(TPD4E05U06은 흐름 관통형 배치). TVS로 가는 T자 가지 금지. 커넥터–TVS 사이 비아 금지(층을 바꿔야 하면 TVS 핀을 먼저 지난 뒤에, Case 1). 보호 IC는 TVS보다 커넥터에서 훨씬 멀게.
- 이유: ESD 전류는 임피던스가 낮은 쪽으로 간다. TVS까지의 인덕턴스(L1)보다 보호 IC까지의 인덕턴스(L4)가 훨씬 커야 전류가 TVS로 간다. TVS 가지(L2)는 di/dt × L만큼 전압을 더해 보호 IC에 전달한다(8kV에서 0.25nH당 약 10V).
- 근거: [ESD Protection Layout Guide, TI, SLVA680A (2022-04, Guy Yater)](https://www.ti.com/lit/an/slva680/slva680.pdf) — §2.1 Summary, "Place the TVS as near to the connector as design rules allow"
- 근거 2: [TPD1E05U06/TPD4E05U06/TPD6E05U06 Datasheet, TI, SLVSBO7O](projects/interview-test/02-PCB/05-Datasheet/TPD4E05U06DQAR/TVS_TexasInstruments_TPD4E05U06DQAR.pdf) — §7.4.1, "The optimum placement is as close to the connector as possible."
- 신뢰도: 강함 — 거리 수치는 출처가 "설계 규칙이 허락하는 한 가깝게"로만 줌.
- 이 보드 적용: D1↔J1(USB_DP/DN/CC1/CC2), D4↔J1(VBUS), D3↔J2(VBUS_POGO), D2↔J2 4번.
- 검사 방법: 스크립트로 커넥터 패드에서 출발한 트랙 그래프가 다른 패드·비아를 거치지 않고 TVS 패드에 먼저 닿는지(토폴로지), TVS–커넥터 패드 거리, 보호 IC까지 거리/TVS까지 거리 비.

## C-27 TVS GND 핀은 같은 층 GND Pour에 붙이고 바로 옆에 여러 개의 GND 비아로 L2·L3에 묶는다
- 내용: TVS GND 패드를 L1 GND Pour에 직접 잇고(가는 배선 금지), 패드 바로 옆에 비아 하나 이상, 주변에 여러 개(TI 그림 예: 스티칭 비아 4개)로 L2·L3에 묶는다. 비아 주변 GND면을 끊지 않는다. 비아 패드·드릴은 가능한 크게.
- 이유: TVS 접지 경로 인덕턴스(L3)가 클램프 전압을 가장 크게 좌우한다. 8kV 접촉 방전의 di/dt ≈ 4×10¹⁰A/s라 0.25nH만 있어도 10V가 더해진다. 배선 1cm는 약 6~10nH.
- 근거: [SLVA680A, TI](https://www.ti.com/lit/an/slva680/slva680.pdf) — §2.4, TVS GND 핀을 같은 층 GND면에 잇고 인접 층 GND면과 비아로 묶되 "one VIA immediately adjacent to the ground pin of the TVS"
- 근거 2: [ANP024 The USB Interface from EMC Point of View, Würth Elektronik (2024-07-10)](https://www.we-online.com/components/media/o109031v410%20ANP024d_The%20USB%20Interface%20from%20EMC%20Point%20of%20View.pdf) — p.11 Layout, "1 cm of track corresponds to 6 - 10 nH."
- 신뢰도: 강함.
- 이 보드 적용: D1·D2·D3·D4의 GND 패드.
- 검사 방법: TVS GND 패드마다 반경 1mm(사용자 값) 안 GND 비아 수 ≥ 2, 패드–Pour 연결이 thermal relief가 아닌 solid인지(zone 연결 방식 확인).

## C-28 커넥터–TVS 구간 옆으로 보호되지 않은 배선을 지나게 하지 않고, 이 구간은 직선·곡선(최대 45°)으로 짧게
- 내용: 커넥터에서 TVS까지 보호선 둘레를 다른 넷 금지 구역으로 둔다(비아가 있으면 그 비아가 지나는 모든 층 포함). 이 구간은 직선이 가장 좋고, 꺾어야 하면 큰 반경 곡선, 아니면 45° 이하.
- 이유: 방전 순간 커넥터–TVS 구간이 큰 di/dt로 강한 전자기장을 내고, 옆 배선에 전압을 유도한다. 직각 모서리는 전기장이 몰려(8kV에서 모서리 7kV 이상) 결합과 방사가 커진다.
- 근거: [SLVA680A, TI](https://www.ti.com/lit/an/slva680/slva680.pdf) — §2.2 Summary, "Do not route unprotected circuits in the area between the ESD Source and the TVS."
- 근거 2: [TPD4E05U06 Datasheet, SLVSBO7O](projects/interview-test/02-PCB/05-Datasheet/TPD4E05U06DQAR/TVS_TexasInstruments_TPD4E05U06DQAR.pdf) — §7.4.1, 보호 구간과 보호 안 된 배선을 떼고, 날카로운 모서리 대신 큰 반경 곡선. 확인 구절: "keeping any unprotected traces away from the protected traces"
- 신뢰도: 강함.
- 이 보드 적용: J1–D1/D4, J2–D2/D3 구간.
- 검사 방법: 커넥터–TVS 사이 rule area(다른 넷 금지)를 만들고 DRC. 트랙 세그먼트 꺾임각 > 45° 검출 스크립트.

## C-29 고립된 구리 조각(GND에 안 붙은 Pour 섬)을 만들지 않는다
- 내용: Pour는 "섬 제거"로 채우고, 남는 조각은 비아로 GND에 묶거나 지운다. 가장자리·커넥터 근처를 특히 본다.
- 이유: 떠 있는 구리는 방전 때 전하가 쌓였다가 아크를 일으키고, 잡음을 유도하는 안테나가 된다.
- 근거: [MSP430 System-Level ESD Considerations, TI, SLAA530B (2021-07)](https://www.ti.com/lit/slaa530) — §2.2, "do not create isolated copper pour islands; they can induce noise and arc"
- 근거 2: [LearnEMC](https://learnemc.com/pcb-layout) — 고립·저접지 금속이 안테나 부품이 될 수 있다는 같은 맥락(1mV 원칙, C-49).
- 신뢰도: 강함.
- 이 보드 적용: 모든 외층 Pour.
- 검사 방법: KiCad zone 설정 "Remove islands: Always", DRC "isolated copper fill" 검사.

## C-30 USB-C 셸은 보드 GND에 직결(현재 회로)을 기본으로, 셸 핀마다 GND 비아를 여러 개 두고 커넥터 아래 GND면을 연속시킨다. 비드 자리는 선택
- 내용: J1 SH 핀 패드를 L1 GND Pour에 붙이고 각 패드 둘레에 GND 비아를 여러 개 두어 L2·L3에 묶는다. 커넥터 신호 핀 아래로 L2 GND가 이어지게 한다. 필요하면 셸–GND 사이에 페라이트 비드(TI 예: 100MHz에서 10~50Ω, 약 1GHz까지 저항성) 자리를 둔다. RC(1MΩ ∥ 캡) 방식은 1차 근거를 확인하지 못했다.
- 이유: 케이블 차폐는 플러그 안에서 GND와 묶여 있어(USB-C 규격), 보드 쪽에서 DC로 떼어도 케이블 GND 선으로 이어진다. 금속 섀시가 없는 손바닥 기기는 "보드 GND" 하나가 기준이므로, 보드를 떠나는 금속(케이블 차폐)을 RF적으로 그 GND에 묶어야 셸–보드 사이 RF 전압이 안 생긴다(그 전압이 케이블을 안테나로 구동).
- 근거: [SPRABT8A, TI](https://www.ti.com/lit/pdf/sprabt8) — §2.4 Cable Connector Socket, "Short the cable connector sockets directly to a small chassis ground plane" (같은 절에 셸 비드 10~50Ω@100MHz, VBUS 비드 47~1000Ω@100MHz). §3: "Tie the outer shield of the connector to GND."
- 근거 2: [USB Type-C Cable and Connector Specification R2.0 (2019-08), USB-IF](projects/interview-test/02-PCB/05-Datasheet/USB-TypeC-Spec/Standard_USB-IF_USB-TypeC-Spec-R2.0.pdf) — p.75 §3.4.1 항목 6, "Shield and GND shall be connected within the USB Type-C plug on both ends" / p.133 §3.10.1, 저임피던스 접지 경로 강조.
- 근거 3: [Guidelines for full-speed USB on NXP's LPC microcontrollers, NXP, AN11392 Rev 1.1 (2014)](https://www.nxp.com/docs/en/application-note/AN11392.pdf) — §2.6, "A ferrite bead may be used between the USB connector shield and PCB ground"
- 근거 4: [Two Common PCB Layout Errors..., Todd Hubing, LearnEMC 2019 (IEEE SCV EMCS 발표)](https://r6.ieee.org/scv-emcs/wp-content/uploads/sites/111/022019ToddHubing.pdf) — p.15, 금속 구조물과 먼 보드는 보드 GND를 정하고 보드를 떠나는 것을 RF적으로 거기에 묶으라. 확인 구절: "Bond (at RF) everything that leaves the board"
- 신뢰도: 조건부 — 직결과 비드는 TI·NXP 모두 허용(비드는 선택). 섀시가 있는 기기에서는 다른 답이 나올 수 있음(논란 표).
- 이 보드 적용: J1 SH = GND(넷리스트 확인). 셸 비드는 회로도에 없음.
- 검사 방법: J1 SH 패드별 반경 안 GND 비아 수, J1 아래 L2 zone 연속성(커넥터 외곽 안 L2 zone 면적 비율).

## C-31 USB D+/D−는 90Ω 차동, 길이 맞춤, 테스트 포인트·스텁 0, 비아 최소, ESD 소자는 커넥터 쪽, 공통 모드 초크는 그 다음
- 내용: USB_DP/DN을 차동 임피던스 90Ω ±10%(Espressif)로, 평행·같은 길이로, 연속 기준면(L2) 위 L1에서 배선한다. 테스트 포인트·스텁 0개, 비아는 최소(TI AM335x 표: 선마다 총 4개 이하, 스큐 50mil 이하), 클록·주기 신호와 50mil, 기타 신호와 30mil 간격(TI AM335x 표). 직렬 저항(R312/R313)은 칩 쪽, ESD(D1)는 커넥터 쪽. D+/D−에 캡을 넣으면 50pF 이하·MCU 가까이, D+/D−에 비드는 비권장(NXP).
- 이유: USB 신호 진폭이 작아(HS 400mV) 차동 잡음에 약하고, 비대칭(길이·주변 차이)은 차동 신호를 공통 모드로 바꿔 케이블 방사를 만든다. 스텁·TP는 반사와 안테나가 된다.
- 근거: [ESP32-S3 HW Design Guidelines — PCB Layout, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — USB 절, "Maintain a differential pair impedance of 90 Ω with a tolerance of ±10%."
- 근거 2: [High-Speed Interface Layout Guidelines, TI, SPRAAR7J (2023-02)](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) — §3.2, "Do not place probe or test points on any high-speed differential signal." Table A-1(AM335x): 스텁 0, 비아 ≤ 4, TP 0, 간격 50/30mil. / SPRABT8A §2.5: CMC가 필요하면 커넥터 가까이, ESD가 더 가까이.
- 근거 3: [NXP AN11392 Rev 1.1](https://www.nxp.com/docs/en/application-note/AN11392.pdf) — §2.6, D+/D− 캡 최대 50pF·MCU 가까이, ESD 다이오드 최대 50pF, 신호선 비드 비권장.
- 신뢰도: 강함(90Ω, TP·스텁 금지, ESD 위치) / 조건부(비아·간격 수치는 TI AM335x 표, 이 보드는 FS일 수 있음 — 회로 에이전트 확인).
- 이 보드 적용: USB_DP, USB_DN, R312·R313(0Ω), D1.
- 검사 방법: KiCad 차동쌍 넷클래스(폭·간격은 적층 계산기 값), `pcb_verify.py measure`로 길이 차·비아 수, USB 넷에 TP 풋프린트가 붙지 않았는지 넷리스트 확인, 다른 넷과의 clearance 커스텀 DRC.

## C-32 VBUS·VBUS_POGO 입력 필터의 캡 GND는 커넥터 GND(셸)와 같은 자리로 짧게, 필터 입출력 배선은 서로 떨어뜨린다
- 내용: 입력 TVS(D4·D3)와 입력 캡의 GND는 커넥터 GND·셸 패드 가까이 같은 GND 비아군으로 내린다. 비드(B1·B2 등) 앞뒤 배선이 나란히 가거나 서로 가까이 지나지 않게 한다(필터 우회 방지). 캡은 신호 경로 위에(가지 없이) 놓는다. ESP 전원 입력에는 ESD 다이오드와 10µF 이상.
- 이유: 필터 캡의 GND가 길면(1cm ≈ 6~10nH) 고주파에서 캡이 일을 못 한다. 필터 입력과 출력이 가까우면 유도·용량 결합으로 고주파가 필터를 건너뛴다(Hubing이 꼽은 흔한 실패 "filter bypassing").
- 근거: [ANP024, Würth Elektronik](https://www.we-online.com/components/media/o109031v410%20ANP024d_The%20USB%20Interface%20from%20EMC%20Point%20of%20View.pdf) — p.11, 필터 GND는 케이블 차폐와 같은 HF 전위가 되도록 하우징으로 바로. 확인 구절: "The ground connection should pass directly to the housing"
- 근거 2: [Hubing 2019, LearnEMC](https://r6.ieee.org/scv-emcs/wp-content/uploads/sites/111/022019ToddHubing.pdf) — p.3·9, 흔한 실패 목록. 확인 구절: "Inadvertently bypassing filters." / [ESP32-S3 Schematic Checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — 전원 입구 ESD 다이오드와 10µF 이상.
- 신뢰도: 강함.
- 이 보드 적용: VBUS(J1, D4, C1~C3), VBUS_POGO(J2, D3, C31·C32), B1(VDD_SYS→U5), B2(VDD_SYS→U8).
- 검사 방법: 캡 GND 패드–커넥터 GND 패드 거리, 비드 양쪽 넷 트랙 사이 최소 거리·평행 길이(스크립트).

## C-33 포고핀 경로(J2 FPC): 보호 소자는 사용자가 닿는 접점에 가장 가까운 곳에. 주 보드에서는 J2 바로 옆
- 내용: 정전기가 들어오는 곳은 포고핀이다. 포고 보드에 TVS를 둘 수 있으면 거기에 두는 것이 가장 좋고, 주 보드에서는 D2·D3를 J2 바로 옆에 두고 C-26~C-28을 그대로 적용한다. FPC로 들어온 GND는 J2 GND 핀(1~3번) 바로 옆에서 비아로 L2·L3에 묶는다.
- 이유: TVS와 방전점 사이 경로(FPC 포함)가 길수록 그 구간 전체가 방사원이 되고 인덕턴스가 커진다.
- 근거: [SLVA680A, TI](https://www.ti.com/lit/an/slva680/slva680.pdf) — §2.1, TVS를 방전원(보통 커넥터) 가까이, 보호 IC는 멀리(L4 ≫ L1). 확인 구절: "Place the Protected IC much further from the TVS"
- 근거 2: [SLAA530B, TI](https://www.ti.com/lit/slaa530) — §2.3.1, 보호 수동 소자는 ESD 스트레스 지점에 최대한 가깝게. 확인 구절: "as close as possible to the potential ESD stress points"
- 신뢰도: 조건부 — 포고 보드 설계는 이 보드 범위 밖.
- 이 보드 적용: J2(FH19C-6S), D2(J2 4번), D3(VBUS_POGO), J2 1~3번 GND.
- 검사 방법: C-26과 같은 토폴로지·거리 검사.

## C-34 커넥터는 한쪽 가장자리(또는 한 모서리)에 모으고, 민감 회로는 보드 가운데, 민감·잡음 배선은 가장자리에서 뗀다
- 내용: 외부와 이어지는 것(J1 USB-C, J2 FPC, J5 스피커, 배터리 J4, 안테나 케이블)을 가능하면 한 구역에 모은다. 마이크 아날로그 경로, EN/IO0, 클록은 보드 가운데 쪽에 두고, 잡음 배선(I2S 클록, LED 데이터, D급 출력)은 외곽선을 따라 돌리지 않는다. 가장자리 거리 수치는 출처에 없음(사용자 규칙 GND Pour 외곽 0.3mm와는 다른 문제).
- 이유: 서로 다른 커넥터에 연결된 케이블 둘은 다이폴 안테나의 두 팔이다. 그 사이에 1mV만 걸려도 방사 시험에 떨어질 수 있다. 가장자리 배선은 기준면이 한쪽뿐이라 장이 보드 밖으로 퍼지고, 외부 ESD 방전이 먼저 닿는 곳이다.
- 근거: [LearnEMC](https://learnemc.com/pcb-layout) — "put all the connectors on one edge or in one corner if possible" / "As little as 1 mV driving one antenna part relative to another"
- 근거 2: [SLAA530B, TI](https://www.ti.com/lit/slaa530) — §2.2, "Keep sensitive signal traces away from PCB edges." 같은 절: 커넥터·외부 선은 한쪽 가장자리에, ESD에 약한 회로는 가운데. / [SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.4.1 "Never run noisy traces on the outside edge of the board." / [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) §5.1.7 가장자리 배선과 면 틈은 안테나.
- 신뢰도: 강함(원칙, 4개 발행처 일치) / 수치는 없음. 원형 Ø55mm 보드라 모든 커넥터를 한 곳에 모으기 어려울 수 있음 — 기구와 협의.
- 이 보드 적용: J1, J2, J4, J5, U.FL 위치. 민감 넷: Net-(MIC401-OUT±), ESP_EN, ESP_BOOT.
- 검사 방법: 커넥터 중심들의 각도 분포(원형 보드 중심 기준) 계산, 민감 넷 트랙의 보드 외곽선까지 최소 거리(스크립트), 사용자 하한 설정.

## C-35 엔코더·버튼처럼 손이 닿는 부품: 금속 프레임은 GND에 여러 비아로, 신호는 직렬 저항 + 캡으로 거르고, 직접 방전을 받으면 TVS 추가
- 내용: SW501(EC21A) 프레임·고정 핀과 공통(C) 핀을 GND Pour에 붙이고 둘레에 GND 비아를 둔다. A/B·SW 신호는 직렬 저항(R503·R504 10kΩ 등)으로 들어가고, 캡(C501 등)은 MCU 핀 쪽에서 GND로(현재 회로). 사용자 손가락이 금속에 직접 닿아 방전이 신호선으로 들어갈 수 있으면 TVS를 스위치 쪽에 추가한다(회로 결정).
- 이유: 직렬 저항은 2차(간접) ESD 전류를 크게 줄인다. 단, 직접 8kV 방전을 작은 SMD 저항이 받으면 단자 사이 아크로 무력화되므로 직접 방전 경로에는 TVS가 필요하다. 금속 프레임이 GND에 낮은 임피던스로 묶이면 방전 전류가 신호선 대신 프레임–GND로 간다.
- 근거: [SLAA530B, TI](https://www.ti.com/lit/slaa530) — §2.3.1, 직렬 저항이 간접 ESD에 효과적, 직접 방전에는 TVS를 함께. 확인 구절: "Use series resistors to attenuate indirect or secondary ESD stress"
- 근거 2: [ESP32-S3 Schematic Checklist, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — Touch 절, 칩 쪽 직렬 저항 470Ω~2kΩ(510Ω 권장)으로 ESD 보호 강화(터치 전극 기준, 엔코더에는 유추). 확인 구절: "strengthen the ESD protection"
- 신뢰도: 조건부 — RC 캡 위치(스위치 쪽 vs MCU 쪽)는 출처끼리 관점이 다름(논란 표).
- 이 보드 적용: SW501(A/B/C, 고정 핀), SW502, R501~R506, C501 등.
- 검사 방법: SW501 GND 핀·고정 핀 반경 안 GND 비아 수, 직렬 저항이 회로상 스위치–MCU 사이에 있는지(넷리스트).

## C-36 ESD 전류가 흐를 GND 비아는 크게, 여러 개로, 면을 끊지 않게
- 내용: TVS·셸·엔코더 프레임 근처 GND 비아는 제작 규칙 안에서 패드·드릴을 크게 하고, 여러 층(L2·L3) 모두에 잇고, 비아 주변 GND면 클리어런스로 면이 끊기지 않게 한다. 전원면과의 간격은 작게(이 보드는 내층 전원면 없음).
- 이유: ESD 펄스는 고주파 성분이 많아 표면적(표피 효과)이 클수록 비아 임피던스가 낮다. 비아 근처 면이 끊기면 전류가 돌아가며 인덕턴스가 커진다.
- 근거: [SLVA680A, TI](https://www.ti.com/lit/an/slva680/slva680.pdf) — §2.4, 비아 패드·드릴을 크게, 여러 층 GND에 연결. 확인 구절: "The ground plane should not be broken in the vicinity of the GND VIA."
- 근거 2: [SLAA530B, TI](https://www.ti.com/lit/slaa530) — §2.2, ESD 전류를 흘리고 싶은 곳은 다점·굵은 접지. 확인 구절: "Use multipoint and thicker grounds where you want ESD currents to flow"
- 신뢰도: 조건부 — 둘 다 TI. 비아 크기는 JLCPCB 비용·밀도와 맞바꿈.
- 이 보드 적용: D1~D4, J1 SH, J2 GND, SW501 프레임 주변 비아.
- 검사 방법: 해당 영역 비아의 드릴·패드 지름 목록(스크립트), 비아 둘레 L2·L3 zone 틈.

---

## 6. 스위칭 부하·기계 접점·민감 핀

## C-37 SK6812 LED마다 디커플링 캡을 LED 바로 옆에 두고 VDD–캡–GND 루프를 작게
- 내용: D501~D507 각각에 100nF(C507~C513)를 VDD·GND 핀 바로 옆에 두고, 캡 GND를 LED GND 핀과 같은 비아로 L2에 내린다. VDD_LED 줄 입구에 bulk(C506 10µF).
- 이유: SK6812 내부 PWM 구동은 LED 전류를 빠르게 켜고 끈다. LED마다 국부 캡이 그 전류를 공급해야 VDD_LED 줄 전체에 펄스 전류가 퍼지지 않고, IC 사이 동작도 안정된다.
- 근거: [SK6812MINI-RGBW Datasheet Rev A/1, OPSCO](projects/interview-test/02-PCB/05-Datasheet/SK6812MINIRGBW-WS-P6-A/LED_DongguanOPSCOOptoelectronicTechnology_SK6812MINIRGBW-WS-P6-A.pdf) — p.10 §14 응용 회로, "the decoupling capacitance between each LED is essential" (캡 값은 그림에만 있어 텍스트로 확인 못 함)
- 근거 2: [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) — §5.1.2, 디커플링 캡은 공급 핀에 매우 가깝게 두어 루프를 최소로. 확인 구절: "must be placed very close to the MCU supply pins"
- 신뢰도: 강함.
- 이 보드 적용: D501~D507, C505~C513, VDD_LED.
- 검사 방법: 캡 패드–LED VDD 패드 거리(스크립트), 캡 GND 패드 옆 비아 유무.

## C-38 LED 데이터선은 구동단에 직렬 저항을 두고, 짧게, 아날로그 구역·안테나 쪽을 피해 GND면 위로 배선한다
- 내용: R507(470Ω)을 U501 출력(B) 핀 바로 옆에 둔다. LED 사이 DIN/DOUT 배선(LED*_DIN)은 최단으로 L1에, 아래 L2 연속. 데이터선을 마이크 경로·코덱 아날로그 쪽과 나란히 두지 않는다.
- 이유: 데이터시트는 핫 플러그·시험 중 과전압에서 신호 핀을 보호하려고 직렬 저항(R1·R2 약 500Ω)을 권한다. 구동단 직렬 저항은 엣지를 늦추고 반사를 줄여 데이터선 방사도 줄인다.
- 근거: [SK6812MINI-RGBW Datasheet Rev A/1](projects/interview-test/02-PCB/05-Datasheet/SK6812MINIRGBW-WS-P6-A/LED_DongguanOPSCOOptoelectronicTechnology_SK6812MINIRGBW-WS-P6-A.pdf) — p.10, 신호 입력·출력에 보호 저항 직렬 연결, 짧은 거리 줄에서 R1·R2 약 500Ω(실제 신호로 조정). 확인 구절: "about 500 ohms for R1 and R2"
- 근거 2: [Bryant, ADI](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) — p.6, 빠른 엣지를 RC로 늦추면 잡음 감소(일반 원칙).
- 신뢰도: 조건부 — 저항 위치(구동단)는 물리 판단, 데이터시트는 "입력·출력 단"이라고만 함.
- 이 보드 적용: U501 4번(B) → R507 → D501 3번, LED1_DIN~LED7_DIN.
- 검사 방법: R507 패드–U501 4번 패드 거리, LED*_DIN 길이·비아 수, 아날로그 rule area와의 최소 거리.

## C-39 레벨 시프터 SN74LVC1T45는 양쪽 전원 바이패스를 핀 옆에, 배선은 짧게
- 내용: U501 VCCA(1)·VCCB(5) 각각 바이패스 캡을 핀 옆에 둔다. ESP_LED_DIN(입력)과 출력 배선을 짧게. 위치는 ESP와 첫 LED 사이에서 고속 엣지가 나가는 5V 쪽 배선(출력 → D501)이 짧아지도록 첫 LED 가까이 두는 것을 권장(작성자 판단).
- 이유: 데이터시트는 짧은 배선으로 부하를 줄이라고 한다. 출력 엣지가 빠른 쪽 배선이 짧을수록 루프와 방사가 작다.
- 근거: [SN74LVC1T45 Datasheet, TI, SCES515N](projects/interview-test/02-PCB/05-Datasheet/SN74LVC1T45DBVR/Other_TexasInstruments_SN74LVC1T45DBVR.pdf) — §8.4.1, "Short trace lengths should be used to avoid excessive loading."
- 근거 2: 없음(위치 판단은 C-38과 같은 물리 근거).
- 신뢰도: 조건부.
- 이 보드 적용: U501, R311(33Ω, ESP_LED_R 쪽), R507.
- 검사 방법: 바이패스 캡–전원 핀 거리, U501 출력→D501 넷 길이.

## C-40 EN(CHIP_PU)·IO0(BOOT)은 짧게, RC는 핀 옆, 긴 배선·가장자리·잡음선 옆 금지, IO0에 큰 캡 금지, 테스트 포인트는 핀 옆에 가지 없이
- 내용: ESP_EN은 R301(10kΩ)·C303(1µF)을 U301 45번 핀 바로 옆에 두고 배선을 최단으로. TP-M1은 같은 넷 위 핀 근처에 직접(긴 가지 금지). ESP_BOOT(IO0, TP-M2)에는 큰 캡을 달지 않는다. 두 넷 모두 보드 가장자리·I2S·LED 데이터·D급 출력과 나란히 두지 않는다.
- 이유: 리셋·부트 같은 프로그램 흐름을 정하는 핀은 내성에서 가장 중요하다. 배선이 길면 외부 장·ESD가 결합해 원치 않는 리셋·다운로드 모드 진입이 생긴다. IO0의 큰 캡은 부팅 때 레벨을 늦춰 다운로드 모드로 들어가게 할 수 있다.
- 근거: [ESP32-S3 Schematic Checklist, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — Chip Power-up and Reset: RC 10kΩ/1µF, CHIP_PU 배선 "as short as possible", 플로팅 금지. Strapping Pins: "Do not add high-value capacitors at GPIO0"
- 근거 2: [SLAA530B, TI](https://www.ti.com/lit/slaa530) — §2.4.1, "Avoid connecting sensitive signals (such as reset, interrupts, or edge-triggered signals) to long traces" / [SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.6.2 "The most important pins for immunity are those that affect program control"
- 신뢰도: 강함.
- 이 보드 적용: ESP_EN(U301 45, R301, C303, TP-M1), ESP_BOOT(U301 4, TP-M2).
- 검사 방법: `pcb_verify.py measure --nets "/MCU/ESP_EN,/MCU/ESP_BOOT"` 길이, C303·R301 패드–45번 패드 거리, TP 가지 길이(TP 패드에서 주 경로까지).

## C-41 UART TX에 직렬 저항을 칩 쪽에, UART·TP 배선은 짧게 GND로 감싼다
- 내용: ESP_TXD0에 직렬 저항(Espressif 권장 499Ω)을 U301 핀 쪽에 두고(현재 회로도에 있는지 회로 에이전트 확인), TP-M3·TP-M4는 핀 가까이 가지 없이. UART 배선은 GND Pour·비아로 둘러싼다.
- 이유: 직렬 저항은 TX 고조파를 줄이고, 짧은 배선과 GND 둘레는 방사·결합을 줄인다. UART는 안테나 근처에 두지 말 대상으로 Espressif가 명시.
- 근거: [ESP32-S3 Schematic Checklist, Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) — UART 절, U0TXD 499Ω 직렬로 고조파 억제. 확인 구절: "to suppress harmonics"
- 근거 2: [ESP32-S3 HW Design Guidelines — PCB Layout](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) — UART 절, "The UART trace should be surrounded by ground copper and ground vias stitching."
- 신뢰도: 조건부 — 둘 다 Espressif, 칩 직접 설계 기준(모듈에는 유추).
- 이 보드 적용: ESP_TXD0(TP-M3), ESP_RXD0(TP-M4).
- 검사 방법: 넷 길이, TP 가지 길이, 저항 유무(넷리스트).

---

## 7. 클록·테스트 포인트·스텁 (짧게)

## C-42 수정 발진기는 모듈 안에 있으므로 보드 규칙은 해당 적음. 보드 위 클록(I2S MCLK·BCLK)은 짧게, 아날로그·가장자리·커넥터에서 멀리
- 내용: ESP32-S3-MINI-1U는 40MHz 수정이 모듈 안에 있어 수정 배치 규칙(예: TI SZZA009 "관련 없는 부품은 수정에서 1인치 이상")은 보드에 적용할 대상이 없다. 대신 보드의 주기 신호(ESP_I2S_MCLK, BCLK, WS)를 클록으로 취급해 최단·GND면 위로, 커넥터·아날로그 입력·가장자리에서 멀리 둔다.
- 이유: 클록은 좁은 대역의 강한 고조파를 내는 가장 강한 방사원이다. 클록 엣지가 커넥터 근처 배선에 결합하면 케이블로 나간다.
- 근거: [SZZA009, TI](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.3, 발진 회로는 아날로그·저속 신호·커넥터에서 멀리. 확인 구절: "located away from analog circuits, low-speed signals, and connectors"
- 근거 2: [SPRAAR7J, TI](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) — §3.2, 고속 배선을 수정·발진기·클록 발생기 근처로 지나지 않게. 확인 구절: "Do not route high-speed traces under or near crystals, oscillators"
- 신뢰도: 조건부(이 보드에는 간접 적용).
- 이 보드 적용: ESP_I2S_MCLK/BCLK/WS, U301 하단(모듈 내부 수정 위치는 모듈 그림 확인 필요).
- 검사 방법: 클록 넷 길이, 커넥터·아날로그 rule area와의 최소 거리.

## C-43 테스트 포인트는 넷 위에 직접(가지 없이) 두고, 고속 차동선에는 두지 않는다. 길게 남은 배선 끝(스텁)을 만들지 않는다
- 내용: TP는 기존 배선 경로 위 패드로 놓고, TP까지 따로 뻗은 가지를 만들지 않는다. USB_DP/DN에는 TP 금지. 끝이 열린 배선(나중에 쓸 패드로 가는 긴 선)을 남기지 않는다.
- 이유: 가지·스텁은 반사와 공진을 만들고 안테나로 동작한다. TI는 FCC 기준으로 배선 길이가 파장의 1/10을 넘으면 중요해지고, 차폐 없는 소비자 2층 보드에서는 1/50부터 문제라고 한다.
- 근거: [SPRAAR7J, TI](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) — §3.2, "Do not place probe or test points on any high-speed differential signal."
- 근거 2: [SZZA009, TI](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.4.2 Antenna Factor Length Rules, FCC 1/10 파장, 소비자 2층 1/50 파장. 확인 구절: "1/50 of the wavelength begins to be critical"
- 신뢰도: 강함(USB) / 조건부(그 밖 넷의 길이 기준).
- 이 보드 적용: TP-M1(ESP_EN), TP-M2(ESP_BOOT), TP-M3/M4(UART), TP-P1(VDD_ESP32), TP-P2(VDD_AUDIO).
- 검사 방법: TP 패드에서 주 경로 분기점까지 트랙 길이(스크립트), USB 넷에 TP 없음.

---

## 8. 인증(KC·FCC Part 15·CE RED) 대비 일반 점검표

## C-44 흔한 실패 원인 점검표: 접지 둘 이상, 필터 우회, 엣지 시간 미관리, 디커플링 부적절, 중요 배선 미식별
- 내용: 배선 완료 후 다음을 점검한다. (1) 기준 GND가 하나인가(GNDA 섬, 떠 있는 금속). (2) 입력 필터(비드·캡) 앞뒤 배선이 서로 결합하지 않는가. (3) 빠른 엣지(I2S, LED DIN, D급 출력)의 엣지 시간을 필요 이상으로 빠르게 두지 않았는가. (4) 모든 IC 전원 핀 디커플링이 핀 옆인가. (5) 잡음원(클록, D급, LED)과 피해 대상(마이크, 안테나, 커넥터로 나가는 선)을 표시했는가.
- 이유: Hubing이 자동차 제품 EMC 실패에서 가장 흔하다고 정리한 원인이고, 소비자 제품에도 같은 물리가 적용된다. 저속 I/O라도 IC 내부 클록 고조파가 실려 케이블로 나갈 수 있다.
- 근거: [Two Common PCB Layout Errors that Cause Automotive Products to Fail to Meet EMC Requirements, Todd Hubing, LearnEMC 2019](https://r6.ieee.org/scv-emcs/wp-content/uploads/sites/111/022019ToddHubing.pdf) — p.3 목록, 확인 구절: "Having more than one “ground”"
- 근거 2: [ST AN1709 Rev 5](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) — §5.1.7, 고속 신호의 결합·반사·안테나(가장자리·면 틈)·인증 실패를 초기부터 고려. 확인 구절: "Never route over plane gap"
- 신뢰도: 조건부 — 목록은 자동차 맥락 발표 자료(같은 저자의 IEEE EMC Magazine 기사 원문은 미확인).
- 이 보드 적용: 보드 전체.
- 검사 방법: 위 C-01·C-29(1), C-32(2), C-04·C-38(3), C-14·C-37(4), C-02(5) 자동 검사 결과를 모은 체크리스트.

## C-45 금속 섀시가 없는 배터리 기기: 보드 GND를 기준으로 정하고, 보드를 떠나는 모든 도체를 RF적으로 거기에 묶거나 걸러낸다
- 내용: 이 기기는 금속 구조물에서 떨어진 휴대 기기다. 보드 GND를 0V 기준으로 정하고, 보드를 떠나는 도체(USB 케이블 차폐·VBUS, 스피커 선, FPC, 안테나 케이블 외피)는 커넥터에서 GND에 RF적으로 묶거나(셸 직결, C-30), 신호선은 필터·엣지 관리로 고주파를 내보내지 않게 한다.
- 이유: 방사 시험에서 실제로 큰 안테나는 보드가 아니라 붙어 있는 케이블이다. 케이블 둘 사이(또는 케이블과 보드 GND 사이) RF 전압이 1mV 수준만 돼도 실패할 수 있다.
- 근거: [Hubing 2019](https://r6.ieee.org/scv-emcs/wp-content/uploads/sites/111/022019ToddHubing.pdf) — p.15, 금속과 먼 보드: 보드 GND를 정하고 RF적으로 묶거나, 엣지 시간을 관리하고 모두 거르라. 확인 구절: "control transition times and essentially filter everything"
- 근거 2: [SZZA009, TI](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.5, 시스템 수준 방사는 대부분 보드를 잇는 케이블에서 나온다. 확인 구절: "the radiation due to cables interconnecting the PCB"
- 신뢰도: 조건부.
- 이 보드 적용: J1, J2, J5, U.FL 케이블.
- 검사 방법: 커넥터마다 GND 비아 수·필터 유무 표(스크립트+넷리스트).

## C-46 모듈 인증이 있어도 완제품의 비의도 방사(FCC Part 15 Subpart B 등) 시험은 별도로 필요하다 — 보드 설계 단계에서 위 규칙을 지켜 둔다
- 내용: ESP32-S3 모듈의 무선 인증은 의도 방사기 부분만 덮는다. 완제품의 디지털 회로 방사(FCC Part 15B)는 호스트 제조사 책임이다. CE RED·KC도 완제품 EMC 시험이 따로 있다(해당 규격 원문은 이번에 확인하지 못함).
- 이유: 모듈 밖 보드(D급, LED, USB, 코덱 클록)가 만드는 방사는 모듈 인증 시험에 포함되지 않는다.
- 근거: [FCC Guidance for Incorporating Transmitter Modules, Ezurio(Laird), 2019-04-02, Shane Rismeyer](https://www.ezurio.com/resources/white-papers/fcc-guidance-on-transmitter-modules) — 호스트도 Part 15B를 통과해야 함. 확인 구절: "must be able to pass applicable FCC 15B (Unintentional Radiators) sections"
- 근거 2: FCC KDB 996369 D04 원문 — 접속 거부(403)로 미확인.
- 신뢰도: 약함 — 2차 자료(모듈 제조사 백서)만 열었음. 규정 판단은 시험소 확인 필요.
- 이 보드 적용: 완제품 전체.
- 검사 방법: 해당 없음(인증 계획).

## C-47 빠른 디지털 신호는 필요한 만큼만 빠르게: 구동단 직렬 저항, 긴 평행 배선 금지
- 내용: I2S·LED DIN·USB 직렬 저항 자리를 구동단에 두고, 소스 쪽 엣지를 타이밍이 허락하는 만큼 늦춘다. 잡음 신호와 다른 신호를 길게 평행시키지 않는다.
- 이유: 차동 모드 방사는 엣지 시간과 반복 주파수, 루프 면적에 비례한다. 엣지를 늦추면 고조파 대역이 낮아져 30MHz 이상 방사가 준다.
- 근거: [SZZA009, TI](https://www.ti.com/lit/an/szza009/szza009.pdf) — §2.5.1, 차동 모드 잡음은 허용되는 가장 느린 상승·하강 시간과 최소 주파수로. 확인 구절: "reduced to the maximum (slowest) allowable rise and fall times"
- 근거 2: [ST AN1709 Rev 5](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) — §5.1.7, "Avoid routing in parallel for long distance to noisy signals"
- 신뢰도: 조건부 — 타이밍 여유가 조건.
- 이 보드 적용: R307~R309·R311(33Ω), R507(470Ω), R312·R313(0Ω).
- 검사 방법: 직렬 저항–구동 핀 거리, 넷 쌍 평행 길이(스크립트).

---

## 논란 있는 규칙

| 규칙 | 주장 A | 주장 B | 이 보드 권고 |
|---|---|---|---|
| C-01/C-06 AGND·DGND 면 분할 | 하나의 면 + 구역 분리 (TI SLYT512, ST AN1709 "분할은 EMC가 항상 나쁨", LearnEMC "usually terrible advice", Hubing "ground 둘 이상"은 흔한 실패) | 변환기 제조사 평가 보드·데이터시트는 흔히 분할 후 변환기 아래 한 점 연결을 권함 (SLYT512가 소개; ES8311 전형 회로도 AGND–GND(SYS) 0R). ADI Bryant은 분할 시스템을 전제로 변환기 두 핀을 아날로그 면에. | 4층·GND 2장인 이 보드는 A. 회로도 GNDA/R401을 GND로 합칠지 사용자·회로 에이전트 결정 필요. |
| C-19 외층 GND 채움 | 신호선 둘레 위·아래 층 GND 채움 권장 (MAX98357A 데이터시트, Espressif UART·RF "GND copper + stitching") | 단단한 GND면이 있으면 다른 층에 GND 배선·채움을 두지 않는 편이 보통 (LearnEMC) | 사용자 규칙(GND Pour 연속)과 맞추되, 외층 채움은 반드시 촘촘한 비아(C-24)로 묶고 고립 조각 금지(C-29). 비아로 못 묶을 좁은 조각은 지운다. |
| C-13 다른 층 교차 | 구역 분리는 모든 층에 (SLYT512), 디지털·아날로그 교차 금지 (TI ADC3120) | 이 적층은 L1과 L4 사이에 GND 두 장이 있어 다른 층 교차의 결합이 매우 작다(물리 판단, 출처 없음) | 아날로그 구역 아래 L4 디지털 배선은 기본 금지, 경계에서 직각 교차만 예외로 사유 기록(L2 규칙). |
| C-30 USB-C 셸 접지 | 셸을 보드 GND에 직결 (TI SPRABT8 "short ... directly", "Tie the outer shield ... to GND"; Hubing 금속 없는 보드는 RF적으로 묶어라) | 셸–GND 사이 페라이트 비드 (TI SPRABT8 같은 절, NXP AN11392) / RC(1MΩ∥C) 방식 (Intel 지침으로 인용되나 원문 미확인) | 직결(현재 회로) 유지, 비드 자리는 선택. RC 방식은 1차 근거가 없어 채택하지 않음. |
| C-35 스위치 RC 캡 위치 | 보호 수동 소자는 ESD 스트레스 지점(스위치) 가까이 (TI SLAA530) | 내성(배선에 유도된 잡음)은 받는 IC 핀 가까이 거르는 것이 효과적 — 현재 회로도 C501은 MCU 핀 쪽(물리 판단, 1차 출처 못 찾음) | 직렬 R은 스위치 쪽, 캡은 MCU 핀 쪽(현재)으로 두고, 직접 방전 가능하면 스위치 쪽 TVS 추가 검토. |
| C-16 필터리스 스피커 선 길이 | TI: 100mm 이하에서 필터 없이 FCC·CE 통과 (TPA2005D1) | Maxim: 12in(약 305mm) 선, 필터 없음 조건의 방사 그래프 제시(통과 여부 문장 없음) | 100mm 이하 목표. 넘으면 비드+캡 자리(C-17). |
| C-24 스티칭 간격 | λ/10 이하, 가능하면 λ/20 (Armstrong, Altium 인용) | 파장을 자유공간으로 볼지 유전체 안으로 볼지, 기본파로 볼지 고조파로 볼지 출처마다 다름(2차 자료들) | FR-4 안 λ/20(2.4GHz 약 3mm)을 상한으로. 1차 근거 약함 표시. |
| C-14 D급 0.1µF 거리 2mm | TI TPA2005D1: 2mm 이내 | Maxim MAX98357A: 거리 수치 없음 | 2mm를 목표로 하되 L2 규칙(사유 기록 가능). |

## 미확인·못 찾은 것
- **ADI MT-031** (Grounding Data Converters and Solving the Mystery of AGND and DGND): analog.com 접속 실패(타임아웃·연결 거부 반복). 같은 저자(Bryant)의 ADI 강의 자료 사본(BME 호스팅)으로 대신함 — 원 출처 페이지는 아님.
- **ADI Analog Dialogue 혼성 신호 배치 지침·"Staying Well Grounded"**, **Maxim APP 624/3977(D급 출력 필터)**: analog.com 접속 실패.
- **Henry Ott, "Partitioning and Layout of a Mixed-Signal PCB" (Printed Circuit Design, 2001-06)**: hottconsultants.com이 다른 도메인으로 넘겨 따라가지 않음, Autodesk 요약 페이지 403. TI SLYT512의 인용과 요약만 확인.
- **Infineon AN558 (MEMS microphone electrical implementation)**: mouser.com 반복 타임아웃, infineon.com은 로그인 필요. 검색 결과 요약에 "두 차동 신호선을 임피던스·배선 대칭으로" 취지가 보였으나 원문을 열지 못해 근거로 쓰지 않음.
- **TDK InvenSense AN-1003, Knowles SiSonic Design Guide**: 503/404.
- **SK6812 디커플링 캡 값**: 데이터시트 응용 회로 그림에만 있어 텍스트로 확인 못 함(그림 crop은 프로젝트 쓰기 경로 제한으로 하지 않음).
- **Alps 엔코더 권장 RC 회로**: EC21A/EC28A 카탈로그에 없음. 다른 Alps 품번 데이터시트의 시험 회로(풀업 5k/10kΩ)만 검색 결과로 봄 — 미확인.
- **USB 셸 RC(1MΩ ∥ 캡) 방식의 1차 출처(Intel EMI 지침)**: 검색 결과의 2차 인용만, 원문 미확인.
- **2.4GHz 스티칭 비아 간격의 칩 제조사 1차 수치**: Silicon Labs AN928.1 403, Nordic·TI 해당 문서 못 찾음. Armstrong 원문(IEE ECEJ 1999) 미확인.
- **아날로그–디지털 최소 이격 거리, 마이크–D급 출력 거리, 안테나–잡음원 거리 수치**: 1차 자료에서 찾지 못함. 사용자 값으로 정해야 함.
- **FCC KDB 996369 D04 원문, CE RED(EN 301 489-1/-17, EN 55032), KC 전자파 적합성 기준 원문**: FCC 403, 나머지는 이번 범위에서 열지 못함. C-46은 2차 자료 근거.
- **IEC 61000-4-2 규격 원문**: 유료 규격이라 열지 않음. 시험 수준(접촉 8kV·기중 15kV)은 TI SPRABT8A 서술로 확인.
- **Espressif 웹 페이지 구절**: WebFetch 추출 결과에서 옮겼다. 쉼표·대소문자 수준의 차이가 있을 수 있어, 규칙 확정 전 원문 대조 권장(Codex 교차 검증 대상).
- 이 문서의 λ 계산(C-24)과 VDD_AUDIO 가지 나누기(C-05), 레벨 시프터 위치(C-39), 비드 위치(C-17)는 출처 수치가 아닌 작성자 판단이 섞여 있어 해당 규칙에 표시했다.
