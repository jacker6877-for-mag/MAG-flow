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
            "rows": [r("vdo", max=238.0, unit="mV"), r("vout_nom", typ=3.3),
                     r("vin_absmax", table="abs_max", min=-0.3, max=6.0),
                     r("tj_roc", table="recommended", min=-40, max=125, unit="°C"),
                     r("cin_roc", table="recommended", min=1, unit="µF"),
                     r("fen_roc", table="recommended", max=10, unit="kHz")]}


def ref(sha="0" * 64):
    return {
        "mpn": MPN,
        "documents": [{"id": "ds", "kind": "datasheet", "title": "T", "file": "d.pdf", "sha256": sha,
                       "url": "http://x", "retrieved": "2026-12-15"}],
        "searched": "응용 노트 없음",
        "typical": [{"id": "fig", "doc": "ds", "figure": "Figure 1", "page": 1, "conditions_note": "c",
                     "conditions_none": "시험용 — 조건 없음",
                     "parts": [{"name": "CIN", "role": "입력", "value": 1, "unit": "uF", "required": True,
                                "quote": "input capacitor of 1"}],
                     "pins": [{"pin": "EN", "connect": "VIN", "quote": "EN to VIN", "page": 1}]}],
        "guidelines": [{"id": "g1", "class": "rail", "text": "출력 캐패시터", "param": "COUT", "min": 0.47,
                        "unit": "uF", "source": {"doc": "ds", "page": 1,
                                                 "quote": "minimum effective capacitance of 0.47"}}],
    }


def write(d, name, data):
    Path(d, name).write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def make_pdf(path, text="Minimum effective capacitance of 0.47 uF. input capacitor of 1 uF. EN to VIN"):
    import pymupdf as fitz
    doc = fitz.open()
    page = doc.new_page()
    tw = fitz.TextWriter(page.rect)  # 내장 cjk 글꼴: μ(U+03BC)·−(U+2212)를 그리고 글자 그대로 다시 읽힌다
    tw.append((50, 100), text, font=fitz.Font("cjk"))
    tw.write_text(page)
    doc.save(str(path))
    doc.close()


def calc_doc(**kw):
    c = {"id": "dro", "part": "U3", "mpn": MPN, "class": "rail", "basis": "R4", "what": "여유",
         "names": {"VDO": {"mpn": MPN, "row": "vdo", "col": "max", "scale": 0.001},
                   "VIN_MIN": {"value": 3.6, "source": "회로도", "kind": "circuit"},
                   "VOUT": {"mpn": MPN, "row": "vout_nom", "col": "typ"}},
         "expr": "VIN_MIN - VOUT", "compare": "ge", "limit": "VDO", "value": 0.3, "limit_value": 0.238,
         "verdict": "pass"}
    c.update(kw)
    return {"project": "p", "sheet": "Power", "checks": [c]}


def chk(basis, **kw):
    c = {"id": basis.lower(), "part": "U3", "class": "rail", "basis": basis, "what": "w", "verdict": "pass"}
    c.update(kw)
    return c


def r4(names, expr, value, compare="le", limit="1", limit_value=1, **kw):
    return chk("R4", names=names, expr=expr, compare=compare, limit=limit, value=value,
               limit_value=limit_value, **kw)


