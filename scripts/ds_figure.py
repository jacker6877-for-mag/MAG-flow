"""데이터시트 비교표 도구 (설계 18장). parts 에이전트가 Bash로 이 스크립트만 실행할 수 있다.

  fetch  <url> <out.pdf>                       후보 데이터시트 받기 (http(s)만, %PDF 확인)
  page   <pdf> <page> <out.png> [--dpi 60]      쪽 전체 저해상도 그림 (영역 고르기용)
  text   <pdf> <page>                           기계 확인이 보는 쪽 텍스트 (quote는 여기서 그대로 복사)
  find   <pdf> <text>                           문구가 있는 쪽·좌표 (pt)
  crop   <pdf> <page> <x0,y0,x1,y1> <out.png> [--dpi 200]   그림 자르기 (좌표는 pt)
  verify <compare.yaml>                         칸마다 원문 문구가 PDF 해당 쪽에 있는지 + 필수 항목 → verify.json
  diff   <compare.yaml> <codex_compare.yaml>    Codex 독립 추출과 칸마다 대조 → diff.json
  html   <compare.yaml> <out.html>              비교표 HTML (verify·diff 결과 필요)

쓰기 경로는 projects/<p>/02-PCB/_temp/ 아래와 projects/<p>/02-PCB/05-Datasheet/compare_*.html만 허용한다.
"""
import base64
import html as H
import json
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
    """쓰기 허용 경로: projects/*/02-PCB/_temp/** 또는 projects/*/02-PCB/05-Datasheet/compare_*.html."""
    p = p.resolve()
    try:
        rel = p.relative_to((REPO / "projects").resolve()).parts
    except ValueError:
        return False
    if len(rel) < 4 or rel[1] != "02-PCB" or ".." in rel:
        return False
    return rel[2] == "_temp" or (rel[2] == "05-Datasheet" and len(rel) == 4 and re.fullmatch(r"compare_[\w-]+\.html", rel[3]))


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


def required_ids(part_class) -> list[str]:
    r = rules()
    return [i["id"] for i in r["common"] + (r["classes"].get(part_class) or []) if not i.get("calc")]


def labels(part_class) -> dict:
    r = rules()
    return {i["id"]: i for i in r["common"] + (r["classes"].get(part_class) or [])}


# ---- 정규화 ----

def norm(s) -> str:
    """원문 비교용: 기호 글꼴 문자(≤ µ ° 등, PDF마다 다름)와 공백을 빼고 영숫자·기본 부호만 남긴다."""
    s = re.sub(r"[−–‑—]", "-", str(s))
    return re.sub(r"-{3,}", "--", re.sub(r"[^0-9a-z.,%+\-=/()<>]", "", s.lower()))  # 점선 리더는 길이가 제각각


def _numtext(x) -> str:
    return f"{x:g}" if isinstance(x, float) else str(x)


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


# ---- compare.yaml ----

