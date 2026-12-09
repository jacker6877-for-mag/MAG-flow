"""section.py 그림 만들기 시험 (Fusion 없이). 실행: cd scripts/fusion && python -m unittest test_section"""
import unittest

import section


class SectionSvgTest(unittest.TestCase):
    SEC = {"PCB_MAIN": {"comp": "PCB_MAIN", "lines": [[[-30, 0], [30, 0], [30, 1.6], [-30, 1.6], [-30, 0]]]},
           "BATTERY": {"comp": "BATTERY", "lines": [[[-16, -6], [16, -6], [16, -1], [-16, -1], [-16, -6]]]},
           "ENC1": {"comp": "EC28A1520401", "lines": [[[-14, 1.6], [-14, 12]], [[-13, -1.9], [-13, 0]]]}}

    def test_labels_notes_marks(self):
        svg = section.build_svg(self.SEC, {"BATTERY": "33×30×5.0 mm, 420 mAh"}, [(-13, -1.5, 1, "엔코더 다리 ↔ 배터리")], "단면")
        for want in ("PCB_MAIN", "ENC1", "BATTERY  33×30×5.0 mm, 420 mAh", "엔코더 다리 ↔ 배터리", "10 mm", 'stroke="#dc2626"'):
            self.assertIn(want, svg)
        self.assertIn('stroke="#ea580c"', svg)  # 배터리 색

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            section.build_svg({})


if __name__ == "__main__":
    unittest.main()
