# parts_verified.yaml 형식 계약

부품 검증 에이전트(`parts`)의 결과 형식. 설계: `docs/superpowers/specs/2026-12-01-parts-verifier-design.md` 7·8·14·15·16장.
검사: `python scripts/check_parts_verified.py <파일>` (오류 있으면 종료 코드 1). 아래 예시의 부품번호·수치는 형식 예시일 뿐 검증된 값이 아니다.
확정본 위치: `02-PCB/05-Datasheet/parts_verified_<req_id>.yaml`.

## 최상위

| 키 | 설명 |
|---|---|
| `version`, `req_id` | 형식 버전(1), 요청 ID |
| `conditions` | 사용 조건. 값마다 `{value, from: spec\|request\|assumed, path?, note?}`. 없으면 `{}` |
| `parts[]` | 부품 목록 |
| `ranking` (선택) | `[{mpn, rank, reason}]` — `mpn`은 `parts` 안에 있어야 함 |
| `cross_check` (선택) | `{codex: done\|failed\|skip, note}` |

## 부품 (`parts[]`)

필수: `mpn`, `category`(ic\|active\|passive\|electromech), `core`(true/false), `verdict`(pass\|conditional\|fail), `tier`(1~5, 모르면 null + `tier_reason`), `approval`.

- `conditions_note`: conditional이면 필수. `fail_reason`: fail이면 필수.
- 출처 붙은 값 `lifecycle`(active\|nrnd\|discontinued)·`lcsc`·`jlc_class`·`stock`: `{value, source: {url, date}}`. `jlc_class`·`stock`은 `recheck: true` 필수.
- `ratings[]`·`specs[]`: `{name, value, unit, source: {url, loc, date}}`. 값이 null이면 `unresolved: true` (추측 금지). ratings에는 `kind`(abs_max 등), `vs_condition`(ok\|violation\|unchecked).
- `alternatives[]` 또는 `alternatives_reason` (핵심 부품 필수), `rule_notes[{id, note}]`.
- `approval`: `{by: agent\|user\|pending\|none, decision: approved\|rejected, date}` — `by: user`이면 `decision`·`date` 필수.
- 선택: `found_by: [claude\|codex, ...]`, `previously_approved: {file, project, date}`.
- 16장 추가: `criteria[{id, result: pass\|warn\|fail\|unchecked, detail, source}]`, 값의 `read_from_graph: true`(그래프에서 읽은 값 표시).
- 핵심 부품 전용 필수: `package {name, size_mm [L,W,H], source}`, `footprint {kicad: "<lib>:<name>"\|null, note}`, `hand_solder: easy\|hard\|smt_only`, `price {proto, prod: {qty, unit_usd, source}, jlc_extended_fee_usd}`, `distributors.eleparts {stock, price_krw, url, date, recheck: true}`.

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
13. 핵심 부품은 `package`·`footprint`·`hand_solder`·`price`·`distributors.eleparts` 필수.
14. 선택 필드(`found_by`, `previously_approved`, `ranking`, `cross_check`)는 있으면 형식 검사.
15. pass·conditional 부품은 `datasheet.url`이 http(s) URL이어야 한다(게시판이 이 URL로 PDF를 내려받음). 못 찾았으면 `datasheet: {url: null, unresolved: true, note: <사유>}`이고 이때 `pass` 불가(conditional만).
