"""사용: python scripts/mech_dxf.py part <dims.yaml> <out.dxf> | outline <interface.yaml> <board_id> <out.dxf> | placement <interface.yaml> <board_id> <out.dxf> [--root R]
yaml(dims·interface)에서 DXF를 직접 쓴다 (ezdxf). 레이어: BODY PADS CENTER PIN1 HOLES (+ 선택 OPENING).
부품 DXF는 부품 원점(패드 패턴 중심) 기준, 배치 DXF는 보드 좌표.
"""
import math
from pathlib import Path

import ezdxf

LAYERS = ("BODY", "PADS", "CENTER", "PIN1", "HOLES")


def place_point(px, py, part):
    """부품 좌표 → 보드 좌표: side=bottom이면 x 반전 → rot(CCW) → (x, y) 이동 (KiCad 뒷면 규약)."""
    if part.get("side", "top") == "bottom":
        px = -px
    t = math.radians(part.get("rot", 0))
    c, s = math.cos(t), math.sin(t)
    return px * c - py * s + part["x"], px * s + py * c + part["y"]


def _rect(cx, cy, w, h):
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


def part_dxf(dims, out):
    d = ezdxf.new()
    for n in LAYERS:
        d.layers.add(n)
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
        msp.add_lwpolyline(_rect(p["x"], p["y"], p["w"], p["h"]), close=True, dxfattribs=at("PADS"))
        if p["name"] == dims.get("pin1"):
            msp.add_circle((p["x"], p["y"]), 0.15, dxfattribs=at("PIN1"))
    for h in dims.get("holes") or []:
        msp.add_circle((h["x"], h["y"]), h["dia"] / 2, dxfattribs=at("HOLES"))
    for o in dims.get("openings") or []:  # 부품 안 빈 관통 구멍 (check_interface 겹침 예외)
        msp.add_circle((o["x"], o["y"]), o["dia"] / 2, dxfattribs=at("OPENING"))
    msp.add_line((-0.5, 0), (0.5, 0), dxfattribs=at("CENTER"))
    msp.add_line((0, -0.5), (0, 0.5), dxfattribs=at("CENTER"))
    d.saveas(out)


def outline_dxf(board, out):
    d = ezdxf.new()
    msp = d.modelspace()
    for s in board["outline"]:
        if "line" in s:
            msp.add_line(*s["line"])
        else:
            a = s["arc"]
            msp.add_arc(a["center"], a["r"], a["start_deg"], a["end_deg"])
    d.saveas(out)


def placement_dxf(board, root, out):
    """각 fixed_part의 부품 DXF를 변환해 합치고, CENTER 레이어에 부품 중심 POINT를 쓴다."""
    d = ezdxf.new()
    for n in LAYERS:
        d.layers.add(n)
    msp = d.modelspace()
    for part in board.get("fixed_parts") or []:
        pt = lambda p: place_point(p[0], p[1], part)
        for e in ezdxf.readfile(Path(root) / part["dxf"]).modelspace():
            at = {"layer": e.dxf.layer}
            if e.dxftype() == "LWPOLYLINE":
                msp.add_lwpolyline([pt(p) for p in e.get_points()], close=e.closed, dxfattribs=at)
            elif e.dxftype() == "CIRCLE":
                msp.add_circle(pt(tuple(e.dxf.center)), e.dxf.radius, dxfattribs=at)
            elif e.dxftype() == "LINE":
                msp.add_line(pt(tuple(e.dxf.start)), pt(tuple(e.dxf.end)), dxfattribs=at)
        msp.add_point((part["x"], part["y"]), dxfattribs={"layer": "CENTER"})
    d.saveas(out)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    import argparse
    import yaml
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["part", "outline", "placement"])
    ap.add_argument("src")
    ap.add_argument("rest", nargs="+")  # part: out / 그 외: board_id out
    ap.add_argument("--root")
    a = ap.parse_args()
    y = yaml.safe_load(Path(a.src).read_text(encoding="utf-8"))
    if a.cmd == "part":
        part_dxf(y, a.rest[0])
    else:
        board = next((b for b in y["boards"] if b["id"] == a.rest[0]), None)
        if board is None:
            sys.exit(f"보드 id 없음: {a.rest[0]} (있는 id: {', '.join(str(b['id']) for b in y['boards'])})")
        if a.cmd == "outline":
            outline_dxf(board, a.rest[1])
        else:
            from check_interface import default_root
            placement_dxf(board, Path(a.root) if a.root else default_root(a.src), a.rest[1])
    print(f"쓴 파일: {a.rest[-1]}")
