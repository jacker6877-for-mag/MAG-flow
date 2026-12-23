"""감시·진행 보고 시험. 실행: python scripts/test_watch.py [TestClass]"""
import contextlib
import io
import json
import os
import re
import sys
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, __import__("os").path.dirname(__file__))

import bus  # noqa: E402
import bus_core  # noqa: E402
import bus_flow  # noqa: E402
import watch  # noqa: E402
from test_bus import BusTestBase, _dead_pid, _tmp_project  # noqa: E402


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

    def _list(self, env):
        out = io.StringIO()
        with mock.patch.dict("os.environ", env), contextlib.redirect_stdout(out):
            rc = bus.main(["stage", "--list"])
        return rc, out.getvalue().splitlines()

    def test_stage_list_prints_topic_stages_and_writes_nothing(self):
        rc, out = self._list(_env(self.project))
        self.assertEqual(rc, 0)
        self.assertEqual([ln.split()[0] for ln in out], ["read", "place", "wire", "check", "tidy"])
        self.assertIn("블록 배치", out[1])
        self.assertFalse((bus_core.bus_dir(self.project) / "progress.jsonl").exists())

    def test_stage_list_empty_topic_and_no_env(self):
        rc, out = self._list({**_env(self.project), "BUS_TOPIC": "bom.x"})
        self.assertEqual((rc, len(out)), (0, 1))
        with mock.patch.dict("os.environ", {}) as e:
            e.pop("BUS_TOPIC", None)
            e.pop("BUS_PROJECT_DIR", None)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(bus.main(["stage", "--list"]), 0)
        self.assertEqual(len(out.getvalue().splitlines()), 1)

    def test_stage_cmd_unknown_stage_marked(self):
        with mock.patch.dict("os.environ", _env(self.project)):
            self.assertEqual(bus.main(["stage", "wire"]), 0)
            self.assertEqual(bus.main(["stage", "없는단계"]), 0)
        known, unknown = _lines(self.project)
        self.assertNotIn("unknown", known)
        self.assertIs(unknown["unknown"], True)

    def test_stage_cmd_writes_line_when_registry_broken(self):
        with mock.patch.dict("os.environ", _env(self.project)), \
                mock.patch.object(bus.bus_core, "load_registry", side_effect=ValueError("stages.yaml 오타")):
            self.assertEqual(bus.main(["stage", "wire"]), 0)
        (line,) = _lines(self.project)
        self.assertEqual(line["stage"], "wire")
        self.assertNotIn("unknown", line)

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


def _ev(project, req_id, minute, to_status, cost=None, detail=""):
    ev = {"at": _m(minute).isoformat(), "req_id": req_id, "topic": "sch.sheet", "to_status": to_status, "cost_usd": cost,
          "detail": detail}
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


W = {"min_samples": 3, "stage_factor": 2, "request_factor": 2, "silent_secs": 600}


def _est(stage_elapsed=0, elapsed=0, stage="wire"):
    return {"stage": stage, "stage_elapsed": stage_elapsed, "elapsed": elapsed}


def _dh(wire=(), topic=()):
    return {"stage": {("sch.sheet", "wire"): list(wire)}, "topic": {"sch.sheet": list(topic)}, "cost": {}}


class DetectTest(unittest.TestCase):
    def detect(self, est, hist, age=0, alive=False, codex=False, is_watch=False):
        return watch.detect(est, hist, "sch.sheet", W, age, alive, codex, is_watch)

    def test_stage_over_needs_min_samples(self):
        self.assertEqual(self.detect(_est(10000), _dh([100, 100])), [])

    def test_stage_over_uses_max_of_factor_and_history(self):
        h = _dh([100, 100, 500])
        self.assertEqual(self.detect(_est(450), h), [])
        self.assertEqual(self.detect(_est(501), h), ["stage_over"])

    def test_request_over(self):
        h = _dh(topic=[100, 100, 100])
        self.assertEqual(self.detect(_est(elapsed=200), h), [])
        self.assertEqual(self.detect(_est(elapsed=201), h), ["request_over"])
        self.assertEqual(self.detect(_est(elapsed=1000), _dh(topic=[100, 100])), [])

    def test_silent(self):
        self.assertEqual(self.detect(_est(), _dh(), age=601), ["silent"])
        self.assertEqual(self.detect(_est(), _dh(), age=600), [])
        self.assertEqual(self.detect(_est(), _dh(), age=601, alive=True), [])

    def test_codex_never_silent(self):
        self.assertEqual(self.detect(_est(), _dh(), age=10000, codex=True), [])

    def test_watch_owner_only_silent(self):
        h = _dh([100] * 3, [100] * 3)
        self.assertEqual(self.detect(_est(1000, 1000), h, age=601), ["stage_over", "request_over", "silent"])
        self.assertEqual(self.detect(_est(1000, 1000), h, age=601, is_watch=True), ["silent"])
        self.assertEqual(self.detect(_est(1000, 1000), h, is_watch=True), [])


