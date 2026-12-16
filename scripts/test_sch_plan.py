import copy
import io
import contextlib
import tempfile
import unittest
from pathlib import Path

from scripts import sch_plan as P

PLAN = {
    "project": "t", "root": "t.kicad_sch",
    "sheets": [
        {"id": "power", "file": "Power.kicad_sch", "title": "Power", "purpose": "p", "parts": ["AAA", "BBB"]},
        {"id": "mcu", "file": "MCU.kicad_sch", "title": "MCU", "purpose": "m", "parts": ["CCC"]},
        {"id": "audio", "file": "Audio.kicad_sch", "title": "Audio", "purpose": "a", "parts": []},
    ],
    "links": [
        {"from": "power", "to": "mcu", "kind": "power", "nets": ["VDD_ESP32"]},
        {"from": "mcu", "to": "audio", "kind": "data", "nets": ["ESP_I2S_BCLK"]},
    ],
    "connectors": [{"ref": "J1", "sheet": "power", "external": True, "label": "USB-C"}],
    "signals": [{"net": "ESP_I2S_BCLK", "class": "clock"}],
}


def sheet_box(name, file, pins):
    ps = "".join(f'(pin "{n}" input (at 1 1 180) (uuid "x"))' for n in pins)
    return (f'(sheet (at 1 1) (size 5 5) (uuid "u-{name}") (property "Sheetname" "{name}") '
            f'(property "Sheetfile" "{file}") {ps})')


def root(power_pins=("VDD_ESP32",), mcu_pins=("VDD_ESP32", "ESP_I2S_BCLK"), audio_pins=("ESP_I2S_BCLK",),
         text='(text "J1 USB-C" (at 1 1 0))', extra=""):
    return ('(kicad_sch (version 1) (uuid "r") '
            + sheet_box("Power", "Power.kicad_sch", power_pins)
            + sheet_box("MCU", "MCU.kicad_sch", mcu_pins)
            + sheet_box("Audio", "Audio.kicad_sch", audio_pins)
            + text + extra + ")")


class PlanTest(unittest.TestCase):
    def mod(self, f):
        p = copy.deepcopy(PLAN)
        f(p)
        return P.check_plan(p)

    def test_plan_ok(self):
        self.assertEqual(P.check_plan(PLAN), [])

    def test_plan_bad(self):
        self.assertEqual(len(self.mod(lambda p: p["links"][0].update(to="nope"))), 1)
        self.assertTrue(self.mod(lambda p: p["links"][0].update(kind="analog")))
        self.assertTrue(self.mod(lambda p: p["links"][1].update(to="mcu")))  # from==to
        self.assertTrue(self.mod(lambda p: p["links"][0].update(nets=[])))
        self.assertTrue(self.mod(lambda p: p["signals"][0].update({"class": "x"})))
        self.assertTrue(self.mod(lambda p: p["connectors"][0].update(sheet="zz")))
        self.assertTrue(self.mod(lambda p: p.pop("project")))
        self.assertTrue(self.mod(lambda p: p["sheets"].append({"id": "x", "file": "X.kicad_sch"})))  # 링크 없음

    def test_root_ok(self):
        self.assertEqual(P.check_root(PLAN, root()), [])

    def test_root_missing_pin(self):
        r = P.check_root(PLAN, root(mcu_pins=("ESP_I2S_BCLK",)))
        self.assertEqual(len(r), 1)
        self.assertIn("VDD_ESP32", r[0])

    def test_root_missing_connector_text(self):
        r = P.check_root(PLAN, root(text=""))
        self.assertTrue(any("J1" in m for m in r))

    def test_root_text_box_ok(self):
        self.assertEqual(P.check_root(PLAN, root(text='(text_box "J1 USB-C" (at 1 1 0))')), [])

    def test_root_symbol(self):
        self.assertTrue(P.check_root(PLAN, root(extra='(symbol (lib_id "Device:R") (at 1 1 0))')))
        self.assertEqual(P.check_root(PLAN, root(extra='(symbol (lib_id "power:GND") (at 1 1 0))')), [])

    def test_root_missing_sheet(self):
        t = root().replace("Audio.kicad_sch", "Other.kicad_sch")
        self.assertTrue(any("Audio.kicad_sch" in m for m in P.check_root(PLAN, t)))

    def test_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "AAA.yaml").write_text("a: 1", encoding="utf-8")
            out = P.sheet_inputs(PLAN, "power", d, str(Path(d) / "ds"))
            self.assertEqual(len(out), 4)
            self.assertTrue(out[0].endswith("AAA.yaml") and not out[0].startswith("없음"))
            self.assertTrue(all(o.startswith("없음: ") for o in out[1:]))


