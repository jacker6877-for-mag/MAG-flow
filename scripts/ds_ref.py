"""근거 묶음(shared/ds/<mpn>/ref.yaml, extract.yaml)과 회로 쪽 계산 검사(calc.yaml) 도구.
사용: python scripts/ds_ref.py lint <shared/ds/mpn> [--pdf 문서id=pdf경로]...
      python scripts/ds_ref.py calc <calc.yaml> --ds <shared/ds 루트> [--json]
lint: 형식 검사. --pdf를 주면 sha256과, 그 문서를 가리키는 quote가 그 쪽 글자에 있는지도 대조한다.
calc: 식(R4)을 다시 계산해 적힌 값·판정과 대조하고, R1~R3 항목의 ref가 실제로 있는지 본다.
종료 코드: 0 = 정상(위반·근거 없음 판정이 있어도 0), 1 = 형식·대조 문제, 2 = 사용법·파일 없음.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import yaml

try:
    from scripts import spice_model as sm, ds_figure
except ImportError:  # python scripts/ds_ref.py 로 직접 실행
    import spice_model as sm
    import ds_figure

KINDS = ("datasheet", "app_note", "evm", "other")
BASES = ("R1", "R2", "R3", "R4", "R5")
VERDICTS = ("pass", "violation", "no_basis")
QUOTE_MAX = 80
DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")
SHA = re.compile(r"[0-9a-fA-F]{64}$")
R4_KEYS = ("names", "expr", "compare", "limit", "value", "limit_value")


def _load(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _squash(s):
    return " ".join(str(s).split()).lower()


# ---- lint ----

def _quote_problems(tag, q):
    if sm._blank(q):
        return [f"{tag}: quote가 비었음"]
    return [f"{tag}: quote가 {QUOTE_MAX}자를 넘음 ({len(q)}자)"] if len(q) > QUOTE_MAX else []


def lint(ds_dir, pdfs=None, stats=None):
    """문제 목록. pdfs = {문서 id: pdf 경로}. stats가 dict면 stats["unverified"]에 대조하지 못한 quote 수."""
    d = Path(ds_dir)
    pdfs = pdfs or {}
    out = []
    try:
        ex = _load(d / "extract.yaml")
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        ex, out = None, [f"extract.yaml을 읽을 수 없음: {e}"]
    if ex is not None:
        out += sm._extract_problems(ex)[0]
    try:
        ref = _load(d / "ref.yaml")
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        return out + [f"ref.yaml을 읽을 수 없음: {e}"]
    if not isinstance(ref, dict):
        return out + ["ref.yaml 최상위가 매핑이 아님"]
    if sm._blank(ref.get("mpn")):
        out.append("ref: mpn 없음")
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
            quotes.append((tag, doc, page, quote, [f"{v:g}" for v in vals if sm._num(v)]))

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

    for tag, _, _, quote, nums in quotes:  # 형식 검사: PDF 없이도 수치가 quote에 숫자 경계로 있어야 함
        out += [f"{tag}: 수치가 quote에 없음: {v}" for v in nums
                if not re.search(rf"(?<![\d.]){re.escape(v)}(?!\d|\.\d)", quote)]
    if pdfs:
        _pdf_problems(docs, pdfs, quotes, out)
    if stats is not None:
        stats["unverified"] = sum(1 for q in quotes if q[1] not in pdfs)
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
    seen = set()
    for n, c in enumerate(cl):
        if not isinstance(c, dict):
            problems.append(f"calc: checks[{n}]가 매핑이 아님")
            continue
        cid = c.get("id")
        tag = cid if not sm._blank(cid) else f"checks[{n}]"
        if sm._blank(cid):
            problems.append(f"calc: {tag}에 id 없음")
        elif cid in seen:
            problems.append(f"calc: id 중복: {cid}")
        seen.add(cid)
        p = []
        for k, ok in (("class", c.get("class") in sm.CLASSES), ("basis", c.get("basis") in BASES), ("verdict", c.get("verdict") in VERDICTS)):
            if not ok:
                p.append(f"{k}가 목록 밖: {c.get(k)!r}")
        for k in ("part", "what"):
            if sm._blank(c.get(k)):
                p.append(f"{k}가 비었음")
        item = {"id": cid, "basis": c.get("basis"), "class": c.get("class"), "verdict": c.get("verdict")}
        if c.get("basis") == "R4":
            item.update(_r4(c, rows_of, p))
        elif c.get("verdict") != "no_basis" or "ref" in c:
            _ref(c, rows_of, bundle, p)
        if c.get("verdict") == "no_basis" and sm._blank(c.get("note")):
            p.append("no_basis인데 note(사유)가 없음")
        problems += [f"calc {tag}: {x}" for x in p]
        items.append(item)
    return {"problems": problems, "items": items, "summary": _summary(items)}


def _r4(c, rows_of, p):
    for k in R4_KEYS:
        if c.get(k) in (None, ""):
            p.append(f"R4에 {k} 없음")
    if c.get("compare") not in ("ge", "le"):
        p.append(f"compare가 ge|le가 아님: {c.get('compare')!r}")
    names, vals, typ = c.get("names"), {}, False
    if not isinstance(names, dict):
        p.append("names가 매핑이 아님")
        names = {}
    for nm, s in names.items():
        if not isinstance(s, dict):
            p.append(f"이름 {nm}이 매핑이 아님")
        elif "row" in s:
            rows = rows_of(s.get("mpn"))
            try:
                if rows is None:
                    raise ValueError(f"{s.get('mpn')}의 extract.yaml을 읽을 수 없음")
                sc = s.get("scale", 1)
                if not sm._num(sc) or sc == 0:
                    raise ValueError(f"scale이 0이 아닌 유한한 수가 아님: {sc!r}")
                vals[nm] = sm._cell(rows, s["row"], s.get("col")) * sc
            except (ValueError, TypeError) as e:
                p.append(f"이름 {nm}: {e}")
            typ |= s.get("col") == "typ"
        elif sm._num(s.get("value")) and not sm._blank(s.get("source")):
            vals[nm] = s["value"]
        else:
            p.append(f"이름 {nm}: 회로 값은 숫자 value와 출처 source가 필요함")
    res = {"uses_typ": typ}
    try:
        v, lim = sm._formula(c.get("expr"), vals), sm._formula(c.get("limit"), vals)
    except ValueError as e:
        p.append(f"식: {e}")
        return res
    for k, got in (("value", v), ("limit_value", lim)):
        if not sm._num(c.get(k)) or not _close(got, c[k]):
            p.append(f"{k}: 적힌 {c.get(k)!r}, 다시 계산한 값 {got:g}")
    ok = v >= lim if c.get("compare") == "ge" else v <= lim
    res.update(value=v, limit_value=lim, margin=(v - lim) if c.get("compare") == "ge" else (lim - v),
               verdict="pass" if ok else "violation")
    if res["verdict"] != c.get("verdict"):
        p.append(f"verdict: 적힌 {c.get('verdict')}, 다시 낸 판정 {res['verdict']}")
    return res


def _ref(c, rows_of, bundle, p):
    r = c.get("ref")
    if c.get("verdict") != "no_basis":
        for k in ("observed", "observed_source"):
            if sm._blank(c.get(k)):
                p.append(f"{k}가 비었음")
    if c.get("basis") == "R5" and r is None:
        if c.get("verdict") == "pass" and sm._blank(c.get("note")):
            p.append("R5 pass는 ref 또는 note(참고 설계의 문서·경로)가 필요함")
        return
    if not isinstance(r, dict):
        p.append("ref가 없음")
        return
    mpn, b = r.get("mpn"), c.get("basis")
    if b == "R1":
        rows = rows_of(mpn)
        if rows is None or r.get("row") not in rows:
            p.append(f"ref: {mpn}의 extract.yaml에 줄 {r.get('row')!r}이 없음")
        return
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
        if c.get("same") is False and c.get("verdict") == "pass" and sm._blank(c.get("note")):
            p.append("전형 회로와 다른데 pass이고 note(사유)가 없음")


def _summary(items):
    n = lambda v: sum(1 for i in items if i.get("verdict") == v)
    return {"pass": n("pass"), "violation": n("violation"), "no_basis": n("no_basis"),
            "typ": sum(1 for i in items if i.get("uses_typ"))}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lint", help="근거 묶음 형식·quote 검사")
    s.add_argument("ds_dir", type=Path)
    s.add_argument("--pdf", action="append", default=[], metavar="ID=PDF")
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
        pr = lint(a.ds_dir, pdfs, st)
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
            line = f"{i['id']} {i['basis']} {i['class']} {i['verdict']}"
            if "margin" in i:
                line += f"  값 {i['value']:g} 한계 {i['limit_value']:g} 여유 {i['margin']:g}"
            print(line)
        print("\n".join(r["problems"]))
        print(f"통과 {s['pass']}, 위반 {s['violation']}, 근거 없음 {s['no_basis']}, 전형값 사용 {s['typ']}")
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
