"""MECH-S46 부품 간격: interface.yaml 배치에서 같은 면 부품끼리 최소 거리(BODY·PADS 볼록 도형 기준)를 한도 미만만 출력.
사용: python scripts/part_spacing.py <interface.yaml> <프로젝트 루트> [한도 mm]
한도 기본 0.5 = KiCad 라이브러리 규칙 KLC F5.3 courtyard 여유 0.25 × 2 (courtyard끼리 닿지 않는 최소값). 수동 부품·배선 자리는 포함하지 않으므로 이 값은 바닥값이다.
주의: 링 부품 안쪽에 넣은 부품(엔코더 가운데 스위치)은 볼록 도형이라 0으로 나온다 — 설계 의도면 무시하고 이유를 남긴다."""
import math, sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_interface as ci
from mech_dxf import place_point

def seg_d(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay or 1)))
    return math.dist(p, (a[0] + t * ax, a[1] + t * ay))

def poly_d(A, B):
    if ci._convex_overlap(A, B):
        return 0.0
    return min(min(seg_d(p, B[i], B[(i + 1) % len(B)]) for p in A for i in range(len(B))),
               min(seg_d(p, A[i], A[(i + 1) % len(A)]) for p in B for i in range(len(A))))

iface = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
root = Path(sys.argv[2]); lim = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
for b in iface["boards"]:
    parts = [p for p in b.get("fixed_parts") or [] if p.get("dxf") and (root / p["dxf"]).is_file()]
    sh = {p["ref"]: [[place_point(x, y, p) for x, y in poly] for poly in ci._part_shapes(root / p["dxf"])] for p in parts}
    rows = []
    for i, p in enumerate(parts):
        for q in parts[i + 1:]:
            if p.get("side", "top") != q.get("side", "top"):
                continue
            d = min((poly_d(A, B) for A in sh[p["ref"]] for B in sh[q["ref"]]), default=99)
            if d < lim:
                rows.append((d, p["ref"], q["ref"]))
    print(f"[{b['id']}] 부품 {len(parts)}개, {lim} mm 미만 {len(rows)}쌍")
    for d, a, c in sorted(rows):
        print(f"  {a:6s} ↔ {c:6s} {d:.2f}")
    # PCB 외곽 간격 (2026-12-13 사용자: 외곽에 붙으면 DRC 오류). JLCPCB 구리–routed 외곽 ≥0.2 + 외형 공차 ±0.2 → 같은 한도로 본다.
    # 외곽을 넘는 부품(USB처럼 의도적으로 튀어나온 것)은 "외곽 넘음"으로 따로 표시
    out = ci.outline_points(b)
    edge = []
    for p in parts:
        pts = [q for poly in sh[p["ref"]] for q in poly]
        cross = any(not ci._inside(q, out) for q in pts)
        d = min(ci._edge_dist(q, out) for q in pts)
        if cross or d < lim:
            edge.append((d if not cross else -1, p["ref"]))
    print(f"[{b['id']}] PCB 외곽 {lim} mm 미만 {len(edge)}개")
    for d, r in sorted(edge):
        print(f"  {r:6s} " + ("외곽 넘음" if d < 0 else f"{d:.2f}"))
