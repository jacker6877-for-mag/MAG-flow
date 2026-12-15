"""ds_ref.py 시험: python -m unittest scripts.test_ds_ref"""
import copy
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import ds_ref

SCRIPT = Path(__file__).with_name("ds_ref.py")
MPN = "X1"


def ext():
    def r(i, **kw):
        d = {"id": i, "table": "electrical", "param": "p", "symbol": "S", "conditions": "c",
             "min": None, "typ": None, "max": None, "unit": "V", "page": 6}
        d.update(kw)
        return d
    return {"mpn": MPN, "datasheet": {"doc": "D", "rev": "C", "file": "d.pdf"},
            "rows": [r("vdo", max=238.0, unit="mV"), r("vout_nom", typ=3.3)]}


def ref(sha="0" * 64):
    return {
        "mpn": MPN,
        "documents": [{"id": "ds", "kind": "datasheet", "title": "T", "file": "d.pdf", "sha256": sha,
                       "url": "http://x", "retrieved": "2026-12-15"}],
        "searched": "응용 노트 없음",
        "typical": [{"id": "fig", "doc": "ds", "figure": "Figure 1", "page": 1, "conditions": "c",
                     "parts": [{"name": "CIN", "role": "입력", "value": 1, "unit": "uF", "required": True,
                                "quote": "input capacitor of 1"}],
                     "pins": [{"pin": "EN", "connect": "VIN", "quote": "EN to VIN", "page": 1}]}],
        "guidelines": [{"id": "cout_min", "class": "rail", "text": "출력 캐패시터", "param": "COUT", "min": 0.47,
                        "unit": "uF", "source": {"doc": "ds", "page": 1,
                                                 "quote": "minimum effective capacitance of 0.47"}}],
    }


def write(d, name, data):
    Path(d, name).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def make_pdf(path, text="Minimum effective capacitance of 0.47 uF. input capacitor of 1 uF. EN to VIN"):
    import pymupdf as fitz
    doc = fitz.open()
    doc.new_page().insert_text((50, 100), text)
    doc.save(str(path))
    doc.close()


def calc_doc(**kw):
    c = {"id": "dro", "part": "U3", "mpn": MPN, "class": "rail", "basis": "R4", "what": "여유",
         "names": {"VDO": {"mpn": MPN, "row": "vdo", "col": "max", "scale": 0.001},
                   "VIN_MIN": {"value": 3.6, "source": "회로도"},
                   "VOUT": {"mpn": MPN, "row": "vout_nom", "col": "typ"}},
         "expr": "VIN_MIN - VOUT", "compare": "ge", "limit": "VDO", "value": 0.3, "limit_value": 0.238,
         "verdict": "pass"}
    c.update(kw)
    return {"project": "p", "sheet": "Power", "checks": [c]}


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.root = self.tmp / "ds"
        self.d = self.root / MPN
        self.d.mkdir(parents=True)
        write(self.d, "extract.yaml", ext())
        write(self.d, "ref.yaml", ref())

    def lint_ref(self, mut, **kw):
        r = ref()
        mut(r)
        write(self.d, "ref.yaml", r)
        return ds_ref.lint(self.d, **kw)

    def has(self, problems, text):
        self.assertTrue(any(text in p for p in problems), problems)

    def calc(self, doc):
        p = self.tmp / "calc.yaml"
        p.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
        return ds_ref.calc(p, self.root)


class LintTest(Base):
    def test_lint_ok_and_required(self):
        self.assertEqual(ds_ref.lint(self.d), [])
        self.has(self.lint_ref(lambda r: r.pop("searched")), "searched")
        self.has(self.lint_ref(lambda r: r["documents"][0].update(kind="app_note")), "datasheet 문서가 없음")
        self.has(self.lint_ref(lambda r: r.update(typical=[])), "typical_none")
        self.assertEqual(self.lint_ref(lambda r: r.update(typical=[], typical_none="없음")), [])
        self.has(self.lint_ref(lambda r: r["guidelines"][0].update({"class": "x"})), "class")
        self.has(self.lint_ref(lambda r: r["guidelines"][0]["source"].update(quote="a" * 81)), "80자")
        self.has(self.lint_ref(lambda r: r["guidelines"].append(copy.deepcopy(r["guidelines"][0]))), "id 중복")
        self.has(self.lint_ref(lambda r: r["guidelines"][0]["source"].update(doc="nope")), "documents에 없음")
        self.has(self.lint_ref(lambda r: r["typical"][0]["parts"][0].update(required="yes")), "required")
        self.has(self.lint_ref(lambda r: r["documents"][0].update(retrieved="12/15")), "retrieved")

    def test_lint_number_boundary(self):
        g = lambda r: r["guidelines"][0]["source"].update(quote="minimum effective capacitance of 10.47")
        self.has(self.lint_ref(g), "수치가 quote에 없음")
        self.has(self.lint_ref(lambda r: r["typical"][0]["parts"][0].update(quote="input capacitor of 10")),
                 "수치가 quote에 없음")
        self.has(self.lint_ref(lambda r: r["guidelines"][0]["source"].update(quote="minimum effective capacitance")),
                 "수치가 quote에 없음")

    def test_lint_pdf_quote(self):
        pdf = self.tmp / "d.pdf"
        make_pdf(pdf)
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        pdfs = {"ds": pdf}
        self.assertEqual(self.lint_ref(lambda r: r["documents"][0].update(sha256=sha), pdfs=pdfs), [])
        self.assertEqual(self.lint_ref(
            lambda r: (r["documents"][0].update(sha256=sha),
                       r["guidelines"][0]["source"].update(quote="Minimum  effective capacitance of 0.47")),
            pdfs=pdfs), [])

        def mut(**kw):
            def f(r):
                r["documents"][0]["sha256"] = sha
                r["guidelines"][0]["source"].update(**kw)
            return f
        self.has(self.lint_ref(mut(page=2), pdfs=pdfs), "읽을 수 없음")
        self.has(self.lint_ref(mut(quote="made up requirement"), pdfs=pdfs), "quote가")
        self.has(self.lint_ref(mut(quote="minimum effective capacitance of"), pdfs=pdfs), "수치가 quote에 없음")
        self.has(self.lint_ref(lambda r: None, pdfs=pdfs), "sha256")
        st = {}
        self.assertEqual(self.lint_ref(lambda r: None, stats=st), [])
        self.assertEqual(st["unverified"], 3)  # 부품 1, 핀 1, 지침 1
        st = {}
        ds_ref.lint(self.d, pdfs=pdfs, stats=st)
        self.assertEqual(st["unverified"], 0)


