# PCB 계약 — 판정 파일·제작 사양

설계: `docs/superpowers/specs/2026-12-18-pcb-verify-design.md`. 검사: `python scripts/pcb_verify.py check <pcb_verdict.yaml> --base <P> --project-dir <K>`.

## 1. `fab.yaml` — 제작 사양 (`<K>/agent/fab.yaml`, `pcb`가 사용자 카드로 확인받아 쓴다)

```yaml
layers: 4              # 기본 4층 (사용자 결정 2026-12-18)
thickness: 1.6         # MECH-S20
outer_copper_oz: 1
inner_copper_oz: 0.5
finish: ""             # 표면 처리. 정해지면 적는다
assembly: {sides: top}
approved: "user 2026-12-18"   # 비어 있으면 pcb-verify는 unknown(need: 제작 사양 승인)
```

없는 키는 `shared/pcb/jlcpcb_capability.yaml`의 `defaults`를 쓴다. 층수·외층 구리 두께로 공정 능력 프로필(`multilayer_1oz` 등)이 정해진다.

## 2. `pcb_verdict.yaml` — PCB 검증 판정 (`pcb-verify`가 쓴다)

```yaml
req_id: R-20261218-0001
board: 02-PCB/04-Project/interview-test/interview-test.kicad_pcb   # 프로젝트 폴더 기준
fab: {layers: 4, outer_copper_oz: 1, profile: multilayer_1oz, approved: "user 2026-12-18"}
hashes:
  before: {interview-test.kicad_pcb: "<sha256>"}
  after:  {interview-test.kicad_pcb: "<sha256>"}
items:
  - id: P001
    kind: drc            # drc | parity | place | footprint | power | critical | assembly | silk
    level: L1            # L1 | L2
    target: "선폭·간격·비아·구리–외곽"
    expected: "위반 0 (multilayer_1oz: 선폭 0.09, 간격 0.09, 구리–외곽 0.2)"
    actual: "0건"
    result: pass         # pass | fail | unknown
    basis: []            # 데이터시트로 판정한 항목: [{doc, page, file}]
    files: [02-PCB/_temp/R-20261218-0001/drc.json]   # 도구 출력
    waived: ""           # L2를 사유로 통과시켰으면 그 사유(placement.yaml deviations의 reason)
    note: ""
    need: ""             # unknown일 때 필요한 자료
summary: {pass: 1, fail: 0, unknown: 0}
verdict: pass            # fail·unknown이 하나라도 있으면 fail
notes: []
```

| kind | 판정하는 것 | 근거 |
|---|---|---|
| `drc` | 공정 한계(선폭·간격·비아·애뉴러 링·구멍·구리–외곽), 미연결, courtyard | `files`: `drc.json` |
| `parity` | 보드 ↔ 회로도(빠진·남는 풋프린트, 값·넷 불일치) | `files`: `drc.json` |
| `place` | 배치 규칙(`pcb_place.py check`) | `files`: `place_check.json` |
| `footprint` | 랜드 패턴 = 데이터시트 권장 치수 | `files`: `footprint.json`(+ dims) 또는 `basis` |
| `power` | 전원 선폭 ≥ IPC-2221 계산값 (`PCB-S03`) | `files`: `measure.json` |
| `critical` | 중요 넷(USB 차동쌍, 안테나 금지 영역, 오디오 분리, 디커플링 경유) | `basis`: 데이터시트·설계 지침 쪽 |
| `assembly` | 조립 한계, BOM·좌표 파일이 나오는지 | `files` |
| `silk` | 실크 겹침·크기·극성 표시 | `files`: `drc.json` |

