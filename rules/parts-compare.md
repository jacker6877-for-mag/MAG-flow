# 부품 비교표 항목 (PART-K) — v3 2026-12-03 (사용자 피드백: 영어 원문 용어·쪽 링크)

> 부품 검증 에이전트(parts)가 핵심 부품 승인 카드 전에 만드는 비교표(`02-PCB/05-Datasheet/compare_<req_id>.html`)의 항목.
> 설계: `docs/superpowers/specs/2026-12-01-parts-verifier-design.md` 18장. 사용자가 고친다.
> 아래 YAML 블록은 `scripts/ds_figure.py`가 읽어 **필수 항목 누락**을 검사한다. 항목을 고칠 때 블록도 같이 고친다.

## 규칙
- 값은 **데이터시트에 쓰인 그대로** — 단위·typ/max/min·시험 조건을 함께. 변환·반올림 금지. 칸마다 쪽과 원문 문구(`quote`).
- 표 안의 모든 글(항목 이름·`value`·`cond`·`loc`)은 **데이터시트의 영어 원문 용어 그대로**. 번역·해설하지 않는다. 검토 의견은 `review.note`에.
- 치수는 mm로 쓴다. 데이터시트에 mm 열이 있으면 그 값(inch 열은 쓰지 않는다). inch만 있으면 원문 inch를 `inch` 필드에 남기고 ×25.4로 환산한 mm를 쓴다(승인 문서에 "3.48 mm (원문 .137 in)").
- 글자가 아니라 도면 그림 안에만 있는 치수는 `figure`(그림 조각) 칸으로 쓴다. Claude와 Codex가 조각에서 각자 읽어 값이 같아야 통과한다. 승인 문서에는 값 옆에 조각을 붙인다.
- 기구와 맞물리는 부품(`interface: true` 그룹, mech.* 요청)의 `pkg_l`·`pkg_w`·`pkg_h`는 데이터시트 값이 반드시 있어야 한다(unresolved 불가).
- 분류(`part_class`)가 다른 부품은 한 표에 묶지 않는다: 분류마다 따로 문서(`compare_<req_id>_<part_class>.html`).
- 커넥터(`Connector`)는 중분류(`subclass`: USB-C, Pogo, BatteryJST, PinHeader, PinSocket, FPC, Other)마다 따로: 폴더 `compare_Connector-<subclass>/`, 문서 `compare_<req_id>_Connector-<subclass>.html`, compare.yaml에 `part_class: Connector`·`subclass`. 항목은 공통 + 아래 `subclasses`.
- 조합(pair: 스피커+앰프, 로터리 엔코더+택트 스위치)은 각 부품의 분류 그룹에 더해 조합 그룹 `compare_Pair-<pair id>/`(문서 `compare_<req_id>_Pair-<pair id>.html`)를 만든다. compare.yaml: `part_class: Pair`, `pair: true`, `pair_kind: speaker_amp|encoder_switch`, `parts: [{mpn: <pair id>}]`(열 = 조합 id), `members: [{mpn, pdf}]`(조합 부품 데이터시트; pdf 필수). 조합 그룹은 `considered`·`recommend`를 생략한다(verify가 검사하지 않음). 칸마다 `mpn: <members 중 출처 부품>`과 쪽·원문(`quote`)을 쓴다. `calc: review` 항목(매칭 판정)은 행으로 쓰지 않고 `review.note`에 계산 근거와 판정을 적는다(승인 문서에 그대로 보임).
- 데이터시트를 못 찾으면 제조사 공식 사이트에서 부품을 검색해 데이터시트를 찾는다. 공식 사이트에 없으면 Digikey·Mouser에서 부품명으로 검색해 받는다(PART-S02, `copy_url`). 그래도 없으면 그 부품은 검토 목록에서 빼고 다른 부품을 찾는다(검토한 부품은 모두 공식 데이터시트 URL이 있어야 한다).
- 쪽 번호 링크는 로컬 데이터시트 PDF(05-Datasheet 확정 사본 우선)의 그 쪽(`file:///…#page=N`)이다. 옆에 공식 URL의 그 쪽 `web` 링크도 붙는다(폰용).
- 그래프에서 읽은 값은 "그래프" 표시. 표에 값이 없으면 `unresolved`(추측 금지).
- `calc:` 항목(단가)은 에이전트가 쓰지 않는다. 스크립트가 계산한다. 양산 단가는 100개 기준(`quantity.prod: 100`).
- `with:` 항목은 그 그림 행 안에 합쳐 보인다(패키지 크기 + 도면, 외부 부품 + 전형 회로).
- 표 형식: 최상단에 최종 추천 부품(`recommend`), 조건은 영어 표, 검토한 부품은 3~5개(부품명·제조사·사유).
  숫자는 `값 단위 (typ)`, min·max만 있으면 `min~max 단위`. Codex와 값이 다른 칸만 '불일치' 표시하고 사유는 문서 맨 아래.
  `brief: true` 그림 행에 합친 항목은 값만 보인다(조건·쪽 생략).
