import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import fmcp  # noqa: E402
import run_fusion  # noqa: E402

REAL_CAPTURE = run_fusion.capture_fusion_screen


def setUpModule():  # 시험이 실제 화면 캡처 파일을 남기지 않게 한다 (캡처 자체를 시험하는 곳만 REAL_CAPTURE 사용)
    run_fusion.capture_fusion_screen = mock.MagicMock(return_value=None)


def tearDownModule():
    run_fusion.capture_fusion_screen = REAL_CAPTURE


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


class HangShotTest(unittest.TestCase):
    """멈춤·종료 불가로 포기하는 모든 경로에서 화면을 캡처한다 (실패해도 원래 종료 코드 유지)."""

    def test_kill_refused_captures(self):
        with mock.patch.object(run_fusion, "foreign_docs", return_value=["Mine"]), mock.patch.object(run_fusion, "capture_fusion_screen") as cap:
            with self.assertRaises(SystemExit) as c:
                run_fusion.kill_if_safe()
        self.assertEqual(c.exception.code, 3)
        cap.assert_called_once()

    def test_guard_exit3_captures(self):
        with mock.patch.object(run_fusion, "foreign_docs", return_value=None), mock.patch.object(run_fusion, "capture_fusion_screen") as cap:
            with self.assertRaises(SystemExit) as c:
                run_fusion.guard()
        self.assertEqual(c.exception.code, 3)
        cap.assert_called_once()

    def test_mcp_timeout_captures(self):
        with (tempfile_script() as sc, mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "guard"),
              mock.patch.object(run_fusion, "kill_if_safe"), mock.patch.object(run_fusion, "capture_fusion_screen") as cap,
              mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=OSError("timeout"))):
            with self.assertRaises(SystemExit) as c:
                run_fusion.main(sc, sc, "A", "build", str(Path(sc).with_suffix(".png")))
        self.assertIn("응답 없음", str(c.exception.code))
        cap.assert_called()

    def test_ensure_fusion_failure_captures(self):
        with (mock.patch.object(run_fusion, "mcp_up", return_value=False), mock.patch.object(run_fusion, "fusion_running", return_value=False),
              mock.patch.object(run_fusion, "launch_fusion"), mock.patch.object(run_fusion, "wait_mcp", return_value=False),
              mock.patch.object(run_fusion, "capture_fusion_screen") as cap):
            with self.assertRaises(SystemExit):
                run_fusion.ensure_fusion()
        cap.assert_called_once()

    def test_run_script_timeout_captures_once(self):
        with (mock.patch.object(run_fusion, "capture_fusion_screen") as cap,
              mock.patch.object(fmcp, "session", return_value="sid"),
              mock.patch.object(fmcp, "rpc", side_effect=OSError("timeout"))):
            with self.assertRaises(OSError):
                run_fusion.run_script("x")
        cap.assert_called_once()

    def test_make_part_timeout_returns_2_with_capture(self):
        import make_part
        with (tempfile.TemporaryDirectory() as d, mock.patch.object(run_fusion, "capture_fusion_screen") as cap,
              mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "guard"),
              mock.patch.object(fmcp, "session", return_value="sid"),
              mock.patch.object(fmcp, "rpc", side_effect=OSError("timeout"))):
            dims = Path(d) / "dims.yaml"
            dims.write_text("{}", encoding="utf-8")
            self.assertEqual(make_part.main(str(dims), str(Path(d) / "o.step")), 2)
        cap.assert_called_once()

    def test_view_timeout_captures_and_exits(self):
        import base64
        n = []

        def rpc(method, params=None, **kw):
            if params["arguments"].get("queryType") == "screenshot":
                n.append(1)
                if len(n) > 1:
                    raise OSError("timeout")
                return {"result": {"content": [{"type": "image", "data": base64.b64encode(b"x").decode()}]}}, "sid"
            return {"result": {"content": [{"type": "text", "text": "ok"}]}}, "sid"

        with (tempfile_script() as sc, mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "guard"),
              mock.patch.object(run_fusion, "capture_fusion_screen") as cap,
              mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=rpc)):
            with self.assertRaises(SystemExit) as c:
                run_fusion.main(sc, sc, "A", "build", str(Path(sc).with_name("o.png")), views=True)
        self.assertIn("뷰", str(c.exception.code))
        cap.assert_called_once()

    def test_build_closes_old_agent_docs(self):
        import base64
        sent = []

        def rpc(method, params=None, **kw):
            sent.append(params["arguments"].get("object", {}).get("script", ""))
            if params["arguments"].get("queryType") == "screenshot":
                return {"result": {"content": [{"type": "image", "data": base64.b64encode(b"x").decode()}]}}, "sid"
            return {"result": {"content": [{"type": "text", "text": "ok"}]}}, "sid"

        for mode, want in (("build", True), ("explode", False)):
            sent.clear()
            with (tempfile_script() as sc, mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "guard"),
                  mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=rpc)):
                run_fusion.main(sc, sc, "A", mode, str(Path(sc).with_name("o.png")))
            self.assertEqual(sent[0] == run_fusion.CLOSE_AGENT_DOCS, want, mode)

    def test_failing_capture_returns_none(self):
        with mock.patch.object(subprocess, "run", side_effect=OSError("no powershell")):
            self.assertIsNone(REAL_CAPTURE(tempfile.gettempdir()))

    def test_capture_runs_powershell_and_returns_png(self):
        with tempfile.TemporaryDirectory() as d:
            def fake(cmd, **kw):
                Path(re.search(r"'([^']*fusion_hang_\d{6}-\d{6}\.png)'", " ".join(cmd)).group(1)).write_bytes(b"png")
            with mock.patch.object(subprocess, "run", side_effect=fake):
                p = REAL_CAPTURE(d)
            self.assertTrue(p and p.name.startswith("fusion_hang_") and p.parent == Path(d).resolve())


class ViewsTest(unittest.TestCase):
    def test_views_save_seven_pngs(self):
        import base64
        dirs = []

        def rpc(method, params=None, **kw):
            a = params["arguments"]
            if a.get("queryType") == "screenshot":
                dirs.append(a["direction"])
                return {"result": {"content": [{"type": "image", "data": base64.b64encode(b"x").decode()}]}}, "sid"
            return {"result": {"content": [{"type": "text", "text": "ok"}]}}, "sid"

        with (tempfile_script() as sc, mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "guard"),
              mock.patch.object(fmcp, "session", return_value="sid"), mock.patch.object(fmcp, "rpc", side_effect=rpc)):
            out = Path(sc).with_name("o.png")
            run_fusion.main(sc, sc, "A", "build", str(out), views=True)
            names = sorted(p.name for p in out.parent.glob("o*.png"))
        self.assertEqual(names, ["o.png"] + [f"o_{v}.png" for v in sorted(run_fusion.VIEWS)])
        self.assertEqual(sorted(dirs), sorted(["iso-top-right"] + [run_fusion.VIEWS[v] for v in run_fusion.VIEWS if v != "iso"]))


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