class CalcTest(Base):
    def test_calc_recompute(self):
        r = self.calc(calc_doc())
        self.assertEqual(r["problems"], [])
        i = r["items"][0]
        self.assertAlmostEqual(i["value"], 0.3)
        self.assertAlmostEqual(i["limit_value"], 0.238)
        self.assertAlmostEqual(i["margin"], 0.062)
        self.assertEqual(i["verdict"], "pass")
        self.has(self.calc(calc_doc(value=0.5))["problems"], "value")
        d = calc_doc()
        d["checks"][0]["names"]["VIN_MIN"]["value"] = 3.5
        self.has(self.calc(d)["problems"], "violation")
        d = calc_doc()
        d["checks"][0]["names"]["VDO"]["row"] = "nope"
        self.has(self.calc(d)["problems"], "VDO")
        d = calc_doc()
        d["checks"][0]["names"]["VIN_MIN"].pop("source")
        self.has(self.calc(d)["problems"], "source")
        self.has(self.calc(calc_doc(expr="__import__('os')"))["problems"], "식")

    def test_calc_typ_flag(self):
        self.assertEqual(self.calc(calc_doc())["summary"]["typ"], 1)
        d = calc_doc()
        d["checks"][0]["names"]["VOUT"]["col"] = "max"
        d["checks"][0]["names"]["VOUT"]["row"] = "vdo"
        self.assertEqual(self.calc(d)["summary"]["typ"], 0)

    def test_calc_ref_items(self):
        def item(**kw):
            c = {"id": "g", "part": "U3", "mpn": MPN, "class": "rail", "basis": "R3", "what": "w",
                 "ref": {"mpn": MPN, "guideline": "cout_min"}, "observed": "o", "observed_source": "s",
                 "verdict": "pass"}
            c.update(kw)
            return {"checks": [c]}
        self.assertEqual(self.calc(item())["problems"], [])
        self.has(self.calc(item(ref={"mpn": MPN, "guideline": "zzz"}))["problems"], "guideline")
        r2 = dict(basis="R2", ref={"mpn": MPN, "typical": "fig", "part": "CIN"}, same=False)
        self.has(self.calc(item(**r2))["problems"], "note")
        self.assertEqual(self.calc(item(note="사유", **r2))["problems"], [])
        self.has(self.calc(item(basis="R1", ref={"mpn": MPN, "row": "zz"}))["problems"], "줄")
        self.has(self.calc(item(verdict="no_basis", ref=None))["problems"], "note")
        self.has(self.calc(item(observed_source=""))["problems"], "observed_source")
        self.has(self.calc(item(basis="R5", ref=None))["problems"], "R5")
        self.assertEqual(self.calc(item(basis="R5", ref=None, note="참고 설계 문서 X"))["problems"], [])
        r2.pop("same")
        self.has(self.calc(item(note="사유", **r2))["problems"], "same")
        self.has(self.calc(item(note="사유", **{**r2, "same": "false"}))["problems"], "same")

    def test_calc_scale(self):
        for sc in (0, True, "x"):
            d = calc_doc(limit_value=0.0)
            d["checks"][0]["names"]["VDO"]["scale"] = sc
            self.has(self.calc(d)["problems"], "scale")


class CliTest(Base):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, a)], capture_output=True, text=True,
                              encoding="utf-8")

    def test_cli_exit_codes(self):
        d = calc_doc()
        d["checks"][0]["names"]["VIN_MIN"]["value"] = 3.5
        d["checks"][0].update(verdict="violation", value=0.2)
        d["checks"].append({"id": "nb", "part": "U3", "class": "startup", "basis": "R3", "what": "w",
                            "verdict": "no_basis", "note": "요구 없음"})
        p = self.tmp / "calc.yaml"
        p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
        r = self.run_cli("calc", p, "--ds", self.root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("통과 0, 위반 1, 근거 없음 1, 전형값 사용 1", r.stdout)
        d["checks"][0]["value"] = 9.0
        p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
        self.assertEqual(self.run_cli("calc", p, "--ds", self.root).returncode, 1)
        self.assertEqual(self.run_cli("calc", self.tmp / "none.yaml", "--ds", self.root).returncode, 2)
        self.assertEqual(self.run_cli("lint", self.d).returncode, 0)
        self.assertEqual(self.run_cli("lint", self.tmp / "none").returncode, 2)


if __name__ == "__main__":
    unittest.main()
