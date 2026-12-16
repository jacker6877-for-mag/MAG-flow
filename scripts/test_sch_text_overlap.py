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


class PageWords(unittest.TestCase):
    def test_drops_border_and_titleblock(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as t:
            pdf = Path(t) / "a.pdf"
            d = pymupdf.open()
            p = d.new_page(width=842, height=595)
            p.insert_text((5, 300), "EDGE")
            p.insert_text((400, 300), "KEEP")
            p.insert_text((700, 570), "TITLE")
            d.save(pdf)
            texts = {w[4] for w in sto.page_words(pdf, 1)}
        self.assertEqual(texts, {"KEEP"})


if __name__ == "__main__":
    unittest.main()
