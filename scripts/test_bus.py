"""Agent Bus 시험. 실행: python scripts/test_bus.py [TestClass]"""
import sys
import unittest

sys.path.insert(0, __import__("os").path.dirname(__file__))
import bus_core  # noqa: E402

AGENTS = {"requirements", "main", "mech", "sch-pcb", "parts", "bom", "fw", "user"}


class RegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = bus_core.load_registry()

    def test_limits(self):
        self.assertEqual(self.reg["limits"], {"attempt": 3, "depth": 3, "round_trips": 3})

    def test_pairs(self):
        self.assertEqual(set(self.reg["pairs"]), {
            frozenset({"mech", "sch-pcb"}), frozenset({"sch-pcb", "parts"}), frozenset({"sch-pcb", "fw"})})

    def test_owners_valid(self):
        for name, t in self.reg["topics"].items():
            self.assertIn(t["owner"], AGENTS, name)
            if t["owner"] == "user":
                self.assertTrue(name.startswith("gate."), name)

    def test_pipeline_dag(self):
        st = self.reg["stages"]
        gives = {g for s in st.values() for g in s.get("gives", [])}
        for name, s in st.items():
            for n in s["needs"]:
                self.assertTrue(n == "spec" or n in gives or (n in st and "gate" in st[n]), (name, n))
        deps = {n: {d for d in s["needs"] if d in st} for n, s in st.items()}
        for n, s in st.items():  # 산출물 -> 만든 단계
            deps[n] |= {k for k, o in st.items() if set(o.get("gives", [])) & set(s["needs"])}
        done = set()
        while len(done) < len(st):
            ready = [n for n in st if n not in done and deps[n] <= done]
            self.assertTrue(ready, "순환")
            done.update(ready)

    def test_stage_topics(self):
        t = self.reg["topics"]
        self.assertEqual(t["stage.schematic"]["owner"], "sch-pcb")
        self.assertEqual(t["gate.gate_1"]["owner"], "user")
        self.assertNotIn("gate_1", t["stage.interface"]["needs"])  # 게이트 이름은 needs에서 뺀다

    def test_artifact_writers(self):
        a = self.reg["artifacts"]
        self.assertEqual(
            (a["interface.yaml"]["writer"], a["pinmap.yaml"]["writer"], a["spec.yaml"]["writer"]),
            ("mech", "sch-pcb", "requirements"))


if __name__ == "__main__":
    unittest.main()
