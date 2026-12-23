"""메인 감독 에이전트용 게시판 보조 시험. 실행: python -m unittest scripts.test_bus_main"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, __import__("os").path.dirname(__file__))
from test_bus import PipelineTest  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