REQ_KEYS = {"req_id", "agent", "topic", "stage", "stage_no", "stage_total", "note", "elapsed", "pct", "eta",
            "delayed", "last_activity"}


class NotifyTest(BusTestBase):
    def setUp(self):
        super().setUp()
        self.state, self.sent = {}, []
        self.cfg = self.reg["watch"]
        self.snap = {"requests": [], "watch_off": False}

    def msgs(self, minute, snap=None):
        evs = watch.read_events(self.p)
        return watch.messages(self.p, evs, self.state, snap or self.snap, self.cfg, _m(minute))

    def test_no_url_returns_false(self):
        with mock.patch.object(watch, "WEBHOOK_CFG", self.p.parent / "없음.json"), \
                mock.patch("urllib.request.urlopen") as u:
            self.assertIs(watch.notify("x"), False)
        u.assert_not_called()

    def test_post_body_and_timeout(self):
        with mock.patch("urllib.request.urlopen") as u:
            self.assertIs(watch.notify("안녕", url="https://example.invalid/hook"), True)
        req = u.call_args.args[0]
        self.assertEqual(json.loads(req.data.decode("utf-8")), {"content": "안녕"})
        self.assertEqual(u.call_args.kwargs["timeout"], 5)

    def test_slow_webhook_does_not_raise(self):
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("https://example.invalid/hook")):
            self.assertIs(watch.notify("x", url="https://example.invalid/hook", root=self.p.parent), False)
        log = (self.p.parent / "_watch" / "watch.log").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(log), 1)
        self.assertNotIn("example.invalid", log[0])

    def test_first_start_skips_old_events(self):
        _ev(self.p, "R-001", 0, "running")
        self.assertEqual(self.msgs(1), [])
        self.assertEqual(self.state["events_offset"], 1)

    def test_start_and_end_messages(self):
        self.msgs(0)
        _ev(self.p, "R-001", 1, "running")
        _ev(self.p, "R-001", 2, "running")  # 같은 요청의 두 번째 실행은 시작 알림이 아니다
        _ev(self.p, "R-001", 5, "needs_approval")
        _ev(self.p, "R-001", 11, "done")
        snap = {"requests": [{"req_id": "R-001", "agent": "sch"}], "watch_off": False}
        name = self.p.name
        got = self.msgs(11, snap)
        self.assertEqual(got[0], f"{name} ▶ R-001 sch.sheet 시작 (sch)")
        self.assertEqual(got[1], f"{name} ? R-001 sch.sheet 승인 필요 — PC에서 답해 주세요")
        self.assertRegex(got[2], rf"^{name} ■ R-001 sch\.sheet done \d+분 0\.00달러$")
        self.assertEqual(len(got), 3)
        self.assertEqual(self.msgs(12), [])

    def test_summary_interval(self):
        self.msgs(0)
        r = {"req_id": "R-001", "agent": "sch", "topic": "sch.sheet", "stage_name": "검사", "stage_no": 2, "stage_total": 4,
             "pct": 40, "eta": 600}
        snap = {"requests": [r], "watch_off": False}
        t0 = _m(0)
        self.assertEqual(watch.messages(self.p, [], self.state, snap, self.cfg, t0 + timedelta(seconds=1799)), [])
        (m,) = watch.messages(self.p, [], self.state, snap, self.cfg, t0 + timedelta(seconds=1800))
        self.assertEqual(m, f"{self.p.name} R-001 sch.sheet 검사 2/4 40% 남은 10분")

    def test_message_has_no_paths(self):
        self.msgs(0)
        bus_core.save(self.p, {"req_id": "R-001", "root": "R-001", "topic": "sch.sheet", "status": "running",
                               "goal": "C:\\a\\b /c/d.txt", "history": []})
        _ev(self.p, "R-001", 1, "running", detail="C:\\a\\b /c/d.txt")
        _ev(self.p, "R-001", 2, "done", detail="/c/d.txt")
        got = self.msgs(2, {"requests": [{"req_id": "R-001", "agent": "sch"}], "watch_off": False})
        self.assertEqual(len(got), 2)
        for m in got:
            self.assertNotRegex(m.split(" ", 1)[1], r"[\\/]")
            self.assertNotIn("d.txt", m)

    def test_delay_text_format(self):
        hist = {"stage": {("sch.sheet", "check"): [600, 600, 600]}}
        r = {"req_id": "R-001", "topic": "sch.sheet", "stage": "check", "stage_name": "검사", "stage_elapsed": 1800}
        n = self.p.name
        self.assertEqual(watch.delay_text(self.p, r, hist), f"{n} ! R-001 sch.sheet 지연: 검사 30분 (평소 10분)")
        self.assertEqual(watch.delay_text(self.p, r, {"stage": {}}), f"{n} ! R-001 sch.sheet 지연: 검사 30분 (평소 -)")

    def test_tick_delay_message_and_watch_off_suffix(self):
        sent = []
        snap = {"at": "x", "runner_off": False, "watch_off": True, "programs": [], "requests": [
            {"req_id": "R-001", "agent": "watch", "topic": "sch.sheet", "stage": None, "stage_name": None,
             "stage_elapsed": 0, "delayed": ["silent"], "stage_no": 0, "stage_total": 0, "pct": None, "eta": None}]}
        with mock.patch.object(watch, "snapshot", return_value=snap):
            watch.tick(self.p, self.reg, {}, _m(1), self.p.parent, send=sent.append)
        self.assertEqual(sent, [f"{self.p.name} ! R-001 sch.sheet 지연: - 0분 (평소 -) · watch가 실행 목록에 없어 진단 대기"])

    def test_watch_topic_owned_by_main_not_diagnosed(self):  # 담당이 main으로 옮겨도 watch.* 지연은 알림만
        snap = {"at": "x", "runner_off": False, "watch_off": False, "programs": [], "requests": [
            {"req_id": "R-001", "agent": "main", "topic": "watch.review", "stage": None, "stage_name": None,
             "stage_elapsed": 0, "delayed": ["silent"], "stage_no": 0, "stage_total": 0, "pct": None, "eta": None}]}
        with mock.patch.object(watch, "snapshot", return_value=snap):
            watch.tick(self.p, self.reg, {}, _m(1), self.p.parent, send=lambda t: None)
        self.assertEqual([r["topic"] for r in bus_core.list_requests(self.p)], [])

    def test_bad_webhook_url_no_leak_and_tick_survives(self):
        url = "no-scheme-secret-hook"
        self.assertIs(watch.notify("x", url=url, root=self.p.parent), False)
        log = self.p.parent / "_watch" / "watch.log"
        self.assertNotIn("secret", log.read_text(encoding="utf-8"))
        # run 경로: send가 주소가 든 예외를 던져도 tick은 끝까지 가고 로그에 글이 남지 않는다
        def boom(text):
            raise ValueError(url)
        bus_core.save(self.p, {"req_id": "R-001", "root": "R-001", "topic": "sch.sheet", "status": "running", "runs": 1,
                               "session_id": None, "history": [{"at": _m(0).isoformat(), "status": "running"}]})
        _ev(self.p, "R-001", 0, "running")
        st = {}
        watch.tick(self.p, self.reg, st, _m(20), self.p.parent / "h", send=boom)
        self.assertEqual(st["notified"], ["R-001:silent", "runner_off"])
        self.assertTrue(self.topic("watch.diagnose"))
        self.assertNotIn("secret", log.read_text(encoding="utf-8"))
        self.assertIn("ValueError", log.read_text(encoding="utf-8"))

    def topic(self, t):
        return [r for r in bus_core.list_requests(self.p) if r["topic"] == t]

    def test_message_truncated_1900(self):
        self.msgs(0)
        rs = [{"req_id": f"R-{i:03d}", "agent": "sch", "topic": "sch.sheet", "stage_name": "검사", "stage_no": 1, "stage_total": 2,
               "pct": 1, "eta": 60} for i in range(200)]
        (m,) = watch.messages(self.p, [], self.state, {"requests": rs, "watch_off": False}, self.cfg, _m(31))
        self.assertLessEqual(len(m), 1900)


