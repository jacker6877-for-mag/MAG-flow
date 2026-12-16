import copy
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


if __name__ == "__main__":
    unittest.main()
