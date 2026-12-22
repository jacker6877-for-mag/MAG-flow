# PCB 배선 EMI/EMC 독립 조사 (Codex)

조사일: 2026-12-18. 적용 전제: 4층 L1 신호 / L2 GND / L3 GND / L4 신호, 내층 GND pour만, 외층 1 oz. 대상 보드에는 ESP32-S3-MINI-1U, USB 2.0, ES8311, 아날로그 MEMS 마이크, MAX98357A, SK6812, LDO·리니어 충전기가 포함됨. 아래 내용은 일반적인 레이아웃 원칙이며 최종 USB 임피던스/EMC는 실제 PCB 스택업·제조공차·케이블·인클로저에 따라 검증해야 한다.

## D-01 고속 신호의 귀환 전류와 연속 기준면

**내용** — L1/L4 고속 신호 아래/위에 연속적인 L2 또는 L3 GND 기준면을 둔다. 신호 아래 기준면에 슬롯, 쪼개진 pour, 큰 안티패드 배열, plane 경계를 만들지 않는다. 귀환 전류는 주파수에 따라 경로가 달라지나, 빠른 에지에서는 신호에 가까운 경로로 루프 면적을 줄이는 경향이 있다.

**이유** — 기준면의 단절은 귀환 경로를 우회시켜 루프 면적과 인덕턴스를 늘리고, 공통모드 전류 및 방사를 높일 수 있다. 단순히 DC 경로가 연결됐다는 사실만으로 고주파 기준면이 연속인 것은 아니다.

**근거(URL)** — ADI, *PCBs Layout Guidelines for RF & Mixed-Signal*, “Ground Planes” (전송선 아래 plane 비연속 금지; RF 구간 GND via 권고): https://www.analog.com/en/resources/technical-articles/pcbs-layout-guidelines-for-rf--mixedsignal.html ; ADI, *What Are the Basic Guidelines for Layout Design of Mixed-Signal PCBs?*, “Single Ground Plane”: https://www.analog.com/en/resources/analog-dialogue/articles/2022/09/02/02/40/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html

**신뢰도** — 강함(고속 귀환 경로 원칙); 저주파 DC 전류 분포는 같은 설명으로 단정 불가.

**검사 방법** — PCB 레이어별로 USB/I2S/클록/RF 경로를 겹쳐 보고 참조 GND 면에 끊김이 있는지 확인. plane split·keepout·열 relief와 신호 via의 antipad를 확인하고, 필요 시 필드 솔버/리턴 경로 시뮬레이션.

## D-02 신호 층 전환과 귀환 경로용 GND 비아

**내용** — 신호가 L1↔L4로 전환되면 신호 비아 근처에 GND 비아를 추가해 L2/L3 사이 귀환 전류의 전환 경로를 짧게 한다. 차동쌍은 두 선의 via 수와 배치를 대칭으로 한다. 이번 스택업은 두 내층 모두 GND이므로 기준면 전환 부담이 비교적 작지만, 안티패드·plane 연결 구조는 여전히 확인한다.

**이유** — 층 전환은 기생 L/C와 불연속을 만들며, 리턴 전류가 plane 사이를 이동할 수 있는 가까운 연결이 없으면 루프가 커질 수 있다.

**근거(URL)** — TI, *Layout Guidelines for PCIe Gen 4.0 Application With TMUXHS4412*, §2.3 및 Fig. 2-3 (신호 via 근처 GND via와 쌍 대칭): https://www.ti.com/lit/an/slaae45/slaae45.pdf ; ADI, *PCBs Layout Guidelines for RF & Mixed-Signal*, “Ground Planes”: 위 D-01 링크

**신뢰도** — 강함(층 전환 시 가까운 리턴 경로); 단일 고정 비아 간격 수치는 근거 없음.

**검사 방법** — 모든 고속 넷의 layer transition마다 신호 via와 인접 GND stitching via, 반대편 기준면 연결을 검사하고 pair별 via 수·상대 위치를 비교.

## D-03 스티칭 비아 간격은 하나의 보편값이 아님

**내용** — 보드 외곽, 커넥터, RF/고속 신호 경계에서 GND via fence를 고려하되 간격을 일률적으로 “몇 mm”로 정하지 않는다. 목표 주파수, 유전체 두께, via 구조, edge leakage 억제 목적에 맞춰 간격을 정하고 더 촘촘하게 해야 할 위치와 일반 pour 연결을 구분한다.

