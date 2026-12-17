"""데이터시트 그림(벡터)에서 곡선 점 읽기.

PDF 안의 그래프가 벡터 경로일 때, 눈금 글자 위치를 격자선에 붙여 축을 선형으로 맞추고,
지정한 색의 경로(그 색에서 가장 긴 경로 = 곡선)를 데이터 좌표로 바꿔 원하는 높이·위치의 점을 낸다.
벡터가 없는(스캔·래스터) 그림에는 쓸 수 없다. 로그 축은 지원하지 않는다.

사용법:
  python scripts/ds_curve.py <PDF> <쪽(1부터)> --plot x0,y0,x1,y1 --color r,g,b (--y-at 1.0,2.0 | --x-at 10,50)
    --plot   축 상자(격자 바깥 테두리) 좌표, pt. 가로 눈금 = 상자 아래 숫자 글자, 세로 눈금 = 상자 왼쪽 숫자 글자
    --color  곡선 선 색 (예: 25°C 초록 0,1,0)
    --y-at   이 y 값을 곡선이 지나는 x 값들 (경로 순서)
    --x-at   이 x 값에서 곡선의 y 값들
  출력(JSON): 축 맞춤(눈금 글자 → 값, 잔차), 선 굵기 반에 해당하는 불확실도, 점.
"""
import argparse
import json
import re
import sys


# ---- 순수 함수 (PDF 없이 시험 가능) ----
def fit(pairs):
    """[(pt 위치, 값)] 최소제곱 직선. (기울기, 절편, 최대 잔차[값 단위])"""
    n = len(pairs)
    if n < 2:
        raise ValueError("축 맞춤에 눈금이 2개 이상 필요")
    sx = sum(p for p, _ in pairs); sy = sum(v for _, v in pairs)
    sxx = sum(p * p for p, _ in pairs); sxy = sum(p * v for p, v in pairs)
    den = n * sxx - sx * sx
    if den == 0:
        raise ValueError("눈금 위치가 모두 같음")
    a = (n * sxy - sx * sy) / den
    b = (sy - a * sx) / n
    return a, b, max(abs(a * p + b - v) for p, v in pairs)


def snap(v, cands, tol=3.5):
    """글자 가운데 v를 가장 가까운 격자선에 붙임. tol(pt) 밖이면 None."""
    if not cands:
        return None
    c = min(cands, key=lambda c: abs(c - v))
    return c if abs(c - v) <= tol else None


def cross_x_at_y(pts, y0):
    """꺾은선 pts가 y=y0를 지나는 x들 (경로 순서)."""
    r = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (y1 - y0) * (y2 - y0) <= 0 and y1 != y2:
            r.append(x1 + (x2 - x1) * (y0 - y1) / (y2 - y1))
    return r


def y_at_x(pts, x0):
    """꺾은선 pts의 x=x0에서 y들 (경로 순서)."""
    r = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (x1 - x0) * (x2 - x0) <= 0 and x1 != x2:
            r.append(y1 + (y2 - y1) * (x0 - x1) / (x2 - x1))
    return r


NUM = re.compile(r"[-−–]?\d+(\.\d+)?")


def parse_num(t):
    t = t.strip()
    return float(t.replace("−", "-").replace("–", "-")) if NUM.fullmatch(t) else None


# ---- PDF 읽기 ----
def _fitz():
    try:
        import fitz  # PyMuPDF
    except ImportError:
        sys.exit("PyMuPDF가 없습니다: pip install pymupdf")
    return fitz


def _col(g):
    return tuple(round(x, 2) for x in (g.get("color") or ()))


def read_figure(pdf, page, plot, color, y_at=(), x_at=(), margin=30):
    fitz = _fitz()
    pg = fitz.open(pdf)[page - 1]
    P = fitz.Rect(*plot)
    # 눈금 글자: 상자 아래(가로), 상자 왼쪽(세로)
    xl, yl = [], []
    for b in pg.get_text("dict", clip=fitz.Rect(P.x0 - margin, P.y0 - 5, P.x1 + 5, P.y1 + margin))["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                v = parse_num(s["text"])
                if v is None:
                    continue
                x0, y0, x1, y1 = s["bbox"]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                if cy > P.y1 and P.x0 - 8 <= cx <= P.x1 + 8:
                    xl.append((v, cx))
                elif cx < P.x0 and P.y0 - 8 <= cy <= P.y1 + 8:
                    yl.append((v, cy))
    # 격자선(무채색 직선)
    hs, vs = set(), set()
    G = fitz.Rect(P.x0 - 1, P.y0 - 1, P.x1 + 1, P.y1 + 1)
    best, width = None, 0.0
    for g in pg.get_drawings():
        c = _col(g)
        if c == tuple(color) and G.contains(g["rect"]) and (best is None or len(g["items"]) > len(best["items"])):
            best = g
        if c and max(c) - min(c) > 0.05:
            continue
        for it in g["items"]:
            if it[0] == "l" and G.contains(it[1]) and G.contains(it[2]):
                a, e = it[1], it[2]
                if abs(a.y - e.y) < 0.05 and abs(a.x - e.x) > 20: hs.add(round(a.y, 2))
                if abs(a.x - e.x) < 0.05 and abs(a.y - e.y) > 20: vs.add(round(a.x, 2))
            elif it[0] == "re" and G.contains(it[1]):
                r = it[1]; hs |= {round(r.y0, 2), round(r.y1, 2)}; vs |= {round(r.x0, 2), round(r.x1, 2)}
    if best is None:
        sys.exit(f"색 {color}의 경로가 축 상자 안에 없습니다")
    xp = [(snap(p, sorted(vs)), v) for v, p in xl]; xp = [(p, v) for p, v in xp if p is not None]
    yp = [(snap(p, sorted(hs)), v) for v, p in yl]; yp = [(p, v) for p, v in yp if p is not None]
    ax, ay = fit(xp), fit(yp)
    pts = []
    for it in best["items"]:
        q = (it[1], it[2]) if it[0] == "l" else (it[1], it[4]) if it[0] == "c" else ()
        pts += [(ax[0] * p.x + ax[1], ay[0] * p.y + ay[1]) for p in q]
    hw = (best.get("width") or 0) / 2
    return {
        "x_ticks": {str(v): round(p, 2) for p, v in xp}, "y_ticks": {str(v): round(p, 2) for p, v in yp},
        "fit_residual": {"x": ax[2], "y": ay[2]},
        "scale_pt_per_unit": {"x": 1 / abs(ax[0]), "y": 1 / abs(ay[0])},
        "line_width_pt": best.get("width"),
        "uncertainty_half_line": {"x": hw * abs(ax[0]), "y": hw * abs(ay[0])},
        "x_range": [min(p[0] for p in pts), max(p[0] for p in pts)],
        "y_at": {str(v): cross_x_at_y(pts, v) for v in y_at},
        "x_at": {str(v): y_at_x(pts, v) for v in x_at},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="데이터시트 벡터 그림에서 곡선 점 읽기")
    ap.add_argument("pdf"); ap.add_argument("page", type=int)
    ap.add_argument("--plot", required=True); ap.add_argument("--color", required=True)
    ap.add_argument("--y-at", default=""); ap.add_argument("--x-at", default="")
    a = ap.parse_args(argv)
    nums = lambda s: [float(v) for v in s.split(",") if v.strip()]
    r = read_figure(a.pdf, a.page, nums(a.plot), tuple(round(v, 2) for v in nums(a.color)), nums(a.y_at), nums(a.x_at))
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
