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
                         '<net code="1" name="GND"><node ref="R1" pin="2" pintype="passive"/></net></nets></export>',
                         encoding="utf-8")
            self.assertEqual(sc.load_netlist(x), {"parts": {"R1": {"value": "10K", "footprint": "a:b", "lib": "Device"}},
                                                  "nets": {"GND": [("R1", "2")]},
                                                  "pintypes": {("R1", "2"): "passive"}})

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


def U(v="IC1"):
    return P(v, "x:y")


PLAN = {"connectors": [{"ref": "J1", "sheet": "a", "external": True}], "signals": []}
ESD_N = {"J1": U("CONN"), "D1": U("TPD4E05"), "R1": P("33R", R0603)}


def blk(refs, **kw):
    return {"blocks": [{"id": "b", "parts": [{"ref": r, "value": "x", "role": "역할", "why": "이유"} for r in refs],
                        **kw}]}


class SchCheckEmi(unittest.TestCase):
    def esd(self, parts, nets, blocks=None, passives=None, plan=PLAN):
        return by(sc.evaluate({"parts": parts, "nets": nets, "pintypes": {}}, OK_ERC, {"CONN", "TPD4E05"},
                              passives, None, plan, blocks, {"TPD4E05": "ESD Protection"}), "EMI-ESD")

    def test_esd_missing_present_and_deviation(self):
        nets = {"USB_DP": [("J1", "1"), ("R1", "1")], "GND": [("J1", "2")]}
        it = self.esd({"J1": U("CONN"), "R1": P("33R", R0603)}, nets)
        self.assertEqual([(i["status"], i["refs"]) for i in it], [("L2", ["USB_DP", "J1"])])  # GND 넷은 제외
        nets["USB_DP"].append(("D1", "1"))
        self.assertEqual(self.esd(ESD_N, nets), [])
        nets["USB_DP"].remove(("D1", "1"))
        dev = lambda r: {"blocks": [{"id": "b", "parts": [], "deviations": [{"rule": "EMI-ESD", "target": "USB_DP",
                                                                           "reason": r}]}]}
        it = self.esd(ESD_N, nets, dev("보호 소자는 PCB 쪽"))
        self.assertEqual([i["status"] for i in it], ["info"])
        self.assertTrue(it[0]["msg"].endswith("(사유: 보호 소자는 PCB 쪽)"), it)
        self.assertEqual([i["status"] for i in self.esd(ESD_N, nets, dev(""))], ["L2"])
        self.assertEqual([i["status"] for i in self.esd(ESD_N, nets, dev("  "))], ["L2"])

    def test_esd_passives_class_and_unapproved(self):
        nets = {"USB_DP": [("J1", "1"), ("D1", "1")]}
        parts = {"J1": U("CONN"), "D1": U("ZZZ")}
        n = {"parts": parts, "nets": nets, "pintypes": {}}
        self.assertEqual(len(by(sc.evaluate(n, OK_ERC, {"CONN"}, None, None, PLAN, None, {}), "EMI-ESD")), 1)
        pas = [{"mpn": "ZZZ", "class": "tvs"}]
        self.assertEqual(by(sc.evaluate(n, OK_ERC, {"CONN"}, pas, None, PLAN, None, {}), "EMI-ESD"), [])

    def test_dec(self):
        def run(extra):
            parts = {"U1": U(), "U2": U(), "C1": P("100nF"), **extra}
            nets = {"VDD_A": [("U1", "1"), ("U2", "1"), ("C1", "1")] + [(r, "1") for r in extra], "VDD_B": [("U1", "2")]}
            pt = {("U1", "1"): "power_in", ("U2", "1"): "power_in", ("U1", "2"): "power_out"}
            n = {"parts": parts, "nets": nets, "pintypes": pt}
            return by(sc.evaluate(n, OK_ERC, set(), None, None, {}, None, {}), "EMI-DEC")
        self.assertEqual([(i["status"], i["refs"]) for i in run({})], [("L2", ["VDD_A"])])
        self.assertEqual(len(run({"C2": P("N.C(100nF)")})), 1)
        self.assertEqual(run({"C2": P("100nF")}), [])

    def test_filt(self):
        n = {"parts": {"C1": P("1uF")}, "nets": {"VDD_A": [("C1", "1")]}, "pintypes": {}}
        self.assertEqual([i["refs"] for i in by(sc.evaluate(n, OK_ERC, set(), None, None, {}, None, {}), "EMI-FILT")],
                         [["VDD_A"]])
        n["parts"]["B1"] = U("BEAD")
        n["nets"]["VDD_A"].append(("B1", "1"))
        self.assertEqual(by(sc.evaluate(n, OK_ERC, set(), None, None, {}, None, {}), "EMI-FILT"), [])

    def test_ser(self):
        plan = {"signals": [{"net": "CLK", "class": "clock"}, {"net": "SLOW", "class": "slow"},
                            {"net": "GONE", "class": "fast"}]}
        n = {"parts": {"U1": U()}, "nets": {"/MCU/CLK": [("U1", "1")], "SLOW": [("U1", "2")]}, "pintypes": {}}
        it = by(sc.evaluate(n, OK_ERC, set(), None, None, plan, None, {}), "EMI-SER")
        self.assertEqual([(i["status"], i["refs"]) for i in it], [("L2", ["CLK"]), ("L2", ["GONE"])])
        self.assertIn("계획의 넷이 회로도에 없음", it[1]["msg"])
        n["parts"]["R1"] = P("33R", R0603)
        n["nets"]["/MCU/CLK"].append(("R1", "1"))
        self.assertEqual([i["refs"] for i in by(sc.evaluate(n, OK_ERC, set(), None, None, plan, None, {}), "EMI-SER")],
                         [["GONE"]])

    def test_report(self):
        n = {"parts": {"R1": P("10K", R0603), "R2": P("10K", R0603), "#PWR1": P("GND", "")}, "nets": {}, "pintypes": {}}
        run = lambda b: by(sc.evaluate(n, OK_ERC, set(), None, None, None, b, {}), "REPORT")
        it = run(blk(["R1"]))
        self.assertEqual([(i["status"], i["refs"]) for i in it], [("L2", ["R2"])])
        self.assertEqual(run(blk(["R1", "R2"])), [])
        b = blk(["R1", "R2"])
        b["blocks"][0]["parts"][0]["why"] = " "
        self.assertEqual([i["refs"] for i in run(b)], [["R1"]])
        b = blk(["R1", "R2"], place_near=[{"part": "R1", "near": "U9.1", "why": "x"}])
        self.assertEqual(len(run(b)), 1)
        b = blk(["R1", "R2"], place_near=[{"part": "R1", "near": "R2.1", "why": "x"}])
        self.assertEqual(run(b), [])
        b = blk(["R1"], deviations=[{"rule": "REPORT", "target": "R2", "reason": "시험용"}])
        self.assertEqual([i["status"] for i in run(b)], ["info"])

    def test_none_gives_no_new_items(self):
        n = {"parts": {"J1": U("CONN"), "R2": P("10K", R0603)},
             "nets": {"USB_DP": [("J1", "1")], "VDD_A": [("U1", "1")]}, "pintypes": {("U1", "1"): "power_in"}}
        r = sc.evaluate(n, OK_ERC, set())
        self.assertEqual([i for i in r["items"] if i["rule"].startswith(("EMI", "REPORT"))], [])

    def test_dec_without_pintypes(self):
        n = {"parts": {"U1": U()}, "nets": {"VDD_A": [("U1", "1")]}, "pintypes": {}}
        it = by(sc.evaluate(n, OK_ERC, set(), None, None, {}, None, {}), "EMI-DEC")
        self.assertEqual([(i["status"], i["msg"]) for i in it], [("L2", "넷리스트에 핀 종류가 없어 검사하지 못함")])
        self.assertEqual(by(sc.evaluate(n, OK_ERC, set()), "EMI-DEC"), [])

    def test_place_near_without_near(self):
        n = {"parts": {"R1": P("10K", R0603)}, "nets": {}, "pintypes": {}}
        b = blk(["R1"], place_near=[{"part": "R1", "why": "x"}])
        it = by(sc.evaluate(n, OK_ERC, set(), None, None, None, b, {}), "REPORT")
        self.assertEqual([i["msg"] for i in it], ["place_near에 near 없음"])

    def test_deviation_needs_rule_and_target(self):
        n = {"parts": {"R1": P("10K", R0603), "R2": P("10K", R0603)}, "nets": {}, "pintypes": {}}
        b = blk(["R1"], deviations=[{"rule": "REPORT", "target": "R1", "reason": "다른 대상"},
                                    {"rule": "EMI-SER", "target": "R2", "reason": "다른 규칙"}])
        self.assertEqual([i["status"] for i in by(sc.evaluate(n, OK_ERC, set(), None, None, None, b, {}), "REPORT")],
                         ["L2"])


