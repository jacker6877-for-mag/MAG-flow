"""설계 사유 보고서: blocks.yaml(블록별 목적·부품 사유·근거·예외)과 검증 결과 JSON을 HTML 한 장으로.

    python scripts/sch_report.py <blocks.yaml> -o <report.html> [--verify <99-Agent/R-....json>] [--title <제목>]

모델을 쓰지 않는다. 글은 blocks.yaml에 적힌 그대로 옮긴다.
shortcut: 회로도 그림·전원 트리·계산표는 넣지 않는다, 사용자가 요구하면 추가.
"""
import argparse
import json
import sys
from html import escape as e
from pathlib import Path

import yaml

CSS = """body{font-family:'Malgun Gothic',sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;line-height:1.5}
table{border-collapse:collapse;width:100%;margin:8px 0 16px}th,td{border:1px solid #bbb;padding:4px 8px;vertical-align:top;text-align:left;font-size:14px}
th{background:#eee}h2{border-bottom:2px solid #333;margin-top:36px}h3{margin-top:28px}.fail{background:#fdd}.warn{background:#ffd}.src{color:#555;font-size:13px}"""


def _table(heads, rows, cls=None):
    if not rows:
        return ""
    out = ["<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in heads) + "</tr>"]
    for i, r in enumerate(rows):
        c = f' class="{cls[i]}"' if cls and cls[i] else ""
        out.append(f"<tr{c}>" + "".join(f"<td>{e(str(x if x is not None else ''))}</td>" for x in r) + "</tr>")
    return "".join(out) + "</table>"


def _verify_html(res):
    checks = res.get("checks") or []
    bad = [c for c in checks if c.get("result") != "pass"]
    # 검증 결과의 checks에는 통과 항목이 빠져 있을 수 있어 개수는 세지 않고 summary를 그대로 싣는다
    out = [f"<h2>검증 요약</h2><p>{e(res.get('task_id', ''))} — {e(res.get('summary') or '')}</p>"]
    if bad:
        out.append("<p><b>사용자 확인이 필요한 항목</b></p>")
        out.append(_table(["항목", "판정", "내용"], [(c.get("name"), c.get("result"), c.get("detail")) for c in bad],
                          ["fail" if c.get("result") == "fail" else "warn" for c in bad]))
    return "".join(out)


def render(blocks, verify=None, title="설계 사유 보고서"):
    out = [f"<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><title>{e(title)}</title><style>{CSS}</style></head><body><h1>{e(title)}</h1>"]
    if verify:
        out.append(_verify_html(verify))
    sheets = {}
    for b in blocks:
        sheets.setdefault(b.get("sheet") or "(시트 없음)", []).append(b)
    for sheet, bs in sheets.items():
        out.append(f"<h2>{e(sheet)}</h2>")
        for b in bs:
            out.append(f"<h3>{e(b.get('id', ''))} <span class='src'>(블록 {e(str(b.get('block', '')))}, 부품 {e(', '.join(b.get('refs') or []))})</span></h3>")
            out.append(f"<p>{e(str(b.get('purpose') or ''))}</p>")
            out.append(_table(["부품", "값", "하는 일", "고른 이유", "근거"],
                              [(p.get("ref"), p.get("value"), p.get("role"), p.get("why"), p.get("source")) for p in b.get("parts") or []]))
            out.append(_table(["설계 근거", "출처"], [(x.get("claim"), x.get("source")) for x in b.get("basis") or []]))
            out.append(_table(["규칙 예외", "대상", "사유"], [(x.get("rule"), x.get("target"), x.get("reason")) for x in b.get("deviations") or []]))
            out.append(_table(["PCB에서 붙일 부품", "가까이 둘 곳", "이유"], [(x.get("part"), x.get("near"), x.get("why")) for x in b.get("place_near") or []]))
    return "".join(out) + "</body></html>"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("blocks")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--verify")
    ap.add_argument("--title", default="설계 사유 보고서")
    a = ap.parse_args(argv)
    blocks = yaml.safe_load(Path(a.blocks).read_text(encoding="utf-8"))["blocks"]
    verify = json.loads(Path(a.verify).read_text(encoding="utf-8")) if a.verify else None
    Path(a.out).write_text(render(blocks, verify, a.title), encoding="utf-8")
    print(f"{a.out}: 블록 {len(blocks)}개")


if __name__ == "__main__":
    sys.exit(main())
