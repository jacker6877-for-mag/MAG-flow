"""감시·진행 보고 시험. 실행: python scripts/test_watch.py [TestClass]"""
import contextlib
import io
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, __import__("os").path.dirname(__file__))

import bus  # noqa: E402
import bus_core  # noqa: E402
import bus_flow  # noqa: E402
import watch  # noqa: E402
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


T0 = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
STAGES = [{"id": "read", "name": "자료 읽기"}, {"id": "wire", "name": "배선"}, {"id": "check", "name": "검사"}]
CFG = {"min_samples": 3}


def _m(minutes):
    return T0 + timedelta(minutes=minutes)


def _span(a, b):
    return (_m(a), _m(b) if b is not None else None)


def _prog(*pairs):
    return [{"at": _m(m).isoformat(), "req_id": "R-001", "stage": s} for m, s in pairs]


def _hist(read, wire, check, topic=()):
    return {"stage": {("sch.sheet", "read"): read, ("sch.sheet", "wire"): wire, ("sch.sheet", "check"): check},
            "topic": {"sch.sheet": list(topic)}, "cost": {}}


def _ev(project, req_id, minute, to_status, cost=None):
    ev = {"at": _m(minute).isoformat(), "req_id": req_id, "topic": "sch.sheet", "to_status": to_status, "cost_usd": cost}
    with open(bus_core.bus_dir(project) / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ev) + "\n")


class MeasureTest(unittest.TestCase):
    def test_stage_secs_excludes_waiting(self):
        spans = [_span(0, 10), _span(40, 50)]
        got = watch.stage_secs(_prog((0, "read"), (5, "wire"), (45, "check")), spans, _m(60))
        self.assertEqual(got, {"read": 300, "wire": 600, "check": 300})

    def test_stage_secs_merges_repeated_stage(self):
        got = watch.stage_secs(_prog((0, "check"), (10, "wire"), (15, "check")), [_span(0, 30)], _m(30))
        self.assertEqual(got, {"check": 25 * 60, "wire": 300})

    def test_running_spans_open_and_closed(self):
        p = _tmp_project()
        for m, st in ((0, "running"), (10, "waiting"), (40, "running")):
            _ev(p, "R-001", m, st)
        self.assertEqual(watch.running_spans(watch.read_events(p), "R-001"), [_span(0, 10), _span(40, None)])

    def test_history_only_closed_requests(self):
        root = _tmp_project().parent
        p = root / "시험 프로젝트 01"
        for rid, status in (("R-001", "done"), ("R-002", "running")):
            bus_core.save(p, {"req_id": rid, "root": rid, "topic": "sch.sheet", "status": status, "history": []})
            _ev(p, rid, 0, "running")
        _ev(p, "R-001", 20, "done", cost=0.5)
        bus_core.report(stage="read", project=p, env={"BUS_REQ_ID": "R-001", "BUS_TOPIC": "sch.sheet"})
        h = watch.history(root)
        self.assertEqual(h["topic"], {"sch.sheet": [1200.0]})
        self.assertEqual(h["cost"], {"sch.sheet": [0.5]})
        self.assertEqual(len(h["stage"][("sch.sheet", "read")]), 1)

    def test_history_skips_open_span_of_closed_request(self):
        root = _tmp_project().parent
        p = root / "시험 프로젝트 01"
        bus_core.save(p, {"req_id": "R-001", "root": "R-001", "topic": "sch.sheet", "status": "done", "history": []})
        for m, st in ((0, "running"), (10, "waiting"), (40, "running")):  # 닫는 이벤트 없음
            _ev(p, "R-001", m, st)
        self.assertEqual(watch.history(root)["topic"], {"sch.sheet": [600.0]})

    def test_estimate_pct_and_eta(self):
        h = _hist([100] * 3, [300] * 3, [100] * 3)
        e = watch.estimate("sch.sheet", _prog((0, "read"), (2, "wire")), [_span(0, None)], h, STAGES, CFG, _m(4.5))
        self.assertEqual((e["stage"], e["stage_name"], e["stage_no"], e["stage_total"]), ("wire", "배선", 2, 3))
        self.assertEqual((e["pct"], e["eta"], e["stage_elapsed"], e["elapsed"]), (50, 250, 150, 270))

    def test_estimate_caps_current_stage(self):
        h = _hist([100] * 3, [300] * 3, [100] * 3)
        e = watch.estimate("sch.sheet", _prog((0, "read"), (1, "wire")), [_span(0, None)], h, STAGES, CFG, _m(16))
        self.assertEqual((e["pct"], e["eta"]), (80, 100))

    def test_estimate_pct_never_goes_back(self):
        h = _hist([100] * 3, [300] * 3, [100] * 3)
        e = watch.estimate("sch.sheet", _prog((0, "read"), (1, "wire"), (6, "check"), (7, "wire")),
                           [_span(0, None)], h, STAGES, CFG, _m(8))
        self.assertEqual((e["stage"], e["stage_no"]), ("wire", 3))
        self.assertGreaterEqual(e["pct"], 80)

    def test_estimate_under_min_samples(self):
        h = _hist([100] * 2, [300] * 2, [100] * 2, topic=[400, 500, 600])
        e = watch.estimate("sch.sheet", _prog((0, "read")), [_span(0, None)], h, STAGES, CFG, _m(2))
        self.assertIsNone(e["pct"])
        self.assertEqual(e["eta"], 380)

    def test_estimate_no_history(self):
        e = watch.estimate("sch.sheet", _prog((0, "read")), [_span(0, None)], _hist([], [], []), STAGES, CFG, _m(2))
        self.assertEqual((e["pct"], e["eta"], e["stage_no"], e["stage_total"]), (None, None, 1, 3))

    def test_estimate_no_stage_report(self):
        e = watch.estimate("sch.sheet", [], [_span(0, None)], _hist([], [], []), STAGES, CFG, _m(2))
        self.assertEqual((e["stage"], e["stage_no"]), (None, 0))

    def test_broken_progress_line_ignored(self):
        p = _tmp_project()
        bus_core.report(stage="read", project=p, env={"BUS_REQ_ID": "R-001"})
        with open(bus_core.bus_dir(p) / "progress.jsonl", "a", encoding="utf-8") as f:
            f.write('{"at": "2026')
        got = watch.stage_secs(bus_core.read_progress(p), [(datetime.now().astimezone() - timedelta(seconds=5), None)],
                               datetime.now().astimezone())
        self.assertEqual(list(got), ["read"])


if __name__ == "__main__":
    unittest.main()
