# 배선·제작 사양 — 사용자 지시 원문 (2026-12-18)

## 제작 사양
- 4층, 외층 1oz, 내층 0.5oz. 두께 1.6T(`docs/harness-questions-answered.md` 188줄).
- GND Pour 이격은 외곽선에서 0.3mm.
- 4층의 내층(L2·L3)은 GND Pour만 존재. 배선은 외층(L1·L4)에만 한다.

## 추가된 규칙 (사용자 말 그대로)
- return current path 확보가 최우선
- 내층을 모두 gnd pour로 두는 이유가 return current path를 최대한 짧게 확보하기 위함
- 전원 net 근처에 고속 신호 및 아날로그 신호는 최대한 멀리둔다.
- 배치해야 한다면, gnd shield via를 배치
- gnd pour는 최대한 끊기지않고 연결
- differential pair는 2w rule로 진행

## 지시
- "지금 내가 말한것 말고도 emi/emc 설계 대책을 최대한 조사해서 반영되어야 해."
- "시간이 오래걸려도 좋아. 최대한 조사하고 codex과 교차 검증까지 수행해서 근거 자료를 검토해."
- "회로만큼 중요한게 배선작업이야."

## 기존 규칙 (`rules/soft-rules.md`, 원문 `docs/harness-questions-answered.md` 214~221줄)
- PCB-S01 레이어 변경 최소화 / PCB-S03 전원 넷 폭은 소비 전류 계산 / PCB-S04 순서: 전원 → 고속 → 아날로그 → 디지털
- PCB-S06 종단 방향은 Top, 횡단 방향은 Bottom (S01보다 우선) / PCB-S10 디커플링은 작은 값부터 핀 가까이
- PCB-H02 DRC는 JLCPCB DFM / PCB-H05 GND Pour 외곽 이격 0.3mm

## 대상 보드 (interview-test)
- 원형 약 Ø55mm, 부품 150개, 4층 (L1 신호+부품 / L2 GND / L3 GND / L4 신호), 부품은 Top 실장.
- ESP32-S3-MINI-1U-N4R2 (외부 안테나 U.FL), USB-C(USB4105-GF-A) USB 2.0 D+/D- + ESD TPD4E05U06, 포고핀
- 전원: Li 배터리, 충전 BQ25185(리니어), eFuse TPS26621, LDO TLV75733P·TPS7A20·TPS7A8101 (스위칭 레귤레이터 없음)
- 오디오: 코덱 ES8311(I2S·I2C), 아날로그 MEMS 마이크 IM73A135 + OPA2320, D급 앰프 MAX98357A + 스피커
- LED SK6812MINI RGBW + 레벨 시프터 SN74LVC1T45, 로터리 엔코더, 택트 스위치
