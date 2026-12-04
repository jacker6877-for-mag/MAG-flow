import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import measure  # noqa: E402

OK = 'noise\nMEASURE:{"bodies": [], "overlaps": [], "gaps": [], "walls": [], "std_parts": []}\n'


class MeasureTest(unittest.TestCase):
    def run_main(self, run_script=None, steps=None):
        t = Path(tempfile.mkdtemp())
        sp = t / "s.json"
        sp.write_text(json.dumps(steps if steps is not None else []), encoding="utf-8")
        with mock.patch.object(measure.run_fusion, "ensure_fusion"), mock.patch.object(measure.run_fusion, "guard"), \
                mock.patch.object(measure.run_fusion, "run_script", side_effect=run_script) as rs:
            return measure.main(str(sp), str(t / "o.json")), rs, t / "o.json"

    def test_ok_parses_and_substitutes(self):
        code, rs, out = self.run_main(lambda src: OK, [{"name": "CASE_TOP", "step": "a.step"}])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["gaps"], [])
        src = rs.call_args[0][0]
        self.assertIn("CASE_TOP", src)
        self.assertNotIn("__STEPS_JSON__", src)
        self.assertNotIn("# __LIB:", src)

    def test_open_mode(self):
        t = Path(tempfile.mkdtemp())
        with mock.patch.object(measure.run_fusion, "ensure_fusion"), mock.patch.object(measure.run_fusion, "guard"), \
                mock.patch.object(measure.run_fusion, "run_script", return_value=OK) as rs:
            self.assertEqual(measure.main("--open", str(t / "o.json")), 0)
        self.assertIn("STEPS = json.loads(r'''[]''')", rs.call_args[0][0])

    def test_failures_exit_2(self):
        self.assertEqual(self.run_main(lambda src: "no line")[0], 2)
        self.assertEqual(self.run_main(mock.Mock(side_effect=RuntimeError("boom")))[0], 2)

    def test_guard_exit_3(self):
        with mock.patch.object(measure.run_fusion, "ensure_fusion"), mock.patch.object(measure.run_fusion, "guard", side_effect=SystemExit(3)):
            with self.assertRaises(SystemExit) as c:
                measure.main("--open", "x.json")
            self.assertEqual(c.exception.code, 3)


if __name__ == "__main__":
    unittest.main()
