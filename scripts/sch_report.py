"""설계 사유 보고서: blocks.yaml(블록별 목적·부품·근거·예외), 회로도 그림, 검증 결과를 HTML 한 장으로.

    python scripts/sch_report.py <blocks.yaml> -o <report.html> [--sch <root.kicad_sch> | --pdf <회로도.pdf>]
                                 [--verify <99-Agent/R-....json>] [--title <제목>]

모델을 쓰지 않는다. 글은 blocks.yaml에 적힌 그대로 옮긴다.
- 블록 그림: 회로도 PDF에서 그 블록 부품 번호가 있는 영역을 잘라 넣는다 (--sch면 kicad-cli로 PDF를 만든다).
- 그림의 부품 번호 옆에 번호 표시를 얹고(부품 표의 순서), 표의 같은 번호 행과 서로 연결한다.
- 근거는 부품 행 아래에 묶는다: 부품의 why, 그리고 basis 항목 중 refs가 그 부품을 가리키거나(권장) 글에 부품 번호·품번이 나오는 것.
  어느 부품에도 안 묶인 basis는 '블록 공통 근거'로 간다.
- place_near(PCB에서 붙일 부품)는 PCB 에이전트용 자료라 보고서에 싣지 않는다 (사용자 2026-12-17).
shortcut: 전원 트리·전류 예산표·심볼 비교 그림은 넣지 않는다, 사용자가 요구하면 추가.
"""
import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape as e
from pathlib import Path

import yaml

KICAD_CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"

CSS = """
:root{--ink:#1f2328;--mute:#656d76;--line:#d8dee4;--bg:#f6f8fa;--accent:#0969da;--part:#eef4fb}
*{box-sizing:border-box}
body{margin:0;font-family:'Pretendard','Malgun Gothic',system-ui,sans-serif;font-size:15px;line-height:1.65;color:var(--ink);background:var(--bg)}
.wrap{display:grid;grid-template-columns:230px minmax(0,1fr);gap:28px;max-width:1280px;margin:0 auto;padding:24px}
nav{position:sticky;top:16px;align-self:start;max-height:calc(100vh - 32px);overflow:auto;font-size:14px}
nav b{display:block;margin:14px 0 4px;color:var(--mute);font-size:12px;letter-spacing:.04em}
nav a{display:block;padding:3px 8px;border-radius:6px;color:var(--ink);text-decoration:none}
nav a:hover{background:#fff;color:var(--accent)}
h1{font-size:24px;margin:0 0 16px}
h2{font-size:13px;color:var(--mute);letter-spacing:.06em;margin:36px 0 10px}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:20px 24px;margin-bottom:20px}
.card h3{margin:0 0 4px;font-size:19px}
.meta{color:var(--mute);font-size:13px;margin-bottom:10px}
.lead{max-width:78ch;margin:0 0 14px}
figure{margin:0 0 16px;border:1px solid var(--line);border-radius:8px;overflow:auto;background:#f4f4ee}
figure img{display:block;max-width:100%;cursor:zoom-in}
figure.zoom img{max-width:none;cursor:zoom-out}
.fig{position:relative;display:inline-block;vertical-align:top}
.badge,.num{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:50%;background:#cf222e;color:#fff;font:700 11px/1 Consolas,monospace;text-decoration:none}
.badge{position:absolute;transform:translate(-100%,-50%);box-shadow:0 0 0 2px #fff;opacity:.92}
.badge:hover{background:#0969da}
tr.part:target td{background:#fff1a8}
table{border-collapse:collapse;width:100%}
th{font-size:12px;color:var(--mute);text-align:left;padding:4px 10px;border-bottom:1px solid var(--line);font-weight:600}
tr.part td{background:var(--part);padding:7px 10px;border-top:1px solid var(--line);vertical-align:top}
tr.part td.ref{font-family:Consolas,monospace;font-weight:700;white-space:nowrap}
tr.part td.val{font-family:Consolas,monospace;white-space:nowrap}
tr.why td{padding:6px 10px 6px 44px;vertical-align:top}
tr.why td div{border-left:3px solid var(--line);padding-left:12px;max-width:86ch}
tr.group td{padding:10px 10px 4px;font-weight:700;border-top:1px solid var(--line)}
.src{display:block;color:var(--mute);font-size:12.5px;margin-top:2px}
details{margin-top:14px}summary{cursor:pointer;color:var(--accent);font-size:14px}
.chk{border-left:4px solid #bf8700;background:#fff8c5;border-radius:6px;padding:10px 14px;margin:8px 0}
.chk.fail{border-color:#cf222e;background:#ffebe9}
.chk b{display:block}
@media(max-width:860px){.wrap{grid-template-columns:1fr}nav{position:static;max-height:none}}
@media print{nav{display:none}.wrap{display:block}.card{break-inside:avoid}}
"""
JS = "document.addEventListener('click',function(v){if(v.target.matches('figure img'))v.target.closest('figure').classList.toggle('zoom')})"