VDO = {"mpn": MPN, "row": "vdo", "col": "max", "scale": 0.001}
VOUT_TYP = {"mpn": MPN, "row": "vout_nom", "col": "typ"}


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

    def test_lint_pinmap(self):
        pm = lambda r: r.update(pinmap=[{"num": "1", "name": "OUT", "page": 3}, {"num": "2", "name": "GND", "page": 3}])
        self.assertEqual(self.lint_ref(pm), [])  # pinmap 없는 기본 묶음도 문제 없음 (test_lint_ok_and_required)
        self.has(self.lint_ref(lambda r: r.update(pinmap=[{"num": "1", "name": "A", "page": 1},
                                                          {"num": "1", "name": "B", "page": 1}])), "num 중복")
        self.has(self.lint_ref(lambda r: r.update(pinmap=[{"num": "1", "name": "A", "page": 0}])), "page")
        self.has(self.lint_ref(lambda r: r.update(pinmap=[{"num": 1, "name": "A", "page": 1}])), "num")
        self.has(self.lint_ref(lambda r: r.update(pinmap=[{"num": "1", "name": "", "page": 1}])), "name")
        self.has(self.lint_ref(lambda r: r.update(pinmap="x")), "pinmap가 목록이 아님")
        pdf = self.tmp / "d.pdf"
        make_pdf(pdf)
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        ok = lambda r: (r["documents"][0].update(sha256=sha), r.update(pinmap=[{"num": "1", "name": "A", "page": 1}]))
        self.assertEqual(self.lint_ref(ok, pdfs={"ds": pdf}), [])
        bad = lambda r: (ok(r), r["pinmap"][0].update(page=5))
        self.has(self.lint_ref(bad, pdfs={"ds": pdf}), "pinmap")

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

    def test_lint_normalize_and_sign(self):
        pdf = self.tmp / "d.pdf"
        make_pdf(pdf, "1 μF junction-to- ambient −5 V")
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()

        def mut(**g):
            def f(r):
                r["documents"][0]["sha256"] = sha
                r["typical"][0]["parts"][0]["quote"] = "1 µF"
                r["typical"][0]["pins"][0]["quote"] = "junction-to-ambient"
                r["guidelines"][0].pop("min")
                r["guidelines"][0].update(g)
            return f
        self.has(self.lint_ref(mut(max=5, source={"doc": "ds", "page": 1, "quote": "-5 V"}), pdfs={"ds": pdf}),
                 "수치가 quote에 없음")
        self.assertEqual(self.lint_ref(mut(min=-5, source={"doc": "ds", "page": 1, "quote": "−5 V"}),
                                       pdfs={"ds": pdf}), [])

    def test_lint_range_and_sign(self):
        cases = [("3.3V-5V", 5, True), ("4.3-5.5", 5.5, True), ("2.5 \u2013 5.5 V", 5.5, True),
                 ("2.5 - 5.5 V", 5.5, True), ("VOUT \u2013 5 V", 5, True), ("2.7V-5.5V", 5.5, True),
                 ("-5 V", 5, False), ("(-5 V", 5, False), ("to -5 V", 5, False), ("\u22125 V", 5, False),
                 ("-5 V", -5, True), ("(-5 V", -5, True), ("to -5 V", -5, True), ("(\u2212 5 V", -5, True),
                 ("5 V", -5, False), ("VOUT  5 V", -5, False), ("-15 V", -5, False), ("-5.5 V", -5, False),
                 ("10.47", 0.47, False), ("10", 1, False),
                 # 알려진 한계: 범위가 음수에 맞음, 앞은 띄우고 뒤는 붙인 범위의 양수 불일치
                 ("2.5 \u2013 5.5 V", -5.5, True), ("3.3V-5V", -5, True), ("2.5 -5.5", 5.5, False)]
        for q, v, ok in cases:
            pr = self.lint_ref(lambda r: (r["guidelines"][0].update(min=v),
                                          r["guidelines"][0]["source"].update(quote=q)))
            self.assertEqual(not any("수치가 quote에 없음" in x for x in pr), ok, (q, v, pr))
        sq = ds_ref._squash
        self.assertEqual(sq("Junction\u2010to\u00ad ambient"), "junction-to-ambient")
        self.assertEqual(sq("a\u2011b"), "a-b")
        self.assertEqual(sq("2.5 - 5.5 V"), "2.5 - 5.5 v")
        self.assertEqual(sq("VOUT -  5"), "vout - 5")

    def test_lint_typical_conditions_required(self):  # A7
        self.has(self.lint_ref(lambda r: r["typical"][0].pop("conditions_none")), "conditions_none")
        self.has(self.lint_ref(lambda r: (r["typical"][0].pop("conditions_none"),
                                          r["typical"][0].update(conditions={}))), "conditions_none")
        self.assertEqual(self.lint_ref(lambda r: (r["typical"][0].pop("conditions_none"), r["typical"][0].update(
            conditions={"vin": {"max": 5, "unit": "V"}}))), [])

    def test_lint_mpn_matches_folder(self):  # A9
        self.has(self.lint_ref(lambda r: r.update(mpn="Y1")), "ref: mpn 'Y1'이 폴더 이름 'X1'과 다름")
        e = ext()
        e["mpn"] = "Y1"
        write(self.d, "extract.yaml", e)
        self.has(ds_ref.lint(self.d), "extract: mpn 'Y1'이 폴더 이름 'X1'과 다름")

    def test_lint_strict(self):
        self.has(ds_ref.lint(self.d, strict=True), "미확인 quote")
        run = lambda *a: subprocess.run([sys.executable, str(SCRIPT), "lint", str(self.d), *a],
                                        capture_output=True, text=True, encoding="utf-8").returncode
        self.assertEqual((run("--strict"), run()), (1, 0))


