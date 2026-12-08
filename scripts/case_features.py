"""interface.yaml → 케이스 형상 항목 (D18). 순수 파이썬, 좌표는 케이스 좌표계(보드 pose 적용).
항목: boss / opening / pcb_rib / pocket (형식은 scripts/fusion/case_lib.py가 소비). 부품 높이는 <dxf>.dims.yaml에서 읽는다.
"""
import math
from pathlib import Path

import yaml

try:
    from scripts.check_interface import outline_points, _inside, default_root
    from scripts.mech_dxf import place_point
except ImportError:
    from check_interface import outline_points, _inside, default_root
    from mech_dxf import place_point

GAP = 0.2          # MECH-S07 노출 부품 개구부 한쪽 틈
WALL = 1.0         # MECH-S04
HOLE = 1.8         # MECH-S15 자가탭 하혈
REST_L = 1.5       # MECH-S19 PCB 거치 리브가 PCB 홀 가장자리 밖으로 나오는 길이 (PCB가 리브 위에 얹힘)
ORDER = {"boss": 0, "pcb_rib": 1, "opening": 2, "pocket": 3}
NEAR = 1.0         # 외곽 변 근접 판정 거리
RIB_W = WALL       # 리브 폭 = 벽 최소 두께 (MECH-S04 ≥ 1.0)


def _box(it):
    """dims body 항목 → (x0, x1, y0, y1, z0, z1)."""
    if "box" in it:
        b = it["box"]
        return (*b["x"], *b["y"], *b["z"])
    c = it["cyl"]
    return (c["x"] - c["r"], c["x"] + c["r"], c["y"] - c["r"], c["y"] + c["r"], *c["z"])


def _dims(part, root):
    p = (Path(root) / part["dxf"]).with_suffix(".dims.yaml")
    if not p.exists():
        raise FileNotFoundError(f"{part['ref']}: dims 파일 없음 ({p})")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _segs_cross(p, q, r, t):
    return _cross(p, q, r) * _cross(p, q, t) < 0 and _cross(r, t, p) * _cross(r, t, q) < 0


def _offset_poly(poly, d):
    """꼭짓점별 마이터 오프셋(d>0 = 바깥). 변이 뒤집히거나 결과가 자기교차하면 ValueError."""
    n, out = len(poly), []
    area = sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))
    s = 1 if area > 0 else -1  # CCW면 오른쪽 법선이 바깥
    unit = lambda a, b: ((b[1] - a[1]) * s / (math.dist(a, b) or 1), -(b[0] - a[0]) * s / (math.dist(a, b) or 1))
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
        n0, n1 = unit(a, b), unit(b, c)
        m = (n0[0] + n1[0], n0[1] + n1[1])
        dot = m[0] * n0[0] + m[1] * n0[1]  # = 1 + n0·n1, 되돌아가는 꼭짓점이면 0
        if dot < 1e-6:
            raise ValueError(f"외곽 오프셋 자기교차: 꼭짓점 {i}에서 방향이 되돌아감")
        out.append((b[0] + m[0] * d / dot, b[1] + m[1] * d / dot))
    for i in range(n):
        o0, o1, p0, p1 = out[i], out[(i + 1) % n], poly[i], poly[(i + 1) % n]
        if math.dist(p0, p1) > 1e-9 and (o1[0] - o0[0]) * (p1[0] - p0[0]) + (o1[1] - o0[1]) * (p1[1] - p0[1]) <= 0:
            raise ValueError(f"외곽 오프셋 자기교차: 변 {i}이 오프셋 {d}mm보다 짧아 뒤집힘")
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _segs_cross(out[i], out[(i + 1) % n], out[j], out[(j + 1) % n]):
                raise ValueError(f"외곽 오프셋 자기교차: 변 {i}와 {j}")
    return out


def _edge_hit(box, poly):
    """bbox(x0,y0,x1,y1)에 가장 가까운 외곽 변: (거리, 바깥 법선, 변 중점). 변을 0.1mm 간격 표본으로 잰다."""
    best = None
    for p, q in zip(poly, poly[1:] + poly[:1]):
        L = math.dist(p, q)
        if L < 1e-9:
            continue
        for i in range(max(1, math.ceil(L / 0.1)) + 1):
            t = i / max(1, math.ceil(L / 0.1))
            x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            d = math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))
            if best is None or d < best[0]:
                nx, ny = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
                mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                if _inside((mid[0] + nx * 0.01, mid[1] + ny * 0.01), poly):
                    nx, ny = -nx, -ny
                best = (d, (nx, ny), (x, y))
    return best


