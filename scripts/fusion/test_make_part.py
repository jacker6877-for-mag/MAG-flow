import sys
import tempfile
import unittest
from unittest import mock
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

    def test_main_exit_codes(self):
        with mock.patch.object(make_part.run_fusion, "ensure_fusion", side_effect=SystemExit("x")):
            self.assertEqual(make_part.main(FIX, Path(tempfile.gettempdir()) / "e.step"), 2)
        with mock.patch.object(make_part.run_fusion, "ensure_fusion"), mock.patch.object(make_part.run_fusion, "guard", side_effect=SystemExit(3)):
            with self.assertRaises(SystemExit) as c:
                make_part.main(FIX, Path(tempfile.gettempdir()) / "e.step")
            self.assertEqual(c.exception.code, 3)

    def test_model_path(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "m.step").write_text("x")
            self.assertEqual(make_part.model_path({"step_source": "m.step"}, t), Path(t) / "m.step")
            self.assertIsNone(make_part.model_path({"step_source": "없음.step"}, t))
        self.assertIsNone(make_part.model_path({}, "."))
        usb = make_part.KICAD_3D / "Connector_USB.3dshapes" / "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step"
        if usb.is_file():  # KiCad 풋프린트가 .wrl을 가리켜도 같은 이름 .step을 쓴다
            m = "${KICAD10_3DMODEL_DIR}/Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.wrl"
            self.assertEqual(make_part.model_path({"source": {"model": m}}, "."), usb)

    def test_script_has_land_and_model(self):
        seen = []

        def fake(src):
            seen.append(src)
            return "BBOX:[[0,0,0],[1,1,1]]"
        with tempfile.TemporaryDirectory() as t, mock.patch.object(make_part.run_fusion, "ensure_fusion"),                 mock.patch.object(make_part.run_fusion, "guard"), mock.patch.object(make_part.run_fusion, "run_script", side_effect=fake):
            out = Path(t) / "p.step"
            with self.assertRaises(RuntimeError):  # 가짜 실행이라 STEP 파일이 안 생긴다
                make_part.build(FIX, out)
        src = seen[0]
        self.assertNotIn("__LAND_JSON__", src)
        self.assertNotIn("__MODEL__", src)
        self.assertIn('"silk"', src)
        self.assertIn("LAND_", src)

    @unittest.skipUnless(mcp_up(), "Fusion MCP 없음")
    def test_bbox_matches(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(make_part.run_fusion, "SHOT_DIR", Path(t)):  # guard exit 3 캡처 PNG가 작업 폴더에 남지 않게
            out = Path(t) / "p.step"
            got = make_part.build(FIX, out)["bbox"]
            want = make_part.expected_bbox(yaml.safe_load(FIX.read_text(encoding="utf-8")))
            for gr, wr in zip(got, want):
                for g, w in zip(gr, wr):
                    self.assertAlmostEqual(g, w, delta=0.01)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
