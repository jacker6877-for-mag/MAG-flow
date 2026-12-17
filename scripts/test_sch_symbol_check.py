import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from scripts import sch_symbol_check as ssc
from scripts.sch_block import KICAD_CLI

DS = Path("C:/Users/Jacker_Desk/Desktop/Project/00. Claude Agents/projects/interview-test/02-PCB/"
          "05-Datasheet/TLV75533PDQNR/LDO_TexasInstruments_TLV75533PDQNR.pdf")
LIB = Path("shared/kicad/hw.kicad_sym")


class SchSymbolCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    @unittest.skipUnless(KICAD_CLI.exists() and DS.exists(), "kicad-cli 또는 데이터시트 없음")
    def test_makes_side_by_side_image(self):
        out = ssc.make("TLV75533PDQNR", DS, 3, (55, 95, 305, 230), (55, 392, 560, 590),
                       LIB, "TLV75533PDQN", self.dir / "a.png", source="SBVS320D p.3")
        with Image.open(out) as im:
            w, h = im.size
        self.assertGreater(w, 1300)
        self.assertGreater(h, 600)

    @unittest.skipUnless(KICAD_CLI.exists() and DS.exists(), "kicad-cli 또는 데이터시트 없음")
    def test_placed_image_adds_third_panel(self):
        a = ssc.make("X", DS, 3, (55, 95, 305, 230), None, LIB, "TLV75533PDQN", self.dir / "a.png")
        b = ssc.make("X", DS, 3, (55, 95, 305, 230), None, LIB, "TLV75533PDQN", self.dir / "b.png",
                     placed_pdf=DS, placed_page=3, placed_rect=(55, 95, 305, 230), rotation=180)
        with Image.open(a) as ia, Image.open(b) as ib:
            self.assertEqual(ia.size[0], ib.size[0])
            self.assertNotEqual(ia.tobytes(), ib.tobytes())

    def test_unknown_symbol_raises(self):
        with self.assertRaisesRegex(ValueError, "심볼 없음"):
            ssc.make("X", DS, 3, (0, 0, 10, 10), None, LIB, "NOPE", self.dir / "b.png")

    def test_cli_error_shows_kicad_stderr(self):  # I4
        err = io.StringIO()
        with mock.patch.object(ssc, "make", side_effect=subprocess.CalledProcessError(1, "kicad-cli",
                                                                                     stderr=b"Symbol not found")), \
                contextlib.redirect_stderr(err):
            rc = ssc.main(["--mpn", "X", "--datasheet", "a.pdf", "--page", "1", "--fig", "0,0,1,1",
                           "--symlib", "a.kicad_sym", "--symbol", "X", "-o", "x.png"])
        self.assertEqual(rc, 1)
        self.assertIn("Symbol not found", err.getvalue())


if __name__ == "__main__":
    unittest.main()
