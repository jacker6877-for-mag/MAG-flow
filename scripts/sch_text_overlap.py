"""회로도 PDF의 글자 겹침 검사. 종료 코드: 0 겹침 없음, 1 있음, 2 사용법·파일 없음."""
import argparse
import json
import sys
from pathlib import Path

EDGE = 36.0  # 쪽 테두리 선(안쪽 34pt)과 눈금 글자 띠(pt)
SIDE = 1.0  # 글자 상자 좌우 여백(pt): 글자 옆에 닿기만 한 선은 겹침 아님


def _same(a, b):
    return a[4] == b[4] and all(abs(a[i] - b[i]) < 0.5 for i in range(4))


def _shrunk(w):
    d = (w[3] - w[1]) * 0.15  # 위아래 합쳐 30% 줄임: 붙은 줄 간격은 겹침 아님
    return w[1] + d, w[3] - d


def overlaps(words, min_area=1.0):
    uniq = []
    for w in words:  # 같은 글자·같은 자리 중복(굵게)은 하나로
        if not any(_same(w, u) for u in uniq):
            uniq.append(w)
    words, out = uniq, []
    for i, a in enumerate(words):
        ay0, ay1 = _shrunk(a)
        for b in words[i + 1:]:
            by0, by1 = _shrunk(b)
            x0, x1 = max(a[0], b[0]), min(a[2], b[2])
            y0, y1 = max(ay0, by0), min(ay1, by1)
            if x1 > x0 and y1 > y0 and (x1 - x0) * (y1 - y0) >= min_area:
                out.append({"a": a[4], "b": b[4], "box": [x0, y0, x1, y1]})
    return out


def _skip(x0, y0, x1, y1, w, h):
    """쪽 테두리 눈금 띠와 오른쪽 아래 표제란은 검사에서 뺀다."""
    if x0 < EDGE or x1 > w - EDGE or y0 < EDGE or y1 > h - EDGE:
        return True
    return (x0 + x1) / 2 > w * 0.65 and (y0 + y1) / 2 > h * 0.88


def _open(pdf):
    import pymupdf  # 지연 import
    return pymupdf.open(str(pdf))


def page_words(pdf, page):
    with _open(pdf) as d:
        return _words(d[page - 1])


def _words(pg):
    w, h = pg.rect.width, pg.rect.height
    return [(x0, y0, x1, y1, t) for x0, y0, x1, y1, t, *_ in pg.get_text("words")
            if not _skip(x0, y0, x1, y1, w, h)]


def _clips(seg, box):
    """선분 (x0,y0,x1,y1)이 상자 안을 지나는가 (Liang-Barsky)."""
    x0, y0, x1, y1 = seg[:4]
    hw = seg[4] if len(seg) > 4 else 0.0  # 선 굵기의 절반
    box = (box[0] - hw, box[1] - hw, box[2] + hw, box[3] + hw)
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - box[0]), (dx, box[2] - x0), (-dy, y0 - box[1]), (dy, box[3] - y0)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def graphic_overlaps(words, segments, pad=1.0):
    """글자 상자를 지나는 도형 선분이 있는 글자. 선분이 (pad만큼 넓힌) 상자 안에
    완전히 들어 있으면 그 글자 자신의 획이라 무시한다."""
    # shortcut: 글자 상자 안에 통째로 든 짧은 선분은 글자 획으로 보고 놓침(상자 안에 갇힌 짧은 배선·심볼), 필요하면 글자 획 판별을 정밀화할 것.
    out, seen = [], []
    # 어느 글자의 상자 안에 완전히 든 선분은 글자 획(자기 것이든 이웃 글자 것이든)이라 뺀다
    segments = [g for g in segments if not any(
        w[0] - pad <= min(g[0], g[2]) and max(g[0], g[2]) <= w[2] + pad
        and w[1] - pad <= min(g[1], g[3]) and max(g[1], g[3]) <= w[3] + pad for w in words)]
    for wd in words:
        if any(_same(wd, u) for u in seen):  # 굵게 찍힌 중복
            continue
        seen.append(wd)
        y0, y1 = _shrunk(wd)
        box = (wd[0] + SIDE, y0, wd[2] - SIDE, y1)
        for s in segments:
            if _clips(s, box):
                out.append({"text": wd[4], "box": list(wd[:4])})
                break
    return out


def page_segments(pdf, page):
    with _open(pdf) as d:
        return _segments(d[page - 1])


def _segments(pg):
    """get_drawings()의 선·사각형·곡선(끝점 직선)을 선분으로. 테두리·표제란 도형은 뺀다.
    shortcut: 테두리 띠에 닿는 긴 선분은 통째로 버림, 띠를 지나는 도형 검사가 필요하면 선분을 띠에서 잘라 쓸 것."""
    w, h = pg.rect.width, pg.rect.height
    segs = []
    for d in pg.get_drawings():
        for it in d["items"]:
            if it[0] in ("l", "c"):
                pts = [it[1], it[-1]]
            elif it[0] in ("re", "qu"):
                r = it[1]
                q = r.quad if it[0] == "re" else r
                pts = [q.ul, q.ur, q.lr, q.ll, q.ul]
            else:
                continue
            for a, b in zip(pts, pts[1:]):
                s = (a.x, a.y, b.x, b.y, (d.get("width") or 0) / 2)
                if not _skip(min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3]), w, h):
                    segs.append(s)
    return segs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--page", type=int)
    ap.add_argument("-o")
    a = ap.parse_args(argv)
    if not Path(a.pdf).exists():
        print(f"파일 없음: {a.pdf}")
        return 2
    if a.o and not Path(a.o).resolve().parent.is_dir():
        print(f"-o의 상위 폴더 없음: {a.o}")
        return 2
    try:
        doc = _open(a.pdf)
    except Exception:
        print(f"PDF를 열 수 없음: {a.pdf}")
        return 2
    with doc:
        n = len(doc)
        if a.page is not None and not 1 <= a.page <= n:
            print(f"쪽 번호 범위 밖: {a.page} (1~{n})")
            return 2
        res, gres = [], []
        for p in [a.page] if a.page else range(1, n + 1):
            words = _words(doc[p - 1])
            for o in overlaps(words):
                res.append({"page": p, **o})
                b = o["box"]
                print(f'p{p}: "{o["a"]}" 와 "{o["b"]}" 겹침 ({b[0]:.1f},{b[1]:.1f})')
            for o in graphic_overlaps(words, _segments(doc[p - 1])):
                gres.append({"page": p, **o})
                print(f'p{p}: "{o["text"]}" 가 도형·배선과 겹침 ({o["box"][0]:.1f},{o["box"][1]:.1f})')
    print(f"겹친 글자 {len(res)}쌍, 도형·배선과 겹친 글자 {len(gres)}개")
    if a.o:
        Path(a.o).write_text(json.dumps({"text": res, "graphic": gres}, ensure_ascii=False, indent=1),
                             encoding="utf-8")
    return 1 if res or gres else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
