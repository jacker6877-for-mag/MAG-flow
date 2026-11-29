"""Agent Bus 시험. 실행: python scripts/test_bus.py [TestClass]"""
import json
import multiprocessing
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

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


def _tmp_project() -> Path:
    p = Path(tempfile.mkdtemp()) / "시험 프로젝트 01"
    bus_core.ensure_dirs(p)
    return p


def _mk(project, req_id, status="open"):
    req = {"req_id": req_id, "root": req_id, "topic": "parts.verify", "status": status, "history": []}
    bus_core.save(project, req)
    return req


def _claim_all(args):  # spawn용 모듈 수준 함수
    project, ids, t0 = args
    time.sleep(max(0, t0 - time.time()))
    return [i for i in ids if bus_core.claim(project, i)]


def _make_ids(args):
    project, n, t0 = args
    time.sleep(max(0, t0 - time.time()))
    return [bus_core.new_req_id(project) for _ in range(n)]


def _read_loop(path, started, secs):  # 잠금·요청 파일을 계속 열어 읽는 쪽 (대기자·대시보드 흉내)
    started.set()
    end = time.time() + secs
    while time.time() < end:
        try:
            with open(path, encoding="utf-8") as f:  # 절반쯤은 열어 둔 채로 있게 한다
                f.read()
                time.sleep(0.005)
        except OSError:
            pass
        time.sleep(0.005)


def _flip_loop(project, ids, secs):
    end = time.time() + secs
    while time.time() < end:
        for i in ids:
            req = bus_core.load(project, i)
            bus_core.transition(project, req, "waiting" if req["status"] == "open" else "open", "bus")


def _reclaim_all(args):
    projects, t0 = args
    time.sleep(max(0, t0 - time.time()))
    return [n for n, p in enumerate(projects) if bus_core.acquire_run_lock(p)]