class RobustTest(unittest.TestCase):
    def test_bad_shapes(self):
        for bad in ([1], "x", None, {"project": "t", "root": "r", "sheets": "x"},
                    {"project": "t", "root": "r", "sheets": [1]},
                    {**PLAN, "links": {"a": 1}}, {**PLAN, "links": ["x"]},
                    {**PLAN, "connectors": 3}, {**PLAN, "signals": [5]}):
            self.assertTrue(P.check_plan(bad), bad)

    def test_nets_and_required(self):
        for nets in ("ABC", [1, None], [""]):
            p = copy.deepcopy(PLAN)
            p["links"][0]["nets"] = nets
            self.assertTrue(P.check_plan(p), nets)
        for sec, key in (("sheets", "id"), ("sheets", "file"), ("links", "from"), ("links", "to"),
                         ("links", "kind"), ("links", "nets"), ("connectors", "ref"),
                         ("connectors", "sheet"), ("signals", "net"), ("signals", "class")):
            p = copy.deepcopy(PLAN)
            del p[sec][0][key]
            self.assertTrue(P.check_plan(p), (sec, key))
            P.check_root(p, root())  # KeyError 없이 문제 줄
            try:
                P.sheet_inputs(p, "mcu", "x", "y")
            except ValueError:
                pass

    def test_inputs_bad(self):
        for p in ({}, {"sheets": [{"id": "a", "parts": "x"}]}):
            with self.assertRaises(ValueError):
                P.sheet_inputs(p, "a", "x", "y")

    def test_parts_shape(self):
        for parts in ("x", [{"x": 1}], [""], [1], [None]):
            p = copy.deepcopy(PLAN)
            p["sheets"][0]["parts"] = parts
            self.assertTrue(P.check_plan(p), parts)
            with self.assertRaises(ValueError):
                P.sheet_inputs(p, p["sheets"][0]["id"], "x", "y")
        p = copy.deepcopy(PLAN)
        p["sheets"][0].pop("parts", None)
        self.assertEqual(P.check_plan(p), [])

    def test_main_inputs_bad_parts(self):
        with tempfile.TemporaryDirectory() as d:
            import yaml
            p = copy.deepcopy(PLAN)
            p["sheets"][0]["parts"] = [{"x": 1}]
            f = Path(d) / "p.yaml"
            f.write_text(yaml.safe_dump(p), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(P.main(["inputs", str(f), p["sheets"][0]["id"], "--specs", d]), 2)

    def run_main(self, plan, *extra):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.yaml"
            if plan is not None:
                import yaml
                f.write_text(yaml.safe_dump(plan), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                return P.main(["check", str(f), *extra])

    def test_main_codes(self):
        self.assertEqual(self.run_main(PLAN), 0)
        self.assertEqual(self.run_main({**PLAN, "links": []}), 1)
        self.assertEqual(self.run_main(None), 2)

    def test_main_inputs_zero(self):
        with tempfile.TemporaryDirectory() as d:
            import yaml
            f = Path(d) / "p.yaml"
            f.write_text(yaml.safe_dump(PLAN), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(P.main(["inputs", str(f), "power", "--specs", d]), 0)
                self.assertEqual(P.main(["inputs", str(f), "zz", "--specs", d]), 2)

    def test_real_kicad_shape(self):
        pin = ('\t\t(pin "{n}" input\n\t\t\t(at 50.8 55.88 180)\n\t\t\t(uuid "a709e9f9")\n'
               '\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n')
        def sheet(name, file, pins):
            return (f'\t(sheet\n\t\t(at 50 50)\n\t\t(size 20 20)\n\t\t(uuid "u{name}")\n'
                    f'\t\t(property "Sheetname" "{name}"\n\t\t\t(at 1 1 0)\n\t\t)\n'
                    f'\t\t(property "Sheetfile" "{file}"\n\t\t\t(at 1 2 0)\n\t\t)\n'
                    + "".join(pin.format(n=n) for n in pins) + '\t)\n')
        t = ('(kicad_sch\n\t(version 20260101)\n\t(uuid "r")\n'
             + sheet("Power", "Power.kicad_sch", ["VDD_ESP32"])
             + sheet("MCU", "MCU.kicad_sch", ["VDD_ESP32", "ESP_I2S_BCLK"])
             + sheet("Audio", "Audio.kicad_sch", ["ESP_I2S_BCLK"])
             + '\t(text "J1 USB-C"\n\t\t(exclude_from_sim no)\n\t\t(at 10 10 0)\n\t)\n)\n')
        self.assertEqual(P.check_root(PLAN, t), [])
        self.assertTrue(P.check_root(PLAN, t.replace('"VDD_ESP32"', '"X"', 1)))


if __name__ == "__main__":
    unittest.main()


class SpecsNameTest(unittest.TestCase):
    def test_specs_file_name_follows_write_specs(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "MAX98357AETE-T.yaml").write_text("x", encoding="utf-8")
            plan = {"sheets": [{"id": "a", "file": "A.kicad_sch", "parts": ["MAX98357AETE+T"]}]}
            out = P.sheet_inputs(plan, "a", d, str(Path(d) / "ds"))
            self.assertTrue(out[0].endswith("MAX98357AETE-T.yaml") and not out[0].startswith("없음"))
