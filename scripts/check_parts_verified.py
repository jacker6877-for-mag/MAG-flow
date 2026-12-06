"""parts_verified.yaml이 형식 계약(shared/contracts/parts.md, 설계 8·16장)을 지키는지 검사.
사용: python scripts/check_parts_verified.py <parts_verified.yaml>
종료 코드: 0 = 통과, 1 = 오류 있음 (오류 문구를 출력)
외부 입력이므로 키 누락·타입 오류도 예외 없이 오류 문구로 낸다.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PATH_PREFIX = "02-PCB/05-Datasheet/"
CATEGORIES = ("ic", "active", "passive", "electromech")
VERDICTS = ("pass", "conditional", "fail")
APPROVAL_BY = ("agent", "user", "pending", "none")
SITES = ("eleparts", "lcsc", "digikey", "mouser")
# 설계 17장 고정 분류표 (shared/contracts/parts.md와 같게 유지)
PART_CLASSES = (
    "LDO", "Buck", "Boost", "BuckBoost", "Charger", "LoadSwitch", "PowerMux", "MOSFET", "Diode", "TVS",
    "Fuse", "AudioAmp", "Microphone", "Speaker", "MCU", "Module", "Sensor", "Connector", "Crystal", "LED",
    "Switch", "Encoder", "Battery", "Inductor", "Capacitor", "Resistor", "Antenna", "AudioCodec", "Other",
)
SUBCLASSES = ("USB-C", "Pogo", "BatteryJST", "PinHeader", "PinSocket", "FPC", "Other")  # Connector 중분류


def rule_ids():
    ids = set()
    for f in ("rules/parts-criteria.md", "rules/soft-rules.md"):
        ids |= set(re.findall(r"PART-[CS][0-9]+", (ROOT / f).read_text(encoding="utf-8")))
    return ids


def _d(x):
    return isinstance(x, dict)


def _blank(v):
    return v is None or v == "" or v == [] or v == {}


def _src(src, need_loc):
    """source 오류 문구 조각 목록."""
    if not _d(src):
        return ["source 없음"]
    keys = ("url", "date", "loc") if need_loc else ("url", "date")
    return [f"source.{k} 없음" for k in keys if _blank(src.get(k))]


def _valued(name, node, need_loc, e, recheck=False):
    """출처 붙은 값 노드 공통 검사 (규칙 2·3)."""
    if not _d(node):
        e(f"{name}: 객체가 아님")
        return
    if node.get("value") is None:
        if node.get("unresolved") is not True:
            e(f"{name}: 값이 null인데 unresolved: true 없음")
    else:
        for m in _src(node.get("source"), need_loc):
            e(f"{name}: {m} (출처 없는 값 금지)")
    if recheck and node.get("recheck") is not True:
        e(f"{name}: recheck: true 필요 (조회값)")


def _core_fields(p, e):
    """16장: 핵심 부품 필수 필드."""
    pk = p.get("package")
    if not _d(pk) or _blank(pk.get("name")) or not isinstance(pk.get("size_mm"), list):
        e("package {name, size_mm, source} 필요 (핵심 부품)")
    else:
        for m in _src(pk.get("source"), True):
            e(f"package: {m}")
    fp = p.get("footprint")
    if not _d(fp) or "kicad" not in fp:
        e("footprint {kicad, note} 필요 (핵심 부품, 없으면 kicad: null)")
    if p.get("hand_solder") not in ("easy", "hard", "smt_only"):
        e("hand_solder는 easy|hard|smt_only 중 하나여야 함 (핵심 부품)")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _http(u):
    return isinstance(u, str) and u.startswith(("http://", "https://"))


def _site(name, n, e):
    """구매처 한 곳 검사 (설계 17장). 반환: 'data' | 'unresolved' | 'bad'."""
    if not _d(n):
        e(f"purchase.{name}: 객체가 아님")
        return "bad"
    if n.get("unresolved") is True:
        if _blank(n.get("note")):
            e(f"purchase.{name}: unresolved: true인데 note(사유) 없음")
        return "unresolved"
    if not _http(n.get("url")):
        e(f"purchase.{name}: url은 http(s) URL이어야 함 (못 찾았으면 unresolved: true, note)")
    pb = n.get("price_breaks")
    if not isinstance(pb, list):
        e(f"purchase.{name}: price_breaks는 목록이어야 함")
    else:
        for i, b in enumerate(pb):
            ok = (_d(b) and isinstance(b.get("qty"), int) and not isinstance(b.get("qty"), bool) and b["qty"] > 0
                  and _num(b.get("unit_price")) and b["unit_price"] > 0)
            if not ok:
                e(f"purchase.{name}.price_breaks[{i}]: {{qty(정수>0), unit_price(수>0)}}여야 함")
    if n.get("currency") not in ("KRW", "USD"):
        e(f"purchase.{name}: currency는 KRW|USD여야 함")
    m = n.get("moq")
    if m is not None and (isinstance(m, bool) or not isinstance(m, int) or m < 1):
        e(f"purchase.{name}: moq는 1 이상의 정수여야 함")
    if "stock" not in n or _blank(n.get("date")):
        e(f"purchase.{name}: stock·date 필요")
    if n.get("recheck") is not True:
        e(f"purchase.{name}: recheck: true 필요 (조회값)")
    if name == "lcsc" and not (isinstance(n.get("code"), str) and re.fullmatch(r"C[0-9]+", n["code"])):
        e("purchase.lcsc: code는 C<숫자> 형식이어야 함")
    return "data"


def _purchase(p, verdict, e):
    """설계 17장: pass·conditional 부품의 분류·주문 품번·구매처 4곳."""
    if p.get("part_class") not in PART_CLASSES:
        e(f"part_class는 {list(PART_CLASSES)} 중 하나여야 함")
    if not isinstance(p.get("order_mpn"), str) or not p["order_mpn"].strip():
        e("order_mpn(실제 주문 품번)은 비어 있지 않은 문자열이어야 함")
    pu = p.get("purchase")
    if not _d(pu):
        e("purchase {eleparts, lcsc, digikey, mouser} 필요")
        return
    st = {}
    for k in SITES:
        if k in pu:
            st[k] = _site(k, pu[k], e)
        else:
            e(f"purchase.{k} 없음 (4곳 모두 조회)")
            st[k] = "bad"
    ep = pu.get("eleparts")
    no_price = st["eleparts"] != "data" or not ep.get("price_breaks")
    if no_price and st["lcsc"] != "data" and "data" not in (st["digikey"], st["mouser"]):
        e("엘레파츠에 가격이 없으면 LCSC 상품 링크 필수, LCSC도 없으면 DigiKey·Mouser 중 하나 이상 url 필수")
    if verdict == "pass" and "unresolved" in st.values():
        e("purchase에 unresolved가 있는데 verdict: pass (최대 conditional)")
    fee = p.get("jlc_extended_fee_usd")
    if fee is not None and not (_num(fee) and fee >= 0) and not (_d(fee) and fee.get("unresolved") is True):
        e("jlc_extended_fee_usd는 0 이상의 수 또는 {unresolved: true, note}여야 함")
    ds = p.get("datasheet")
    cp = ds.get("copy_url") if _d(ds) else None
    if cp is not None and not _http(cp):
        e("datasheet.copy_url은 http(s) URL이어야 함")


def _uses_usd(p):
    pu = p.get("purchase") if _d(p) else None
    return _d(pu) and any(_d(n) and n.get("currency") == "USD" for n in pu.values())


def _check_part(p, ids, assumed, e):
    verdict = p.get("verdict")
    # 1 enum·필수
    if p.get("category") not in CATEGORIES:
        e(f"category는 {list(CATEGORIES)} 중 하나여야 함")
    if verdict not in VERDICTS:
        e("verdict는 pass|conditional|fail 중 하나여야 함")
    if p.get("subclass") is not None and p["subclass"] not in SUBCLASSES:
        e(f"subclass는 {list(SUBCLASSES)} 중 하나여야 함")
    if not isinstance(p.get("core"), bool):
        e("core는 true/false여야 함")
    t = p.get("tier")
    if t is None:
        if _blank(p.get("tier_reason")):
            e("tier가 null이면 tier_reason 필요")
    elif isinstance(t, bool) or t not in (1, 2, 3, 4, 5):
        e("tier는 1~5 또는 null이어야 함")
    # 2·3 출처 붙은 값
    for k in ("lifecycle", "lcsc", "jlc_class", "stock"):
        if k in p:
            _valued(k, p[k], False, e, recheck=k in ("jlc_class", "stock"))
    lists = {}
    for k in ("ratings", "specs"):
        v = p.get(k, [])
        if not isinstance(v, list):
            e(f"{k}는 목록이어야 함")
            v = []
        lists[k] = [x for x in v if _d(x)]
        for i, x in enumerate(v):
            if _d(x):
                _valued(f"{k}[{i}]", x, True, e)
            else:
                e(f"{k}[{i}]: 객체가 아님")
    ratings, specs = lists["ratings"], lists["specs"]
    # 4
    if verdict == "conditional" and _blank(p.get("conditions_note")):
        e("conditional인데 conditions_note 없음")
    if verdict == "fail" and _blank(p.get("fail_reason")):
        e("fail인데 fail_reason 없음")
    # 5
    if p.get("category") in ("ic", "active") and not any(r.get("kind") == "abs_max" for r in ratings):
        e("ic·active인데 kind: abs_max 정격 없음")
    # 6
    if any(r.get("vs_condition") == "violation" for r in ratings) and verdict != "fail":
        e("정격 vs_condition: violation인데 verdict가 fail이 아님 (L1)")
    # 7·8·8-1
    ap = p.get("approval")
    by = ap.get("by") if _d(ap) else None
    if by not in APPROVAL_BY:
        e("approval.by는 agent|user|pending|none 중 하나여야 함")
    if _d(ap) and ap.get("note") is not None and not isinstance(ap.get("note"), str):
        e("approval.note는 문자열이어야 함 (사용자 메모)")
    if by == "user":
        if ap.get("decision") not in ("approved", "rejected"):
            e("approval.by: user인데 decision(approved|rejected) 없음")
        if _blank(ap.get("date")):
            e("approval.by: user인데 date 없음")
    if verdict == "fail" and by != "none":
        e("fail 부품은 approval.by: none이어야 함")
    if verdict in ("pass", "conditional") and p.get("core") is True:
        if by not in ("pending", "user"):
            e("핵심 부품은 approval.by가 pending 또는 user여야 함 (agent 불가)")
        if not p.get("alternatives") and _blank(p.get("alternatives_reason")):
            e("핵심 부품인데 alternatives도 alternatives_reason도 없음")
    if verdict in ("pass", "conditional") and p.get("core") is False and by != "agent":
        e("핵심 아닌 pass/conditional 부품은 approval.by: agent여야 함 (불필요한 질문 방지)")
    # 데이터시트 URL (내려받기 대상)
    if verdict in ("pass", "conditional"):
        ds = p.get("datasheet")
        url = ds.get("url") if _d(ds) else None
        if not _d(ds):
            e("datasheet {url} 필요 (없으면 {url: null, unresolved: true, note})")
        elif isinstance(url, str) and url.startswith(("http://", "https://")):
            pass
        elif url is None and ds.get("unresolved") is True:
            if _blank(ds.get("note")):
                e("datasheet.unresolved: true인데 note(사유) 없음")
            if verdict == "pass":
                e("datasheet.unresolved: true인데 verdict: pass (최대 conditional)")
        else:
            e("datasheet.url은 http:// 또는 https:// 로 시작하는 문자열이어야 함 (못 찾았으면 url: null, unresolved: true, note)")
    if verdict in ("pass", "conditional"):
        _purchase(p, verdict, e)
    # 9
    lc = p.get("lifecycle")
    if verdict == "pass" and _d(lc) and lc.get("value") in ("nrnd", "discontinued"):
        e(f"lifecycle {lc['value']}인데 verdict: pass (정책 위반)")
    # 선택 필드 (14·15장)
    fb = p.get("found_by")
    if fb is not None and (not isinstance(fb, list) or not fb or any(x not in ("claude", "codex") for x in fb)):
        e("found_by는 claude|codex 목록이어야 함")
    pa = p.get("previously_approved")
    if pa is not None and (not _d(pa) or any(_blank(pa.get(k)) for k in ("file", "project", "date"))):
        e("previously_approved는 {file, project, date}여야 함")
    # 16장
    cr = p.get("criteria", [])
    if not isinstance(cr, list):
        e("criteria는 목록이어야 함")
        cr = []
    for i, c in enumerate(cr):
        if not _d(c):
            e(f"criteria[{i}]: 객체가 아님")
            continue
        if not isinstance(c.get("id"), str) or c.get("id") not in ids:
            e(f"criteria[{i}]: 기준 ID {c.get('id')!r}가 rules/에 없음")
        if c.get("result") not in ("pass", "warn", "fail", "unchecked"):
            e(f"criteria[{i}]: result는 pass|warn|fail|unchecked여야 함")
        if c.get("result") == "fail" and verdict != "fail":
            e(f"criteria[{i}] {c.get('id')}: fail 기준인데 verdict가 fail이 아님")
        if c.get("result") == "warn" and verdict == "pass":
            e(f"criteria[{i}] {c.get('id')}: warn 기준인데 verdict: pass (conditional 이하여야 함)")
    if verdict == "pass" and assumed:
        e(f"가정 조건({', '.join(assumed)})으로 판정했는데 verdict: pass (최대 conditional)")
    if verdict == "pass" and any(x.get("read_from_graph") is True for x in ratings + specs):
        e("read_from_graph: true 값이 있는데 verdict: pass (원문 재확인 필요)")
    if p.get("core") is True:
        _core_fields(p, e)


def connector_subclass_missing(data) -> list:
    """subclass가 없는 Connector 부품의 mpn 목록 (METHODS_FROM 이후 parts.select 요청에서만 오류로 쓴다)."""
    return [p.get("mpn") for p in data.get("parts") or []
            if _d(p) and p.get("part_class") == "Connector" and _blank(p.get("subclass"))]


def _pairs(pairs, parts) -> list:
    """조합(스피커+앰프 등): 모든 mpn이 parts 안, 한쪽이라도 거절이면 전체 거절 (한쪽만 승인 금지)."""
    if not isinstance(pairs, list):
        return ["pairs는 목록이어야 함"]
    errs, by_mpn, ids, used = [], {p.get("mpn"): p for p in parts if _d(p)}, set(), set()
    for i, q in enumerate(pairs):
        ms = q.get("mpns") if _d(q) else None
        if (not _d(q) or _blank(q.get("id")) or not isinstance(q.get("id"), str) or q["id"] in ids or _blank(q.get("function"))
                or not re.fullmatch(r"[A-Za-z0-9_-]+", q.get("id") if isinstance(q.get("id"), str) else "")
                or not isinstance(ms, list) or any(not isinstance(m, str) for m in ms) or len(set(ms)) < 2):
            errs.append(f"pairs[{i}]: {{id([A-Za-z0-9_-]+, 고유), function, mpns(서로 다른 2개 이상)}}이어야 함")
            continue
        if used & set(ms):
            errs.append(f"pairs[{i}] {q['id']}: mpn {sorted(used & set(ms))}이(가) 다른 조합에도 있음 (한 부품은 한 조합만)")
        used |= set(ms)
        ids.add(q["id"])
        miss = [m for m in ms if m not in by_mpn]
        if miss:
            errs.append(f"pairs[{i}] {q['id']}: mpns {miss}이(가) parts에 없음")
            continue
        dec = [(by_mpn[m].get("approval") or {}).get("decision") for m in ms]
        if "rejected" in dec and any(x != "rejected" for x in dec):
            errs.append(f"pairs[{i}] {q['id']}: 조합 한쪽이 rejected인데 전체가 rejected가 아님 (조합은 함께 승인·거절)")
    return errs


def _considered(cons, mpns) -> list:
    """선정 과정 기록 (설계 18장 Q4). 있으면 형식 검사, 결과 parts의 MPN은 candidate로 포함돼야 한다."""
    if cons is None:
        return []
    if not isinstance(cons, list):
        return ["considered는 목록이어야 함"]
    errs, cand = [], set()
    for i, c in enumerate(cons):
        if _d(c) and isinstance(c.get("mpn"), (int, float)):  # 숫자뿐인 품번은 YAML이 숫자로 읽는다
            errs.append(f"considered[{i}].mpn {c['mpn']}: 문자열이어야 함 — 숫자만 있는 품번은 따옴표로 감싼다 (예: \"{c['mpn']}\")")
            continue
        if not _d(c) or not isinstance(c.get("mpn"), str) or _blank(c.get("mpn")) or _blank(c.get("reason")):
            errs.append(f"considered[{i}]: {{mpn, manufacturer, found_by, outcome, reason}}이어야 함")
            continue
        if c.get("found_by") not in ("claude", "codex", "previous"):
            errs.append(f"considered[{i}] {c['mpn']}: found_by는 claude|codex|previous 중 하나")
        if c.get("outcome") not in ("candidate", "excluded"):
            errs.append(f"considered[{i}] {c['mpn']}: outcome은 candidate|excluded 중 하나")
        elif c["outcome"] == "candidate":
            cand.add(c["mpn"])
    errs += [f"considered에 {m}이(가) outcome: candidate로 없음" for m in sorted(mpns - cand)]
    return errs


def check(data):
    """오류 문구 목록. 비면 통과."""
    if not _d(data):
        return ["최상위가 객체가 아님"]
    errs = []
    ids = rule_ids()
    assumed = []
    conds = data.get("conditions", {})
    if not _d(conds):
        errs.append("conditions는 객체여야 함")
        conds = {}
    for k, c in conds.items():
        if not _d(c) or c.get("from") not in ("spec", "request", "assumed"):
            errs.append(f"conditions.{k}: from(spec|request|assumed)가 있는 객체여야 함 (조건 출처)")
        elif c["from"] == "assumed":
            assumed.append(k)
    parts = data.get("parts")
    if not isinstance(parts, list):
        return errs + ["parts는 목록이어야 함"]
    mpns = set()
    for i, p in enumerate(parts):
        mpn = p.get("mpn") if _d(p) else None
        name = f"parts[{i}] {mpn if isinstance(mpn, str) else '?'}"

        def e(m, name=name):
            errs.append(f"{name}: {m}")

        if not _d(p):
            e("객체가 아님")
            continue
        if not isinstance(mpn, str) or not mpn:
            e("mpn은 비어 있지 않은 문자열이어야 함")
        else:
            mpns.add(mpn)
        _check_part(p, ids, assumed, e)
    fx = data.get("fx")
    if fx is not None or any(_uses_usd(p) for p in parts):
        if not _d(fx) or not _num(fx.get("usd_krw")) or fx["usd_krw"] <= 0 or any(_blank(fx.get(k)) for k in ("source", "date")):
            errs.append("fx {usd_krw(>0), source, date} 필요 (USD 가격이 있으면 필수)")
    rk = data.get("ranking")
    if rk is not None:
        if not isinstance(rk, list):
            errs.append("ranking은 목록이어야 함")
        else:
            for i, r in enumerate(rk):
                if not _d(r) or not isinstance(r.get("mpn"), str) or r.get("mpn") not in mpns or _blank(r.get("rank")) or _blank(r.get("reason")):
                    errs.append(f"ranking[{i}]: {{mpn(parts 안), rank, reason}}이어야 함")
    if data.get("pairs") is not None:
        errs += _pairs(data["pairs"], parts)
    errs += _considered(data.get("considered"), mpns)
    cc = data.get("cross_check")
    if cc is not None and (not _d(cc) or cc.get("codex") not in ("done", "failed", "skip")):
        errs.append("cross_check는 {codex: done|failed|skip, note}여야 함")
    return errs


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용: python scripts/check_parts_verified.py <parts_verified.yaml>")
    try:
        loaded = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except Exception as ex:  # 읽기·파싱 실패도 검사 실패
        print(f"파일을 읽을 수 없음: {ex}")
        sys.exit(1)
    out = check(loaded)
    for m in out:
        print(m)
    sys.exit(1 if out else 0)
