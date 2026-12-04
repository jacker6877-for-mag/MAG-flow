import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import fmcp  # noqa: E402
import run_fusion  # noqa: E402


def reply(docs):
    return {"result": {"content": [{"type": "text", "text": json.dumps(docs)}]}}, "sid"


class GuardTest(unittest.TestCase):
    def guard_with(self, docs):
        with mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", return_value=reply(docs)):
            run_fusion.guard()

    def test_guard_blocks_untitled(self):
        with self.assertRaises(SystemExit) as c:
            self.guard_with([{"name": "Untitled", "agent": False}])
        self.assertEqual(c.exception.code, 3)

    def test_guard_allows_agent_docs(self):
        self.guard_with([{"name": "Untitled", "agent": True}])

    def test_guard_unknown_blocks(self):
        with mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=OSError("timeout")):
            with self.assertRaises(SystemExit) as c:
                run_fusion.guard()
        self.assertEqual(c.exception.code, 3)

    def test_no_kill_with_foreign(self):
        calls = []

        def rpc(method, params=None, **kw):
            script = params["arguments"]["object"]["script"] if params and "arguments" in params else ""
            if "hw-agent" in script and "__main_marker__" not in script:
                calls.append(1)
                return reply([] if len(calls) == 1 else [{"name": "Untitled", "agent": False}])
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