**이유** — via fence의 차폐 효과는 전자기장 분포와 간격의 파장 대비 크기에 좌우된다. 일반 GND pour 스티칭과 특정 주파수에서 차폐 벽을 만드는 via fence는 목적이 다르다.

**근거(URL)** — ADI, *PCBs Layout Guidelines for RF & Mixed-Signal*, “Ground Planes” (RF 구간에 GND via를 넉넉히 추가하라는 정성 지침; 보편 간격 미제시): https://www.analog.com/en/resources/technical-articles/pcbs-layout-guidelines-for-rf--mixedsignal.html ; TI, *TUSB73x0 Board Design and Layout Guidelines*, §4.4 p.15 (guard/via fence 일반 값이 아니라 3W/guard 예시): https://www.ti.com/lit/ug/sllu149e/sllu149e.pdf

**신뢰도** — 조건부.

**검사 방법** — via fence를 둔 목적과 목표 주파수/간격 근거를 설계 노트에 남기고, 필요하면 3D EM 해석 또는 방사 사전시험으로 확인.

## D-04 SIG/GND/GND/SIG 스택업의 전원 분배

**내용** — L2/L3는 GND pour만 허용된 제작 제약이므로, 전원은 외층에서 넓은 구리 영역·짧은 분기·충분한 via로 분배한다. 전원선을 고속/민감 아날로그 경로에 붙여 길게 병렬 배치하지 않고, 각 레귤레이터 출력에서 부하로의 전류 루프와 GND 귀환 루프를 함께 작게 만든다. 고전류·펄스 전류 넷의 폭은 구리 두께, 온도상승, 길이, 허용 전압강하로 산정한다.

**이유** — plane 전원층이 없으므로 얇은 긴 외층 전원 트레이스의 임피던스·전압강하·자기장이 무시되지 않는다. L2/L3는 고주파 신호 기준면을 보존할 수 있다.

**근거(URL)** — Espressif, *ESP32-S3 Hardware Design Guidelines*, “PCB Layout Design” (일반 권장 스택업은 L3를 전원/일부 신호+RF 아래 GND라 서술; 본 보드는 그 권고와 다르므로 조건부 적용): https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html ; ADI, *PCBs Layout Guidelines for RF & Mixed-Signal*, “Special Consideration on Bias and Ground Layers”: https://www.analog.com/en/resources/technical-articles/pcbs-layout-guidelines-for-rf--mixedsignal.html

**신뢰도** — 조건부(보드별 전류와 제조 스택업에 의존).

**검사 방법** — 레귤레이터별 피크/평균 전류와 트레이스 전압강하·발열 계산, PDN 임피던스 및 리플 확인. L2/L3에서 GND 이외 copper/track가 생성되지 않았는지 DRC/거버 확인.

## D-05 디커플링 배선과 전류 루프

**내용** — IC의 각 전원 핀에서 바이패스 커패시터까지 짧고 넓게 연결하고, 커패시터 GND 패드에서 plane까지 낮은 인덕턴스 경로를 만든다. 커패시터를 전원 핀보다 먼 곳에 두거나 via를 거쳐 우회시키지 않는다. 부하가 멀거나 전원 트레이스가 길면 데이터시트가 요구하는 벌크 용량도 부하 근처에 둔다. 커패시터 값·개수는 각 IC 데이터시트가 우선한다.

**이유** — 전원 스위칭 전류의 작은 고주파 루프는 임피던스와 방사를 줄인다. 단순히 커패시터 값이 충분해도 연결 ESL/루프가 크면 효과가 떨어진다.

**근거(URL)** — ADI, *Should the digital and analog GND planes on my board be separated?*, decoupling section (짧은 저인덕턴스 세라믹 디커플링): https://www.analog.com/en/resources/faqs/faq_dds_digital_and_analog_gnd_planes.html ; MAX98357A/MAX98357B 데이터시트 Rev.16, §“Power-Supply Input” p.33 (0.1 µF/10 µF 권고 및 긴 전원선에 부가 벌크): https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357-MAX98357B.pdf

**신뢰도** — 강함(짧은 루프); 구체 커패시터 값은 부품별.

