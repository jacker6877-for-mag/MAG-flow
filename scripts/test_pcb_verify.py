"""pcb_verify.py rules·drc 시험. KiCad 10이 없으면 건너뛴다.
    python -m unittest scripts.test_pcb_verify
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("pcb_verify.py")
KICAD_PY = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")

# 20 x 20 보드에 선 두 개: 폭 0.05(최소 0.09보다 좁다), 폭 0.2인데 외곽에서 0.1(최소 0.2보다 가깝다)
MAKE = """import sys, pcbnew
b = pcbnew.BOARD(); mm = pcbnew.FromMM
for (x0, y0), (x1, y1) in (((0, 0), (20, 0)), ((20, 0), (20, 20)), ((20, 20), (0, 20)), ((0, 20), (0, 0))):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0))); s.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1))); b.Add(s)
for w, y in ((0.05, 10), (0.2, 0.25)):
    t = pcbnew.PCB_TRACK(b); t.SetLayer(pcbnew.F_Cu); t.SetWidth(mm(w))
    t.SetStart(pcbnew.VECTOR2I(mm(5), mm(y))); t.SetEnd(pcbnew.VECTOR2I(mm(15), mm(y))); b.Add(t)
f = pcbnew.FOOTPRINT(b); f.SetReference("U1"); f.SetValue("PARTX"); f.SetPosition(pcbnew.VECTOR2I(mm(10), mm(15)))
for name, x in (("1", -1.0), ("2", 1.0)):
    p = pcbnew.PAD(f); p.SetNumber(name); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
    p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(0.6), mm(1.0))); p.SetLayerSet(pcbnew.PAD.SMDMask()); f.Add(p)
    p.SetFPRelativePosition(pcbnew.VECTOR2I(mm(x), 0))
