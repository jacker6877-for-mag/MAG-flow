"""ds_curve 순수 함수 시험 (PDF 없이 돈다)."""
import unittest

from scripts import ds_curve as dc


class DsCurveTest(unittest.TestCase):
    def test_fit_axis(self):
        # 눈금 0,1,2V가 pt 300,280,260 (위로 갈수록 pt 감소)
        a, b, res = dc.fit([(300, 0), (280, 1), (260, 2)])
        self.assertAlmostEqual(a * 270 + b, 1.5)
        self.assertLess(res, 1e-12)
        with self.assertRaises(ValueError):
            dc.fit([(300, 0)])

    def test_snap(self):
        self.assertEqual(dc.snap(101.0, [100.0, 120.0]), 100.0)
        self.assertIsNone(dc.snap(110.0, [100.0, 120.0]))

    def test_interpolate(self):
        pts = [(0, 0), (10, 1), (20, 1), (30, 0)]
        self.assertEqual(dc.cross_x_at_y(pts, 0.5), [5.0, 25.0])
        self.assertEqual(dc.y_at_x(pts, 5), [0.5])
        self.assertEqual(dc.y_at_x(pts, 40), [])

    def test_parse_num(self):
        self.assertEqual(dc.parse_num("-50"), -50.0)
        self.assertEqual(dc.parse_num("−25"), -25.0)
        self.assertEqual(dc.parse_num("0.5"), 0.5)
        self.assertIsNone(dc.parse_num("Time (ms)"))


if __name__ == "__main__":
    unittest.main()