**검사 방법** — 각 전원핀-커패시터-GND 핀/plane의 폐루프를 PCB에서 추적하고, 불필요한 via/목 가늘어짐을 검사. 부하 과도응답·전원 리플 측정.

## D-06 USB 2.0 D+/D− 임피던스와 길이

**내용** — 목표는 차동 90 Ω이며, 실제 허용오차는 적용 인터페이스/PHY 가이드가 지정하는 값을 사용한다. 예를 들어 Renesas 가이드는 90 Ω ±10%, 다른 Hi-Speed USB 지침은 ±15%를 제시한다. USB Type-C 커넥터 사양의 커넥터 mating impedance 85 Ω ±9 Ω는 커넥터 자체 요구이지 PCB 배선 목표와 동일한 항목이 아니다. D+/D−를 짧게, 같은 층과 유사한 환경으로 라우팅하고 길이 차를 가능한 작게 하되, 출처가 허용하는 정량 skew를 확인한다. 간격은 stackup/폭/솔더마스크/plane을 포함해 90 Ω가 되도록 계산한다. “2W”가 pair 내부 간격인지 인접 pair/넷으로부터의 이격인지, edge-to-edge인지 center-to-center인지 문서마다 다르므로 정의를 반드시 명시한다.

**이유** — 임피던스는 차동 선로 폭뿐 아니라 층간 유전체, 간격, 기준면, 도체 두께와 커넥터 패드 전이에 달려 있다. pair 길이 일치만으로 임피던스 연속성이 보장되지 않는다.

**근거(URL)** — Renesas, *RZ/G3E PCB Design Guidelines*, §3.1/Table 3.1 (90 Ω ±10%, 길이/배선 가이드): https://www.renesas.com/en/document/gde/rzg3e-pcb-design-guidelines-high-speed-signal-interfaces-and-others ; Renesas, *Guidelines for Hi-Speed USB 2.0 Board Design*, §2 (90 Ω ±15%): https://www.renesas.com/en/document/apn/guidelines-hi-speed-usb-20-board-design-rej05b1216-0100 ; USB Type-C Cable and Connector Spec R2.0, §3.7.3.1 p.109 (mated connector 85 Ω ±9 Ω, informative): https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019_0.pdf

**신뢰도** — 강함(90 Ω 계열 목표); 허용차·길이차·pair 간격은 구현 지침에 따라 조건부.

**검사 방법** — 실제 제조사 stackup과 동박 두께를 넣은 field solver/임피던스 계산, 제조사 임피던스 쿠폰 확인. DRC에서 pair 길이와 간격, 주변 이격, via 수 대칭 검사. USB PHY 데이터시트 제한과 대조.

## D-07 2W와 3W 규칙의 서로 다른 정의

**내용** — “W”는 보통 선폭을 뜻하지만 2W/3W가 가리키는 간격은 출처별로 혼용된다. TI의 한 문서는 3W를 인접 선의 중심 간격 3W(동일 선폭이면 edge 간격 2W)로 그림에 정의한다. 다른 문서는 2W라는 경험칙을 인접 신호 간격으로 쓰기도 한다. 차동쌍 내부 간격을 2W로 하라는 보편 규칙은 아니며, USB 쌍은 90 Ω 임피던스에 맞는 별도 계산 간격이어야 한다. 3W는 크로스토크 완화의 출발점이지 격리 보증이 아니다.

**이유** — 기하학 정의가 다르면 같은 “3W”라도 실제 copper spacing이 달라진다. 크로스토크는 평행 길이, 기준면 거리, 에지 속도, 종단과 다른 층의 결합에도 의존한다.

**근거(URL)** — TI, *TUSB73x0 Board Design and Layout Guidelines*, §4.4 p.15/Fig.4-6 (3W 설명과 guard trace): https://www.ti.com/lit/ug/sllu149e/sllu149e.pdf ; TI SN75LVDT388A 데이터시트, “Layout Guidelines” p.27 (3W = 중심 간격 3W, edge 간격 2W): https://www.ti.com/lit/ds/symlink/sn75lvdt388a.pdf

**신뢰도** — 조건부(정의가 문서에 명시된 경우에 한해 적용).

**검사 방법** — 설계 규칙에 선폭 기준, edge/center 간격, 적용 대상(단일 종단/차동쌍/인접 쌍)을 명시. 민감 넷은 field solver/crosstalk 해석 또는 aggressor-victim 측정.

