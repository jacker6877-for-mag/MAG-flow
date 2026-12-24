import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import ezdxf
import yaml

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
        write_placement(self.root / "placement.dxf", [(24, 2.5), (35, 25)])
        self.iface = {"version": 1, "boards": [{
            "id": "main", "pose": {"origin": [0, 0, 0], "rot_deg": [0, 0, 0]}, "thickness_mm": 1.6,
            "outline": outline(), "max_height_top_mm": 8, "max_height_bottom_mm": 2,
            "dxf": "outline.dxf",
            "mounting_holes": [{"x": x, "y": y, "dia": 5.4, "screw": "M2"} for x in (3, 47) for y in (3, 37)],
            "fixed_parts": [
                {"ref": "J1", "mpn": "A", "type": "USB-C", "x": 24, "y": 2.5, "side": "top", "rot": 0, "dxf": "j1.dxf"},
                {"ref": "SW1", "mpn": "B", "type": "SW", "x": 35, "y": 25, "side": "bottom", "rot": 90, "dxf": "sw1.dxf"}],
            "placement_dxf": "placement.dxf", "keepouts": []}],
            # J1 앞면 y=-1.0 = PCB 외곽(y=0)에서 1mm 밖 (MECH-S18). 케이스 외곽 y=-2.2 = 벽 2 + PCB 간극 0.2 → 앞면에서 1.2 (MECH-S44)
            "case": {"outer": [{"line": [[-2, -2.2], [52, -2.2]]}, {"line": [[52, -2.2], [52, 42]]},
                               {"line": [[52, 42], [-2, 42]]}, {"line": [[-2, 42], [-2, -2.2]]}]}}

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
        self.iface["boards"][0]["mounting_holes"].append({"x": 25, "y": 20, "dia": 5.4, "screw": "M2"})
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
        b["fixed_parts"][0]["ref"] = "J2"
        b["fixed_parts"][0]["mate"] = "J5"
        sub = copy.deepcopy(b)
        sub["id"], sub["fixed_parts"] = "sub", []
        sub["placement_dxf"] = "placement.dxf"
        self.iface["boards"].append(sub)
        self.assertIn("main/fixed_parts[J2]: mate J5 없음", self.run_check()[0])
        sub["fixed_parts"] = [{"ref": "J5", "x": 24, "y": 2.5, "dxf": "j1.dxf"}]
        write_placement(self.root / "placement.dxf", [(24, 2.5), (35, 25)])
        self.assertEqual(self.run_check()[0], [])

    def test_placed_box(self):
        box = (1, 0, 11, 2)  # 비대칭: 거울·회전 순서가 결과를 바꾼다
        for side, rot, want in [("top", 0, (21, 5, 31, 7)), ("top", 90, (18, 6, 20, 16)),
                                ("bottom", 0, (9, 5, 19, 7)), ("bottom", 90, (18, -6, 20, 4))]:
            got = ci._placed_box(box, {"x": 20, "y": 5, "side": side, "rot": rot})
            self.assertEqual([round(v, 6) for v in got], list(want), (side, rot))

    def test_bottom_rot90_overlap(self):
        d = ezdxf.new()
        d.modelspace().add_lwpolyline([(1, 0), (11, 0), (11, 2), (1, 2)], close=True, dxfattribs={"layer": "BODY"})
        d.saveas(self.root / "bar.dxf")
        rect_dxf(self.root / "sq.dxf", 2, 2)
        mk = lambda ref, f, x, y, **k: {"ref": ref, "x": x, "y": y, "side": "bottom", "dxf": f, "rot": 0, **k}
        # 올바른 변환: A = (18,-6,20,4). B(19,-4)는 겹침, C(21,11)는 (반대 순서 변환이면 겹칠 위치) 안 겹침
        self.iface["boards"][0]["fixed_parts"] = [mk("A", "bar.dxf", 20, 5, rot=90), mk("B", "sq.dxf", 19, -4),
                                                  mk("C", "sq.dxf", 21, 11)]
        e = self.run_check()[0]
        self.assertIn("main/fixed_parts: A↔B 겹침", e)
        self.assertNotIn("main/fixed_parts: A↔C 겹침", e)

    def test_part_inside_ring_opening(self):
        # 링 부품(바깥 r14, OPENING r8.5, 원점에서 (0,7.6) 떨어진 중심, rot 270): 구멍 안 스위치는 통과, 링에 걸친 스위치는 겹침
        d = ezdxf.new()
        msp = d.modelspace()
        msp.add_circle((0, 7.6), 14, dxfattribs={"layer": "BODY"})
        msp.add_circle((0, 7.6), 8.5, dxfattribs={"layer": "OPENING"})
        d.saveas(self.root / "ring.dxf")
        rect_dxf(self.root / "sw.dxf", 4.2, 3.2, pad=False)
        mk = lambda ref, f, x, y, rot=0: {"ref": ref, "x": x, "y": y, "side": "top", "dxf": f, "rot": rot}
        # rot 270: (0,7.6) -> (7.6, 0) 이동 → 구멍 중심 (31, 31)
        self.iface["boards"][0]["fixed_parts"] = [mk("ENC1", "ring.dxf", 23.4, 31, 270), mk("SW1", "sw.dxf", 31, 31),
                                                  mk("SW2", "sw.dxf", 38, 31)]
        e = self.run_check()[0]
        self.assertNotIn("main/fixed_parts: ENC1↔SW1 겹침", e)
        self.assertIn("main/fixed_parts: ENC1↔SW2 겹침", e)

    def test_circle_corner_not_overlap(self):  # 2026-12-08: 원 몸체의 외접 사각형 모서리에 든 부품은 겹침 아님 (링 엔코더 ↔ LED)
        d = ezdxf.new()
        d.modelspace().add_circle((0, 0), 14, dxfattribs={"layer": "BODY"})
        d.saveas(self.root / "disk.dxf")
        rect_dxf(self.root / "led.dxf", 2, 2, pad=False)
        mk = lambda ref, f, x, y: {"ref": ref, "x": x, "y": y, "side": "top", "dxf": f, "rot": 0}
        self.iface["boards"][0]["fixed_parts"] = [mk("ENC1", "disk.dxf", 30, 30), mk("LED1", "led.dxf", 41.5, 41.5),
                                                  mk("LED2", "led.dxf", 40, 30)]
        e = self.run_check()[0]
        self.assertNotIn("main/fixed_parts: ENC1↔LED1 겹침", e)  # 중심 거리 16.3 > 14+1.4
        self.assertIn("main/fixed_parts: ENC1↔LED2 겹침", e)

    def test_pcb_thickness_fixed(self):  # MECH-S20
        self.iface["boards"][0]["thickness_mm"] = 1.0
        self.assertIn("main/thickness_mm: MECH-S20 PCB 두께는 1.6 고정 (지금 1.0)", self.run_check()[0])

    def test_hole_dia_rule(self):  # MECH-S19: M2 → 5.4, M3 → 6.4
        h = self.iface["boards"][0]["mounting_holes"]
        h[0]["dia"] = 2.3
        h[1].update(screw="M3", dia=6.4)
        e = self.run_check()[0]
        self.assertTrue(any(m.startswith("main/mounting_holes[0]: MECH-S19") for m in e))
        self.assertFalse(any(m.startswith("main/mounting_holes[1]") for m in e))

    def test_usb_recess(self):  # MECH-S18 돌출 1.0 / MECH-S44 외벽에서 1.2 이상 안쪽
        self.assertEqual(self.run_check()[0], [])
        self.iface["case"]["outer"][0]["line"] = [[-2, -1.5], [52, -1.5]]
        self.iface["case"]["outer"][1]["line"][0] = [52, -1.5]
        self.iface["case"]["outer"][3]["line"][1] = [-2, -1.5]
        self.assertIn("main/fixed_parts[J1]: MECH-S44 USB 앞면은 케이스 외벽에서 1.2mm 이상 안쪽 (바깥 막 1.0 + 간극 0.2, 지금 0.50mm)", self.run_check()[0])
        del self.iface["case"]
        self.assertIn("main/fixed_parts[J1]: MECH-S18 USB 위치 검사에 케이스 외곽(case.outer) 필요", self.run_check()[0])

    def test_usb_protrude(self):  # MECH-S18: USB 앞면 = PCB 외곽에서 1mm 밖
        self.iface["boards"][0]["fixed_parts"][0]["y"] = 3
        write_placement(self.root / "placement.dxf", [(24, 3), (35, 25)])
        self.assertIn("main/fixed_parts[J1]: MECH-S18 USB 앞면은 PCB 외곽에서 1.0mm 밖 (지금 0.50mm)", self.run_check()[0])

    def test_functions_coverage(self):  # 기능마다 배치된 부품
        (self.root / "00-Spec").mkdir()
        (self.root / "00-Spec" / "spec.yaml").write_text(yaml.safe_dump({"functions": [{"function": "충전"}, {"function": "입력"}, {"function": "OTA", "needs": ["fw"]}]},
                                                                      allow_unicode=True), encoding="utf-8")
        self.iface["functions"] = [{"function": "충전", "refs": ["J1"]}, {"function": "입력", "refs": ["SW9"]}]
        e = self.run_check()[0]
        self.assertIn("functions/입력: fixed_parts에 없는 ref SW9", e)
        self.assertFalse(any(m.startswith(("functions/충전", "functions/OTA")) for m in e))  # needs에 hw가 없으면 검사 안 함
        del self.iface["functions"]
        self.assertIn("functions/충전: 배치된 부품 없음 (interface.yaml functions[{function, refs}])", self.run_check()[0])

    def test_side_default_top(self):
        self.iface["boards"][0]["fixed_parts"] = [
            {"ref": "A", "x": 24, "y": 3, "dxf": "j1.dxf"}, {"ref": "B", "x": 28, "y": 3, "dxf": "u1.dxf", "side": "top"}]
        self.assertIn("main/fixed_parts: A↔B 겹침", self.run_check()[0])

    def test_cli(self):
        (self.root / "00-Spec").mkdir()
        (self.root / "01-Case").mkdir()
        f = self.root / "01-Case" / "interface.yaml"
        run = lambda: subprocess.run([sys.executable, "scripts/check_interface.py", str(f)],
                                     capture_output=True, text=True, encoding="utf-8").returncode
        f.write_text(yaml.safe_dump(self.iface), encoding="utf-8")
        self.assertEqual(run(), 0)
        self.iface["boards"][0]["mounting_holes"][0]["x"] = -1
        f.write_text(yaml.safe_dump(self.iface), encoding="utf-8")
        self.assertEqual(run(), 1)


if __name__ == "__main__":
    unittest.main()
