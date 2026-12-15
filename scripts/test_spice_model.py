"""spice_model.py 시험: python -m unittest scripts.test_spice_model"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import spice_model as sm

SCRIPT = Path(__file__).with_name("spice_model.py")
LIB = ".subckt X_DS IN GND EN OUT params: VOUT_NOM=3.3 VOUT_ACC=0 RDO=0.43\n.ends\n"


def row(i, **kw):
    r = {"id": i, "table": "electrical", "param": "p", "symbol": "S", "conditions": "c",
         "min": None, "typ": None, "max": None, "unit": "V", "page": 6}
    r.update(kw)
    return r


def good_extract():
    return {
        "mpn": "X", "datasheet": {"doc": "D", "rev": "C", "file": "d.pdf"},
        "rows": [row("vout_nom", typ=3.3), row("vout_acc", min=-1.5, max=1.5, unit="%"), row("vdo_500", min=None, typ=215, max=325, unit="mV")],
        "curves": [{"id": "vdo_vs_iout", "figure": "F", "page": 9, "x": {"name": "I", "unit": "mA"},
                    "y": {"name": "V", "unit": "mV"}, "conditions": "c", "points": [[100, 45], [500, 215]]}],
    }


def good_model():
    return {
        "mpn": "X", "subckt": "X_DS", "file": "model.lib",
        "pins": [{"name": n, "number": i} for i, n in enumerate(["IN", "GND", "EN", "OUT"], 1)],
        "params": {
            "VOUT_NOM": {"rows": ["vout_nom"], "typ": 3.3, "unit": "V"},
            "VOUT_ACC": {"rows": ["vout_acc"], "min": -1.5, "max": 1.5, "unit": "%"},
            "RDO": {"rows": ["vdo_500"], "derive": "VDO(500mA)/0.5A", "min": None, "typ": 0.43, "max": 0.65, "unit": "ohm"},
        },
        "spiceinit": "", "limits": ["x"], "check": None,
    }


def make(tmp, extract=None, model=None, lib=LIB):
    """정상 모델을 tmp에 쓴다. extract·model은 고칠 함수 또는 통째로 바꿀 값, lib=None이면 model.lib를 만들지 않는다."""
    d = Path(tmp)
    e, m = good_extract(), good_model()
    for name, base, fix in (("extract", e, extract), ("model", m, model)):
        if callable(fix):
            fix(base)
        elif fix is not None:
            base = fix
        (d / f"{name}.yaml").write_text(yaml.safe_dump(base, allow_unicode=True), encoding="utf-8")
    if lib is not None:
        (d / "model.lib").write_text(lib, encoding="utf-8")
    return d


class LintTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = self._t.name
        self.addCleanup(self._t.cleanup)

    def lint(self, **kw):
        return sm.lint(make(self.tmp, **kw))

    def test_lint_good(self):
        self.assertEqual(self.lint(), [])

    def test_param_value_differs_from_row(self):
        p = self.lint(model=lambda m: m["params"]["VOUT_NOM"].update(typ=3.31))
        self.assertEqual(len(p), 1)
        self.assertIn("VOUT_NOM", p[0])
        self.assertIn("vout_nom", p[0])

    def test_param_row_missing(self):
        self.assertTrue(self.lint(model=lambda m: m["params"]["VOUT_NOM"].update(rows=["nope"])))

    def test_param_without_rows(self):
        self.assertTrue(self.lint(model=lambda m: m["params"]["VOUT_NOM"].update(rows=[])))

    def test_derive_allows_different_value(self):
        self.assertEqual(self.lint(model=lambda m: m["params"]["RDO"].update(typ=9.9)), [])
        self.assertTrue(self.lint(model=lambda m: m["params"]["RDO"].update(derive="")))

    def test_row_without_page(self):
        for pg in (0, None, "6"):
            with self.subTest(page=pg):
                self.assertTrue(self.lint(extract=lambda e: e["rows"][0].update(page=pg)))

    def test_row_all_null(self):
        self.assertTrue(self.lint(extract=lambda e: e["rows"][0].update(min=None, typ=None, max=None)))

    def test_subckt_param_mismatch(self):
        self.assertTrue(self.lint(lib=LIB.replace(" RDO=0.43", "")))
        self.assertTrue(self.lint(lib=LIB.replace("RDO=0.43", "RDO=0.43 EXTRA=1")))

    def test_pin_count_mismatch(self):
        self.assertTrue(self.lint(model=lambda m: m["pins"].pop()))

    def test_missing_files(self):
        p = self.lint(lib=None)
        self.assertTrue(any("model.lib" in x for x in p))

    def test_malformed_shapes(self):
        def bad_rows(e): e["rows"] = "x"
        def bad_params(m): m["params"] = []
        def bad_row_item(e): e["rows"] = ["x"]
        for kw in ({"extract": bad_rows}, {"model": bad_params}, {"extract": bad_row_item}, {"model": ["x"]}):
            with self.subTest(kw=list(kw)):
                self.assertTrue(self.lint(**kw))

    def test_cli_exit_codes(self):
        def run(d):
            return subprocess.run([sys.executable, str(SCRIPT), "lint", str(d)], capture_output=True, text=True, encoding="utf-8")
        d = make(self.tmp)
        self.assertEqual(run(d).returncode, 0)
        self.assertIn("정상", run(d).stdout)
        make(self.tmp, lib=LIB.replace(" RDO=0.43", ""))
        self.assertEqual(run(d).returncode, 1)
        self.assertEqual(run(Path(self.tmp) / "없음").returncode, 2)


if __name__ == "__main__":
    unittest.main()