def load(path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _base_dir(cmp_path) -> Path:
    return Path(cmp_path).resolve().parent


def _pdf_texts(cmp, base) -> dict:
    pm = _pymupdf()
    out = {}
    for p in cmp["parts"]:
        f = (REPO / p["pdf"]) if not Path(p["pdf"]).is_absolute() else Path(p["pdf"])
        if not f.is_file():
            f = base / p["pdf"]
        out[p["mpn"]] = [norm(pg.get_text()) for pg in pm.open(str(f))] if f.is_file() else None
    return out


def _cell_numbers(c) -> list:
    return [c[k] for k in KINDS if isinstance(c.get(k), (int, float)) and not isinstance(c.get(k), bool)]


def check_cell(c, texts) -> tuple[str, str]:
    """칸 하나 기계 확인. (상태, 설명) 상태: ok | figure | unresolved | external | no_text | fail.
    quote는 문자열 또는 같은 쪽의 문구 목록. 숫자(min/typ/max)와 value는 quote 안에 그대로 있어야 한다."""
    if c.get("unresolved"):
        return "unresolved", c.get("note") or ""
    if c.get("image"):
        return "figure", ""
    if c.get("from") == "purchase":  # 주문 품번·재고 등 데이터시트 밖 값: parts_verified 출처를 따른다
        return "external", ""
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
    for v in _cell_numbers(c) + ([c["value"]] if c.get("value") not in (None, "") else []):
        if norm(_numtext(v)) not in joined:
            return "fail", f"값 {v}이(가) quote 안에 없음"
    return "ok", ""


def verify(cmp_path) -> dict:
    cmp = load(cmp_path)
    texts = _pdf_texts(cmp, _base_dir(cmp_path))
    mpns = [p["mpn"] for p in cmp["parts"]]
    rows = {r["id"]: r for r in cmp.get("rows", [])}
    res = {"missing_rows": [i for i in required_ids(cmp.get("part_class")) if i not in rows and i != "price"],
           "cells": {}, "counts": {}}
    for rid, r in rows.items():
        for m in mpns:
            c = (r.get("cells") or {}).get(m)
            st, why = ("fail", "칸 없음") if c is None else check_cell(c, texts.get(m))
            res["cells"][f"{rid}|{m}"] = {"status": st, "detail": why}
    for v in res["cells"].values():
        res["counts"][v["status"]] = res["counts"].get(v["status"], 0) + 1
    res["ok"] = not res["missing_rows"] and not res["counts"].get("fail")
    (_out(_base_dir(cmp_path) / "verify.json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def _key(c) -> tuple:
    """대조 키: 단위 환산한 min/typ/max. 그림·unresolved는 비교하지 않는다."""
    return tuple(None if c.get(k) is None else round(to_base(c.get(k), c.get("unit")) or 0, 12) for k in KINDS)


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
            elif _key(c) != _key(o) or (not _cell_numbers(c) and norm(c.get("value")) != norm(o.get("value"))):
                res["mismatch"].append({"cell": f"{r['id']}|{m}", "claude": {k: c.get(k) for k in (*KINDS, "value", "unit", "page")},
                                        "codex": {k: o.get(k) for k in (*KINDS, "value", "unit", "page")}})
            else:
                res["same"] += 1
    (_out(_base_dir(cmp_path) / "diff.json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


# ---- 계산값 ----

def _maxv(cell):
    if not cell or cell.get("unresolved"):
        return None
    for k in ("max", "typ", "min"):
        if cell.get(k) is not None:
            return to_base(cell[k], cell.get("unit"))
    return None


def calc(cmp) -> dict:
    """calc 항목 {row_id: {mpn: (값 문자열, 식)}}. 원값은 max(없으면 typ) 기준, 단위는 V·A·°C."""
    cond = cmp.get("conditions") or {}
    rows = {r["id"]: r.get("cells") or {} for r in cmp.get("rows", [])}
    out = {}
    for item in labels(cmp.get("part_class")).values():
        f = item.get("calc")
        if not f or f == "parts_cost":
            continue
        out[item["id"]] = {}
        for p in cmp["parts"]:
            names = {rid: _maxv(rows[rid].get(p["mpn"])) for rid in re.findall(r"[a-z_]+", f) if rid in rows}
            names.update(cond)  # 설계 조건(예: 부하 전류 iout_max)이 부품 정격보다 우선
            expr = re.sub(r"vdo\(max\)", "vdo", f)
            if any(names.get(n) is None for n in re.findall(r"[a-z_]+", expr)):
                out[item["id"]][p["mpn"]] = (None, f"계산 불가: {f} (값 없음)")
                continue
            v = eval(expr, {"__builtins__": {}}, names)  # 식은 rules 파일(사용자 관리)에서만 온다
            out[item["id"]][p["mpn"]] = (round(v, 3), f"계산: {f}")
    return out


# ---- HTML ----

def _img(base, path):
    f = Path(path)
    f = f if f.is_absolute() else (REPO / f if (REPO / f).is_file() else base / f)
    if not f.is_file():
        return f'<span class="bad">그림 없음: {H.escape(str(path))}</span>'
    return f'<img src="data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}">'


def _cell_html(c, st, base, mism):
    if c is None:
        return '<span class="bad">없음</span>'
    if c.get("unresolved"):
        return f'<span class="warn">미확인</span> {H.escape(str(c.get("note") or ""))}'
    if c.get("image"):
        body = _img(base, c["image"])
    else:
        nums = " / ".join(f"{_numtext(c[k])} {k}" for k in KINDS if c.get(k) is not None)
        body = " · ".join(H.escape(x) for x in (str(c.get("value") or ""), nums + (" " + str(c["unit"]) if nums and c.get("unit") else "")) if x)
        if c.get("cond"):
            body += f'<br><small>조건: {H.escape(str(c["cond"]))}</small>'
        if c.get("read_from_graph"):
            body += ' <span class="warn">그래프</span>'
    src = f'<br><small>p.{c.get("page")} {H.escape(str(c.get("loc") or ""))}</small>' if c.get("page") else ""
    flag = {"ok": "", "figure": "", "external": ' <small>(구매처 값)</small>', "no_text": ' <span class="warn">기계 확인 불가</span>',
            "fail": ' <span class="bad">원문 미일치</span>'}.get(st, "")
    if mism:
        r = c.get("resolved") or {}
        if r.get("by") == "recheck":
            flag += f' <span class="warn">Codex와 달랐음 → 원문 재확인: {H.escape(str(r.get("note") or ""))}</span>'
        else:
            o = mism["codex"]
            flag += (f'<div class="mis">불일치 — Codex: {H.escape(" / ".join(f"{_numtext(o[k])} {k}" for k in KINDS if o.get(k) is not None) or str(o.get("value")))}'
                     f' {H.escape(str(o.get("unit") or ""))} (p.{o.get("page")})</div>')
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
    open_mis = [k for k, m in mism.items() if ((_row_cell(cmp, k) or {}).get("resolved") or {}).get("by") != "recheck"]
    lab = labels(cmp.get("part_class"))
    mpns = [p["mpn"] for p in cmp["parts"]]
    head = "".join(f"<th>{H.escape(m)}</th>" for m in mpns)
    body = []
    for r in cmp.get("rows", []):
        name = r.get("label") or (lab.get(r["id"]) or {}).get("label") or r["id"]
        tds = "".join(f'<td>{_cell_html((r.get("cells") or {}).get(m), v["cells"].get(f"{r['id']}|{m}", {}).get("status"), base, mism.get(f"{r['id']}|{m}"))}</td>' for m in mpns)
        body.append(f"<tr><th>{H.escape(str(name))}</th>{tds}</tr>")
    for rid, cells in calc(cmp).items():
        tds = "".join(f'<td>{"-" if cells[m][0] is None else cells[m][0]}<br><small>{H.escape(cells[m][1])}</small></td>' for m in mpns)
        body.append(f'<tr><th>{H.escape(lab[rid]["label"])}</th>{tds}</tr>')
    body.append(_price_row(cmp, mpns))
    pr = cmp.get("process") or {}
    cons = "".join(f'<tr><td>{H.escape(str(c.get("mpn")))}</td><td>{H.escape(str(c.get("manufacturer") or ""))}</td>'
                   f'<td>{H.escape(str(c.get("found_by") or ""))}</td><td>{H.escape(str(c.get("outcome") or ""))}</td>'
                   f'<td>{H.escape(str(c.get("reason") or ""))}</td></tr>' for c in cmp.get("considered") or [])
    cx_line = {"done": "Codex 독립 추출 대조 완료", "failed": "Codex 교차 검증 실패", "skip": "Codex 교차 검증 없음"}.get(cx.get("status"), "Codex 상태 미기록")
    banner = "" if cx.get("status") == "done" else f'<p class="mis">⚠ {cx_line}: {H.escape(str(cx.get("note") or ""))}</p>'
    rec = (f"<li>기계 확인(원문 문구·쪽): {json.dumps(v['counts'], ensure_ascii=False)}, 필수 항목 누락 {v['missing_rows'] or '없음'}</li>"
           f"<li>{cx_line}: 같음 {(d or {}).get('same', '-')}, 불일치 {len(mism)} (원문 재확인 후 남은 것 {len(open_mis)}), Codex 미추출 {len((d or {}).get('codex_missing', []))}</li>"
           f"<li>최종 검토: {H.escape(str((cmp.get('review') or {}).get('note') or '기록 없음'))}</li>")
    doc = f"""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>부품 비교 {H.escape(str(cmp.get('req_id')))}</title>
<style>body{{font-family:sans-serif;margin:24px;max-width:1300px}}table{{border-collapse:collapse;width:100%;margin:8px 0 20px}}
th,td{{border:1px solid #bbb;padding:6px 8px;vertical-align:top;font-size:14px}}th{{background:#f3f3f3;text-align:left}}
td img{{max-width:100%;height:auto}}small{{color:#555}}.bad{{color:#c00;font-weight:bold}}.warn{{color:#a60}}
.mis{{background:#fde8e8;border-left:4px solid #c00;padding:6px 10px;color:#900}}</style>
<h2>{H.escape(str(cmp.get('title') or '부품 비교'))} — {H.escape(str(cmp.get('req_id')))}</h2>{banner}
<h3>선정 과정</h3><p><b>조건</b> {H.escape(json.dumps(cmp.get('conditions') or {}, ensure_ascii=False))}</p>
<p>{H.escape(str(pr.get('summary') or ''))}</p><p><b>순위 기준</b> {H.escape(str(pr.get('ranking_basis') or ''))}</p>
<table><tr><th>검토한 부품</th><th>제조사</th><th>찾은 쪽</th><th>결과</th><th>사유</th></tr>{cons}</table>
<h3>비교표</h3><table><tr><th>항목</th>{head}</tr>{''.join(body)}</table>
<h3>검증 기록</h3><ul>{rec}</ul>"""
    _out(out).write_text(doc, encoding="utf-8")
    return f"{out} (원문 미일치 {v['counts'].get('fail', 0)}, 남은 불일치 {len(open_mis)})"


def _row_cell(cmp, key):
    rid, m = key.split("|", 1)
    for r in cmp.get("rows", []):
        if r["id"] == rid:
            return (r.get("cells") or {}).get(m)
    return None


def _price_row(cmp, mpns) -> str:
    pv = cmp.get("parts_verified")
    if not pv or not (REPO / pv).is_file():
        return '<tr><th>단가</th>' + "".join('<td class="warn">parts_verified 없음</td>' for _ in mpns) + "</tr>"
    import parts_cost
    data = yaml.safe_load((REPO / pv).read_text(encoding="utf-8"))
    q = cmp.get("quantity") or {}
    got = parts_cost.compute(data, q.get("proto", 5), q.get("prod", 1000), only_approved=False)
    by_mpn = {p.get("mpn"): str(p.get("order_mpn") or p.get("mpn")) for p in data.get("parts") or []}
    tds = []
    for m in mpns:
        sites = got.get(by_mpn.get(m, m)) or {}
        won = lambda x: "가격 없음" if x["effective_unit_krw"] is None else f"{round(x['effective_unit_krw']):,}원"
        lines = [f"{s}: {won(c['proto'])} / {won(c['prod'])}" for s, c in sites.items()]
        tds.append("<td>" + "<br>".join(H.escape(x) for x in lines)
                   + f"<br><small>시제품 {q.get('proto', 5)}개 / 양산 {q.get('prod', 1000)}개 기준, 계산: parts_cost.py</small></td>")
    return "<tr><th>단가 (원, 부품 1개)</th>" + "".join(tds) + "</tr>"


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
            print(json.dumps({k: r[k] for k in ("ok", "counts", "missing_rows")}, ensure_ascii=False))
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