class LoopTest(BusTestBase):
    def setUp(self):
        super().setUp()
        self.home = self.p.parent / "claude_home"
        self.state, self.sent = {}, []
        self.wdir = bus_core.bus_dir(self.p) / "watch"

    def req(self, rid, topic="sch.sheet", status="running", minute=0, runs=1):
        bus_core.save(self.p, {"req_id": rid, "root": rid, "topic": topic, "status": status, "runs": runs,
                               "session_id": None, "history": [{"at": _m(minute).isoformat(), "status": status}]})
        if status == "running":
            _ev(self.p, rid, minute, "running")

    def close(self, rid, minute):
        r = bus_core.load(self.p, rid)
        r["status"] = "done"
        bus_core.save(self.p, r)
        _ev(self.p, rid, minute, "done")

    def tick(self, minute):
        self.state = watch.tick(self.p, self.reg, self.state, _m(minute), self.home, send=self.sent.append)
        return json.loads((self.wdir / "status.json").read_text(encoding="utf-8"))

    def topic_reqs(self, topic):
        return [r for r in bus_core.list_requests(self.p) if r["topic"] == topic]

    def test_tick_writes_status_json(self):
        self.req("R-001")
        snap = self.tick(5)
        self.assertIn("at", snap)
        (r,) = snap["requests"]
        self.assertLessEqual(REQ_KEYS, set(r))
        self.assertEqual((r["req_id"], r["agent"], r["elapsed"], r["delayed"]), ("R-001", "sch", 300, []))

    def test_status_stage_table_for_running_request(self):
        self.req("R-001")
        with open(bus_core.bus_dir(self.p) / "progress.jsonl", "w", encoding="utf-8") as f:
            for m, st in ((0, "read"), (2, "place")):
                f.write(json.dumps({"at": _m(m).isoformat(), "req_id": "R-001", "stage": st}) + "\n")
        snap = self.tick(5)
        rows = snap["stage_table"]["R-001"]
        self.assertEqual([r["stage"] for r in rows], ["read", "place", "wire", "check", "tidy"])
        self.assertEqual((rows[0]["secs"], rows[1]["secs"], rows[2]["secs"]), (120, 180, 0))
        self.assertEqual(set(rows[0]), {"stage", "name", "secs", "median"})
        self.assertIsNone(rows[0]["median"])  # 기록 3건 미만
        self.assertEqual(snap["stage_table"].keys(), {"R-001"})

    def test_status_json_atomic(self):
        self.req("R-001")
        self.tick(1)
        before = (self.wdir / "status.json").read_text(encoding="utf-8")
        with mock.patch("os.replace", side_effect=OSError("쓰기 실패")), self.assertRaises(OSError):
            self.tick(2)
        self.assertEqual((self.wdir / "status.json").read_text(encoding="utf-8"), before)
        self.assertEqual(list(self.wdir.glob("*.tmp")), [])

    def test_delay_posts_diagnose_once(self):
        self.req("R-001")
        self.tick(20)
        self.tick(21)
        (d,) = self.topic_reqs("watch.diagnose")
        self.assertEqual(d["goal"], "R-001 sch.sheet 지연 진단: silent")
        self.assertEqual(d["from"], "watch")
        (i,) = d["inputs"]
        self.assertEqual((i["kind"], i["path"]), ("watch_delay", "98-Bus/watch/delay_R-001_1.json"))
        body = json.loads((self.p / i["path"]).read_text(encoding="utf-8"))
        self.assertEqual((body["req_id"], body["rules"]), ("R-001", ["silent"]))
        self.assertEqual(len([s for s in self.sent if "지연" in s]), 1)

    def test_no_diagnose_for_watch_requests(self):
        self.req("R-001", topic="watch.diagnose")
        self.tick(20)
        self.assertEqual([r["req_id"] for r in self.topic_reqs("watch.diagnose")], ["R-001"])
        self.assertEqual(len([s for s in self.sent if "지연" in s]), 1)

    def test_review_posted_for_delayed_closed(self):
        self.req("R-001")
        self.tick(20)
        self.close("R-001", 21)
        self.tick(22)
        self.tick(23)
        (rv,) = self.topic_reqs("watch.review")
        self.assertTrue(rv["goal"].startswith("R-001 sch.sheet 완료 분석"), rv["goal"])
        self.assertEqual(rv["inputs"][0]["path"], "98-Bus/watch/review_R-001.json")
        self.assertTrue((self.wdir / "review_R-001.json").is_file())

    def test_review_not_posted_for_normal_closed(self):
        self.req("R-001")
        self.tick(1)
        self.close("R-001", 2)
        self.tick(3)
        self.assertEqual(self.topic_reqs("watch.review"), [])
        self.assertIn("R-001", self.state["reviewed"])

    def test_old_closed_not_reviewed_on_first_tick(self):
        self.req("R-001", status="done", runs=5)
        self.tick(1)
        self.assertEqual(self.topic_reqs("watch.review"), [])

    def test_cumulative_review_every_20(self):
        for n in range(19):
            self.req(f"R-{n:03d}", status="done")
        self.tick(1)
        self.req("R-019", status="done")
        self.tick(2)
        self.tick(3)
        (rv,) = self.topic_reqs("watch.review")
        self.assertEqual(rv["goal"], "누적 분석: 닫힌 요청 20건")
        self.assertTrue((self.wdir / "review_all_20.json").is_file())

    def test_runner_off_flag_and_single_alert(self):
        self.req("R-001")
        self.assertIs(self.tick(1)["runner_off"], True)
        self.tick(2)
        self.assertEqual(self.sent, [f"{self.p.name} ! 실행기가 멈춰 있음 (실행 중 요청 1개)"])
        (bus_core.bus_dir(self.p) / "bus.lock").write_text(str(os.getpid()), encoding="utf-8")
        self.assertIs(self.tick(3)["runner_off"], False)
        self.assertNotIn("runner_off", self.state["notified"])

    def test_watch_off_flag(self):
        self.req("R-001", topic="watch.diagnose", status="open", minute=0)
        self.assertIs(self.tick(0.5)["watch_off"], False)
        self.assertIs(self.tick(2)["watch_off"], True)

    def test_second_run_refused(self):
        root = self.p.parent
        (root / "_watch").mkdir()
        lock = root / "_watch" / "watch.lock"
        lock.write_text(str(os.getpid()), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(watch.run(root, once=True), 1)
        lock.write_text(str(_dead_pid()), encoding="utf-8")  # 죽은 pid의 잠금은 가져간다
        self.assertEqual(watch.run(root, once=True), 0)
        self.assertTrue((self.wdir / "status.json").is_file())
        self.assertFalse(lock.exists())

    def diag_count(self):
        return len(self.topic_reqs("watch.diagnose"))

    def test_diagnose_retried_after_post_error_alert_once(self):
        self.req("R-001")
        with mock.patch.object(watch.bus_flow, "post", side_effect=TimeoutError("state.lock")):
            self.tick(20)
        self.assertEqual(self.diag_count(), 0)
        self.tick(21)
        (d,) = self.topic_reqs("watch.diagnose")
        self.assertEqual(d["inputs"][0]["path"], "98-Bus/watch/delay_R-001_1.json")
        self.assertEqual(len([s for s in self.sent if "지연" in s]), 1)
        self.assertIn("올리기 오류", (self.p.parent / "_watch" / "watch.log").read_text(encoding="utf-8"))

    def test_rejected_post_not_retried(self):
        self.req("R-001")
        with mock.patch.object(watch.bus_flow, "post", return_value=(None, "깊이 초과")) as post:
            self.tick(20)
            self.tick(21)
        self.assertEqual(post.call_count, 1)
        self.assertIn("거절: 깊이 초과", (self.p.parent / "_watch" / "watch.log").read_text(encoding="utf-8"))

    def test_review_retried_after_post_error(self):
        self.req("R-001")
        self.tick(20)
        self.close("R-001", 21)
        with mock.patch.object(watch.bus_flow, "post", side_effect=TimeoutError("state.lock")):
            self.tick(22)
        self.assertEqual(self.topic_reqs("watch.review"), [])
        self.tick(23)
        self.tick(24)
        self.assertEqual(len(self.topic_reqs("watch.review")), 1)

    def test_cumulative_review_retried_after_post_error(self):
        for n in range(19):
            self.req(f"R-{n:03d}", status="done")
        self.tick(1)
        self.req("R-019", status="done")
        with mock.patch.object(watch.bus_flow, "post", side_effect=TimeoutError("state.lock")):
            self.tick(2)
        self.tick(3)
        self.tick(4)
        (rv,) = self.topic_reqs("watch.review")
        self.assertEqual(rv["goal"], "누적 분석: 닫힌 요청 20건")

    def test_state_kept_when_tick_raises_after_post(self):
        self.req("R-001")
        real = watch.read_events
        calls = []

        def flaky(project):  # history·snapshot 호출은 정상, 진단을 올린 뒤 완료 처리의 호출(세 번째)에서 실패
            calls.append(1)
            if len(calls) == 3:
                raise OSError("읽기 실패")
            return real(project)
        with mock.patch.object(watch, "read_events", side_effect=flaky), self.assertRaises(OSError):
            watch.tick(self.p, self.reg, self.state, _m(20), self.home, send=self.sent.append)
        self.assertEqual((len(calls), self.diag_count()), (3, 1))
        self.tick(21)
        self.assertEqual(self.diag_count(), 1)
        self.assertEqual(len([s for s in self.sent if "지연" in s]), 1)

    def test_run_saves_state_when_tick_raises(self):
        def broken(project, reg, state, *a, **k):
            state["notified"] = ["R-001:wire"]
            raise RuntimeError("도중 오류")
        with mock.patch.object(watch, "tick", side_effect=broken):
            self.assertEqual(watch.run(self.p.parent, once=True), 0)
        got = json.loads((self.wdir / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(got["notified"], ["R-001:wire"])
        self.assertIn("tick 오류", (self.p.parent / "_watch" / "watch.log").read_text(encoding="utf-8"))

    def test_session_mtime(self):
        repo = self.p.parent / "repo"
        d = self.home / "projects" / (watch.re.sub(r"[^A-Za-z0-9]", "-", str(repo)) + "--claude-worktrees-x")
        (d / "S1" / "subagents").mkdir(parents=True)
        (d / "S1.jsonl").write_text("", encoding="utf-8")
        (d / "S1" / "subagents" / "a.jsonl").write_text("", encoding="utf-8")
        os.utime(d / "S1.jsonl", (1000, 1000))
        os.utime(d / "S1" / "subagents" / "a.jsonl", (2000, 2000))
        self.assertEqual(watch.session_mtime(repo, self.home, "S1"), 2000)
        self.assertIsNone(watch.session_mtime(repo, self.home, "S2"))
        self.assertIsNone(watch.session_mtime(repo, self.home, None))


def _sr(rid="R-001", stage="read", delayed=("request_over",), agent="sch"):
    """tick 시험용 status.json 요청 한 줄."""
    return {"req_id": rid, "agent": agent, "topic": "sch.sheet", "stage": stage, "stage_name": stage, "stage_elapsed": 0,
            "elapsed": 0, "delayed": list(delayed), "stage_no": 1, "stage_total": 5, "pct": None, "eta": None,
            "note": None, "last_activity": None}


class FinalFixTest(BusTestBase):
    """최종 검토 수정: 진단·알림 반복(I-1), 감시 루프 견고성(묶음 4), 값싼 B 항목."""

    def setUp(self):
        super().setUp()
        self.state, self.sent = {}, []

    def tick(self, minute, *reqs, runner_off=False, send=None):
        snap = {"at": "x", "runner_off": runner_off, "watch_off": False, "programs": [], "requests": list(reqs),
                "stage_table": {}}
        with mock.patch.object(watch, "snapshot", return_value=snap):
            watch.tick(self.p, self.reg, self.state, _m(minute), self.p.parent / "h", send=send or self.sent.append)

    def diags(self):
        return [r for r in bus_core.list_requests(self.p) if r["topic"] == "watch.diagnose"]

    def close_diags(self):
        for r in self.diags():
            r["status"] = "done"
            bus_core.save(self.p, r)

    def alerts(self):
        return [s for s in self.sent if "지연" in s]

    def test_request_over_once_per_request_across_stages(self):
        self.tick(1, _sr(stage="read"))
        self.close_diags()  # 사용자가 "계속 기다림"을 골랐다
        for m, st in ((2, "place"), (3, "wire"), (4, "check")):
            self.tick(m, _sr(stage=st))
        self.assertEqual((len(self.alerts()), len(self.diags())), (1, 1))

    def test_silent_once_per_request(self):
        self.tick(1, _sr(stage="read", delayed=["silent"]))
        self.close_diags()
        self.tick(2, _sr(stage="wire", delayed=["silent"]))
        self.assertEqual((len(self.alerts()), len(self.diags())), (1, 1))

    def test_stage_over_once_per_stage(self):
        self.tick(1, _sr(stage="read", delayed=["stage_over"]))
        self.close_diags()
        self.tick(2, _sr(stage="read", delayed=["stage_over"]))
        self.tick(3, _sr(stage="wire", delayed=["stage_over"]))
        self.assertEqual((len(self.alerts()), len(self.diags())), (2, 2))

    def test_no_new_diagnose_while_one_is_open(self):
        self.tick(1, _sr(stage="read", delayed=["silent"]))
        self.tick(2, _sr(stage="wire", delayed=["stage_over"]))  # 새 규칙이지만 진단이 아직 열려 있다
        self.assertEqual((len(self.alerts()), len(self.diags())), (1, 1))
        self.close_diags()
        self.tick(3, _sr(stage="wire", delayed=["stage_over"]))
        self.assertEqual((len(self.alerts()), len(self.diags())), (2, 2))

    def test_old_state_keys_do_not_break(self):
        self.state = {"diagnosed": ["R-001:wire", "R-002:-"], "notified": ["R-001:wire", "runner_off"],
                      "reviewed": [], "closed_count": 0, "events_offset": 0, "last_summary": None}
        self.tick(1, _sr(stage="wire", delayed=["stage_over", "request_over"]))
        self.assertEqual(len(self.diags()), 1)

    def test_codex_owner_alert_only(self):
        self.tick(1, _sr(agent="codex", delayed=["request_over"]))
        self.assertEqual((len(self.alerts()), len(self.diags())), (1, 0))

    def test_send_failure_skips_rest_of_tick(self):
        calls = []

        def fail(text):
            calls.append(text)
            return False
        self.tick(1, _sr("R-001"), _sr("R-002"), runner_off=True, send=fail)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(self.diags()), 2)  # 진단 요청은 알림과 상관없이 올라간다

    def test_runner_off_alert_has_project_prefix(self):
        self.tick(1, _sr(delayed=[]), runner_off=True)
        self.assertEqual(self.sent, [f"{self.p.name} ! 실행기가 멈춰 있음 (실행 중 요청 1개)"])

    def test_watch_requests_no_start_end_messages(self):
        watch.messages(self.p, [], self.state, {"requests": []}, self.reg["watch"], _m(0))
        evs = [{"at": _m(1).isoformat(), "req_id": "R-009", "topic": t, "to_status": to}
               for t, to in (("watch.review", "running"), ("watch.review", "done"), ("watch.diagnose", "needs_approval"))]
        got = watch.messages(self.p, evs, self.state, {"requests": []}, self.reg["watch"], _m(1))
        self.assertEqual(got, [f"{self.p.name} ? R-009 watch.diagnose 승인 필요 — PC에서 답해 주세요"])

    def test_non_dict_json_lines_skipped(self):
        for name in ("events.jsonl", "progress.jsonl"):
            (bus_core.bus_dir(self.p) / name).write_text('5\n[]\n"x"\n{"at": "2026-12-21T10:00:00+00:00", "req_id": "R-001"}\n',
                                                         encoding="utf-8")
        self.assertEqual(len(watch.read_events(self.p)), 1)
        self.assertEqual(len(bus_core.read_progress(self.p)), 1)

    def test_estimate_zero_medians(self):
        h = _hist([0] * 3, [0] * 3, [0] * 3)
        e = watch.estimate("sch.sheet", _prog((0, "read")), [_span(0, None)], h, STAGES, CFG, _m(1))
        self.assertIsNone(e["pct"])

    def test_run_survives_registry_error_and_missing_watch_cfg(self):
        real = bus_core.load_registry()

        class Stop(Exception):
            pass
        regs = [ValueError("stages.yaml 오타"), {**real, "watch": {}}, real]
        with mock.patch.object(watch.bus_core, "load_registry", side_effect=regs) as lr, \
                mock.patch.object(watch.time, "sleep", side_effect=[None, None, Stop()]), self.assertRaises(Stop):
            watch.run(self.p.parent)
        self.assertEqual(lr.call_count, 3)
        self.assertTrue((bus_core.bus_dir(self.p) / "watch" / "status.json").is_file())
        log = (self.p.parent / "_watch" / "watch.log").read_text(encoding="utf-8")
        self.assertIn("stages.yaml 오타", log)
        self.assertFalse((self.p.parent / "_watch" / "watch.lock").exists())


class TailTest(unittest.TestCase):
    """watch.py tail: 요청의 세션 기록에서 최근 도구 호출 (watch 설계 4.6)."""

    def setUp(self):
        self.p = _tmp_project()
        self.home = self.p.parent / "home"
        root = self.p.parent.parent
        self.sdir = self.home / "projects" / watch.re.sub(r"[^A-Za-z0-9]", "-", str(root))
        self.sdir.mkdir(parents=True)
        req = {"req_id": "R-001", "root": "R-001", "topic": "sch.sheet", "status": "running", "history": [],
               "session_id": "S1"}
        bus_core.save(self.p, req)

    def session(self, calls):
        """calls: (도구, 입력, 결과 오류 여부, 걸린 초)."""
        rows, t = [], datetime(2026, 12, 21, 1, 0, 0, tzinfo=timezone.utc)
        for n, (name, inp, err, secs) in enumerate(calls):
            rows.append({"type": "assistant", "timestamp": t.isoformat().replace("+00:00", "Z"),
                         "message": {"content": [{"type": "tool_use", "id": f"t{n}", "name": name, "input": inp}]}})
            t += timedelta(seconds=secs)
            rows.append({"type": "user", "timestamp": t.isoformat().replace("+00:00", "Z"),
                         "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{n}", "is_error": err,
                                                  "content": "x"}]}})
        (self.sdir / "S1.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n{깨진 줄", encoding="utf-8")

    def tail(self, **kw):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = watch.tail(self.p, "R-001", claude_home=self.home, **kw)
        return rc, buf.getvalue().splitlines()

    def test_tail_lists_tool_calls(self):
        self.session([("Bash", {"command": "python a.py\n--x"}, False, 3), ("Read", {"file_path": "a/b.txt"}, True, 1)])
        rc, out = self.tail()
        self.assertEqual(rc, 0)
        self.assertEqual(len(out), 2)
        self.assertIn("Bash python a.py --x 3s ok", out[0])
        self.assertIn("Read a/b.txt 1s error", out[1])

    def test_tail_marks_repeats(self):
        self.session([("Bash", {"command": "kicad-cli x"}, False, 1)] * 4 + [("Read", {"file_path": "z"}, False, 1)])
        _, out = self.tail()
        self.assertEqual(out[-1], "같은 명령 반복: Bash kicad-cli x ×4")

    def test_tail_max_200_lines(self):
        self.session([("Bash", {"command": f"c{n}"}, False, 1) for n in range(300)])
        _, out = self.tail(last=1000)
        self.assertLessEqual(len(out), 200)
        self.assertIn("c299", out[-1])

    def test_tail_command_truncated_to_120(self):
        self.session([("Bash", {"command": "x" * 500}, False, 1)])
        _, out = self.tail()
        self.assertIn("x" * 120, out[0])
        self.assertNotIn("x" * 121, out[0])

    def test_tail_missing_session(self):
        rc, out = self.tail()
        self.assertEqual(rc, 0)
        self.assertEqual(out, ["세션 기록 없음"])