- **배터리**(`Battery`): 계산 행 `fits_envelope`·`required_mah`·`capacity_margin`(`calc: battery`)은 에이전트가 쓰지 않고 스크립트가 계산한다(데이터시트 칸 아님, HTML에 식과 입력값이 보인다). 입력은 compare.yaml `conditions`: `battery_envelope_mm: [L, W, H]`(기구 요청), `runtime_h`, `avg_current_ma`(spec·요청). `required_mah = runtime_h × avg_current_ma / discharge_margin`(아래 BAT01), `fits_envelope` = `pkg_l·pkg_w·pkg_h`(데이터시트 max, 없으면 typ/value)가 각각 envelope 이하(L·W는 두 방향 모두 시험), `capacity_margin = capacity_mah − required_mah`. envelope가 없으면 Battery 그룹은 승인 카드를 못 낸다(`blocked`). runtime·전류가 없으면 `required_mah`는 unresolved + HTML 경고(카드는 거부 안 함).
- **PART-K-BAT01 방전 여유 계수** (L2 Soft, 사용자 조정 가능): 필요 용량 계산식의 `discharge_margin`. 값은 아래 YAML `battery.discharge_margin`에만 둔다(코드에 상수 없음). 사유: 배터리를 완전 방전까지 쓰지 않고 정격 용량의 80%만 쓸 수 있다고 보는 보수적 가정(노화·저온·컷오프 전압 여유).
- 에이전트는 조건상 중요한 항목을 더할 수 있다(`extra`). 표에 없는 분류는 공통 항목 + 에이전트가 정한 항목을 쓰고 결과에 `proposed_items`로 제안한다.

## 항목

