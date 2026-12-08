"""footprint.py 시험. 실행: python -m unittest scripts.test_footprint (저장소 루트)"""
import unittest
from pathlib import Path

try:
    from scripts import footprint
except ImportError:
    import footprint

USB = footprint.KICAD_FP / "Connector_USB.pretty" / "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.kicad_mod"
MINI = footprint.KICAD_FP / "RF_Module.pretty" / "ESP32-S2-MINI-1U.kicad_mod"


@unittest.skipUnless(USB.is_file(), "KiCad 10 라이브러리 없음")
class KicadImportTest(unittest.TestCase):
    def test_usb4105(self):
        fp = footprint.from_kicad(USB)
        names = [p["name"] for p in fp["pads"]]
        self.assertEqual(len([n for n in names if n != "SH"]), 16)
        sh = [p for p in fp["pads"] if p["name"] == "SH"]
        self.assertEqual(len(sh), 4)
        self.assertTrue(all(p["type"] == "tht" and p["shape"] == "oval" and "w" in p["drill"] for p in sh))
        self.assertEqual(len(fp["holes"]), 2)
        a1 = next(p for p in fp["pads"] if p["name"] == "A1")
        back = max(p["y"] for p in sh)  # 신호 패드 쪽(뒤) 슬롯
        self.assertAlmostEqual(a1["y"] - back, 0.575, places=4)  # KiCad -3.68 vs -3.105 (Y 뒤집힘)
        self.assertAlmostEqual(a1["x"], -3.2, places=4)
        x0, y0, x1, y1 = footprint.land_extent(fp["pads"], fp["holes"])
        self.assertAlmostEqual(x0 + x1, 0, places=4)
        self.assertAlmostEqual(y0 + y1, 0, places=4)
        self.assertEqual(fp["pin1"], "A1")
        self.assertTrue(fp["silk"])
        self.assertEqual(fp["source"]["kind"], "kicad")
        self.assertTrue(fp["source"]["model"].endswith(".wrl") or fp["source"]["model"].endswith(".step"))

    @unittest.skipUnless(MINI.is_file(), "KiCad 10 라이브러리 없음")
    def test_mini_pad_rows(self):  # 같은 패키지(15.4) 모듈: 패드 열 중심 ±7.0 (2026-12-08 우리 손 판독은 ±6.6로 틀림)
        fp = footprint.from_kicad(MINI)
        p1 = next(p for p in fp["pads"] if p["name"] == "1")
        p31 = next(p for p in fp["pads"] if p["name"] == "31")
        self.assertAlmostEqual(p31["x"] - p1["x"], 14.0, places=3)
        self.assertGreater(p1["y"], 0)  # 1번 핀은 왼쪽 위 (Y 위 기준)

    def test_find(self):
        self.assertIn("Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", footprint.find("gct usb4105"))

    def test_pin1_mark_outside_pad(self):
        fp = footprint.from_kicad(USB)
        m, a1 = fp["pin1_mark"], next(p for p in fp["pads"] if p["name"] == "A1")
        x0, y0, x1, y1 = footprint.pad_extent(a1)
        self.assertFalse(x0 <= m["x"] <= x1 and y0 <= m["y"] <= y1)

    def test_apply_keeps_body(self):
        dims = {"mpn": "X", "datasheet": "d.pdf", "body": [{"box": {"x": [0, 1], "y": [0, 1], "z": [0, 1]}, "p": 1}], "pads": [{"name": "old"}]}
        new = footprint.apply(dims, footprint.from_kicad(USB))
        self.assertEqual(new["body"], dims["body"])
        self.assertNotIn("old", [p["name"] for p in new["pads"]])

    def test_diff_rotation_equivalent(self):  # rot 90 w0.4×h0.8 = rot 0 w0.8×h0.4 (Espressif 원본 대조 2026-12-08)
        a = [{"name": "1", "x": 0, "y": 0, "w": 0.8, "h": 0.4, "rot": 0}]
        b = [{"name": "1", "x": 0, "y": 0, "w": 0.4, "h": 0.8, "rot": 90}]
        self.assertEqual(footprint.diff(a, b)["same"], 1)


if __name__ == "__main__":
    unittest.main()