## D-08 전원·고속·아날로그 회로의 배치 분리

**내용** — 회로 블록은 기능별로 배치하고 스위칭 전원·충전 펄스·SK6812 데이터/전원·MAX98357A 출력 루프를 마이크 입력 및 코덱 아날로그 입력에서 떨어뜨린다. 가능한 경우 민감 아날로그 입력을 짧게 하고, 노이즈 블록 신호가 그 아래나 인접층으로 지나가지 않게 한다. 분리는 거리를 우선하되, GND 귀환의 연속성과 부품별 리턴을 함께 보존한다.

**이유** — 결합은 전기장·자기장·공통 임피던스 경로로 발생한다. 단순 간격만으로 공통 GND 임피던스 결합을 제거하지 못한다.

**근거(URL)** — ADI, *What Are the Basic Guidelines for Layout Design of Mixed-Signal PCBs?*, “Ground Plane” 및 신호 분리: https://www.analog.com/en/resources/analog-dialogue/articles/2022/09/02/02/40/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html ; Espressif, *ESP32-S3 Hardware Design Guidelines*, “PCB Layout Design” (RF/크리스털 주변 배치와 기준면): https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html

**신뢰도** — 강함(회로 분할/루프 관리); 필요한 간격은 시스템별.

**검사 방법** — 민감 넷과 고전류/에지 빠른 넷을 PCB에서 겹쳐 보고 병렬 구간, 층 중첩, 공통 귀환목을 점검. 마이크 입력을 무음/최대 LED/앰프 조건에서 측정.

## D-09 GND 실드 비아와 가드 트레이스

**내용** — GND via fence/guard trace는 적절한 RF·크로스토크 문제에서만 검증 대상으로 쓴다. 가드 트레이스는 연속 GND plane에 낮은 임피던스로 자주 연결하고 끝을 떠 있게 두지 않으며, 고속 선로의 기준면과 귀환을 훼손하지 않도록 배치한다. 단지 선을 둘러싸는 것만으로 차폐가 되거나 EMI가 항상 감소한다고 간주하지 않는다.

**이유** — 가드가 그라운드 연결이 나쁘거나 길게 떠 있으면 공진/결합 구조가 될 수 있고, 가까운 가드가 선로 임피던스도 바꿀 수 있다. TI는 guard 사용을 크로스토크 취약 신호의 선택지로 제시하며 계산·검증을 요구한다.

**근거(URL)** — TI, *TUSB73x0 Board Design and Layout Guidelines*, §4.4 p.15/Fig.4-6 (3W와 guard trace 예시; 혼잡 시 계산/시뮬레이션 검증): https://www.ti.com/lit/ug/sllu149e/sllu149e.pdf ; ADI, *PCBs Layout Guidelines for RF & Mixed-Signal*, GND vias 권고: https://www.analog.com/en/resources/technical-articles/pcbs-layout-guidelines-for-rf--mixedsignal.html

**신뢰도** — 조건부.

**검사 방법** — guard의 GND via 간격/plane 접속, 끝단, 신호-guard 간격 및 임피던스 영향을 확인. 가드 유무 A/B로 근단/원단 크로스토크 또는 EMI를 측정.

## D-10 AGND/DGND와 ES8311·마이크 아날로그 배선

**내용** — AGND/DGND 명칭만 보고 PCB plane을 자동 분할하지 않는다. 저디지털전류 혼성신호 IC는 단일 연속 GND plane과 회로 배치 분리가 흔히 적절하며, 데이터시트가 권하는 핀 접속/노출패드/디커플링을 따른다. ES8311의 특정 AGND/DGND 핀 연결은 해당 데이터시트와 평가보드 원문 확인이 우선이다. 마이크의 아날로그 출력은 가능한 짧고 조용하게 입력/바이어스 네트워크로 연결하고, I2S/클록·앰프 출력·충전 스위칭 경로와 병렬로 두지 않는다. GND 분할을 선택하면 신호가 plane 틈을 건너지 않도록 각 신호의 귀환 경로를 설계한다.

**이유** — 무분별한 plane 분할은 고주파 귀환 우회와 면적 증가를 일으킬 수 있지만, 높은 디지털 전류가 아날로그 경로와 공통 임피던스를 공유하는 복잡한 경우에는 분할이 도움될 수 있다. 한 가지 토폴로지를 모든 보드에 강제할 수 없다.

