import unittest

from scripts import sch_report


class T(unittest.TestCase):
    def test_render(self):
        blocks = [{"id": "ldo", "sheet": "Power.kicad_sch", "block": "ldo_x", "refs": ["U1", "C1"], "purpose": "3.3V <레일>",
                   "parts": [{"ref": "C1", "value": "1uF", "role": "출력 캡", "why": "안정 조건", "source": "DS p.7"}],
                   "basis": [{"claim": "Cout ≥ 1uF", "source": "DS p.7"}],
                   "deviations": [{"rule": "SCH-S01", "target": "X", "reason": "사유"}]},
                  {"id": "bare", "sheet": "MCU.kicad_sch"}]  # 빈 필드는 표 없이 지나간다
        ver = {"task_id": "R-1.1", "summary": "pass 88, fail 0", "checks": [{"name": "V1", "result": "pass"}, {"name": "V2 & co", "result": "warn", "detail": "unknown"}]}
        h = sch_report.render(blocks, ver)
        for s in ("3.3V &lt;레일&gt;", "출력 캡", "Cout ≥ 1uF", "SCH-S01", "pass 88, fail 0", "V2 &amp; co", "MCU.kicad_sch"):
            self.assertIn(s, h)
        self.assertNotIn("V1</td>", h)  # 통과 항목은 요약 표에 안 싣는다


if __name__ == "__main__":
    unittest.main()
