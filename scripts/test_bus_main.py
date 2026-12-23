"""메인 감독 에이전트용 게시판 보조 시험. 실행: python -m unittest scripts.test_bus_main"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, __import__("os").path.dirname(__file__))
import bus_core  # noqa: E402
import bus_main  # noqa: E402
import yaml  # noqa: E402
from test_bus import BusTestBase, PipelineTest  # noqa: E402


class StartTest(PipelineTest):
    """PipelineTest의 준비와 도우미(write·provide·ready·start)를 그대로 쓴다. 상속한 시험은 빼고 돌린다."""
    # 상속한 PipelineTest 시험은 test_bus에서 이미 돈다
    for _n in [n for n in dir(PipelineTest) if n.startswith("test_")]:
        locals()[_n] = None
    del _n

    def test_start_carries_from_and_goal(self):
        req = self.pl.start_stage(self.p, self.reg, "parts_1", agents_dir=self.agents_dir, frm="main", goal="기능 F01, F02")
        self.assertEqual((req["from"], req["goal"]), ("main", "기능 F01, F02"))

    def test_start_default_unchanged(self):
        req = self.pl.start_stage(self.p, self.reg, "parts_1", agents_dir=self.agents_dir)
        self.assertEqual((req["from"], req["goal"]), ("user", "단계 parts_1"))

    def test_main_root_blocked_has_no_closed_card(self):  # 요청자가 main이면 사용자 확인 카드가 안 뜬다
        req, _ = self.flow.post(self.p, self.reg, "stage.parts_1", "main", [], "x", agents_dir=self.agents_dir)
        self.assertEqual((req["status"], req["card"]), ("blocked", None))

    def test_gate_card_shows_goal_and_hold_is_logged(self):
        self.provide("parts_candidates")
        self.provide("exposed_parts")
        g = self.pl.start_stage(self.p, self.reg, "gate_1", agents_dir=self.agents_dir, frm="main",
                                goal="보고서: 98-Bus/main/reports/gate_1.html")
        self.assertEqual(g["card"]["question"], "gate_1 통과? — 보고서: 98-Bus/main/reports/gate_1.html")
        self.flow.answer(self.p, g["req_id"], ["보류"])
        last = json.loads((self.p / "98-Bus/events.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["req_id"], last["to_status"], last["agent"], last["detail"]),
                         (g["req_id"], "needs_approval", "user", "보류"))

    def test_gate_final_ready_only_with_artifacts(self):
        self.assertNotIn("gate_final", self.ready())
        for k in ("pinmap", "fit_report", "case_step"):
            self.provide(k)
        self.assertIn("gate_final", self.ready())
        self.assertEqual(self.start("gate_final")["status"], "needs_approval")


class WakeTest(BusTestBase):
    SHEET = [{"kind": "netlist", "path": "00-Spec/spec.yaml"}]

    def setUp(self):
        super().setUp()
        for t in self.reg["topics"].values():  # 가짜 결과로 닫으므로 returns·교차 검증 강제를 끈다
            t.pop("returns", None)
            t.pop("cross_check", None)
        (self.agents_dir / "main.md").write_text("시험", encoding="utf-8")

    def plan(self, **kw):
        (self.p / "98-Bus/main").mkdir(parents=True, exist_ok=True)
        (self.p / bus_main.PLAN).write_text(
            yaml.safe_dump({"status": "active", "events_done": 0, **kw}), encoding="utf-8")

    def steps(self):
        return [r for r in bus_core.list_requests(self.p) if r["topic"] == "main.step"]

    def test_no_plan_no_wake(self):
        self.script({"sch.revise": [{"status": "blocked", "missing": []}]})
        self.post("sch.revise", self.SHEET, frm="main")
        self.run_idle()
        self.assertEqual([r["topic"] for r in bus_core.list_requests(self.p)], ["sch.revise"])

    def test_wake_once_on_main_root_closed(self):
        self.plan()
        self.script({"sch.revise": [{"status": "blocked", "missing": []}], "main.step": [{"status": "done"}]})
        self.post("sch.revise", self.SHEET, frm="main")
        self.tick_until(lambda: self.steps())
        self.assertEqual(len(self.steps()), 1)
        self.assertEqual(self.steps()[0]["from"], "bus")
        self.assertIn("sch.revise closed", self.steps()[0]["goal"])

    def _wake(self):
        with bus_core.state_lock(self.p):
            return bus_main.wake(self.p, self.reg, agents_dir=self.agents_dir)

    def _finish(self, req, status="done"):
        with bus_core.state_lock(self.p):
            bus_core.transition(self.p, bus_core.load(self.p, req["req_id"]), status, "main")

    def _main_root_closed(self):  # tick 없이 main 요청자의 root 하나를 닫힌 사건으로 만든다
        root = self.post("sch.revise", self.SHEET, frm="main")
        self._finish(root, "blocked")

    def test_no_second_step_until_events_done_moves(self):
        self.script({"sch.revise": [{"status": "blocked", "missing": []}]})
        self.post("sch.revise", self.SHEET, frm="main")
        self.run_idle()
        self.plan()  # 사건이 쌓인 뒤 계획을 만든다: tick 없이 wake를 직접 부른다
        first = self._wake()
        self.assertIsNone(self._wake())  # 닫히지 않은 main.step이 있는 동안은 조용
        self._finish(first)
        self.assertIsNone(self._wake())  # events_done가 그대로여도 같은 사건으로는 다시 올리지 않는다
        self._main_root_closed()  # 새 사건: 딱 한 번 더
        second = self._wake()
        self.assertIsNotNone(second)
        self._finish(second)
        self.plan(events_done=bus_main.pending(self.p, bus_main.load_plan(self.p))[0])
        self.assertIsNone(self._wake())

    def test_failed_step_not_rewoken_until_new_event(self):
        self.plan()
        self._main_root_closed()
        step = self._wake()
        self._finish(step, "failed")
        self.assertIsNone(self._wake())
        self._main_root_closed()
        self.assertIsNotNone(self._wake())
        self.assertEqual(len(self.steps()), 2)

    def test_plan_edit_before_launch_does_not_block_step(self):
        self.plan()
        self.script({"sch.revise": [{"status": "blocked", "missing": []}], "main.step": [{"status": "done"}]})
        self.post("sch.revise", self.SHEET, frm="main")
        self.tick_until(lambda: self.steps())
        step = self.steps()[0]
        self.assertEqual(step["inputs"], [])
        self.assertIn(bus_main.PLAN, step["goal"])
        self.plan(note="메인이 고침")  # 실행 전에 plan.yaml이 바뀐다 (status는 active 그대로)
        self.tick_until(lambda: self.get(step)["status"] in ("done", "blocked"))
        self.assertEqual(self.get(step)["status"], "done")

    def test_user_root_does_not_wake(self):  # 계획 전의 옛 사용자 root는 events_done이 없어도 깨우지 않는다
        self.script({"sch.revise": [{"status": "blocked", "missing": []}]})
        self.post("sch.revise", self.SHEET)
        self.run_idle()
        (self.p / "98-Bus/main").mkdir(parents=True, exist_ok=True)
        (self.p / bus_main.PLAN).write_text("status: active\n", encoding="utf-8")
        for _ in range(3):
            self.tick()
        self.assertEqual(self.steps(), [])

    def test_broken_plan_skips_and_logs(self):
        (self.p / "98-Bus/main").mkdir(parents=True, exist_ok=True)
        (self.p / bus_main.PLAN).write_text("status: [active\n", encoding="utf-8")
        self.tick()  # 예외 없이 지나간다
        self.assertIn("plan.yaml", (self.p / "98-Bus/bus.log").read_text(encoding="utf-8"))

    def test_main_off_makes_one_unhandled_card(self):
        (self.agents_dir / "main.md").unlink()
        self.plan()
        self.script({"sch.revise": [{"status": "blocked", "missing": []}] * 2})
        for _ in range(2):
            self.post("sch.revise", self.SHEET + [{"kind": "file", "path": "00-Spec/spec.yaml"}] * _, frm="main")
            self.run_idle()
            for _ in range(3):
                self.tick()
        self.assertEqual([r["status"] for r in self.steps()], ["unhandled"])

    def test_gate_answer_is_event(self):
        ins = []
        for kind in self.reg["topics"]["gate.gate_1"]["needs"]:
            (self.p / f"{kind}.yaml").write_text(kind, encoding="utf-8")
            ins.append({"kind": kind, "path": f"{kind}.yaml"})
        gate = self.post("gate.gate_1", ins, frm="main")
        self.assertEqual(bus_main.pending(self.p, {})[1], [])  # 카드가 뜬 것만으로는 사건이 아니다
        self.flow.answer(self.p, gate["req_id"], ["보류"])
        self.assertEqual([e["kind"] for e in bus_main.pending(self.p, {})[1]], ["gate"])

    def test_limit_card_is_event(self):
        runs = []
        for i in range(4):
            (self.p / f"후보 {i}.yaml").write_text(str(i), encoding="utf-8")
            runs.append(self.waiting_on("parts.verify", [self.SPEC, {"kind": "file", "path": f"후보 {i}.yaml"}]))
        self.script({"sch.netlist": runs, "parts.verify": [{"status": "done"}]})
        parent = self.post("sch.netlist", [self.SPEC, self.IFACE], frm="main")
        self.run_idle()
        self.assertEqual(self.get(parent)["card"]["kind"], "limit")
        self.assertIn("limit", [e["kind"] for e in bus_main.pending(self.p, {})[1]])

    def test_inbox_cli_prints_json(self):
        import contextlib
        import io
        import bus
        self.script({"sch.revise": [{"status": "blocked", "missing": []}]})
        self.post("sch.revise", self.SHEET, frm="main")
        self.run_idle()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bus.main(["inbox", "--project-dir", str(self.p), "--agents-dir", str(self.agents_dir)])
        got = json.loads(out.getvalue())
        self.assertIsInstance(got["upto"], int)
        self.assertEqual([e["kind"] for e in got["events"]], ["closed"])


if __name__ == "__main__":
    unittest.main()


class MainAnswerTest(BusTestBase):
    """메인(BUS_AGENT=main)의 카드 답은 왕복 한도 카드의 '계속'만 받는다 (D10)."""

    def limit_card(self):  # test_bus.test_round_trip_needs_approval과 같은 준비
        runs = []
        for i in range(4):
            (self.p / f"후보 {i}.yaml").write_text(str(i), encoding="utf-8")
            runs.append(self.waiting_on("parts.verify", [self.SPEC, {"kind": "file", "path": f"후보 {i}.yaml"}]))
        self.script({"sch.netlist": runs, "parts.verify": [{"status": "done"}]})
        req = self.post("sch.netlist", [self.SPEC, self.IFACE])
        self.run_idle()
        self.assertEqual(self.get(req)["card"]["kind"], "limit")
        return req

    def approval_card(self):
        self.script({"parts.verify": [{"status": "needs_approval",
                                       "approvals": [{"id": "a", "question": "q", "options": ["예", "아니오"]}]}]})
        req = self.post("parts.verify", [self.SPEC])
        self.run_idle()
        return req

    def test_main_can_continue_limit_card(self):
        req = self.limit_card()
        self.flow.answer(self.p, req["req_id"], ["계속"], by="main")
        self.assertNotEqual(self.get(req)["status"], "needs_approval")
        self.assertEqual(self.get(req)["history"][-1]["by"], "main")

    def test_main_cannot_cancel_limit_card(self):
        req = self.limit_card()
        before = self.get(req)
        with self.assertRaisesRegex(ValueError, "메인은 왕복 한도 카드의 '계속'만"):
            self.flow.answer(self.p, req["req_id"], ["취소"], by="main")
        self.assertEqual(self.get(req), before)  # 거부는 상태를 바꾸지 않는다

    def test_main_cannot_answer_other_cards(self):
        req = self.approval_card()
        before = self.get(req)
        with self.assertRaisesRegex(ValueError, "메인은"):
            self.flow.answer(self.p, req["req_id"], ["예"], by="main")
        self.assertEqual(self.get(req), before)
        self.flow.answer(self.p, req["req_id"], ["예"])  # 사용자는 그대로 된다
        self.assertEqual(self.get(req)["answers"], ["예"])

    def test_cli_uses_env(self):
        import bus
        req = self.approval_card()
        old = __import__("os").environ.get("BUS_AGENT")
        __import__("os").environ["BUS_AGENT"] = "main"
        try:
            rc = bus.main(["answer", req["req_id"], "1", "--project-dir", str(self.p)])
        finally:
            if old is None:
                del __import__("os").environ["BUS_AGENT"]
            else:
                __import__("os").environ["BUS_AGENT"] = old
        self.assertEqual(rc, 2)
        self.assertEqual(self.get(req)["status"], "needs_approval")
