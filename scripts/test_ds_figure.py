"""ds_figure.py 시험 (설계 18장). 실행: python scripts/test_ds_figure.py
PDF가 필요한 시험은 PyMuPDF가 없으면 건너뛴다."""
import json
import shutil
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import yaml  # noqa: E402

import ds_figure as d  # noqa: E402

try:
    import pymupdf
except ImportError:
    pymupdf = None


class PureTest(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(d.norm("VIN ------------- −0.3V to 6.5V"), d.norm("VIN ---- -0.3V to 6.5V"))
        self.assertEqual(d.norm("1µF ≤ x"), "1fx")  # 기호 글꼴 문자는 버린다

    def test_to_base(self):
        self.assertAlmostEqual(d.to_base(215, "mV"), 0.215)
        self.assertAlmostEqual(d.to_base(2, "µA"), 2e-6)
        self.assertEqual(d.to_base(189.4, "°C/W"), 189.4)
        self.assertEqual(d.to_base(75, "dB"), 75)  # 접두어 + 기본 단위가 아니면 그대로
        self.assertIsNone(d.to_base("x", "V"))

    def test_check_cell_states(self):
        texts = [d.norm("Quiescent Current IQ 2 4 uA"), ""]
        ok = {"typ": 2, "max": 4, "unit": "µA", "page": 1, "quote": "Quiescent Current IQ 2 4"}
        self.assertEqual(d.check_cell(ok, texts)[0], "ok")
        self.assertEqual(d.check_cell({**ok, "max": 5}, texts)[0], "fail")        # 값이 quote에 없음
        self.assertEqual(d.check_cell({**ok, "quote": "IQ 9 9"}, texts)[0], "fail")  # 원문에 없음
        self.assertEqual(d.check_cell({**ok, "page": 3}, texts)[0], "fail")        # 쪽 범위 밖
        self.assertEqual(d.check_cell({**ok, "page": 2}, texts)[0], "no_text")
        self.assertEqual(d.check_cell(ok, None)[0], "fail")
        self.assertEqual(d.check_cell({"unresolved": True}, texts)[0], "unresolved")
        self.assertEqual(d.check_cell({"image": "a.png"}, texts)[0], "figure")
        self.assertEqual(d.check_cell({"value": "X", "from": "purchase"}, texts)[0], "external")
        lst = {"typ": 2, "page": 1, "quote": ["Quiescent Current", "IQ 2 4"]}
        self.assertEqual(d.check_cell(lst, texts)[0], "ok")

    def test_required_ids_exclude_calc(self):
        ids = d.required_ids("LDO")
        self.assertIn("iq", ids)
        self.assertIn("fig_typical", ids)
        self.assertNotIn("vin_hold", ids)
        self.assertNotIn("price", ids)

    def test_calc_conditions_win(self):
        cmp = {"part_class": "LDO", "parts": [{"mpn": "A"}],
               "conditions": {"vin_max": 4.2, "vout": 3.3, "iout_max": 0.5, "ta_max": 40},
               "rows": [{"id": "vdo", "cells": {"A": {"typ": 150, "max": 215, "unit": "mV"}}},
                        {"id": "iout_max", "cells": {"A": {"max": 600, "unit": "mA"}}},
                        {"id": "theta_ja", "cells": {"A": {"max": 200, "unit": "°C/W"}}}]}
        r = d.calc(cmp)
        self.assertAlmostEqual(r["vin_hold"]["A"][0], 3.515)
        self.assertAlmostEqual(r["tj"]["A"][0], 40 + 0.9 * 0.5 * 200)  # 부하 0.5A(조건), 정격 0.6A 아님

    def test_out_ok(self):
        P = d.REPO / "projects" / "p" / "02-PCB"
        self.assertTrue(d._out_ok(P / "_temp" / "R-1" / "verify.json"))
        self.assertTrue(d._out_ok(P / "05-Datasheet" / "compare_R-1.html"))
        self.assertFalse(d._out_ok(P / "05-Datasheet" / "parts_verified_R-1.yaml"))
        self.assertFalse(d._out_ok(P / "04-Project" / "x.html"))
        self.assertFalse(d._out_ok(d.REPO / "scripts" / "x.py"))
        self.assertFalse(d._out_ok(P / "_temp" / ".." / ".." / ".." / ".." / "scripts" / "x.py"))


@unittest.skipIf(pymupdf is None, "PyMuPDF 없음")
class PdfFlowTest(unittest.TestCase):
    def setUp(self):
        self.proj = d.REPO / "projects" / f"_dsfig_test_{uuid.uuid4().hex[:8]}"
        self.tmp = self.proj / "02-PCB" / "_temp" / "R-1"
        self.tmp.mkdir(parents=True)
        doc = pymupdf.open()
        pg = doc.new_page()
        pg.insert_text((50, 80), "Quiescent Current IQ ILOAD = 0mA 2 4 uA")
        pg.insert_text((50, 100), "Dropout Voltage VDO 310 530 mV")
        doc.save(str(self.tmp / "a.pdf"))
        rows = [{"id": "iq", "cells": {"A": {"typ": 2, "max": 4, "unit": "µA", "page": 1, "quote": "Quiescent Current IQ ILOAD = 0mA 2 4"}}},
                {"id": "vdo", "cells": {"A": {"typ": 310, "max": 530, "unit": "mV", "page": 1, "quote": "Dropout Voltage VDO 310 530"}}}]
        self.cmp = {"req_id": "R-1", "part_class": "LDO", "parts": [{"mpn": "A", "pdf": str(self.tmp / "a.pdf")}],
                    "conditions": {"vin_max": 4.2, "vout": 3.3, "iout_max": 0.5, "ta_max": 40},
                    "codex": {"status": "done"}, "rows": rows}
        self.path = self.tmp / "compare.yaml"
        self.path.write_text(yaml.safe_dump(self.cmp, allow_unicode=True), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.proj, ignore_errors=True)  # 시험이 만든 임시 프로젝트만 지운다

    def test_verify_missing_rows(self):
        r = d.verify(self.path)
        self.assertEqual(r["counts"], {"ok": 2})
        self.assertIn("abs_max", r["missing_rows"])
        self.assertFalse(r["ok"])
        self.assertTrue((self.tmp / "verify.json").is_file())

    def test_diff_unit_conversion(self):
        cx = json.loads(json.dumps(self.cmp))
        cx["rows"][1]["cells"]["A"].update(typ=0.31, max=0.53, unit="V")   # 같은 값, 다른 단위
        cx["rows"][0]["cells"]["A"]["max"] = 5                              # 다른 값
        cp = self.tmp / "codex_compare.yaml"
        cp.write_text(yaml.safe_dump(cx, allow_unicode=True), encoding="utf-8")
        r = d.diff(self.path, cp)
        self.assertEqual(r["same"], 1)
        self.assertEqual([m["cell"] for m in r["mismatch"]], ["iq|A"])

    def test_html_requires_records(self):
        out = self.proj / "02-PCB" / "05-Datasheet" / "compare_R-1.html"
        with self.assertRaises(SystemExit):
            d.build_html(self.path, out)          # verify.json 없음
        d.verify(self.path)
        with self.assertRaises(SystemExit):
            d.build_html(self.path, out)          # codex done인데 diff.json 없음
        cx = json.loads(json.dumps(self.cmp))
        cx["rows"][0]["cells"]["A"]["max"] = 5
        cp = self.tmp / "codex_compare.yaml"
        cp.write_text(yaml.safe_dump(cx, allow_unicode=True), encoding="utf-8")
        d.diff(self.path, cp)
        msg = d.build_html(self.path, out)
        self.assertIn("남은 불일치 1", msg)
        html = out.read_text(encoding="utf-8")
        self.assertIn("불일치 — Codex: 2 typ / 5 max", html)
        self.assertIn("3.83", html)  # vin_hold = 3.3 + 0.53


if __name__ == "__main__":
    unittest.main()
