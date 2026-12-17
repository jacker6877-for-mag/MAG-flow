import tempfile
import unittest
from pathlib import Path

from scripts import sch_text_overlap as sto


class Overlaps(unittest.TestCase):
    def test_apart(self):
        self.assertEqual(sto.overlaps([(0, 0, 10, 10, "A"), (20, 0, 30, 10, "B")]), [])

    def test_half_overlap(self):
        r = sto.overlaps([(0, 0, 10, 10, "A"), (5, 0, 15, 10, "B")])
        self.assertEqual(len(r), 1)
        self.assertEqual({r[0]["a"], r[0]["b"]}, {"A", "B"})

    def test_same_text_same_box_is_bold(self):
        self.assertEqual(sto.overlaps([(0, 0, 10, 10, "A"), (0, 0, 10, 10, "A")]), [])

    def test_small_area(self):
        self.assertEqual(sto.overlaps([(0, 0, 10, 10, "A"), (9.9, 0, 20, 10, "B")]), [])

    def test_stacked_lines_ok(self):
        self.assertEqual(sto.overlaps([(0, 0, 10, 10, "A"), (0, 8, 10, 18, "B")]), [])


class GraphicOverlaps(unittest.TestCase):
    W = [(0, 0, 20, 10, "R1")]

    def test_crossing_line(self):
        self.assertEqual(len(sto.graphic_overlaps(self.W, [(10, -20, 10, 30)])), 1)

    def test_own_stroke(self):
        self.assertEqual(sto.graphic_overlaps(self.W, [(2, 2, 6, 8)]), [])

    def test_beside(self):
        self.assertEqual(sto.graphic_overlaps(self.W, [(30, -20, 30, 30)]), [])

    def test_grazes_margin_only(self):
        self.assertEqual(sto.graphic_overlaps(self.W, [(-10, 9.5, 30, 9.5)]), [])

    def test_neighbour_text_stroke(self):
        w = self.W + [(0, 8, 20, 18, "10K")]
        self.assertEqual(sto.graphic_overlaps(w, [(5, 7, 5, 16)]), [])

    def test_duplicate_word_once(self):
        self.assertEqual(len(sto.graphic_overlaps(self.W * 2, [(10, -20, 10, 30)])), 1)


def _pdf(path, words=(), lines=()):
    import pymupdf
    d = pymupdf.open()
    p = d.new_page(width=842, height=595)
    for xy, txt in words:
        p.insert_text(xy, txt)
    for a, b in lines:
        p.draw_line(a, b)
    d.save(path)


class PageWords(unittest.TestCase):
    def test_drops_border_and_titleblock(self):
        with tempfile.TemporaryDirectory() as t:
            pdf = Path(t) / "a.pdf"
            _pdf(pdf, [((5, 300), "EDGE"), ((400, 300), "KEEP"), ((600, 530), "TITLE"),
                       ((600, 500), "ABOVE"), ((500, 530), "LEFT")])
            texts = {w[4] for w in sto.page_words(pdf, 1)}
        self.assertEqual(texts, {"KEEP", "ABOVE", "LEFT"})


class Segments(unittest.TestCase):
    def test_line_and_rect_edges(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as t:
            pdf = Path(t) / "a.pdf"
            d = pymupdf.open()
            p = d.new_page(width=842, height=595)
            p.draw_line((100, 100), (200, 100))
            p.draw_rect(pymupdf.Rect(300, 300, 340, 320))
            d.save(pdf)
            segs = sto.page_segments(pdf, 1)
        self.assertEqual(len(segs), 5)
        self.assertIn((100.0, 100.0, 200.0, 100.0), {s[:4] for s in segs})


class Cli(unittest.TestCase):
    def run_cli(self, *a):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return sto.main([str(x) for x in a])

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            bad, ok, junk = Path(t) / "bad.pdf", Path(t) / "ok.pdf", Path(t) / "junk.pdf"
            _pdf(bad, [((300, 300), "AB"), ((302, 300), "CD")])
            _pdf(ok, [((300, 300), "AB"), ((400, 300), "CD")])
            junk.write_text("x")
            self.assertEqual(self.run_cli(bad), 1)
            self.assertEqual(self.run_cli(ok), 0)
            self.assertEqual(self.run_cli(Path(t) / "none.pdf"), 2)
            self.assertEqual(self.run_cli(junk), 2)
            self.assertEqual(self.run_cli(ok, "--page", 0), 2)
            self.assertEqual(self.run_cli(ok, "--page", 2), 2)
            self.assertEqual(self.run_cli(ok, "-o", Path(t) / "no" / "o.json"), 2)


if __name__ == "__main__":
    unittest.main()
