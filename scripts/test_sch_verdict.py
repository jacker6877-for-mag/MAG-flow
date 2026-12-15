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


def good():
    h = {"x.kicad_sch": "a" * 64}
    return {
        "req_id": "R-1", "root": "x.kicad_sch", "scope": "all", "nets": [],
        "hashes": {"before": dict(h), "after": dict(h)},
        "items": [{
            "id": "V001", "block": "b", "kind": "calc", "target": "R11", "expected": "e", "actual": "a",
            "result": "pass", "basis": [{"doc": "SLUSF65B", "page": 12, "file": "ds/a.pdf"}],
            "files": [], "note": "", "need": "",
        }],
        "summary": {"pass": 1, "fail": 0, "unknown": 0}, "verdict": "pass",
    }


class T(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.base = Path(self._t.name)
        (self.base / "ds").mkdir()
        (self.base / "ds/a.pdf").write_bytes(b"")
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
        v = good(); v["items"][0]["basis"][0]["file"] = "ds/none.pdf"
        self.assertTrue(sv.check(v, self.base))

    def test_unknown_needs_need(self):
        v = good(); self.item(v, result="unknown", need="")
        v["summary"] = {"pass": 0, "fail": 0, "unknown": 1}; v["verdict"] = "fail"
        self.assertTrue(sv.check(v, self.base))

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

    def test_spice_needs_files(self):
        v = good(); self.item(v, kind="spice", basis=[], files=[])
        self.assertTrue(sv.check(v, self.base))
        self.item(v, files=["none.cir"])
        self.assertTrue(sv.check(v, self.base))
        self.item(v, files=["sch_check.json"])
        self.assertEqual(sv.check(v, self.base), [])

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


if __name__ == "__main__":
    unittest.main()
