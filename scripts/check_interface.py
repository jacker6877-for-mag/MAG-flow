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
PCB_T = 1.6        # MECH-S20 PCB 두께 고정 (2026-12-08 사용자 원칙)
HOLE_ADD = 3.4     # MECH-S19 PCB 조립 홀 지름 = 볼트 + 3.4 (M2 → 5.4)
USB_PROTRUDE = 1.0  # MECH-S18 USB-C 앞면은 PCB 외곽에서 1mm 밖 (2026-12-12 사용자 정정: "외벽에서 1mm 안쪽"이 아님)
USB_RECESS_MIN = 1.2  # MECH-S44 바깥 막 1.0(MECH-S04) + 앞면 간극 0.2 → 케이스 외벽에서 1.2 이상 안쪽 (사용자 예: 벽 2, PCB 간극 0.2, 돌출 1)
USB_TOL = 0.1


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


def _part_shapes(path):
    """부품 DXF의 BODY·PADS 도형마다 볼록 다각형 점 목록 (원·호·bulge는 잘게 나눈다).
    부품 전체 외접 사각형으로 비교하면 링 엔코더 사각형 모서리가 링 밖 LED를 덮어 거짓 겹침이 났다 (2026-12-08 실측)."""
    from ezdxf import path as dxfpath
    out = []
    for e in ezdxf.readfile(path).modelspace():
        if e.dxf.layer not in ("BODY", "PADS"):
            continue
        try:
            pts = [(v.x, v.y) for v in dxfpath.make_path(e).flattening(0.05)]
        except (TypeError, ValueError):
            continue
        if len(pts) >= 3:
            out.append(_hull(pts))
    return out


def _hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for q in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], q) <= 0:
            hi.pop()
        hi.append(q)
    return lo[:-1] + hi[:-1]


def _convex_overlap(a, b):
    """두 볼록 다각형이 1e-6보다 깊게 겹치면 True (분리축 정리)."""
    for poly in (a, b):
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = y1 - y2, x2 - x1
            n = math.hypot(nx, ny)
            if n < 1e-12:
                continue
            pa = [(x * nx + y * ny) / n for x, y in a]
            pb = [(x * nx + y * ny) / n for x, y in b]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= 1e-6:
                return False
    return True


def _shapes_overlap(sa, sb, open_a, open_b, pa, pb):
    """배치된 도형 목록끼리 겹침. 상대 부품 OPENING 원 안에 통째로 든 도형은 뺀다."""
    def inside(poly, openings, part):
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        return _in_opening((min(xs), min(ys), max(xs), max(ys)), openings, part)
    for a in sa:
        if inside(a, open_b, pb):
            continue
        ba = (min(q[0] for q in a), min(q[1] for q in a), max(q[0] for q in a), max(q[1] for q in a))
        for b in sb:
            bb = (min(q[0] for q in b), min(q[1] for q in b), max(q[0] for q in b), max(q[1] for q in b))
            if _overlap(ba, bb) and not inside(b, open_a, pa) and _convex_overlap(a, b):
                return True
    return False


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


def _to_case(pt, b):
    """보드 좌표 → 케이스 좌표 (pose: z축 회전 후 원점 이동)."""
    pose = b.get("pose") or {}
    o, rz = (pose.get("origin") or [0, 0, 0]), math.radians((pose.get("rot_deg") or [0, 0, 0])[2])
    return (pt[0] * math.cos(rz) - pt[1] * math.sin(rz) + o[0], pt[0] * math.sin(rz) + pt[1] * math.cos(rz) + o[1])


def _usb_face(box, b, case_poly):
    """배치된 USB 몸체 상자 네 변 중점 가운데 케이스 외벽에 가장 가까운 것(보드 좌표) → (외벽까지 거리, 케이스 안인지, 보드 좌표 점)."""
    x0, y0, x1, y1 = box
    mids = [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)]
    m = min(mids, key=lambda q: _edge_dist(_to_case(q, b), case_poly))
    return _edge_dist(_to_case(m, b), case_poly), _inside(_to_case(m, b), case_poly), m


