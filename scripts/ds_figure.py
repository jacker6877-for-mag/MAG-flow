"""데이터시트 비교표 도구 (설계 18장). parts 에이전트가 Bash로 이 스크립트만 실행할 수 있다.

  fetch  <url> <out.pdf>                       후보 데이터시트 받기 (http(s)만, %PDF 확인)
  page   <pdf> <page> <out.png> [--dpi 60]      쪽 전체 저해상도 그림 (영역 고르기용)
  text   <pdf> <page>                           기계 확인이 보는 쪽 텍스트 (quote는 여기서 그대로 복사)
  find   <pdf> <text>                           문구가 있는 쪽·좌표 (pt)
  crop   <pdf> <page> <x0,y0,x1,y1> <out.png> [--dpi 200]   그림 자르기 (좌표는 pt)
  verify <compare.yaml>                         칸마다 원문 문구가 PDF 해당 쪽에 있는지 + 필수 항목 → verify.json
  diff   <compare.yaml> <codex_compare.yaml>    Codex 독립 추출과 칸마다 대조 → diff.json
  html   <compare.yaml> <out.html>              비교표 HTML (verify·diff 결과 필요)
  tables <pdf> <page>                           그 쪽의 표를 줄·칸 글자로 출력 (없으면 종료 1, text로 읽을 것)
  extract <pdf> [<out.tables.yaml>]             표준 절(절대 최대 정격 등)의 표를 한 번에 YAML로 (없으면 표준 출력)

쓰기 경로는 projects/<p>/02-PCB/_temp/ 아래, projects/<p>/02-PCB/05-Datasheet/compare_*.html,
projects/<p>/02-PCB/05-Datasheet/<부품 폴더>/<이름>.tables.yaml만 허용한다.
"""
import base64
import hashlib
import html as H
import json
import os
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
RULES = REPO / "rules" / "parts-compare.md"
SCALE = {"": 1, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}
KINDS = ("min", "typ", "max")


# ---- 경로·입력 ----

def _out_ok(p: Path) -> bool:
    """쓰기 허용 경로: projects/*/02-PCB/_temp/**, 05-Datasheet/compare_*.html, 05-Datasheet/<부품 폴더>/*.tables.yaml."""
    p = p.resolve()
    try:
        rel = p.relative_to((REPO / "projects").resolve()).parts
    except ValueError:
        return False
    if len(rel) < 4 or rel[1] != "02-PCB" or ".." in rel:
        return False
    return (rel[2] == "_temp" or (rel[2] == "05-Datasheet" and len(rel) == 4 and re.fullmatch(r"compare_[\w-]+\.html", rel[3]))
            or (rel[2] == "05-Datasheet" and len(rel) == 5 and rel[4].endswith(".tables.yaml")))