STAGE_CMD = "Bash(python scripts/bus.py stage:*)"
STAGE_AGENTS = ("parts", "mech", "sch", "sch-verify")
REPO = Path(__file__).resolve().parent.parent


class StagesTest(unittest.TestCase):
    def setUp(self):
        self.reg = bus_core.load_registry()

    def test_every_topic_has_stages_entry(self):  # watch.*·gate.*·codex.* 제외. stage.*도 항목이 있어야 한다
        skip = ("watch.", "gate.", "codex.")
        for topic in self.reg["topics"]:
            if not topic.startswith(skip):
                self.assertIn(topic, self.reg["topic_stages"], topic)

    # 파이프라인 단계 → 같은 절차의 주제 (근거: sch.md "stage.schematic은 sch.netlist와 같게", mech.md "mech_fit은 mech.fit이",
    # shared/mech/detail.md 제목 "단계 mech_detail")
    STAGE_ALIAS = {"stage.schematic": "sch.netlist", "stage.mech_fit": "mech.fit", "stage.mech_detail": "mech.detail"}

    def test_pipeline_stage_topics_share_lists(self):
        ts = self.reg["topic_stages"]
        for stage, topic in self.STAGE_ALIAS.items():
            self.assertTrue(ts[stage], stage)
            self.assertEqual(ts[stage], ts[topic], stage)

    def test_stage_list_for_pipeline_topic(self):
        env = {"BUS_PROJECT_DIR": str(_tmp_project()), "BUS_REQ_ID": "R-001", "BUS_TOPIC": "stage.schematic", "BUS_AGENT": "sch"}
        out = io.StringIO()
        with mock.patch.dict("os.environ", env), contextlib.redirect_stdout(out):
            self.assertEqual(bus.main(["stage", "--list"]), 0)
        self.assertEqual([ln.split()[0] for ln in out.getvalue().splitlines()],
                         [s["id"] for s in self.reg["topic_stages"]["sch.netlist"]])

    def test_stage_ids_unique_per_topic(self):
        for topic, stages in self.reg["topic_stages"].items():
            ids = [s["id"] for s in stages]
            self.assertEqual(len(ids), len(set(ids)), topic)
            for s in stages:
                self.assertRegex(s["id"], r"^[a-z][a-z0-9_]*$", topic)
                self.assertTrue(s["name"], topic)

    def test_agents_allow_stage_cmd(self):
        for name in STAGE_AGENTS:
            self.assertIn(STAGE_CMD, self.reg["agents"][name]["allowed_tools"], name)

    def test_definitions_have_progress_section_and_tool(self):
        for name in STAGE_AGENTS:
            text = (REPO / ".claude" / "agents" / f"{name}.md").read_text(encoding="utf-8")
            self.assertIn("## 진행 보고", text, name)
            self.assertIn("python scripts/bus.py stage <단계 id>", text, name)
            self.assertIn("stage --list", text, name)
            head = text.split("\n---", 2)[0]
            tools = [ln for ln in head.splitlines() if ln.startswith("tools:")]
            if tools:  # tools 줄이 있는 정의는 Bash 전체이거나 허용 목록에 명령이 있어야 호출이 거부되지 않는다
                self.assertTrue(STAGE_CMD in tools[0] or re.search(r"[ ,]Bash(,|$)", tools[0]), name)