def _dead_pid() -> int:
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.p = _tmp_project()

    def test_claim_race(self):
        ids = [f"R-20261129-{i:04d}" for i in range(1, 301)]
        for i in ids:
            _mk(self.p, i)
        t0 = time.time() + 2
        with multiprocessing.Pool(4) as pool:
            got = pool.map(_claim_all, [(self.p, ids, t0)] * 4)
        flat = [i for g in got for i in g]
        self.assertEqual(len(flat), 300)
        self.assertEqual(len(flat) - len(set(flat)), 0)
        self.assertTrue(all(bus_core.load(self.p, i)["status"] == "claimed" for i in ids))

    def test_reclaim_after_retry(self):
        _mk(self.p, "R-20261129-0001")
        self.assertTrue(bus_core.claim(self.p, "R-20261129-0001"))
        self.assertFalse(bus_core.claim(self.p, "R-20261129-0001"))
        bus_core.transition(self.p, bus_core.load(self.p, "R-20261129-0001"), "open", "bus", "재시도")
        self.assertTrue(bus_core.claim(self.p, "R-20261129-0001"))

    def test_release_while_reader(self):
        lock = bus_core.bus_dir(self.p) / "state.lock"
        started = multiprocessing.Event()
        with bus_core.state_lock(self.p):
            reader = multiprocessing.Process(target=_read_loop, args=(str(lock), started, 3))
            reader.start()
            started.wait(30)
            time.sleep(0.3)
        self.assertFalse(lock.exists())
        reader.join()
        with bus_core.state_lock(self.p):
            pass

    def test_save_while_file_open(self):
        req = _mk(self.p, "R-20261129-0001")
        path = bus_core.bus_dir(self.p) / "01-Open" / "R-20261129-0001.json"
        for to in ("open", "waiting"):  # 같은 폴더 교체(os.replace) / 폴더 이동(이전 위치 삭제)
            f = open(path, encoding="utf-8")
            t = __import__("threading").Timer(0.5, f.close)
            t.start()
            bus_core.transition(self.p, req, to, "bus")
            t.join()
        self.assertEqual(bus_core.load(self.p, "R-20261129-0001")["status"], "waiting")
        self.assertFalse(path.exists())

    def test_list_during_saves(self):
        ids = [f"R-20261129-{i:04d}" for i in range(1, 21)]
        for i in ids:
            _mk(self.p, i)
        saver = multiprocessing.Process(target=_flip_loop, args=(self.p, ids, 3))
        saver.start()
        end = time.time() + 3
        while time.time() < end:
            got = bus_core.list_requests(self.p)  # 예외 없이 읽혀야 한다
            self.assertLessEqual(len(got), 20)
            self.assertTrue(all(r["req_id"] in ids for r in got))
        saver.join()
        self.assertEqual(saver.exitcode, 0)
        self.assertEqual(len(bus_core.list_requests(self.p)), 20)

    def test_reclaim_race(self):
        dead = _dead_pid()
        projects = []
        for n in range(40):
            p = self.p.parent / f"회수 {n:02d}"
            bus_core.ensure_dirs(p)
            (bus_core.bus_dir(p) / "bus.lock").write_text(str(dead), encoding="utf-8")
            projects.append(p)
        t0 = time.time() + 2
        with multiprocessing.Pool(4) as pool:
            got = pool.map(_reclaim_all, [(projects, t0)] * 4)
        flat = sorted(n for g in got for n in g)
        self.assertEqual(flat, list(range(40)))  # 잠금마다 정확히 1개가 잡는다
        self.assertEqual(list((bus_core.bus_dir(projects[0])).glob("*.reclaim")), [])

    def test_runs_cumulative(self):
        root = _mk(self.p, "R-20261129-0001")
        root["runs"] = 2
        bus_core.save(self.p, root)
        child = {"req_id": "R-20261129-0002", "root": "R-20261129-0001", "topic": "parts.verify",
                 "status": "open", "runs": 1, "history": []}
        bus_core.save(self.p, child)
        bus_core.transition(self.p, child, "claimed", "bus")
        ev = json.loads((bus_core.bus_dir(self.p) / "events.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(ev["runs"], 3)

    def test_claim_failure_releases_lock(self):
        lock = bus_core.bus_dir(self.p) / "02-Claimed" / "R-20261129-0009.lock"
        with self.assertRaises(FileNotFoundError):  # 요청 파일 없음 → load 실패
            bus_core.claim(self.p, "R-20261129-0009")
        self.assertFalse(lock.exists())
        _mk(self.p, "R-20261129-0009")
        orig = bus_core.save
        bus_core.save = lambda *a: (_ for _ in ()).throw(OSError("저장 실패"))
        try:
            with self.assertRaises(OSError):
                bus_core.claim(self.p, "R-20261129-0009")
        finally:
            bus_core.save = orig
        self.assertFalse(lock.exists())
        self.assertTrue(bus_core.claim(self.p, "R-20261129-0009"))

    def test_run_lock_single(self):
        self.assertTrue(bus_core.acquire_run_lock(self.p))
        self.assertFalse(bus_core.acquire_run_lock(self.p))
        bus_core.release_run_lock(self.p)
        self.assertTrue(bus_core.acquire_run_lock(self.p))

    def test_run_lock_stale(self):
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait()
        self.assertFalse(bus_core.pid_alive(proc.pid))
        self.assertTrue(bus_core.pid_alive(__import__("os").getpid()))
        (bus_core.bus_dir(self.p) / "bus.lock").write_text(str(proc.pid), encoding="utf-8")
        self.assertTrue(bus_core.acquire_run_lock(self.p))

    def test_state_lock(self):
        with bus_core.state_lock(self.p):
            with self.assertRaises(RuntimeError):  # 재진입 불가
                with bus_core.state_lock(self.p):
                    pass
        (bus_core.bus_dir(self.p) / "state.lock").write_text("999999999", encoding="utf-8")
        with bus_core.state_lock(self.p):  # 죽은 PID 잠금 회수
            pass
        self.assertFalse((bus_core.bus_dir(self.p) / "state.lock").exists())

    def test_save_moves_folder(self):
        req = _mk(self.p, "R-20261129-0001")
        bus_core.transition(self.p, req, "waiting", "main")
        found = sorted(x.parent.name for x in bus_core.bus_dir(self.p).glob("*/R-20261129-0001.json"))
        self.assertEqual(found, ["03-Waiting"])
        self.assertEqual(bus_core.load(self.p, "R-20261129-0001")["history"][-1]["status"], "waiting")

    def test_closed_folder(self):
        req = _mk(self.p, "R-20261129-0001", "unhandled")
        req["resolution"] = "skip"
        bus_core.save(self.p, req)
        found = [x.parent.name for x in bus_core.bus_dir(self.p).glob("*/R-20261129-0001.json")]
        self.assertEqual(found, ["04-Closed"])
        self.assertEqual(len(bus_core.list_requests(self.p)), 1)

    def test_events_logged(self):
        req = _mk(self.p, "R-20261129-0001")
        bus_core.transition(self.p, req, "claimed", "bus")
        bus_core.transition(self.p, req, "running", "bus", detail="실행", cost_usd=0.1)
        lines = (bus_core.bus_dir(self.p) / "events.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        for ln in lines:
            ev = json.loads(ln)
            self.assertIn("from_status", ev)
            self.assertIn("to_status", ev)
            self.assertIn("runs", ev)
        self.assertEqual(json.loads(lines[1])["from_status"], "claimed")

    def test_req_id_unique(self):
        t0 = time.time() + 2
        with multiprocessing.Pool(4) as pool:
            got = pool.map(_make_ids, [(self.p, 50, t0)] * 4)
        flat = [i for g in got for i in g]
        self.assertEqual(len(flat), 200)
        self.assertEqual(len(set(flat)), 200)
        self.assertRegex(flat[0], r"^R-\d{8}-\d{4}$")

    def test_sha256(self):
        f = self.p / "입력 파일.txt"
        f.write_text("abc", encoding="utf-8")
        self.assertEqual(bus_core.sha256_file(f),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")


class PostTest(unittest.TestCase):
    SPEC = {"kind": "spec", "path": "00-Spec/spec.yaml"}

    def setUp(self):
        import bus_flow
        self.flow = bus_flow
        self.reg = bus_core.load_registry()
        self.p = _tmp_project()
        self.agents_dir = self.p.parent / "agents"
        self.agents_dir.mkdir()
        for name in ("parts", "sch-pcb"):
            (self.agents_dir / f"{name}.md").write_text("시험", encoding="utf-8")
        (self.p / "00-Spec").mkdir()
        (self.p / "00-Spec" / "spec.yaml").write_text("name: 시험\n", encoding="utf-8")

    def post(self, topic, inputs, parent=None, frm="user", agents=None):
        return self.flow.post(self.p, self.reg, topic, frm, inputs, "시험 목표", parent=parent,
                              agents=agents, agents_dir=self.agents_dir)

    def where(self, req):
        return [d for d in ("01-Open", "02-Claimed", "03-Waiting", "04-Closed")
                if (bus_core.bus_dir(self.p) / d / f"{req['req_id']}.json").exists()]

    def test_open(self):
        req, err = self.post("parts.verify", [self.SPEC])
        self.assertIsNone(err)
        self.assertEqual((req["status"], req["depth"], req["root"]), ("open", 0, req["req_id"]))
        self.assertEqual(len(req["inputs"][0]["sha256"]), 64)
        self.assertEqual(bus_core.load(self.p, req["req_id"])["status"], "open")

    def test_needs_missing_blocks(self):
        req, err = self.post("parts.verify", [])
        self.assertIsNone(err)
        self.assertEqual(req["status"], "blocked")
        self.assertEqual(req["missing"][0], {"kind": "spec", "why": "필수 입력 없음"})
        self.assertEqual(self.where(req), ["04-Closed"])

    def test_missing_file_blocks(self):
        req, _ = self.post("parts.verify", [{"kind": "spec", "path": "00-Spec/없음.yaml"}])
        self.assertEqual(req["status"], "blocked")
        self.assertEqual(req["missing"], [{"kind": "spec", "path": "00-Spec/없음.yaml", "why": "파일 없음"}])

    def test_outside_path_blocks(self):
        outside = self.p.parent / "밖.txt"
        outside.write_text("밖", encoding="utf-8")
        for path in ("../밖.txt", str(outside)):
            req, _ = self.post("parts.verify", [self.SPEC, {"kind": "file", "path": path}])
            self.assertEqual(req["status"], "blocked", path)
            self.assertEqual(req["missing"], [{"kind": "file", "path": path, "why": "프로젝트 밖 경로"}])
            self.assertIsNone(req["inputs"][1]["sha256"])

    def test_bad_path_blocks(self):
        req, err = self.post("parts.verify", [self.SPEC, {"kind": "file", "path": "a\x00b.txt"}])
        self.assertIsNone(err)
        self.assertEqual(req["status"], "blocked")
        self.assertEqual(req["missing"], [{"kind": "file", "path": "a\x00b.txt", "why": "경로 오류"}])
        self.assertEqual(req["detail"], "a\x00b.txt: 경로 오류")

    def test_detail_lists_whys(self):
        req, _ = self.post("sch.netlist", [{"kind": "spec", "path": "없음.yaml"}])
        self.assertEqual(req["detail"], "interface: 필수 입력 없음, 없음.yaml: 파일 없음")

    def test_read_failure_blocks(self):
        from unittest import mock
        with mock.patch.object(bus_core, "sha256_file", side_effect=PermissionError("잠김")):
            req, err = self.post("parts.verify", [self.SPEC])
        self.assertIsNone(err)
        self.assertEqual(req["status"], "blocked")
        self.assertEqual(req["missing"][0]["why"], "읽기 실패")

    def test_no_owner_unhandled(self):
        req, _ = self.post("mech.outline", [self.SPEC])
        self.assertEqual(req["status"], "unhandled")
        self.assertEqual(req["card"]["question"], "`mech.outline` 요청을 받을 에이전트가 없습니다")
        self.assertEqual(req["card"]["options"], ["파일을 직접 지정", "이 값 없이 진행(해당 항목 보류)", "취소"])
        self.assertEqual(self.where(req), ["03-Waiting"])

    def test_unknown_topic_unhandled(self):
        req, _ = self.post("없는.주제", [])
        self.assertEqual(req["status"], "unhandled")

    def test_agents_filter_unhandled(self):
        req, _ = self.post("parts.verify", [self.SPEC], agents={"sch-pcb"})
        self.assertEqual(req["status"], "unhandled")

    def test_depth_limit(self):
        parent = {"req_id": "R-20261129-0099", "root": "R-20261129-0099", "depth": 3, "topic": "sch.netlist"}
        self.assertEqual(self.post("parts.verify", [self.SPEC], parent=parent, frm="sch-pcb"), (None, "깊이 초과"))

    def test_cycle_returns_existing(self):
        root, _ = self.post("sch.netlist", [])  # 부모로만 쓴다 (blocked여도 무관)
        a, _ = self.post("parts.verify", [self.SPEC], parent=root, frm="main")
        n = len(bus_core.list_requests(self.p))
        b, err = self.post("parts.verify", [self.SPEC], parent=root, frm="main")
        self.assertIsNone(err)
        self.assertEqual(a["req_id"], b["req_id"])
        self.assertEqual(len(bus_core.list_requests(self.p)), n)

    def test_round_trip_limit(self):
        parent, _ = self.post("sch.netlist", [])  # 담당 sch-pcb
        for i in range(3):
            f = self.p / f"후보 {i}.yaml"
            f.write_text(str(i), encoding="utf-8")
            req, err = self.post("parts.verify", [self.SPEC, {"kind": "file", "path": f.name}],
                                 parent=parent, frm="sch-pcb")
            self.assertIsNone(err)
            self.assertEqual((req["depth"], req["root"], req["parent"]), (1, parent["req_id"], parent["req_id"]))
        f = self.p / "후보 3.yaml"
        f.write_text("3", encoding="utf-8")
        self.assertEqual(self.post("parts.verify", [self.SPEC, {"kind": "file", "path": f.name}],
                                   parent=parent, frm="sch-pcb"), (None, "왕복 3회 초과"))

    def test_round_trip_reverse_direction(self):
        root, _ = self.post("sch.netlist", [])  # 담당 sch-pcb
        child, _ = self.post("parts.verify", [self.SPEC], parent=root, frm="sch-pcb")  # sch-pcb→parts 1
        f = self.p / "후보.yaml"
        f.write_text("x", encoding="utf-8")
        self.post("parts.verify", [self.SPEC, {"kind": "file", "path": f.name}], parent=root, frm="sch-pcb")  # 2
        back, err = self.post("sch.netlist", [self.SPEC], parent=child, frm="parts")  # parts→sch-pcb 3 (역방향)
        self.assertIsNone(err)
        self.assertEqual(back["root"], root["req_id"])
        g = self.p / "후보2.yaml"
        g.write_text("y", encoding="utf-8")
        self.assertEqual(self.post("parts.verify", [self.SPEC, {"kind": "file", "path": g.name}],
                                   parent=root, frm="sch-pcb"), (None, "왕복 3회 초과"))

    def test_gate_card(self):
        ins = []
        for kind in self.reg["topics"]["gate.gate_1"]["needs"]:
            (self.p / f"{kind}.yaml").write_text(kind, encoding="utf-8")
            ins.append({"kind": kind, "path": f"{kind}.yaml"})
        req, _ = self.post("gate.gate_1", ins)
        self.assertEqual(req["status"], "needs_approval")
        self.assertEqual(req["card"], {"question": "gate_1 통과?", "options": ["통과", "보류"]})

    def test_owner_available(self):
        oa = self.flow.owner_available
        self.assertTrue(oa(self.reg, "user", set(), self.agents_dir))
        self.assertTrue(oa(self.reg, "parts", None, self.agents_dir))
        self.assertFalse(oa(self.reg, "mech", None, self.agents_dir))
        self.assertFalse(oa(self.reg, "parts", {"sch-pcb"}, self.agents_dir))


if __name__ == "__main__":
    unittest.main()
