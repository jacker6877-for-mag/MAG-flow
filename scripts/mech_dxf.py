"""사용: python scripts/mech_dxf.py part <dims.yaml> <out.dxf> | outline <interface.yaml> <board_id> <out.dxf> | placement <interface.yaml> <board_id> <out.dxf> [--root R]
     | svg <out.svg> <dxf> [<dxf> ...]  (확인용 그림: 부품 DXF는 데이터시트 랜드 패턴 그림과 나란히 본다)
yaml(dims·interface)에서 DXF를 직접 쓴다 (ezdxf). 레이어: BODY PADS(실제 패드 모양) DRILL SILK(선폭 0.2) PIN1(실크 1번 핀 표시) CENTER HOLES OPENING.
부품 DXF는 부품 원점(랜드 패턴 바깥 사각형 중심) 기준, 배치 DXF는 보드 좌표.
"""
import math
from pathlib import Path

import ezdxf

LAYERS = ("BODY", "PADS", "CENTER", "PIN1", "HOLES")  # 옛 기본 레이어 (check_pcb_part가 필요한 레이어를 dims로 정한다)
ALL_LAYERS = LAYERS + ("SILK", "DRILL", "OPENING")
SILK_LW = 20  # 실크 선폭 0.2mm (DXF lineweight 단위 1/100 mm, 사용자 원칙)
Q = 0.41421356  # 90° 호의 bulge = tan(90°/4)


def place_point(px, py, part):
    """부품 좌표 → 보드 좌표: side=bottom이면 x 반전 → rot(CCW) → (x, y) 이동 (KiCad 뒷면 규약)."""
    if part.get("side", "top") == "bottom":
        px = -px
    t = math.radians(part.get("rot", 0))
    c, s = math.cos(t), math.sin(t)
    return px * c - py * s + part["x"], px * s + py * c + part["y"]


def _rect(cx, cy, w, h):
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


def _rot(pts, cx, cy, deg):
    """(x, y[, bulge]) 점들을 (cx, cy) 기준 deg° 반시계 회전."""
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return [(cx + (p[0] - cx) * c - (p[1] - cy) * s, cy + (p[0] - cx) * s + (p[1] - cy) * c, *p[2:]) for p in pts]


def shape_points(cx, cy, w, h, shape="rect", rot=0, rratio=0.25):
    """패드·드릴 모양 → 닫힌 폴리라인 점 (x, y, bulge). circle은 None (원으로 그린다)."""
    if shape == "circle" or (shape == "oval" and abs(w - h) < 1e-9):
        return None
    if shape == "oval":  # 양 끝 반원 (stadium)
        r = min(w, h) / 2
        if w >= h:
            pts = [(cx - w / 2 + r, cy - r, 0), (cx + w / 2 - r, cy - r, 1), (cx + w / 2 - r, cy + r, 0), (cx - w / 2 + r, cy + r, 1)]
        else:
            pts = [(cx + r, cy - h / 2 + r, 0), (cx + r, cy + h / 2 - r, 1), (cx - r, cy + h / 2 - r, 0), (cx - r, cy - h / 2 + r, 1)]
    elif shape == "roundrect":
        r = min(w, h) * rratio
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
        pts = [(x0 + r, y0, 0), (x1 - r, y0, Q), (x1, y0 + r, 0), (x1, y1 - r, Q), (x1 - r, y1, 0), (x0 + r, y1, Q), (x0, y1 - r, 0), (x0, y0 + r, Q)]
    else:
        pts = [(x, y, 0) for x, y in _rect(cx, cy, w, h)]
    return _rot(pts, cx, cy, rot)


def _shape(msp, layer, cx, cy, w, h, shape="rect", rot=0, rratio=0.25, lw=None):
    at = {"layer": layer, **({"lineweight": lw} if lw else {})}
    pts = shape_points(cx, cy, w, h, shape, rot, rratio)
    if pts is None:
        msp.add_circle((cx, cy), w / 2, dxfattribs=at)
    else:
        msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs=at)


