"""근거 묶음(shared/ds/<mpn>/ref.yaml, extract.yaml)과 회로 쪽 계산 검사(calc.yaml) 도구.
사용: python scripts/ds_ref.py lint <shared/ds/mpn> [--pdf 문서id=pdf경로]... [--strict]
      python scripts/ds_ref.py calc <calc.yaml> --ds <shared/ds 루트> [--json]
lint: 형식 검사. --pdf를 주면 sha256과, 그 문서를 가리키는 quote가 그 쪽 글자에 있는지도 대조한다.
      --strict면 대조하지 못한 quote가 있는 것도 문제로 본다.
calc: 식(R4)과 숫자로 적은 정격(R1)을 다시 판정해 적힌 값·판정과 대조하고, ref가 실제로 있는지,
      전형 회로 조건 밖의 R2 통과에 받침 항목이 있는지 본다. 쓰는 묶음마다 lint를 돌린다.
종료 코드: 0 = 정상(위반·근거 없음 판정이 있어도 0), 1 = 형식·대조 문제, 2 = 사용법·파일 없음.
"""
import argparse
import ast
import hashlib
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

import yaml

try:
    from scripts import spice_model as sm, ds_figure
except ImportError:  # python scripts/ds_ref.py 로 직접 실행
    import spice_model as sm
    import ds_figure

KINDS = ("datasheet", "app_note", "evm", "other")
BASES = ("R1", "R2", "R3", "R4", "R5")
VERDICTS = ("pass", "violation", "no_basis", "info")
FLAGS = ("typ", "unchecked")
NAME_KINDS = {"circuit": (), "min": ("unchecked",), "max": ("unchecked",),
              "typ": ("typ", "unchecked"), "curve": ("typ", "unchecked")}
QUOTE_MAX = 80
DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")
SHA = re.compile(r"[0-9a-fA-F]{64}$")
R1_NUMS = ("observed_max", "observed_min")
R4_KEYS = ("names", "expr", "compare", "limit", "value", "limit_value")
R1_TABLES = ("abs_max", "recommended")


def _pow10(x):
    return sm._num(x) and x > 0 and abs(math.log10(x) - round(math.log10(x))) <= 1e-9


def _hand_constant(*exprs):
    """식에 0과 10의 거듭제곱이 아닌 숫자 상수가 있는지."""
    for e in exprs:
        try:
            nodes = ast.walk(ast.parse(e, mode="eval")) if isinstance(e, str) else ()
        except (SyntaxError, RecursionError, MemoryError):
            continue
        if any(isinstance(n, ast.Constant) and sm._num(n.value) and n.value != 0 and not _pow10(n.value)
               for n in nodes):
            return True
    return False


def _unit(u):
    return "".join(str(u).replace("\u00b5", "\u03bc").split())


