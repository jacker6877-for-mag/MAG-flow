"""PCB 이슈 그림: 보드 한 구역을 넷별 색으로 그리고 문제 영역을 표시한다 (사용자 규칙 2026-12-21: 판정 질문에는 이 그림을 붙인다).

  python scripts/pcb_shot.py <board.kicad_pcb> <out.png> <x0> <y0> <x1> <y1> --nets A,B,C [--layer F.Cu] [--courtyard REF,REF] [--mark x0,y0,x1,y1,글자 ...] [--scale 40]

--nets  색으로 구별할 넷(순서대로 색 배정). 나머지 배선·패드는 회색. 그 넷에 물린 패드는 같은 색 + "부품.핀" 글자.
--layer 그릴 구리층 하나(기본 F.Cu). 비아와 관통 패드는 어느 층에서나 그린다.
--courtyard  그 부품들의 코트야드 외곽선을 부품마다 다른 색으로 그리고 부품 번호를 적는다.
--mark  빨간 테두리와 글자(번호·설명). 여러 번 줄 수 있다.
보드는 읽기만 한다. pcbnew가 필요한 부분은 KiCad 파이썬으로 뽑는다.
"""
import json
import subprocess
import sys
from pathlib import Path

KICAD_PY = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")
COLORS = ["#ff4d4d", "#4da6ff", "#ffd24d", "#5ee08a", "#ff8ad8", "#ff9f40", "#b48cff", "#40e0d0"]
DUMP = """import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); m = pcbnew.ToMM; L = sys.argv[2]; o = {"tracks": [], "vias": [], "pads": [], "crtyd": {}}
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA": o["vias"].append([t.GetNetname(), m(t.GetPosition().x), m(t.GetPosition().y), m(t.GetWidth(pcbnew.F_Cu))])
    elif b.GetLayerName(t.GetLayer()) == L: o["tracks"].append([t.GetNetname(), m(t.GetStart().x), m(t.GetStart().y), m(t.GetEnd().x), m(t.GetEnd().y), m(t.GetWidth())])
for fp in b.GetFootprints():
    c = fp.GetCourtyard(pcbnew.F_CrtYd)
    if c.OutlineCount(): o["crtyd"][fp.GetReference()] = [[m(c.Outline(0).CPoint(i).x), m(c.Outline(0).CPoint(i).y)] for i in range(c.Outline(0).PointCount())]
    for p in fp.Pads():
        if p.IsOnLayer(b.GetLayerID(L)):
            bb = p.GetBoundingBox(); o["pads"].append([p.GetNetname(), fp.GetReference() + "." + p.GetNumber(), m(bb.GetLeft()), m(bb.GetTop()), m(bb.GetRight()), m(bb.GetBottom())])
print(json.dumps(o))
"""


def draw(data, box, nets, marks, scale, out, title="", refs=()):
    from PIL import Image, ImageDraw, ImageFont
    x0, y0, x1, y1 = box
    W, H = round((x1 - x0) * scale), round((y1 - y0) * scale)
    im = Image.new("RGB", (W, H), "#101418")
    d = ImageDraw.Draw(im)
    try:
        font, small = ImageFont.truetype("malgun.ttf", 20), ImageFont.truetype("malgun.ttf", 13)
    except OSError:
        font = small = ImageFont.load_default()
    px = lambda x, y: ((x - x0) * scale, (y - y0) * scale)
    col = {n: COLORS[i % len(COLORS)] for i, n in enumerate(nets)}
    for hot in (False, True):                       # 회색을 먼저, 색 넷을 위에
        for n, a, b, c, e, w in data["tracks"]:
            if (n in col) == hot:
                d.line([px(a, b), px(c, e)], fill=col.get(n, "#4a5058"), width=max(1, round(w * scale)))
                r = w * scale / 2
                for q in (px(a, b), px(c, e)):
                    d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col.get(n, "#4a5058"))
        for n, name, a, b, c, e in data["pads"]:
            if (n in col) == hot:
                d.rectangle([px(a, b), px(c, e)], fill=col.get(n, "#7a828c"), outline="#e8e8e8" if hot else None)
                if hot:
                    d.text(px(c, b), name, fill="#ffffff", font=small)
        for n, x, y, dia in data["vias"]:
            if (n in col) == hot:
                q, r = px(x, y), dia * scale / 2
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col.get(n, "#5a6068"), outline="#ffffff" if hot else "#30363c")
                d.ellipse([q[0] - r / 2, q[1] - r / 2, q[0] + r / 2, q[1] + r / 2], fill="#101418")
    for i, ref in enumerate(refs):                  # 코트야드 외곽선
        pts = [px(x, y) for x, y in data.get("crtyd", {}).get(ref, [])]
        if pts:
            c = COLORS[::-1][i % len(COLORS)]
            d.line(pts + pts[:1], fill=c, width=3)
            d.text((min(p[0] for p in pts) + 4, min(p[1] for p in pts) + 2), ref, fill=c, font=font)
    for a, b, c, e, text in marks:
        d.rectangle([px(a, b), px(c, e)], outline="#ff2020", width=3)
        d.text((px(a, b)[0] + 4, px(a, b)[1] - 26 if px(a, b)[1] > 28 else px(c, e)[1] + 2), text, fill="#ff6060", font=font)
    rows = ([title] if title else []) + list(nets) + ["그 밖의 넷·패드"]
    d.rectangle([6, 6, 24 + max(d.textlength(r, font=font) for r in rows) + 30, 12 + 26 * len(rows)], fill="#000000", outline="#606060")
    for i, r in enumerate(rows):
        c = "#ffffff" if (title and i == 0) else col.get(r, "#7a828c")
        d.rectangle([12, 14 + 26 * i, 30, 30 + 26 * i], fill=c)
        d.text((38, 10 + 26 * i), r, fill="#ffffff", font=font)
    im.save(out)


def main(argv):
    opt = lambda k, dflt=None: argv[argv.index(k) + 1] if k in argv else dflt
    if len(argv) < 6 or "--nets" not in argv:
        sys.exit(__doc__)
    layer = opt("--layer", "F.Cu")
    r = subprocess.run([str(KICAD_PY), "-c", DUMP, argv[0], layer], capture_output=True, text=True, encoding="utf-8", errors="replace")
    data = json.loads(r.stdout[r.stdout.index("{"):])
    marks = []
    for i, a in enumerate(argv):
        if a == "--mark":
            p = argv[i + 1].split(",", 4)
            marks.append((*map(float, p[:4]), p[4] if len(p) > 4 else ""))
    draw(data, tuple(map(float, argv[2:6])), [n for n in opt("--nets").split(",") if n], marks, float(opt("--scale", 40)), argv[1], layer,
         [r for r in (opt("--courtyard") or "").split(",") if r])
    print(argv[1])


if __name__ == "__main__":
    main(sys.argv[1:])
