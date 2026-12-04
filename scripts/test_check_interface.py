import copy
import tempfile
import unittest
from pathlib import Path

import ezdxf

from scripts import check_interface as ci


def rect_dxf(path, w, h, layer="BODY", pad=True):
    """원점 중심 w×h 상자 부품 DXF (+ 작은 PADS 상자)."""
    d = ezdxf.new()
    d.layers.add("BODY"), d.layers.add("PADS")
    d.modelspace().add_lwpolyline([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)],
                                  close=True, dxfattribs={"layer": layer})
    if pad:
        d.modelspace().add_lwpolyline([(-1, -1), (1, -1), (1, 1), (-1, 1)], close=True, dxfattribs={"layer": "PADS"})
    d.saveas(path)


def outline():
    L = lambda a, b: {"line": [a, b]}
    A = lambda c, s, e: {"arc": {"center": c, "r": 3, "start_deg": s, "end_deg": e}}
    return [L([3, 0], [47, 0]), A([47, 3], -90, 0), L([50, 3], [50, 37]), A([47, 37], 0, 90),
            L([47, 40], [3, 40]), A([3, 37], 90, 180), L([0, 37], [0, 3]), A([3, 3], 180, 270)]


def write_outline_dxf(path, shift=0.0):
    d = ezdxf.new()
    msp = d.modelspace()
    for s in outline():
        if "line" in s:
            msp.add_line(*s["line"])
        else:
            a = s["arc"]
            msp.add_arc(a["center"], a["r"], a["start_deg"], a["end_deg"])
    if shift:  # 한 꼭짓점(3,0)→ 다른 선의 끝점도 같이 이동되지 않게 첫 선만 이동
        line = next(e for e in msp if e.dxftype() == "LINE")
        line.dxf.start = (3 + shift, 0)
    d.saveas(path)


def write_placement(path, pts):
    d = ezdxf.new()
    d.layers.add("CENTER")
    for p in pts:
        d.modelspace().add_point(p, dxfattribs={"layer": "CENTER"})
    d.saveas(path)


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        rect_dxf(self.root / "j1.dxf", 9, 7)
        rect_dxf(self.root / "sw1.dxf", 6, 4)
        rect_dxf(self.root / "u1.dxf", 8, 8)
        write_outline_dxf(self.root / "outline.dxf")
        write_placement(self.root / "placement.dxf", [(24, 3), (35, 25)])
        self.iface = {"version": 1, "boards": [{
            "id": "main", "pose": {"origin": [0, 0, 0], "rot_deg": [0, 0, 0]}, "thickness_mm": 1.6,
            "outline": outline(), "max_height_top_mm": 8, "max_height_bottom_mm": 2,
            "dxf": "outline.dxf",
            "mounting_holes": [{"x": x, "y": y, "dia": 2.2, "screw": "M2"} for x in (3, 47) for y in (3, 37)],
            "fixed_parts": [
                {"ref": "J1", "mpn": "A", "type": "USB-C", "x": 24, "y": 3, "side": "top", "rot": 0, "dxf": "j1.dxf"},
                {"ref": "SW1", "mpn": "B", "type": "SW", "x": 35, "y": 25, "side": "bottom", "rot": 90, "dxf": "sw1.dxf"}],
            "placement_dxf": "placement.dxf", "keepouts": []}]}

    def run_check(self):
        return ci.check(self.iface, self.root)

    def test_ok(self):
        self.assertEqual(self.run_check(), ([], []))

    def test_open_outline(self):
        self.iface["boards"][0]["outline"][-1]["arc"]["end_deg"] = 270 - 2.0
        self.assertIn("main/outline: 닫히지 않음", self.run_check()[0])

    def test_hole_outside(self):
        self.iface["boards"][0]["mounting_holes"][0]["x"] = -1
        self.assertIn("main/mounting_holes[0]: 외곽 밖", self.run_check()[0])

    def test_s11_center(self):
        self.iface["boards"][0]["mounting_holes"].append({"x": 25, "y": 20, "dia": 2.2, "screw": "M2"})
        e, w = self.run_check()
        self.assertEqual(e, [])
        self.assertTrue(any("MECH-S11" in m for m in w))

    def test_dxf_mismatch(self):
        write_outline_dxf(self.root / "outline.dxf", shift=0.05)
        self.assertIn("main/dxf: 외곽 불일치", self.run_check()[0])

    def test_placement_center(self):
        write_placement(self.root / "placement.dxf", [(24.02, 3), (35, 25)])
        self.assertIn("main/placement: J1 중심 불일치", self.run_check()[0])

    def test_parts_overlap(self):
        self.iface["boards"][0]["fixed_parts"].append(
            {"ref": "U1", "mpn": "C", "type": "IC", "x": 28, "y": 3, "side": "top", "rot": 0, "dxf": "u1.dxf"})
        write_placement(self.root / "placement.dxf", [(24, 3), (35, 25), (28, 3)])
        self.assertIn("main/fixed_parts: J1↔U1 겹침", self.run_check()[0])

    def test_multi_board_mate(self):
        b = self.iface["boards"][0]
        b["fixed_parts"][0]["mate"] = "J5"
        sub = copy.deepcopy(b)
        sub["id"], sub["fixed_parts"] = "sub", []
        sub["placement_dxf"] = "placement.dxf"
        self.iface["boards"].append(sub)
        self.assertIn("main/fixed_parts[J1]: mate J5 없음", self.run_check()[0])
        sub["fixed_parts"] = [{"ref": "J5", "x": 24, "y": 3, "dxf": "j1.dxf"}]
        write_placement(self.root / "placement.dxf", [(24, 3), (35, 25)])
        self.assertEqual(self.run_check()[0], [])


if __name__ == "__main__":
    unittest.main()
