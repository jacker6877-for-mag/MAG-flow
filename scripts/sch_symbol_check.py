"""새 심볼 비교 그림 (SCH-S16).

데이터시트의 핀 배치 그림·핀 표(왼쪽)와 라이브러리의 새 심볼(오른쪽 ②),
회로도에 놓은 모습(오른쪽 ③, 선택)을 한 장의 PNG로 만든다. 사용자가 눈으로 비교한다.
사각형은 PDF 포인트(왼쪽 위 원점), 쪽 번호는 1부터.
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

try:
    from scripts.sch_block import KICAD_CLI
except ImportError:  # python scripts/sch_symbol_check.py 로 직접 실행할 때
    from sch_block import KICAD_CLI

FONT = "C:/Windows/Fonts/malgunbd.ttf"
LEFT_W, RIGHT_W, PAD, TITLE_H = 900, 440, 20, 60


def _font():
    try:
        return ImageFont.truetype(FONT, 26)
    except OSError:  # 다른 PC에 글꼴이 없을 때
        return ImageFont.load_default(26)


def _crop(pdf: Path, page: int, rect, width: int) -> Image.Image:
    """PDF 쪽의 사각형을 width px 폭으로 렌더한다."""
    clip = pymupdf.Rect(*rect)
    pm = pymupdf.open(str(pdf))[page - 1].get_pixmap(dpi=round(72 * width / clip.width), clip=clip)
    return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def _symbol_image(symlib: Path, symbol: str, width: int) -> Image.Image:
    if f'(symbol "{symbol}"' not in symlib.read_text(encoding="utf-8"):
        raise ValueError(f"심볼 없음: {symbol}")
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([str(KICAD_CLI), "sym", "export", "svg", "-s", symbol, "-o", d, str(symlib)],
                       check=True, capture_output=True)
        svgs = sorted(Path(d).glob(f"{symbol}*.svg"))  # 파일 이름: <심볼>_unit<N>.svg
        if not svgs:
            raise ValueError(f"심볼 그림을 못 만듦: {symbol}")
        page = pymupdf.open(str(svgs[0]))[0]
        pm = page.get_pixmap(dpi=round(72 * width / page.rect.width))
        return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def make(mpn: str, datasheet: Path, page: int, fig_rect, table_rect, symlib: Path, symbol: str,
         out: Path, placed_pdf: Path | None = None, placed_page: int = 1, placed_rect=None,
         rotation: int = 0, source: str = "") -> Path:
    sym = _symbol_image(Path(symlib), symbol, RIGHT_W - 2 * PAD)  # 심볼 없음 오류를 먼저 낸다
    left = [_crop(datasheet, page, fig_rect, LEFT_W - 2 * PAD)]
    if table_rect:
        left.append(_crop(datasheet, page, table_rect, LEFT_W - 2 * PAD))
    right = [("② 만든 심볼 (라이브러리 원본)", sym)]
    if placed_pdf and placed_rect:
        right.append((f"③ 회로도에 놓은 모습 ({rotation}도 회전)",
                      _crop(placed_pdf, placed_page, placed_rect, RIGHT_W - 2 * PAD)))

    h = max(TITLE_H + sum(i.height + PAD for i in left),
            sum(TITLE_H + i.height + PAD for _, i in right)) + PAD
    img = Image.new("RGB", (LEFT_W + RIGHT_W, h), "white")
    d, f = ImageDraw.Draw(img), _font()
    d.text((PAD, PAD), f"① 데이터시트 ({source})" if source else "① 데이터시트", fill="black", font=f)
    y = TITLE_H
    for i in left:
        img.paste(i, (PAD, y))
        y += i.height + PAD
    d.line([(LEFT_W, 10), (LEFT_W, h - 10)], fill=(150, 150, 150), width=3)
    y = 0
    for title, i in right:
        d.text((LEFT_W + PAD, y + PAD), title, fill="black", font=f)
        img.paste(i, (LEFT_W + PAD, y + TITLE_H))
        y += TITLE_H + i.height + PAD
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def _rect(s):
    return tuple(float(v) for v in s.split(",")) if s else None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mpn", required=True)
    p.add_argument("--datasheet", required=True, type=Path)
    p.add_argument("--page", required=True, type=int)
    p.add_argument("--fig", required=True, type=_rect)
    p.add_argument("--table", type=_rect)
    p.add_argument("--symlib", required=True, type=Path)
    p.add_argument("--symbol", required=True)
    p.add_argument("-o", "--out", required=True, type=Path)
    p.add_argument("--placed-pdf", type=Path)
    p.add_argument("--placed-page", type=int, default=1)
    p.add_argument("--placed-rect", type=_rect)
    p.add_argument("--rotation", type=int, default=0)
    p.add_argument("--source", default="")
    a = p.parse_args(argv)
    try:
        print(make(a.mpn, a.datasheet, a.page, a.fig, a.table, a.symlib, a.symbol, a.out,
                   a.placed_pdf, a.placed_page, a.placed_rect, a.rotation, a.source))
    except (ValueError, subprocess.CalledProcessError, OSError) as e:
        err = e.stderr.decode("utf-8", "replace") if isinstance(getattr(e, "stderr", None), bytes) else ""
        print(f"오류: {e} {err.strip()[-300:]}".rstrip(), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