class SchCheckCli(unittest.TestCase):
    def run_cli(self, plan=None, blocks=None):
        with tempfile.TemporaryDirectory() as d:
            args = [str(FIX / "root.kicad_sch"), "--approved", d, "-o", str(Path(d) / "r.json")]
            for k, v in (("--plan", plan), ("--blocks", blocks)):
                if v is not None:
                    f = Path(d) / (k[2:] + ".yaml")
                    f.write_text(v, encoding="utf-8")
                    args += [k, str(f)]
            buf = io.BytesIO()
            with contextlib.redirect_stdout(io.TextIOWrapper(buf, encoding="utf-8")) as w:
                rc = sc.main(args)
                w.flush()
                text = buf.getvalue().decode("utf-8")
        return rc, text

    def test_bad_blocks_exit_2(self):
        for bad in ("a: [", "- 1\n", "blocks: 3\n", "blocks: [1]\n", "blocks: [{parts: [1]}]\n",
                    "blocks: [{place_near: [1]}]\n", "blocks: [{deviations: [1]}]\n"):
            rc, text = self.run_cli(blocks=bad)
            self.assertEqual(rc, 2, bad)
            self.assertEqual(len(text.strip().splitlines()), 1, text)

    def test_bad_plan_exit_2(self):
        rc, text = self.run_cli(plan="project: x\n")
        self.assertEqual(rc, 2)
        self.assertIn("필수 키 없음", text)


if __name__ == "__main__":
    unittest.main()
