"""회로도 PDF의 글자 겹침 검사. 종료 코드: 0 겹침 없음, 1 있음, 2 사용법·파일 없음."""
import argparse
import json
import sys
from pathlib import Path

EDGE = 15.0  # 쪽 테두리 눈금 글자 폭(pt)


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
            if _same(a, b):
                continue
            by0, by1 = _shrunk(b)
            x0, x1 = max(a[0], b[0]), min(a[2], b[2])
            y0, y1 = max(ay0, by0), min(ay1, by1)
            if x1 > x0 and y1 > y0 and (x1 - x0) * (y1 - y0) >= min_area:
                out.append({"a": a[4], "b": b[4], "box": [x0, y0, x1, y1]})
    return out


def page_words(pdf, page):
    import pymupdf  # 지연 import
    pg = pymupdf.open(str(pdf))[page - 1]
    w, h = pg.rect.width, pg.rect.height
    keep = []
    for x0, y0, x1, y1, t, *_ in pg.get_text("words"):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if x0 < EDGE or x1 > w - EDGE or y0 < EDGE or y1 > h - EDGE:
            continue
        if cx > w * 0.65 and cy > h * 0.88:
            continue
        keep.append((x0, y0, x1, y1, t))
    return keep


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--page", type=int)
    ap.add_argument("-o")
    a = ap.parse_args(argv)
    if not Path(a.pdf).exists():
        print(f"파일 없음: {a.pdf}")
        return 2
    import pymupdf
    n = len(pymupdf.open(a.pdf))
    pages = [a.page] if a.page else range(1, n + 1)
    res = []
    for p in pages:
        for o in overlaps(page_words(a.pdf, p)):
            res.append({"page": p, **o})
            b = o["box"]
            print(f'p{p}: "{o["a"]}" 와 "{o["b"]}" 겹침 ({b[0]:.1f},{b[1]:.1f})')
    print(f"겹친 글자 {len(res)}쌍")
    if a.o:
        Path(a.o).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if res else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
