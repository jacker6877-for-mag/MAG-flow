import sys
import tempfile
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import make_part  # noqa: E402
from run_fusion import mcp_up  # noqa: E402

FIX = Path(__file__).resolve().parent.parent / "fixtures" / "pcb_part" / "TYPE-C-31-M-12.dims.yaml"


class MakePartTest(unittest.TestCase):
    def test_expected_bbox_cyl(self):
        d = {"body": [{"box": {"x": [0, 1], "y": [0, 1], "z": [0, 2]}}, {"cyl": {"x": 3, "y": 0, "r": 1, "z": [0, 5]}}]}
        self.assertEqual(make_part.expected_bbox(d), [[0, -1, 0], [4, 1, 5]])

    @unittest.skipUnless(mcp_up(), "Fusion MCP 없음")
    def test_bbox_matches(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "p.step"
            got = make_part.build(FIX, out)["bbox"]
            want = make_part.expected_bbox(yaml.safe_load(FIX.read_text(encoding="utf-8")))
            for gr, wr in zip(got, want):
                for g, w in zip(gr, wr):
                    self.assertAlmostEqual(g, w, delta=make_part.TOL)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
