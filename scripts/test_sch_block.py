import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import yaml

from scripts import sch_block as sb

FIX = Path(__file__).parent / "fixtures" / "sch"
BLK = FIX / "blk_rc.kicad_sch"


def export_netlist(root: Path) -> str:
    out = root.parent / "net.xml"
    subprocess.run([str(sb.KICAD_CLI), "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", str(out), str(root)], check=True, capture_output=True)
    return out.read_text(encoding="utf-8")


def netlist_nets(root: Path) -> dict[str, set[tuple[str, str]]]:
    return {n.get("name"): {(d.get("ref"), d.get("pin")) for d in n.iter("node")}
            for n in ET.fromstring(export_netlist(root)).iter("net")}


class SchBlock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.dir = Path(self.tmp.name)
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

    def test_kicad_text_braces_are_not_vars(self):         # I3
        (self.dir / "b").mkdir()
        blk = self.dir / "b" / "blk_txt.kicad_sch"
        blk.write_text(BLK.read_text(encoding="utf-8").replace('"SIG_{NAME}"', '"SIG_{NAME}~{RESET}A{slash}B"'),
                       encoding="utf-8")
        sb.stamp(blk, self.power, self.root, (50.8, 76.2), {"NAME": "X"})
        self.assertIn('(label "SIG_X~{RESET}A{slash}B"', self.power.read_text(encoding="utf-8"))
        with mock.patch.object(sb, "BLOCKS", self.dir / "blocks"):
            sb.register(blk, "t_txt", "시험", {"NAME": "부하"})  # RESET·slash를 변수로 요구하지 않음

    def test_block_dir_without_size_uses_coords(self):     # t3
        d = self.dir / "b" / "blk_rc"
        d.mkdir(parents=True)
        shutil.copy(BLK, d / "blk_rc.kicad_sch")
        (d / "block.yaml").write_text("name: blk_rc\n", encoding="utf-8")
        r = sb.stamp(d, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        c = self.dir / "c"                                 # 같은 블록 파일을 직접 찍은 bbox(좌표 최소·최대)와 같아야 함
        c.mkdir()
        r2 = sb.stamp(BLK, Path(shutil.copy(FIX / "Power.kicad_sch", c)), Path(shutil.copy(FIX / "root.kicad_sch", c)),
                      (50.8, 76.2), {"NAME": "A"})
        self.assertEqual(r["bbox"], r2["bbox"])

    def test_sheet_path_of_root_itself(self):              # m6
        uid = re.search(r'\(uuid "?([0-9a-fA-F-]{36})', self.root.read_text(encoding="utf-8"))[1]
        self.assertEqual(sb.sheet_path(self.root, self.root.name), f"/{uid}")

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

    def test_multi_unit_symbols_share_new_ref(self):     # 판정 2(a)
        (self.dir / "b").mkdir()                            # 대상 폴더 밖 (같은 폴더면 블록 번호도 사용 중으로 셈)
        blk = self.dir / "b" / "blk_mu.kicad_sch"
        blk.write_text(BLK.read_text(encoding="utf-8").replace('"C1"', '"R1"'), encoding="utf-8")
        sb.stamp(blk, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        r = sb.stamp(blk, self.power, self.root, (50.8, 127.0), {"NAME": "B"})
        self.assertEqual(r["refs"], {"R1": "R2"})
        t = self.power.read_text(encoding="utf-8")
        self.assertEqual(t.count('(property "Reference" "R2"'), 2)
        self.assertEqual(t.count('(property "Reference" "R1"'), 2)

    def test_quote_or_backslash_in_subs_rejected(self):  # 판정 2(b)
        before = self.power.read_bytes()
        for bad in ('A"B', "A\\B"):
            with self.assertRaisesRegex(sb.BlockError, "NAME"):
                sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": bad})
        self.assertEqual(self.power.read_bytes(), before)

    def test_power_symbol_added_once(self):
        lib = self.dir / "hw_power.kicad_sym"
        lib.write_text('(kicad_symbol_lib (version 20251024) (generator "hw"))\n')
        self.assertEqual(sb.power_symbol("VDD_ESP32", lib), "hw_power:VDD_ESP32")
        sb.power_symbol("VDD_ESP32", lib)
        t = lib.read_text(encoding="utf-8")
        self.assertEqual(t.count('(symbol "VDD_ESP32"'), 1)
        self.assertIn('(property "Value" "VDD_ESP32"', t)
        self.assertIn('(symbol "VDD_ESP32_1_1"', t)
        self.assertEqual([x for x, _, _ in sb.items(t)].count("symbol"), 1)

    def test_register_normalizes_origin(self):
        sb.stamp(BLK, self.power, self.root, (50.8, 76.2), {"NAME": "A"})
        with mock.patch.object(sb, "BLOCKS", self.dir / "blocks"):
            p = sb.register(self.power, "t_blk", "시험", {"NAME": "부하"})
        y = yaml.safe_load((p / "block.yaml").read_text(encoding="utf-8"))
        self.assertEqual(y["status"], "신규")
        self.assertEqual(y["vars"], {"NAME": "부하"})
        for v in y["size"]:
            self.assertTrue(v > 0 and abs(v / 1.27 - round(v / 1.27)) < 1e-6, v)
        t = (p / "t_blk.kicad_sch").read_text(encoding="utf-8")
        pts = [c for k, s, e in sb.items(t) if k in sb.KINDS for c in sb._coords(t[s:e])]
        self.assertTrue(0 <= min(x for x, _ in pts) < 1.27 and 0 <= min(y for _, y in pts) < 1.27)
        self.assertTrue("(at 2.54 3.81 0)" in t)             # R1 (50.8, 80.01), 숨은 Footprint 글자(49.02)가 최소 → 48.26만큼 이동
        self.assertGreaterEqual(y["size"][0], 7.62 + 2.54 + len("SIG_A") * 1.27)  # 라벨 글자까지 크기에 포함

    def test_register_rejects_existing_block(self):
        with mock.patch.object(sb, "BLOCKS", self.dir / "blocks"):
            sb.register(BLK, "t_blk", "시험", {"NAME": "부하"})
            with self.assertRaisesRegex(sb.BlockError, "이미"):
                sb.register(BLK, "t_blk", "시험", {"NAME": "부하"})

    @unittest.skipUnless(sb.KICAD_CLI.exists(), "kicad-cli 없음")
    def test_pin_name_subscript_is_not_var(self):
        self.assertEqual(sb.var_names('(name "V_{DD}" (label "VDD_{NAME}"'), {"NAME"})

    def test_ldo_rail_block_netlist(self):
        r = sb.stamp(sb.BLOCKS / "ldo_rail", self.power, self.root, (50.8, 76.2), {"NAME": "ESP32", "IN": "VDD"})
        w, h = yaml.safe_load((sb.BLOCKS / "ldo_rail" / "block.yaml").read_text(encoding="utf-8"))["size"]
        self.assertEqual(r["bbox"], [50.8, 76.2, 50.8 + w, 76.2 + h])  # 겹침 영역 = block.yaml size
        nets = netlist_nets(self.root)                       # {넷 이름: {(ref, pin)}}
        self.assertTrue(nets["VDD_ESP32"] >= {("U1", "1"), ("C2", "1"), ("C3", "1"), ("C4", "1"), ("C5", "1")})
        self.assertIn(("U1", "3"), nets["/Power/PWR_CTRL_ESP32"])
        self.assertIn(("U1", "4"), nets[next(n for n in nets if ("C1", "1") in nets[n])])  # IN = 입력 캡
        self.assertTrue({("U1", "2"), ("U1", "5")} <= nets["GND"])
        self.assertIn(("B1", "1"), nets["VDD"])


if __name__ == "__main__":
    unittest.main()