def _arc_points(a, n=16):
    """세 점(start, mid, end) 호 → 점 목록."""
    (x1, y1), (x2, y2), (x3, y3) = a["start"], a["mid"], a["end"]
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-12:
        return [a["start"], a["end"]]
    ux = ((x1 ** 2 + y1 ** 2) * (y2 - y3) + (x2 ** 2 + y2 ** 2) * (y3 - y1) + (x3 ** 2 + y3 ** 2) * (y1 - y2)) / d
    uy = ((x1 ** 2 + y1 ** 2) * (x3 - x2) + (x2 ** 2 + y2 ** 2) * (x1 - x3) + (x3 ** 2 + y3 ** 2) * (x2 - x1)) / d
    r = math.dist((ux, uy), (x1, y1))
    ang = lambda x, y: math.atan2(y - uy, x - ux)
    t1, t2, t3 = ang(x1, y1), ang(x2, y2), ang(x3, y3)
    ccw = (t2 - t1) % (2 * math.pi) < (t3 - t1) % (2 * math.pi)
    span = (t3 - t1) % (2 * math.pi) if ccw else -((t1 - t3) % (2 * math.pi))
    return [(ux + r * math.cos(t1 + span * i / n), uy + r * math.sin(t1 + span * i / n)) for i in range(n + 1)]


def _poly_prims(pts, closed=True):
    """(x, y, bulge) 폴리라인 → 선 [x1,y1,x2,y2] / 세 점 호 [x1,y1,xm,ym,x2,y2] 목록."""
    lines, arcs = [], []
    n = len(pts)
    for i in range(n if closed else n - 1):
        (x1, y1, b), (x2, y2) = pts[i][:3] if len(pts[i]) > 2 else (*pts[i], 0), pts[(i + 1) % n][:2]
        if not b:
            lines.append([x1, y1, x2, y2])
            continue
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2  # 호 가운데 점: 현 중점에서 수직으로 sagitta = b × 현/2
        dx, dy = x2 - x1, y2 - y1
        arcs.append([x1, y1, mx + b * dy / 2, my - b * dx / 2, x2, y2])
    return lines, arcs


def land_prims(dims):
    """Fusion 랜드 패턴 스케치용 도형: {pads|drill|holes|silk: {lines, arcs, circles}} (mm, Y 위)."""
    out = {k: {"lines": [], "arcs": [], "circles": []} for k in ("pads", "drill", "holes", "silk")}

    def add(key, cx, cy, w, h, shape, rot, rr=0.25):
        pts = shape_points(cx, cy, w, h, shape, rot, rr)
        if pts is None:
            out[key]["circles"].append([cx, cy, w / 2])
        else:
            l, a = _poly_prims(pts)
            out[key]["lines"] += l
            out[key]["arcs"] += a
    for p in dims.get("pads") or []:
        add("pads", p["x"], p["y"], p["w"], p["h"], p.get("shape", "rect"), p.get("rot", 0), p.get("rratio", 0.25))
        if dr := p.get("drill"):
            add("drill", p["x"], p["y"], dr.get("w", dr.get("dia")), dr.get("h", dr.get("dia")), "circle" if "dia" in dr else "oval", p.get("rot", 0))
    for h in dims.get("holes") or []:
        out["holes"]["circles"].append([h["x"], h["y"], h["dia"] / 2])
    for sk in dims.get("silk") or []:
        if "line" in sk:
            out["silk"]["lines"].append([*sk["line"][0], *sk["line"][1]])
        elif "circle" in sk:
            out["silk"]["circles"].append([sk["circle"]["x"], sk["circle"]["y"], sk["circle"]["r"]])
        elif "arc" in sk:
            a = sk["arc"]
            out["silk"]["arcs"].append([*a["start"], *a["mid"], *a["end"]])
        elif "poly" in sk:
            out["silk"]["lines"] += _poly_prims([(*q, 0) for q in sk["poly"]], sk.get("closed", True))[0]
    m = dims.get("pin1_mark") or _pin1_mark(dims)
    if m:
        out["silk"]["circles"].append([m["x"], m["y"], m["r"]])
    out["silk_area"] = _silk_area(out["silk"])
    return out


