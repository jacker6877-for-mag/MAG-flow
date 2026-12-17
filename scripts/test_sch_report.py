import unittest

from scripts import sch_report

BLOCK = {"id": "ldo", "sheet": "Power.kicad_sch", "block": "ldo_x", "refs": ["U1", "C1", "C10"], "purpose": "3.3V <레일>",
         "parts": [{"ref": "U1", "value": "TLV75533PDQNR", "role": "LDO", "why": "300mA 필요", "source": "spec"},
                   {"ref": "C1", "value": "1uF", "role": "출력 캡"},
                   {"ref": "C10", "value": "1uF", "role": "입력 캡"}],
         "basis": [{"claim": "TLV75533 드롭아웃 0.2V", "source": "DS p.5"},       # 품번으로 U1
                   {"claim": "C10은 입력 핀 가까이", "source": "DS p.20"},        # 번호로 C10 (C1 아님)
                   {"claim": "출력 캡 1uF 이상", "source": "DS p.7", "refs": ["C1"]},  # refs로 C1
                   {"claim": "레일 전류 합 120mA", "source": "계산"}],            # 블록 공통
         "deviations": [{"rule": "SCH-S01", "target": "X", "reason": "사유"}],
         "place_near": [{"part": "C1", "near": "U1", "why": "붙여야 함"}]}


class T(unittest.TestCase):
    def test_group_basis(self):
        rows, common = sch_report.group_basis(BLOCK)
        got = {p["ref"]: [b["claim"] for b in mine] for p, mine in rows}
        self.assertEqual(got, {"U1": ["300mA 필요", "TLV75533 드롭아웃 0.2V"], "C1": ["출력 캡 1uF 이상"], "C10": ["C10은 입력 핀 가까이"]})
        self.assertEqual([b["claim"] for b in common], ["레일 전류 합 120mA"])

    def test_render(self):
        ver = {"task_id": "R-1.1", "summary": "pass 88, fail 0", "checks": [{"name": "V1", "result": "pass"}, {"name": "V2 & co", "result": "warn", "detail": "unknown"}]}
        h = sch_report.render([BLOCK, {"id": "bare", "sheet": "MCU.kicad_sch"}], ver, images={"ldo": (b"png", [(2, 10.0, 20.0)])})
        for s in ("3.3V &lt;레일&gt;", "출력 캡", "블록 공통 근거", "SCH-S01", "pass 88, fail 0", "V2 &amp; co", "MCU.kicad_sch", "data:image/png;base64,cG5n", "href='#ldo-2' style='left:10.0%;top:20.0%'", "id='ldo-2'"):
            self.assertIn(s, h)
        self.assertNotIn("V1</b>", h)       # 통과 항목은 싣지 않는다
        self.assertNotIn("붙여야 함", h)     # place_near는 PCB 에이전트용
        self.assertLess(h.index("LDO"), h.index("300mA 필요"))  # 근거는 부품 행 아래

    def test_checks(self):
        checks = [{"id": "V1", "block": "ldo", "target": "C10 정격", "result": "pass", "expected": "6.3V", "actual": "10V"},
                  {"id": "V2", "block": "ldo", "target": "레일 전류", "result": "unknown", "need": "측정"},
                  {"id": "V3", "block": "other", "target": "U1", "result": "pass"}]
        by, common = sch_report.group_checks(BLOCK, checks)
        self.assertEqual(([c["id"] for c in by["C10"]], [c["id"] for c in common]), (["V1"], ["V2"]))
        h = sch_report.render([BLOCK], checks=checks, codex={"V1": {"id": "V1", "agree": "disagree", "note": "p.7은 16V"}})
        for s in ("검증 통과", "Codex 불일치", "p.7은 16V", "검증 판정 불가", "통과 2, 실패 0, 판정 불가 1", "불일치 1", "확인 못 함 2"):
            self.assertIn(s, h)
        self.assertNotIn("V3</b>", h)

    def test_block_image(self):
        import pymupdf
        doc = pymupdf.open()
        doc.new_page().insert_text((300, 300), "R9")
        p = doc.new_page()
        p.insert_text((100, 100), "U404A")
        p.insert_text((200, 150), "C415")
        png, marks = sch_report.block_image(doc, ["U404", "C415"])
        self.assertEqual([m[0] for m in marks], [1, 2])
        self.assertTrue(all(0 < m[1] < 100 and 0 < m[2] < 100 for m in marks))
        self.assertEqual(png[:4], b"\x89PNG")
        pm = pymupdf.Pixmap(png)
        self.assertLess(pm.width, p.rect.width * 3)  # 쪽 전체가 아니라 잘린 영역
        self.assertIsNone(sch_report.block_image(doc, ["Q1"]))


if __name__ == "__main__":
    unittest.main()
