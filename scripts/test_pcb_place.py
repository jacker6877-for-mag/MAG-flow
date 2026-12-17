"""pcb_place.py load·fixed 시험. KiCad 10 파이썬(pcbnew)이 없으면 건너뛴다.
    python -m unittest scripts.test_pcb_place
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("pcb_place.py")
KICAD_PY = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")

NETLIST = """<export><components>
<comp ref="R1"><value>10k</value><footprint>Resistor_SMD:R_0603_1608Metric</footprint>
 <sheetpath names="/" tstamps="/"/><tstamps>11111111-1111-1111-1111-111111111111</tstamps></comp>
<comp ref="C1"><value>1uF</value><footprint>Capacitor_SMD:C_0603_1608Metric</footprint>
 <sheetpath names="/" tstamps="/"/><tstamps>22222222-2222-2222-2222-222222222222</tstamps></comp>
</components><nets>
<net code="1" name="N1"><node ref="R1" pin="1"/><node ref="C1" pin="1"/></net>
<net code="2" name="GND"><node ref="C1" pin="2"/></net>
</nets></export>"""

# X1은 회로도에 없는 번호: 품번(10k)이 하나뿐이라 R1로 이어져야 한다
INTERFACE = """version: 1
boards:
- id: main
  outline:
    - {line: [[0,0],[20,0]]}
    - {line: [[20,0],[20,10]]}
    - {arc: {center: [10,10], r: 10, start_deg: 0, end_deg: 180}}
    - {line: [[0,10],[0,0]]}
  mounting_holes: [{x: 3, y: 3, dia: 5.4, screw: M2}]
  fixed_parts:
    - {ref: X1, mpn: 10k, x: 10.0, y: 5.0, side: top, rot: 90}
"""

DUMP = """import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); out = {}
for f in b.GetFootprints():
    bs = [p.GetBoundingBox() for p in f.Pads()]
    xs = [v for x in bs for v in (x.GetLeft(), x.GetRight())]; ys = [v for x in bs for v in (x.GetTop(), x.GetBottom())]
    out[f.GetReference()] = {"c": [pcbnew.ToMM((min(xs) + max(xs)) // 2), pcbnew.ToMM((min(ys) + max(ys)) // 2)],
        "rot": f.GetOrientationDegrees(), "locked": f.IsLocked(), "nets": [p.GetNetname() for p in f.Pads()]}
out["_edge"] = sum(1 for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts)
print(json.dumps(out))"""


@unittest.skipUnless(KICAD_PY.exists(), "KiCad 10 파이썬 없음")
class PcbPlaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.pcb, self.net, self.iface = d / "t.kicad_pcb", d / "net.xml", d / "interface.yaml"
        self.net.write_text(NETLIST, encoding="utf-8")
        self.iface.write_text(INTERFACE, encoding="utf-8")
        subprocess.run([str(KICAD_PY), "-c", "import sys,pcbnew; pcbnew.SaveBoard(sys.argv[1], pcbnew.BOARD())",
                        str(self.pcb)], check=True, capture_output=True)

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                           encoding="utf-8", timeout=120)
        return r.returncode, json.loads(r.stdout) if r.stdout.strip().startswith("{") else r.stdout + r.stderr

    def dump(self):
        r = subprocess.run([str(KICAD_PY), "-c", DUMP, str(self.pcb)], capture_output=True, text=True, check=True)
        return json.loads(r.stdout)

    def test_load_fixed(self):
        code, out = self.run_tool("load", self.net, self.pcb)
        self.assertEqual((code, out["added"], out["nets"]), (0, ["C1", "R1"], 2), out)

        code, out = self.run_tool("fixed", self.iface, self.pcb)
        self.assertEqual((code, out["placed"], out["ref_map"], out["holes"]), (0, ["X1"], {"X1": "R1"}, 1), out)
        b = self.dump()
        # 패드 바깥 사각형 중심이 interface (10, 5) → KiCad (110, 95)
        self.assertAlmostEqual(b["R1"]["c"][0], 110.0, places=2)
        self.assertAlmostEqual(b["R1"]["c"][1], 95.0, places=2)
        self.assertEqual((b["R1"]["rot"], b["R1"]["locked"], b["H1"]["locked"], b["_edge"]), (90.0, True, True, 4))
        self.assertEqual(b["C1"]["nets"], ["N1", "GND"])

        # 두 번 돌려도 같다: 부품은 자리를 지키고 외곽·홀이 늘지 않는다
        code, out = self.run_tool("load", self.net, self.pcb)
        self.assertEqual((out["kept"], out["added"], out["not_in_netlist"]), (2, [], []), out)
        self.run_tool("fixed", self.iface, self.pcb)
        b2 = self.dump()
        self.assertEqual((b2["R1"], b2["_edge"], len(b2)), (b["R1"], 4, len(b)))

    def test_locked_project_blocks(self):
        (self.pcb.parent / "~t.kicad_pcb.lck").write_text("")
        code, out = self.run_tool("load", self.net, self.pcb)
        self.assertEqual(code, 2, out)


if __name__ == "__main__":
    unittest.main()
