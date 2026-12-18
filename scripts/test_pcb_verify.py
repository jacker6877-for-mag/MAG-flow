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


if __name__ == "__main__":
    unittest.main()