class CalcTest(Base):
    def test_calc_recompute(self):
        r = self.calc(calc_doc())
        self.assertEqual(r["problems"], [])
        i = r["items"][0]
        self.assertAlmostEqual(i["value"], 0.3)
        self.assertAlmostEqual(i["limit_value"], 0.238)
        self.assertAlmostEqual(i["margin"], 0.062)
        self.assertEqual(i["verdict"], "pass")
        self.assertEqual(i["flags"], ["typ"])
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
                 "ref": {"mpn": MPN, "guideline": "g1"}, "observed": "o", "observed_source": "s",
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
        for sc in (0, -0.001, True, "x"):
            d = calc_doc(limit_value=0.0)
            d["checks"][0]["names"]["VDO"]["scale"] = sc
            self.has(self.calc(d)["problems"], "scale이 0보다 큰 유한한 수가 아님")

    def one(self, c):
        r = self.calc({"checks": [c]})
        return r, r["items"][0]

    def test_r4_name_kinds(self):
        r, i = self.one(r4({"A": VDO}, "A", 0.238))
        self.assertEqual((r["problems"], i["flags"]), ([], []))
        ceff = {"value": 0.047, "source": "x", "kind": "min"}
        r, i = self.one(r4({"CEFF_MIN": ceff}, "CEFF_MIN", 0.047, compare="ge", limit="0.01", limit_value=0.01))
        self.assertEqual((r["problems"], i["flags"]), ([], ["unchecked"]))
        no_kind = {"value": 0.047, "source": "x"}
        self.has(self.one(r4({"C": no_kind}, "C", 0.047, compare="ge", limit="0", limit_value=0))[0]["problems"], "kind(circuit|min|max|typ|curve)가 필요함")
        r, i = self.one(r4({"C": {**ceff, "kind": "curve"}}, "C", 0.047, compare="ge", limit="0", limit_value=0))
        self.assertEqual((r["problems"], i["flags"]), ([], ["typ", "unchecked"]))
        g = {"mpn": MPN, "guideline": "g1", "field": "min"}
        r, i = self.one(r4({"G": g}, "G", 0.47))
        self.assertEqual(r["problems"], [])
        self.assertAlmostEqual(i["value"], 0.47)
        self.assertEqual(i["flags"], [])
        self.has(self.one(r4({"G": {**g, "guideline": "zz"}}, "G", 0.47))[0]["problems"], "지침 'zz'이 없음")
        circ = {"value": 0.047, "source": "x", "kind": "circuit"}
        r, i = self.one(r4({"A": VDO, "C": circ}, "C", 0.047, compare="ge", limit="0", limit_value=0))
        self.has(r["problems"], "이름 A: 식의 결과에 영향이 없음")
        self.assertIsNone(i["verdict"])

    def test_r1_numeric(self):
        def r1(**kw):
            return chk("R1", **{"class": "rating", "ref": {"mpn": MPN, "row": "vin_absmax"},
                                "observed_source": "s", "observed_unit": "V", **kw})
        r, i = self.one(r1(observed_max=4.59, observed_min=3.0))
        self.assertEqual(r["problems"], [])
        self.assertAlmostEqual(i["margin"], 1.41)
        r, i = self.one(r1(observed_max=12))
        self.has(r["problems"], "violation")
        self.assertIsNone(i["verdict"])
        r, i = self.one(r1(observed_max=12, verdict="violation"))
        self.assertEqual((r["problems"], i["verdict"]), ([], "violation"))
        r, i = self.one(r1(observed="4.59 V"))
        self.assertEqual((r["problems"], i["flags"]), ([], ["unchecked"]))
        self.has(self.one(r1())[0]["problems"], "observed_min·observed_max(숫자) 또는 observed(글)가 필요함")
        self.has(self.one(r1(ref={"mpn": MPN, "row": "vout_nom"}, observed_max=1))[0]["problems"],
                 "줄 vout_nom에 max 칸이 없음")
        for v in ("info", "no_basis"):  # 숫자 R1은 info·no_basis로 적어도 다시 판정한다
            r, i = self.one(r1(observed_max=12, verdict=v, note="n"))
            self.has(r["problems"], "verdict가 pass|violation이어야 함")
            self.assertIsNone(i["verdict"])

    def test_r2_conditions(self):
        r = ref()
        r["typical"][0]["conditions"] = {"vin": {"min": 4.3, "max": 4.3, "unit": "V"}, "iout": {"max": 0.25, "unit": "A"}}
        write(self.d, "ref.yaml", r)
        ok_at = {"vin": [4.3, 4.3], "iout": [0, 0.2]}
        wide = {"vin": [3.0, 4.59], "iout": [0, 0.355]}

        def r2(**kw):
            return chk("R2", **{"ref": {"mpn": MPN, "typical": "fig", "part": "CIN"}, "same": True,
                                "observed": "o", "observed_source": "s", **kw})
        r4_ok = r4({"A": VDO}, "A", 0.238, id="r4_ok")
        other = r2(id="r2_other", at=ok_at)
        run = lambda *cs: self.calc({"checks": list(cs)})
        self.has(run(r2())["problems"], "at.vin: 전형 회로 조건이 있어")
        self.has(run(r2())["problems"], "at.iout: 전형 회로 조건이 있어")
        self.assertEqual(run(r2(verdict="info", note="사실"))["problems"], [])
        res = run(r2(at=ok_at))
        self.assertEqual(res["problems"], [])
        self.assertNotIn("outside", res["items"][0])
        self.has(run(r2(at=wide))["problems"], "pass이고 backed_by가 없음")
        res = run(r2(at=wide, backed_by=["r4_ok"]), r4_ok)
        self.assertEqual(res["problems"], [])
        self.assertEqual(res["items"][0]["outside"], ["vin", "iout"])
        not_backing = "같은 파일에서 판정이 pass인 R3·R4 항목이 아님"
        self.has(run(r2(at=wide, backed_by=["r2_other"]), other)["problems"], not_backing)
        self.has(run(r2(at=wide, backed_by=["nope"]))["problems"], not_backing)
        bad = r4({"A": VDO}, "A", 0.238, compare="ge", id="r4_bad")  # 적힌 pass, 다시 낸 판정 violation
        res = run(r2(at=wide, backed_by=["r4_bad"]), bad)
        self.has(res["problems"], "backed_by 'r4_bad': " + not_backing)
        self.assertIsNone(res["items"][0]["verdict"])
        self.has(run(r2(at=wide, backed_by=["r2"]))["problems"], "자기 자신을 가리킴")
        typ_backer = r4({"V": VOUT_TYP}, "V", 3.3, limit="10", limit_value=10, id="r4_typ")  # A6
        res = run(r2(at=wide, backed_by=["r4_ok", "r4_typ"]), r4_ok, typ_backer)
        self.assertEqual((res["problems"], res["items"][0]["flags"]), ([], ["typ"]))
        self.has(self.lint_ref(lambda r: r["typical"][0].update(conditions="Vin 4.3 V")), "fig.conditions가 매핑")
        for conds in ("Vin 4.3 V", {"vin": {"min": "4.3", "unit": "V"}}):  # 묶음 문제는 쓰는 항목을 실패로
            r = ref()
            r["typical"][0]["conditions"] = conds
            write(self.d, "ref.yaml", r)
            res = run(r2())
            self.has(res["problems"], f"calc r2: 묶음 {MPN}에 문제가 있음")
            self.assertEqual((res["items"][0]["verdict"], res["summary"]["error"]), (None, 1))

    def test_r2_pin_without_conditions(self):  # A8
        r = ref()
        r["typical"][0]["conditions"] = {"vin": {"min": 4.3, "max": 4.3, "unit": "V"}}
        r["typical"][0]["pins"].append({"pin": "GND", "connect": "접지", "quote": "EN to VIN", "page": 1,
                                        "conditions_apply": False})
        write(self.d, "ref.yaml", r)
        gnd = chk("R2", ref={"mpn": MPN, "typical": "fig", "pin": "GND"}, same=True, observed="o", observed_source="s")
        res = self.calc({"checks": [gnd]})
        self.assertEqual(res["problems"], [])
        self.assertNotIn("outside", res["items"][0])
        en = {**gnd, "ref": {"mpn": MPN, "typical": "fig", "pin": "EN"}}
        self.has(self.calc({"checks": [en]})["problems"], "at.vin")
        self.has(self.lint_ref(lambda r: r["typical"][0]["pins"][0].update(conditions_apply="no")),
                 "conditions_apply가 bool이 아님")

    def test_info_and_error_summary(self):
        info = chk("R3", ref={"mpn": MPN, "guideline": "g1"}, verdict="info", note="사실")
        r = self.calc({"checks": [info]})
        self.assertEqual(r["problems"], [])
        self.assertEqual((r["summary"]["info"], r["summary"]["pass"]), (1, 0))
        self.has(self.calc({"checks": [{**info, "note": ""}]})["problems"], "info인데 note(사유)가 없음")
        self.has(self.calc({"checks": [r4({"A": VDO}, "A", 0.238, verdict="info", note="n")]})["problems"],
                 "R4에는 info를 쓸 수 없음")
        s = self.calc({"checks": [r4({"A": VDO}, "A +", 0.238)]})["summary"]
        self.assertEqual((s["pass"], s["error"]), (0, 1))

    def test_summary_weak(self):
        doc = {"checks": [r4({"A": VDO}, "A", 0.238, id="a"),
                          r4({"V": VOUT_TYP}, "V", 3.3, limit="10", limit_value=10, id="b"),
                          chk("R1", id="c", ref={"mpn": MPN, "row": "vin_absmax"}, observed="o", observed_source="s")]}
        s = self.calc(doc)["summary"]
        self.assertEqual((s["pass"], s["pass_tool"], s["pass_weak"], s["typ"], s["unchecked"]), (3, 2, 2, 1, 1))
        p = self.tmp / "calc.yaml"
        r = subprocess.run([sys.executable, str(SCRIPT), "calc", str(p), "--ds", str(self.root)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.stdout.strip().splitlines()[-1],
                         "통과 3 (도구 재판정 2, 약한 근거 2: 전형·곡선 1, 대조 안 됨 1), 위반 0, 근거 없음 0, 사실 기록 0, 검사 실패 0")
        self.assertIn("b R4 rail pass", r.stdout)
        self.assertIn("[typ]", r.stdout)

    def test_r4_hand_constants(self):  # A1
        vmax = {"mpn": MPN, "row": "vin_absmax", "col": "max"}
        both = {"VMAX": vmax, "VDO": VDO}
        for names, expr, value, lim, lv in (({"VMAX": vmax}, "4.59", 4.59, "VMAX", 6),
                                            ({"VDO": VDO}, "VDO + 0.1", 0.338, "1.2", 1.2),
                                            (both, "-0.5 + VDO", -0.262, "VMAX", 6),
                                            (both, "VDO**2", 0.238 ** 2, "VMAX", 6)):
            r, i = self.one(r4(names, expr, value, limit=lim, limit_value=lv))
            self.assertEqual((r["problems"], i["flags"]), ([], ["unchecked"]), expr)
        for expr, value in (("VDO*1000 + 0", 238), ("VDO/0.01", 23.8), ("VDO*1e-3", 0.000238)):
            r, i = self.one(r4({"VDO": VDO}, expr, value, limit="1000", limit_value=1000))
            self.assertEqual((r["problems"], i["flags"]), ([], []), expr)

    def test_r4_name_without_effect(self):  # A2
        vmax = {"mpn": MPN, "row": "vin_absmax", "col": "max"}
        r, i = self.one(r4({"VMAX": vmax}, "VMAX*0 + 4.59", 4.59, limit="6", limit_value=6))
        self.has(r["problems"], "이름 VMAX: 식의 결과에 영향이 없음")
        self.assertIsNone(i["verdict"])
        self.has(self.one(r4({"A": VDO}, "A - A", 0))[0]["problems"], "이름 A: 식의 결과에 영향이 없음")
        zero = {"value": 0, "source": "x", "kind": "circuit"}  # 0이면 +1로 흔든다
        self.assertEqual(self.one(r4({"Z": zero, "A": VDO}, "Z + A", 0.238))[0]["problems"], [])
        self.assertEqual(self.one(r4({"A": VDO, "B": VDO}, "A", 0.238, limit="B*10", limit_value=2.38))[0]["problems"], [])

    def test_r4_scale_pow10(self):  # A3
        for sc, ok in ((2, False), (0.002, False), (1e-9, True), (1000, True), (1, True)):
            d = {"S": {**VDO, "scale": sc}}
            r, _ = self.one(r4(d, "S", 238 * sc, limit="1000", limit_value=1000))
            self.assertEqual(not any("scale이 10의 거듭제곱이 아님" in x for x in r["problems"]), ok, (sc, r["problems"]))

    def r1(self, **kw):
        return chk("R1", **{"class": "rating", "ref": {"mpn": MPN, "row": "vin_absmax"},
                            "observed_source": "s", "observed_unit": "V", **kw})

    def test_r1_table_and_unit(self):  # A4
        r, _ = self.one(self.r1(ref={"mpn": MPN, "row": "vdo"}, observed_max=100, observed_unit="mV"))
        self.has(r["problems"], "줄 vdo의 표가 정격·권장(abs_max|recommended)이 아님")
        self.has(self.one(self.r1(ref={"mpn": MPN, "row": "vdo"}, observed="100 mV"))[0]["problems"],
                 "줄 vdo의 표가 정격·권장")
        r, _ = self.one(self.r1(ref={"mpn": MPN, "row": "tj_roc"}, observed_min=3.0, observed_max=6.5))
        self.has(r["problems"], "observed_unit 'V'이 줄 tj_roc의 단위 '°C'와 다름")
        r, _ = self.one(self.r1(observed_min=0.003, observed_max=0.0046, observed_unit="kV"))
        self.has(r["problems"], "단위")
        c = self.r1(observed_min=3.0, observed_max=4.59)
        c.pop("observed_unit")
        self.has(self.one(c)[0]["problems"], "observed_unit이 비었음")
        r, i = self.one(self.r1(observed_min=3.0, observed_max=4.59, observed_unit=" V "))
        self.assertEqual((r["problems"], i["flags"]), ([], []))
        r, _ = self.one(self.r1(ref={"mpn": MPN, "row": "cin_roc"}, observed_min=1, observed_unit="μF"))
        self.assertEqual(r["problems"], [])
        self.has(self.one(self.r1(observed_max=4.59, observed_min=3.0, observed_unit="v"))[0]["problems"], "단위")

    def test_r1_one_sided(self):  # A4
        r, i = self.one(self.r1(observed_max=4.59))
        self.assertEqual((r["problems"], i["flags"], i["verdict"]), ([], ["unchecked"], "pass"))
        r, i = self.one(self.r1(ref={"mpn": MPN, "row": "fen_roc"}, observed_max=1, observed_unit="kHz"))
        self.assertEqual((r["problems"], i["flags"]), ([], []))

    def test_calc_runs_lint(self):
        r = ref()
        r["searched"] = ""
        write(self.d, "ref.yaml", r)
        res = self.calc(calc_doc())
        self.assertTrue(any(p.startswith(f"묶음 {MPN}: ref: searched") for p in res["problems"]), res["problems"])
        self.assertEqual((res["items"][0]["verdict"], res["summary"]["error"]), (None, 1))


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
        self.assertIn("통과 0 (도구 재판정 0, 약한 근거 0: 전형·곡선 0, 대조 안 됨 0), 위반 1, 근거 없음 1, 사실 기록 0, 검사 실패 0", r.stdout)
        d["checks"][0]["value"] = 9.0
        p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
        self.assertEqual(self.run_cli("calc", p, "--ds", self.root).returncode, 1)
        self.assertEqual(self.run_cli("calc", self.tmp / "none.yaml", "--ds", self.root).returncode, 2)
        self.assertEqual(self.run_cli("lint", self.d).returncode, 0)
        self.assertEqual(self.run_cli("lint", self.tmp / "none").returncode, 2)


if __name__ == "__main__":
    unittest.main()
