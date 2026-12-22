"""sch_fp.py(풋프린트 랜드 패턴 대조)와 sch_verdict.py의 footprint 항목 검사 시험: python -m unittest scripts.test_sch_fp"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import sch_verdict as sv
from scripts.test_sch_verdict import DS, good

sys.path.insert(0, str(Path(__file__).parent))
import sch_fp  # noqa: E402

SCRIPT = Path(__file__).with_name("sch_verdict.py")
MOD = '''(footprint "SOT" (layer "F.Cu")
 (pad "1" smd roundrect (at -0.95 0.95) (size 0.8 0.8) (layers "F.Cu"))
 (pad "2" smd roundrect (at -0.95 -0.95) (size 0.8 0.8) (layers "F.Cu"))
 (pad "3" smd roundrect (at 0.95 0 90) (size 0.8 0.9) (layers "F.Cu"))
 (pad "" smd rect (at 0 0) (size 0.3 0.3) (layers "F.Paste")))'''
CAP = '(footprint "C" (pad "1" smd rect (at -0.8 0) (size 0.9 0.95)) (pad "2" smd rect (at 0.8 0) (size 0.9 0.95)))'
NET = '''<export><components>
<comp ref="Q1"><value>AO3400A</value><footprint>hw:SOT</footprint></comp>
<comp ref="Q2"><value>AO3400A</value><footprint>hw:SOT</footprint></comp>
<comp ref="C1"><value>100nF</value><footprint>hw:C_0603_1608Metric</footprint></comp>
<comp ref="C2"><value>N.C(1uF)</value><footprint>hw:C_0603_1608Metric</footprint></comp>
<comp ref="U1"><value>NOFILE</value><footprint>hw:Nope</footprint></comp>
<comp ref="U2"><value>TBD-ldo</value><footprint></footprint></comp>
</components></export>'''
DS_PADS = [{"name": 1, "x": 0, "y": 0, "w": 0.8, "h": 0.8}, {"name": 2, "x": 0, "y": 1.9, "w": 0.8, "h": 0.8},
           {"name": 3, "x": 1.9, "y": 0.95, "w": 0.9, "h": 0.8}]


class T(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.base = Path(self._t.name)
        self.k = self.base / "02-PCB/04-Project/p"
        lib = self.k / "lib.pretty"
        lib.mkdir(parents=True)
        (lib / "SOT.kicad_mod").write_text(MOD, encoding="utf-8")
        (lib / "C_0603_1608Metric.kicad_mod").write_text(CAP, encoding="utf-8")
        (self.k / "fp-lib-table").write_text('(fp_lib_table (lib (name "hw")(type "KiCad")(uri "${KIPRJMOD}/lib.pretty")))', encoding="utf-8")
        (self.base / "02-PCB/05-Datasheet/AO3400A").mkdir(parents=True)
        (self.base / "02-PCB/05-Datasheet/AO3400A/a.pdf").write_bytes(b"")
        (self.base / DS).write_bytes(b"")
        self.net = self.base / "netlist.xml"
        self.net.write_text(NET, encoding="utf-8")
        self.t = self.base / "02-PCB/_temp/R-2"
        self.sha = hashlib.sha256((lib / "SOT.kicad_mod").read_bytes()).hexdigest()

    def groups(self, passives=({"value": "100nF", "size": "0603"}, {"value": "1uF", "size": "0402"})):
        return {g["mpn"]: g for g in sch_fp.groups(self.net, self.base, self.k, passives, skip=self.t)}

    def test_groups(self):
        g = self.groups()
        q = g["AO3400A"]
        self.assertEqual((q["cls"], q["refs"], q["pads"], q["sha256"]), ("datasheet", ["Q1", "Q2"], 3, self.sha))  # 이름 없는 패드는 뺀다
        self.assertEqual(q["pdfs"], ["02-PCB/05-Datasheet/AO3400A/a.pdf"])
        self.assertEqual((g["100nF"]["cls"], g["100nF"]["size_ok"]), ("passive", True))
        self.assertEqual(g["N.C(1uF)"]["size_ok"], False)  # passives는 0402인데 풋프린트는 0603
        self.assertEqual((g["NOFILE"]["cls"], g["TBD-ldo"]["cls"]), ("missing", "skip"))

    def test_reuse_only_same_sha(self):
        item = {"id": "V9", "kind": "footprint", "result": "pass", "fp": {"mpn": "AO3400A", "footprint": "hw:SOT", "sha256": self.sha}}
        old = self.base / "02-PCB/_temp/R-1"
        old.mkdir(parents=True)
        (old / "sch_verdict.yaml").write_text(yaml.safe_dump({"req_id": "R-1", "items": [item]}), encoding="utf-8")
        self.assertEqual(self.groups()["AO3400A"]["reuse"]["req_id"], "R-1")
        (self.k / "lib.pretty/SOT.kicad_mod").write_text(MOD.replace("0.8 0.9", "0.8 1.0"), encoding="utf-8")
        self.assertNotIn("reuse", self.groups()["AO3400A"])  # 풋프린트 파일이 바뀌면 다시 읽는다

    def test_cmp_rotated_drawing_passes(self):  # Codex·도면이 90° 돌아간 좌표를 내도 방향을 맞춰 본다
        ours = sch_fp.read_pads(self.k / "lib.pretty/SOT.kicad_mod")
        r = sch_fp.cmp(ours, [sch_fp._rot(p, 90) for p in DS_PADS])
        self.assertEqual((r["verdict"], r["same"], r["rot"]), ("pass", 3, 270))

    def test_cmp_rules(self):
        ours = sch_fp.read_pads(self.k / "lib.pretty/SOT.kicad_mod")
        big = [{**p, "w": p["w"] - 0.2} for p in DS_PADS]      # 풋프린트가 더 크기만 함 → pass
        r = sch_fp.cmp(ours, big)
        self.assertEqual((r["verdict"], len(r["larger"])), ("pass", 3))
        small = [{**p, "h": p["h"] + 0.1} for p in DS_PADS]    # 풋프린트가 더 작음 → fail
        self.assertEqual(sch_fp.cmp(ours, small)["verdict"], "fail")
        moved = [dict(p) for p in DS_PADS]; moved[2]["x"] = 2.1  # 중심 0.05 초과 → fail
        r = sch_fp.cmp(ours, moved)
        self.assertEqual(r["verdict"], "fail"); self.assertTrue(r["moved"])
        edge = [dict(p) for p in DS_PADS]; edge[2]['x'] = 1.9 + (1.1 - 1.05) * 2  # 중심 차이가 정확히 0.05 → 넘지 않음
        self.assertEqual(sch_fp.cmp(ours, edge)['moved'], [])
        self.assertEqual(sch_fp.cmp(ours, DS_PADS[:2])["missing_in_ds"], ["3"])
        swapped = [{**p, "name": {1: 2, 2: 1}.get(p["name"], 3)} for p in DS_PADS]  # 핀 1 위치가 다름 → fail
        self.assertEqual(sch_fp.cmp(ours, swapped)["verdict"], "fail")
        ring = [dict(p) for p in ours]; ring[2].update(custom=True, x=5.0)  # custom 패드는 원점 맞춤·판정에서 뺀다
        r = sch_fp.cmp(ring, DS_PADS)
        self.assertEqual((r["verdict"], r["same"], r["moved"]), ("manual", 2, []))
        split = DS_PADS + [{**DS_PADS[2], "x": 2.5}]            # 같은 이름의 개수가 다르면 도구는 판정하지 않는다
        r = sch_fp.cmp(ours, split)
        self.assertEqual(r["verdict"], "manual"); self.assertIn("3:", r["manual"][0])

    def test_cli_list_req_cmp(self):
        def run(*a):
            return subprocess.run([sys.executable, str(SCRIPT), "fp", *a], capture_output=True, encoding="utf-8")
        fj = self.t / "fp/footprints.json"
        pv = self.base / "passives.yaml"
        pv.write_text('- {value: 100nF, size: "0603"}\n- {value: 1uF, size: "0603"}\n', encoding="utf-8")
        r = run("list", str(self.net), "--base", str(self.base), "--project-dir", str(self.k), "--passives", str(pv), "-o", str(fj))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(fj.read_text(encoding="utf-8"))["summary"]["datasheet"], 1)
        r = run("req", str(fj), "AO3400A", "--base", str(self.base), "--datasheet", "02-PCB/05-Datasheet/AO3400A/a.pdf", "--pages", "5,6")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        dims = yaml.safe_load((fj.parent / "AO3400A.dims.yaml").read_text(encoding="utf-8"))
        self.assertEqual(([p["p"] for p in dims["pads"]], dims["datasheet"]), ([5, 6, 5], "02-PCB/05-Datasheet/AO3400A/a.pdf"))
        self.assertEqual(run("req", str(fj), "AO3400A", "--base", str(self.base), "--datasheet", "none.pdf", "--pages", "1").returncode, 2)
        ds = fj.parent / "AO3400A.ds.yaml"
        ds.write_text(yaml.safe_dump({"pads": DS_PADS}), encoding="utf-8")
        self.assertEqual(run("cmp", str(fj.parent / "AO3400A.dims.yaml"), str(ds)).returncode, 0)
        ds.write_text(yaml.safe_dump({"pads": [{**p, "w": 2} for p in DS_PADS]}), encoding="utf-8")
        self.assertEqual(run("cmp", str(fj.parent / "AO3400A.dims.yaml"), str(ds)).returncode, 1)
        ds.write_text("pads: 1\n", encoding="utf-8")
        self.assertEqual(run("cmp", str(fj.parent / "AO3400A.dims.yaml"), str(ds)).returncode, 2)

    # ---- sch_verdict check ----
    def verdict(self, **kw):
        (self.base / "x.kicad_sch").write_bytes(b"x")
        (self.base / "fp.json").write_text("{}")
        v = good()
        v["items"].append({"id": "V002", "kind": "footprint", "target": "Q1, Q2 AO3400A", "expected": "e", "actual": "a", "result": "pass",
                           "basis": [{"doc": "PO-00001", "page": 5, "file": DS}], "files": ["fp.json"],
                           "fp": {"mpn": "AO3400A", "footprint": "hw:SOT", "sha256": self.sha}, **kw})
        v["summary"]["pass"] = 2
        return v

    def test_check_footprint_item(self):
        self.assertEqual(sv.check(self.verdict(), self.base), [])
        self.assertTrue(sv.check(self.verdict(basis=[]), self.base))            # 쪽 번호 없는 pass
        self.assertTrue(sv.check(self.verdict(files=[]), self.base))            # 대조 파일 없음
        self.assertTrue(sv.check(self.verdict(fp={"mpn": "AO3400A"}), self.base))
        self.assertTrue(sv.check(self.verdict(fp={"mpn": "AO3400A", "footprint": "hw:SOT", "sha256": "abc"}), self.base))
        self.assertTrue(sv.check(self.verdict(fp={"mpn": "AO3400A", "footprint": "hw:SOT", "sha256": ""}), self.base))  # 해시 없이 pass

    def test_check_fp_coverage(self):
        gs = list(self.groups().values())
        p = sv.check(self.verdict(), self.base, fp=gs)
        self.assertEqual(len(p), 2, p)  # NOFILE 항목 없음, 수동 소자 묶음 항목 없음
        v = self.verdict()
        v["items"] += [
            {"id": "V003", "kind": "footprint", "target": "U1", "expected": "e", "actual": "파일 없음", "result": "fail", "files": ["fp.json"],
             "fp": {"mpn": "NOFILE", "footprint": "hw:Nope", "sha256": ""}},
            {"id": "V004", "kind": "footprint", "target": "수동 소자", "expected": "e", "actual": "a", "result": "fail", "files": ["fp.json"]}]
        v["summary"], v["verdict"] = {"pass": 2, "fail": 2, "unknown": 0}, "fail"
        self.assertEqual(sv.check(v, self.base, fp=gs), [])
        v["items"][3]["result"] = "pass"; v["summary"] = {"pass": 3, "fail": 1, "unknown": 0}
        self.assertTrue(any("크기" in x for x in sv.check(v, self.base, fp=gs)))  # 크기 불일치인데 pass
        v["items"][1]["fp"]["sha256"] = "b" * 64
        self.assertTrue(any("sha256" in x for x in sv.check(v, self.base, fp=gs)))  # 바뀐 풋프린트에 옛 판정


if __name__ == "__main__":
    unittest.main()
