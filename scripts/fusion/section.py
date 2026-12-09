"""정중앙 단면도 (MECH-S26: 기구 변경·충돌을 물을 때 사용자에게 보여 준다).
사용: python scripts/fusion/section.py <조립 STEP> <out.svg> [--axis y|x] [--offset mm]
         [--note "REF=설명"]... [--mark "x,z,r,설명"]...
  --axis y: XZ 평면(앞에서 본 단면, 가로 x), x: YZ 평면(옆에서 본 단면, 가로 y). 세로는 z.
  --note: 부품 이름 옆에 붙일 설명 (예: "BATTERY=33×30×5.0 mm, 420 mAh"). 이름은 STEP 루트 아래 컴포넌트(ref).
  --mark: 문제 부분 빨간 원 (단면 좌표 mm) + 설명.
단면 선은 Fusion이 STEP 솔리드와 평면의 교선으로 구한다(section_build.py). 결과: <out.svg>와 <out>.json(단면 선).
종료 코드: 0 = 완료, 2 = Fusion/생성 실패, 3 = 사용자 문서 열림(guard)
"""
import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_fusion  # noqa: E402

COLORS = (("CASE", "#6b7280"), ("WALL", "#6b7280"), ("PCB", "#15803d"), ("BATTERY", "#ea580c"), ("BOLT", "#a16207"))
PALETTE = ("#1d4ed8", "#7c3aed", "#0891b2", "#be185d", "#4d7c0f", "#b45309", "#0f766e", "#9333ea")
PX = 14  # mm당 픽셀
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")


def color(name, i=0):
    return next((c for k, c in COLORS if name.upper().startswith(k)), PALETTE[i % len(PALETTE)])


def build_svg(sec, notes=None, marks=(), title=""):
    """sec: {이름: {comp, lines: [[[a, z], ...], ...]}} → SVG 문자열. 이름표는 오른쪽 여백에 z 순서로, 지시선으로 연결."""
    notes = notes or {}
    pts = [p for v in sec.values() for ln in v["lines"] for p in ln]
    if not pts:
        raise ValueError("단면 선 없음 (평면이 부품을 지나지 않음)")
    a0, a1 = min(p[0] for p in pts), max(p[0] for p in pts)
    z0, z1 = min(p[1] for p in pts), max(p[1] for p in pts)
    m, lab_w = 30, 620
    W, H = (a1 - a0) * PX + 2 * m + lab_w, (z1 - z0) * PX + 2 * m + 40
    X = lambda a: m + (a - a0) * PX
    Y = lambda z: m + 30 + (z1 - z) * PX
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" '
           'font-family="Malgun Gothic, sans-serif">', f'<rect width="{W:.0f}" height="{H:.0f}" fill="white"/>',
           f'<text x="{m}" y="20" font-size="15" font-weight="bold">{html.escape(title)}</text>']
    anchors = []
    for i, (name, v) in enumerate(sec.items()):
        c = color(name, i)
        for ln in v["lines"]:
            d = " ".join(f"{X(a):.1f},{Y(z):.1f}" for a, z in ln)
            out.append(f'<polyline points="{d}" fill="none" stroke="{c}" stroke-width="1.4"/>')
        ps = [p for ln in v["lines"] for p in ln]
        top = max(ps, key=lambda p: (p[1], p[0]))  # 이름 지시선은 그 부품 단면의 가장 높은 점에서
        anchors.append((top[1], name, top, c))
    # 이름표: 오른쪽 여백, 높이 순서, 18px 간격
    lx = m + (a1 - a0) * PX + 30
    for i, (_, name, (a, z), c) in enumerate(sorted(anchors, reverse=True)):
        ty = m + 30 + i * 18
        label = name + (f"  {notes[name]}" if name in notes else "")
        out.append(f'<line x1="{X(a):.1f}" y1="{Y(z):.1f}" x2="{lx - 4:.1f}" y2="{ty - 4:.1f}" stroke="{c}" stroke-width="0.6" opacity="0.7"/>')
        out.append(f'<circle cx="{X(a):.1f}" cy="{Y(z):.1f}" r="2" fill="{c}"/>')
        out.append(f'<text x="{lx:.1f}" y="{ty:.1f}" font-size="12" fill="{c}">{html.escape(label)}</text>')
    for a, z, r, text in marks:
        out.append(f'<circle cx="{X(a):.1f}" cy="{Y(z):.1f}" r="{max(r * PX, 8):.1f}" fill="none" stroke="#dc2626" stroke-width="2.5"/>')
        out.append(f'<text x="{X(a) + max(r * PX, 8) + 4:.1f}" y="{Y(z) - max(r * PX, 8):.1f}" font-size="13" font-weight="bold" fill="#dc2626">{html.escape(text)}</text>')
    # 눈금: 10mm 막대
    out.append(f'<line x1="{m}" y1="{H - 14:.0f}" x2="{m + 10 * PX}" y2="{H - 14:.0f}" stroke="black" stroke-width="2"/>'
               f'<text x="{m + 10 * PX + 6}" y="{H - 10:.0f}" font-size="11">10 mm</text>')
    out.append("</svg>")
    return "\n".join(out)


def _png(svg_path, svg):
    """Edge headless로 같은 이름 PNG (사용자가 폰에서도 바로 본다). Edge가 없으면 None."""
    import re
    import subprocess
    if not EDGE.is_file():
        return None
    w, h = (int(float(v)) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())
    png = svg_path.with_suffix(".png")
    png.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--screenshot={png}",
                    f"--window-size={w},{h}", svg_path.as_uri()], capture_output=True, timeout=60)
    import time
    for _ in range(20):  # Edge가 끝난 뒤 조금 늦게 파일을 쓴다 (2026-12-09 실측)
        if png.is_file():
            return png
        time.sleep(0.5)
    return None


def _mark(s):
    a, z, r, text = s.split(",", 3)
    return float(a), float(z), float(r), text


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step")
    ap.add_argument("out")
    ap.add_argument("--axis", choices=("x", "y"), default="y")
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--note", action="append", default=[])
    ap.add_argument("--mark", action="append", default=[], type=_mark)
    ap.add_argument("--title", default="")
    a = ap.parse_args(argv)
    step, out = Path(a.step).resolve(), Path(a.out).resolve()
    js = out.with_suffix(".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    js.unlink(missing_ok=True)
    run_fusion.ensure_fusion()
    run_fusion.guard()
    src = run_fusion.inline_libs((Path(__file__).parent / "section_build.py").read_text(encoding="utf-8"))
    src = (src.replace("__STEP__", str(step)).replace("__AXIS__", a.axis).replace("__OFFSET__", str(a.offset))
           .replace("__OUT__", str(js)))
    try:
        res = run_fusion.run_script(src)
    except RuntimeError as e:
        print(f"Fusion 실패: {e}", file=sys.stderr)
        return 2
    if not js.is_file():
        print("단면 JSON 없음: " + res[:500], file=sys.stderr)
        return 2
    sec = json.loads(js.read_text(encoding="utf-8"))
    notes = dict(n.split("=", 1) for n in a.note)
    title = a.title or f"{'XZ' if a.axis == 'y' else 'YZ'} 단면 ({a.axis} = {a.offset} mm) — {step.name}"
    svg = build_svg(sec, notes, a.mark, title)
    out.write_text(svg, encoding="utf-8")
    png = _png(out, svg)
    print(f"{out} (부품 {len(sec)}개){' / ' + str(png) if png else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
