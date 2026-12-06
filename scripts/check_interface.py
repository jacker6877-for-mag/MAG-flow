"""interface.yaml(기구↔회로 계약, shared/contracts/interface.md) 검사.
사용: python scripts/check_interface.py <interface.yaml> [--root 프로젝트루트]
종료 코드: 0 = 오류 없음(경고만 있어도 0), 1 = 오류 있음. 메시지: "<board>/<항목>: <이유>"
"""
import math
import sys
from pathlib import Path

import ezdxf
import yaml
from ezdxf import bbox as dxfbbox

try:
    from scripts.mech_dxf import place_point
except ImportError:  # python scripts/check_interface.py 로 직접 실행
    from mech_dxf import place_point

TOL = 0.01  # yaml↔DXF 좌표 허용 오차(mm)


def load(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _arc_pt(a, deg):
    c, r = a["center"], a["r"]
    return (c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg)))


def _ends(seg):
    """세그먼트 (시작점, 끝점). 호는 start_deg → end_deg 반시계."""
    if "line" in seg:
        p, q = seg["line"]
        return tuple(p), tuple(q)
    a = seg["arc"]
    return _arc_pt(a, a["start_deg"]), _arc_pt(a, a["end_deg"])


def outline_points(board, seg_deg=5):
    """호를 seg_deg 간격 점으로 펼친 닫힌 다각형(첫 점을 끝에 되풀이하지 않음)."""
    pts = []
    for seg in board["outline"]:
        pts.append(_ends(seg)[0])
        if "arc" in seg:
            a = seg["arc"]
            sweep = (a["end_deg"] - a["start_deg"]) % 360 or 360
            n = max(1, math.ceil(sweep / seg_deg))
            pts += [_arc_pt(a, a["start_deg"] + sweep * i / n) for i in range(1, n)]
    return pts


def _inside(pt, poly):  # ray casting
    x, y, ins = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            ins = not ins
    return ins


def _seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = 0 if dx == dy == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _edge_dist(p, poly):
    return min(_seg_dist(p, a, b) for a, b in zip(poly, poly[1:] + poly[:1]))


def _dxf_points(doc):
    """모델스페이스 LINE 끝점·ARC 양끝점."""
    pts = []
    for e in doc.modelspace():
        if e.dxftype() == "LINE":
            pts += [tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]]
        elif e.dxftype() == "ARC":
            a = {"center": tuple(e.dxf.center)[:2], "r": e.dxf.radius}
            pts += [_arc_pt(a, e.dxf.start_angle), _arc_pt(a, e.dxf.end_angle)]
    return pts


def _max_nearest(src, dst):
    return max((min(math.dist(p, q) for q in dst) for p in src), default=0)


def _part_box(path):
    """부품 DXF의 BODY·PADS 바운딩 박스 (x0, y0, x1, y1). 없으면 None."""
    msp = ezdxf.readfile(path).modelspace()
    ents = [e for e in msp if e.dxf.layer in ("BODY", "PADS")]
    if not ents:
        return None
    b = dxfbbox.extents(ents)
    return b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y


def _part_openings(path):
    """부품 DXF OPENING 레이어 원 [(cx, cy, r)] — 부품 안의 빈 관통 구멍(링 엔코더 가운데 등)."""
    # shortcut: 원만 읽는다, 사각 구멍 부품이 나오면 폴리라인도 읽는다
    return [(*tuple(e.dxf.center)[:2], e.dxf.radius) for e in ezdxf.readfile(path).modelspace()
            if e.dxf.layer == "OPENING" and e.dxftype() == "CIRCLE"]


def _in_opening(box, openings, part):
    """box(배치된 사각형) 네 모서리가 part의 OPENING 원 하나 안에 모두 있으면 True."""
    corners = ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))
    for cx, cy, r in openings:
        c = place_point(cx, cy, part)
        if all(math.dist(c, q) <= r for q in corners):
            return True
    return False


