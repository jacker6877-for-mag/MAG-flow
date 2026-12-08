import copy
import json
import subprocess
import sys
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
            "mounting_holes": [{"x": x, "y": y, "dia": 5.4, "screw": "M2"} for x in (3, 47) for y in (3, 37)],
            "fixed_parts": [{"ref": "J1", "mpn": "A", "type": "USB-C", "x": 24, "y": 3, "side": "top", "rot": 0, "dxf": "j1.dxf"}]}]}

    def feats(self, iface=None):
        return cf.case_features(iface or self.iface, self.root)

    def of(self, kind, f=None):
        return [x for x in (f or self.feats()) if x["kind"] == kind]

    def test_cli_writes_json(self):
        (self.root / "interface.yaml").write_text(yaml.safe_dump(self.iface), encoding="utf-8")
        out = self.root / "f.json"
        r = subprocess.run([sys.executable, str(Path(cf.__file__)), str(self.root / "interface.yaml"), str(out), "--root", str(self.root)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), json.loads(json.dumps(self.feats())))

    def test_boss_per_hole(self):
        b = self.of("boss")
        self.assertEqual(len(b), 4)
        # MECH-S19: 보스 od = PCB 홀 5.4 − 2×0.2, PCB 윗면(z 0)까지, 리브가 PCB 아래면(-1.6)을 홀 밖 1.5mm까지 받침
        self.assertTrue(all(abs(x["od"] - 5.0) < 1e-9 and x["hole"] == 1.8 and x["z_top"] == 0 and abs(x["rest_z"] + 1.6) < 1e-9
                            and abs(x["rest_r"] - 4.2) < 1e-9 for x in b))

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
        for k in ("face", "ref", "at", "depth"):
            self.assertEqual(oa[k], ob[k])
        self.assertEqual([x for x in a if x["kind"] != "opening"], [x for x in b if x["kind"] != "opening"])

    def test_pocket_and_missing_dims(self):
        self.assertEqual(self.of("pocket"), [])
        write_dims(self.root, "j1", 9, 7, 9.0)
        (k,) = self.of("pocket")
        self.assertAlmostEqual(k["box"][1][2], 9.2)
        self.iface["boards"][0]["fixed_parts"][0]["dxf"] = "nope.dxf"
        with self.assertRaisesRegex(Exception, "J1"):
            self.feats()

    def test_pose_rot_z_90(self):
        b = self.iface["boards"][0]
        base = self.of("boss")
        b["pose"]["rot_deg"] = [0, 0, 90]
        for a, r in zip(base, self.of("boss")):
            self.assertAlmostEqual(r["x"], -a["y"])
            self.assertAlmostEqual(r["y"], a["x"])
        (o,) = self.of("opening")
        self.assertEqual(o["face"], "+x")  # -y 가 90° 돌아 +x

    def test_bottom_part_opening_below_pcb(self):
        self.iface["boards"][0]["fixed_parts"][0]["side"] = "bottom"
        (o,) = self.of("opening")
        self.assertEqual(o["face"], "-y")
        self.assertAlmostEqual(o["rect"][1], -1.6 - 3.2 - 0.2)
        self.assertAlmostEqual(o["rect"][3], -1.6 + 0.2)

    def test_order_and_rib_fields(self):
        f = self.feats()
        self.assertEqual([x["kind"] for x in f], ["boss"] * 4 + ["pcb_rib", "opening"])
        (r,) = self.of("pcb_rib", f)
        self.assertEqual((r["width"], r["rule"], r["z"]), (1.0, "MECH-S07/S04", [-1.6, 0]))

    def test_concave_rib_ok_and_tiny_notch_raises(self):
        L = [[0, 0], [40, 0], [40, 20], [20, 20], [20, 40], [0, 40]]
        b = self.iface["boards"][0]
        b["outline"] = [{"line": [L[i], L[(i + 1) % 6]]} for i in range(6)]
        b["mounting_holes"], b["fixed_parts"] = [], []
        (r,) = self.of("pcb_rib")
        self.assertEqual(len(r["outer"]), 6)
        import math
        notch = [(0, 0), (4.5, 0)] + [(5 - 0.5 * math.cos(math.radians(a)), 0.5 * math.sin(math.radians(a))) for a in range(0, 181, 30)] + [(10, 0), (10, 10), (0, 10)]
        with self.assertRaisesRegex(ValueError, "외곽 오프셋 자기교차"):
            cf._offset_poly(notch, 1.0)