f.SetOrientationDegrees(90)   # 패드를 단 뒤에 돌려야 패드도 같이 돈다
b.Add(f)
pcbnew.SaveBoard(sys.argv[1], b)"""


@unittest.skipUnless(KICAD_PY.exists(), "KiCad 10 없음")
class PcbVerifyTest(unittest.TestCase):
    def run_tool(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=180)
        return r.returncode, json.loads(r.stdout) if r.stdout.strip().startswith("{") else r.stdout + r.stderr

    def test_rules_drc(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "p").mkdir()
            fab = d / "fab.yaml"
            fab.write_text("layers: 2\nouter_copper_oz: 1", encoding="utf-8")
            code, out = self.run_tool("rules", fab, "-o", d / "t.kicad_dru")
            self.assertEqual((code, out["profile"]), (0, "2layer_1oz"), out)
            self.assertIn("(constraint track_width (min 0.1mm))", (d / "t.kicad_dru").read_text(encoding="utf-8"))

            pcb = d / "p" / "t.kicad_pcb"
            subprocess.run([str(KICAD_PY), "-c", MAKE, str(pcb)], check=True, capture_output=True)
            before = pcb.read_bytes()
            code, out = self.run_tool("drc", pcb, "--work", d / "w")
            types = {b["type"]: b["level"] for b in out["by_type"]}
            self.assertEqual(code, 1, out)
            self.assertEqual((types.get("track_width"), types.get("copper_edge_clearance")), ("L1", "L1"), out)
            self.assertEqual(pcb.read_bytes(), before)                     # 원본은 그대로
            self.assertFalse((d / "p" / "t.kicad_dru").exists())           # 규칙 파일은 복사본에만

            # 풋프린트 대조: 90도 돌려 놓은 부품도 풋프린트 좌표로 비교한다. 패드 폭이 다르면 실패
            dims = d / "PARTX.dims.yaml"
            pads = "pads: [{name: '1', x: -1.0, y: 0, w: %s, h: 1.0}, {name: '2', x: 1.0, y: 0, w: 0.6, h: 1.0}]"
            dims.write_text(pads % 0.6, encoding="utf-8")
            code, out = self.run_tool("footprint", pcb, "--parts", d)
            self.assertEqual((code, out["items"][0]["same"]), (0, 2), out)
            dims.write_text(pads % 0.4, encoding="utf-8")
            code, out = self.run_tool("footprint", pcb, "--parts", d)
            self.assertEqual(code, 1)   # 랜드 패턴 중심으로 맞춰 비교하므로 x도 같이 어긋난다
            self.assertIn({"pad": "1", "key": "w", "board": 0.6, "dims": 0.4}, out["items"][0]["mismatch"], out)

            # Codex 대조 입력: 보드 패드(풋프린트 좌표)와 랜드 패턴 쪽이 dims 형식으로 나온다. 데이터시트가 없으면 쓰지 않는다
            (d / "ds.pdf").write_bytes(b"%PDF")
            code, out = self.run_tool("fpreq", pcb, "U1", "--base", d, "--datasheet", "ds.pdf", "--pages", "7", "-o", d / "fp")
            import yaml
            got = yaml.safe_load((d / "fp" / "PARTX.dims.yaml").read_text(encoding="utf-8"))
            self.assertEqual((code, got["datasheet"], [(q["name"], q["x"], q["w"], q["p"]) for q in got["pads"]]),
                             (0, "ds.pdf", [("1", -1.0, 0.6, 7), ("2", 1.0, 0.6, 7)]), out)
            self.assertNotEqual(self.run_tool("fpreq", pcb, "U1", "--base", d, "--datasheet", "no.pdf", "--pages", "7", "-o", d / "fp2")[0], 0)
            self.assertFalse((d / "fp2").exists())

            # 전원 선폭: 1A는 외층 1oz·10도에서 약 0.3mm가 필요하다. 0.2mm 선은 실패, 0.1A면 통과
            code, out = self.run_tool("measure", pcb, "--current", "=1")
            self.assertEqual((code, out["nets"][0]["min_width"], out["nets"][0]["pass"]), (1, 0.05, False), out)
            self.assertAlmostEqual(out["nets"][0]["need_width"], 0.3, delta=0.02)

    def test_verdict_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "k").mkdir()
            (d / "k" / "t.kicad_pcb").write_text("x", encoding="utf-8")
            (d / "drc.json").write_text("{}", encoding="utf-8")
            h = self.run_tool("hash", d / "k")[1]
            item = lambda kind, **kw: {"id": kind, "kind": kind, "level": "L1", "target": "t", "expected": "e", "actual": "a",
                                       "result": "pass", "files": ["drc.json"], **kw}
            kinds = ("drc", "parity", "place", "footprint", "power", "assembly", "silk")
            v = {"req_id": "R", "board": "k/t.kicad_pcb", "fab": {}, "hashes": {"before": h, "after": h},
                 "items": [item(k) for k in kinds] + [item("critical", result="unknown", need="USB 설계 지침", files=[])],
                 "summary": {"pass": 7, "fail": 0, "unknown": 1}, "verdict": "fail"}
            f = d / "v.yaml"
            f.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")   # JSON은 YAML이기도 하다
            code, out = self.run_tool("check", f, "--base", d, "--project-dir", d / "k")
            self.assertEqual((code, out["problems"]), (0, []), out)

            v["items"][0]["files"] = []                       # 도구 항목인데 근거 파일 없음
            v["items"][7] = item("critical", files=[])        # 데이터시트 항목인데 쪽 없음
            v["summary"], v["verdict"] = {"pass": 8, "fail": 0, "unknown": 0}, "pass"
            (d / "k" / "t.kicad_pcb").write_text("y", encoding="utf-8")   # 검증 뒤 파일이 바뀜
            f.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
            code, out = self.run_tool("check", f, "--base", d, "--project-dir", d / "k")
            self.assertEqual((code, len(out["problems"])), (1, 3), out)

    def test_pair_paths(self):
        """경로 길이는 패드→패드 최단: 반대쪽 열로 가는 가지(T 접합)는 더하지 않는다. 끊기면 None"""
        sys.path.insert(0, str(SCRIPT.parent))
        import pcb_verify
        box = lambda cx, cy: (cx, cy, lambda x, y: abs(x - cx) <= 0.3 and abs(y - cy) <= 0.3)
        segs = {"DP": [(0, 0, 10, 0), (5, 0, 5, 3)], "DN": [(0, 1, 9, 1)]}          # DP에 3mm 가지
        pads = {"DP": {"J.A": box(0, 0), "J.B": box(5, 3), "U.1": box(10, 0)}, "DN": {"J.A": box(0, 1), "U.2": box(9, 1), "U.9": box(20, 20)}}
        r = pcb_verify.pair_rows([{"name": "A", "max_skew": 0.5, "p": [["DP", "J.A", "U.1"]], "n": [["DN", "J.A", "U.2"]]},
                                  {"name": "B", "max_skew": 1.0, "p": [["DP", "J.B", "U.1"]], "n": [["DN", "J.A", "U.9"]]}], segs, pads)
        self.assertEqual((r[0]["p_mm"], r[0]["n_mm"], r[0]["skew_mm"], r[0]["pass"]), (10, 9, 1, False))
        self.assertEqual(pcb_verify.path_len(segs["DP"], pads["DP"], "J.B", "U.1"), 8)
        self.assertEqual((r[1]["n_mm"], r[1]["pass"]), (None, None))

    def test_spacing(self):
        """종류는 풋프린트 이름에서, 간격은 외접 사각형 사이. 다른 면·표에 없는 종류는 판정하지 않는다"""
        sys.path.insert(0, str(SCRIPT.parent))
        import pcb_verify
        self.assertEqual([pcb_verify.pkg_kind(n) for n in ("C_0603_1608Metric", "Texas_DRV0006A_WSON-6-1EP_2x2mm", "VSSOP-8_3x3mm", "AOS_SOT23_PO-00001", "JST_GH_BM02B")],
                         ["chip_0603", "QFN", "SOP", "SOT", None])
        table = {"chip_0603": {"chip_0603": 0.18, "QFN": 1.0}, "QFN": {"QFN": 1.0}}
        parts = [{"ref": "C1", "fp": "C_0603_1608Metric", "side": "F.Cu", "rects": [(0, 0, 1, 1)]},
                 {"ref": "C2", "fp": "C_0603_1608Metric", "side": "F.Cu", "rects": [(1.1, 0, 2, 1)]},            # 0.1 < 0.18
                 {"ref": "U1", "fp": "VQFN-20-1EP_3x3mm", "side": "F.Cu", "rects": [(0, 2.2, 3, 5)]},            # C1과 1.2 ≥ 1.0
                 {"ref": "C3", "fp": "C_0603_1608Metric", "side": "B.Cu", "rects": [(0, 0, 1, 1)]},              # 다른 면
                 {"ref": "J1", "fp": "JST_GH_BM02B", "side": "F.Cu", "rects": [(0, 1.01, 1, 2)]}]
        r = pcb_verify.spacing_rows(parts, table)
        self.assertEqual([(f["a"], f["b"], f["gap"], f["need"]) for f in r["fail"]], [("C1", "C2", 0.1, 0.18)])
        self.assertEqual(r["closest"]["QFN–chip_0603"]["gap"], 1.2)
        self.assertEqual(r["unclassified"], ["J1 (JST_GH_BM02B)"])

    def test_emc_rows(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import pcb_verify
        rt = {"classes": [{"name": "PowerHi", "width": 0.5, "nets": ["VIN", "GND"]}, {"name": "Clock", "width": 0.15, "nets": ["CLK"]},
                          {"name": "USB", "width": 0.29, "dp_width": 0.29, "dp_gap": 0.2, "nets": ["USB_DP", "USB_DN"]}]}
        segs = {"F.Cu": [("CLK", 0, 0, 10, 0, 0.15), ("VIN", 0, 1, 10, 1, 0.5), ("VIN", 10, 1, 12, 1, 0.2),   # 클록 옆 전원(간격 0.675), 전원 2 mm가 좁다
                         ("USB_DP", 0, 5, 10, 5, 0.29), ("USB_DN", 0, 5.49, 10, 5.49, 0.29), ("SIG", 0, 4.4, 10, 4.4, 0.15)],   # 쌍끼리는 빼고, 옆 신호는 3W 안
                "B.Cu": [("CLK", 0, 0, 10, 0, 0.15), ("GND", 0, 0.5, 10, 0.5, 0.5), ("VIN", 0, 1.2, 10, 1.2, 0.5)]}             # 사이에 GND 배선이 있으면 E11 아님
        r = pcb_verify.emc_rows(segs, [("CLK", 0, 0), ("GND", 3, 4), ("SIG", 9, 9)], rt)
        self.assertEqual(r["E13"], [{"net": "VIN", "narrow_mm": 2.0, "class_width": 0.5}])
        self.assertEqual([(x["net"], x["other"], x["layer"], x["parallel_mm"], x["min_gap"], x["pour_fits"]) for x in r["E11"]],
                         [("CLK", "VIN", "F.Cu", 10.0, 0.68, False)])
        self.assertEqual([(x["net"], x["other"], x["min_gap"]) for x in r["E24"]], [("USB_DP", "SIG", 0.38)])
        self.assertEqual(r["E07"], [{"net": "CLK", "at": [0, 0], "gnd_via": 5.0}])


if __name__ == "__main__":
    unittest.main()