def _check_board(b, root, other_refs, errs, warns, case_poly=None):
    bid = b["id"]
    err = lambda item, why: errs.append(f"{bid}/{item}: {why}")
    if b.get("thickness_mm") != PCB_T:
        err("thickness_mm", f"MECH-S20 PCB 두께는 {PCB_T} 고정 (지금 {b.get('thickness_mm')})")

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
        try:
            want = float(str(h.get("screw", "")).upper().lstrip("M")) + HOLE_ADD
        except ValueError:
            want = None
        if want is None or abs(h.get("dia", 0) - want) > TOL:
            err(f"mounting_holes[{i}]", f"MECH-S19 조립 홀 지름은 볼트+{HOLE_ADD} ({h.get('screw')} → {want if want else '?'}), 지금 {h.get('dia')}")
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
    boxes, openings, shapes = {}, {}, {}
    for p in parts:
        f = root / p["dxf"] if p.get("dxf") else None
        if not f or not f.is_file():
            err(f"fixed_parts[{p['ref']}]", "dxf 없음")
        else:
            box = _part_box(f)
            if box:
                boxes[p["ref"]] = _placed_box(box, p)
            openings[p["ref"]] = _part_openings(f)
            shapes[p["ref"]] = [[place_point(x, y, p) for x, y in poly] for poly in _part_shapes(f)]
        if p.get("mate") and p["mate"] not in other_refs:
            err(f"fixed_parts[{p['ref']}]", f"mate {p['mate']} 없음")
        if "usb" in str(p.get("type", "")).lower() and p["ref"] in boxes:  # MECH-S18
            if not case_poly:
                err(f"fixed_parts[{p['ref']}]", "MECH-S18 USB 위치 검사에 케이스 외곽(case.outer) 필요")
            else:
                d, ins, m = _usb_face(boxes[p["ref"]], b, case_poly)
                if not ins or d < USB_RECESS_MIN - 1e-6:
                    err(f"fixed_parts[{p['ref']}]", f"MECH-S44 USB 앞면은 케이스 외벽에서 {USB_RECESS_MIN}mm 이상 안쪽 (바깥 막 1.0 + 간극 0.2, 지금 {'밖으로 ' if not ins else ''}{d:.2f}mm)")
                pd = _edge_dist(m, poly) * (-1 if _inside(m, poly) else 1)
                if abs(pd - USB_PROTRUDE) > USB_TOL:
                    err(f"fixed_parts[{p['ref']}]", f"MECH-S18 USB 앞면은 PCB 외곽에서 {USB_PROTRUDE}mm 밖 (지금 {pd:.2f}mm)")
    for i, p in enumerate(parts):
        for q in parts[i + 1:]:
            if p.get("side", "top") == q.get("side", "top") and p["ref"] in boxes and q["ref"] in boxes \
                    and _overlap(boxes[p["ref"]], boxes[q["ref"]]) \
                    and _shapes_overlap(shapes[p["ref"]], shapes[q["ref"]], openings[p["ref"]], openings[q["ref"]], p, q):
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
    outer = (iface.get("case") or {}).get("outer")
    case_poly = outline_points({"outline": outer}) if outer else None
    for b in boards:
        others = {p["ref"] for o in boards if o is not b for p in o.get("fixed_parts") or []}
        _check_board(b, root, others, errs, warns, case_poly)
    _check_functions(iface, root, errs)
    return errs, warns


def _check_functions(iface, root, errs):
    """요구사항 기능마다 배치된 부품이 있어야 한다 (2026-12-08 원칙: 기능에 해당하는 모든 부품이 PCB에 실장).
    spec functions[] 중 needs에 hw가 있는(또는 needs가 없는) 기능은 interface.yaml functions[{function, refs}]의 refs가 모두 fixed_parts에 있어야 한다."""
    spec = Path(root) / "00-Spec" / "spec.yaml"
    try:
        want = [f.get("function") for f in (load(spec).get("functions") or [])
                if isinstance(f, dict) and "hw" in (f.get("needs") or ["hw"])] if spec.is_file() else []
    except (yaml.YAMLError, OSError, AttributeError):
        return errs.append("functions: spec.yaml 읽기 실패")
    if not want:
        return
    placed = {p["ref"] for b in iface.get("boards") or [] for p in b.get("fixed_parts") or []}
    have = {f.get("function"): f.get("refs") or [] for f in iface.get("functions") or [] if isinstance(f, dict)}
    for fn in want:
        refs = have.get(fn)
        if not refs:
            errs.append(f"functions/{fn}: 배치된 부품 없음 (interface.yaml functions[{{function, refs}}])")
        elif missing := [r for r in refs if r not in placed]:
            errs.append(f"functions/{fn}: fixed_parts에 없는 ref {', '.join(missing)}")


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
