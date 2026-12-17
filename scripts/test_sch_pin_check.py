"""sch_pin_check.py 시험: python -m unittest scripts.test_sch_pin_check"""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import sch_pin_check as pc

PINMAP = [{"num": "1", "name": "OUT", "page": 3}, {"num": "2", "name": "GND", "page": 3},
          {"num": "3", "name": "EN/UVLO", "page": 3}, {"num": "4", "name": "IN", "page": 3}]
SYM = [("1", "OUT"), ("2", "GND"), ("3", "EN"), ("4", "IN")]

LIB = '''(kicad_symbol_lib
  (symbol "A1"
    (symbol "A1_1_1"
      (pin power_out line (at 0 0 0) (length 2.54) (name "OUT" (effects (font (size 1 1)))) (number "1" (effects (font (size 1 1)))))
      (pin input line (at 0 0 0) (length 2.54)
        (name "EN" (effects (font (size 1 1))))
        (number "2" (effects (font (size 1 1)))))
    )
  )
  (symbol "A10"
    (pin input line (at 0 0 0) (length 2.54) (name "X" (effects)) (number "9" (effects)))
  )
)'''


class Compare(unittest.TestCase):
    def test_same(self):
        self.assertEqual(pc.compare(SYM, PINMAP), [])

    def test_extra_and_missing_pin(self):
        self.assertEqual(pc.compare(SYM + [("5", "NC")], PINMAP), ["심볼에만 있음: 5"])
        self.assertEqual(pc.compare(SYM[:3], PINMAP), ["데이터시트에만 있음: 4"])

    def test_name_differs(self):
        p = pc.compare([("1", "VOUT"), *SYM[1:]], PINMAP)
        self.assertEqual(len(p), 1)
        self.assertIn("1", p[0])
        self.assertIn("OUT", p[0])

    def test_slash_and_punctuation(self):
        self.assertEqual(pc.compare([("3", "uvlo")] + SYM[:2] + SYM[3:], PINMAP), [])
        self.assertEqual(pc.compare([("1", "out"), ("2", "G_ND"), ("3", "EN"), ("4", "IN")], PINMAP), [])

    def test_polarity_distinct(self):
        pm = [{"num": "1", "name": "IN+", "page": 1}, {"num": "2", "name": "IN-", "page": 1}]
        self.assertEqual(pc.compare([("1", "IN+"), ("2", "IN-")], pm), [])
        self.assertEqual(len(pc.compare([("1", "IN-"), ("2", "IN+")], pm)), 2)
        self.assertEqual(len(pc.compare([("1", "IN"), ("2", "IN")], pm[:1] + pm[1:])), 2)

    def test_duplicate_symbol_pin_number(self):
        p = pc.compare(SYM + [("2", "VSS")], PINMAP)
        self.assertEqual(len(p), 1)
        self.assertIn("2번 핀 이름이 여럿", p[0])
        self.assertEqual(pc.compare(SYM + [("2", "GND")], PINMAP), [])

    def test_read_symbol(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "l.kicad_sym"
            f.write_text(LIB, encoding="utf-8")
            self.assertEqual(pc.read_pins(f, "A1"), [("1", "OUT"), ("2", "EN")])  # A10과 섞이지 않음
            self.assertEqual(pc.read_pins(f, "A10"), [("9", "X")])
            with self.assertRaises(KeyError):
                pc.read_pins(f, "ZZ")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            f, r = Path(d) / "l.kicad_sym", Path(d) / "ref.yaml"
            f.write_text(LIB, encoding="utf-8")
            r.write_text(yaml.safe_dump({"pinmap": [{"num": "1", "name": "OUT", "page": 1},
                                                    {"num": "2", "name": "EN", "page": 1}]}), encoding="utf-8")
            run = lambda *a: pc.main(["--symlib", str(f), "--ref", str(r), *a])
            with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())):
                self.assertEqual(run("--symbol", "A1"), 0)
                self.assertEqual(run("--symbol", "A10"), 1)
                self.assertEqual(run("--symbol", "ZZ"), 2)
            r.write_text("mpn: X\n", encoding="utf-8")  # pinmap 없음 -> 비교할 것이 없음
            with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())):
                self.assertEqual(run("--symbol", "A1"), 2)


if __name__ == "__main__":
    unittest.main()