def _out(path) -> Path:
    p = Path(path)
    if not _out_ok(p):
        raise SystemExit(f"쓰기 금지 경로: {path}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _pymupdf():
    import pymupdf  # 지연 import: verify/diff 일부 시험은 PDF 없이도 돈다
    return pymupdf


def rules() -> dict:
    m = re.search(r"```yaml\n(.*?)```", RULES.read_text(encoding="utf-8"), re.S)
    return yaml.safe_load(m.group(1))


def _items(part_class, subclass=None, pair_kind=None) -> list:
    """항목 목록. 조합(pair_kind)은 조합 항목만, Connector는 공통 + 중분류 항목."""
    r = rules()
    if pair_kind:
        return r["pairs"].get(pair_kind) or []
    return r["common"] + (r["classes"].get(part_class) or []) + ((r.get("subclasses") or {}).get(subclass) or [])


def required_ids(part_class, subclass=None, pair_kind=None) -> list[str]:
    return [i["id"] for i in _items(part_class, subclass, pair_kind) if not i.get("calc")]


def labels(part_class, subclass=None, pair_kind=None) -> dict:
    return {i["id"]: i for i in _items(part_class, subclass, pair_kind)}


def _lab(cmp) -> dict:
    return labels(cmp.get("part_class"), cmp.get("subclass"), cmp.get("pair_kind") if cmp.get("pair") else None)


# ---- 배터리 계산 행 (PART-K-BAT01: 여유 계수는 rules/parts-compare.md에서 읽는다) ----

def _cv(x):
    """조건 값: 숫자 또는 {value: 숫자}."""
    return x.get("value") if isinstance(x, dict) else x


def _cellnum(cmp, rid, m):
    """칸의 숫자 하나. 치수는 최악값(max 우선), 없으면 typ/value."""
    for r in cmp.get("rows") or []:
        if r["id"] == rid:
            c = (r.get("cells") or {}).get(m) or {}
            v = next((c[k] for k in ("max", "typ", "value", "min") if isinstance(c.get(k), (int, float))), None)
            return v
    return None


def battery_calc(cmp) -> dict:
    """{mpn: {fits_envelope, required_mah, capacity_margin}} — 계산할 수 없는 값은 None."""
    cond = cmp.get("conditions") or {}
    env = _cv(cond.get("battery_envelope_mm"))
    rt, ma = _cv(cond.get("runtime_h")), _cv(cond.get("avg_current_ma"))
    req = round(rt * ma / rules()["battery"]["discharge_margin"], 3) if isinstance(rt, (int, float)) and isinstance(ma, (int, float)) else None
    out = {}
    for p in cmp.get("parts") or []:
        m = p["mpn"]
        L, W, H = (_cellnum(cmp, k, m) for k in ("pkg_l", "pkg_w", "pkg_h"))
        fits = None
        if env and None not in (L, W, H):
            fits = H <= env[2] and ((L <= env[0] and W <= env[1]) or (L <= env[1] and W <= env[0]))  # 평면 회전 허용
        cap = _cellnum(cmp, "capacity_mah", m)
        out[m] = {"fits_envelope": fits, "required_mah": req,
                  "capacity_margin": None if req is None or cap is None else round(cap - req, 3)}
    return out


def battery_picks(cmp) -> dict:
    """공간 우선(들어가는 것 중 최대 용량), 용량 우선(필요 용량을 채우는 것 중 최소 용량). 없으면 None."""
    calc = battery_calc(cmp)
    cap = {m: _cellnum(cmp, "capacity_mah", m) for m in calc}
    fit = [m for m in calc if calc[m]["fits_envelope"] and cap[m] is not None]
    ok = [m for m in calc if calc[m]["capacity_margin"] is not None and calc[m]["capacity_margin"] >= 0]
    return {"space": max(fit, key=lambda m: cap[m]) if fit else None,
            "capacity": min(ok, key=lambda m: cap[m]) if ok else None}


def battery_warnings(cmp) -> list[str]:
    cond = cmp.get("conditions") or {}
    w = []
    if not _cv(cond.get("battery_envelope_mm")):
        w.append("battery_envelope_mm 없음: 공간 적합(fits_envelope) 계산 불가")
    if not isinstance(_cv(cond.get("runtime_h")), (int, float)) or not isinstance(_cv(cond.get("avg_current_ma")), (int, float)):
        w.append("runtime_h·avg_current_ma 없음: required_mah unresolved (사용 시간과 평균 전류 필요)")
    return w


def _battery_html(cmp, mpns) -> str:
    calc, cond = battery_calc(cmp), cmp.get("conditions") or {}
    f = rules()["battery"]["discharge_margin"]
    td = lambda v: "<td class='warn'>unresolved</td>" if v is None else f"<td>{H.escape(str(v))}</td>"
    inputs = (f"runtime_h={_cv(cond.get('runtime_h'))}, avg_current_ma={_cv(cond.get('avg_current_ma'))}, "
              f"discharge_margin={f} (PART-K-BAT01), envelope={_cv(cond.get('battery_envelope_mm'))} mm")
    rows = "".join(f"<tr><th>{k}</th>{''.join(td(calc[m][k]) for m in mpns)}</tr>" for k in ("fits_envelope", "required_mah", "capacity_margin"))
    pk = battery_picks(cmp)
    pick = (f"<p>(공간 우선) {H.escape(str(pk['space']))} / (용량 우선) {H.escape(str(pk['capacity']))}</p>"
            if pk["space"] != pk["capacity"] else "")
    warn = "".join(f"<p class='mis'>⚠ {H.escape(x)}</p>" for x in battery_warnings(cmp))
    return (f"<h3>Battery computed rows</h3>{warn}<table><tr><th>Item</th>{''.join(f'<th>{H.escape(m)}</th>' for m in mpns)}</tr>{rows}</table>"
            f"<p><small>required_mah = runtime_h × avg_current_ma / discharge_margin; fits_envelope: pkg_l·pkg_w·pkg_h ≤ envelope "
            f"(L·W both orientations); capacity_margin = capacity_mah − required_mah<br>{H.escape(inputs)}</small></p>{pick}")


# ---- 정규화 ----

def norm(s) -> str:
    """원문 비교용: 기호 글꼴 문자(≤ µ ° 등, PDF마다 다름)와 공백을 빼고 영숫자·기본 부호만 남긴다."""
    s = re.sub(r"[−–‑—]", "-", str(s))
    return re.sub(r"-{3,}", "--", re.sub(r"[^0-9a-z.,%+\-=/()<>]", "", s.lower()))  # 점선 리더는 길이가 제각각


def _numtext(x) -> str:
    return getattr(x, "src", None) or (f"{x:g}" if isinstance(x, float) else str(x))  # 3.000처럼 원문 표기 유지


class _Num(float):
    """YAML에 쓰인 표기(src)를 기억하는 실수."""


class _Loader(yaml.SafeLoader):
    pass


def _float(loader, node):
    v = _Num(loader.construct_yaml_float(node))
    v.src = node.value
    return v


_Loader.add_constructor("tag:yaml.org,2002:float", _float)
yaml.SafeDumper.add_representer(_Num, lambda d, v: d.represent_scalar("tag:yaml.org,2002:float", v.src))


BASE_UNITS = ("V", "A", "W", "Hz", "Ω", "F", "s")


def to_base(v, unit) -> float | None:
    """단위 접두어만 환산 (mV→V, µA→A). 계산·대조용. 숫자가 아니면 None."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    u = str(unit or "").strip()
    if len(u) >= 2 and u[0] in SCALE and u[0] and u[1:] in BASE_UNITS:
        return v * SCALE[u[0]]
    return float(v)


# ---- 명령: fetch·page·find·crop ----

def fetch(url, out) -> str:
    import bus_datasheet
    body = bus_datasheet._urllib_get(url)  # http(s)만, 50MB 상한
    if not body.startswith(b"%PDF"):
        raise SystemExit("PDF 아님")
    _out(out).write_bytes(body)
    return str(out)


def page(pdf, n, out, dpi=60) -> str:
    d = _pymupdf().open(pdf)
    d[int(n) - 1].get_pixmap(dpi=int(dpi)).save(str(_out(out)))
    r = d[int(n) - 1].rect
    return f"{out} (쪽 크기 {r.width:.0f}x{r.height:.0f} pt, 그림 px × {72 / int(dpi):.3f} = pt)"


def text(pdf, n) -> str:
    """기계 확인이 보는 쪽 텍스트 그대로 (quote는 여기서 복사한다)."""
    return _pymupdf().open(pdf)[int(n) - 1].get_text()


def find(pdf, text) -> list[str]:
    d = _pymupdf().open(pdf)
    return [f"p{i + 1} {[round(x) for x in r]}" for i, p in enumerate(d) for r in p.search_for(text)]


def crop(pdf, n, box, out, dpi=200) -> str:
    pm = _pymupdf()
    x0, y0, x1, y1 = (float(v) for v in str(box).split(","))
    pm.open(pdf)[int(n) - 1].get_pixmap(dpi=int(dpi), clip=pm.Rect(x0, y0, x1, y1)).save(str(_out(out)))
    return str(out)


# ---- 표 추출: tables·sections·extract ----

STD_SECTIONS = {  # 표준 이름: 찾는 문구(소문자)
    "Absolute Maximum Ratings": ("absolute maximum ratings",),
    "ESD Ratings": ("esd ratings",),
    "Recommended Operating Conditions": ("recommended operating conditions",),
    "Thermal Information": ("thermal information",),
    "Electrical Characteristics": ("electrical characteristics",),
    "Timing Requirements": ("timing requirements",),
    "Switching Characteristics": ("switching characteristics",),
    "Pin Functions": ("pin functions", "pin description", "pin definitions"),
}
MAX_CONT = 6  # 한 절이 이어지는 최대 연속 쪽 수


def _doc(pdf):
    doc = _pymupdf().open(str(pdf))
    if not any(p.get_text().strip() for p in doc):
        raise SystemExit(f"글자 없음(스캔본): {pdf}")
    return doc


def _clean(x) -> str:
    return (x or "").replace("\n", " ").strip()


def _edges(t) -> list[float]:
    """표 칸들의 세로 경계 x 좌표(1.5pt 안은 하나로)."""
    xs = sorted({v for c in t.cells for v in (c[0], c[2])})
    out = [xs[0]]
    for x in xs[1:]:
        if x - out[-1] > 1.5:
            out.append(x)
    return out


def _split_row(pg, t, ri, edges, plain) -> list[str]:
    """한 줄을 열 경계 기준으로 다시 놓는다. 여러 열에 걸친 칸은 그 안의 단어를 가운데 x가 속한 열로 나눈다(글자는 안 고침)."""
    n = len(edges) - 1
    col = lambda x: next((i for i in range(n) if x < edges[i + 1]), n - 1)
    out = [""] * n
    grp, g = [], 0  # 머리 줄 칸 뒤의 None은 그 칸이 옆 열까지 걸친 것
    for k, c in enumerate(t.rows[0].cells):
        g = k if c is not None else g
        grp.append(g)
    for k, c in enumerate(t.rows[ri].cells):
        if c is None:
            continue
        a, b = col(c[0] + 1), col(c[2] - 1)
        if a == b:
            out[a] = plain[k]
            continue
        ws = [w for w in pg.get_text("words", clip=pymupdf_rect(c)) if c[0] <= (w[0] + w[2]) / 2 <= c[2]]
        for i in range(a, b + 1):
            if grp[i] == i or i == a:  # 머리 줄에서 한 칸으로 합쳐진 열들은 글을 쪼개지 않고 첫 열에 둔다
                out[i] = " ".join(w[4] for w in sorted((w for w in ws if grp[col((w[0] + w[2]) / 2)] == grp[i]), key=lambda w: w[5:8]))
    return out


def pymupdf_rect(c):
    return _pymupdf().Rect(*c)


def _page_tables(pg) -> list[dict]:
    """기본 전략의 find_tables만 쓴다(text 전략은 칸 밀림). 칸 글자는 그대로, 줄바꿈만 빈칸.
    세로선 없는 줄은 PyMuPDF가 칸 하나로 합치므로 열 경계로 나눈다. 경계가 열 수와 안 맞으면 나누지 않고 merged 표시."""
    out = []
    for t in pg.find_tables().tables:
        ext = [[_clean(c) for c in r] for r in t.extract()]
        edges = _edges(t)
        ok = len(edges) - 1 == t.col_count and len(t.rows) == len(ext)
        rows = [_split_row(pg, t, i, edges, r) for i, r in enumerate(ext)] if ok else ext
        rows = [r for r in rows if any(r)]
        if rows:
            w = max(t.col_count, max(map(len, rows)))
            d = {"bbox": [round(v) for v in t.bbox], "rows": [r + [""] * (w - len(r)) for r in rows]}
            if not ok:
                d["merged"] = True
            out.append(d)
    return out


def tables(pdf, n) -> list[dict]:
    return _page_tables(_doc(pdf)[int(n) - 1])


def _headings(text) -> str:
    """제목 줄만: 앞의 절 번호(또는 'Table 4-1.' 표 캡션)와 뒤의 (continued)를 뗀 줄 글. 본문에서 언급만 한 쪽은 안 잡힌다."""
    return "\n".join(re.sub(r"\s*\((?:continued|cont\.)\)$", "", re.sub(r"^(?:table\s+)?[\d.-]+\s+", "", ln.strip().lower())) for ln in text.splitlines())


def sections(pdf, _doc_tabs=None) -> list[dict]:
    doc, tabs = _doc_tabs or (_doc(pdf), {})
    txt = [_headings(p.get_text()) for p in doc]
    tb = lambda i: tabs.setdefault(i, _page_tables(doc[i]))
    has = lambda i: {t for t, ph in STD_SECTIONS.items() if any(x in txt[i].splitlines() for x in ph)}
    out = {}
    for i in range(len(doc)):
        here = has(i)
        cells = " ".join(c.lower() for t in tb(i) for r in t["rows"] for c in r)
        if len(here) >= 4 and sum(any(x in cells for x in STD_SECTIONS[t]) for t in here) >= 4:
            continue  # 목차가 표로 잡힌 쪽
        for t in here:
            if tb(i):
                run, j = [], i
                while len(run) < MAX_CONT and (j == i or (j < len(doc) and tb(j) and (t in has(j) or not has(j)))):
                    run.append(j + 1)
                    j += 1
                out.setdefault(t, set()).update(run)
    return [{"title": t, "pages": sorted(out[t])} for t in STD_SECTIONS if t in out]


def extract(pdf) -> dict:
    doc, tabs = _doc(pdf), {}
    secs = sections(pdf, (doc, tabs))
    ent = sorted(((p, list(STD_SECTIONS).index(s["title"]), s["title"]) for s in secs for p in s["pages"]))
    return {"pdf": Path(pdf).name, "sha256": hashlib.sha256(Path(pdf).read_bytes()).hexdigest(), "page_count": len(doc),
            "sections": [{"title": t, "page": p, "tables": tabs.setdefault(p - 1, _page_tables(doc[p - 1]))} for p, _, t in ent],
            "not_found": [t for t in STD_SECTIONS if t not in {s["title"] for s in secs}]}


# ---- compare.yaml ----

def load(path) -> dict:
    return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=_Loader)


def _base_dir(cmp_path) -> Path:
    return Path(cmp_path).resolve().parent


def _pdf_texts(cmp, base) -> dict:
    if cmp.get("pair") and not cmp.get("members"):
        raise SystemExit("조합 compare.yaml에 members: [{mpn, pdf}] 필요")
    pm = _pymupdf()
    out = {}
    for p in (cmp.get("members") or cmp["parts"]) if cmp.get("pair") else cmp["parts"]:
        f = (REPO / p["pdf"]) if not Path(p["pdf"]).is_absolute() else Path(p["pdf"])
        if not f.is_file():
            f = base / p["pdf"]
        out[p["mpn"]] = [norm(pg.get_text()) for pg in pm.open(str(f))] if f.is_file() else None
    return out


def _cell_numbers(c) -> list:
    return [c[k] for k in KINDS if isinstance(c.get(k), (int, float)) and not isinstance(c.get(k), bool)]


def _find_file(base, path, inside=False):
    """inside: 그림 조각은 compare.yaml 폴더(base) 안의 상대 경로만 (절대 경로·.. 거부)."""
    if inside:
        if Path(str(path)).is_absolute():
            return None
        b = Path(base or ".").resolve()
        f = (b / str(path)).resolve()
        return f if f.is_relative_to(b) and f.is_file() else None
    f = Path(path)
    f = f if f.is_absolute() else (REPO / f if (REPO / f).is_file() else Path(base or ".") / f)
    return f if f.is_file() else None


def check_cell(c, texts, base=None, rid=None) -> tuple[str, str]:
    """칸 하나 기계 확인. (상태, 설명) 상태: ok | figure | figure_read | unresolved | external | no_text | fail.
    quote는 문자열 또는 같은 쪽의 문구 목록. 숫자(min/typ/max)와 value는 quote 안에 그대로 있어야 한다.
    figure(도면 그림 값, quote 없음)는 그림 조각 파일이 있어야 하고 Codex 대조로 확인한다.
    inch가 있으면 value(mm)는 inch×25.4(±0.01)이고 inch 문자열이 quote 안에 있어야 한다."""
    if c.get("unresolved"):
        return "unresolved", c.get("note") or ""
    if c.get("image"):
        return "figure", ""
    if c.get("from") == "purchase":  # 주문 품번·재고 등 데이터시트 밖 값: parts_verified 출처를 따른다
        return "external", ""
    if c.get("figure") and c.get("quote"):
        return "fail", "figure 칸에 quote 불가 (그림 값은 quote 없음)"
    if c.get("figure"):
        if rid is not None and rid not in ("pkg_l", "pkg_w", "pkg_h"):
            return "fail", "figure는 pkg_* 칸만"
        if not (_cell_numbers(c) or isinstance(c.get("value"), (int, float))):
            return "fail", "figure 칸에 값(min/typ/max/value) 없음"
        return ("figure_read", "") if _find_file(base, c["figure"], True) else ("fail", f"그림 조각 파일 없음: {c['figure']}")
    pg, quote = c.get("page"), c.get("quote")
    quotes = quote if isinstance(quote, list) else [quote]
    if not isinstance(pg, int) or not all(isinstance(q, str) and q.strip() for q in quotes):
        return "fail", "page(정수)·quote 필요"
    if texts is None:
        return "fail", "PDF 없음"
    if not 1 <= pg <= len(texts):
        return "fail", f"쪽 범위 밖: {pg}"
    if not texts[pg - 1].strip():
        return "no_text", f"p{pg} 텍스트 추출 불가 (그림·스캔)"
    for q in quotes:
        if norm(q) not in texts[pg - 1]:
            return "fail", f"원문 미일치: p{pg}에 quote 없음: {q[:40]}"
    joined = "|".join(norm(q) for q in quotes)
    if c.get("inch") is not None:
        try:
            ok = abs(float(c["value"]) - float(c["inch"]) * 25.4) <= 0.01
        except (KeyError, TypeError, ValueError):
            return "fail", "inch 칸은 value(mm)와 inch 숫자 필요"
        if norm(c["inch"]) not in joined:
            return "fail", f"inch {c['inch']}이(가) quote 안에 없음"
        return ("ok", "") if ok else ("fail", f"value {c['value']} != inch {c['inch']}×25.4")
    for v in _cell_numbers(c) + ([c["value"]] if c.get("value") not in (None, "") else []):
        if norm(_numtext(v)) not in joined:
            return "fail", f"값 {v}이(가) quote 안에 없음"
    return "ok", ""


def verify(cmp_path) -> dict:
    cmp = load(cmp_path)
    texts = _pdf_texts(cmp, _base_dir(cmp_path))
    mpns = [p["mpn"] for p in cmp["parts"]]
    rows = {r["id"]: r for r in cmp.get("rows", [])}
    kind = cmp.get("pair_kind") if cmp.get("pair") else None
    res = {"missing_rows": [i for i in required_ids(cmp.get("part_class"), cmp.get("subclass"), kind) if i not in rows and i != "price"],
           "cells": {}, "counts": {}}
    for rid, r in rows.items():
        for m in mpns:
            c = (r.get("cells") or {}).get(m)
            src = c.get("mpn", m) if cmp.get("pair") and c else m  # 조합 칸은 출처 부품(mpn)의 데이터시트
            st, why = ("fail", "칸 없음") if c is None else check_cell(c, texts.get(src), _base_dir(cmp_path), rid)
            res["cells"][f"{rid}|{m}"] = {"status": st, "detail": why}
    for v in res["cells"].values():
        res["counts"][v["status"]] = res["counts"].get(v["status"], 0) + 1
    n = len(cmp.get("considered") or [])
    pair = bool(cmp.get("pair"))  # 조합 그룹은 후보 비교·추천을 부품 그룹이 한다: considered·recommend 검사 안 함
    res["form"] = ([] if pair or 3 <= n <= 5 else [f"considered {n}개 (3~5개여야 함)"]) + \
        [f"considered {c.get('mpn')}: 공식 데이터시트 URL(datasheet) 없음 — 데이터시트 없는 부품은 빼고 다른 부품을 찾는다"
         for c in cmp.get("considered") or [] if not pair and not str(c.get("datasheet") or "").startswith("http")] + \
        [f"parts {p['mpn']}: 공식 데이터시트 url 없음 (쪽 링크용)" for p in cmp["parts"] if not cmp.get("pair") and not str(p.get("url") or "").startswith("http")] + \
        ([] if pair or (cmp.get("recommend") or {}).get("mpn") in mpns else ["recommend.mpn 없음 (parts 중 하나)"])
    if cmp.get("interface") is True:  # 기구와 맞물리는 부품: 패키지 치수는 데이터시트 값이 있어야 한다
        for m in mpns:
            for k in ("pkg_l", "pkg_w", "pkg_h"):
                c = (rows.get(k, {}).get("cells") or {}).get(m)
                if c is None or c.get("unresolved"):
                    res["form"].append(f"interface 부품 {m}: {k} 데이터시트 값 필요 (unresolved·빈 칸 불가: 도면 그림은 figure 칸으로)")
    res["ok"] = not res["missing_rows"] and not res["counts"].get("fail") and not res["form"]
    (_out(_base_dir(cmp_path) / "verify.json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


UNIT_RE = re.compile(r"(?:(?<![\w.])[-−])?\d+(?:\.\d+)?\s*(?:[nuµμmk]?(?:V|A|F|Hz|W|Ω|s)(?![a-zA-Z]))?")


def _num_set(c) -> set:
    """대조용 숫자 집합: min/typ/max와 value 글 속 숫자를 기본 단위로. 단위가 없으면 그대로."""
    out = {to_base(c[k], c.get("unit")) for k in KINDS if isinstance(c.get(k), (int, float))}
    v = c.get("value")
    if c.get("inch") is not None:  # 원문 inch를 mm로 환산한 값으로 비교 (mm 값의 표기 오차 흡수)
        try:
            out.add(round(float(c["inch"]) * 25.4, 2))
        except (TypeError, ValueError):
            pass
    elif isinstance(v, (int, float)) and not isinstance(v, bool):
        out.add(to_base(v, c.get("unit")))
    elif v:
        for t in UNIT_RE.findall(str(v).replace("−", "-")):
            m = re.match(r"(-?[\d.]+)\s*(.*)", t)
            out.add(to_base(float(m.group(1)), m.group(2)) if m.group(2) else float(m.group(1)))
    return {round(x, 12) for x in out if x is not None}


def _same(c, o) -> bool:
    """한쪽 숫자가 다른 쪽에 모두 들어 있으면 같은 값(필드·표기만 다름). 숫자가 없으면 글 비교."""
    a, b = _num_set(c), _num_set(o)
    if a and b:
        return a <= b or b <= a
    return not a and not b and norm(c.get("value")) == norm(o.get("value"))


def diff(cmp_path, codex_path) -> dict:
    a, b = load(cmp_path), load(codex_path)
    brows = {r["id"]: r for r in b.get("rows", [])}
    res = {"mismatch": [], "codex_missing": [], "same": 0}
    for r in a.get("rows", []):
        for m, c in (r.get("cells") or {}).items():
            if c.get("image") or c.get("unresolved"):
                continue
            o = ((brows.get(r["id"]) or {}).get("cells") or {}).get(m)
            if not o or o.get("unresolved"):
                res["codex_missing"].append(f"{r['id']}|{m}")
            elif not _same(c, o) or (a.get("pair") and c.get("mpn") != o.get("mpn")):  # 조합 칸은 출처 부품(mpn)도 같아야 한다
                keys = (*KINDS, "value", "unit", "page") + (("mpn",) if a.get("pair") else ())
                res["mismatch"].append({"cell": f"{r['id']}|{m}", "claude": {k: c.get(k) for k in keys},
                                        "codex": {k: o.get(k) for k in keys}})
            else:
                res["same"] += 1
    (_out(_base_dir(cmp_path) / "diff.json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


# ---- HTML ----

def _img(base, path, inside=False):
    f = _find_file(base, path, inside)
    if f is None:
        return f'<span class="bad">그림 없음: {H.escape(str(path))}</span>'
    return f'<img src="data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}">'


def _nums(c) -> str:
    """숫자 + 단위 + (typ 등). min·max만 있으면 범위 '~'."""
    u = f" {c['unit']}" if c.get("unit") else ""
    ks = [k for k in KINDS if c.get(k) is not None]
    if ks == ["min", "max"]:
        return f"{_numtext(c['min'])}~{_numtext(c['max'])}{u}"
    return " / ".join(f"{_numtext(c[k])}{u} ({k})" for k in ks)


def _cell_html(c, st, base, mis_no, href=None, brief=False):
    """href: 데이터시트 PDF 상대 경로(쪽 링크). brief: 값만(조건·쪽 생략)."""
    if c is None:
        return '<span class="bad">N/A</span>'
    if c.get("unresolved"):
        return f'<span class="warn">Unresolved</span> {H.escape(str(c.get("note") or ""))}'
    if c.get("image"):
        body = _img(base, c["image"])
    else:
        v = c.get("value")
        vt = "" if v is None else f"{v} {c['unit']}" if c.get("unit") and not _cell_numbers(c) else str(v)
        body = " · ".join(H.escape(x) for x in (vt, _nums(c)) if x)
        if c.get("inch") is not None:
            body += f" (원문 {H.escape(str(c['inch']))} in)"
        if c.get("figure"):  # 도면 그림 값: 읽은 값 옆에 도면 조각
            body += "<br>" + _img(base, c["figure"], True)
        if c.get("cond") and not brief:
            body += f'<br><small>{H.escape(str(c["cond"]))}</small>'
        if c.get("read_from_graph"):
            body += ' <span class="warn">(from graph)</span>'
    pg = c.get("page")
    local, web = href or (None, None)  # PC는 로컬 PDF, 폰은 web 링크
    link = f'<a href="{H.escape(local)}#page={pg}" target="_blank">p.{pg}</a>' if local else f"p.{pg}"
    if web:
        link += f' <a class="web" href="{H.escape(web)}#page={pg}" target="_blank">web</a>'

    src = f'<br><small>{link} {H.escape(str(c.get("loc") or ""))}</small>' if pg and not brief else ""
    flag = {"no_text": ' <span class="warn">text not checkable</span>', "fail": ' <span class="bad">quote mismatch</span>'}.get(st, "")
    if mis_no:
        flag += f' <a class="mis" href="#mis-{mis_no}">불일치</a>'
    return body + src + flag


def build_html(cmp_path, out) -> str:
    cmp = load(cmp_path)
    base = _base_dir(cmp_path)
    v = json.loads((base / "verify.json").read_text(encoding="utf-8")) if (base / "verify.json").is_file() else None
    if v is None:
        raise SystemExit("verify.json 없음: 먼저 verify")
    cx = cmp.get("codex") or {}
    dfile = base / "diff.json"
    d = json.loads(dfile.read_text(encoding="utf-8")) if dfile.is_file() else None
    if d is None and cx.get("status") == "done":
        raise SystemExit("diff.json 없음: Codex 결과가 있으면 먼저 diff")
    mism = {m["cell"]: m for m in (d or {}).get("mismatch", [])}
    lab = _lab(cmp)
    mpns = [p["mpn"] for p in cmp["parts"]]
    rows = {r["id"]: r for r in cmp.get("rows", [])}
    merged = {m for i in lab.values() for m in i.get("with") or []}
    order = list(mism)  # 불일치 번호 = diff 순서

    href, odir = {}, Path(out).resolve().parent
    for p in cmp["parts"]:
        # 로컬 PDF의 절대 file:// 주소 + #page=N (사용자 요청: 웹이 아니라 로컬 PDF). 05-Datasheet 확정 사본 우선 — _temp는 정리되므로
        final = sorted(odir.glob(f"*_{p['mpn']}.pdf")) or sorted(odir.glob(f"*/*_{p['mpn']}.pdf"))  # 부품명 폴더
        pdf = final[0] if final else Path(p.get("pdf") or "")
        pdf = pdf if pdf.is_absolute() else REPO / pdf
        href[p["mpn"]] = (pdf.resolve().as_uri() if pdf.is_file() else None, p.get("url"))

    def cell(rid, m, brief=False):
        k = f"{rid}|{m}"
        return _cell_html((rows[rid].get("cells") or {}).get(m), v["cells"].get(k, {}).get("status"), base,
                          order.index(k) + 1 if k in mism else 0, href[m], brief)

    def name(rid):
        return str(rows[rid].get("label") or (lab.get(rid) or {}).get("label") or rid)

    body = []
    for rid, r in rows.items():
        if rid in merged:
            continue
        tds = []
        for m in mpns:
            item = lab.get(rid) or {}
            parts = [f"<b>{H.escape(name(w))}</b> {cell(w, m, item.get('brief'))}" for w in item.get("with") or [] if w in rows]
            tds.append("<td>" + "<br>".join(parts + [cell(rid, m)]) + "</td>")
        body.append(f"<tr><th>{H.escape(name(rid))}</th>{''.join(tds)}</tr>")
    body.append(_price_row(cmp, mpns))
    rec = cmp.get("recommend") or {}
    top = (f'<p class="rec">최종 추천: <b>{H.escape(str(rec.get("mpn")))}</b> — {H.escape(str(rec.get("reason") or ""))}</p>'
           if rec.get("mpn") else '<p class="mis">⚠ 최종 추천 부품 미기록 (compare.yaml recommend)</p>')
    if cx.get("status") != "done":
        top += f'<p class="mis">⚠ Codex 교차 검증 {H.escape(str(cx.get("status") or "미기록"))}: {H.escape(str(cx.get("note") or ""))}</p>'
    cons = "".join(f'<tr><td><a href="{H.escape(str(c.get("datasheet") or ""))}" target="_blank">{H.escape(str(c.get("mpn")))}</a></td><td>{H.escape(str(c.get("manufacturer") or ""))}</td>'
                   f'<td>{H.escape(str(c.get("reason") or ""))}</td></tr>' for c in cmp.get("considered") or [])
    mis = []
    for i, k in enumerate(order, 1):
        rid, m = k.split("|", 1)
        o, r = mism[k]["codex"], ((_row_cell(cmp, k) or {}).get("resolved") or {})
        ov = _nums(o) or (f"{o.get('value')} {o.get('unit') or ''}".strip())
        why = f"원문 재확인: {r.get('note')}" if r.get("by") == "recheck" else "원문 재확인 전"
        mis.append(f'<li id="mis-{i}"><b>{i}. {H.escape(name(rid) if rid in rows else rid)} — {H.escape(m)}</b><br>'
                   f'Codex: {H.escape(ov)} (p.{o.get("page")})<br>{H.escape(why)}</li>')
    mis_html = f"<h3>불일치 사유</h3><ol class='mlist'>{''.join(mis)}</ol>" if mis else ""
    doc = f"""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>부품 비교 {H.escape(str(cmp.get('req_id')))}</title>
<style>body{{font-family:sans-serif;margin:24px;max-width:1300px}}table{{border-collapse:collapse;width:100%;margin:8px 0 20px}}
th,td{{border:1px solid #bbb;padding:6px 8px;vertical-align:top;font-size:14px}}th{{background:#f3f3f3;text-align:left}}
td img{{width:100%;height:auto}}td{{width:{100 // (len(mpns) + 1)}%}}small{{color:#555}}.bad{{color:#c00;font-weight:bold}}.warn{{color:#a60}}
.mis{{color:#c00;font-weight:bold}}.rec{{font-size:18px;background:#e8f4ea;border-left:5px solid #2a7;padding:10px 14px}}
.mlist{{list-style:none;padding:0}}a.web{{font-size:11px;color:#777}}.mlist li{{margin:8px 0;padding:6px 10px;background:#fdf0f0}}</style>
<h2>{H.escape(str(cmp.get('title') or '부품 비교'))} — {H.escape(str(cmp.get('req_id')))}</h2>{top}
<h3>검토한 부품</h3><table><tr><th>부품명</th><th>제조사</th><th>사유</th></tr>{cons}</table>
<h3>비교표</h3><table><tr><th>Item</th>{''.join(f"<th>{H.escape(m)}</th>" for m in mpns)}</tr>{''.join(body)}</table>
{_battery_html(cmp, mpns) if cmp.get("part_class") == "Battery" else ""}{mis_html}"""
    _out(out).write_text(doc, encoding="utf-8")
    return f"{out} (원문 미일치 {v['counts'].get('fail', 0)}, 불일치 {len(mism)})"


# ---- 사양 요약 (다른 에이전트용) ----

def _spec_line(c) -> str | None:
    """'값 | 조건 | p.쪽' 한 줄. 그림·구매처 값은 None."""
    if c is None or c.get("image") or c.get("from") == "purchase":
        return None
    if c.get("unresolved"):
        return f"Unresolved | {c.get('note') or ''}".strip(" |")
    v = c.get("value")
    vt = "" if v is None else f"{v} {c['unit']}" if c.get("unit") and not _cell_numbers(c) else str(v)
    val = " · ".join(x for x in (vt, _nums(c)) if x)
    return " | ".join(x for x in (val, str(c.get("cond") or ""), f"p.{c['page']}" if c.get("page") else "") if x)


def write_specs(project, rel) -> list[str]:
    """승인 부품마다 02-PCB/05-Datasheet/specs/<order_mpn>.yaml (설계 18.2). 게시판이 done 때 부른다.
    rel: parts_verified YAML(프로젝트 기준). 비교표 compare.yaml이 없으면 아무것도 쓰지 않는다."""
    import parts_cost
    root = Path(project)
    pv = yaml.safe_load((root / rel).read_text(encoding="utf-8"))
    rid = str(pv.get("req_id"))
    tmp = root / "02-PCB" / "_temp" / rid
    # 단일 비교표 또는 분류별 compare_<분류>/ 그룹들
    files = [(tmp / "compare.yaml", f"compare_{rid}.html")] if (tmp / "compare.yaml").is_file() else \
        [(f, f"compare_{rid}_{f.parent.name[len('compare_'):]}.html") for f in sorted(tmp.glob("compare_*/compare.yaml"))]
    ds = root / "02-PCB" / "05-Datasheet"
    out = []
    for cpath, html_name in files:
        _write_group_specs(root, ds, pv, load(cpath), html_name, out, parts_cost)
    return out


def _write_group_specs(root, ds, pv, cmp, html_name, out, parts_cost):
    if cmp.get("pair"):  # 조합 그룹은 열이 조합 id: 부품별 사양 요약은 각 분류 그룹이 만든다
        return
    lab = _lab(cmp)
    pkg = set((lab.get("fig_package") or {}).get("with") or []) - {"package"}
    for p in pv.get("parts") or []:
        m = p.get("mpn")
        if not parts_cost._approved(p) or m not in {x["mpn"] for x in cmp["parts"]}:
            continue
        order = str(p.get("order_mpn") or m)
        spec, figs = {}, []
        for r in cmp.get("rows", []):
            c = (r.get("cells") or {}).get(m)
            name = str(r.get("label") or (lab.get(r["id"]) or {}).get("label") or r["id"])
            if c and c.get("image"):
                figs.append(f"{name} p.{c.get('page')}")
            line = _spec_line(c)
            if line:
                spec[("Package " if r["id"] in pkg else "") + name] = line
        ap = p.get("approval") or {}
        pdf = sorted(ds.glob(f"*/*_{order}.pdf")) or sorted(ds.glob(f"*_{order}.pdf"))  # 부품명 폴더 우선
        doc = {"mpn": m, "order_mpn": order, "part_class": cmp.get("part_class"),
               "datasheet": pdf[0].relative_to(root).as_posix() if pdf else None,
               "source": html_name,
               "approval": " ".join(str(x) for x in (ap.get("date"), ap.get("by"), ap.get("note")) if x),
               "spec": spec, "figures": " · ".join(figs)}
        f = ds / "specs" / (re.sub(r"[^\w.-]", "-", order) + ".yaml")
        f.parent.mkdir(parents=True, exist_ok=True)
        head = "# 사양 요약 (데이터시트 원문 대조·Codex 교차 검증된 비교표에서 자동 생성). 값 형식: 값 | 조건 | p.쪽. 그림은 datasheet의 그 쪽.\n"
        f.write_text(head + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")
        out.append(f.relative_to(root).as_posix())


def _row_cell(cmp, key):
    rid, m = key.split("|", 1)
    for r in cmp.get("rows", []):
        if r["id"] == rid:
            return (r.get("cells") or {}).get(m)
    return None


def _price_row(cmp, mpns) -> str:
    pv = cmp.get("parts_verified")
    if not pv or not (REPO / pv).is_file():
        return '<tr><th>Unit Price</th>' + "".join('<td class="warn">no parts_verified</td>' for _ in mpns) + "</tr>"
    import parts_cost
    data = yaml.safe_load((REPO / pv).read_text(encoding="utf-8"))
    q = cmp.get("quantity") or {}
    got = parts_cost.compute(data, q.get("proto", 5), q.get("prod", 100), only_approved=False)
    by_mpn = {p.get("mpn"): str(p.get("order_mpn") or p.get("mpn")) for p in data.get("parts") or []}
    tds = []
    for m in mpns:
        sites = got.get(by_mpn.get(m, m)) or {}
        won = lambda x: "N/A" if x["effective_unit_krw"] is None else f"₩{round(x['effective_unit_krw']):,}"
        lines = [f"{s}: {won(c['proto'])} / {won(c['prod'])}" for s, c in sites.items()]
        tds.append("<td>" + "<br>".join(H.escape(x) for x in lines)
                   + f"<br><small>Proto {q.get('proto', 5)} pcs / Production {q.get('prod', 100)} pcs</small></td>")
    return "<tr><th>Unit Price (KRW/pc)</th>" + "".join(tds) + "</tr>"


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd, a = argv[0], argv[1:]
    opt = {}
    if "--dpi" in a:
        i = a.index("--dpi")
        opt["dpi"] = a[i + 1]
        a = a[:i] + a[i + 2:]
    try:
        if cmd == "fetch" and len(a) == 2:
            print(fetch(*a))
        elif cmd == "page" and len(a) == 3:
            print(page(*a, **opt))
        elif cmd == "text" and len(a) == 2:
            print(text(*a))
        elif cmd == "find" and len(a) == 2:
            print("\n".join(find(*a)) or "없음")
        elif cmd == "crop" and len(a) == 4:
            print(crop(*a, **opt))
        elif cmd == "verify" and len(a) == 1:
            r = verify(a[0])
            print(json.dumps({k: r[k] for k in ("ok", "counts", "missing_rows", "form")}, ensure_ascii=False))
            for k, c in r["cells"].items():
                if c["status"] in ("fail", "no_text"):
                    print(f"  {k}: {c['status']} {c['detail']}")
        elif cmd == "diff" and len(a) == 2:
            r = diff(*a)
            print(json.dumps({"same": r["same"], "mismatch": len(r["mismatch"]), "codex_missing": len(r["codex_missing"])}, ensure_ascii=False))
            for m in r["mismatch"]:
                print(f"  {m['cell']}: claude {m['claude']} / codex {m['codex']}")
        elif cmd == "html" and len(a) == 2:
            print(build_html(*a))
        elif cmd == "tables" and len(a) == 2:
            t = tables(*a)
            if not t:
                raise SystemExit(f"표 없음: p{a[1]} (text 명령으로 읽을 것)")
            for k, x in enumerate(t, 1):
                print(f"# 표 {k} ({len(x['rows'])}줄 × {len(x['rows'][0])}칸, bbox {','.join(map(str, x['bbox']))})")
                if x.get("merged"):
                    print("# 주의: 열 경계를 못 찾아 합쳐진 칸을 나누지 못함 (최소·전형·최대 위치 믿을 수 없음, text로 확인)")
                print("\n".join(" | ".join(r) for r in x["rows"]))
        elif cmd == "extract" and len(a) in (1, 2):
            out = _out(a[1]) if len(a) == 2 else None
            r = extract(a[0])
            if not r["sections"]:
                raise SystemExit(f"표준 절의 표를 못 찾음: {a[0]} (못 찾음: {', '.join(r['not_found'])}; text·find로 읽을 것)")
            y = yaml.safe_dump(r, allow_unicode=True, sort_keys=False, width=1000)
            if out:
                out.write_text(y, encoding="utf-8")
                print(f"{a[1]} (절 {len({x['title'] for x in r['sections']})}개, 표 {sum(len(x['tables']) for x in r['sections'])}개, 못 찾음: {', '.join(r['not_found']) or '없음'})")
            else:
                print(y)
        else:
            print(__doc__)
            return 2
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