def _load(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


HYPHENS = re.compile("[\u2010\u2011\u00ad\u2013\u2212]")


def _squash(s):
    s = HYPHENS.sub("-", unicodedata.normalize("NFKC", str(s)))
    s = re.sub(r"(?<=[^\W\d_])-\s+", "-", s)  # 글자 바로 뒤 하이픈의 줄바꿈만 잇는다 (junction-to- ambient)
    return " ".join(s.split()).lower()


def _num_in(v, q):
    """수 v가 정규화한 quote q에 있는지. 양수는 숫자 경계, 단 붙은 -의 앞이 글자·숫자가 아니면(부호) 불일치.
    음수는 - 뒤 공백 0~1개 다음에 본다. 한계: 음수는 범위 "3.3v-5v"에도 맞고, 양수는 "2.5 -5.5"의 5.5에 안 맞는다."""
    head = r"- ?" if v < 0 else r"(?<![\d.])(?<!\W-)(?<!^-)"
    return re.search(head + re.escape(f"{abs(v):g}") + r"(?!\d|\.\d)", q) is not None


# ---- lint ----

def _quote_problems(tag, q):
    if sm._blank(q):
        return [f"{tag}: quote가 비었음"]
    return [f"{tag}: quote가 {QUOTE_MAX}자를 넘음 ({len(q)}자)"] if len(q) > QUOTE_MAX else []


def lint(ds_dir, pdfs=None, stats=None, strict=False):
    """문제 목록. pdfs = {문서 id: pdf 경로}. stats가 dict면 stats["unverified"]에 대조하지 못한 quote 수.
    strict면 대조하지 못한 quote가 있는 것도 문제."""
    d = Path(ds_dir)
    pdfs = pdfs or {}
    out = []
    try:
        ex = _load(d / "extract.yaml")
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        ex, out = None, [f"extract.yaml을 읽을 수 없음: {e}"]
    if ex is not None:
        out += sm._extract_problems(ex)[0]
        if isinstance(ex, dict) and not sm._blank(ex.get("mpn")) and str(ex["mpn"]) != d.name:
            out.append(f"extract: mpn {ex['mpn']!r}이 폴더 이름 {d.name!r}과 다름")
    try:
        ref = _load(d / "ref.yaml")
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        return out + [f"ref.yaml을 읽을 수 없음: {e}"]
    if not isinstance(ref, dict):
        return out + ["ref.yaml 최상위가 매핑이 아님"]
    if sm._blank(ref.get("mpn")):
        out.append("ref: mpn 없음")
    elif str(ref["mpn"]) != d.name:
        out.append(f"ref: mpn {ref['mpn']!r}이 폴더 이름 {d.name!r}과 다름")
    if sm._blank(ref.get("searched")):
        out.append("ref: searched(응용 노트를 찾은 방법과 결과)가 비었음")

    docs, quotes = {}, []  # quotes: (태그, doc, page, quote, 숫자 목록)

    def need_doc(tag, k, v):
        if v is not None and v not in docs:
            out.append(f"{tag}: {k}가 documents에 없음: {v!r}")

    dl = ref.get("documents")
    if not isinstance(dl, list):
        out.append("ref: documents가 목록이 아님")
        dl = []
    for n, x in enumerate(dl):
        tag = f"documents[{n}]"
        if not isinstance(x, dict):
            out.append(f"ref: {tag}가 매핑이 아님")
            continue
        if sm._blank(x.get("id")):
            out.append(f"ref: {tag}에 id 없음")
        elif x["id"] in docs:
            out.append(f"ref: documents id 중복: {x['id']}")
        else:
            docs[x["id"]] = x
            tag = x["id"]
        if x.get("kind") not in KINDS:
            out.append(f"ref: {tag}.kind가 {'|'.join(KINDS)}이 아님: {x.get('kind')!r}")
        if sm._blank(x.get("title")):
            out.append(f"ref: {tag}.title이 비었음")
        if not (isinstance(x.get("retrieved"), str) and DATE.match(x["retrieved"])):
            out.append(f"ref: {tag}.retrieved가 YYYY-MM-DD가 아님: {x.get('retrieved')!r}")
        if x.get("sha256") is not None and not (isinstance(x["sha256"], str) and SHA.match(x["sha256"])):
            out.append(f"ref: {tag}.sha256이 64자 16진수가 아님")
    if not any(x.get("kind") == "datasheet" for x in docs.values()):
        out.append("ref: datasheet 문서가 없음")

    def src(tag, doc, page, quote, vals=()):
        need_doc(tag, "doc", doc)
        if not sm._page_ok(page):
            out.append(f"{tag}: page가 1 이상의 정수가 아님: {page!r}")
        out.extend(_quote_problems(tag, quote))
        if isinstance(quote, str) and doc in docs and sm._page_ok(page):
            quotes.append((tag, doc, page, quote, [v for v in vals if sm._num(v)]))

    def seq(tag, v):
        if not isinstance(v, list):
            out.append(f"ref: {tag}가 목록이 아님")
            return []
        return v

    tl, ids = seq("typical", ref.get("typical")), set()
    if not tl and sm._blank(ref.get("typical_none")):
        out.append("ref: typical이 비었는데 typical_none 사유가 없음")
    for n, t in enumerate(tl):
        tag = f"typical[{n}]"
        if not isinstance(t, dict):
            out.append(f"ref: {tag}가 매핑이 아님")
            continue
        if sm._blank(t.get("id")):
            out.append(f"ref: {tag}에 id 없음")
        else:
            if t["id"] in ids:
                out.append(f"ref: typical id 중복: {t['id']}")
            ids.add(t["id"])
            tag = t["id"]
        need_doc(f"ref: {tag}", "doc", t.get("doc"))
        if "conditions" in t:
            out += _conditions_problems(f"ref: {tag}.conditions", t["conditions"])
        if not (isinstance(t.get("conditions"), dict) and t["conditions"]) and sm._blank(t.get("conditions_none")):
            out.append(f"ref: {tag}에 conditions(비어 있지 않은 매핑)도 conditions_none(사유)도 없음")
        if sm._blank(t.get("figure")):
            out.append(f"ref: {tag}.figure가 비었음")
        if not sm._page_ok(t.get("page")):
            out.append(f"ref: {tag}.page가 1 이상의 정수가 아님: {t.get('page')!r}")
        for n2, p in enumerate(seq(f"{tag}.parts", t.get("parts"))):
            if not isinstance(p, dict) or sm._blank(p.get("name")):
                out.append(f"ref: {tag}.parts[{n2}]에 name 없음")
                continue
            if not isinstance(p.get("required"), bool):
                out.append(f"ref: {tag}.parts {p['name']}: required가 bool이 아님")
            if "value" in p and not sm._num(p["value"]):
                out.append(f"ref: {tag}.parts {p['name']}: value가 숫자가 아님")
            src(f"ref: {tag}.parts {p['name']}", t.get("doc"), t.get("page"), p.get("quote"), [p.get("value")])
        for n2, p in enumerate(seq(f"{tag}.pins", t.get("pins"))):
            if not isinstance(p, dict) or sm._blank(p.get("pin")) or sm._blank(p.get("connect")):
                out.append(f"ref: {tag}.pins[{n2}]에 pin·connect 없음")
                continue
            if not isinstance(p.get("conditions_apply", True), bool):
                out.append(f"ref: {tag}.pins {p['pin']}: conditions_apply가 bool이 아님")
            src(f"ref: {tag}.pins {p['pin']}", t.get("doc"), p.get("page"), p.get("quote"))

    ids = set()
    for n, g in enumerate(seq("guidelines", ref.get("guidelines"))):
        tag = f"guidelines[{n}]"
        if not isinstance(g, dict):
            out.append(f"ref: {tag}가 매핑이 아님")
            continue
        if sm._blank(g.get("id")):
            out.append(f"ref: {tag}에 id 없음")
        else:
            if g["id"] in ids:
                out.append(f"ref: guidelines id 중복: {g['id']}")
            ids.add(g["id"])
            tag = g["id"]
        if g.get("class") not in sm.CLASSES:
            out.append(f"ref: {tag}.class가 목록 밖: {g.get('class')!r}")
        if sm._blank(g.get("text")):
            out.append(f"ref: {tag}.text가 비었음")
        vals = [g[k] for k in sm.VALS if k in g]
        for k in sm.VALS:
            if k in g and not sm._num(g[k]):
                out.append(f"ref: {tag}.{k}가 유한한 수가 아님: {g[k]!r}")
        if vals and sm._blank(g.get("unit")):
            out.append(f"ref: {tag}.unit이 비었음")
        s = g.get("source")
        if not isinstance(s, dict):
            out.append(f"ref: {tag}.source가 없음")
            continue
        src(f"ref: {tag}.source", s.get("doc"), s.get("page"), s.get("quote"), vals)

    pm = ref.get("pinmap")
    if pm is not None and not isinstance(pm, list):
        out.append("ref: pinmap가 목록이 아님")
    nums_seen, ds_id = set(), next((i for i, x in docs.items() if x.get("kind") == "datasheet"), None)
    for n, x in enumerate(pm if isinstance(pm, list) else []):
        tag = f"ref: pinmap[{n}]"
        if not isinstance(x, dict) or not (isinstance(x.get("num"), str) and x["num"].strip()):
            out.append(f"{tag}: num이 글자가 아님 (따옴표로 감싼 핀 번호)")
            continue
        if x["num"] in nums_seen:
            out.append(f"{tag}: num 중복: {x['num']}")
        nums_seen.add(x["num"])
        if sm._blank(x.get("name")):
            out.append(f"{tag}: name이 비었음")
        if not sm._page_ok(x.get("page")):
            out.append(f"{tag}: page가 1 이상의 정수가 아님: {x.get('page')!r}")
        elif ds_id in pdfs and Path(pdfs[ds_id]).is_file():  # 데이터시트 PDF가 있으면 쪽이 문서 안에 있어야 함
            try:
                ds_figure.text(pdfs[ds_id], x["page"])
            except (IndexError, ValueError, RuntimeError, TypeError) as e:
                out.append(f"{tag}: {ds_id} p.{x['page']}을 읽을 수 없음: {e}")

    for tag, _, _, quote, nums in quotes:  # 형식 검사: PDF 없이도 수치가 quote에 숫자 경계로 있어야 함
        out += [f"{tag}: 수치가 quote에 없음: {v:g}" for v in nums if not _num_in(v, _squash(quote))]
    if pdfs:
        _pdf_problems(docs, pdfs, quotes, out)
    unverified = sum(1 for q in quotes if q[1] not in pdfs)
    if strict and unverified:
        out.append(f"미확인 quote {unverified}개 (--strict)")
    if stats is not None:
        stats["unverified"] = unverified
    return out


def _conditions_problems(tag, conds):
    if not isinstance(conds, dict):
        return [f"{tag}가 매핑 {{이름: {{min?, max?, unit}}}}이 아님 (글은 conditions_note에): {conds!r}"]
    out = []
    for nm, cd in conds.items():
        if not isinstance(cd, dict):
            out.append(f"{tag}.{nm}이 매핑이 아님")
            continue
        if not any(k in cd for k in ("min", "max")):
            out.append(f"{tag}.{nm}에 min·max가 없음")
        out += [f"{tag}.{nm}.{k}가 유한한 수가 아님: {cd[k]!r}" for k in ("min", "max") if k in cd and not sm._num(cd[k])]
        if sm._blank(cd.get("unit")):
            out.append(f"{tag}.{nm}.unit이 비었음")
    return out


def _pdf_problems(docs, pdfs, quotes, out):
    for did, path in pdfs.items():
        if did not in docs:
            out.append(f"--pdf {did}: documents에 없는 문서")
        elif not Path(path).is_file():
            out.append(f"--pdf {did}: 파일이 없음: {path}")
        elif str(docs[did].get("sha256", "")).lower() != hashlib.sha256(Path(path).read_bytes()).hexdigest():
            out.append(f"ref: {did}의 sha256이 PDF 파일과 다름")
    cache = {}
    for tag, doc, page, quote, nums in quotes:
        if doc not in pdfs or not Path(pdfs[doc]).is_file():
            continue
        try:
            if (doc, page) not in cache:
                cache[doc, page] = _squash(ds_figure.text(pdfs[doc], page))
        except (IndexError, ValueError, RuntimeError) as e:
            out.append(f"{tag}: {doc} p.{page}을 읽을 수 없음: {e}")
            continue
        q = _squash(quote)
        if q not in cache[doc, page]:
            out.append(f"{tag}: quote가 {doc} p.{page}에 없음: {quote!r}")


# ---- calc ----

def _close(a, b):
    return abs(a - b) <= 1e-9 if a == 0 or b == 0 else abs(a - b) <= 1e-3 * abs(b)


def calc(calc_path, ds_root):
    """{"problems": [...], "items": [...], "summary": {...}}"""
    root = Path(ds_root)
    problems, items = [], []
    cache = {}

    def bundle(mpn, name):
        """(rows, ref) — 없으면 문제를 적고 None."""
        if (mpn, name) not in cache:
            try:
                cache[mpn, name] = _load(root / str(mpn) / name)
            except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
                cache[mpn, name] = e
        v = cache[mpn, name]
        return None if isinstance(v, Exception) else v, v if isinstance(v, Exception) else None

    def rows_of(mpn):
        ex, err = bundle(mpn, "extract.yaml")
        if err or not isinstance(ex, dict):
            return None
        _, ids, rows = sm._extract_problems(ex)
        return {k: v for k, v in ids.items() if k in rows}

    doc = _load(calc_path)
    cl = doc.get("checks") if isinstance(doc, dict) else None
    if not isinstance(cl, list):
        return {"problems": ["calc: checks가 목록이 아님"], "items": [], "summary": _summary(items)}
    seen, entries, linted = set(), [], {}
    for n, c in enumerate(cl):
        if not isinstance(c, dict):
            problems.append(f"calc: checks[{n}]가 매핑이 아님")
            continue
        cid = c.get("id")
        tag = cid if not sm._blank(cid) else f"checks[{n}]"
        p = []
        if sm._blank(cid):
            p.append("id 없음")
        elif cid in seen:
            p.append("id 중복")
        seen.add(cid)
        for k, ok in (("class", c.get("class") in sm.CLASSES), ("basis", c.get("basis") in BASES), ("verdict", c.get("verdict") in VERDICTS)):
            if not ok:
                p.append(f"{k}가 목록 밖: {c.get(k)!r}")
        for k in ("part", "what"):
            if sm._blank(c.get(k)):
                p.append(f"{k}가 비었음")
        v = c.get("verdict")
        item = {"id": cid, "basis": c.get("basis"), "class": c.get("class"), "verdict": v}
        flags = set()
        if c.get("basis") == "R4":
            if v == "info":
                p.append("R4에는 info를 쓸 수 없음")
            item.update(_r4(c, rows_of, bundle, flags, p))
        elif v not in ("no_basis", "info") or "ref" in c or any(k in c for k in R1_NUMS):
            item.update(_ref(c, rows_of, bundle, flags, p))
        if v in ("no_basis", "info") and sm._blank(c.get("note")):
            p.append(f"{v}인데 note(사유)가 없음")
        mpns = [s.get("mpn") for s in (c["names"].values() if isinstance(c.get("names"), dict) else ())
                if isinstance(s, dict) and ("row" in s or "guideline" in s)]
        mpns += [c["ref"].get("mpn")] if isinstance(c.get("ref"), dict) else []
        for m in dict.fromkeys(m for m in mpns if not sm._blank(m)):
            if m not in linted:
                linted[m] = lint(root / m)
                problems += [f"묶음 {m}: {x}" for x in linted[m]]
            if linted[m]:
                p.append(f"묶음 {m}에 문제가 있음")
        item["flags"] = [f for f in FLAGS if f in flags]
        if p:
            item["verdict"] = None
        entries.append((tag, c, item, p))
    # 받침은 모든 항목을 판정한 뒤, 결과 판정이 pass인 R3·R4만 인정한다
    done = {i["id"]: i for _, _, i, _ in entries if isinstance(i["id"], str)}
    for tag, c, item, p in entries:
        if item.get("outside") and c.get("verdict") == "pass":
            bb = c.get("backed_by")
            if not (isinstance(bb, list) and bb):
                p.append(f"전형 회로 조건 밖({', '.join(map(str, item['outside']))})인데 pass이고 backed_by가 없음")
            for x in bb if isinstance(bb, list) else []:
                o = done.get(x) if isinstance(x, str) else None
                if x == c.get("id"):
                    p.append(f"backed_by {x!r}: 자기 자신을 가리킴")
                elif not (o and o["basis"] in ("R3", "R4") and o["verdict"] == "pass"):
                    p.append(f"backed_by {x!r}: 같은 파일에서 판정이 pass인 R3·R4 항목이 아님")
                else:  # 받침의 표시는 받쳐진 판정에도 남는다
                    item["flags"] = [f for f in FLAGS if f in item["flags"] or f in o["flags"]]
            if p:
                item["verdict"] = None
    for tag, _, item, p in entries:
        problems += [f"calc {tag}: {x}" for x in p]
        items.append(item)
    return {"problems": problems, "items": items, "summary": _summary(items)}


def _guideline(bundle, mpn, gid, field):
    ref, _ = bundle(mpn, "ref.yaml")
    gl = ref.get("guidelines") if isinstance(ref, dict) else None
    g = next((g for g in gl if isinstance(g, dict) and g.get("id") == gid), None) if isinstance(gl, list) else None
    if g is None:
        raise ValueError(f"{mpn}의 ref.yaml에 지침 {gid!r}이 없음")
    if field not in sm.VALS or not sm._num(g.get(field)):
        raise ValueError(f"지침 {gid}의 field {field!r}이 min|typ|max가 아니거나 숫자가 아님")
    return g[field]


def _r4(c, rows_of, bundle, flags, p):
    for k in R4_KEYS:
        if c.get(k) in (None, ""):
            p.append(f"R4에 {k} 없음")
    if c.get("compare") not in ("ge", "le"):
        p.append(f"compare가 ge|le가 아님: {c.get('compare')!r}")
    names, vals, direct = c.get("names"), {}, False
    if not isinstance(names, dict):
        p.append("names가 매핑이 아님")
        names = {}
    for nm, s in names.items():
        if not isinstance(s, dict):
            p.append(f"이름 {nm}이 매핑이 아님")
        elif "row" in s or "guideline" in s:
            direct = True
            try:
                sc = s.get("scale", 1)
                if not sm._num(sc) or sc <= 0:
                    raise ValueError(f"scale이 0보다 큰 유한한 수가 아님: {sc!r}")
                if not _pow10(sc):
                    raise ValueError(f"scale이 10의 거듭제곱이 아님: {sc!r}")
                if "row" in s:
                    rows, col = rows_of(s.get("mpn")), s.get("col")
                    if rows is None:
                        raise ValueError(f"{s.get('mpn')}의 extract.yaml을 읽을 수 없음")
                    x = sm._cell(rows, s["row"], col)
                else:
                    col = s.get("field")
                    x = _guideline(bundle, s.get("mpn"), s["guideline"], col)
                vals[nm] = x * sc
                if col == "typ":
                    flags.add("typ")
            except (ValueError, TypeError) as e:
                p.append(f"이름 {nm}: {e}")
        elif s.get("kind") in NAME_KINDS and sm._num(s.get("value")) and not sm._blank(s.get("source")):
            vals[nm] = s["value"]
            flags.update(NAME_KINDS[s["kind"]])
        else:
            p.append(f"이름 {nm}: 손으로 적은 값은 숫자 value, 출처 source, kind({'|'.join(NAME_KINDS)})가 필요함")
    if not direct or _hand_constant(c.get("expr"), c.get("limit")):
        flags.add("unchecked")
    res = {}
    try:
        v, lim = sm._formula(c.get("expr"), vals), sm._formula(c.get("limit"), vals)
    except ValueError as e:
        p.append(f"식: {e}")
        return res
    same = lambda a, b: abs(a - b) <= 1e-12 * max(abs(a), abs(b))
    for nm in names:  # 값을 1%(0이면 +1) 흔들어 식의 결과가 그대로면 장식 이름
        x = vals.get(nm)
        try:
            bumped = {**vals, nm: x * 1.01 if x else 1} if x is not None else None
            if bumped is None or not (same(v, sm._formula(c["expr"], bumped)) and same(lim, sm._formula(c["limit"], bumped))):
                continue
        except ValueError:
            continue
        p.append(f"이름 {nm}: 식의 결과에 영향이 없음")
    for k, got in (("value", v), ("limit_value", lim)):
        if not sm._num(c.get(k)) or not _close(got, c[k]):
            p.append(f"{k}: 적힌 {c.get(k)!r}, 다시 계산한 값 {got:g}")
    ok = v >= lim if c.get("compare") == "ge" else v <= lim
    res.update(value=v, limit_value=lim, margin=(v - lim) if c.get("compare") == "ge" else (lim - v),
               verdict="pass" if ok else "violation")
    if res["verdict"] != c.get("verdict"):
        p.append(f"verdict: 적힌 {c.get('verdict')}, 다시 낸 판정 {res['verdict']}")
    return res


def _ref(c, rows_of, bundle, flags, p):
    """R1·R2·R3·R5 항목. 결과 항목에 더할 dict."""
    r, b, v, res = c.get("ref"), c.get("basis"), c.get("verdict"), {}
    judged = v not in ("no_basis", "info")
    if judged:
        for k in ("observed_source",) if b == "R1" else ("observed", "observed_source"):
            if sm._blank(c.get(k)):
                p.append(f"{k}가 비었음")
    if b == "R5":
        if v == "pass":
            flags.add("unchecked")
        if r is None:
            if v == "pass" and sm._blank(c.get("note")):
                p.append("R5 pass는 ref 또는 note(참고 설계의 문서·경로)가 필요함")
            return res
    if not isinstance(r, dict):
        p.append("ref가 없음")
        return res
    mpn = r.get("mpn")
    if b == "R1":
        rows = rows_of(mpn)
        row = rows.get(r.get("row")) if rows else None
        if row is None:
            p.append(f"ref: {mpn}의 extract.yaml에 줄 {r.get('row')!r}이 없음")
        elif row.get("table") not in R1_TABLES:
            p.append(f"ref: 줄 {r.get('row')}의 표가 정격·권장({'|'.join(R1_TABLES)})이 아님: {row.get('table')!r}")
        if judged or any(k in c for k in R1_NUMS):
            res.update(_r1(c, row, r.get("row"), flags, p))
        return res
    ref, err = bundle(mpn, "ref.yaml")
    if err or not isinstance(ref, dict):
        p.append(f"ref: {mpn}의 ref.yaml을 읽을 수 없음")
    elif b == "R3":
        if r.get("guideline") not in {g.get("id") for g in ref.get("guidelines") or [] if isinstance(g, dict)}:
            p.append(f"ref: guideline {r.get('guideline')!r}이 ref.yaml에 없음")
    elif b == "R2":
        t = next((t for t in ref.get("typical") or [] if isinstance(t, dict) and t.get("id") == r.get("typical")), None)
        if t is None:
            p.append(f"ref: typical {r.get('typical')!r}이 ref.yaml에 없음")
        elif not (r.get("part") in {x.get("name") for x in t.get("parts") or [] if isinstance(x, dict)}
                  or r.get("pin") in {x.get("pin") for x in t.get("pins") or [] if isinstance(x, dict)}):
            p.append(f"ref: typical {r['typical']}에 part {r.get('part')!r}·pin {r.get('pin')!r}이 없음")
        if not isinstance(c.get("same"), bool):
            p.append("R2는 same(bool)이 필수")
        if c.get("same") is False and v == "pass" and sm._blank(c.get("note")):
            p.append("전형 회로와 다른데 pass이고 note(사유)가 없음")
        conds = t.get("conditions") if t else None
        pin = next((x for x in t.get("pins") or [] if isinstance(x, dict) and x.get("pin") == r.get("pin")), None) if t else None
        if pin is not None and pin.get("conditions_apply") is False:
            conds = None  # 조건과 무관한 핀(접지 등)은 at을 요구하지 않는다
        if isinstance(conds, dict) and v not in ("no_basis", "info"):
            res.update(_r2_at(c, conds, p))
    return res


def _r1(c, row, rid, flags, p):
    nums = {k: c[k] for k in R1_NUMS if k in c}
    if not nums:
        if sm._blank(c.get("observed")):
            p.append("R1은 observed_min·observed_max(숫자) 또는 observed(글)가 필요함")
        else:
            flags.add("unchecked")  # 글로 적은 관측값은 다시 판정하지 않는다
        return {}
    margins = []
    if sm._blank(c.get("observed_unit")):
        p.append("observed_unit이 비었음 (숫자 R1은 줄의 단위를 적는다)")
    elif row is not None and _unit(c["observed_unit"]) != _unit(row.get("unit")):
        p.append(f"observed_unit {c['observed_unit']!r}이 줄 {rid}의 단위 {row.get('unit')!r}와 다름")
    if row is not None and len(nums) == 1 and all(sm._num(row.get(k)) for k in ("min", "max")):
        flags.add("unchecked")  # 줄은 양쪽 한계인데 한쪽만 비교했다
    for k, x in nums.items():
        col = k[len("observed_"):]
        if not sm._num(x):
            p.append(f"{k}가 유한한 수가 아님: {x!r}")
        elif row is not None and not sm._num(row.get(col)):
            p.append(f"ref: 줄 {rid}에 {col} 칸이 없음 ({k}와 비교할 수 없음)")
        elif row is not None:
            margins.append(row[col] - x if col == "max" else x - row[col])
    if c.get("verdict") not in ("pass", "violation"):
        p.append(f"숫자 관측값이 있는 R1은 verdict가 pass|violation이어야 함 (적힌 {c.get('verdict')})")
    if len(margins) != len(nums):
        return {}
    res = {"margin": min(margins), "verdict": "pass" if min(margins) >= 0 else "violation"}
    if c.get("verdict") in ("pass", "violation") and res["verdict"] != c.get("verdict"):
        p.append(f"verdict: 적힌 {c.get('verdict')}, 다시 낸 판정 {res['verdict']}")
    return res


def _r2_at(c, conds, p):
    at = c.get("at") if isinstance(c.get("at"), dict) else {}
    outside = []
    for nm, cd in conds.items():
        rg = at.get(nm)
        if not (isinstance(rg, list) and len(rg) == 2 and all(sm._num(x) for x in rg) and rg[0] <= rg[1]):
            p.append(f"at.{nm}: 전형 회로 조건이 있어 [lo, hi](숫자 둘, lo ≤ hi)가 필요함: {rg!r}")
        elif isinstance(cd, dict) and ((sm._num(cd.get("min")) and rg[0] < cd["min"])
                                       or (sm._num(cd.get("max")) and rg[1] > cd["max"])):
            outside.append(nm)
    return {"outside": outside} if outside else {}


def _summary(items):
    ps = [i for i in items if i["verdict"] == "pass"]
    n = lambda v: sum(1 for i in items if i["verdict"] == v)
    f = lambda k: sum(1 for i in ps if k in i["flags"])
    return {"pass": len(ps), "pass_tool": sum(1 for i in ps if "margin" in i), "pass_weak": sum(1 for i in ps if i["flags"]), "typ": f("typ"),
            "unchecked": f("unchecked"), "violation": n("violation"), "no_basis": n("no_basis"),
            "info": n("info"), "error": n(None)}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lint", help="근거 묶음 형식·quote 검사")
    s.add_argument("ds_dir", type=Path)
    s.add_argument("--pdf", action="append", default=[], metavar="ID=PDF")
    s.add_argument("--strict", action="store_true", help="대조하지 못한 quote가 있으면 문제")
    s = sub.add_parser("calc", help="계산 검사 파일 대조")
    s.add_argument("calc_yaml", type=Path)
    s.add_argument("--ds", type=Path, required=True)
    s.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "lint":
        pdfs = dict(x.split("=", 1) for x in a.pdf if "=" in x)
        if len(pdfs) != len(a.pdf):
            ap.error("--pdf는 id=경로 형식")
        if not a.ds_dir.is_dir():
            print(f"폴더가 아님: {a.ds_dir}")
            return 2
        st = {}
        pr = lint(a.ds_dir, pdfs, st, a.strict)
        print("\n".join(pr) if pr else "문제 없음")
        print(f"미확인 quote {st['unverified']}개")
        return 1 if pr else 0
    if not a.calc_yaml.is_file() or not a.ds.is_dir():
        print(f"파일·폴더가 없음: {a.calc_yaml if not a.calc_yaml.is_file() else a.ds}")
        return 2
    try:
        r = calc(a.calc_yaml, a.ds)
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        print(f"calc.yaml을 읽을 수 없음: {e}")
        return 2
    s = r["summary"]
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        for i in r["items"]:
            line = f"{i['id']} {i['basis']} {i['class']} {i['verdict'] or '검사 실패'}"
            if "value" in i:
                line += f"  값 {i['value']:g} 한계 {i['limit_value']:g}"
            if "margin" in i:
                line += f" 여유 {i['margin']:g}"
            if i.get("outside"):
                line += f"  전형 조건 밖: {', '.join(map(str, i['outside']))}"
            if i["flags"]:
                line += f" [{','.join(i['flags'])}]"
            print(line)
        print("\n".join(r["problems"]))
        print(f"통과 {s['pass']} (도구 재판정 {s['pass_tool']}, 약한 근거 {s['pass_weak']}: 전형·곡선 {s['typ']}, 대조 안 됨 {s['unchecked']}), "
              f"위반 {s['violation']}, 근거 없음 {s['no_basis']}, 사실 기록 {s['info']}, 검사 실패 {s['error']}")
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
