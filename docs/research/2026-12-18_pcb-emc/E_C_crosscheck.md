# C-01~C-47 교차 검증

검토 기준: C 문서의 규칙·근거 표기를 원문과 대조했다. 판정은 주장 전체가 해당 인용에 의해 뒷받침되는지를 기준으로 한다. `부분`은 핵심 취지는 있으나 규칙의 세부값·대상·조건이 추론 또는 확대된 경우다. 부품사 데이터시트로 확인 가능한 부품 관련 사실은 공식 제조사 URL을 우선했다. 조사 대상 회로와 4층 스택업은 [00_user-rules.md](00_user-rules.md)에 기록된 것으로 이해했다.

## ① 판정별 수

| 판정 | 수 |
|---|---:|
| 일치 | 5 |
| 부분 | 38 |
| 불일치 | 4 |
| 못 엶 | 3 |
| 합계 | 47 |

## ② 규칙별 대조

| ID | 판정 | 확인한 URL·쪽 | 차이·메모 |
|---|---|---|---|
| C-01 | 부분 | [TI SLYT512](https://www.ti.com/lit/pdf/slyt512) p.5; [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) §5.1.3 | 연속 GND 및 분할 지양은 지지된다. 다만 보드 GNDA를 단일 GND에 합치라는 특정 결선은 직접 적혀 있지 않다. `GNDA—R401 0Ω—GND`도 원문 권고의 필연적 결론이 아니다. |
| C-02 | 부분 | [TI SLYT512](https://www.ti.com/lit/pdf/slyt512) p.6; [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.3 | 기능별 배치·라우팅 원칙은 지지. 각 신호를 자기 구역 안에만 제한하는 강한 문구는 과도하다. 면은 연속시키고 배선·부품을 구역화하는 맥락이다. |
| C-03 | 부분 | [ES8311 공식 데이터시트 검색](https://www.everest-semi.com/pdf/ES8311%20PB.pdf) §전형 회로 p.4; [Bryant 강의 원문 사본](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) pp.2,7 | `칩을 아날로그 장치로 취급`은 칩 배치·배선에 관한 설명이지 모든 접지핀을 바로 아래 면으로 잇거나 AGND/DGND를 한 점에서 연결하라는 명령은 아니다. 데이터시트 전형 회로의 핀 연결을 우선 봐야 한다. 공식 데이터시트의 공개 URL 접근은 시도했으나 이 검토 환경에서 원문 열람이 불안정했다. |
| C-04 | 부분 | [Bryant](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) p.6; [TI ADC3120](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) §11.1 | 클록 엣지를 늦추면 잡음이 줄 수 있고 아날로그·디지털 신호 교차를 피하라는 원칙은 확인. 이로부터 I2S·I2C·MCLK 모두 직렬 저항을 써야 한다고 일반화되진 않는다. 타이밍 여유와 부하 검토 필요. |
| C-05 | 부분 | [TI SLYT512](https://www.ti.com/lit/pdf/slyt512) p.7; [Bryant](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) p.4 | 전원 유입·변환기 전원 분리 임피던스 원칙은 확인. 그러나 코덱 AVDD/DVDD와 MAX98357A VDD를 같은 VDD_AUDIO 레일에 둘 때 가지 분기 위치·공유 임피던스 금지는 인용 원문에 직접 없다. 회로에서 D급 전류 펄스와 코덱 전원이 공유되는 문제는 실제 PDN/배선 임피던스로 별도 검토해야 한다. |
| C-06 | 일치 | [TI SLYT512](https://www.ti.com/lit/pdf/slyt512) p.5 Fig.3 | 절대 불가피한 분할일 때 한 점에서 브리지하고 모든 경계 신호를 브리지로 통과시키라는 조건을 명시한다. 단, 같은 자료가 먼저 연속면을 선호한다. |
| C-07 | 부분 | [TI ADC3120](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) §11.1; [TI TPA2005D1](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) §12.1.2 | 차동·나란한 배선은 지지된다. 마이크 출력에 L1 고정, 동일 길이, 비아 0이라는 조건은 이 자료들에서 직접 확인되지 않는다. 레이아웃 지침으로는 무난하지만 출처 값으로 표시하면 안 된다. |
| C-08 | 일치 | [Infineon IM73A135V01 공식 데이터시트](https://www.infineon.com/assets/row/public/documents/30/49/infineon-im73a135-datasheet-en.pdf) p.8 표 6 | Ca/Cb와 Cd 최대 100pF, Rp/Rn 최소 25kΩ가 표에 있다. 단, 출력 부하 규격은 마이크 출력 조건이며 보드 전체의 모든 노드에 적용되는 일반 규칙은 아니다. |
| C-09 | 일치 | [Infineon IM73A135V01](https://www.infineon.com/assets/row/public/documents/30/49/infineon-im73a135-datasheet-en.pdf) p.8 표 6 | 100nF 바이패스를 VDD 핀 가까이에 두라는 주석이 명시돼 있다. |
| C-10 | 부분 | [TI OPA2320 공식 데이터시트](https://www.ti.com/lit/ds/symlink/opa2320.pdf) Fig.49 p.28; [TI TPA2005D1](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) §12.1.1 | 입력을 전원선에서 멀리 두고 고임피던스 노드를 짧게 하라는 취지는 맞다. OPA2320 도면의 레이아웃 권고를 해당 회로의 모든 입력 관련 부품 위치까지 구체화한 부분은 설계 적용 판단이다. |
| C-11 | 부분 | ES8311 공식 데이터시트 §전형 회로 p.4; [TI ADC3120](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) §11.1 | 가까운 캡 배치와 TI의 VREF/MICBIAS 캡 접지 직결은 원문에 있다. 이를 ES8311 기준전압·VMID·결합캡 전체에 동일 적용하는 것은 해당 칩 핀별 데이터시트 회로로 확인해야 한다. |
| C-12 | 부분 | [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.4.1; OPA2320 Fig.49 | 평행 구간에서 크로스토크가 커지는 물리 원칙은 지지. 나열한 모든 잡음원과 모든 아날로그 넷 간 평행 배선을 금지하는 것은 설계자 확장이다. 본문도 거리 수치 출처 없음으로 적절히 한정한다. |
| C-13 | 부분 | [TI SLYT512](https://www.ti.com/lit/pdf/slyt512) p.6; [TI ADC3120](https://www.ti.com/lit/ds/symlink/tlv320adc3120.pdf) §11.1 | 모든 층에서 구역별 라우팅하라는 SLYT512와 교차 금지 문구는 있다. 하지만 아날로그 구역 아래 L4 전체를 디지털 배선 금지로 정의하려면 실제 구역 경계·리턴 경로를 제시해야 한다. |
| C-14 | 부분 | [ADI MAX98357A 공식 데이터시트](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) §Power-Supply Input p.33; [TI TPA2005D1](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) §11.1 | MAX98357A의 0.1µF+10µF는 확인되나 2mm 수치는 동급의 다른 앰프 TPA2005D1 값이다. MAX98357A 요구사항처럼 쓰면 출처 혼합이다. 2mm는 목표값으로 표시한 점은 타당. |
| C-15 | 부분 | [ADI MAX98357A](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) p.33; [TI TPA2005D1](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) §12.1.2 | 넓고 저저항인 출력 트레이스는 MAX 데이터시트에 있다. 0.7mm는 TPA2005D1의 다른 부품 권고다. 짧게·두 선을 나란히는 회로 적용 원칙으로는 합리적이나 MAX 원문 수치가 아니다. |
| C-16 | 불일치 | [TI TPA2005D1](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) §9.3.3.6; [ADI MAX98357A](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) p.28 Fig.14 | TI 자료는 해당 TPA2005D1 설계에서 100mm 이하 선에 필터 없이 FCC/CE 요건 충족 사례를 말한다. 이걸 다른 칩 MAX98357A와 완제품의 보편 기준으로 옮기면 안 된다. Maxim 그래프는 12in 조건의 측정 예이며 통과를 입증하지 않는다. |
| C-17 | 부분 | [TI SLOA339](https://www.ti.com/lit/pdf/sloa339) §§1.1,2.1,2.3; [TI TPA2005D1](https://www.ti.com/lit/ds/symlink/tpa2005d1.pdf) §9.3.3.6 | 1.5MHz 초과는 특정 TAS27x 사후 필터 피드백 설계 조건이다. 출력 직접 캡 한도·비드 선택도 토폴로지 의존. 모든 MAX98357A 필터 설계의 보편 처방처럼 단정하면 부분 불일치. |
| C-18 | 부분 | [TI SLOA339](https://www.ti.com/lit/pdf/sloa339) 초록; [Espressif PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) RF 절 | 긴 스피커 배선의 EMI와 안테나를 고주파 부품에서 떼라는 지침은 확인. 스피커선 아래 GND를 끊지 말라는 해당 문구는 인용된 출처에서 확인되지 않음. |
| C-19 | 부분 | [ADI MAX98357A](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) p.33 | 주변 신호선의 Top/Bottom ground fill 문구는 데이터시트에 있다. 적용은 보드의 리턴·클리어런스에 의존하므로 규칙에 `논란 있음` 표기는 적절. |
| C-20 | 부분 | [Espressif MINI-1/1U 공식 데이터시트 v1.7](https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf) §11 Fig.11-1, 11-2; [PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) | -1U는 외부 안테나 커넥터 모듈이므로 내장 PCB 안테나의 keepout을 그대로 적용하지 않는 취지는 맞다. 다만 Fig.11-2에 안테나 면 표기가 없다는 사실만으로 모듈 주변 RF/기구 keepout이 불필요하다고 증명되진 않는다. L1 채움 여부는 실물 랜드패턴·제조사 레퍼런스 확인 필요. |
| C-21 | 부분 | [Espressif MINI-1/1U 공식 데이터시트](https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf) §§9,11; [PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) | 모듈 데이터시트는 EPAD 납땜이 필수는 아니며 열 성능에 도움, 페이스트 주의를 말한다. 칩 직접 설계의 9개 이상 GND 비아를 모듈 EPAD 요구사항으로 쓰면 안 된다. 모듈 패드의 인접 비아는 설계 판단. |
| C-22 | 부분 | [Espressif PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) Interference Sources; [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.3 | Espressif의 USB/UART를 안테나에서 멀리하라는 원문은 확인. 스피커·LED까지 직접 열거하지 않는다. |
| C-23 | 부분 | [Espressif schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) RF; [Espressif MINI-1/1U 데이터시트](https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf) §12 | 안테나 ESD 소자 권고는 문서에 있다. 사용자 접촉 여부·외부 안테나 구성에 따른 적용은 추가 판단이다. HBM/CDM 수치는 모듈 부품 정격이지 시스템 IEC ESD 성능이 아니다. |
| C-24 | 부분 | [Altium Via Stitching](https://altium.com/documentation/altium-nexus/via-stitching-via-shielding-pcb); [Espressif PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) | λ/20는 Altium의 2차 인용 권고이며 Espressif는 촘촘한 비아만 말하고 간격 수치를 주지 않는다. 2.4GHz 자유공간 λ/20≈6.25mm, εr=4.3 균질 매질 가정 λ/20≈3.0mm는 작성자 계산이지 출처값이 아니다. 실제 유효 유전율·전파모드에 따라 달라짐. |
| C-25 | 부분 | [TI SPRABT8A](https://www.ti.com/lit/pdf/sprabt8) §3; [TI TPDxE05U06](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf) §6.3.1 | IEC 레벨 4 시험 수치와 부품 정격은 확인되나, SPRABT8은 USB 지침이지 모든 사용자 접촉 외부 단자에 시스템 ESD 보호 소자를 의무화하는 일반 규격 문서가 아니다. 손 닿는 모든 경로에 TVS/RC가 필요하다는 문장은 과도하게 넓다. |
| C-26 | 부분 | [TI SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) §§2.1–2.2; [TPD4E05U06](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf) §7.4.1 | TVS를 커넥터 가까이, 보호되지 않은 회로를 ESD 소스와 TVS 사이에 라우팅하지 말라는 원문 확인. 모든 스텁·비아 금지는 보드 레이아웃 권고를 확대. 0.25nH→약 10V는 이 두 근거 문구가 아니라 별도 가정의 L·di/dt 곱이다. |
| C-27 | 부분 | [TI SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) §2.4; [Würth ANP024](https://www.we-online.com/components/media/o109031v410%20ANP024d_The%20USB%20Interface%20from%20EMC%20Point%20of%20View.pdf) p.11 | TI는 TVS GND를 면에 연결하고 바로 인접 비아를 두는 원칙을 지지한다. `여러 개`, L2·L3 모두, 크게는 설계 확장. Würth의 1cm≈6–10nH는 일반 근사이며 특정 형상·리턴 조건의 법칙이 아니다. 8kV 0.25nH→10V는 출처값이 아님: 10V/0.25nH=40A/ns를 가정한 유도값이며 파형·전류 분담에 따라 변한다. |
| C-28 | 부분 | [TI SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) §2.2; [TPD4E05U06](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf) §7.4.1 | 보호되지 않은 배선을 ESD 소스–TVS 사이에서 피하라는 원문 확인. 큰 반경·짧은 경로 권고와 45° 제한 전체를 이 인용들이 모두 요구하는 것은 아니다. |
| C-29 | 일치 | [TI SLAA530B](https://www.ti.com/lit/an/slaa530) §2.2; [LearnEMC PCB Layout](https://learnemc.com/pcb-layout) | 고립 구리 섬이 잡음·아크를 유발할 수 있어 만들지 말라는 TI 문구가 주장과 맞는다. |
| C-30 | 부분 | [TI SPRABT8A](https://www.ti.com/lit/pdf/sprabt8) §§2.4,3; [USB-IF Type-C R2.0](https://usb.org/document-library/usb-type-cr-cable-and-connector-specification-release-20) §§3.4.1,3.10.1 | TI는 작은 섀시 GND plane 직접 연결 및 셸–GND 결선을 함께 제시하지만, 셸–보드 GND 사이 비드도 조건부 대안으로 든다. USB-C 플러그 내부 셸-GND 연결 조건을 보드 쪽 직결 의무로 확대할 수 없다. 다중 비아·연속면은 별도 레이아웃 판단. |
| C-31 | 부분 | [Espressif PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) USB; [TI SPRAAR7J](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) §3.2; [TI SPRABT8A](https://www.ti.com/lit/pdf/sprabt8) §2.5 | Espressif의 90Ω±10%와 TI 고속 신호 TP 주의는 확인. 스텁 0·비아 ≤4는 AM335x 표의 인터페이스별 값이며 ESP32-S3 USB에 그대로 적용할 수 없다. ESD/CMC 순서는 정확한 부품 토폴로지 검토 필요. |
| C-32 | 부분 | [Würth ANP024](https://www.we-online.com/components/media/o109031v410%20ANP024d_The%20USB%20Interface%20from%20EMC%20Point%20of%20View.pdf) p.11; [Espressif checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) | 케이블 차폐·하우징으로 짧은 접지 경로 원칙은 확인되나, VBUS 입력캡을 USB-C 셸과 같은 지점에 반드시 접지한다는 직접 근거는 약하다. 필터 입출력 분리는 일반 필터 배치 원칙. |
| C-33 | 부분 | [TI SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) §2.1; [TI SLAA530B](https://www.ti.com/lit/an/slaa530) §2.3.1 | ESD 소자를 스트레스 지점 가까이 두라는 근거 확인. 사용자 접점과 주 보드 J2 사이 실제 위치는 제품의 FPC·포고 구조에 따라 결정된다. |
| C-34 | 부분 | [LearnEMC PCB Layout](https://learnemc.com/pcb-layout); [TI SLAA530B](https://www.ti.com/lit/an/slaa530) §2.2; [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.4.1 | 커넥터를 가장자리·모서리에 모으고 민감선은 가장자리에서 피하라는 자료가 있다. 이를 모든 보드의 최적 배치로 절대화할 수는 없고, `가능하면` 조건을 유지해야 한다. |
| C-35 | 부분 | [TI SLAA530B](https://www.ti.com/lit/an/slaa530) §2.3.1; [Espressif checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) Touch | 직렬 저항의 간접 ESD 완화 및 직접 방전 시 TVS 보강은 확인. Espressif의 470Ω~2kΩ는 터치 전극용이며 엔코더·버튼 수치로 전용할 근거가 아니다. 금속 프레임 다중 GND 비아도 별도 설계 적용. |
| C-36 | 부분 | [TI SLVA680A](https://www.ti.com/lit/an/slva680/slva680.pdf) §2.4; [TI SLAA530B](https://www.ti.com/lit/an/slaa530) §2.2 | 짧고 낮은 임피던스의 다중 접지 경로 및 GND면 연속은 지지된다. 비아를 크게 하라는 권고는 제조·패키지 제약에 따라야 하며 단순히 크게 할수록 좋다는 뜻은 아니다. |
| C-37 | 못 엶 | SK6812 공식 데이터시트는 프로젝트 로컬 PDF로 제시됐으나 이 워크트리에는 파일 없음. [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) §5.1.2 | LED별 디커플링이 필요하다는 주장 출처를 공식 OPSCO PDF로 직접 열지 못했다. ST MCU의 근접 디커플링 원칙은 SK6812 개별 캡 의무의 직접 근거가 아니다. |
| C-38 | 못 엶 | SK6812 공식 데이터시트 로컬 PDF(미확인); [Bryant](https://www.hit.bme.hu/~papay/edu/Acrobat/GndADCs.pdf) p.6 | 약 500Ω 직렬저항 도면 표기는 제조사 PDF 확인 전 검증 불가. 구동단 배치·짧게 배선하는 부분도 LED 제조사 원문과 실제 회로 토폴로지로 확인해야 한다. |
| C-39 | 못 엶 | [TI SN74LVC1T45 데이터시트](https://www.ti.com/lit/ds/symlink/sn74lvc1t45.pdf) §8.4.1 | 로컬 PDF로 적힌 근거 파일이 워크트리에 없고 공식 PDF를 이번 열람에서 확인하지 못했다. `짧은 trace` 문구가 바이패스 캡을 핀 옆에 놓으라는 근거인지는 인용만으로 성립하지 않는다. |
| C-40 | 일치 | [Espressif schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) Chip power-up/reset, Strapping pins | 10kΩ/1µF CHIP_PU RC, 짧은 CHIP_PU 배선, GPIO0에 고용량 캡 금지 원문 확인. TP 무가지·노이즈선/가장자리 회피는 추가 라우팅 판단이다. |
| C-41 | 부분 | [Espressif schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) UART; [PCB 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) UART | TX 직렬 499Ω 및 고조파 억제, UART 주변 접지 구리·비아 원문 확인. `TP 배선도 짧게`는 별도 일반 설계 적용이다. |
| C-42 | 부분 | [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.3; [TI SPRAAR7J](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) §3.2 | 발진기 주변을 아날로그·저속·커넥터에서 떼라는 원칙 확인. MINI-1U 모듈 내부 수정 발진기와 별개인 보드 I2S MCLK/BCLK에 직접 적용하는 부분은 설계자 유추. |
| C-43 | 부분 | [TI SPRAAR7J](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) §3.2; [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.4.2 | 고속 차동선 테스트 포인트 금지는 명확. 1/50 파장 임계는 문서가 특정 소비자 제품/2층 조건에서 논의한 길이 규칙이며 모든 TP 가지의 스텁 한계로 직접 등치할 수 없다. |
| C-44 | 부분 | [Hubing/LearnEMC 자료](https://r6.ieee.org/scv-emcs/wp-content/uploads/sites/111/022019ToddHubing.pdf) p.3; [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) §5.1.7 | 목록 항목은 실제 체크리스트의 종합·요약이다. 해당 항목 모두가 한 자료의 완전한 원문 실패 원인 목록인 것은 아니다. 근거 강도는 `강함`보다 요약·설계 점검 수준. |
| C-45 | 부분 | [Hubing/LearnEMC](https://r6.ieee.org/scv-emcs/wp-content/uploads/sites/111/022019ToddHubing.pdf) p.15; [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.5 | 금속 없는 장치, 외부 케이블/도체를 통한 방사와 필터링 조언의 맥락은 확인. 보드에서 나가는 모든 도체를 무조건 RF적으로 GND에 묶으라는 보편 처방은 아니다. 신호·전원·차폐 별로 종단 방식이 다르다. |
| C-46 | 부분 | [Ezurio 모듈 인증 가이드](https://www.ezurio.com/resources/white-papers/fcc-guidance-on-transmitter-modules) FCC Part 15B; FCC KDB 996369 D04 원문은 접근 거부 | Ezurio 2차 안내의 호스트 비의도 방사 책임 주장은 확인 대상이나 법규 요구를 제품·인증 유형별로 따져야 한다. KDB 원문은 못 열었으므로 결론 보강에 사용하지 않았다. `시험은 별도로 필요`는 사안에 따라 다소 단정적. |
| C-47 | 부분 | [TI SZZA009](https://www.ti.com/lit/an/szza009/szza009.pdf) §2.5.1; [ST AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf) §5.1.7 | 허용 가능한 범위에서 느린 엣지를 쓰고 긴 병렬 라우팅을 피하라는 원칙 확인. 모든 고속 신호가 직렬저항을 필요로 한다는 뜻은 아니다. |

## ③ 독립 검토 (a)~(g)

### (a) ES8311 AGND/DGND와 현재 GNDA/R401 연결

ES8311 데이터시트의 “아날로그 장치처럼 취급”은 배치·라우팅 범주의 말이지 핀 접지 연결법 전체를 대체하지 않는다. Rev 7.0 전형 회로에서 AGND와 DGND, EPAD가 어떤 net에 연결되는지 해당 그림을 직접 확인해야 한다. 이번 환경에는 그 로컬 PDF가 없어 핀별 전형 회로를 확정 판정하지 않는다. 따라서 C-03의 `모든 접지핀을 칩 아래 면에 직결`도 인용만으로 확정되지 않는다.

현재 설명의 회로는 코덱 AGND/DGND/PGND, 마이크, OPA가 GNDA에 있고 R401 하나를 통해 GND에 연결된다. 반면 사용자 스택업은 L2/L3 연속 GND면이다. GNDA net의 구리 pour가 실제로 어느 층에 있는지, 핀 패드와 L2/L3 GND가 비아로 직접 연결되는지, R401이 실제 접지 경로를 유일하게 끊는지 확인하지 않고 `단일 GND 권고대로 됐다`고 말할 수 없다. 후자라면 로컬 아날로그 회로의 리턴이 R401/그 주변 패턴에 병목화될 수 있고, L2/L3의 기준면 연속성도 회로도 넷명만으로 보장되지 않는다. 이 PCB는 분할 GND가 불가피하다는 증거가 없다면 AGND·DGND를 네트 분리한 채 0Ω 한 점으로만 잇는 방식을 채택하기보다 연속 GND면에 접속하고 구역 배치·리턴 경로를 관리하는 편이 TI/ST 인용과 더 잘 맞는다. 하지만 최종 결정은 실제 PCB zone·비아 연결을 봐야 한다.

### (b) VDD_AUDIO 공유: ES8311 AVDD/DVDD와 MAX98357A VDD

공유 전원레일 자체가 금지된다는 인용은 없다. 문제는 D급 출력 스위칭 전류가 MAX98357A 전원 루프와 공통 배선/출력 임피던스를 타고 코덱 AVDD/DVDD에 유입되는 정도다. “가지 분리”는 회로 토폴로지·레이아웃 판단이지 cited rule의 직접 수치가 아니다. 각 IC에서 로컬 바이패스, 전원·GND 고전류 루프 축소, 별도 분기/비드/저항 필요 여부를 전원 임피던스와 부하·측정으로 정해야 한다. 코덱 AVDD/DVDD를 서로 분리할지 또한 데이터시트의 핀별 권장회로를 우선한다. 같은 LDO 출력이라는 이유만으로 곧바로 문제 또는 안전을 단정하지 않는다.

### (c) ESD 인덕턴스: 0.25nH → 10V

이 값은 부품사 보증 규격이 아니라 `V=L·di/dt` 계산이다. 0.25nH에 10V가 대응하려면 di/dt=40A/ns가 필요하다. 문서의 약 4×10¹⁰A/s를 대입하면 산술은 맞다. 그러나 “8kV 접촉 방전이면 늘 이 di/dt”라고 고정할 수 없다. 실제 파형, 케이블/방전 네트워크, 전류 경로, mutual inductance, TVS 동작과 리턴 형상에 따라 달라진다. Würth의 1cm≈6–10nH도 경험적 형상 근사이지 보편 상수는 아니다. 수치의 조건을 표기하고 신뢰도 `강함`은 낮춰야 한다.

### (d) 마이크 부하 100pF, 25kΩ

Infineon IM73A135V01 공식 데이터시트 표 6 p.8에서 Cload(Ca,Cb)≤100pF, Cd≤100pF, Rp/Rn≥25kΩ를 확인했다. 따라서 숫자는 정확하다. 다만 이는 지정된 마이크 차동 출력 등가회로의 각 부하 항목이다. 실제 회로의 버퍼 입력, 배선, 필터캡을 단순 합산해 “출력 전체 100pF 이하”로 쓰기보다 데이터시트 그림의 Ca/Cb/Cd 정의와 연결 위치를 맞춰야 한다. C-08의 요약은 유용하지만 조건을 생략했다.

### (e) EN RC와 IO0

Espressif 공식 체크리스트는 CHIP_PU RC 10kΩ/1µF와 CHIP_PU 짧은 배선, GPIO0에 큰 커패시터를 추가하지 말라는 구절을 직접 제시한다. 다만 이는 ESP32-S3 칩 기준 레퍼런스다. ESP32-S3-MINI-1U 적용 시 모듈 핀 연결과 권장 회로를 교차 확인해야 한다. 긴 배선·가장자리 회피·TP 무가지 등은 체크리스트 문구가 아니라 보드 EMC 일반 적용이다. 이를 원문 직접 요구와 분리 표기할 것.

### (f) 필터리스 D급 선 길이 100mm

100mm는 TI TPA2005D1 데이터시트의 특정 회로/시험 조건(차폐 없는 스피커 트레이스 와이어)에서 보고된 결과다. MAX98357A에 대한 정격 또는 모든 출력 전력·케이블·기구에 적용되는 한계가 아니다. MAX98357A의 12in 그래프도 통과 선언이 아니다. C-16의 헤드라인은 이 조건을 다른 앰프에 옮겨 오해시킬 수 있으므로 “TPA2005D1에서 보고된 참고 결과, MAX98357A는 별도 방사시험 필요”로 고쳐 써야 할 성격이다. 비드+캡 구성 역시 해당 앰프 데이터시트/필터 부하 안정성에 맞춰야 한다.

### (g) USB-C 셸 접지

TI USB 레이아웃 문서는 셸을 작은 섀시 GND plane에 직접 단락시키는 예와 셸–GND 비드를 선택하는 예를 함께 든다. USB-C 케이블 규격의 플러그 내부 shield-GND 결선은 케이블/플러그 요구사항이지 보드에서 셸을 반드시 DC 직결하라는 요구가 아니다. 보드가 비금속 섀시·배터리 장치라면 셸을 보드 GND에 RF로 낮은 임피던스로 결합하는 게 현실적인 기본 후보지만, 직결/비드/RC 선택은 케이블 실드 전류 경로와 방사·ESD 시험 결과로 결정해야 한다. 근거 없는 1MΩ∥C 안은 근거 자료가 확인될 때까지 채택 근거로 삼지 않는 것이 맞다.

## ④ 출처값과 유도값, 신뢰도 이견

- **출처에 직접 있는 값:** IM73A135V01의 100pF·25kΩ 및 100nF(p.8); MAX98357A의 0.1µF·10µF(p.33); Espressif CHIP_PU 10kΩ/1µF 및 GPIO0 고용량 캡 금지; TPDxE05U06 IEC ±12kV 접촉/±15kV 공기 방전; Espressif USB 90Ω±10%; TPA2005D1의 2mm 및 100mm 조건부 사례.
- **다른 부품에서 가져온 값:** C-14 2mm는 MAX98357A가 아니라 TPA2005D1 권고. C-15 0.7mm도 TPA2005D1 배선값. C-16 100mm도 TPA2005D1 사례이므로 MAX98357A 규칙으로 전용 불가. C-35 터치용 직렬저항 범위를 엔코더에 적용하는 것은 유추.
- **계산/설계자 설정:** C-24 파장/20의 약 3mm는 εr≈4.3 가정의 계산값이며 재료·층 위치·유효 유전율에 좌우된다. 4.8GHz에서 약 1.5mm도 같은 계산. C-26/27의 0.25nH→10V는 L·di/dt로부터 나온 추정이며, 8kV만으로 유도되는 고정값이 아니다. C-27 반경 1mm·비아 2개, C-14 2mm 목표 등도 검증 가능한 설계 목표와 부품사 요구값을 구별해야 한다.
- **신뢰도 과대:** C-25의 “모든 접촉 단자 시스템 ESD 보호”와 C-26~28의 모든 배선·비아 절대 금지는 인용보다 강하다. C-03의 모든 접지핀 공통면 연결, C-05의 D급/코덱 가지 분리, C-20의 안테나 keepout 불필요, C-30 셸 직결 기본은 원문이 그대로 정한 의무가 아니다. C-44·C-45는 요약/시스템 판단이라 `강함`으로 표시할 성격이 아니다.
- **신뢰도 부족/한정이 적절:** C-24가 수치를 작성자 계산이라고 밝힌 점, C-16이 100mm를 TI 타 부품 조건으로 제한한 점은 적절하지만 최종 규칙 제목에도 조건을 드러내야 한다. C-19의 논란 표시, C-20의 텍스트 추출 한계도 적절한 주의다.

## ⑤ 못 연 자료

- 프로젝트 로컬 PDF 경로는 이 작업 워크트리에 존재하지 않아 열지 못했다: ES8311 Rev 7.0 사본, OPA2320 로컬 사본, MAX98357A 로컬 사본, ESP32-S3-MINI-1U 로컬 사본, TPD4E05U06 로컬 사본, SK6812MINI-RGBW 로컬 사본, SN74LVC1T45 로컬 사본, USB-IF Type-C R2.0 로컬 사본. 이 중 ES8311, OPA2320, MAX98357A, ESP32-S3-MINI-1U, TPD4E05U06는 표에서 제조사 공식 공개 URL 또는 공식 가이드로 가능한 범위를 별도 확인했다. **SK6812와 SN74LVC1T45의 주장 세부는 공식 원문 검증이 남아 있다.**
- Infineon IM73A135V01은 제조사 공식 PDF를 열어 표 6 p.8까지 확인했다.
- Espressif PCB Layout과 Schematic Checklist는 공식 HTML을 직접 열어 해당 절의 문구를 확인했다.
- FCC KDB 996369 D04 원문은 C 문서에도 기재된 대로 접속 거부(403)로 못 열었다. C-46 판정에 이를 근거로 사용하지 않았다.
- ES8311 공식 배포 링크 열람이 안정적으로 되지 않아 전형 회로의 접지핀별 결선을 이 검토에서 확정하지 않았다. 대체 강의자료 사본은 데이터시트 원문을 대체하는 직접 근거가 아니다.