**근거(URL)** — ADI, *AN-1142: Techniques for High Speed ADC PCB Layout*, “Splitting Grounds” (대개 무분별한 split이 해로울 수 있고 이유가 있을 때 판단): https://www.analog.com/en/resources/app-notes/an-1142.html ; ADI, *Staying Well Grounded*, “Grounding and Decoupling Mixed-Signal ICs with Low Digital Currents”: https://www.analog.com/en/resources/analog-dialogue/articles/staying-well-grounded.html

**신뢰도** — 조건부(ES8311 핀별 권고는 본 조사에서 원문 확인 불가; 위 원칙을 적용한 판단임).

**검사 방법** — ES8311·마이크 데이터시트의 핀 연결/권장 레이아웃을 확인하고 회로도-레이아웃 net 비교. 마이크 입력 잡음, 전원 리플, 디지털 활동에 따른 오디오 스펙트럼 변화를 측정.

## D-11 MAX98357A D급 출력 EMI

**내용** — OUTP/OUTN은 브리지 출력으로 취급해 둘 다 스피커로 보내고 어느 한쪽도 GND에 연결하지 않는다. 출력은 짧고 넓고 서로 인접하게 배선하며, 스피커 케이블·출력 루프를 민감 아날로그 입력에서 멀리 둔다. 데이터시트의 기본 filterless 사용은 가능하지만 케이블이 긴 경우 추가 EMI 필터가 필요할 수 있다. MAX98357 평가보드는 약 12 inch 초과 스피커 리드에 ferrite bead와 접지 커패시터 필터를 제시하므로, 이를 무조건 내장해야 하는 규칙으로 일반화하지 않는다.

**이유** — D급 스위칭 출력과 연결선은 고주파 차동/공통모드 에너지를 방사할 수 있다. 출력 기생 정전용량 증가는 소비전류도 늘릴 수 있다.

**근거(URL)** — MAX98357A/MAX98357B 데이터시트 Rev.16, §“Filterless Class D Operation” 및 “Layout and Grounding” p.33: https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357-MAX98357B.pdf ; *MAX98357 Evaluation System (TQFN)*, “EMI Considerations and Optional Ferrite Bead Filter” p.3 (약 12 inch 초과 리드): https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357DEVTQFN-MAX98357EVSYSTQFN.pdf

**신뢰도** — 강함(부품 문서의 출력/전원/배치 권고); 필터 필요성은 케이블·EMI 시험에 따라 조건부.

**검사 방법** — 출력선 길이/쌍 간격/루프 면적 및 아날로그 입력과의 결합 확인. LISN/근접장 프로브 또는 방사 사전시험에서 스피커 연결 유무, 오디오 출력 부하별 비교.

## D-12 ESP32-S3-MINI-1U와 2.4 GHz RF

**내용** — ESP32-S3 RF 선로 및 외부 안테나/동축 경로는 50 Ω를 기준으로 하고 Espressif 가이드의 권장 배치/기준면을 따른다. MINI-1U는 PCB 안테나가 아니라 모듈의 안테나 커넥터를 쓰므로 모듈 PCB 안테나 keepout 규칙을 그대로 적용하지 않는다. 대신 RF 커넥터부터 안테나까지 50 Ω 경로, 커넥터 기구부, 케이블/안테나 위치, 주변 노이즈 회로와 접지 귀환을 확인한다. ESP RF 주변의 민감한 아날로그와 스위칭 회로 배치를 피한다.

**이유** — 안테나 효율과 정합은 50 Ω 경로·안테나·인클로저·케이블에 의존하며, 다른 MINI 모듈 유형의 PCB 안테나 keepout을 1U에 복사하면 대상 구조와 다를 수 있다.

**근거(URL)** — Espressif, *ESP32-S3 Hardware Design Guidelines*, “PCB Layout Design”/“RF” (50 Ω, reference plane, 모듈 안테나 keepout 그림): https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html ; ESP32-S3-MINI-1 & MINI-1U datasheet v1.7, §11.2 p.47 (module placement 간섭 최소화, 지침 참조): https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf

**신뢰도** — 강함(50 Ω 및 타입별 차이); 필요한 board-level 이격은 안테나/기구 조건 의존.