class WrapperReportTest(unittest.TestCase):
    """Fusion·ngspice 래퍼는 환경 변수가 있을 때만 시작·끝을 보고하고, 없으면 조용히 넘어간다."""

    def setUp(self):
        self.project = _tmp_project()
        sys.path.insert(0, str(REPO / "scripts" / "fusion"))
        self.addCleanup(sys.path.remove, str(REPO / "scripts" / "fusion"))

    def test_spice_run_reports_start_and_end(self):
        import spice_run
        out = Path(self.project) / "out"
        deck = Path(self.project) / "a.cir"
        deck.write_text("* x\n.end\n")
        with mock.patch.dict(os.environ, _env(self.project)):
            spice_run.run(deck, out, cmd=[sys.executable, "-c", "open('v.csv','w').write('1')"])
        notes = [(x.get("program"), x.get("note")) for x in _lines(self.project)]
        self.assertEqual(notes, [("ngspice", "실행"), ("ngspice", "끝")])
        self.assertIn("pid", _lines(self.project)[0])

    def test_spice_run_without_env_is_silent(self):
        import spice_run
        out = Path(self.project) / "out"
        deck = Path(self.project) / "a.cir"
        deck.write_text("* x\n.end\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("BUS_")}
        with mock.patch.dict(os.environ, env, clear=True):
            r = spice_run.run(deck, out, cmd=[sys.executable, "-c", "open('v.csv','w').write('1')"])
        self.assertTrue(r["ok"])
        self.assertFalse((bus_core.bus_dir(self.project) / "progress.jsonl").exists())

    def test_spice_run_works_without_bus_core(self):  # PyYAML 없음 등으로 bus_core를 못 가져와도 래퍼는 그대로
        import importlib.util
        spec = importlib.util.spec_from_file_location("spice_run_nobus", REPO / "scripts" / "spice_run.py")
        mod = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {"bus_core": None}):
            spec.loader.exec_module(mod)
        out, deck = Path(self.project) / "out", Path(self.project) / "a.cir"
        deck.write_text("* x\n.end\n")
        with mock.patch.dict(os.environ, _env(self.project)):
            r = mod.run(deck, out, cmd=[sys.executable, "-c", "open('v.csv','w').write('1')"])
        self.assertTrue(r["ok"])

    def test_run_fusion_reports_start_and_end(self):
        import run_fusion
        script = Path(self.project) / "s.py"
        script.write_text("pass")
        res = {"result": {"content": []}}
        with mock.patch.dict(os.environ, _env(self.project)), \
                mock.patch.object(run_fusion, "ensure_fusion"), mock.patch.object(run_fusion, "guard"), \
                mock.patch.object(run_fusion, "close_agent_docs"), mock.patch.object(run_fusion.fmcp, "session", return_value="s"), \
                mock.patch.object(run_fusion.fmcp, "rpc", return_value=(res, "s")), \
                mock.patch.object(run_fusion, "take_shot", return_value={}), mock.patch.object(run_fusion, "save_shot", return_value=True):
            run_fusion.main(str(script), "p.json", "c", "build", str(Path(self.project) / "o.png"))
        notes = [(x.get("program"), x.get("note")) for x in _lines(self.project)]
        self.assertEqual(notes, [("fusion", "build"), ("fusion", "끝")])


if __name__ == "__main__":
    unittest.main()
