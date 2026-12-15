"""ds_figure.py 시험 (설계 18장). 실행: python scripts/test_ds_figure.py
PDF가 필요한 시험은 PyMuPDF가 없으면 건너뛴다."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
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
        self.assertIn("pkg_h", ids)
        self.assertNotIn("price", ids)

    def test_subclass_and_pair_rows(self):
        self.assertIn("pin_pitch", d.required_ids("Connector", subclass="PinHeader"))
        self.assertNotIn("pin_pitch", d.required_ids("Connector", subclass="USB-C"))
        self.assertNotIn("pin_pitch", d.required_ids("Connector"))  # subclass 없는 옛 표는 그대로
        ids = d.required_ids("Pair", pair_kind="speaker_amp")
        self.assertIn("amp_pout_at_load", ids)
        self.assertNotIn("match_verdict", ids)  # 판정 행은 calc: review라 필수 아님
        self.assertIn("shaft_len", d.required_ids("Pair", pair_kind="encoder_switch"))

    def test_same_ignores_fields_and_notation(self):
        self.assertTrue(d._same({"max": 600, "unit": "mA"}, {"value": 600, "unit": "mA"}))          # 필드만 다름
        self.assertTrue(d._same({"min": 14, "typ": 25, "max": 31, "unit": "µA"}, {"typ": 25, "max": 31, "unit": "µA"}))
        self.assertTrue(d._same({"min": -0.3, "max": 6.5, "unit": "V"}, {"value": "VIN: −0.3V to 6.5V; TJ 150°C"}))
        self.assertTrue(d._same({"value": "TSOT-23-5"}, {"value": "TSOT-23-5", "page": 1}))
        self.assertTrue(d._same({"typ": 0.31, "unit": "V"}, {"value": "310mV"}))
        self.assertFalse(d._same({"typ": 2, "max": 4, "unit": "µA"}, {"typ": 2, "max": 5, "unit": "µA"}))
        self.assertFalse(d._same({"value": "Richtek"}, {"value": "TI"}))

    def test_nums_format(self):
        self.assertEqual(d._nums({"min": -0.3, "max": 6.5, "unit": "V"}), "-0.3~6.5 V")
        self.assertEqual(d._nums({"typ": 2, "max": 4, "unit": "µA"}), "2 µA (typ) / 4 µA (max)")

    def test_load_keeps_notation(self):
        p = d.REPO / "projects" / f"_dsfig_n_{uuid.uuid4().hex[:8]}.yaml"
        try:
            p.write_text("a: {min: 0.700, max: 3.000, unit: mm}", encoding="utf-8")
            c = d.load(p)
            self.assertEqual(d._nums(c["a"]), "0.700~3.000 mm")
            self.assertIn("3.000", yaml.safe_dump(c))
        finally:
            p.unlink()

    def test_check_cell_figure_read_and_inch(self):
        d_ = d.REPO / "projects" / f"_dsfig_f_{uuid.uuid4().hex[:8]}"
        d_.mkdir()
        try:
            (d_ / "pkg.png").write_bytes(b"png")
            fig = {"typ": 7.3, "unit": "mm", "page": 2, "loc": "Fig 3", "figure": "pkg.png"}
            self.assertEqual(d.check_cell(fig, [""], d_)[0], "figure_read")
            self.assertEqual(d.check_cell(fig, [""], d_, "pkg_l")[0], "figure_read")
            self.assertEqual(d.check_cell(fig, [""], d_, "iq")[0], "fail")                  # pkg_* 밖 행
            self.assertEqual(d.check_cell({**fig, "quote": "q"}, [""], d_, "pkg_l")[0], "fail")  # quote와 같이 못 씀
            self.assertEqual(d.check_cell({**fig, "figure": "../x.png"}, [""], d_)[0], "fail")   # 폴더 밖
            self.assertEqual(d.check_cell({**fig, "figure": str(d_ / "pkg.png")}, [""], d_)[0], "fail")  # 절대 경로
            self.assertEqual(d.check_cell({**fig, "figure": "none.png"}, [""], d_)[0], "fail")  # 조각 파일 없음
            self.assertEqual(d.check_cell({"unit": "mm", "figure": "pkg.png"}, [""], d_)[0], "fail")  # 값 없음
            self.assertIn("data:image/png", d._cell_html(fig, "figure_read", d_, 0))  # 값 옆에 조각 그림
        finally:
            shutil.rmtree(d_, ignore_errors=True)
        texts = [d.norm("Pitch .137 [3.48]")]
        inch = {"value": 3.48, "unit": "mm", "inch": ".137", "page": 1, "quote": "Pitch .137"}
        self.assertEqual(d.check_cell(inch, texts)[0], "ok")
        self.assertEqual(d.check_cell({**inch, "value": 3.6}, texts)[0], "fail")      # 환산 값 불일치
        self.assertEqual(d.check_cell({**inch, "inch": ".138"}, texts)[0], "fail")     # quote에 없음
        self.assertIn("(원문 .137 in)", d._cell_html(inch, "ok", Path("."), 0))
        self.assertTrue(d._same(inch, {"value": 3.4798, "unit": "mm", "inch": ".137"}))

    def test_battery_calc(self):
        def cell(v):
            return {"value": v, "unit": "mm", "page": 1, "quote": "q"}
        def row(i, **v):
            return {"id": i, "cells": {m: {"value": x, "unit": "mm" if i != "capacity_mah" else "mAh"} for m, x in v.items()}}
        cmp = {"part_class": "Battery", "parts": [{"mpn": "S"}, {"mpn": "B"}],
               "conditions": {"battery_envelope_mm": [40, 20, 6], "runtime_h": 8, "avg_current_ma": 100},
               "rows": [row("pkg_l", S=30, B=50), row("pkg_w", S=20, B=20), row("pkg_h", S=5, B=5),
                        row("capacity_mah", S=500, B=2000)]}
        got = d.battery_calc(cmp)
        self.assertEqual(d.rules()["battery"]["discharge_margin"], 0.8)   # 값은 규칙 파일에서
        self.assertEqual(got["S"]["required_mah"], 1000.0)               # 8 * 100 / 0.8
        self.assertTrue(got["S"]["fits_envelope"])
        self.assertFalse(got["B"]["fits_envelope"])
        self.assertEqual(got["S"]["capacity_margin"], -500.0)
        self.assertEqual(got["B"]["capacity_margin"], 1000.0)
        rot = json.loads(json.dumps(cmp))                                 # L·W 회전 허용: 20x40 부품도 40x20 공간에
        rot["rows"][0]["cells"]["S"]["value"], rot["rows"][1]["cells"]["S"]["value"] = 20, 40
        self.assertTrue(d.battery_calc(rot)["S"]["fits_envelope"])
        self.assertEqual(d.battery_picks(cmp), {"space": "S", "capacity": "B"})
        nort = json.loads(json.dumps(cmp))
        del nort["conditions"]["runtime_h"]                               # 사용 시간 없음: unresolved + 경고
        got = d.battery_calc(nort)
        self.assertIsNone(got["S"]["required_mah"])
        self.assertTrue(d.battery_warnings(nort))
        self.assertIn("required_mah", d._battery_html(nort, ["S", "B"]))
        self.assertIn("PART-K-BAT01", d._battery_html(cmp, ["S", "B"]))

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
        self.cmp = {"req_id": "R-1", "part_class": "LDO", "parts": [{"mpn": "A", "pdf": str(self.tmp / "a.pdf"), "url": "https://x.example/a.pdf"}],
                    "conditions": {"vin_max": 4.2, "vout": 3.3, "iout_max": 0.5, "ta_max": 40},
                    "recommend": {"mpn": "A", "reason": "IQ 최저"},
                    "considered": [{"mpn": x, "manufacturer": "m", "datasheet": f"https://x.example/{x}.pdf", "reason": "r"} for x in ("A", "B", "C")],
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
        self.assertEqual(r["form"], [])
        self.cmp["considered"].pop()
        self.cmp["considered"][0].pop("datasheet")   # 데이터시트 없는 검토 부품은 안 됨
        self.cmp.pop("recommend")
        self.path.write_text(yaml.safe_dump(self.cmp, allow_unicode=True), encoding="utf-8")
        self.assertEqual(len(d.verify(self.path)["form"]), 3)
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
        self.assertIn("불일치 1", msg)
        html = out.read_text(encoding="utf-8")
        self.assertIn('<a class="mis" href="#mis-1">불일치</a>', html)   # 칸에는 표시·링크만
        self.assertIn('<li id="mis-1">', html)                          # 사유는 맨 아래
        self.assertIn("Codex: 2 µA (typ) / 5 µA (max)", html)
        self.assertIn("최종 추천: <b>A</b>", html)
        self.assertNotIn("VIN max", html)                                # 조건 표 없음
        self.assertIn(f'href="{(self.tmp / "a.pdf").resolve().as_uri()}#page=1"', html)  # 쪽 → 로컬 PDF 그 쪽
        self.assertIn('href="https://x.example/a.pdf#page=1"', html)      # 폰용 web 링크
        self.assertNotIn("검증 기록", html)


    def test_verify_interface_requires_package_dims(self):
        self.cmp["interface"] = True
        self.path.write_text(yaml.safe_dump(self.cmp, allow_unicode=True), encoding="utf-8")
        form = d.verify(self.path)["form"]
        self.assertEqual(len([f for f in form if "interface 부품 A" in f]), 3)    # pkg_l/w/h 없음
        (self.tmp / "pkg.png").write_bytes(b"png")
        fig = {"typ": 7, "unit": "mm", "page": 1, "loc": "Fig", "figure": "pkg.png"}
        self.cmp["rows"] += [{"id": "pkg_l", "cells": {"A": fig}}, {"id": "pkg_w", "cells": {"A": {"unresolved": True}}},
                             {"id": "pkg_h", "cells": {"A": fig}}]
        self.path.write_text(yaml.safe_dump(self.cmp, allow_unicode=True), encoding="utf-8")
        r = d.verify(self.path)
        self.assertEqual([f for f in r["form"] if "interface" in f], [f"interface 부품 A: pkg_w 데이터시트 값 필요 (unresolved·빈 칸 불가: 도면 그림은 figure 칸으로)"])
        self.assertEqual(r["cells"]["pkg_l|A"]["status"], "figure_read")
        self.cmp["interface"] = False   # interface가 아니면 기존대로
        self.path.write_text(yaml.safe_dump(self.cmp, allow_unicode=True), encoding="utf-8")
        self.assertEqual([f for f in d.verify(self.path)["form"] if "interface" in f], [])

    def test_diff_compares_figure_read(self):
        (self.tmp / "pkg.png").write_bytes(b"png")
        self.cmp["rows"] = [{"id": "pkg_l", "cells": {"A": {"typ": 7, "unit": "mm", "page": 1, "loc": "Fig", "figure": "pkg.png"}}}]
        self.path.write_text(yaml.safe_dump(self.cmp, allow_unicode=True), encoding="utf-8")
        cp = self.tmp / "codex_compare.yaml"
        cp.write_text(yaml.safe_dump({"rows": [{"id": "pkg_l", "cells": {"A": {"typ": 7.5, "unit": "mm"}}}]}), encoding="utf-8")
        self.assertEqual([m["cell"] for m in d.diff(self.path, cp)["mismatch"]], ["pkg_l|A"])
        cp.write_text(yaml.safe_dump({"rows": [{"id": "pkg_l", "cells": {"A": {"typ": 7, "unit": "mm"}}}]}), encoding="utf-8")
        self.assertEqual(d.diff(self.path, cp)["same"], 1)

    def test_write_specs_approved_only(self):
        pv = {"req_id": "R-1", "parts": [
            {"mpn": "A", "order_mpn": "A/TR", "verdict": "pass", "approval": {"by": "user", "decision": "approved", "date": "2026-12-04", "note": "5V"}},
            {"mpn": "B", "verdict": "pass", "approval": {"by": "pending"}}]}
        (self.proj / "02-PCB" / "05-Datasheet").mkdir(parents=True)
        (self.proj / "02-PCB" / "05-Datasheet" / "pv.yaml").write_text(yaml.safe_dump(pv), encoding="utf-8")
        got = d.write_specs(self.proj, "02-PCB/05-Datasheet/pv.yaml")
        self.assertEqual(got, ["02-PCB/05-Datasheet/specs/A-TR.yaml"])      # 승인 부품만, '/'는 '-'
        doc = yaml.safe_load((self.proj / got[0]).read_text(encoding="utf-8"))
        self.assertEqual(doc["spec"]["Quiescent Current (IQ)"], "2 µA (typ) / 4 µA (max) | p.1")
        self.assertEqual(doc["approval"], "2026-12-04 user 5V")

    def test_pair_verify_uses_member_pdfs(self):
        pm = pymupdf.open()
        pm.new_page().insert_text((50, 80), "Rated Power 3 W Impedance 4 ohm")
        pm.save(str(self.tmp / "spk.pdf"))
        cmp = {"part_class": "Pair", "pair": True, "pair_kind": "speaker_amp", "parts": [{"mpn": "P1"}],
               "members": [{"mpn": "SPK", "pdf": str(self.tmp / "spk.pdf")}],
               "recommend": {"mpn": "P1", "reason": "r"},
               "considered": [{"mpn": x, "datasheet": "https://x/y.pdf"} for x in "abc"],
               "rows": [{"id": "spk_rated_power", "cells": {"P1": {"mpn": "SPK", "value": 3, "unit": "W", "page": 1, "quote": "Rated Power 3 W"}}},
                        {"id": "spk_impedance", "cells": {"P1": {"mpn": "SPK", "value": 9, "unit": "ohm", "page": 1, "quote": "Impedance 4 ohm"}}}]}
        f = self.tmp / "pair.yaml"
        f.write_text(yaml.safe_dump(cmp), encoding="utf-8")
        r = d.verify(f)
        self.assertEqual(r["cells"]["spk_rated_power|P1"]["status"], "ok")
        self.assertEqual(r["cells"]["spk_impedance|P1"]["status"], "fail")  # 9는 quote에 없음
        self.assertEqual(r["form"], [])  # pair는 열 url 없어도 됨

    def test_pair_without_members_clear_error(self):
        f = self.tmp / "pair.yaml"
        f.write_text(yaml.safe_dump({"part_class": "Pair", "pair": True, "pair_kind": "speaker_amp", "parts": [{"mpn": "P1"}], "rows": []}), encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            d.verify(f)
        self.assertIn("members", str(cm.exception))

    def test_pair_verify_skips_considered_and_recommend(self):  # 조합 그룹: considered·recommend 없이 form 통과
        pm = pymupdf.open()
        pm.new_page().insert_text((50, 80), "Rated Power 3 W")
        pm.save(str(self.tmp / "spk2.pdf"))
        cmp = {"part_class": "Pair", "pair": True, "pair_kind": "speaker_amp", "parts": [{"mpn": "SPK+AMP"}],
               "members": [{"mpn": "SPK", "pdf": str(self.tmp / "spk2.pdf")}],
               "rows": [{"id": "spk_rated_power", "cells": {"SPK+AMP": {"mpn": "SPK", "value": 3, "unit": "W", "page": 1, "quote": "Rated Power 3 W"}}}]}
        f = self.tmp / "pair2.yaml"
        f.write_text(yaml.safe_dump(cmp), encoding="utf-8")
        self.assertEqual(d.verify(f)["form"], [])

    def test_pair_diff_checks_cell_mpn(self):
        base = {"part_class": "Pair", "pair": True, "pair_kind": "speaker_amp", "parts": [{"mpn": "P1"}]}
        cell = {"mpn": "SPK", "value": 3, "unit": "W", "page": 1}
        a, b = self.tmp / "a.yaml", self.tmp / "b.yaml"
        a.write_text(yaml.safe_dump({**base, "rows": [{"id": "spk_rated_power", "cells": {"P1": cell}}]}), encoding="utf-8")
        b.write_text(yaml.safe_dump({**base, "rows": [{"id": "spk_rated_power", "cells": {"P1": {**cell, "mpn": "OTHER"}}}]}), encoding="utf-8")
        self.assertEqual(len(d.diff(a, b)["mismatch"]), 1)  # 값은 같아도 출처 부품이 다르면 불일치
        b.write_text(yaml.safe_dump({**base, "rows": [{"id": "spk_rated_power", "cells": {"P1": cell}}]}), encoding="utf-8")
        self.assertEqual((len(d.diff(a, b)["mismatch"]), d.diff(a, b)["same"]), (0, 1))

    def test_write_specs_group_dirs(self):  # 분류별 그룹 폴더도 사양 요약을 만든다
        g = self.tmp / "compare_LDO"
        g.mkdir()
        shutil.move(str(self.path), str(g / "compare.yaml"))
        pv = {"req_id": "R-1", "parts": [{"mpn": "A", "verdict": "pass", "approval": {"by": "user", "decision": "approved", "date": "2026-12-05"}}]}
        (self.proj / "02-PCB" / "05-Datasheet").mkdir(parents=True)
        (self.proj / "02-PCB" / "05-Datasheet" / "pv.yaml").write_text(yaml.safe_dump(pv), encoding="utf-8")
        got = d.write_specs(self.proj, "02-PCB/05-Datasheet/pv.yaml")
        self.assertEqual(got, ["02-PCB/05-Datasheet/specs/A.yaml"])
        self.assertEqual(yaml.safe_load((self.proj / got[0]).read_text(encoding="utf-8"))["source"], "compare_R-1_LDO.html")


def _grid_pdf(path, pages):
    """시험용 PDF. pages: [{"lines": [제목 글자…], "grid": 줄×칸 글자 목록 또는 None}]. 격자는 draw_line으로 그린다."""
    doc = pymupdf.open()
    for spec in pages:
        pg = doc.new_page()
        for i, t in enumerate(spec.get("lines") or []):
            pg.insert_text((50, 60 + 14 * i), t, fontsize=11)
        g = spec.get("grid")
        if g:
            x0, y0, cw, rh = 50, 200, 100, 24
            nr, nc = len(g), len(g[0])
            for r in range(nr + 1):
                pg.draw_line((x0, y0 + r * rh), (x0 + nc * cw, y0 + r * rh))
            nov = spec.get("nov") or {}  # {줄 번호: 그 줄에서 세로선을 빼는 경계 번호들} (합쳐진 칸 흉내)
            for c in range(nc + 1):
                for r in range(nr):
                    if c not in nov.get(r, ()):
                        pg.draw_line((x0 + c * cw, y0 + r * rh), (x0 + c * cw, y0 + (r + 1) * rh))
            for r, row in enumerate(g):
                for c, t in enumerate(row):
                    if t:
                        pg.insert_text((x0 + c * cw + 4, y0 + r * rh + 16), t, fontsize=9)
        for x, y, t in spec.get("words") or []:
            pg.insert_text((x, y), t, fontsize=9)
    doc.save(str(path))
    doc.close()


GRID = [["Parameter", "Min", "Typ", "Max"], ["VIN", "1.0", "", "6.0"], ["IQ", "2", "3", "4"]]
STD = ["Absolute Maximum Ratings", "Recommended Operating Conditions", "Thermal Information",
       "Electrical Characteristics", "Pin Functions"]


def _run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = d.main(list(argv))
    return rc, out.getvalue() + err.getvalue()


@unittest.skipIf(pymupdf is None, "PyMuPDF 없음")
class TablesTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.pdf = self.dir / "t.pdf"
        _grid_pdf(self.pdf, [
            {"lines": STD},  # 목차: 표 없음
            {"lines": ["Absolute Maximum Ratings"], "grid": GRID},
            {"lines": ["Electrical Characteristics"], "grid": GRID},
            {"lines": ["Electrical Characteristics (continued)"], "grid": GRID},
        ])

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_tables_rows_and_empty_cells(self):
        t = d.tables(self.pdf, 1 + 1)
        self.assertEqual(len(t), 1)
        rows = t[0]["rows"]
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(len(r) == 4 for r in rows))
        self.assertEqual(rows[1], ["VIN", "1.0", "", "6.0"])
        self.assertEqual(rows[2], ["IQ", "2", "3", "4"])

    def test_tables_none(self):
        self.assertEqual(d.tables(self.pdf, 1), [])
        rc, out = _run("tables", str(self.pdf), "1")
        self.assertEqual(rc, 1)
        self.assertIn("표 없음", out)
        rc, out = _run("tables", str(self.pdf), "2")
        self.assertEqual(rc, 0)
        self.assertIn("# 표 1 (3줄 × 4칸", out)
        self.assertIn("VIN | 1.0 |  | 6.0", out)

    def test_sections_skip_toc_and_follow_continued(self):
        got = {s["title"]: s["pages"] for s in d.sections(self.pdf)}
        self.assertEqual(got, {"Absolute Maximum Ratings": [2], "Electrical Characteristics": [3, 4]})

    def test_extract_yaml_and_not_found(self):
        r = d.extract(self.pdf)
        self.assertEqual(r["sections"], [{"title": "Absolute Maximum Ratings", "pages": [2]},
                                         {"title": "Electrical Characteristics", "pages": [3, 4]}])
        self.assertEqual([p["page"] for p in r["pages"]], [2, 3, 4])
        self.assertIn("Thermal Information", r["not_found"])
        self.assertRegex(r["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(r["page_count"], 4)

    def test_extract_cli_writes_allowed_path(self):
        proj = d.REPO / "projects" / f"_dsfig_t_{uuid.uuid4().hex[:8]}"
        ds = proj / "02-PCB" / "05-Datasheet" / "X1"
        try:
            rc, out = _run("extract", str(self.pdf), str(ds / "X1.tables.yaml"))
            self.assertEqual(rc, 0, out)
            self.assertEqual(yaml.safe_load((ds / "X1.tables.yaml").read_text(encoding="utf-8"))["page_count"], 4)
            rc, out = _run("extract", str(self.pdf), str(ds / "other.yaml"))
            self.assertEqual(rc, 1)
            self.assertIn("쓰기 금지 경로", out)
        finally:
            shutil.rmtree(proj, ignore_errors=True)

    def test_merged_cells_are_split_by_column_position(self):
        g = [["Parameter", "Min", "Typ", "Max"], ["A", "1.0", "", "6.0"], ["B", "", "", "4"], ["C", "", "3", ""]]
        _grid_pdf(self.dir / "m.pdf", [{"lines": ["x"], "grid": g, "nov": {1: {2, 3}, 2: {2, 3}, 3: {2, 3}}}])
        t = d.tables(self.dir / "m.pdf", 1)
        self.assertEqual(len(t), 1)
        self.assertNotIn("merged", t[0])
        self.assertEqual(t[0]["rows"], g)

    def test_section_needs_heading_line(self):
        _grid_pdf(self.dir / "h.pdf", [
            {"lines": ["see the Electrical Characteristics table for details"], "grid": GRID},   # 본문 언급
            {"lines": ["6.5 Electrical Characteristics (continued)"], "grid": GRID}])
        self.assertEqual(d.sections(self.dir / "h.pdf"), [{"title": "Electrical Characteristics", "pages": [2]}])

    def _tab(self, name, pages):
        _grid_pdf(self.dir / name, pages)
        return d.tables(self.dir / name, 1)

    def test_word_on_boundary_is_whole_and_flagged(self):
        g = [["Parameter", "Min", "Typ", "Max"], ["VIN", "", "", ""], ["IQ", "2", "3", "4"]]
        t = self._tab("w.pdf", [{"lines": ["x"], "grid": g, "words": [(338, 240, "125")]}])[0]  # 경계 x=350을 가로지름
        self.assertTrue(t["unreliable"])
        self.assertIn("열 경계가 낱말을 가름", t["reason"])
        cells = [c for r in t["rows"] for c in r]
        self.assertIn("125", cells)
        self.assertFalse({"12", "5"} & set(cells))

    def test_unreliable_flags(self):
        g = [["A", "1.0", "", "6.0"], ["B", "", "", "4"], ["C", "1", "2", "3"], ["D", "1", "2", "3"]]
        everything = {r: {1, 2, 3} for r in range(4)}
        t = self._tab("h.pdf", [{"lines": ["x"], "grid": g, "nov": everything}])
        self.assertTrue(not t or t[0].get("unreliable"))  # 세로선도 머리 줄도 없음
        t = self._tab("f.pdf", [{"lines": ["x"], "grid": g, "nov": {0: {2, 3}}}])[0]  # 첫 줄이 합쳐진 칸
        self.assertIn("합쳐진 칸", t["reason"])
        t = self._tab("a.pdf", [{"lines": ["x"], "grid": [["Parameter", "MIN TYP MAX", "", "UNIT"], ["VIN", "2.5 5.5", "", "V"], ["IQ", "1", "2", "mA"], ["X", "1", "2", "mA"]],
                                 "nov": {0: {2, 3}, 1: {2, 3}}}])[0]
        self.assertIn("MIN·TYP·MAX가 합쳐짐", t["reason"])
        self.assertTrue(d._is_list([["a", ""], ["", "b"]]))  # PyMuPDF가 목록을 표로 잡는 PDF는 못 만들어 함수만 시험
        self.assertFalse(d._is_list([["a", "1"], ["", "b"]]))
        t = self._tab("ok.pdf", [{"lines": ["x"], "grid": GRID}])[0]
        self.assertNotIn("unreliable", t)

    def test_full_span_subheading_stays_whole(self):
        g = [["Parameter", "Min", "Typ", "Max"], ["INPUT CURRENTS AND OTHERS HERE", "", "", ""], ["IQ", "2", "3", "4"]]
        t = self._tab("s.pdf", [{"lines": ["x"], "grid": g, "nov": {1: {1, 2, 3}}}])[0]
        self.assertEqual(t["rows"][1], ["INPUT CURRENTS AND OTHERS HERE", "", "", ""])

    def test_heading_tails_and_prose(self):
        for ok in ("Electrical Characteristics: VIN = 3.3 V", "6.5 Electrical Characteristics, TJ = 25C",
                   "Electrical Characteristics (VDD = 3.3 V)", "Electrical Characteristics for VIN=5V",
                   "ESD Ratings\u2014JEDEC Specification"):
            self.assertIsNotNone(d._std_title(ok), ok)
        for bad in ("Table 3 shows the Electrical Characteristics", "see the Electrical Characteristics table"):
            self.assertIsNone(d._std_title(bad), bad)

    def test_continuation_stops(self):
        _grid_pdf(self.dir / "c.pdf", [
            {"lines": ["Electrical Characteristics"], "grid": GRID},
            {"lines": ["more"], "grid": GRID},                                # 이어짐
            {"lines": ["6.6 Typical Characteristics"], "grid": GRID},         # 다른 번호 제목
            {"lines": ["more"], "grid": GRID}])
        self.assertEqual(d.sections(self.dir / "c.pdf"), [{"title": "Electrical Characteristics", "pages": [1, 2]}])
        _grid_pdf(self.dir / "c2.pdf", [{"lines": ["Electrical Characteristics"], "grid": GRID},
                                        {"lines": ["more"], "grid": [["a", "b"], ["c", "d"]]}])  # 칸 수가 다름
        self.assertEqual(d.sections(self.dir / "c2.pdf"), [{"title": "Electrical Characteristics", "pages": [1]}])

    def test_list_of_tables_page_skipped(self):
        _grid_pdf(self.dir / "lt.pdf", [{"lines": ["List of Tables", "Electrical Characteristics"], "grid": GRID}])
        self.assertEqual(d.sections(self.dir / "lt.pdf"), [])

    def test_page_range_error(self):
        for n in ("0", "9"):
            rc, out = _run("tables", str(self.pdf), n)
            self.assertEqual(rc, 1)
            self.assertIn("쪽 번호 범위 밖", out)

    def test_scanned_pdf_is_error(self):
        doc = pymupdf.open()
        doc.new_page()
        doc.save(str(self.dir / "s.pdf"))
        for cmd in (("tables", str(self.dir / "s.pdf"), "1"), ("extract", str(self.dir / "s.pdf"))):
            rc, out = _run(*cmd)
            self.assertEqual(rc, 1)
            self.assertIn("글자 없음", out)


if __name__ == "__main__":
    unittest.main()
