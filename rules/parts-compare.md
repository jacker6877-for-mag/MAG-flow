# 부품 비교표 항목 (PART-K) — v2 2026-12-03 (사용자 피드백: 표 단순화)

> 부품 검증 에이전트(parts)가 핵심 부품 승인 카드 전에 만드는 비교표(`02-PCB/05-Datasheet/compare_<req_id>.html`)의 항목.
> 설계: `docs/superpowers/specs/2026-12-01-parts-verifier-design.md` 18장. 사용자가 고친다.
> 아래 YAML 블록은 `scripts/ds_figure.py`가 읽어 **필수 항목 누락**을 검사한다. 항목을 고칠 때 블록도 같이 고친다.

## 규칙
- 값은 **데이터시트에 쓰인 그대로** — 단위·typ/max/min·시험 조건을 함께. 변환·반올림 금지. 칸마다 쪽과 원문 문구(`quote`).
- 그래프에서 읽은 값은 "그래프" 표시. 표에 값이 없으면 `unresolved`(추측 금지).
- `calc:` 항목(단가)은 에이전트가 쓰지 않는다. 스크립트가 계산한다. 양산 단가는 100개 기준(`quantity.prod: 100`).
- `with:` 항목은 그 그림 행 안에 합쳐 보인다(패키지 크기 + 도면, 외부 부품 + 전형 회로).
- 표 형식: 최상단에 최종 추천 부품(`recommend`), 조건은 영어 표, 검토한 부품은 3~5개(부품명·제조사·사유).
  숫자는 `값 단위 (typ)`, min·max만 있으면 `min~max 단위`. Codex와 값이 다른 칸만 '불일치' 표시하고 사유는 문서 맨 아래.
- 에이전트는 조건상 중요한 항목을 더할 수 있다(`extra`). 표에 없는 분류는 공통 항목 + 에이전트가 정한 항목을 쓰고 결과에 `proposed_items`로 제안한다.

## 항목

```yaml
common:            # 모든 분류
  - {id: manufacturer, label: 제조사}
  - {id: order_mpn, label: 주문 품번}
  - {id: package, label: 패키지}
  - {id: pkg_l, label: Length}                 # 몸체 길이, 도면 min/max
  - {id: pkg_w, label: "Width (리드 포함)"}
  - {id: pkg_h, label: Height}
  - {id: abs_max, label: 절대 최대 정격 (핵심 항목)}
  - {id: ext_parts, label: 외부 부품}
  - {id: fig_typical, label: "전형 회로 (외부 부품)", figure: true, with: [ext_parts]}
  - {id: fig_pinout, label: 핀맵, figure: true}
  - {id: fig_package, label: "패키지 (크기·도면)", figure: true, with: [package, pkg_l, pkg_w, pkg_h]}
  - {id: price, label: "단가 (구매처별, 시제품·양산 100개)", calc: parts_cost}
  - {id: stock, label: 재고 (구매처별)}
classes:
  LDO:
    - {id: iq, label: 자체 소비 전류 IQ (무부하)}
    - {id: ishdn, label: 셧다운 전류}
    - {id: iout_max, label: 최대 출력 전류}
    - {id: ilim, label: 전류 제한}
    - {id: vdo, label: "드롭아웃 (Vout·Iout·온도 조건)"}
    - {id: vin_range, label: 권장 입력 범위}
    - {id: psrr, label: PSRR (주파수별)}
    - {id: noise, label: 출력 노이즈}
  Buck: &switcher
    - {id: vin_range, label: 권장 입력 범위}
    - {id: iout_max, label: 최대 출력 전류}
    - {id: iq, label: 자체 소비 전류 IQ (무부하·스위칭 안 함)}
    - {id: ishdn, label: 셧다운 전류}
    - {id: fsw, label: 스위칭 주파수}
    - {id: eff_typ, label: "효율 (iout_typ 조건)"}
    - {id: eff_light, label: "경부하 효율·모드 (PFM/PSM)"}
    - {id: inductor, label: "권장 인덕터 (값·포화 전류)"}
    - {id: ilim, label: 스위치 전류 제한}
    - {id: theta_ja, label: "θJA (보드 조건)"}
  Boost: *switcher
  BuckBoost: *switcher
  Charger:
    - {id: vin_range, label: 입력 범위}
    - {id: ichg, label: "충전 전류 (설정 범위·정확도)"}
    - {id: vreg, label: "충전 종지 전압 (정확도)"}
    - {id: iterm, label: 종지 전류}
    - {id: ibat_leak, label: 배터리 역방향 누설 전류}
    - {id: thermal_reg, label: 열 조절·NTC 지원}
    - {id: power_path, label: 파워 패스 유무}
    - {id: theta_ja, label: "θJA (보드 조건)"}
  MOSFET:
    - {id: vds, label: VDS max}
    - {id: vgs, label: VGS max}
    - {id: rds_on, label: "RDS(on) (VGS 조건별)"}
    - {id: vgs_th, label: VGS(th)}
    - {id: id_max, label: ID (온도 조건)}
    - {id: qg, label: Qg}
    - {id: theta_ja, label: "θJA (보드 조건)"}
  Diode:
    - {id: vrrm, label: VRRM}
    - {id: if_avg, label: IF(AV)}
    - {id: vf, label: "VF (IF 조건)"}
    - {id: ir, label: "IR (VR·온도 조건)"}
    - {id: theta_ja, label: "θJA (보드 조건)"}
  TVS:
    - {id: vrwm, label: VRWM}
    - {id: vbr, label: VBR}
    - {id: vc, label: "VC (IPP 조건)"}
    - {id: cj, label: 접합 용량}
    - {id: esd, label: ESD 등급 (IEC 61000-4-2)}
  AudioAmp:
    - {id: vdd_range, label: 전원 범위}
    - {id: pout, label: "출력 (부하·THD+N·VDD 조건)"}
    - {id: thdn, label: THD+N}
    - {id: eff, label: 효율}
    - {id: iq, label: 자체 소비 전류}
    - {id: ishdn, label: 셧다운 전류}
    - {id: snr, label: SNR}
    - {id: interface, label: "입력 인터페이스 (I2S·TDM·아날로그)"}
    - {id: gain, label: 이득 설정}
```
