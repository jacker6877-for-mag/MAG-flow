# parts_verified.yaml 형식 계약

부품 검증 에이전트(`parts`)의 결과 형식. 설계: `docs/superpowers/specs/2026-12-01-parts-verifier-design.md` 7·8·14·15·16장.
검사: `python scripts/check_parts_verified.py <파일>` (오류 있으면 종료 코드 1). 아래 예시의 부품번호·수치는 형식 예시일 뿐 검증된 값이 아니다.
확정본 위치: `02-PCB/05-Datasheet/parts_verified_<req_id>.yaml`. 다른 에이전트용 사양 요약은 게시판이 승인 부품마다 `02-PCB/05-Datasheet/specs/<order_mpn>.yaml`로 만든다(bus.md '사양 요약').

## 최상위

| 키 | 설명 |
|---|---|
| `version`, `req_id` | 형식 버전(1), 요청 ID |
| `conditions` | 사용 조건. 값마다 `{value, from: spec\|request\|assumed, path?, note?}`. 없으면 `{}` |
| `parts[]` | 부품 목록 |
| `ranking` (선택) | `[{mpn, rank, reason}]` — `mpn`은 `parts` 안에 있어야 함 |
| `cross_check` (선택) | `{codex: done\|failed\|skip, note}` |
| `considered` (선택) | 선정 과정(설계 18장 Q4): 검토한 부품 전부 `[{mpn, manufacturer, found_by: claude\|codex\|previous, outcome: candidate\|excluded, reason, source{url, date}}]`. 있으면 `parts`의 MPN은 모두 `outcome: candidate`로 포함 |

## 부품 (`parts[]`)

필수: `mpn`, `category`(ic\|active\|passive\|electromech), `core`(true/false), `verdict`(pass\|conditional\|fail), `tier`(1~5, 모르면 null + `tier_reason`), `approval`.

- `conditions_note`: conditional이면 필수. `fail_reason`: fail이면 필수.
- 출처 붙은 값 `lifecycle`(active\|nrnd\|discontinued)·`lcsc`·`jlc_class`·`stock`: `{value, source: {url, date}}`. `jlc_class`·`stock`은 `recheck: true` 필수.
- `ratings[]`·`specs[]`: `{name, value, unit, source: {url, loc, date}}`. 값이 null이면 `unresolved: true` (추측 금지). ratings에는 `kind`(abs_max 등), `vs_condition`(ok\|violation\|unchecked).
- `alternatives[]` 또는 `alternatives_reason` (핵심 부품 필수), `rule_notes[{id, note}]`.
- `approval`: `{by: agent\|user\|pending\|none, decision: approved\|rejected, date}` — `by: user`이면 `decision`·`date` 필수. 선택 `note`(문자열): 사용자 승인 메모(용도 등, `bus.py answer --note`).
- 선택: `found_by: [claude\|codex, ...]`, `previously_approved: {file, project, date}`.
- 16장 추가: `criteria[{id, result: pass\|warn\|fail\|unchecked, detail, source}]`, 값의 `read_from_graph: true`(그래프에서 읽은 값 표시).
- 핵심 부품 전용 필수: `package {name, size_mm [L,W,H], source}`, `footprint {kicad: "<lib>:<name>"\|null, note}`, `hand_solder: easy\|hard\|smt_only`. (`price`·`distributors.eleparts`는 v2에서 `purchase`로 대체됨.)

## 검사 규칙 (설계 8·16장)

