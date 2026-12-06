import copy
import subprocess
import sys
import math
import tempfile
import unittest
from pathlib import Path

import ezdxf
import yaml

from scripts import check_pcb_part as cpp
from scripts import mech_dxf

FIX = Path(__file__).parent / "fixtures" / "pcb_part" / "TYPE-C-31-M-12.dims.yaml"
LAYERS = {"BODY", "PADS", "CENTER", "PIN1", "HOLES"}


def dims():
    return yaml.safe_load(FIX.read_text(encoding="utf-8"))


def pad_centers(path):
    """PADS 레이어 LWPOLYLINE 중심(꼭짓점 평균) 목록, 파일 순서."""
    out = []
    for e in ezdxf.readfile(path).modelspace():
        if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "PADS":
            v = [p[:2] for p in e.get_points()]
            out.append((sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v)))
    return out


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def use_lib(self):
        self.addCleanup(setattr, cpp, "LIB", cpp.LIB)
        cpp.LIB = self.t / "lib"

    def test_ok(self):
        mech_dxf.part_dxf(dims(), self.t / "p.dxf")
        self.assertEqual(cpp.check(dims(), self.t / "p.dxf"), [])
        self.assertEqual({e.dxf.layer for e in ezdxf.readfile(self.t / "p.dxf").modelspace()}, LAYERS)

    def test_opening_layer(self):
        d = dims()
        d["openings"] = [{"x": 0, "y": 7.6, "dia": 17.0, "p": 2}]
        mech_dxf.part_dxf(d, self.t / "o.dxf")
        c = [e for e in ezdxf.readfile(self.t / "o.dxf").modelspace() if e.dxf.layer == "OPENING"]
        self.assertEqual([(tuple(e.dxf.center)[:2], e.dxf.radius) for e in c], [((0, 7.6), 8.5)])
        self.assertEqual(cpp.check(d, self.t / "o.dxf"), [])

    def test_missing_page(self):
        d = dims()
        del d["pads"][0]["p"]
        self.assertIn("pads[A1]: 출처 쪽 없음", cpp.check(d, None))

    def test_center_off(self):
        d = dims()
        for p in d["pads"]:
            p["x"] += 0.1
        self.assertIn("패드 패턴 중심이 원점 아님 (0.100, 0.000)", cpp.check(d, None))

    def test_pin1_unknown(self):
        d = dims()
        d["pin1"] = "Z9"
        self.assertIn("pin1 Z9 패드 없음", cpp.check(d, None))

    def test_library_rejects_bad(self):
        self.use_lib()
        good, bad = dims(), dims()
        del bad["pads"][0]["p"]
        for mpn, d in (("GOOD", good), ("BAD", bad)):
            d["mpn"] = mpn
            f = cpp.LIB / mpn
            f.mkdir(parents=True)
            mech_dxf.part_dxf(d, f / f"{mpn}.dxf")
            (f / f"{mpn}.step").write_text("x")
            (f / f"{mpn}.dims.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
        self.assertIsNone(cpp.find_library("BAD"))
        self.assertEqual(cpp.find_library("GOOD"), cpp.LIB / "GOOD")

    def test_missing_field_no_exception(self):
        d = dims()
        del d["pads"][0]["x"]
        self.assertIn("pads[A1]: 필드 없음 x", cpp.check(d, None))
        del d["pads"][1]["name"]
        self.assertIn("pads[1]: 필드 없음 name", cpp.check(d, None))
        self.assertEqual(cpp.check([], None), ["dims 형식 오류 (매핑 아님)"])

    def test_corrupt_yaml_library(self):
        self.use_lib()
        f = cpp.LIB / "X"
        f.mkdir(parents=True)
        mech_dxf.part_dxf(dims(), f / "X.dxf")
        (f / "X.step").write_text("x")
        (f / "X.dims.yaml").write_text("a: [unclosed", encoding="utf-8")
        self.assertIsNone(cpp.find_library("X"))
        (f / "X.dims.yaml").write_text("- 1", encoding="utf-8")
        self.assertIsNone(cpp.find_library("X"))

    def test_hole_mismatch(self):
        d = dims()
        mech_dxf.part_dxf(d, self.t / "p.dxf")
        d["holes"][0]["x"] += 0.1
        self.assertIn("holes[0]: dxf와 좌표 불일치", cpp.check(d, self.t / "p.dxf"))

    def test_register_overwrite_to_trash(self):
        self.use_lib()
        src = self.t / "src"
        src.mkdir()
        d = dims()
        mech_dxf.part_dxf(d, src / f"{d['mpn']}.dxf")
        (src / f"{d['mpn']}.step").write_text("new")
        (src / f"{d['mpn']}.dims.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
        dst = cpp.register(d["mpn"], src)
        (dst / f"{d['mpn']}.step").write_text("old")
        cpp.register(d["mpn"], src)
        self.assertEqual((dst / f"{d['mpn']}.step").read_text(), "new")
        olds = list((cpp.LIB / "_trash").glob(f"{d['mpn']}_*"))
        self.assertEqual(len(olds), 1)
        self.assertEqual((olds[0] / f"{d['mpn']}.step").read_text(), "old")
        self.assertEqual(cpp.register(d["mpn"], dst), dst)  # 자기 자신 -> 복사 없음

    def test_register(self):
        self.use_lib()
        src = self.t / "src"
        src.mkdir()
        d = dims()
        mech_dxf.part_dxf(d, src / f"{d['mpn']}.dxf")
        (src / f"{d['mpn']}.step").write_text("x")
        (src / f"{d['mpn']}.dims.yaml").write_text(yaml.safe_dump(d), encoding="utf-8")
        self.assertEqual(cpp.register(d["mpn"], src), cpp.LIB / d["mpn"])
        self.assertEqual(cpp.find_library(d["mpn"]), cpp.LIB / d["mpn"])

    def test_placement_rot_bottom(self):
        d = dims()
        mech_dxf.part_dxf(d, self.t / "j1.dxf")
        part = {"ref": "J1", "x": 10.0, "y": 5.0, "rot": 90, "side": "bottom", "dxf": "j1.dxf"}
        mech_dxf.placement_dxf({"fixed_parts": [part]}, self.t, self.t / "pl.dxf")
        px, py = -d["pads"][0]["x"], d["pads"][0]["y"]  # bottom: x 반전 후 90° CCW
        want = (10.0 - py, 5.0 + px)
        got = pad_centers(self.t / "pl.dxf")[0]
        self.assertAlmostEqual(got[0], want[0], delta=0.005)
        self.assertAlmostEqual(got[1], want[1], delta=0.005)
        pts = [tuple(e.dxf.location)[:2] for e in ezdxf.readfile(self.t / "pl.dxf").modelspace()
               if e.dxftype() == "POINT" and e.dxf.layer == "CENTER"]
        self.assertEqual(pts, [(10.0, 5.0)])

    def test_outline_dxf_passes_check_interface(self):
        from scripts import check_interface as ci
        from scripts.test_check_interface import outline
        mech_dxf.outline_dxf({"outline": outline()}, self.t / "o.dxf")
        pts = ci._dxf_points(ezdxf.readfile(self.t / "o.dxf"))
        ends = [p for s in outline() for p in ci._ends(s)]
        self.assertLess(max(ci._max_nearest(ends, pts), ci._max_nearest(pts, ends)), 0.001)


if __name__ == "__main__":
    unittest.main()


class CliT(unittest.TestCase):
    def run_cli(self, script, *args):
        return subprocess.run([sys.executable, str(Path(__file__).parent / script), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_cli_dxf_and_check_and_find(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            part = d / "p.dxf"
            self.assertEqual(self.run_cli("mech_dxf.py", "part", FIX, part).returncode, 0)
            self.assertEqual(self.run_cli("check_pcb_part.py", FIX, part).returncode, 0)  # 기존 형식 유지
            self.assertEqual(self.run_cli("check_pcb_part.py", "find", "NO-SUCH-MPN-XYZ").returncode, 1)
            self.assertEqual(self.run_cli("check_pcb_part.py", "register", "NO-SUCH-MPN-XYZ", d).returncode, 1)
            iface = d / "interface.yaml"
            iface.write_text(yaml.safe_dump({"version": 1, "boards": [{
                "id": "main", "outline": [{"line": [[0, 0], [10, 0]]}, {"line": [[10, 0], [10, 10]]},
                                          {"line": [[10, 10], [0, 10]]}, {"line": [[0, 10], [0, 0]]}],
                "fixed_parts": [{"ref": "J1", "x": 5, "y": 5, "side": "top", "rot": 0, "dxf": "p.dxf"}]}]}), encoding="utf-8")
            self.assertEqual(self.run_cli("mech_dxf.py", "outline", iface, "main", d / "o.dxf").returncode, 0)
            r = self.run_cli("mech_dxf.py", "placement", iface, "main", d / "pl.dxf", "--root", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            bad = self.run_cli("mech_dxf.py", "outline", iface, "nope", d / "x.dxf")
            self.assertEqual(bad.returncode, 1)
            self.assertIn("보드 id 없음", bad.stderr)
            self.assertTrue((d / "o.dxf").is_file() and (d / "pl.dxf").is_file())
