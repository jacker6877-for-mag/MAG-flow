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
LAYERS = {"BODY", "PADS", "CENTER", "PIN1", "HOLES", "SILK"}
CLEAN = '{"same": 4, "mismatch": [], "missing": []}'


def put(folder, d, step="x"):
    """라이브러리 폴더 한 벌: dxf·step·dims·Codex 대조 기록."""
    folder.mkdir(parents=True, exist_ok=True)
    mech_dxf.part_dxf(d, folder / f"{d['mpn']}.dxf")
    (folder / f"{d['mpn']}.step").write_text(step)
    (folder / f"{d['mpn']}.dims.yaml").write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    (folder / f"{d['mpn']}.fp_diff.json").write_text(CLEAN, encoding="utf-8")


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
        self.assertIn("원점이 랜드 패턴 바깥 사각형 중심 아님 (0.100, 0.000)", cpp.check(d, None))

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
            put(cpp.LIB / mpn, d)
        self.assertIsNone(cpp.find_library("BAD"))
        (cpp.LIB / "GOOD" / "GOOD.fp_diff.json").unlink()  # 손으로 옮긴 값은 Codex 대조 기록 필수
        self.assertIsNone(cpp.find_library("GOOD"))
        (cpp.LIB / "GOOD" / "GOOD.fp_diff.json").write_text(CLEAN, encoding="utf-8")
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
        put(src, d, "new")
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
        put(src, d)
        self.assertEqual(cpp.register(d["mpn"], src), cpp.LIB / d["mpn"])
        self.assertTrue((cpp.LIB / d["mpn"] / f"{d['mpn']}.fp_diff.json").is_file())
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

    def test_placement_outline_and_center_coords(self):
        d = dims()
        mech_dxf.part_dxf(d, self.t / "j1.dxf")
        board = {"outline": [{"arc": {"center": [32.0, 31.0], "r": 31.0, "start_deg": 0, "end_deg": 360}}],
                 "fixed_parts": [{"ref": "J1", "mpn": "X", "x": 10.0, "y": 5.0, "rot": 90, "dxf": "j1.dxf"}]}
        mech_dxf.placement_dxf(board, self.t, self.t / "pl.dxf")
        arcs = [e for e in ezdxf.readfile(self.t / "pl.dxf").modelspace() if e.dxf.layer == "OUTLINE"]
        self.assertEqual(len(arcs), 1)
        self.assertEqual(mech_dxf.part_coords(board), [("J1", "X", -22.0, -26.0, 90, "top")])
        sq = {"outline": [{"line": [[0, 0], [40, 0]]}, {"line": [[40, 0], [40, 20]]}], "fixed_parts": []}
        self.assertEqual(mech_dxf.board_center(sq), (20.0, 10.0))

    def test_source_required(self):
        d = dims()
        del d["source"]
        self.assertTrue(any(e.startswith("source 없음") for e in cpp.check(d, None)))

    def test_fp_diff_mismatch_rejected(self):
        d = dims()
        (self.t / f"{d['mpn']}.fp_diff.json").write_text('{"mismatch": [{"name": "A1", "key": "y"}], "missing": []}', encoding="utf-8")
        self.assertTrue(any("Codex 대조 미판정 1건: A1.y" in e for e in cpp.check(d, None, base=self.t)))

    def test_fp_diff_resolved_passes(self):  # 2026-12-08 사용자: 불일치는 근거(계산식) 기록 + 승인 카드 확인으로 통과
        d = dims()
        f = self.t / f"{d['mpn']}.fp_diff.json"
        f.write_text('{"mismatch": [{"name": "A1", "key": "y"}], "missing": ["B1"], '
                     '"resolved": [{"name": "A1", "key": "y", "why": "(2.8+1.5)/4 = 1.075, p2"}, {"name": "B1", "why": ""}]}', encoding="utf-8")
        errs = cpp.check(d, None, base=self.t)
        self.assertTrue(any("미판정 1건: B1(미추출)" in e for e in errs), errs)  # 빈 why는 판정 아님
        f.write_text('{"mismatch": [{"name": "A1", "key": "y"}], "missing": ["B1"], '
                     '"resolved": [{"name": "A1", "key": "y", "why": "(2.8+1.5)/4 = 1.075, p2"}, {"name": "B1", "why": "도면 p2 패드 B1 3.0x1.0"}]}', encoding="utf-8")
        self.assertFalse([e for e in cpp.check(d, None, base=self.t) if "Codex" in e])

    def test_openings_validated(self):  # I2: 겹침 예외를 주는 원은 출처·크기·DXF 일치 검사
        d = dims()
        d["openings"] = [{"x": 0, "y": 0, "dia": 0, "p": 2}]
        self.assertIn("openings[0]: dia > 0 이어야 함", cpp.check(d, None))
        d["openings"] = [{"x": 0, "y": 0, "dia": 3}]
        self.assertIn("openings[0]: 출처 쪽 없음", cpp.check(d, None))
        d["openings"] = [{"x": 0, "y": 0, "dia": 3, "p": 2}]
        mech_dxf.part_dxf(d, self.t / "o.dxf")
        d["openings"][0]["dia"] = 9
        self.assertIn("openings[0]: dxf OPENING 원과 불일치", cpp.check(d, self.t / "o.dxf"))

    def test_shapes_drill_silk_in_dxf(self):
        d = dims()
        d["pads"][2].update(shape="oval", type="tht", drill={"w": 0.6, "h": 1.0})
        d["pads"][3].update(shape="circle", w=1.0, h=1.0, type="tht", drill={"dia": 0.6})
        d["pads"][3]["x"] = 4.32
        mech_dxf.part_dxf(d, self.t / "s.dxf")
        self.assertEqual(cpp.check(d, self.t / "s.dxf"), [])
        ents = list(ezdxf.readfile(self.t / "s.dxf").modelspace())
        self.assertEqual({e.dxf.layer for e in ents}, LAYERS | {"DRILL"})
        silk = [e for e in ents if e.dxf.layer in ("SILK", "PIN1")]
        self.assertTrue(silk and all(e.dxf.lineweight == 20 for e in silk))  # 선폭 0.2mm
        oval = [e for e in ents if e.dxf.layer == "PADS" and e.dxftype() == "LWPOLYLINE" and any(b for *_, b in e.get_points("xyb"))]
        self.assertEqual(len(oval), 1)
        d["pads"][2]["drill"] = None
        self.assertIn("pads[S1]: 관통 패드인데 drill 없음", cpp.check(d, None))

    def test_kicad_source_compared(self):
        from scripts import footprint
        usb = footprint.KICAD_FP / "Connector_USB.pretty" / "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.kicad_mod"
        if not usb.is_file():
            self.skipTest("KiCad 10 라이브러리 없음")
        d = footprint.apply(dims(), footprint.from_kicad(usb))
        mech_dxf.part_dxf(d, self.t / "k.dxf")
        self.assertEqual(cpp.check(d, self.t / "k.dxf", base=self.t), [])  # 원본 대조: Codex 기록 필요 없음
        d["pads"][0]["y"] += 0.045  # 2026-12-08 실측 오류 크기
        self.assertTrue(any("원본과 다름 y" in e for e in cpp.check(d, None)))

    def test_svg_view(self):
        d = dims()
        d["pads"][2].update(shape="oval", type="tht", drill={"w": 0.6, "h": 1.0})
        mech_dxf.part_dxf(d, self.t / "p.dxf")
        mech_dxf.svg([self.t / "p.dxf"], self.t / "p.svg")
        s = (self.t / "p.svg").read_text(encoding="utf-8")
        self.assertTrue(s.startswith("<svg") and " A" in s and 'stroke-width="0.2"' in s)  # 호(oval)·실크 선폭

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


class SilkAreaTest(unittest.TestCase):
    def test_line_to_strip(self):  # STEP 두께 0 면용: 실크 선 → 폭 0.2 띠 (끝도 0.1씩)
        from scripts import mech_dxf
        q = mech_dxf._silk_area({"lines": [[0, 0, 1, 0]], "arcs": [], "circles": []})
        self.assertEqual(len(q), 1)
        xs, ys = [p[0] for p in q[0]], [p[1] for p in q[0]]
        self.assertAlmostEqual(min(xs), -0.1); self.assertAlmostEqual(max(xs), 1.1)
        self.assertAlmostEqual(min(ys), -0.1); self.assertAlmostEqual(max(ys), 0.1)
        self.assertEqual(len(mech_dxf._silk_area({"lines": [], "arcs": [], "circles": [[0, 0, 0.3]]})), 24)