1. 필수 키·타입·enum.
2. 값이 있으면 `source.url`·`source.date` 필수 (ratings·specs는 `loc`도). 값이 null이면 `unresolved: true`.
3. `jlc_class`·`stock`은 `recheck: true`.
4. conditional → `conditions_note`, fail → `fail_reason`.
5. ic·active → `kind: abs_max` 정격 1개 이상.
6. `vs_condition: violation`이 있으면 `verdict: fail` (L1).
7. fail → `approval.by: none`.
8. 핵심 + pass/conditional → `approval.by`는 pending 또는 user(+decision·date), agent 불가. `alternatives` 1개 이상 또는 `alternatives_reason`.
8-1. 핵심 아님 + pass/conditional → `approval.by: agent` (pending이면 오류).
9. `lifecycle`이 nrnd·discontinued인데 pass → 오류.
10. `criteria[].id`는 `rules/parts-criteria.md`·`rules/soft-rules.md`의 ID. 결과 fail → verdict fail, warn → verdict가 pass면 오류.
11. `conditions` 값에 `from` 필수. `from: assumed`가 있으면 pass 불가(최대 conditional).
12. `read_from_graph: true` 값이 있는 부품은 pass 불가.
13. 핵심 부품은 `package`·`footprint`·`hand_solder` 필수. (v2 변경: `price`·`distributors.eleparts` 필수 규칙은 16으로 대체)
14. 선택 필드(`found_by`, `previously_approved`, `ranking`, `cross_check`)는 있으면 형식 검사.
15. pass·conditional 부품은 `datasheet.url`이 http(s) URL이어야 한다(게시판이 이 URL로 PDF를 내려받음). 못 찾았으면 `datasheet: {url: null, unresolved: true, note: <사유>}`이고 이때 `pass` 불가(conditional만).
16. **결과 형식 v2 (설계 17장)** — pass·conditional 부품만 해당 (fail은 면제):
    - `part_class`: 고정 분류표 중 하나 — `LDO, Buck, Boost, BuckBoost, Charger, LoadSwitch, PowerMux, MOSFET, Diode, TVS, Fuse, AudioAmp, Microphone, Speaker, MCU, Module, Sensor, Connector, Crystal, LED, Switch, Encoder, Battery, Inductor, Capacitor, Resistor, Antenna, AudioCodec, Other` (외장 안테나는 모듈과 별개 분류 Antenna로 따로 비교표) (`scripts/check_parts_verified.py`의 `PART_CLASSES`와 같게 유지).
    - `order_mpn`: 실제 주문 품번, 비지 않은 문자열. 선택 `datasheet.copy_url`(http(s)).
    - `purchase {eleparts, lcsc, digikey, mouser}`: 4곳 키 모두 필수. 각 값은 `{url(http/https), price_breaks [{qty 정수>0, unit_price 수>0}], currency KRW|USD, moq(정수≥1, 선택), stock, date, recheck: true}` 또는 `{unresolved: true, note}`. lcsc 값은 `code: C<숫자>` 추가.
    - `subclass`: Connector 중분류 `USB-C|Pogo|BatteryJST|PinHeader|PinSocket|FPC|Other` (`SUBCLASSES`와 같게 유지). 있으면 enum 검사. `part_class: Connector`인 부품은 2026-12-06 이후 만든 parts.select 요청에서 필수(게시판 검사, 이전 요청은 하위 호환).
    - 최상위 `pairs: [{id(고유), function, mpns(2개 이상, 모두 parts[]에 있음), match: {…}}]`: 함께 쓰는 조합(스피커+앰프, 로터리 엔코더+택트). 조합 부품 중 하나라도 `decision: rejected`이면 모두 rejected여야 한다(한쪽만 승인 금지).
    - 엘레파츠가 unresolved이거나 `price_breaks`가 비면 LCSC `url` 필수. LCSC도 unresolved면 digikey·mouser 중 하나 이상 `url` 필수.
    - `purchase`에 unresolved가 있으면 verdict `pass` 불가 (conditional까지).
    - 최상위 `fx {usd_krw>0, source, date}`: purchase에 USD 가격이 하나라도 있으면 필수.
    - 부품별 `jlc_extended_fee_usd`: 0 이상의 수 또는 `{unresolved: true, note}` (선택, 있으면 형식 검사).
17. `considered`는 있으면 형식 검사(필수 키·enum), 결과 `parts`의 MPN은 `outcome: candidate`로 포함. `approval.note`는 있으면 문자열. (설계 18장)
