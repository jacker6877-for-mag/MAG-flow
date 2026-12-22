"""sch_verdict.py 시험: python -m unittest scripts.test_sch_verdict"""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import sch_verdict as sv

SCRIPT = Path(__file__).with_name("sch_verdict.py")
DS = "02-PCB/05-Datasheet/a.pdf"


def good():
    h = {"x.kicad_sch": "a" * 64}
    return {
        "req_id": "R-1", "root": "x.kicad_sch", "scope": "all", "nets": [],
        "hashes": {"before": dict(h), "after": dict(h)},
        "items": [{
            "id": "V001", "block": "b", "kind": "calc", "target": "R11", "expected": "e", "actual": "a",
            "result": "pass", "basis": [{"doc": "SLUSF65B", "page": 12, "file": DS}],
            "files": [], "note": "", "need": "",
        }],
        "summary": {"pass": 1, "fail": 0, "unknown": 0}, "verdict": "pass",
    }


class T(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.base = Path(self._t.name)
        (self.base / "02-PCB/05-Datasheet").mkdir(parents=True)
        (self.base / DS).write_bytes(b"")
        (self.base / "notes.txt").write_text("x")
        (self.base / "sch_check.json").write_text("{}")
        (self.base / "x.kicad_sch").write_bytes(b"x")

    def item(self, v, **kw):
        v["items"][0].update(kw)

    def test_good(self):
        self.assertEqual(sv.check(good(), self.base), [])

    def test_pass_without_basis(self):
        v = good(); self.item(v, basis=[])
        p = sv.check(v, self.base)
        self.assertEqual(len(p), 1)
        self.assertIn("V001", p[0]); self.assertIn("basis", p[0])

    def test_basis_without_page(self):
        v = good(); del v["items"][0]["basis"][0]["page"]
        self.assertTrue(sv.check(v, self.base))
        v = good(); v["items"][0]["basis"][0]["page"] = ""
        self.assertTrue(sv.check(v, self.base))
        v = good(); v["items"][0]["basis"][0]["page"] = "7, 12"
        self.assertEqual(sv.check(v, self.base), [])

    def test_basis_file_missing(self):
        v = good(); v["items"][0]["basis"][0]["file"] = "02-PCB/05-Datasheet/none.pdf"
        self.assertTrue(sv.check(v, self.base))

    def test_unknown_needs_need(self):
        v = good(); self.item(v, result="unknown", need="")
        v["summary"] = {"pass": 0, "fail": 0, "unknown": 1}; v["verdict"] = "fail"
        self.assertEqual(sv.check(v, self.base), ["V001: result가 unknown인데 need(필요한 자료)가 비었음"])

    def test_unknown_cannot_pass(self):
        v = good(); self.item(v, result="unknown", need="배터리 데이터시트")
        v["summary"] = {"pass": 0, "fail": 0, "unknown": 1}
        self.assertTrue(sv.check(v, self.base))
        v["verdict"] = "fail"
        self.assertEqual(sv.check(v, self.base), [])

    def test_summary_mismatch(self):
        v = good(); v["summary"]["pass"] = 2
        self.assertTrue(sv.check(v, self.base))

    def test_hash_changed(self):
        v = good(); v["hashes"]["after"]["x.kicad_sch"] = "b" * 64
        self.assertTrue(any("x.kicad_sch" in s for s in sv.check(v, self.base)))

    def test_hash_vs_disk(self):
        v = good(); h = sv.hashes(self.base)
        v["hashes"] = {"before": h, "after": dict(h)}
        self.assertEqual(sv.check(v, self.base, project_dir=self.base), [])
        (self.base / "x.kicad_sch").write_bytes(b"changed")
        self.assertTrue(sv.check(v, self.base, project_dir=self.base))

    def add(self, v, **kw):
        """두 번째 항목(pass)을 붙인다."""
        it = copy.deepcopy(v["items"][0]); it.update(id="V002", **kw)
        v["items"].append(it); v["summary"]["pass"] += 1
        return it

    def test_spice_needs_files(self):
        v = good(); self.add(v, kind="spice", files=[])
        self.assertTrue(sv.check(v, self.base))
        v["items"][1]["files"] = ["none.cir"]
        self.assertTrue(sv.check(v, self.base))
        v["items"][1]["files"] = ["sch_check.json"]
        self.assertEqual(sv.check(v, self.base), [])

    def test_spice_pass_needs_basis(self):  # F1c: 기대값의 데이터시트 출처
        v = good(); self.add(v, kind="spice", basis=[], files=["sch_check.json"])
        p = sv.check(v, self.base)
        self.assertEqual(len(p), 1); self.assertIn("V002", p[0]); self.assertIn("basis", p[0])

    def test_basis_file_must_be_datasheet_pdf(self):  # F1a
        for f in ("notes.txt", "sch_check.json"):
            v = good(); v["items"][0]["basis"][0]["file"] = f
            self.assertTrue(sv.check(v, self.base), f)
        (self.base / "02-PCB/05-Datasheet/n.txt").write_text("x")
        (self.base / "02-PCB/05-Datasheet/B.PDF").write_bytes(b"")
        v = good(); v["items"][0]["basis"][0]["file"] = "02-PCB/05-Datasheet/n.txt"
        self.assertTrue(sv.check(v, self.base))
        v = good(); v["items"][0]["basis"][0]["file"] = "02-PCB/05-Datasheet/B.PDF"
        self.assertEqual(sv.check(v, self.base), [])
        v = good(); v["items"][0]["basis"][0]["file"] = "02-PCB/05-Datasheet/../" + "x.kicad_sch"
        self.assertTrue(sv.check(v, self.base))

    def test_page_format(self):  # F1b
        for pg in ("see table", "?", "p.7", "0", "7, 0", 0, -1, True, 1.5, "-", ", "):
            v = good(); v["items"][0]["basis"][0]["page"] = pg
            self.assertTrue(sv.check(v, self.base), repr(pg))
        for pg in (1, 12, "12", "7, 12", "12-13", " 3 "):
            v = good(); v["items"][0]["basis"][0]["page"] = pg
            self.assertEqual(sv.check(v, self.base), [], repr(pg))

    def test_probe_no_evidence(self):  # 리뷰 탐침: 근거 없는 pass
        v = good(); self.item(v, kind="erc", basis=[], files=["sch_check.json"])
        self.assertIn("verdict가 pass인데 데이터시트 근거 항목(typical·rating·calc pass)이 없음", sv.check(v, self.base))
        v = good(); v["items"][0]["basis"] = [{"doc": "?", "page": "see table", "file": "notes.txt"}]
        self.assertTrue(sv.check(v, self.base))

    def test_pass_needs_datasheet_item(self):  # F1d
        v = good(); self.item(v, kind="pin")
        self.assertTrue(sv.check(v, self.base))
        for k in ("typical", "rating", "calc"):
            v = good(); self.item(v, kind=k)
            self.assertEqual(sv.check(v, self.base), [], k)

    def test_blocks_coverage(self):  # F1e
        v = good()
        self.assertEqual(sv.check(v, self.base, blocks=["b"]), [])
        p = sv.check(v, self.base, blocks=["b", "c"])
        self.assertEqual(len(p), 1); self.assertIn("c", p[0])
        self.add(v, block="c", kind="erc", files=["sch_check.json"])
        self.assertTrue(sv.check(v, self.base, blocks=["b", "c"]))
        v["items"][1].update(kind="rating", result="unknown", need="x")
        v["summary"] = {"pass": 1, "fail": 0, "unknown": 1}; v["verdict"] = "fail"
        self.assertEqual(sv.check(v, self.base, blocks=["b", "c"]), [])  # 결과는 무엇이든

    def test_scope_arg(self):  # F1f
        v = good()
        self.assertEqual(sv.check(v, self.base, scope="all"), [])
        self.assertTrue(sv.check(v, self.base, scope="nets"))

    def test_sent_hashes(self):  # F2
        v = good()
        self.assertEqual(sv.check(v, self.base, sent={"x.kicad_sch": "a" * 64}), [])
        p = sv.check(v, self.base, sent={"x.kicad_sch": "b" * 64})
        self.assertEqual(p, ["보낸 해시와 hashes.before가 다름: x.kicad_sch"])
        self.assertTrue(sv.check(v, self.base, sent={"x.kicad_sch": "a" * 64, "y.kicad_sch": "a" * 64}))

    def test_numeric_expected_actual(self):  # F5
        v = good(); self.item(v, expected=3.3, actual=330)
        self.assertEqual(sv.check(v, self.base), [])
        v = good(); self.item(v, expected=True)
        self.assertTrue(sv.check(v, self.base))

    def test_mixed_hash_keys_never_raise(self):
        v = good(); v["hashes"] = {"before": {1: "a" * 64, "x": "a" * 64}, "after": {"x": "a" * 64}}
        self.assertTrue(sv.check(v, self.base, project_dir=self.base, sent={2: "a" * 64}))

    def test_scope_nets_needs_nets(self):
        v = good(); v["scope"] = "nets"
        self.assertTrue(sv.check(v, self.base))
        v["nets"] = ["VBUS"]
        self.assertEqual(sv.check(v, self.base), [])

    def test_hashes_crlf(self):
        (self.base / "x.kicad_sch").write_bytes(b"a\r\nb")
        self.assertEqual(sv.hashes(self.base), {"x.kicad_sch": hashlib.sha256(b"a\r\nb").hexdigest()})

    def test_malformed_shapes_reported(self):
        v = good(); v["items"] = "x"
        self.assertTrue(sv.check(v, self.base))
        v = good(); v["items"] = ["x"]
        self.assertTrue(sv.check(v, self.base))
        v = good(); v["items"][0]["basis"] = "x"
        self.assertTrue(sv.check(v, self.base))
        v = good(); del v["hashes"]["before"]
        self.assertTrue(sv.check(v, self.base))

    def test_basis_path_outside_base(self):
        out = self.base.parent / (self.base.name + "_out.pdf")
        out.write_bytes(b"")
        self.addCleanup(out.unlink)
        for f in (str(out), "../" + out.name):
            v = good(); v["items"][0]["basis"][0]["file"] = f
            self.assertTrue(sv.check(v, self.base), f)
            v = good(); self.item(v, kind="spice", basis=[], files=[f])
            self.assertTrue(sv.check(v, self.base), f)

    def test_empty_or_bad_hashes(self):
        for h in ({"before": {}, "after": {}}, {"before": {"x": None}, "after": {"x": None}},
                  {"before": {"x": "zz"}, "after": {"x": "zz"}}):
            v = good(); v["hashes"] = h
            self.assertTrue(sv.check(v, self.base), h)

    def test_hash_cli_bad_dir(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "hash", str(self.base / "nope")], capture_output=True)
        self.assertEqual(r.returncode, 2)

    def test_cli_exit_codes(self):
        def run(*a):
            return subprocess.run([sys.executable, str(SCRIPT), *a], capture_output=True).returncode
        ok, bad = self.base / "ok.yaml", self.base / "bad.yaml"
        ok.write_text(yaml.safe_dump(good()), encoding="utf-8")
        v = good(); self.item(v, basis=[])
        bad.write_text(yaml.safe_dump(v), encoding="utf-8")
        self.assertEqual(run("check", str(ok), "--base", str(self.base)), 0)
        self.assertEqual(run("check", str(bad), "--base", str(self.base)), 1)
        self.assertEqual(run("check", str(self.base / "none.yaml"), "--base", str(self.base)), 2)
        self.assertEqual(run("hash", str(self.base)), 0)

    def test_pins_one_item_per_net(self):
        def v(nets, scope="all"):
            d = good(); d["scope"] = scope; d["nets"] = ["x"] if scope == "nets" else []
            for n, net in enumerate(nets):
                d["items"].append(dict(d["items"][0], id=f"P{n}", kind="pin", net=net))
            d["summary"]["pass"] = len(d["items"])
            return d
        self.assertEqual(sv.check(v(["A", "B"]), self.base, pins=["A", "B"]), [])
        self.assertEqual(sv.check(v([]), self.base), [])  # --pins 없으면 보지 않는다
        for nets, word in ((["A"], "없음"), (["A", "A", "B"], "2개"), (["A", "B", "C"], "'C'"), (["A", "B", None], "None")):
            p = sv.check(v(nets), self.base, pins=["A", "B"])
            self.assertEqual(len(p), 1, p); self.assertIn(word, p[0])
        self.assertEqual(sv.check(v(["A"], "nets"), self.base, pins=["A", "B"]), [])

    def test_rules_one_item_per_row(self):
        def v(kinds):
            d = good()
            for n, k in enumerate(kinds):
                d["items"].append(dict(d["items"][0], id=f"R{n}", kind=k, files=["sch_check.json"]))
            d["summary"]["pass"] = len(d["items"])
            return d
        rows = [{"rule": "ERC"}, {"rule": "SCH-S09"}, {"rule": "SCH-S09"}]
        self.assertEqual(sv.check(v(["erc", "rule", "rule"]), self.base, rules=rows), [])
        self.assertEqual(sv.check(v(["erc", "rule"]), self.base, rules=[]), [])  # 0줄이면 pass 항목 하나씩
        p = sv.check(v(["erc", "rule"]), self.base, rules=rows)  # 묶어 쓴 것
        self.assertEqual(len(p), 1, p); self.assertIn("rule 항목이 1개", p[0])
        p = sv.check(v(["erc", "erc", "rule", "rule"]), self.base, rules=rows)  # ERC 경고를 나눠 쓴 것
        self.assertEqual(len(p), 1, p); self.assertIn("erc 항목이 2개", p[0])

    def test_conds_each_has_item_or_na(self):
        def v(conds, na=None, scope="all"):
            d = good(); d["scope"] = scope; d["nets"] = ["x"] if scope == "nets" else []
            for n, c in enumerate(conds):
                d["items"].append(dict(d["items"][0], id=f"C{n}", cond=c))
            d["summary"]["pass"] = len(d["items"])
            if na is not None:
                d["conds_na"] = na
            return d
        ids = ["C01", "C02"]
        self.assertEqual(sv.check(v(["C01", "C01", "C02"]), self.base, conds=ids), [])  # 단위마다 여러 항목
        self.assertEqual(sv.check(v(["C01"], [{"id": "C02", "why": "배터리 없음"}]), self.base, conds=ids), [])
        self.assertEqual(sv.check(v([]), self.base), [])  # --conds 없으면 보지 않는다
        self.assertEqual(sv.check(v(["C01"], scope="nets"), self.base, conds=ids), [])
        for a, word in (((['C01'],), "C02: 항목"), ((["C01", "C02", "C99"],), "'C99'"),
                        ((["C01"], [{"id": "C02", "why": ""}]), "why"),
                        ((["C01", "C02"], [{"id": "C02", "why": "x"}]), "conds_na에도")):
            p = sv.check(v(*a), self.base, conds=ids)
            self.assertEqual(len(p), 1, p); self.assertIn(word, p[0])

    def test_conditions_file(self):
        c = yaml.safe_load((SCRIPT.parent.parent / "shared/contracts/sch_verify_conditions.yaml").read_text(encoding="utf-8"))["conditions"]
        self.assertEqual(len({x["id"] for x in c}), len(c))
        for x in c:
            self.assertTrue(all(x.get(k) for k in ("id", "name", "per", "kind", "check")), x)
            self.assertIn(x["kind"], sv.DS_KINDS)

    def test_cli_options(self):
        def run(*a):
            return subprocess.run([sys.executable, str(SCRIPT), *a], capture_output=True, encoding="utf-8")
        out = self.base / "sent.json"
        r = run("hash", str(self.base), "-o", str(out))
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        sent = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(sent, sv.hashes(self.base))
        v = good(); v["hashes"] = {"before": sent, "after": dict(sent)}
        ok = self.base / "ok.yaml"; ok.write_text(yaml.safe_dump(v), encoding="utf-8")
        blk = self.base / "blocks.yaml"
        blk.write_text(yaml.safe_dump({"blocks": [{"id": "b", "block": None}]}), encoding="utf-8")
        base = ("check", str(ok), "--base", str(self.base))
        self.assertEqual(run(*base, "--sent", str(out), "--scope", "all", "--blocks", str(blk)).returncode, 0)
        self.assertEqual(run(*base, "--scope", "nets").returncode, 1)
        blk.write_text(yaml.safe_dump({"blocks": [{"id": "b"}, {"id": "z"}]}), encoding="utf-8")
        self.assertEqual(run(*base, "--blocks", str(blk)).returncode, 1)
        out.write_text(json.dumps({"x.kicad_sch": "c" * 64}), encoding="utf-8")
        r = run(*base, "--sent", str(out))
        self.assertEqual(r.returncode, 1); self.assertIn("x.kicad_sch", r.stdout)
        self.assertEqual(run(*base, "--sent", str(self.base / "none.json")).returncode, 2)
        pc = self.base / "pin_candidates.yaml"
        pc.write_text(yaml.safe_dump({"nets": [{"net": "A", "pin": "4"}]}), encoding="utf-8")
        r = run(*base, "--pins", str(pc))
        self.assertEqual(r.returncode, 1); self.assertIn("핀 후보 넷 A", r.stdout)
        pc.write_text("nets: 1\n", encoding="utf-8")
        self.assertEqual(run(*base, "--pins", str(pc)).returncode, 2)
        rj = self.base / "sch_check.json"
        rj.write_text(json.dumps({"pass": True, "items": []}), encoding="utf-8")
        r = run(*base, "--rules", str(rj))
        self.assertEqual(r.returncode, 1); self.assertIn("erc 항목이 0개", r.stdout)
        rj.write_text("{}", encoding="utf-8")
        self.assertEqual(run(*base, "--rules", str(rj)).returncode, 2)
        cf = self.base / "conds.yaml"
        cf.write_text(yaml.safe_dump({"conditions": [{"id": "C01"}]}), encoding="utf-8")
        r = run(*base, "--conds", str(cf))
        self.assertEqual(r.returncode, 1); self.assertIn("검사 조건 C01", r.stdout)
        cf.write_text("conditions: 1\n", encoding="utf-8")
        self.assertEqual(run(*base, "--conds", str(cf)).returncode, 2)
        blk.write_text("blocks: 1\n", encoding="utf-8")
        self.assertEqual(run(*base, "--blocks", str(blk)).returncode, 2)


if __name__ == "__main__":
    unittest.main()
