import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import sch_block as sb

FIX = Path(__file__).parent / "fixtures" / "sch"
BLK = FIX / "blk_rc.kicad_sch"


def export_netlist(root: Path) -> str:
    out = root.parent / "net.xml"
    subprocess.run([str(sb.KICAD_CLI), "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", str(out), str(root)], check=True, capture_output=True)
    return out.read_text(encoding="utf-8")


class SchBlock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.root = Path(shutil.copy(FIX / "root.kicad_sch", d))
        self.power = Path(shutil.copy(FIX / "Power.kicad_sch", d))

    def tearDown(self):
        self.tmp.cleanup()

    def test_items_ignores_parens_in_strings(self):
        tags = [t for t, _, _ in sb.items('(kicad_sch (paper "A(4") (wire (pts (xy 0 0))))')]
        self.assertEqual(tags, ["paper", "wire"])

    def test_stamp_moves_substitutes_and_renumbers(self):
        r = sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "ESP32"})
        t = self.power.read_text(encoding="utf-8")
        self.assertEqual(r["refs"], {"R1": "R1", "C1": "C1"})
        self.assertIn('(label "SIG_ESP32"', t)
        self.assertNotIn("{NAME}", t)
        self.assertIn(sb.sheet_path(self.root, "Power.kicad_sch"), t)
        self.assertIn("(at 50.8 80.01 0)", t)          # R1 (0, 3.81) + at
        self.assertIn("(xy 50.8 76.2) (xy 55.88 76.2)", t)
        self.assertEqual(t.count('(symbol "Device:R"'), 1)  # lib_symbols 정의 추가

    def test_second_stamp_gets_next_refs_and_new_uuids(self):
        sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        r = sb.stamp(BLK, self.power, self.root, (50.8, 127.0), {"NAME": "B"})
        self.assertEqual(r["refs"], {"R1": "R2", "C1": "C2"})
        t = self.power.read_text(encoding="utf-8")
        uu = re.findall(r"\(uuid \"?([0-9a-f-]{36})", t)
        self.assertEqual(len(uu), len(set(uu)))
        self.assertEqual(t.count('(symbol "Device:R"'), 1)  # 정의는 한 번만
        self.assertIn('"#PWR02"', t)

    def test_missing_var_writes_nothing(self):            # Review Focus 3
        before = self.power.read_bytes()
        with self.assertRaisesRegex(sb.BlockError, "NAME"):
            sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {})
        self.assertEqual(self.power.read_bytes(), before)

    def test_off_grid_rejected(self):
        with self.assertRaisesRegex(sb.BlockError, "격자"):
            sb.stamp(BLK, self.power, self.root, (50.0, 76.2), {"NAME": "A"})

    def test_overlap_rejected(self):                       # Review Focus 2
        sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        before = self.power.read_bytes()
        with self.assertRaisesRegex(sb.BlockError, "겹침"):
            sb.stamp(BLK, self.power, self.root, (53.34, 76.2), {"NAME": "B"})
        self.assertEqual(self.power.read_bytes(), before)

    def test_locked_project_rejected(self):                # Review Focus 1
        (self.power.parent / "~Power.kicad_sch.lck").write_text("x")
        before = self.power.read_bytes()
        with self.assertRaisesRegex(sb.BlockError, "열려"):
            sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        self.assertEqual(self.power.read_bytes(), before)

    @unittest.skipUnless(sb.KICAD_CLI.exists(), "kicad-cli 없음")
    def test_netlist_after_two_stamps(self):
        sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        sb.stamp(BLK, self.power, self.root, (50.8, 127.0), {"NAME": "B"})
        xml = export_netlist(self.root)
        self.assertIn("SIG_A", xml)
        self.assertIn("SIG_B", xml)
        self.assertEqual(xml.count("<comp "), 4)


if __name__ == "__main__":
    unittest.main()
