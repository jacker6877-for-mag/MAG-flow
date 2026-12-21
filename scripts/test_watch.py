"""감시·진행 보고 시험. 실행: python scripts/test_watch.py [TestClass]"""
import contextlib
import io
import json
import sys
import unittest
from unittest import mock

sys.path.insert(0, __import__("os").path.dirname(__file__))

import bus  # noqa: E402
import bus_core  # noqa: E402
import bus_flow  # noqa: E402
from test_bus import _tmp_project  # noqa: E402


def _env(project):
    return {"BUS_PROJECT_DIR": str(project), "BUS_REQ_ID": "R-001", "BUS_TOPIC": "sch.sheet", "BUS_AGENT": "sch"}


def _lines(project):
    return [json.loads(x) for x in (bus_core.bus_dir(project) / "progress.jsonl").read_text(encoding="utf-8").splitlines()]


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.project = _tmp_project()

    def test_report_writes_line(self):
        self.assertTrue(bus_core.report(stage="wire", note="배선 중", env=_env(self.project)))
        (line,) = _lines(self.project)
        self.assertEqual((line["stage"], line["req_id"], line["topic"], line["agent"], line["note"]),
                         ("wire", "R-001", "sch.sheet", "sch", "배선 중"))
        self.assertIn("at", line)
        self.assertNotIn("pid", line)

    def test_report_no_env_returns_false(self):
        self.assertFalse(bus_core.report(stage="wire", env={}))
        self.assertFalse((bus_core.bus_dir(self.project) / "progress.jsonl").exists())

    def test_report_never_raises(self):
        env = {"BUS_PROJECT_DIR": str(self.project / "없는 폴더")}
        self.assertFalse(bus_core.report(stage="wire", env=env))

    def test_program_line_has_pid(self):
        self.assertTrue(bus_core.report(program="ngspice", env=_env(self.project)))
        (line,) = _lines(self.project)
        self.assertEqual(line["program"], "ngspice")
        self.assertIsInstance(line["pid"], int)
        self.assertNotIn("stage", line)

    def test_read_progress_skips_broken_line(self):
        bus_core.report(stage="read", env=_env(self.project))
        bus_core.report(stage="place", env=_env(self.project))
        with open(bus_core.bus_dir(self.project) / "progress.jsonl", "a", encoding="utf-8") as f:
            f.write('{"at": "2026')
        self.assertEqual([x["stage"] for x in bus_core.read_progress(self.project)], ["read", "place"])

    def test_stage_cmd_exit_zero_without_env(self):
        err = io.StringIO()
        with mock.patch.dict("os.environ", {}, clear=False) as e, contextlib.redirect_stderr(err):
            e.pop("BUS_PROJECT_DIR", None)
            self.assertEqual(bus.main(["stage", "check"]), 0)
        self.assertIn("경고", err.getvalue())

    def test_stage_cmd_unknown_stage_marked(self):
        with mock.patch.dict("os.environ", _env(self.project)):
            self.assertEqual(bus.main(["stage", "wire"]), 0)
            self.assertEqual(bus.main(["stage", "없는단계"]), 0)
        known, unknown = _lines(self.project)
        self.assertNotIn("unknown", known)
        self.assertIs(unknown["unknown"], True)

    def test_registry_watch_and_topic_stages(self):
        reg = bus_core.load_registry()
        self.assertEqual(reg["watch"]["min_samples"], 3)
        self.assertEqual([s["id"] for s in reg["topic_stages"]["sch.sheet"]], ["read", "place", "wire", "check", "tidy"])

    def test_launcher_env(self):
        req = {"req_id": "R-009", "task_id": "T-009", "topic": "sch.sheet"}
        with mock.patch.object(bus_flow.subprocess, "Popen") as popen:
            bus_flow.fake_launcher(self.project, req, "지시")
        env = popen.call_args.kwargs["env"]
        self.assertEqual((env["BUS_REQ_ID"], env["BUS_TOPIC"], env["BUS_AGENT"]), ("R-009", "sch.sheet", "sch"))
        self.assertEqual(env["BUS_PROJECT_DIR"], str(self.project.resolve()))


if __name__ == "__main__":
    unittest.main()