**검사 방법** — RF net의 계산 임피던스와 길이/꺾임/커넥터 footprint 검사. 실제 안테나 장착 및 최종 케이스에서 S11/OTA 성능과 Wi-Fi 송신 시 오디오 잡음을 확인.

## D-13 USB ESD와 커넥터 쉴드

**내용** — USB D+/D−용 TVS는 커넥터에 가깝게 놓고, 커넥터→TVS 보호 경로를 짧게 하며 보호 후 PHY로 이어지는 분기/스텁을 최소화한다. USB 쉴드의 chassis/GND 접속은 기구·안전·EMC 아키텍처의 결정 사항이다. 이를 임의로 신호 GND에 길고 가는 선으로 연결하거나 무조건 부유시키지 말고, 커넥터 입구에서 낮은 인덕턴스의 정해진 접속/RC/직결 방식을 제품 구조에 맞춰 평가한다. 보드에 chassis 영역이 없으면 선택한 shield 접속의 전류 귀환을 명시한다.

**이유** — ESD 전류는 짧은 저인덕턴스 경로로 우회해야 보호 성능을 낸다. 커넥터 쉴드 접속 방식은 케이스 접촉, 케이블 실드, 방사/내성 및 접지 구조에 의존한다.

**근거(URL)** — TI ESD401 datasheet Rev.B, §7.4.2 p.12/Fig.7-5 (USB2 ESD 배치 예): https://www.ti.com/lit/ds/slvse49b/slvse49b.pdf ; Espressif *ESP32-S3 Hardware Design Guidelines*, schematic checklist의 안테나 ESD 권고(USB shield 정책과 별개): https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html

**신뢰도** — 강함(신호 TVS를 커넥터 인접 배치); 쉴드 종단은 시스템 조건부이며 본 자료만으로 단일 규칙 제시 불가.

**검사 방법** — TVS 위치, 보호 전 노출 트레이스 길이, 접지 패드/via 수와 GND 귀환 경로를 레이아웃에서 확인. ESD 시험과 최종 케이블/케이스 상태의 방사·전도 시험으로 shield 옵션 비교.

## D-14 근거가 약하거나 과잉 일반화된 규칙

**내용** — 20H, 직각 꺾임 금지, 모든 선에 3W, 모든 민감 선 주변 guard trace를 보편 EMI 법칙처럼 강제하지 않는다. 20H는 plane 가장자리 fringing field 제어라는 제한된 맥락의 규칙이다. 90° 코너는 특정 초고속/임피던스 제어 배선에서 구조를 따져볼 수 있지만 일반 저속 PCB에서 코너 자체가 심각한 EMI를 만든다는 주장은 약하다. 가드/3W도 특정 크로스토크와 기하 조건의 대책이다. 특히 정의되지 않은 “2W” pair 간격을 USB 차동 임피던스 규칙으로 쓰면 안 된다.

**이유** — 단순 기하 규칙은 귀환 경로, 에지 속도, 스택업, 파장 및 임피던스를 대신하지 못한다. 20H나 날카로운 코너 규칙에 과도한 면적을 쓰면서 연속 GND나 루프를 놓치는 설계가 될 수 있다.

**근거(URL)** — LearnEMC, *Some of the Worst EMC Design Guidelines* (“20-H Rule”, “Chamfering” 논의): https://learnemc.com/some-of-the-worst-emc-design-guidelines ; LearnEMC, *EMC Question of the Week: December 25, 2023* (20H의 정의와 통념 검토): https://learnemc.com/qotw-231225 ; TI SN75LVDT388A 데이터시트, “Layout Guidelines” p.27 (고속 LVDS 맥락에서 90° 회피 설명은 특정 맥락): https://www.ti.com/lit/ds/symlink/sn75lvdt388a.pdf

**신뢰도** — 약함(보편 법칙으로 주장할 때); 제한된 설계 상황에서는 조건부.

**검사 방법** — 각 규칙의 적용 대상/목표 주파수/기하 정의를 확인하고, 적용 전후 해석 또는 EMI 측정으로 이득을 검증. 보편 DRC로 강제하지 않는다.

## D-15 SK6812·충전·LDO 전원 교란과 민감 신호