def export_pdf(sch, out_pdf):
    cli = shutil.which("kicad-cli") or KICAD_CLI
    subprocess.run([cli, "sch", "export", "pdf", "-o", str(out_pdf), str(sch)], check=True, capture_output=True)


def _ref_hit(word, refs):
    w = word.strip(",.()")
    return w in refs or (len(w) > 1 and w[-1].isupper() and w[:-1] in refs)  # U404A: 유닛 글자가 붙은 부품 번호


def block_image(doc, refs, margin=55, zoom=3):
    """부품 번호가 가장 많이 나오는 쪽에서 그 번호들을 감싸는 영역을 잘라 (PNG, 표시 목록)으로. 못 찾으면 None.
    표시 = (번호, 왼쪽 %, 위 %): 번호는 refs 순서(1부터), 위치는 그 부품 번호 글자의 왼쪽 가운데."""
    import pymupdf
    refs, best = list(refs), None
    for page in doc:
        hits = [(pymupdf.Rect(w[:4]), w[4].strip(",.()")) for w in page.get_text("words") if _ref_hit(w[4], refs)]
        if hits and (best is None or len(hits) > len(best[1])):
            best = (page, hits)
    if not best:
        return None
    page, hits = best
    box = pymupdf.Rect(hits[0][0])
    for r, _ in hits[1:]:
        box |= r
    box = (box + (-margin, -margin, margin, margin)) & page.rect
    marks = [((refs.index(w) if w in refs else refs.index(w[:-1])) + 1,
              round((r.x0 - box.x0) / box.width * 100, 2), round(((r.y0 + r.y1) / 2 - box.y0) / box.height * 100, 2)) for r, w in hits]
    return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=box).tobytes("png"), marks


def _mentions(text, part):
    ref, val = str(part.get("ref") or ""), str(part.get("value") or "")
    if ref and re.search(r"(?<![A-Za-z0-9])" + re.escape(ref) + r"(?![0-9])", text):
        return True
    return len(val) >= 7 and val[:7] in text  # 품번 앞 7자 (값 '100nF' 같은 짧은 글자는 보지 않는다)


def group_basis(block):
    """(부품, [근거]) 목록과 어느 부품에도 안 묶인 근거 목록."""
    parts = block.get("parts") or []
    rows, used = [], set()
    for p in parts:
        mine = [{"claim": p["why"], "source": p.get("source")}] if p.get("why") else []
        for i, b in enumerate(block.get("basis") or []):
            hit = p.get("ref") in b["refs"] if b.get("refs") else (i not in used and _mentions(str(b.get("claim") or ""), p))
            if hit:
                mine.append(b)
                used.add(i)
        rows.append((p, mine))
    return rows, [b for i, b in enumerate(block.get("basis") or []) if i not in used]


def _why(b):
    src = f"<span class='src'>{e(str(b['source']))}</span>" if b.get("source") else ""
    return f"<tr class='why'><td colspan='3'><div>{e(str(b.get('claim') or ''))}{src}</div></td></tr>"


