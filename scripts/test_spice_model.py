"""spice_model.py 시험: python -m unittest scripts.test_spice_model"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import spice_model as sm

SCRIPT = Path(__file__).with_name("spice_model.py")
LIB = ".subckt X_DS IN GND EN OUT params: VOUT_NOM=3.3 VOUT_ACC=1.5 RDO=0.43\n.ends\n"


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
        p = self.lint(model=lambda m: m["params"]["VOUT_NOM"].update(typ=3.31), lib=LIB.replace("VOUT_NOM=3.3", "VOUT_NOM=3.31"))
        self.assertEqual(len(p), 1)
        self.assertIn("VOUT_NOM", p[0])
        self.assertIn("vout_nom", p[0])

    def test_param_row_missing(self):
        self.assertTrue(self.lint(model=lambda m: m["params"]["VOUT_NOM"].update(rows=["nope"])))

    def test_param_without_rows(self):
        self.assertTrue(self.lint(model=lambda m: m["params"]["VOUT_NOM"].update(rows=[])))

    def test_derive_allows_different_value(self):
        self.assertEqual(self.lint(model=lambda m: m["params"]["RDO"].update(typ=9.9), lib=LIB.replace("RDO=0.43", "RDO=9.9")), [])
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
        for kw, text in (({"extract": bad_rows}, "rows가 비었거나 목록이 아님"), ({"model": bad_params}, "params가 매핑이 아님"),
                         ({"extract": bad_row_item}, "rows[0]가 매핑이 아님"), ({"model": ["x"]}, "model.yaml 최상위가 매핑이 아님")):
            with self.subTest(text=text):
                self.assertTrue(any(text in x for x in self.lint(**kw)), text)

    def has(self, text, **kw):
        p = self.lint(**kw)
        self.assertTrue(any(text in x for x in p), (text, p))
        return p

    def test_non_string_row_ids(self):
        for bad in ([[1]], [{"a": 1}], [5]):
            with self.subTest(rows=bad):
                p = self.has("extract에 없는 id", model=lambda m: m["params"]["VOUT_NOM"].update(rows=bad))
                self.assertEqual(len(p), 1)

    def test_nan_inf(self):
        for v in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(v=v):
                self.has("숫자가 아님", extract=lambda e: e["rows"][0].update(typ=v))
                self.has("points", extract=lambda e: e["curves"][0].update(points=[[1, v], [2, 3]]))
                self.has("RDO.typ가 유한한 숫자가 아님", model=lambda m: m["params"]["RDO"].update(typ=v))

    def test_unreadable_lib_exit_2(self):
        d = make(self.tmp)
        (d / "model.lib").write_bytes(b"\xff\xfe\x00")
        self.assertTrue(any("model.lib를 읽을 수 없음" in x for x in sm.lint(d)))
        r = subprocess.run([sys.executable, str(SCRIPT), "lint", str(d)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)

    def test_yaml_syntax_error_exit_2(self):
        d = make(self.tmp)
        (d / "extract.yaml").write_text("a: [1, 2\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPT), "lint", str(d)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)

    def test_derive_not_string(self):
        self.has("비어 있지 않은 문자열", model=lambda m: m["params"]["RDO"].update(derive=123))

    def test_case_duplicate_params(self):
        self.has("대소문자만 다르게 중복", model=lambda m: m["params"].update(vout_nom=dict(m["params"]["VOUT_NOM"])))

    def test_comment_not_declaration(self):
        self.has("params에 rdo= 이 없음", lib=LIB.replace(" RDO=0.43", " ; RDO=0.43"))

    def test_subckt_default(self):
        self.has("VOUT_NOM의 기본값", lib=LIB.replace("VOUT_NOM=3.3", "VOUT_NOM=3.4"))
        self.has("VOUT_NOM의 기본값", lib=LIB.replace("VOUT_NOM=3.3", "VOUT_NOM={3.3}"))
        self.has("VOUT_NOM의 기본값", lib=LIB.replace("VOUT_NOM=3.3", "VOUT_NOM=3.3m"))

    def test_subckt_default_equals_min_when_typ_null(self):
        self.assertEqual(self.lint(lib=LIB.replace("VOUT_ACC=1.5", "VOUT_ACC=-1.5")), [])

    def test_file_must_be_model_lib(self):
        self.has("model.lib여야", model=lambda m: m.update(file="other.lib"))

    def test_limits_required(self):
        self.has("limits 키 없음", model=lambda m: m.pop("limits"))
        self.assertEqual(self.lint(model=lambda m: m.update(limits=[])), [])

    def test_row_shape_rules(self):
        self.has("table이", extract=lambda e: e["rows"][0].update(table="bogus"))
        self.has("unit이 비었음", extract=lambda e: e["rows"][0].update(unit=""))
        self.has("id 중복", extract=lambda e: e["rows"][1].update(id="vout_nom"))
        self.has("숫자가 아님", extract=lambda e: e["rows"][0].update(typ=True))
        self.has("mpn", model=lambda m: m.update(mpn="Y"))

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
