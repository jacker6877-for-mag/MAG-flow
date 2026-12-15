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
        "spiceinit": "", "limits": [{"id": "loop", "text": "루프 안정성 미공개"}], "check": None,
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

    def test_limits_ids(self):
        self.has("limits[0]", model=lambda m: m.update(limits=["x"]))
        self.has("limits id 중복", model=lambda m: m.update(limits=[{"id": "a", "text": "t"}, {"id": "a", "text": "u"}]))
        self.has("text", model=lambda m: m.update(limits=[{"id": "a", "text": " "}]))
        self.has("id", model=lambda m: m.update(limits=[{"id": 5, "text": "t"}]))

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


DECK = ".include {MODEL}\nV1 in 0 dc 5\nI1 out 0 dc {ILOAD}\nX1 in 0 in out X_DS {PARAMS}\n.control\nop\nprint vdo\n.endc\n.end\n"
VNOM_DECK = ".include {MODEL}\nV1 in 0 dc 5\nX1 in 0 in out X_DS {PARAMS}\n.control\nop\nprint vout\n.endc\n.end\n"


def good_checks():
    return {"excluded": [{"param": "VOUT_ACC", "corner": "min", "reason": "시험 고정물: 다루지 않음"},
                         {"param": "VOUT_ACC", "corner": "max", "reason": "시험 고정물: 다루지 않음"}],
            "checks": [
        {"id": "dropout", "class": "rail", "kind": "behavior", "deck": "checks/dropout.cir", "corner": {"RDO": "max"},
         "vars": {"ILOAD": 0.5}, "measure": "vdo", "expect": {"row": "vdo_500", "col": "typ"}, "scale": 0.001,
         "compare": "le", "band_pct": 5},
        {"id": "vnom", "class": "rail", "kind": "input", "deck": "checks/vnom.cir", "corner": "typ",
         "measure": "vout", "expect": {"row": "vout_nom", "col": "typ"}, "compare": "eq", "tol_pct": 1},
    ]}


def item(cid, cls, kind, measure, **kw):
    """vnom 틀(vout_nom typ 3.3 기대, eq 1%)을 쓰는 항목. RDO max 코너라 필수 항목도 채운다."""
    c = {"id": cid, "class": cls, "kind": kind, "deck": "checks/vnom.cir", "corner": {"RDO": "max"},
         "measure": measure, "expect": {"row": "vout_nom", "col": "typ"}, "compare": "eq", "tol_pct": 1}
    c.update(kw)
    return c


def make_checked(tmp, checks=None, **kw):
    """make()에 checks.yaml과 회로 틀 두 개를 더한다. checks는 고칠 함수 또는 통째로 바꿀 값."""
    d = make(tmp, **kw)
    c = good_checks()
    if callable(checks):
        checks(c)
    elif checks is not None:
        c = checks
    (d / "checks.yaml").write_text(yaml.safe_dump(c, allow_unicode=True), encoding="utf-8")
    (d / "checks").mkdir(exist_ok=True)
    (d / "checks" / "dropout.cir").write_text(DECK, encoding="utf-8")
    (d / "checks" / "vnom.cir").write_text(VNOM_DECK, encoding="utf-8")
    return d


def fake_run(values, calls=None):
    """가짜 spice_run.run. values는 {측정 이름: 값} 또는 deck 글을 받아 그것(또는 run 결과 dict)을 돌려주는 함수."""
    calls = [] if calls is None else calls

    def run(deck, out_dir, cmd=None, timeout=600):
        text = Path(deck).read_text(encoding="utf-8")
        calls.append(text)
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        v = values(text) if callable(values) else values
        if "ok" in v:
            return v
        return {"ok": True, "errors": [], "log": "".join(f"{k} = {x}\n" for k, x in v.items()), "outputs": []}
    run.calls = calls
    return run


OK_VALUES = {"vdo": 0.21, "vout": 3.3}


def st(d, classes=None, accept=()):
    return sm.status(d, classes, accept)["status"]


class CheckTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)
        self.addCleanup(self._t.cleanup)
        (self.tmp / "ds").mkdir()
        self.ds, self.work = self.tmp / "ds", self.tmp / "work"

    def check(self, values=OK_VALUES, **kw):
        d = make_checked(self.ds, **kw)
        run = fake_run(values)
        return d, sm.check(d, self.work, run=run), run

    def result(self, res, cid):
        return next(r for r in res["results"] if r["id"] == cid)

    def test_corner_pick(self):
        m = good_model()
        self.assertEqual(sm.corner(m, "max"), {"VOUT_NOM": 3.3, "VOUT_ACC": 1.5, "RDO": 0.65})
        self.assertEqual(sm.corner(m, {"RDO": "max", "VOUT_ACC": "min"}), {"VOUT_NOM": 3.3, "VOUT_ACC": -1.5, "RDO": 0.65})  # VOUT_NOM은 typ
        self.assertEqual(sm.corner(m, {"RDO": "min", "VOUT_ACC": "max"})["RDO"], 0.43)  # min이 null이면 typ
        for pick in ("typ", {"RDO": "max"}):  # VOUT_ACC는 typ가 없음
            with self.subTest(pick=pick), self.assertRaises(ValueError) as e:
                sm.corner(m, pick)
            self.assertIn("VOUT_ACC", str(e.exception))

    def test_check_pass_writes_record(self):
        d, res, _ = self.check(**self.ok_kw())
        self.assertTrue(res["ok"], res)
        self.assertEqual(st(d), "pass")
        rec = yaml.safe_load((d / "model.yaml").read_text(encoding="utf-8"))["check"]
        self.assertEqual(rec["result"], "pass")
        self.assertEqual(rec["excluded"], 2)
        self.assertEqual(rec["classes"], {"rail": {
            "status": "pass", "behavior": {"total": 1, "match": 1}, "input": {"total": 1, "match": 1},
            "ds_conflict": 0, "undefined_spec": 0, "known_limit": 0, "mismatch": 0, "error": 0, "limits": []}})
        self.assertEqual(res["classes"], rec["classes"])

    # 나머지 시험은 VOUT_ACC에 typ를 넣어 "typ" 코너가 되게 한다
    def ok_kw(self, **kw):
        base = {"model": lambda m: m["params"]["VOUT_ACC"].update(typ=0), "lib": LIB.replace("VOUT_ACC=1.5", "VOUT_ACC=0"),
                "extract": lambda e: e["rows"][1].update(typ=0)}
        base.update(kw)
        return base

    def test_check_mismatch(self):
        d, res, _ = self.check({"vdo": 0.3, "vout": 3.3}, **self.ok_kw())
        self.assertFalse(res["ok"])
        self.assertEqual(self.result(res, "dropout")["status"], "mismatch")
        self.assertEqual(st(d), "fail")

    def test_run_error_is_not_mismatch(self):
        err = {"ok": False, "errors": ["로그 오류: singular matrix"], "log": "vdo = 0.2\n", "outputs": []}
        d, res, _ = self.check(lambda t: err if "ILOAD" in t or "I1" in t else OK_VALUES, **self.ok_kw())
        r = self.result(res, "dropout")
        self.assertEqual(r["status"], "error")
        self.assertIn("singular matrix", str(r["detail"]))

    DC_FAIL_LOG = "Warning: source stepping failed\nNote: Transient op started\n vout = 1.65\n vdo = 0.2\n"

    def test_dc_convergence_failure_is_error(self):
        res_ok = {"ok": True, "errors": [], "log": self.DC_FAIL_LOG, "outputs": []}
        _, res, _ = self.check(lambda t: res_ok if "I1" in t else OK_VALUES, **self.ok_kw())
        self.assertFalse(res["ok"])
        r = self.result(res, "dropout")
        self.assertEqual(r["status"], "error")
        self.assertIn("DC 수렴 실패", r["detail"])
        self.assertIn("source stepping failed", r["detail"])

    def test_dc_fail_pattern_needs_line_head(self):
        logs = {"title": "Circuit: * transient op check\n vdo = 0.21\n",
                "gmin_only": "Warning: Dynamic gmin stepping failed\nNote: Starting true gmin stepping\n vdo = 0.21\n"}
        for name, log in logs.items():
            with self.subTest(log=name):
                res_ok = {"ok": True, "errors": [], "log": log, "outputs": []}
                _, res, _ = self.check(lambda t: res_ok if "I1" in t else OK_VALUES, **self.ok_kw())
                self.assertEqual(self.result(res, "dropout")["status"], "match")

    def test_crosscheck_dc_convergence_failure(self):
        import scripts.spice_run as sr
        d = make_checked(self.ds, checks=lambda c: c["checks"][0].update(official_deck="checks/dropout.cir"), **self.ok_kw())
        lib = self.tmp / "x_official.lib"
        lib.write_text("* official\n", encoding="utf-8")
        sr.register_model("X", lib, "https://example.com", True, root=self.tmp / "root")
        bad = {"ok": True, "errors": [], "log": self.DC_FAIL_LOG, "outputs": []}
        run = fake_run(lambda t: {"vdo": 0.2} if "x_official.lib" in t else bad)
        r = sm.crosscheck(d, self.work, root=self.tmp / "root", run=run)["results"][0]
        self.assertIsNone(r["diff_pct"])
        self.assertIn("DC 수렴 실패", r["detail"])

    def test_measure_missing_is_error(self):
        d, res, _ = self.check({"vout": 3.3}, **self.ok_kw())
        r = self.result(res, "dropout")
        self.assertEqual(r["status"], "error")
        self.assertIn("측정값 없음", r["detail"])

    def test_input_only_not_pass(self):
        def only_input(c):
            c["checks"].pop(0)
            c["excluded"].append({"param": "RDO", "corner": "max", "reason": "r"})
        d, res, run = self.check(checks=only_input, **self.ok_kw())
        self.assertEqual(res["problems"], [])
        self.assertFalse(res["ok"])
        self.assertEqual(res["classes"]["rail"]["status"], "input_only")
        self.assertEqual(st(d), "fail")

    def test_lint_problem_blocks_check(self):
        d, res, run = self.check(**self.ok_kw(lib=LIB.replace(" RDO=0.43", "")))
        self.assertFalse(res["ok"])
        self.assertTrue(res["problems"])
        self.assertEqual(len(run.calls), 0)

    def test_stale_after_model_edit(self):
        def edit_lib(d):
            (d / "model.lib").write_text(LIB.replace("VOUT_ACC=1.5", "VOUT_ACC=0") + "*", encoding="utf-8")

        def edit_cir(d):
            (d / "checks" / "vnom.cir").write_text(VNOM_DECK + "*", encoding="utf-8")

        def edit_extract(d):
            p = d / "extract.yaml"
            p.write_text(p.read_text(encoding="utf-8") + "# x\nextra: 1\n", encoding="utf-8")

        def edit_limits(d):
            m = yaml.safe_load((d / "model.yaml").read_text(encoding="utf-8"))
            m["limits"].append({"id": "y", "text": "y"})
            (d / "model.yaml").write_text(yaml.safe_dump(m, allow_unicode=True), encoding="utf-8")
        for edit in (edit_lib, edit_cir, edit_extract, edit_limits):
            with self.subTest(edit=edit.__name__):
                d, res, _ = self.check(**self.ok_kw())
                self.assertEqual(st(d), "pass")
                edit(d)
                self.assertEqual(st(d), "stale")

        d, res, _ = self.check(**self.ok_kw())
        m = yaml.safe_load((d / "model.yaml").read_text(encoding="utf-8"))
        m["check"]["date"] = "2000-01-01"
        (d / "model.yaml").write_text(yaml.safe_dump(m, allow_unicode=True), encoding="utf-8")
        self.assertEqual(st(d), "pass")
        lib = (d / "model.lib").read_bytes()
        (d / "model.lib").write_bytes(lib.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertEqual(st(d), "pass")

    def test_status_none(self):
        self.assertEqual(st(make_checked(self.ds, **self.ok_kw())), "none")

    def test_le_ge_two_sided(self):
        def to(how):
            # 곡선 vdo_vs_iout은 x=500에서 y=215
            return lambda c: c["checks"][0].update(expect={"curve": "vdo_vs_iout", "x": 500}, scale=1, compare=how)
        for how, cases in (("le", ((214, "match"), (215.1, "match"), (215.5, "mismatch"), (204, "mismatch"), (4, "mismatch"))),
                           ("ge", ((216, "match"), (214.9, "match"), (214.5, "mismatch"), (226, "mismatch"), (430, "mismatch")))):
            for v, want in cases:
                with self.subTest(how=how, v=v):
                    _, res, _ = self.check({"vdo": v, "vout": 3.3}, checks=to(how), **self.ok_kw())
                    self.assertEqual(self.result(res, "dropout")["status"], want)
                    self.assertEqual(self.result(res, "dropout")["expected"], 215)
        self.blocked("tol_pct", checks=lambda c: c["checks"][0].update(tol_pct=1))
        self.blocked("band_pct", checks=lambda c: c["checks"][0].pop("band_pct"))
        self.blocked("band_pct", checks=lambda c: c["checks"][0].update(band_pct=0))
        self.blocked("band_pct", checks=lambda c: c["checks"][1].update(band_pct=1))

    def test_pct_at_most_100(self):
        self.blocked("band_pct가 0보다 크고 100 이하", checks=lambda c: c["checks"][0].update(band_pct=1e9))
        self.blocked("tol_pct가 0보다 크고 100 이하", checks=lambda c: c["checks"][1].update(tol_pct=101))
        self.blocked("tol_pct가 0보다 크고 100 이하", checks=lambda c: c["checks"][1].update(tol_pct=0))
        _, res, _ = self.check(checks=lambda c: c["checks"][0].update(band_pct=100), **self.ok_kw())
        self.assertEqual(res["problems"], [])

    def test_curve_interp(self):
        curves = {"c": {"points": [[100, 37.6], [10, 24.1], [50, 31.4]]}, "hump": {"points": [[0, 0], [1, 10], [2, 0]]}}
        self.assertAlmostEqual(sm._curve_at(curves, {"curve": "c", "x": 75}), 34.5)
        self.assertEqual(sm._curve_at(curves, {"curve": "c", "y": 31.4}), 50)
        self.assertAlmostEqual(sm._curve_at(curves, {"curve": "c", "y": 34.5}), 75)
        for src in ({"curve": "c", "x": 5}, {"curve": "c", "x": 101}, {"curve": "c", "y": 40}, {"curve": "hump", "y": 5},
                    {"curve": "c", "x": 1, "y": 30}, {"curve": "nope", "x": 50}):
            with self.subTest(src=src), self.assertRaises(ValueError):
                sm._curve_at(curves, src)
        self.blocked("범위 밖", checks=lambda c: c["checks"][0].update(expect={"curve": "vdo_vs_iout", "x": 5}))
        self.blocked("여러 번", checks=lambda c: c["checks"][0].update(expect={"curve": "hump", "y": 5}),
                     extract=lambda e: (e["rows"][1].update(typ=0), e["curves"].append(dict(e["curves"][0], id="hump", points=[[0, 0], [1, 10], [2, 0]]))))

    def test_scale_applied(self):
        def eq(c):
            c["checks"][0].pop("band_pct")
            c["checks"][0].update(compare="eq", tol_pct=1)
        _, res, _ = self.check({"vdo": 0.215, "vout": 3.3}, checks=eq, **self.ok_kw())
        self.assertEqual(self.result(res, "dropout")["status"], "match")
        self.assertAlmostEqual(self.result(res, "dropout")["expected"], 0.215)

    def test_old_value_expect_rejected(self):
        self.blocked("expect", checks=lambda c: c["checks"][0].update(expect={"value": 0.215}))
        self.blocked("value는 x 또는 y로 바꿀 것", checks=lambda c: c["checks"][0].update(expect={"curve": "vdo_vs_iout", "value": 0.215}))

    def test_class_required_and_valid(self):
        self.blocked("class", checks=lambda c: c["checks"][0].pop("class"))
        self.blocked("class", checks=lambda c: c["checks"][0].update({"class": "bogus"}))
        self.blocked("graph는 expect.curve로 바꿀 것", checks=lambda c: c["checks"][0].update(graph=False))

    FORMULA = {"formula": "min(VNOM*(1+ACC/100) - LR*IOUT, VIN - RDO*IOUT)",
               "rows": {"ACC": {"row": "vout_acc", "col": "min"}, "LR": {"row": "loadreg", "col": "typ"},
                        "RDO": {"param": "RDO", "corner": "max"}},
               "consts": {"VNOM": 3.3, "VIN": 3.538, "IOUT": 0.5}}

    def formula_kw(self, **ex):
        def fix(c):
            c["checks"][0].pop("band_pct")
            c["checks"][0].update(expect=dict(self.FORMULA, **ex), scale=1, compare="eq", tol_pct=0.1)
        return {"checks": fix, "extract": lambda e: (e["rows"][1].update(typ=0), e["rows"].append(row("loadreg", typ=0.036, unit="V/A")))}

    def test_formula_expect(self):
        want = min(3.3 * (1 - 0.015) - 0.036 * 0.5, 3.538 - 0.65 * 0.5)
        _, res, _ = self.check({"vdo": want, "vout": 3.3}, **self.ok_kw(**self.formula_kw()))
        r = self.result(res, "dropout")
        self.assertAlmostEqual(r["expected"], want)
        self.assertEqual(r["status"], "match")
        self.assertAlmostEqual(sm._formula("-(a + 2) ** 2 / abs(b)", {"a": 1, "b": -3}), -3.0)

    def test_formula_rejects_unsafe(self):
        for f in ("__import__('os').system('x')", "VNOM.real", "VNOM[0]", "f(1)", "NOPE + 1", "VNOM < 1", "'a'", "min()",
                  "(lambda: 1)()", "10 ** 10 ** 10", "1" + "+1" * 3000, "-" * 5000 + "1", "abs((-1)**0.5)*ACC*LR"):
            with self.subTest(f=f[:30]):
                self.blocked("expect", **self.formula_kw(formula=f))
        for f in ("a.b", "a[0]", "f(1)", "x + 1", "__import__('os')", "1" + "+1" * 3000, "(" * 300 + "1" + ")" * 300, "abs((-1)**0.5)"):
            with self.subTest(f=f[:30]), self.assertRaises(ValueError):
                sm._formula(f, {"a": 1})

    def test_behavior_formula_needs_two_names(self):
        self.blocked("behavior 식은 추출 줄·파라미터를 둘 이상", **self.formula_kw(formula="VIN - RDO*IOUT"))
        self.blocked("behavior 식은", **self.formula_kw(formula="RDO + RDO", rows={"RDO": {"param": "RDO", "corner": "max"}}))
        kw = self.formula_kw(formula="VIN - RDO*IOUT")
        fix = kw["checks"]
        kw["checks"] = lambda c: (fix(c), c["checks"][0].update(kind="input"))
        _, res, _ = self.check({"vdo": 3.538 - 0.65 * 0.5, "vout": 3.3}, **self.ok_kw(**kw))
        self.assertEqual(res["problems"], [])

    def test_formula_const_must_match_vars(self):
        kw = self.formula_kw(consts={"VNOM": 3.3, "VIN": 3.5, "IOUT": 0.5})
        fix = kw["checks"]
        kw["checks"] = lambda c: (fix(c), c["checks"][0]["vars"].update(VIN=3.8))
        self.blocked("VIN", **kw)

    def test_on_mismatch_kinds(self):
        def om(**o):
            return lambda c: c["checks"][0].update(on_mismatch=o)
        bad = {"vdo": 0.3, "vout": 3.3}
        marked = {"extract": lambda e: (e["rows"][1].update(typ=0), e["rows"][2].update(undefined="측정 조건이 표에 없음"))}
        for o, values, want in (({"kind": "known_limit", "limit": "loop"}, bad, "known_limit"),
                                ({"kind": "undefined_spec", "row": "vdo_500"}, bad, "undefined_spec"),
                                ({"kind": "known_limit", "limit": "loop"}, OK_VALUES, "match"),
                                ({"kind": "undefined_spec", "row": "vdo_500"}, OK_VALUES, "match")):
            with self.subTest(o=o, values=values):
                _, res, _ = self.check(values, checks=om(**o), **self.ok_kw(**marked))
                self.assertEqual(self.result(res, "dropout")["status"], want)
        for o in ({"kind": "known_limit", "limit": "nope"}, {"kind": "bogus"},
                  {"kind": "ds_conflict", "row": "vdo_500", "curve": "nope", "x": 100}):
            with self.subTest(o=o):
                self.blocked("on_mismatch", checks=om(**o))
        # 표시 없는 줄, 다른 줄, 표 줄이 아닌 expect는 정의 없는 규격으로 둘 수 없음
        self.blocked("undefined 사유가 있어야 함", checks=om(kind="undefined_spec", row="vdo_500", note="n"))
        self.blocked("on_mismatch", checks=om(kind="undefined_spec", row="vout_nom"), **marked)
        self.blocked("on_mismatch", checks=lambda c: (om(kind="undefined_spec", row="vdo_500")(c),
                                                      c["checks"][0].update(expect={"curve": "vdo_vs_iout", "x": 500})), **marked)

    def test_undefined_lint(self):
        self.assertEqual(sm.lint(make(self.ds, extract=lambda e: e["rows"][0].update(undefined="정의 없음"))), [])
        for bad in ("", " ", 5, None):
            with self.subTest(bad=bad):
                p = sm.lint(make(self.ds, extract=lambda e: e["rows"][0].update(undefined=bad)))
                self.assertTrue(any("undefined" in x for x in p), p)

    # 곡선 fig: x=75 → 34.5. 표 줄 isc typ 40 (곡선과 2% 넘게 다름), isc_close typ 34.6 (곡선과 2% 안)
    FIG_EXT = {"extract": lambda e: (e["rows"][1].update(typ=0), e["rows"].append(row("isc", typ=40, unit="mA")),
                                     e["rows"].append(row("isc_close", typ=34.6, unit="mA")),
                                     e["curves"].append(dict(e["curves"][0], id="fig", points=[[10, 24.1], [50, 31.4], [100, 37.6]])))}

    def conflict(self, expect, **o):
        def fix(c):
            c["checks"][0].pop("band_pct")
            c["checks"][0].update(expect=expect, scale=1, compare="eq", tol_pct=2, on_mismatch=dict({"kind": "ds_conflict"}, **o))
        return fix

    def test_ds_conflict_needs_real_conflict(self):
        on_row = self.conflict({"row": "isc", "col": "typ"}, row="isc", curve="fig", x=75)
        on_curve = self.conflict({"curve": "fig", "x": 75}, row="isc", col="typ", curve="fig")
        close = self.conflict({"row": "isc_close", "col": "typ"}, row="isc_close", curve="fig", x=75)
        for name, fix, v, want in (("표 기대, 표와 맞음", on_row, 40, "match"), ("표 기대, 곡선과 맞음", on_row, 34.5, "ds_conflict"),
                                   ("표 기대, 둘 다 아님", on_row, 50, "mismatch"), ("곡선 기대, 표와 맞음", on_curve, 40, "ds_conflict"),
                                   ("곡선 기대, 곡선과 맞음", on_curve, 34.5, "match"), ("곡선 기대, 둘 다 아님", on_curve, 50, "mismatch"),
                                   ("두 출처가 허용 폭 안", close, 33.85, "mismatch")):
            with self.subTest(name):
                _, res, _ = self.check({"vdo": v, "vout": 3.3}, checks=fix, **self.ok_kw(**self.FIG_EXT))
                self.assertEqual(res["problems"], [])
                self.assertEqual(self.result(res, "dropout")["status"], want)
        for name, fix, text in (
                ("다른 줄", self.conflict({"row": "isc", "col": "typ"}, row="isc_close", curve="fig", x=75), "row·col이 expect"),
                ("다른 칸", self.conflict({"row": "isc", "col": "typ"}, row="isc", col="max", curve="fig", x=75), "row·col이 expect"),
                ("다른 곡선", self.conflict({"curve": "fig", "x": 75}, row="isc", col="typ", curve="vdo_vs_iout"), "곡선과 다름"),
                ("다른 x", self.conflict({"curve": "fig", "x": 75}, row="isc", col="typ", curve="fig", x=50), "곡선과 다름"),
                ("곡선 기대에 col 없음", self.conflict({"curve": "fig", "x": 75}, row="isc", curve="fig"), "on_mismatch"),
                ("표 기대에 x·y 없음", self.conflict({"row": "isc", "col": "typ"}, row="isc", curve="fig"), "on_mismatch"),
                ("곡선 범위 밖", self.conflict({"row": "isc", "col": "typ"}, row="isc", curve="fig", x=5), "범위 밖"),
                ("curve_value", self.conflict({"row": "isc", "col": "typ"}, row="isc", curve="fig", x=75, curve_value=34.5), "curve_value는 없앰"),
                ("식", self.conflict({"formula": "A*B", "rows": {"A": {"row": "isc", "col": "typ"}, "B": {"row": "vout_nom", "col": "typ"}}},
                                    row="isc", col="typ", curve="fig", x=75), "식은 안 됨")):
            with self.subTest(name):
                self.blocked(text, checks=fix, **self.FIG_EXT)

    def test_reviewer_probes(self):
        """검토에서 찾은, 틀린 모델의 불일치를 다른 성격으로 바꿔 분류를 pass로 만드는 네 경로."""
        def om(**o):
            return lambda c: (c["checks"][0].update(on_mismatch=o), c["checks"][1].update(kind="behavior"))
        # P1·P3: 사람이 적은 곡선 값으로 le 위반을 ds_conflict로 — 이제 곡선 값은 points에서 (x=100 → 45mV)
        for v in (0.30, 0.2215):
            with self.subTest(v=v):
                _, res, _ = self.check({"vdo": v, "vout": 3.3}, checks=om(kind="ds_conflict", row="vdo_500", curve="vdo_vs_iout", x=100),
                                       **self.ok_kw())
                self.assertEqual(self.result(res, "dropout")["status"], "mismatch")
                self.assertEqual(res["classes"]["rail"]["status"], "fail")
        self.blocked("curve_value는 없앰", checks=om(kind="ds_conflict", row="vdo_500", curve="vdo_vs_iout", curve_value=300))
        # P2: expect와 상관없는 줄을 근거로
        self.blocked("row·col이 expect", checks=om(kind="ds_conflict", row="vout_nom", curve="vdo_vs_iout", x=100))
        # P4: 표시 없는 줄을 정의 없는 규격으로
        self.blocked("undefined 사유가 있어야 함", checks=om(kind="undefined_spec", row="vdo_500", note="x"))
        self.blocked("on_mismatch", checks=om(kind="undefined_spec", row="vout_nom", note="x"))
        # P5: 이름 하나인 behavior 식
        self.blocked("behavior 식은", checks=lambda c: c["checks"][1].update(
            kind="behavior", expect={"formula": "X", "rows": {"X": {"param": "VOUT_NOM", "corner": "typ"}}}))

    def test_required_items(self):
        d = self.blocked("필수 항목 없음: RDO max", checks=lambda c: c["checks"][0].update(corner="typ"))
        self.assertIsNone(yaml.safe_load((d / "model.yaml").read_text(encoding="utf-8"))["check"])

        def excl(**e):
            return lambda c: (c["checks"][0].update(corner="typ"), c["excluded"].append(dict(e)))
        _, res, run = self.check(checks=excl(param="RDO", corner="max", reason="표에 없음"), **self.ok_kw())
        self.assertEqual(res["problems"], [])
        self.assertTrue(run.calls)
        self.assertEqual(res["excluded"], 3)
        self.blocked("reason", checks=excl(param="RDO", corner="max", reason=""))
        self.blocked("이미 항목이 있는", checks=lambda c: c["excluded"].append({"param": "RDO", "corner": "max", "reason": "r"}))
        self.blocked("필수 항목이 아님", checks=lambda c: c["excluded"].append({"param": "RDO", "corner": "min", "reason": "r"}))
        self.blocked("필수 항목 없음: VOUT_ACC min", checks=lambda c: c["excluded"].pop(0))
        curve = {"model": lambda m: (m["params"]["VOUT_ACC"].update(typ=0), m["params"]["RDO"]["rows"].append("vdo_vs_iout"))}
        self.blocked("필수 항목 없음: 곡선 vdo_vs_iout", **curve)
        _, res, _ = self.check(checks=lambda c: c["excluded"].append({"curve": "vdo_vs_iout", "reason": "r"}), **self.ok_kw(**curve))
        self.assertEqual(res["problems"], [])

        def curve_item(c):
            c["checks"].append(item("fig", "rail", "behavior", "vfig", expect={"curve": "vdo_vs_iout", "x": 100}))
        _, res, _ = self.check({"vdo": 0.21, "vout": 3.3, "vfig": 45}, checks=curve_item, **self.ok_kw(**curve))
        self.assertEqual(res["problems"], [])

    CLASS_CHECKS = {"excluded": good_checks()["excluded"], "checks": [
        item("a1", "rail", "behavior", "ma1"),
        item("b1", "startup", "behavior", "mb1"),
        item("b2", "startup", "behavior", "mb2", on_mismatch={"kind": "known_limit", "limit": "loop"}),
        item("c1", "threshold", "input", "mc1"),
        item("d1", "protection", "behavior", "md1"),
        item("d2", "protection", "behavior", "md2", expect={"curve": "vdo_vs_iout", "x": 100},   # 곡선 45, 표 3.3
             on_mismatch={"kind": "ds_conflict", "row": "vout_nom", "col": "typ", "curve": "vdo_vs_iout"}),
        item("d3", "protection", "behavior", "md3", on_mismatch={"kind": "undefined_spec", "row": "vout_nom"}),
    ]}
    CLASS_VALUES = {"ma1": 9, "mb1": 3.3, "mb2": 9, "mc1": 3.3, "md1": 3.3, "md2": 3.3, "md3": 9}

    def class_kw(self, **kw):
        return self.ok_kw(extract=lambda e: (e["rows"][1].update(typ=0), e["rows"][0].update(undefined="조건 없음")), **kw)

    def test_class_status_order(self):
        d, res, _ = self.check(self.CLASS_VALUES, checks=self.CLASS_CHECKS, **self.class_kw())
        self.assertEqual(res["problems"], [])
        self.assertEqual({k: v["status"] for k, v in res["classes"].items()},
                         {"rail": "fail", "startup": "limited", "threshold": "input_only", "protection": "pass"})
        p = res["classes"]["protection"]
        self.assertEqual((p["ds_conflict"], p["undefined_spec"], p["behavior"]), (1, 1, {"total": 3, "match": 1}))
        self.assertEqual(res["result"], "fail")
        self.assertFalse(res["ok"])
        d, res, _ = self.check(dict(self.CLASS_VALUES, ma1=3.3), checks=self.CLASS_CHECKS, **self.class_kw())
        self.assertEqual((res["result"], res["ok"]), ("pass", True))
        self.assertEqual(st(d), "pass")

    def test_status_by_class(self):
        d, res, _ = self.check(self.CLASS_VALUES, checks=self.CLASS_CHECKS, **self.class_kw())
        self.assertEqual(sm.status(d), {"status": "fail", "classes": {
            "rail": "fail", "startup": "limited", "threshold": "input_only", "protection": "pass"},
            "limits": {"rail": [], "startup": ["loop"], "threshold": [], "protection": []}})
        self.assertEqual(st(d, ["protection"]), "pass")
        self.assertEqual(st(d, ["protection", "threshold"]), "fail")
        self.assertEqual(sm.status(d, ["zz"]), {"status": "fail", "classes": {"zz": "none"}, "limits": {"zz": []}})
        r = subprocess.run([sys.executable, str(SCRIPT), "status", str(d), "--class", "protection"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((r.returncode, r.stdout.split()), (0, ["pass", "protection:", "pass"]))
        r = subprocess.run([sys.executable, str(SCRIPT), "status", str(d)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 1)
        self.assertIn("startup: limited", r.stdout)
        for empty in ("", ",", " , "):
            r = subprocess.run([sys.executable, str(SCRIPT), "status", str(d), "--class", empty],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2, empty)
        (d / "checks" / "vnom.cir").write_text(VNOM_DECK + "*", encoding="utf-8")
        self.assertEqual(st(d, ["protection"]), "stale")

    def test_tamper_summary(self):
        d, res, _ = self.check({"vdo": 0.3, "vout": 3.3}, **self.ok_kw())
        self.assertEqual(st(d), "fail")
        self.edit_record(d, lambda r: r["classes"]["rail"].update(status="pass"))
        self.assertEqual(st(d), "stale")
        self.assertEqual(st(d, ["rail"]), "stale")

    def test_accept_limits(self):
        checks = {"excluded": self.CLASS_CHECKS["excluded"], "checks": self.CLASS_CHECKS["checks"] + [
            item("b3", "startup", "behavior", "mb3", on_mismatch={"kind": "known_limit", "limit": "loop2"})]}
        kw = self.class_kw(model=lambda m: (m["params"]["VOUT_ACC"].update(typ=0), m["limits"].append({"id": "loop2", "text": "t"})))
        d, res, _ = self.check(dict(self.CLASS_VALUES, ma1=3.3, mb3=9), checks=checks, **kw)
        self.assertEqual((res["result"], res["classes"]["startup"]["status"], res["classes"]["startup"]["limits"]),
                         ("pass", "limited", ["loop", "loop2"]))
        self.assertEqual(st(d, ["startup"]), "fail")
        self.assertEqual(st(d, ["startup"], ["loop"]), "fail")  # 두 한계 중 하나만 받아들임
        self.assertEqual(st(d, ["startup"], ["loop", "loop2"]), "pass")
        self.assertEqual(st(d, ["startup", "threshold"], ["loop", "loop2"]), "fail")
        self.assertEqual(sm.status(d, ["startup"], ["loop", "loop2"])["classes"], {"startup": "limited"})

        def cli(*a):
            return subprocess.run([sys.executable, str(SCRIPT), "status", str(d), *a], capture_output=True, text=True, encoding="utf-8")
        r = cli("--class", "startup", "--accept-limits", "loop,loop2")
        self.assertEqual(r.returncode, 0)
        self.assertIn("startup: limited (loop, loop2)", r.stdout)
        self.assertEqual(cli("--class", "startup", "--accept-limits", "loop").returncode, 1)
        self.assertEqual(cli("--class", "startup", "--accept-limits", "loop,lop2").returncode, 2)
        self.edit_record(d, lambda r: r["classes"]["startup"].update(limits=["loop"]))
        self.assertEqual(st(d, ["startup"], ["loop"]), "stale")

    def test_params_and_vars_substituted(self):
        _, res, run = self.check(**self.ok_kw())
        deck = next(t for t in run.calls if "I1" in t)
        self.assertIn("RDO=0.65", deck)
        self.assertIn("dc 0.5", deck)
        self.assertIn(".include ../model.lib", deck)
        for ph in ("{MODEL}", "{PARAMS}", "{ILOAD}"):
            self.assertNotIn(ph, deck)
        self.assertTrue((Path(self.result(res, "dropout")["dir"]) / "model.lib").is_file())

    def test_missing_var_is_error(self):
        _, res, _ = self.check(checks=lambda c: c["checks"][0]["vars"].update(FOO=1), **self.ok_kw())
        self.assertEqual(self.result(res, "dropout")["status"], "error")
        self.assertIn("{FOO}", self.result(res, "dropout")["detail"])

    def test_work_dir_not_reused(self):
        d = make_checked(self.ds, **self.ok_kw())
        sm.check(d, self.work, run=fake_run(OK_VALUES))
        res = sm.check(d, self.work, run=fake_run(OK_VALUES))
        self.assertEqual(Path(self.result(res, "dropout")["dir"]).name, "dropout_2")

    def test_crosscheck_skipped_without_official(self):
        d = make_checked(self.ds, checks=lambda c: c["checks"][0].update(official_deck="checks/dropout.cir"), **self.ok_kw())
        res = sm.crosscheck(d, self.work, root=self.tmp / "root", run=fake_run(OK_VALUES))
        self.assertEqual(res, {"skipped": "공식 모델 없음", "results": [], "problems": [], "official_mismatch": []})

    def test_crosscheck_skipped_when_official_file_missing(self):
        import scripts.spice_run as sr
        d = make_checked(self.ds, checks=lambda c: c["checks"][0].update(official_deck="checks/dropout.cir"), **self.ok_kw())
        lib = self.tmp / "x_official.lib"
        lib.write_text("* official\n", encoding="utf-8")
        reg = sr.register_model("X", lib, "https://example.com", True, root=self.tmp / "root")
        (reg / "x_official.lib").rename(reg / "moved.lib")
        run = fake_run(OK_VALUES)
        res = sm.crosscheck(d, self.work, root=self.tmp / "root", run=run)
        self.assertEqual(res["skipped"], "공식 모델 없음")
        self.assertEqual(len(run.calls), 0)

    def test_crosscheck_bad_shapes_no_exception(self):
        import scripts.spice_run as sr
        lib = self.tmp / "x_official.lib"
        lib.write_text("* official\n", encoding="utf-8")
        sr.register_model("X", lib, "https://example.com", True, root=self.tmp / "root")
        for fix in (lambda c: c["checks"][0].update(official_deck=5),
                    lambda c: c["checks"][0].update(official_deck="checks/dropout.cir", vars=[1])):
            with self.subTest():
                d = make_checked(self.ds, checks=fix, **self.ok_kw())
                run = fake_run(OK_VALUES)
                res = sm.crosscheck(d, self.work, root=self.tmp / "root", run=run)
                self.assertTrue(res["problems"])
                self.assertEqual((res["results"], len(run.calls)), ([], 0))

    def blocked(self, text, **kw):
        """형식 문제로 막혀 실행기가 한 번도 불리지 않았는지."""
        d, res, run = self.check(**self.ok_kw(**kw))
        self.assertFalse(res["ok"])
        self.assertTrue(any(text in p for p in res["problems"]), (text, res["problems"]))
        self.assertEqual(len(run.calls), 0)
        return d

    def test_deck_outside_checks(self):
        def to(rel):
            return lambda c: c["checks"][0].update(deck=rel)
        other = self.ds / "other"
        other.mkdir()
        (other / "d.cir").write_text(DECK, encoding="utf-8")
        (self.tmp / "out.cir").write_text(DECK, encoding="utf-8")
        for rel in ("other/d.cir", str(self.tmp / "out.cir"), "checks/../../out.cir", "../out.cir", "model.lib"):
            with self.subTest(rel=rel):
                self.blocked("checks/ 아래 상대 경로", checks=to(rel))

    def test_template_placeholders_required(self):
        for bad, text in ((DECK.replace(" {PARAMS}", ""), "{PARAMS} 자리가 없음"),
                          (DECK.replace(".include {MODEL}", ".include ../model.lib"), "{MODEL} 자리가 없음"),
                          (DECK.replace(".include {MODEL}", ".include {MODEL}\n  .INCLUDE other.lib"), "포함 줄"),
                          (DECK.replace(".include {MODEL}", ".include {MODEL}\n.lib other.lib tt"), "포함 줄")):
            with self.subTest(text=text):
                d =make_checked(self.ds, **self.ok_kw())
                (d / "checks" / "dropout.cir").write_text(bad, encoding="utf-8")
                run = fake_run(OK_VALUES)
                res = sm.check(d, self.work, run=run)
                self.assertTrue(any(text in p for p in res["problems"]), (text, res["problems"]))
                self.assertEqual(len(run.calls), 0)

    def test_negative_scale(self):
        self.blocked("scale", checks=lambda c: c["checks"][0].update(scale=-0.001))

    def test_bad_vars(self):
        for v in ({"ILOAD": [1]}, {"ILOAD": True}, {1: 0.5}, [1]):
            with self.subTest(v=v):
                self.blocked("vars", checks=lambda c: c["checks"][0].update(vars=v))

    def test_work_inside_ds(self):
        d = make_checked(self.ds, **self.ok_kw())
        run = fake_run(OK_VALUES)
        res = sm.check(d, d / "work", run=run)
        self.assertFalse(res["ok"])
        self.assertTrue(any("work" in p for p in res["problems"]))
        self.assertEqual(len(run.calls), 0)
        r = subprocess.run([sys.executable, str(SCRIPT), "check", str(d), "--work", str(d / "w")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)

    def edit_record(self, d, fn):
        m = yaml.safe_load((d / "model.yaml").read_text(encoding="utf-8"))
        fn(m["check"])
        (d / "model.yaml").write_text(yaml.safe_dump(m, allow_unicode=True), encoding="utf-8")

    def test_hand_edited_record_not_pass(self):
        d, res, _ = self.check({"vdo": 0.3, "vout": 3.3}, **self.ok_kw())
        self.assertEqual(st(d), "fail")
        self.edit_record(d, lambda r: r.update(result="pass"))
        self.assertNotEqual(st(d), "pass")
        d, res, _ = self.check(**self.ok_kw())
        self.assertEqual(st(d), "pass")
        self.edit_record(d, lambda r: r["classes"]["rail"]["input"].update(total=2))
        self.assertEqual(st(d), "stale")
        d, res, _ = self.check(**self.ok_kw())
        self.edit_record(d, lambda r: r.update(excluded=0))
        self.assertEqual(st(d), "stale")

    def test_stale_checks_tree_and_tol(self):
        def add(d):
            (d / "checks" / "new.cir").write_text("*", encoding="utf-8")

        def remove(d):
            (d / "checks" / "vnom.cir").rename(self.tmp / "vnom_moved.cir")

        def tol(d):
            c = yaml.safe_load((d / "checks.yaml").read_text(encoding="utf-8"))
            c["checks"][0]["band_pct"] = 50
            (d / "checks.yaml").write_text(yaml.safe_dump(c), encoding="utf-8")
        for edit in (add, remove, tol):
            with self.subTest(edit=edit.__name__):
                d, res, _ = self.check(**self.ok_kw())
                self.assertEqual(st(d), "pass")
                edit(d)
                self.assertEqual(st(d), "stale")

    def test_status_broken_yaml(self):
        d, res, _ = self.check(**self.ok_kw())
        (d / "model.yaml").write_text("a: [1, 2\n", encoding="utf-8")
        self.assertEqual(st(d), "stale")
        r = subprocess.run([sys.executable, str(SCRIPT), "status", str(d)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "stale"))

    def test_crosscheck_diff(self):
        import scripts.spice_run as sr
        d = make_checked(self.ds, checks=lambda c: c["checks"][0].update(official_deck="checks/dropout.cir"), **self.ok_kw())
        lib = self.tmp / "x_official.lib"
        lib.write_text("* official\n", encoding="utf-8")
        sr.register_model("X", lib, "https://example.com", True, "set ngbehavior=ps", root=self.tmp / "root")
        run = fake_run(lambda t: {"vdo": 0.25} if "x_official.lib" in t else {"vdo": 0.20})
        res = sm.crosscheck(d, self.work, root=self.tmp / "root", run=run)
        self.assertIsNone(res["skipped"])
        self.assertEqual(len(res["results"]), 1)
        r = res["results"][0]
        self.assertEqual((r["id"], r["ds"], r["official"]), ("dropout", 0.2, 0.25))
        self.assertAlmostEqual(r["diff_pct"], -20.0)
        self.assertTrue(any(p.name == "x_official.lib" for p in self.work.rglob("*")))
        self.assertTrue(any(p.name == ".spiceinit" for p in self.work.rglob("*")))

    def test_crosscheck_official_status(self):
        import scripts.spice_run as sr
        d = make_checked(self.ds, checks=lambda c: [x.update(official_deck=x["deck"]) for x in c["checks"]], **self.ok_kw())
        lib = self.tmp / "x_official.lib"
        lib.write_text("* official\n", encoding="utf-8")
        sr.register_model("X", lib, "https://example.com", True, root=self.tmp / "root")
        # dropout은 RDO max 코너 항목이라 공식 모델(typ)과의 비교는 n/a, vnom(typ)은 비교함
        for off, want, mism in (({"vdo": 0.25, "vout": 3.3}, {"dropout": "n/a", "vnom": "match"}, []),
                                ({"vdo": 0.21, "vout": 3.0}, {"dropout": "n/a", "vnom": "mismatch"}, ["vnom"])):
            with self.subTest(off=off):
                run = fake_run(lambda t: off if "x_official.lib" in t else OK_VALUES)
                res = sm.crosscheck(d, self.work, root=self.tmp / "root", run=run)
                self.assertEqual({r["id"]: r["official_status"] for r in res["results"]}, want)
                self.assertEqual(res["official_mismatch"], mism)
                self.assertIsNotNone(next(r for r in res["results"] if r["id"] == "dropout")["diff_pct"])
        r = subprocess.run([sys.executable, str(SCRIPT), "crosscheck", str(d), "--work", str(self.work)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0)

    @unittest.skipUnless(Path(sm.spice_run.NGSPICE).exists(), "ngspice 없음")
    def test_real_ngspice_divider(self):
        base = self.tmp / "a b"
        ds = base / "ds"
        ds.mkdir(parents=True)
        ex = {"mpn": "DIV", "datasheet": {"doc": "D", "file": "d.pdf"},
              "rows": [row("r1", typ=1000, unit="ohm"), row("r2", typ=1000, unit="ohm"), row("vout_3v3", typ=1.65)]}
        m = {"mpn": "DIV", "subckt": "DIV_DS", "file": "model.lib",
             "pins": [{"name": n, "number": i} for i, n in enumerate(["IN", "GND", "OUT"], 1)],
             "params": {"R1": {"rows": ["r1"], "typ": 1000, "unit": "ohm"}, "R2": {"rows": ["r2"], "typ": 1000, "unit": "ohm"}},
             "spiceinit": "", "limits": [], "check": None}
        lib = ".subckt DIV_DS IN GND OUT params: R1=1000 R2=1000\nR1 IN OUT {R1}\nR2 OUT GND {R2}\n.ends\n"
        deck = ("* 분압 검수\n.include {MODEL}\nV1 in 0 dc {VIN}\nX1 in 0 out DIV_DS {PARAMS}\n"
                ".control\nop\nlet vout = v(out)\nprint vout\nwrdata out.txt v(out)\n.endc\n.end\n")
        checks = {"checks": [{"id": "vout_3v3", "class": "rail", "kind": "behavior", "deck": "checks/vout.cir", "corner": "typ",
                              "vars": {"VIN": 3.3}, "measure": "vout", "expect": {"row": "vout_3v3", "col": "typ"},
                              "compare": "eq", "tol_pct": 1}]}
        make(ds, extract=ex, model=m, lib=lib)
        (ds / "checks.yaml").write_text(yaml.safe_dump(checks), encoding="utf-8")
        (ds / "checks").mkdir()
        (ds / "checks" / "vout.cir").write_text(deck, encoding="utf-8")
        res = sm.check(ds, base / "work")
        self.assertTrue(res["ok"], res)
        self.assertAlmostEqual(res["results"][0]["measured"], 1.65, places=3)
        self.assertEqual(st(ds), "pass")

    def test_cli_check_status(self):
        def cli(*a):
            return subprocess.run([sys.executable, str(SCRIPT), *map(str, a)], capture_output=True, text=True, encoding="utf-8")
        d = make_checked(self.ds, **self.ok_kw(lib=LIB.replace(" RDO=0.43", "")))
        r = cli("check", d, "--work", self.work)
        self.assertEqual(r.returncode, 1)
        self.assertIn("문제: model.lib", r.stdout)
        r = cli("status", d)
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "none"))
        self.assertEqual(cli("check", self.tmp / "없음", "--work", self.work).returncode, 2)
        d = make_checked(self.ds, **self.ok_kw())
        sm.check(d, self.work, run=fake_run(OK_VALUES))
        r = cli("status", d)
        self.assertEqual((r.returncode, r.stdout.split()), (0, ["pass", "rail:", "pass"]))
        self.assertEqual(cli("crosscheck", d, "--work", self.work).returncode, 0)


if __name__ == "__main__":
    unittest.main()