**내용** — LED 전류 변화, 충전 IC 동작, LDO 입력/출력 루프가 마이크·코덱 아날로그 기준과 공유 임피던스를 만들지 않도록 블록 배치와 전원 귀환을 계획한다. 전원 넷을 고속/아날로그 신호에서 멀리 두라는 사용자 규칙은 배치 출발점으로 채택하되, 전원면을 잘라 신호 귀환을 끊는 방식으로 구현하지 않는다. 필요 시 필터/비드/별도 레귤레이션은 전원 안정성·부하 과도·필터 공진을 포함해 검증한다.

**이유** — 펄스 부하 전류는 공급/공통 접지 임피던스를 통해 기준점 변동을 일으킬 수 있다. 비드 추가가 언제나 개선은 아니며, 저항·인덕턴스와 커패시터가 만드는 공진/드롭도 고려해야 한다.

**근거(URL)** — ADI, *Staying Well Grounded*, 혼성신호의 공통 귀환/저디지털전류 처리: https://www.analog.com/en/resources/analog-dialogue/articles/staying-well-grounded.html ; ADI, *What Are the Basic Guidelines for Layout Design of Mixed-Signal PCBs?*, return current/partitioning: https://www.analog.com/en/resources/analog-dialogue/articles/2022/09/02/02/40/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html

**신뢰도** — 조건부(부하 프로파일과 전원망에 따라 달라짐).

**검사 방법** — LED 패턴/최대 충전전류/앰프 출력 동시 최악 조건에서 3V3·아날로그 레일 리플과 마이크 입력 잡음을 측정. 전원 분기별 전류 루프와 plane 귀환을 검토.

## 논란 있는 규칙

| 규칙 | 판정 | 이 보드에 적용 |
|---|---|---|
| 20H | 제한된 plane edge fringing 맥락을 보편적인 EMI 해결책으로 과장하기 쉬움. 우선순위 낮음. | GND plane edge 방사가 실제 문제로 확인될 때만 검토. |
| 90° 굽힘 금지 | 일반 PCB 전체에 대한 근거가 약함. 특정 빠른 에지·임피던스 구조는 별도 검토. | USB/RF는 임피던스 연속성이 우선. 불필요한 급격한 형상은 피하되 절대 금지 아님. |
| 2W 규칙 | 문서마다 W의 의미와 대상 간격이 불명확/상이. | USB pair 간격으로 사용하지 말고 90 Ω 해석으로 결정. |
| 3W 규칙 | 일부 TI 자료는 center-center=3W, edge-edge=2W로 정의. 크로스토크 경험칙. | 클록/I2S 등 병렬 aggressor 관리의 시작점; 해석/측정 보완. |
| 가드 트레이스 | 제대로 접지되지 않거나 잘못 배치되면 임피던스/공진 문제가 생길 수 있음. | 민감 마이크 경로에 무조건 두지 말고 GND 연속성·via 연결과 함께 A/B 검증. |
| AGND/DGND plane 분할 | 자료 간 시스템 조건별 판단 차이가 큼. 저디지털전류에서는 단일 plane 권고도 명확히 존재. | 우선 연속 GND + 회로 배치 분리. ES8311 제조사 원문 권고가 확인되면 조정. |
| 차동쌍 길이 일치 | 차이는 작게 할수록 좋으나, 지나친 meander는 추가 결합/불연속을 만들 수 있음. | USB PHY 허용 skew와 실제 길이/임피던스 조건에 맞춰 최소 필요량만 보정. |
| USB connector impedance와 PCB 90 Ω | 커넥터 사양의 mated impedance와 PCB 선로 목표는 다른 대상. | PCB는 PHY/USB 가이드에 맞는 90 Ω 기준, 커넥터 transition은 별도 검토. |

### 조사 한계

ES8311, IM73A135, TPD4E05U06, BQ25185 및 SK6812의 제조사 원문 레이아웃 절은 이번 조사에서 열어 대조하지 못했다. 따라서 이 부품들의 핀별 배선, 마이크 바이어스/접지, 특정 TVS 정전용량, 충전기 전류 루프 등은 해당 데이터시트 및 평가보드에 대조할 항목으로 남겼으며 수치를 추정하지 않았다. 일반 기준으로 실제 제조 stackup, USB PHY, 안테나/케이블/케이스 및 시험 결과에 맞춰 검증해야 한다.