def _block_html(b, img):
    bid = e(b.get("id", ""))
    out = [f"<section class='card' id='{e(b.get('id', ''))}'><h3>{e(b.get('id', ''))}</h3>",
           f"<div class='meta'>{e(str(b.get('sheet') or ''))} · 부품 {len(b.get('refs') or [])}개</div>",
           f"<p class='lead'>{e(str(b.get('purpose') or ''))}</p>"]
    if img:
        png, marks = img
        badges = "".join(f"<a class='badge' href='#{bid}-{n}' style='left:{x}%;top:{y}%'>{n}</a>" for n, x, y in marks)
        out.append(f"<figure><div class='fig'><img alt='{bid} 회로도' src='data:image/png;base64,{base64.b64encode(png).decode()}'>{badges}</div></figure>")
    rows, common = group_basis(b)
    if rows or common:
        out.append("<table><tr><th>부품</th><th>값</th><th>하는 일</th></tr>")
        for n, (p, mine) in enumerate(rows, 1):
            out.append(f"<tr class='part' id='{bid}-{n}'><td class='ref'><span class='num'>{n}</span> {e(str(p.get('ref') or ''))}</td><td class='val'>{e(str(p.get('value') or ''))}</td><td>{e(str(p.get('role') or ''))}</td></tr>")
            out += [_why(x) for x in mine]
        if common:
            out.append("<tr class='group'><td colspan='3'>블록 공통 근거</td></tr>")
            out += [_why(x) for x in common]
        out.append("</table>")
    dev = b.get("deviations") or []
    if dev:
        out.append(f"<details><summary>규칙 예외 {len(dev)}건</summary><table><tr><th>규칙</th><th>대상</th><th>사유</th></tr>")
        out += [f"<tr class='why'><td>{e(str(x.get('rule') or ''))}</td><td>{e(str(x.get('target') or ''))}</td><td>{e(str(x.get('reason') or ''))}</td></tr>" for x in dev]
        out.append("</table></details>")
    return "".join(out) + "</section>"


def _verify_html(res):
    bad = [c for c in res.get("checks") or [] if c.get("result") != "pass"]
    out = ["<section class='card' id='verify'><h3>검증</h3>",
           f"<div class='meta'>{e(res.get('task_id', ''))} · 확인이 필요한 항목 {len(bad)}건</div>"]
    out += [f"<div class='chk {'fail' if c.get('result') == 'fail' else ''}'><b>{e(str(c.get('name') or ''))}</b>{e(str(c.get('detail') or ''))}</div>" for c in bad]
    # checks에 통과 항목이 빠져 있을 수 있어 개수는 세지 않고 summary를 그대로 싣는다
    out.append(f"<details><summary>검증 에이전트 요약 원문</summary><p>{e(res.get('summary') or '')}</p></details></section>")
    return "".join(out)


def render(blocks, verify=None, title="설계 사유 보고서", images=None):
    images = images or {}
    sheets = {}
    for b in blocks:
        sheets.setdefault(b.get("sheet") or "(시트 없음)", []).append(b)
    nav = ["<nav>"] + (["<a href='#verify'>검증</a>"] if verify else [])
    main = [f"<main><h1>{e(title)}</h1>"] + ([_verify_html(verify)] if verify else [])
    for sheet, bs in sheets.items():
        nav.append(f"<b>{e(sheet)}</b>" + "".join(f"<a href='#{e(b.get('id', ''))}'>{e(b.get('id', ''))}</a>" for b in bs))
        main.append(f"<h2>{e(sheet)}</h2>" + "".join(_block_html(b, images.get(b.get("id"))) for b in bs))
    return (f"<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(title)}</title><style>{CSS}</style></head><body><div class='wrap'>{''.join(nav)}</nav>{''.join(main)}</main></div>"
            f"<script>{JS}</script></body></html>")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("blocks")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--sch", help="최상위 .kicad_sch — kicad-cli로 PDF를 만들어 블록 그림을 자른다")
    ap.add_argument("--pdf", help="이미 만든 회로도 PDF")
    ap.add_argument("--verify")
    ap.add_argument("--title", default="설계 사유 보고서")
    a = ap.parse_args(argv)
    blocks = yaml.safe_load(Path(a.blocks).read_text(encoding="utf-8"))["blocks"]
    verify = json.loads(Path(a.verify).read_text(encoding="utf-8")) if a.verify else None
    images = {}
    with tempfile.TemporaryDirectory() as tmp:
        pdf = a.pdf
        if a.sch:
            pdf = Path(tmp) / "sch.pdf"
            export_pdf(a.sch, pdf)
        if pdf:
            import pymupdf
            with pymupdf.open(pdf) as doc:
                images = {b["id"]: block_image(doc, [p["ref"] for p in b.get("parts") or []] or b.get("refs") or []) for b in blocks}
    Path(a.out).write_text(render(blocks, verify, a.title, images), encoding="utf-8")
    miss = [k for k, v in images.items() if v is None]
    print(f"{a.out}: 블록 {len(blocks)}개, 그림 {sum(1 for v in images.values() if v)}개" + (f", 그림 없음 {miss}" if miss else ""))


if __name__ == "__main__":
    sys.exit(main())
