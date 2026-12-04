import copy
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import case_features as cf
from scripts.test_check_interface import outline


def write_dims(root, name, w, h, z1):
    (root / f"{name}.dims.yaml").write_text(yaml.safe_dump(
        {"mpn": name, "body": [{"box": {"x": [-w / 2, w / 2], "y": [-h / 2, h / 2], "z": [0, z1]}}]}), encoding="utf-8")


class T(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        write_dims(self.root, "j1", 9, 7, 3.2)
        write_dims(self.root, "bar", 8, 2, 3.0)
        self.iface = {"version": 1, "boards": [{
            "id": "main", "pose": {"origin": [0, 0, 0], "rot_deg": [0, 0, 0]}, "thickness_mm": 1.6,
            "outline": outline(), "max_height_top_mm": 8, "max_height_bottom_mm": 2,
            "mounting_holes": [{"x": x, "y": y, "dia": 2.2, "screw": "M2"} for x in (3, 47) for y in (3, 37)],
            "fixed_parts": [{"ref": "J1", "mpn": "A", "type": "USB-C", "x": 24, "y": 3, "side": "top", "rot": 0, "dxf": "j1.dxf"}]}]}

    def feats(self, iface=None):
        return cf.case_features(iface or self.iface, self.root)

    def of(self, kind, f=None):
        return [x for x in (f or self.feats()) if x["kind"] == kind]

    def test_boss_per_hole(self):
        b = self.of("boss")
        self.assertEqual(len(b), 4)
        self.assertTrue(all(abs(x["od"] - 3.8) < 1e-9 and x["hole"] == 1.8 and x["rule"] == "MECH-S15" for x in b))

    def test_opening_usb(self):
        (o,) = self.of("opening")
        self.assertEqual(o["face"], "-y")
        for a, e in zip(o["rect"], [19.3, -0.2, 28.7, 3.4]):
            self.assertAlmostEqual(a, e)

    def test_rotated_part_opening(self):
        p = {"ref": "B", "mpn": "B", "type": "SW", "x": 25, "y": 4, "side": "top", "rot": 0, "dxf": "bar.dxf"}
        self.iface["boards"][0]["fixed_parts"] = [p]
        self.assertEqual(self.of("opening"), [])
        p["rot"] = 90
        (o,) = self.of("opening")
        self.assertEqual(o["face"], "-y")

    def test_pose_offset(self):
        f0 = self.of("boss")
        self.iface["boards"][0]["pose"]["origin"] = [10, 0, 5]
        f1 = self.of("boss")
        self.assertTrue(all(abs(b["x"] - a["x"] - 10) < 1e-9 for a, b in zip(f0, f1)))

    def test_pose_xy_rotation_unsupported(self):
        self.iface["boards"][0]["pose"]["rot_deg"] = [90, 0, 0]
        with self.assertRaises(NotImplementedError):
            self.feats()

    def test_recompute_after_move(self):
        a = self.feats()
        i2 = copy.deepcopy(self.iface)
        i2["boards"][0]["fixed_parts"][0]["x"] += 5
        b = self.feats(i2)
        oa, ob = self.of("opening", a)[0], self.of("opening", b)[0]
        self.assertAlmostEqual(ob["rect"][0] - oa["rect"][0], 5)
        self.assertAlmostEqual(ob["rect"][2] - oa["rect"][2], 5)
        self.assertEqual(oa["rect"][1::2], ob["rect"][1::2])
        self.assertEqual([x for x in a if x["kind"] != "opening"], [x for x in b if x["kind"] != "opening"])

    def test_pocket_and_missing_dims(self):
        self.assertEqual(self.of("pocket"), [])
        write_dims(self.root, "j1", 9, 7, 9.0)
        (k,) = self.of("pocket")
        self.assertAlmostEqual(k["box"][1][2], 9.2)
        self.iface["boards"][0]["fixed_parts"][0]["dxf"] = "nope.dxf"
        with self.assertRaisesRegex(Exception, "J1"):
            self.feats()
