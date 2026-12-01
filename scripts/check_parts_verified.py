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
    pr = p.get("price")
    if not _d(pr) or "jlc_extended_fee_usd" not in pr:
        e("price {proto, prod, jlc_extended_fee_usd} 필요 (핵심 부품)")
    else:
        for k in ("proto", "prod"):
            n = pr.get(k)
            if not _d(n) or _blank(n.get("qty")) or n.get("unit_usd") is None:
                e(f"price.{k} {{qty, unit_usd, source}} 필요")
            else:
                for m in _src(n.get("source"), False):
                    e(f"price.{k}: {m}")
    dist = p.get("distributors")
    ep = dist.get("eleparts") if _d(dist) else None
    if not _d(ep) or "stock" not in ep or "price_krw" not in ep or any(_blank(ep.get(k)) for k in ("url", "date")):
        e("distributors.eleparts {stock, price_krw, url, date, recheck} 필요 (핵심 부품)")
    elif ep.get("recheck") is not True:
        e("distributors.eleparts: recheck: true 필요")


def _check_part(p, ids, assumed, e):
    verdict = p.get("verdict")
    # 1 enum·필수
    if p.get("category") not in CATEGORIES:
        e(f"category는 {list(CATEGORIES)} 중 하나여야 함")
    if verdict not in VERDICTS:
        e("verdict는 pass|conditional|fail 중 하나여야 함")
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
    rk = data.get("ranking")
    if rk is not None:
        if not isinstance(rk, list):
            errs.append("ranking은 목록이어야 함")
        else:
            for i, r in enumerate(rk):
                if not _d(r) or not isinstance(r.get("mpn"), str) or r.get("mpn") not in mpns or _blank(r.get("rank")) or _blank(r.get("reason")):
                    errs.append(f"ranking[{i}]: {{mpn(parts 안), rank, reason}}이어야 함")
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