def _silk_area(silk, w=SILK_LW / 100):
    """실크 선 → 선폭 w 띠 사각형 [[x,y]×4] 목록 (STEP에 남길 두께 0 면용; 호·원은 짧은 선분으로 근사)."""
    segs = [l for l in silk["lines"]]
    for a in silk["arcs"]:
        p = _arc_points({"start": a[0:2], "mid": a[2:4], "end": a[4:6]})
        segs += [[*p[i], *p[i + 1]] for i in range(len(p) - 1)]
    for cx, cy, r in silk["circles"]:
        p = [(cx + r * math.cos(2 * math.pi * i / 24), cy + r * math.sin(2 * math.pi * i / 24)) for i in range(25)]
        segs += [[*p[i], *p[i + 1]] for i in range(24)]
    quads = []
    for x1, y1, x2, y2 in segs:
        L = math.dist((x1, y1), (x2, y2))
        if L < 1e-9:
            continue
        ux, uy = (x2 - x1) / L * w / 2, (y2 - y1) / L * w / 2  # 양 끝도 w/2 늘려 이음매를 메운다
        nx, ny = -uy, ux
        quads.append([[x1 - ux + nx, y1 - uy + ny], [x2 + ux + nx, y2 + uy + ny], [x2 + ux - nx, y2 + uy - ny], [x1 - ux - nx, y1 - uy - ny]])
    return quads


def part_dxf(dims, out):
    d = ezdxf.new()
    for n in ALL_LAYERS:
        d.layers.add(n)
    for n in ("SILK", "PIN1"):
        d.layers.get(n).dxf.lineweight = SILK_LW
    msp = d.modelspace()
    at = lambda n: {"layer": n}
    for b in dims.get("body") or []:
        if "box" in b:
            (x0, x1), (y0, y1) = b["box"]["x"], b["box"]["y"]
            msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs=at("BODY"))
        else:
            c = b["cyl"]
            msp.add_circle((c["x"], c["y"]), c["r"], dxfattribs=at("BODY"))
    for p in dims.get("pads") or []:
        _shape(msp, "PADS", p["x"], p["y"], p["w"], p["h"], p.get("shape", "rect"), p.get("rot", 0), p.get("rratio", 0.25))
        if dr := p.get("drill"):
            _shape(msp, "DRILL", p["x"], p["y"], dr.get("w", dr.get("dia")), dr.get("h", dr.get("dia")),
                   "circle" if "dia" in dr else "oval", p.get("rot", 0))
    for h in dims.get("holes") or []:
        msp.add_circle((h["x"], h["y"]), h["dia"] / 2, dxfattribs=at("HOLES"))
    for o in dims.get("openings") or []:  # 부품 안 빈 관통 구멍 (check_interface 겹침 예외)
        msp.add_circle((o["x"], o["y"]), o["dia"] / 2, dxfattribs=at("OPENING"))
    silk = {"layer": "SILK", "lineweight": SILK_LW}
    for s in dims.get("silk") or []:
        if "line" in s:
            msp.add_line(*[tuple(q) for q in s["line"]], dxfattribs=silk)
        elif "circle" in s:
            msp.add_circle((s["circle"]["x"], s["circle"]["y"]), s["circle"]["r"], dxfattribs=silk)
        elif "arc" in s:
            msp.add_lwpolyline(_arc_points(s["arc"]), dxfattribs=silk)
        elif "poly" in s:
            msp.add_lwpolyline([tuple(q) for q in s["poly"]], close=s.get("closed", True), dxfattribs=silk)
    m = dims.get("pin1_mark") or _pin1_mark(dims)
    if m:
        msp.add_circle((m["x"], m["y"]), m["r"], dxfattribs={"layer": "PIN1", "lineweight": SILK_LW})
    msp.add_line((-0.5, 0), (0.5, 0), dxfattribs=at("CENTER"))
    msp.add_line((0, -0.5), (0, 0.5), dxfattribs=at("CENTER"))
    d.saveas(out)


def _pin1_mark(dims):
    try:
        from scripts import footprint
    except ImportError:
        import footprint
    names = {p["name"] for p in dims.get("pads") or []}
    return footprint.pin1_mark(dims["pads"], dims["pin1"]) if dims.get("pin1") in names else None


def _add_outline(msp, board, at=None):
    for s in board["outline"]:
        if "line" in s:
            msp.add_line(*s["line"], dxfattribs=at)
        else:
            a = s["arc"]
            msp.add_arc(a["center"], a["r"], a["start_deg"], a["end_deg"], dxfattribs=at)


def outline_dxf(board, out):
    d = ezdxf.new()
    _add_outline(d.modelspace(), board)
    d.saveas(out)


