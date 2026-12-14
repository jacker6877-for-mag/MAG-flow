import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scripts import sch_check as sc
from scripts.sch_block import KICAD_CLI

FIX = Path(__file__).parent / "fixtures" / "sch"


def net(parts, nets):
    return {"parts": parts, "nets": nets}


def P(v, fp="Capacitor_SMD:C_0603_1608Metric"):
    return {"value": v, "footprint": fp, "lib": "Device"}


OK_ERC = {"sheets": []}
R0603 = "Resistor_SMD:R_0603_1608Metric"


def by(res, rule):
    return [i for i in res["items"] if i["rule"] == rule]


class SchCheck(unittest.TestCase):
    def test_missing_erc_is_L1(self):  # Review Focus 5
        r = sc.evaluate(net({"R1": P("10K")}, {}), None, set())
        self.assertFalse(r["pass"])
        self.assertEqual(by(r, "ERC")[0]["status"], "L1")

    def test_erc_error_is_L1_warning_is_not(self):
        e = {"sheets": [{"violations": [{"severity": "warning", "type": "x"}]}]}
        self.assertEqual([(i["status"], i["msg"]) for i in by(sc.evaluate(net({"R1": P("10K", R0603)}, {}), e, set()),
                                                                 "ERC")], [("info", "ERC 경고 1건")])
        e["sheets"][0]["violations"].append({"severity": "error", "type": "pin_not_connected"})
        self.assertEqual(by(sc.evaluate(net({"R1": P("10K", R0603)}, {}), e, set()), "ERC")[0]["status"], "L1")

    def test_erc_without_sheets_is_L1(self):  # m1
        it = by(sc.evaluate(net({"R1": P("10K", R0603)}, {}), {}, set()), "ERC")
        self.assertEqual([(i["status"], i["msg"]) for i in it], [("L1", "ERC 결과 형식 이상")])

    def test_empty_netlist_is_L1(self):  # Review Focus 5
        self.assertEqual(by(sc.evaluate(net({}, {}), OK_ERC, set()), "NET")[0]["status"], "L1")

    def test_empty_footprint_is_L1(self):
        r = sc.evaluate(net({"R1": P("10K", "")}, {}), OK_ERC, set())
        self.assertEqual(by(r, "FP")[0]["refs"], ["R1"])

    def test_tbd_without_footprint_is_not_FP(self):  # I2
        r = sc.evaluate(net({"U2": P("TBD-load_switch", ""), "R1": P("10K", "")}, {}), OK_ERC, set())
        self.assertEqual(by(r, "FP")[0]["refs"], ["R1"])
        r = sc.evaluate(net({"U2": P("TBD-load_switch", "")}, {}), OK_ERC, set())
        self.assertEqual(by(r, "FP"), [])
        self.assertEqual([(i["status"], i["msg"]) for i in by(r, "SCH-S08")], [("info", "TBD-load_switch: 승인 대기")])
        self.assertTrue(r["pass"], r)

    def test_rail_needs_three_caps(self):
        n = net({"C1": P("10uF"), "C2": P("100nF"), "C3": P("N.C(1nF)")},
                {"VDD_ESP32": [("C1", "1"), ("C2", "1"), ("C3", "1")]})
        self.assertEqual(by(sc.evaluate(n, OK_ERC, set()), "SCH-S02")[0]["refs"], ["VDD_ESP32"])

    def test_same_value_two_sizes_fails(self):
        n = net({"R1": P("10K", R0603), "R2": P("10K", "Resistor_SMD:R_0402_1005Metric")}, {})
        self.assertEqual(by(sc.evaluate(n, OK_ERC, set()), "SCH-S09")[0]["status"], "L2")

    def test_single_use_value_is_info(self):
        r = sc.evaluate(net({"R1": P("10K", R0603)}, {}), OK_ERC, set())
        self.assertEqual([(i["status"], i["refs"]) for i in by(r, "SCH-S09")], [("info", ["R1"])])

    def test_unapproved_ic_fails_and_tbd_is_info(self):
        n = net({"U1": P("XYZ123", "x:y"), "U2": P("TBD-load_switch", "x:y")}, {})
        it = by(sc.evaluate(n, OK_ERC, {"TLV75533PDQNR"}), "SCH-S08")
        self.assertEqual({(i["refs"][0], i["status"]) for i in it}, {("U1", "L2"), ("U2", "info")})

    def test_diode_ok_via_passives_mpn(self):
        n = net({"D1": P("BAT54", "x:y"), "D2": P("ZZZ", "x:y")}, {})
        it = by(sc.evaluate(n, OK_ERC, set(), [{"mpn": "BAT54"}]), "SCH-S08")
        self.assertEqual([i["refs"] for i in it], [["D2"]])

    def test_value_format(self):
        n = net({"R1": P("10k"), "C1": P("0.1uF"), "R2": P("33R")}, {})
        self.assertEqual([i["refs"] for i in by(sc.evaluate(n, OK_ERC, set()), "SCH-S13")], [["R1"]])

    def test_prefix_whitelist_and_tp_and_power_symbols(self):
        n = net({"X1": P("1", "x:y"), "TP-P1": P("TP", "x:y"), "#PWR01": P("GND", ""), "MIC2": P("IM73", "x:y")},
                {})
        r = sc.evaluate(n, OK_ERC, {"IM73"})
        self.assertEqual([i["refs"] for i in by(r, "SCH-S13")], [["X1"]])
        self.assertEqual(by(r, "FP"), [])

    def test_cap_rating_margin(self):
        n = net({"C1": P("10uF"), "C2": P("100nF"), "C3": P("1nF")},
                {"VBUS": [("C1", "1"), ("C2", "1"), ("C3", "1")]})
        pas = [{"value": "10uF", "size": "0603", "rating": "6.3V X5R"}, {"value": "100nF", "size": "0603", "rating": "16V"},
               {"value": "1nF", "size": "0603", "rating": "50V"}]
        it = by(sc.evaluate(n, OK_ERC, set(), pas, {"VBUS": 5.0}), "RATING")
        self.assertEqual([i["refs"] for i in it], [["C1"]])

    def test_rail_without_voltage_is_L2(self):  # I1
        n = net({"C1": P("10uF")}, {"/Power/VDD_ESP32": [("C1", "1")], "/Power/SIG": [("C1", "2")]})
        it = by(sc.evaluate(n, OK_ERC, set()), "RATING")
        self.assertEqual([(i["status"], i["msg"], i["refs"]) for i in it], [("L2", "레일 전압 미지정", ["/Power/VDD_ESP32"])])

    def test_cap_rating_unknown_is_L2(self):  # I1
        n = net({"C1": P("10uF"), "C2": P("100nF"), "C3": P("N.C(1nF)")},
                {"VBUS": [("C1", "1"), ("C2", "1"), ("C3", "1")]})
        pas = [{"value": "100nF", "size": "0603", "rating": "X7R"}]  # 전압 없음
        it = by(sc.evaluate(n, OK_ERC, set(), pas, {"VBUS": 5.0}), "RATING")
        self.assertEqual([(i["status"], i["msg"], i["refs"]) for i in it],
                         [("L2", "정격 미확인", ["C1"]), ("L2", "정격 미확인", ["C2"])])

    def test_unquoted_size_rejected(self):  # I1: size: 0603 → PyYAML 정수 387
        n = net({"C1": P("10uF")}, {"VBUS": [("C1", "1")]})
        with self.assertRaisesRegex(ValueError, "따옴표"):
            sc.evaluate(n, OK_ERC, set(), [{"value": "10uF", "size": 387, "rating": "16V"}], {"VBUS": 5.0})

    def test_clean_passes(self):
        n = net({"C1": P("10uF"), "C2": P("10uF"), "C3": P("100nF"), "R1": P("10K", R0603), "R2": P("10K", R0603),
                 "U1": P("TLV75533PDQNR", "x:y")},
                {"VBUS": [("C1", "1"), ("C2", "1"), ("C3", "1")]})
        pas = [{"value": "10uF", "size": "0603", "rating": "16V X5R"}, {"value": "100nF", "size": "0603", "rating": "16V"}]
        r = sc.evaluate(n, OK_ERC, {"TLV75533PDQNR"}, pas, {"VBUS": 5.0})
        self.assertTrue(r["pass"], r)
        self.assertEqual([i for i in r["items"] if i["status"] in ("L1", "L2")], [])

    def test_load_netlist(self):
        with tempfile.TemporaryDirectory() as d:
            x = Path(d) / "n.xml"
            x.write_text('<export><components><comp ref="R1"><value>10K</value><footprint>a:b</footprint>'
                         '<libsource lib="Device" part="R"/></comp></components><nets>'
                         '<net code="1" name="GND"><node ref="R1" pin="2"/></net></nets></export>', encoding="utf-8")
            self.assertEqual(sc.load_netlist(x), {"parts": {"R1": {"value": "10K", "footprint": "a:b", "lib": "Device"}},
                                                  "nets": {"GND": [("R1", "2")]}})

    def test_parse_rail(self):
        self.assertEqual(sc.parse_rail("VBUS=5.0"), ("VBUS", 5.0))
        for bad in ("VBUS", "VBUS=abc", "=5", "VBUS=nan", "VBUS=inf"):
            with self.assertRaises(argparse.ArgumentTypeError):
                sc.parse_rail(bad)

    def test_approved_from_specs(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.yaml").write_text("mpn: A1\norder_mpn: A1-T\n", encoding="utf-8")
            (Path(d) / "b.yaml").write_text("mpn: B1\n", encoding="utf-8")
            self.assertEqual(sc.load_approved(Path(d)), {"A1", "A1-T", "B1"})

    @unittest.skipUnless(KICAD_CLI.exists(), "kicad-cli 없음")
    def test_cli_failure_overwrites_output(self):  # I4
        with tempfile.TemporaryDirectory() as d:
            o = Path(d) / "r.json"
            o.write_text('{"pass": true}', encoding="utf-8")
            with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())):  # main이 reconfigure를 부름
                rc = sc.main([str(Path(d) / "없음.kicad_sch"), "--approved", d, "-o", str(o)])
            self.assertEqual(rc, 1)
            r = json.loads(o.read_text(encoding="utf-8"))
            self.assertFalse(r["pass"])
            self.assertEqual([(i["rule"], i["status"]) for i in r["items"]], [("ERC", "L1")])
            self.assertTrue(r["items"][0]["msg"].startswith("kicad-cli 실패: "), r)

    @unittest.skipUnless(KICAD_CLI.exists(), "kicad-cli 없음")
    def test_input_error_overwrites_output(self):  # 따옴표 없는 size → -o도 실패로 덮어씀
        with tempfile.TemporaryDirectory() as d:
            o, pas = Path(d) / "r.json", Path(d) / "passives.yaml"
            o.write_text('{"pass": true}', encoding="utf-8")
            pas.write_text("- {value: 10uF, size: 0603, rating: 16V}\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), \
                    contextlib.redirect_stderr(io.StringIO()):
                rc = sc.main([str(FIX / "root.kicad_sch"), "--approved", str(FIX), "--passives", str(pas),
                              "-o", str(o)])
            self.assertEqual(rc, 1)
            r = json.loads(o.read_text(encoding="utf-8"))
            self.assertFalse(r["pass"])
            self.assertEqual([(i["rule"], i["status"]) for i in r["items"]], [("INPUT", "L1")])
            self.assertIn("따옴표", r["items"][0]["msg"])

    @unittest.skipUnless(KICAD_CLI.exists(), "kicad-cli 없음")
    def test_export_and_empty_fixture_fails(self):
        with tempfile.TemporaryDirectory() as d:
            x, e = sc.export(FIX / "root.kicad_sch", Path(d))
            r = sc.evaluate(sc.load_netlist(x), sc.load_erc(e), set())
            self.assertFalse(r["pass"])
            self.assertEqual(by(r, "NET")[0]["status"], "L1")


if __name__ == "__main__":
    unittest.main()