`check`가 잡는 것:
1. 필수 키(`req_id, board, fab, hashes, items, summary, verdict`) 없음.
2. `kind`·`result`·`level` 값이 위 목록이 아님.
3. `pass`·`fail`인데 `target`·`expected`·`actual`이 비었음. `unknown`인데 `need`가 비었음.
4. `files`의 파일이 없음. 도구 항목(`drc·parity·place·power·assembly·silk`)인데 `files`가 비었음.
5. `critical`(또는 `files` 없는 `footprint`)인데 `basis`가 없음. `basis`에 `doc`·`page`·실제 `file`이 없음.
6. L1 항목에 `waived`가 있음 — 공정 한계와 회로 불일치의 통과 사유는 판정 항목이 아니라 `drc`의 `--reasons`로만 받는다(회로 불일치만).
7. `summary`가 항목 수와 다름, `verdict`가 항목과 맞지 않음(`fail`·`unknown`이 있으면 `fail`).
8. 여덟 `kind` 중 항목이 하나도 없는 것이 있음(볼 것이 없으면 `unknown` + `need`).
9. `hashes.before ≠ after`, 또는 검증 뒤 디스크의 파일이 `after`와 다름.

## 3. 사유로 통과시키는 것

`placement.yaml`의 `deviations: [{id, target, reason}]`를 그대로 쓴다. `id`는 위반 종류(배치는 `PL-…`, DRC는 KiCad 종류 이름 예: `extra_footprint`, `text_height`), `target`은 도구가 낸 설명에 들어 있는 글자(부품 번호 등). 통과시킬 수 있는 것은 L2와 회로 불일치뿐이다.

## 4. 핀 후보 파일 `pin_candidates.yaml` (초안 — `pcb`가 읽는 형식)

설계: 4분할 `2026-12-15-sch-pcb-4split-design.md` 7장. 만드는 쪽은 `sch`, 대조는 `sch-verify`(핀 후보 대조), 읽는 쪽은 `pcb_place.py pins`.
이 절은 `pcb-core`에서 쓴 초안이다. `sch` 정의에 "후보 파일 내기" 절차가 들어가면 `shared/contracts/sch.md`로 옮긴다(`sch-pcb-core` 쪽 일).

위치: `<K>/agent/pin_candidates.yaml`

```yaml
ref: U301                       # MCU 부품 번호
mpn: ESP32-S3-MINI-1U-N4R2
source: {doc: "<데이터시트 파일 이름>", sha256: "<PDF sha256>"}
nets:
  - net: /MCU/ESP_I2C_SCL       # 넷리스트의 넷 이름 그대로
    pin: "6"                    # 지금 회로도의 핀 번호 (candidates 안에 있어야 한다)
    candidates: ["6", "9", "12"]   # 이 넷이 갈 수 있는 핀 번호(패드 번호, 문자열). 지금 핀 포함
    constraints: ["I2C: 아무 GPIO", "스트래핑 제외"]   # 후보를 그렇게 고른 이유
    basis: [{page: 11, note: "Table 3 Pin Definitions"}]   # 데이터시트 쪽
  - net: /MCU/USB_DP
    pin: "24"
    candidates: ["24"]          # 후보가 하나면 고정 (USB 전용, 전원, EN, 스트래핑 등)
    constraints: ["전용: USB D+"]
    basis: [{page: 11, note: "GPIO20 = USB_D+"}]
```

규칙:
- MCU의 신호 넷을 모두 싣는다(전원·GND 제외). 넷리스트에 없는 넷, 보드에 없는 핀 번호를 쓰지 않는다.
- 후보에는 **비어 있는 핀**(지금 `unconnected-…`)도 넣을 수 있다. 다른 넷이 쓰는 핀도 넣을 수 있다 — `pins`가 두 넷의 후보가 서로 맞을 때만 맞바꾼다.
- 후보에서 빼는 것: 스트래핑 핀(용도가 스트래핑인 넷만 고정으로), 모듈 내부 플래시·PSRAM이 쓰는 핀, 입력 전용 핀에 출력 넷, 부팅 때 상태가 문제 되는 핀. 근거 없이 넣지 않는다.
- `pins`는 `ref`, `nets[].net`, `nets[].candidates`만 읽는다. `pin`·`constraints`·`basis`는 `sch-verify`와 사람이 본다.
- `pcb`는 회로도를 고치지 않는다. `pins`의 `proposals`를 `sch.revise` 요청으로 올린다. `outside_candidates`(지금 핀이 후보 밖)가 있으면 재배정하지 않고 알린다.