def board_center(board):
    """PCB 정중앙: 외곽에 호가 있으면 가장 큰 호의 중심(원형 PCB), 없으면 외곽 선 끝점의 외접 사각형 중심."""
    arcs = [s["arc"] for s in board.get("outline") or [] if "arc" in s]
    if arcs:
        return tuple(max(arcs, key=lambda a: a["r"])["center"][:2])
    pts = [p for s in board.get("outline") or [] for p in s.get("line", [])]
    return ((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2, (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2)


def part_coords(board):
    """부품 중심 좌표를 PCB 정중앙 기준으로 (ref, mpn, x, y, rot, side) 목록. 사용자 보고·조립용."""
    cx, cy = board_center(board)
    return [(p["ref"], p.get("mpn", ""), round(p["x"] - cx, 3), round(p["y"] - cy, 3), p.get("rot", 0), p.get("side", "top"))
            for p in board.get("fixed_parts") or []]


def placement_dxf(board, root, out):
    """각 fixed_part의 부품 DXF를 변환해 합치고, CENTER 레이어에 부품 중심 POINT, OUTLINE 레이어에 PCB 외곽을 쓴다."""
    d = ezdxf.new()
    for n in ALL_LAYERS + ("OUTLINE", "REF"):
        d.layers.add(n)
    msp = d.modelspace()
    if board.get("outline"):
        _add_outline(msp, board, {"layer": "OUTLINE"})
    for part in board.get("fixed_parts") or []:
        pt = lambda p: place_point(p[0], p[1], part)
        flip = -1 if part.get("side", "top") == "bottom" else 1  # 뒤집으면 호 방향(bulge)도 반대
        for e in ezdxf.readfile(Path(root) / part["dxf"]).modelspace():
            at = {"layer": e.dxf.layer}
            if e.dxf.hasattr("lineweight"):
                at["lineweight"] = e.dxf.lineweight
            if e.dxftype() == "LWPOLYLINE":
                msp.add_lwpolyline([(*pt(p), b * flip) for *p, b in e.get_points("xyb")], format="xyb", close=e.closed, dxfattribs=at)
            elif e.dxftype() == "CIRCLE":
                msp.add_circle(pt(tuple(e.dxf.center)), e.dxf.radius, dxfattribs=at)
            elif e.dxftype() == "LINE":
                msp.add_line(pt(tuple(e.dxf.start)), pt(tuple(e.dxf.end)), dxfattribs=at)
        msp.add_point((part["x"], part["y"]), dxfattribs={"layer": "CENTER"})
        msp.add_text(part["ref"], height=0.8, dxfattribs={"layer": "REF"}).set_placement((part["x"], part["y"]))
    d.saveas(out)


EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")


def to_png(svg_path):
    """Edge headless로 같은 이름 PNG (사용자가 DXF와 함께 바로 본다, MECH-S25). Edge가 없으면 None."""
    import re
    svg_path = Path(svg_path).resolve()
    svg = svg_path.read_text(encoding="utf-8")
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


COLORS = {"BODY": "#888", "PADS": "#c33", "DRILL": "#222", "PIN1": "#a0a", "SILK": "#a0a", "HOLES": "#080",
          "OPENING": "#f80", "CENTER": "#aaa", "OUTLINE": "#000", "REF": "#00c"}


def svg(dxfs, out, width=1200):
    """DXF 여러 개를 한 SVG로 (사람 확인용: 데이터시트 랜드 패턴 그림과 나란히 본다). Y 위 → SVG Y 아래로 뒤집는다."""
    els, xs, ys = [], [], []
    for f in dxfs:
        for e in ezdxf.readfile(f).modelspace():
            c, t = COLORS.get(e.dxf.layer, "#000"), e.dxftype()
            sw = 0.2 if e.dxf.layer in ("SILK", "PIN1") else 0.05
            if t == "LWPOLYLINE":
                pts = e.get_points("xyb")
                d, n = f"M{pts[0][0]:.4f},{-pts[0][1]:.4f}", len(pts)
                for i in range(n if e.closed else n - 1):
                    (x1, y1, b), (x2, y2, _) = pts[i], pts[(i + 1) % n]
                    if b:
                        r = math.dist((x1, y1), (x2, y2)) / 2 * (1 + b * b) / (2 * abs(b))
                        d += f" A{r:.4f},{r:.4f} 0 {int(abs(b) > 1)} {int(b < 0)} {x2:.4f},{-y2:.4f}"
                    else:
                        d += f" L{x2:.4f},{-y2:.4f}"
                    xs += [x1, x2]
                    ys += [y1, y2]
                els.append(f'<path d="{d}{" Z" if e.closed else ""}" fill="none" stroke="{c}" stroke-width="{sw}"/>')
            elif t == "CIRCLE":
                x, y, r = e.dxf.center.x, e.dxf.center.y, e.dxf.radius
                xs += [x - r, x + r]
                ys += [y - r, y + r]
                els.append(f'<circle cx="{x:.4f}" cy="{-y:.4f}" r="{r:.4f}" fill="none" stroke="{c}" stroke-width="{sw}"/>')
            elif t == "LINE":
                a, b = e.dxf.start, e.dxf.end
                xs += [a.x, b.x]
                ys += [a.y, b.y]
                els.append(f'<line x1="{a.x:.4f}" y1="{-a.y:.4f}" x2="{b.x:.4f}" y2="{-b.y:.4f}" stroke="{c}" stroke-width="{sw}"/>')
            elif t == "TEXT":
                x, y = e.dxf.insert.x, e.dxf.insert.y
                els.append(f'<text x="{x:.3f}" y="{-y:.3f}" font-size="{e.dxf.height:.2f}" fill="{c}" font-family="Arial">{e.dxf.text}</text>')
            elif t == "ARC":
                pts = [(e.dxf.center.x + e.dxf.radius * math.cos(math.radians(a)), e.dxf.center.y + e.dxf.radius * math.sin(math.radians(a)))
                       for a in (e.dxf.start_angle, e.dxf.end_angle)]
                span = (e.dxf.end_angle - e.dxf.start_angle) % 360
                xs += [e.dxf.center.x - e.dxf.radius, e.dxf.center.x + e.dxf.radius]
                ys += [e.dxf.center.y - e.dxf.radius, e.dxf.center.y + e.dxf.radius]
                els.append(f'<path d="M{pts[0][0]:.4f},{-pts[0][1]:.4f} A{e.dxf.radius:.4f},{e.dxf.radius:.4f} 0 {int(span > 180)} 0 '
                           f'{pts[1][0]:.4f},{-pts[1][1]:.4f}" fill="none" stroke="#000" stroke-width="0.1"/>')
    x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    grid = "".join(f'<line x1="{x}" y1="{-y1}" x2="{x}" y2="{-y0}" stroke="#eee" stroke-width="0.02"/>' for x in range(math.ceil(x0), math.floor(x1) + 1))
    Path(out).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.3f} {-y1:.3f} {x1 - x0:.3f} {y1 - y0:.3f}" '
                         f'width="{width}" height="{width * (y1 - y0) / (x1 - x0):.0f}" style="background:#fff">{grid}{"".join(els)}</svg>', encoding="utf-8")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    import argparse
    import yaml
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["part", "outline", "placement", "coords", "svg"])
    ap.add_argument("src")
    ap.add_argument("rest", nargs="+")  # part: out / 그 외: board_id out
    ap.add_argument("--root")
    a = ap.parse_args()
    if a.cmd == "svg":  # svg <out.svg> <dxf...>
        svg(a.rest, a.src)
        png = to_png(a.src)
        print(f"쓴 파일: {a.src}{' / ' + str(png) if png else ''}")
        sys.exit(0)
    y = yaml.safe_load(Path(a.src).read_text(encoding="utf-8"))
    if a.cmd == "part":
        part_dxf(y, a.rest[0])
    else:
        board = next((b for b in y["boards"] if b["id"] == a.rest[0]), None)
        if board is None:
            sys.exit(f"보드 id 없음: {a.rest[0]} (있는 id: {', '.join(str(b['id']) for b in y['boards'])})")
        if a.cmd == "outline":
            outline_dxf(board, a.rest[1])
        elif a.cmd == "coords":  # coords <iface> <board_id> <out.csv>: PCB 정중앙 기준 부품 중심·각도
            import csv
            with open(a.rest[1], "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["ref", "mpn", "x_mm", "y_mm", "rot_deg", "side"])
                w.writerows(part_coords(board))
        else:
            from check_interface import default_root
            placement_dxf(board, Path(a.root) if a.root else default_root(a.src), a.rest[1])
    print(f"쓴 파일: {a.rest[-1]}")