```yaml
common:            # 모든 분류
  - {id: manufacturer, label: "Manufacturer"}
  - {id: order_mpn, label: "Ordering Part Number"}
  - {id: package, label: "Package"}
  - {id: pkg_l, label: Length}       # 몸체 길이, 도면 min/max (mm)
  - {id: pkg_w, label: "Width"}            # 리드 끝 사이
  - {id: pkg_h, label: Height}
  - {id: abs_max, label: "Absolute Maximum Ratings"}
  - {id: ext_parts, label: "External Components"}
  - {id: fig_typical, label: "Typical Application", figure: true, with: [ext_parts]}
  - {id: fig_pinout, label: "Pin Configuration", figure: true}
  - {id: fig_package, label: "Package Outline (mm)", figure: true, with: [package, pkg_l, pkg_w, pkg_h], brief: true}
  - {id: price, label: "Unit Price", calc: parts_cost}
  - {id: stock, label: "Stock"}
classes:
  LDO:
    - {id: iq, label: "Quiescent Current (IQ)"}
    - {id: ishdn, label: "Shutdown Current"}
    - {id: iout_max, label: "Output Current"}
    - {id: ilim, label: "Current Limit"}
    - {id: vdo, label: "Dropout Voltage"}
    - {id: vin_range, label: "Input Voltage Range"}
    - {id: psrr, label: "PSRR"}
    - {id: noise, label: "Output Noise"}
  Buck: &switcher
    - {id: vin_range, label: "Input Voltage Range"}
    - {id: iout_max, label: "Output Current"}
    - {id: iq, label: "Quiescent Current (IQ, non-switching)"}
    - {id: ishdn, label: "Shutdown Current"}
    - {id: fsw, label: "Switching Frequency"}
    - {id: eff_typ, label: "Efficiency"}
    - {id: eff_light, label: "Light-Load Efficiency (PFM/PSM)"}
    - {id: inductor, label: "Recommended Inductor"}
    - {id: ilim, label: "Switch Current Limit"}
    - {id: theta_ja, label: "θJA"}
  Boost: *switcher
  BuckBoost: *switcher
  Charger:
    - {id: vin_range, label: "Input Voltage Range"}
    - {id: ichg, label: "Charge Current"}
    - {id: vreg, label: "Charge Voltage (VREG)"}
    - {id: iterm, label: "Termination Current"}
    - {id: ibat_leak, label: "Battery Leakage Current"}
    - {id: thermal_reg, label: "Thermal Regulation / NTC"}
    - {id: power_path, label: "Power Path"}
    - {id: theta_ja, label: "θJA"}
  MOSFET:
    - {id: vds, label: "VDS"}
    - {id: vgs, label: "VGS"}
    - {id: rds_on, label: "RDS(on)"}
    - {id: vgs_th, label: VGS(th)}
    - {id: id_max, label: "ID"}
    - {id: qg, label: Qg}
    - {id: theta_ja, label: "θJA"}
  Diode:
    - {id: vrrm, label: VRRM}
    - {id: if_avg, label: IF(AV)}
    - {id: vf, label: "VF"}
    - {id: ir, label: "IR"}
    - {id: theta_ja, label: "θJA"}
  TVS:
    - {id: vrwm, label: VRWM}
    - {id: vbr, label: VBR}
    - {id: vc, label: "VC"}
    - {id: cj, label: "Junction Capacitance"}
    - {id: esd, label: "ESD (IEC 61000-4-2)"}
  Battery:
    - {id: capacity_mah, label: "Capacity"}
    - {id: nominal_v, label: "Nominal Voltage"}
    - {id: max_discharge, label: "Maximum Discharge Current"}
    - {id: fits_envelope, label: "Fits Envelope (computed)", calc: battery}
    - {id: required_mah, label: "Required Capacity (computed)", calc: battery}
    - {id: capacity_margin, label: "Capacity Margin (computed)", calc: battery}
  AudioAmp:
    - {id: vdd_range, label: "Supply Voltage Range"}
    - {id: pout, label: "Output Power"}
    - {id: thdn, label: THD+N}
    - {id: eff, label: "Efficiency"}
    - {id: iq, label: "Quiescent Current"}
    - {id: ishdn, label: "Shutdown Current"}
    - {id: snr, label: SNR}
    - {id: interface, label: "Input Interface"}
    - {id: gain, label: "Gain"}
battery:           # PART-K-BAT01 (L2 Soft, 사용자 조정 가능)
  discharge_margin: 0.8
subclasses:        # Connector 중분류별 추가 항목 (공통 + classes.Connector 없음)
  USB-C:
    - {id: usb_spec, label: "USB Version / Type"}
    - {id: current_rating, label: "Current Rating"}
    - {id: mount, label: "Mounting Type"}
  Pogo:
    - {id: pogo_pitch, label: "Pitch"}
    - {id: stroke, label: "Stroke / Working Height"}
    - {id: current_rating, label: "Current Rating"}
  BatteryJST:
    - {id: series, label: "Series / Pitch"}
    - {id: current_rating, label: "Current Rating"}
    - {id: mate, label: "Mating Housing"}
  PinHeader:
    - {id: pin_pitch, label: "Pitch"}
    - {id: pin_count, label: "Number of Positions"}
    - {id: current_rating, label: "Current Rating"}
  PinSocket:
    - {id: pin_pitch, label: "Pitch"}
    - {id: pin_count, label: "Number of Positions"}
    - {id: current_rating, label: "Current Rating"}
  FPC:
    - {id: fpc_pitch, label: "Pitch"}
    - {id: fpc_count, label: "Number of Contacts"}
    - {id: actuator, label: "Actuator / Contact Side"}
  Other: []
pairs:             # 조합 그룹 항목 (compare.yaml pair_kind). 열 = 조합 id, 칸마다 mpn으로 출처 부품 지정
  speaker_amp:
    - {id: spk_impedance, label: "Speaker Impedance"}
    - {id: spk_rated_power, label: "Speaker Rated Power"}
    - {id: amp_pout_at_load, label: "Amp Output Power at That Impedance"}
    - {id: match_verdict, label: "Match Verdict", calc: review}
  encoder_switch:
    - {id: height, label: "Height"}
    - {id: shaft_len, label: "Shaft Length"}
    - {id: footprint_area, label: "Footprint Area"}
```