def case_features(iface, root):
    out = []
    for b in iface["boards"]:
        pose = b.get("pose") or {}
        o, r = pose.get("origin", [0, 0, 0]), pose.get("rot_deg", [0, 0, 0])
        if r[0] or r[1]:
            raise NotImplementedError("pose x/y 회전은 1단계 미지원")
        c, s = math.cos(math.radians(r[2])), math.sin(math.radians(r[2]))
        tf = lambda x, y: (x * c - y * s + o[0], x * s + y * c + o[1])
        t, zb = b["thickness_mm"], o[2] - b["thickness_mm"]  # zb = PCB 아래면 z
        poly = [tf(*p) for p in outline_points(b)]
        bid = b["id"]
        for h in b.get("mounting_holes") or []:
            x, y = tf(h["x"], h["y"])
            # MECH-S19: PCB 홀(볼트+3.4)에 보스가 틈(GAP)을 두고 들어가 PCB 윗면까지 올라오고, 옆면 리브 4개가 PCB 아래면을 받친다
            out.append({"kind": "boss", "board": bid, "x": x, "y": y, "od": h["dia"] - 2 * GAP, "hole": HOLE,
                        "z_top": o[2], "rest_z": zb, "rest_r": h["dia"] / 2 + REST_L, "rest_w": RIB_W, "rule": "MECH-S15/S19"})
        for part in b.get("fixed_parts") or []:
            bodies = [_box(i) for i in _dims(part, root).get("body") or []]
            if not bodies:
                raise ValueError(f"{part['ref']}: dims에 body 없음")
            bot = part.get("side", "top") == "bottom"
            pts = [tf(*place_point(x, y, part)) for bx in bodies for x in bx[:2] for y in bx[2:4]]
            x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
            y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
            hz0, hz1 = min(bx[4] for bx in bodies), max(bx[5] for bx in bodies)  # PCB면에서 멀어지는 높이
            z0, z1 = (zb - hz1, zb - hz0) if bot else (o[2] + hz0, o[2] + hz1)
            g = GAP
            hit = _edge_hit((x0, y0, x1, y1), poly)
            if hit[0] <= NEAR:
                nx, ny = hit[1]
                if abs(nx) > abs(ny):
                    face, u0, u1, at = ("+x" if nx > 0 else "-x"), y0, y1, hit[2][0]
                else:
                    face, u0, u1, at = ("+y" if ny > 0 else "-y"), x0, x1, hit[2][1]
                out.append({"kind": "opening", "board": bid, "ref": part["ref"], "face": face,
                            "rect": [u0 - g, z0 - g, u1 + g, z1 + g], "at": at, "depth": GAP + RIB_W, "gap": g, "rule": "MECH-S07"})
            elif part.get("expose") == "top":
                out.append({"kind": "opening", "board": bid, "ref": part["ref"], "face": "top",
                            "rect": [x0 - g, y0 - g, x1 + g, y1 + g], "at": z1, "depth": 0.0, "gap": g, "rule": "MECH-S07"})
            lim = b["max_height_bottom_mm" if bot else "max_height_top_mm"]
            if hz1 > lim:
                out.append({"kind": "pocket", "board": bid, "ref": part["ref"],
                            "box": [[x0 - g, y0 - g, z0 - g], [x1 + g, y1 + g, z1 + g]], "gap": g})
        out.append({"kind": "pcb_rib", "board": bid, "offset": GAP, "z": [zb, o[2]],
                    "inner": _offset_poly(poly, GAP), "outer": _offset_poly(poly, GAP + RIB_W), "width": RIB_W,
                    "rule": "MECH-S07/S04"})
    # 적용 순서(case_lib 전제): 합치기(boss, pcb_rib) → 컷(opening, pocket). 리브가 개구부를 다시 메우지 않게
    return sorted(out, key=lambda f: ORDER[f["kind"]])


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    import argparse
    import json
    ap = argparse.ArgumentParser(description="사용: python scripts/case_features.py <interface.yaml> <out features.json> [--root R]")
    ap.add_argument("yaml")
    ap.add_argument("out")
    ap.add_argument("--root")
    a = ap.parse_args()
    root = Path(a.root) if a.root else default_root(a.yaml)
    feats = case_features(yaml.safe_load(Path(a.yaml).read_text(encoding="utf-8")), root)
    Path(a.out).write_text(json.dumps(feats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"features {len(feats)}")