def _placed_box(box, part):
    """부품 상자 네 모서리를 place_point로 변환한 외접 사각형(임의 각도에선 보수적)."""
    x0, y0, x1, y1 = box
    out = [place_point(px, py, part) for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    xs, ys = [p[0] for p in out], [p[1] for p in out]
    return min(xs), min(ys), max(xs), max(ys)


def _overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 1e-6 and min(a[3], b[3]) - max(a[1], b[1]) > 1e-6


def _check_board(b, root, other_refs, errs, warns):
    bid = b["id"]
    err = lambda item, why: errs.append(f"{bid}/{item}: {why}")

    segs = b.get("outline") or []
    ends = [_ends(s) for s in segs]
    if not segs or any(math.dist(e[1], ends[(i + 1) % len(ends)][0]) > TOL for i, e in enumerate(ends)):
        err("outline", "닫히지 않음")
        return
    poly = outline_points(b)

    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    for i, h in enumerate(b.get("mounting_holes") or []):
        p = (h["x"], h["y"])
        if not _inside(p, poly):
            err(f"mounting_holes[{i}]", "외곽 밖")
            continue
        # MECH-S11 (설계 11장 제안값): 외곽 변 5mm 이내, 보드 중앙 1/3 영역 밖
        mid = x0 + (x1 - x0) / 3 < p[0] < x1 - (x1 - x0) / 3 and y0 + (y1 - y0) / 3 < p[1] < y1 - (y1 - y0) / 3
        if _edge_dist(p, poly) > 5 or mid:
            warns.append(f"{bid}/mounting_holes[{i}]: MECH-S11 홀이 외곽 쪽이 아님 (변에서 5mm 이내, 중앙 1/3 밖이어야 함)")

    if not (b.get("dxf") and (root / b["dxf"]).is_file()):
        err("dxf", "파일 없음")
    else:
        d = _dxf_points(ezdxf.readfile(root / b["dxf"]))
        ypts = [p for e in ends for p in e]
        if not d or max(_max_nearest(ypts, d), _max_nearest(d, ypts)) > TOL:
            err("dxf", "외곽 불일치")

    parts = b.get("fixed_parts") or []
    boxes, openings = {}, {}
    for p in parts:
        f = root / p["dxf"] if p.get("dxf") else None
        if not f or not f.is_file():
            err(f"fixed_parts[{p['ref']}]", "dxf 없음")
        else:
            box = _part_box(f)
            if box:
                boxes[p["ref"]] = _placed_box(box, p)
            openings[p["ref"]] = _part_openings(f)
        if p.get("mate") and p["mate"] not in other_refs:
            err(f"fixed_parts[{p['ref']}]", f"mate {p['mate']} 없음")
    for i, p in enumerate(parts):
        for q in parts[i + 1:]:
            if p.get("side", "top") == q.get("side", "top") and p["ref"] in boxes and q["ref"] in boxes \
                    and _overlap(boxes[p["ref"]], boxes[q["ref"]])                     and not _in_opening(boxes[q["ref"]], openings[p["ref"]], p)                     and not _in_opening(boxes[p["ref"]], openings[q["ref"]], q):
                err("fixed_parts", f"{p['ref']}↔{q['ref']} 겹침")

    if not (b.get("placement_dxf") and (root / b["placement_dxf"]).is_file()):
        err("placement", "파일 없음")
    else:
        cs = [tuple(e.dxf.location)[:2] for e in ezdxf.readfile(root / b["placement_dxf"]).modelspace()
              if e.dxftype() == "POINT" and e.dxf.layer == "CENTER"]
        for p in parts:  # 가장 가까운 CENTER 점으로 대응
            if not cs or min(math.dist((p["x"], p["y"]), c) for c in cs) > TOL:
                err("placement", f"{p['ref']} 중심 불일치")


def check(iface, root):
    root, errs, warns = Path(root), [], []
    boards = iface.get("boards") or []
    for b in boards:
        others = {p["ref"] for o in boards if o is not b for p in o.get("fixed_parts") or []}
        _check_board(b, root, others, errs, warns)
    return errs, warns


def default_root(yaml_path):
    """yaml의 조상(자기 폴더 포함) 중 00-Spec이 있는 첫 폴더, 없으면 yaml 폴더."""
    d = Path(yaml_path).resolve().parent
    return next((a for a in [d, *d.parents] if (a / "00-Spec").is_dir()), d)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("yaml")
    ap.add_argument("--root")
    a = ap.parse_args()
    e, w = check(load(a.yaml), Path(a.root) if a.root else default_root(a.yaml))
    print(chr(10).join([f"오류: {m}" for m in e] + [f"경고: {m}" for m in w]) or "통과")
    sys.exit(1 if e else 0)
