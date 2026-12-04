import unittest

from scripts import mech_check as mc


def m(**kw):
    base = {"bodies": [], "overlaps": [], "gaps": [], "walls": [], "std_parts": []}
    base.update(kw)
    return base


def gap(a, b, d, p1, p2):
    return {"a": a, "b": b, "d": d, "p1": p1, "p2": p2}


def by(res, rule):
    return [i for i in res["items"] if i["rule"] == rule]


class MechCheck(unittest.TestCase):
    def test_overlap_is_L1(self):
        r = mc.evaluate(m(overlaps=[{"a": "CASE_TOP", "b": "PART_J1", "volume_mm3": 0.5}]))
        it = r["items"][0]
        self.assertEqual(it["status"], "L1")
        self.assertFalse(r["pass"])

    def test_gap_direction(self):
        h = mc.evaluate(m(gaps=[gap("CASE_TOP", "CASE_BOTTOM", 0.15, [0, 0, 0], [0.15, 0, 0])]))
        v = mc.evaluate(m(gaps=[gap("CASE_TOP", "CASE_BOTTOM", 0.15, [0, 0, 0], [0, 0, 0.15])]))
        self.assertEqual((h["items"][0]["status"], h["items"][0]["limit"], h["items"][0]["rule"]), ("L2", 0.2, "MECH-S07"))
        self.assertEqual((v["items"][0]["status"], v["items"][0]["limit"]), ("ok", 0.1))
        self.assertTrue(h["pass"])

    def test_opening_gap(self):
        r = mc.evaluate(m(gaps=[gap("CASE_TOP", "PART_J1", 0.1, [0, 0, 0], [0, 0, 0.1])]))
        self.assertEqual((r["items"][0]["status"], r["items"][0]["limit"]), ("L2", 0.2))

    def test_move_and_unjudged(self):
        r = mc.evaluate(m(gaps=[gap("MOVE_KEY", "CASE_TOP", 0.1, [0, 0, 0], [0.1, 0, 0]),
                                gap("PART_A", "PART_B", 0.0, [0, 0, 0], [0, 0, 0])]))
        self.assertEqual(len(r["items"]), 1)
        self.assertEqual(r["items"][0]["status"], "L2")

    def test_overlap_pair_skips_gap_and_m3_float(self):
        r = mc.evaluate(m(overlaps=[{"a": "CASE_A", "b": "PART_X", "volume_mm3": 5}],
                          gaps=[gap("PART_X", "CASE_A", 0.0, [0, 0, 0], [0, 0, 0])],
                          bodies=[{"comp": "BOLT_M3x6_ISO10642"}, {"comp": "BOLT_M3.0x8_ISO10642"}]))
        self.assertEqual(by(r, "MECH-S07"), [])
        self.assertEqual(by(r, "MECH-S08")[0]["status"], "ok")

    def test_wall_thin(self):
        r = mc.evaluate(m(walls=[{"comp": "CASE_TOP", "min_mm": 0.8, "at": [0, 0, 0]}]))
        self.assertEqual((r["items"][0]["rule"], r["items"][0]["status"]), ("MECH-S04", "L2"))
        r = mc.evaluate(m(walls=[{"comp": "CASE_TOP", "min_mm": 1.0, "at": [0, 0, 0]}]))
        self.assertEqual(r["items"][0]["status"], "ok")

    def test_bolts(self):
        r = mc.evaluate(m(bodies=[{"comp": "BOLT_M2x6_ISO10642"}, {"comp": "BOLT_M3x6_ISO10642"}]))
        self.assertEqual(by(r, "MECH-S08")[0]["status"], "L2")
        self.assertEqual(by(r, "MECH-S09")[0]["status"], "ok")
        r = mc.evaluate(m(bodies=[{"comp": "BOLT_M2x6_ISO7380"}]))
        self.assertEqual(by(r, "MECH-S08")[0]["status"], "ok")
        self.assertEqual(by(r, "MECH-S09")[0]["status"], "L2")

    def test_bad_bolt_name(self):
        r = mc.evaluate(m(bodies=[{"comp": "BOLT_weird"}]))
        self.assertTrue(any(i["status"] == "L2" and "BOLT_weird" in i["where"] for i in r["items"]))


if __name__ == "__main__":
    unittest.main()
