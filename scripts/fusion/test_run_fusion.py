import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import fmcp  # noqa: E402
import run_fusion  # noqa: E402


def d(name="Untitled", agent=False, saved=False, modified=False):
    return {"name": name, "agent": agent, "saved": saved, "modified": modified}


def reply(docs):
    return {"result": {"content": [{"type": "text", "text": json.dumps({"message": "log [x]\nHWDOCS:" + json.dumps(docs) + "\n[end]", "success": True})}]}}, "sid"


class RunScriptTest(unittest.TestCase):
    def run_with(self, payload):
        res = {"result": {"content": [{"type": "text", "text": json.dumps(payload)}]}}
        with mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", return_value=(res, "sid")):
            return run_fusion.run_script("x")

    def test_success_returns_message(self):
        self.assertEqual(self.run_with({"message": "BBOX:1", "success": True}), "BBOX:1")

    def test_success_false_raises(self):
        with self.assertRaisesRegex(RuntimeError, "boom"):
            self.run_with({"message": "boom", "success": False})


class GuardTest(unittest.TestCase):
    def guard_with(self, docs):
        with mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", return_value=reply(docs)):
            run_fusion.guard()

    def test_guard_blocks_untitled(self):
        with self.assertRaises(SystemExit) as c:
            self.guard_with([d(modified=True)])
        self.assertEqual(c.exception.code, 3)

    def test_guard_allows_agent_docs(self):
        self.guard_with([d(agent=True, modified=True)])

    def test_guard_allows_fresh_untitled(self):
        self.guard_with([d()])

    def test_guard_blocks_saved_doc(self):
        with self.assertRaises(SystemExit) as c:
            self.guard_with([d("Mine", saved=True)])
        self.assertEqual(c.exception.code, 3)

    def test_parse_docs(self):
        self.assertEqual(run_fusion.parse_docs("[1]\nHWDOCS:" + json.dumps([d(modified=True)]) + "\n[2]"), ["Untitled"])
        self.assertIsNone(run_fusion.parse_docs(json.dumps([d(modified=True)])))

    def test_no_kill_when_unknown(self):
        with mock.patch.object(run_fusion, "foreign_docs", return_value=None), mock.patch.object(run_fusion, "kill_fusion") as kill:
            with self.assertRaises(SystemExit) as c:
                run_fusion.kill_if_safe()
        self.assertEqual(c.exception.code, 3)
        kill.assert_not_called()

    def test_guard_unknown_blocks(self):
        with mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=OSError("timeout")):
            with self.assertRaises(SystemExit) as c:
                run_fusion.guard()
        self.assertEqual(c.exception.code, 3)

    def test_no_kill_with_foreign(self):
        calls = []

        def rpc(method, params=None, **kw):
            script = params["arguments"]["object"]["script"] if params and "arguments" in params else ""
            if "HWDOCS:" in script:
                calls.append(1)
                return reply([] if len(calls) == 1 else [d(modified=True)])
            raise OSError("timeout")  # 본 스크립트 실행 중 멈춤

        with tempfile_script() as sc, mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "kill_fusion") as kill, \
                mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=rpc):
            with self.assertRaises(SystemExit) as c:
                run_fusion.main(sc, sc, "A", "build", str(Path(sc).with_suffix(".png")))
        self.assertEqual(c.exception.code, 3)
        kill.assert_not_called()


class LibTest(unittest.TestCase):
    def test_lib_inline(self):
        out = run_fusion.inline_libs("x = 1\n# __LIB:agent_doc__\ny = 2\n")
        self.assertIn("def new_agent_doc", out)
        self.assertNotIn("__LIB:", out)


class tempfile_script:
    def __enter__(self):
        import tempfile
        self.d = tempfile.TemporaryDirectory()
        p = Path(self.d.name) / "s.py"
        p.write_text("print('__main_marker__')\n", encoding="utf-8")
        return str(p)

    def __exit__(self, *a):
        self.d.cleanup()


if __name__ == "__main__":
    unittest.main()
