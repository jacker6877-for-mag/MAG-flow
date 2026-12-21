"""pcb_shot.py 그림 시험 (KiCad 없이 draw만).  python -m unittest scripts.test_pcb_shot"""
import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pcb_shot


class PcbShotTest(unittest.TestCase):
    def test_draw(self):
        from PIL import Image
        data = {"tracks": [["A", 1, 5, 9, 5, 0.5], ["X", 1, 8, 9, 8, 0.5]], "vias": [["A", 5, 2, 0.6]], "pads": [["A", "U1.1", 1, 1, 2, 2]]}
        out = Path(tempfile.mkdtemp()) / "t.png"
        pcb_shot.draw(data, (0, 0, 10, 10), ["A"], [(4, 4, 6, 6, "1")], 20, out)
        im = Image.open(out).convert("RGB")
        self.assertEqual(im.size, (200, 200))
        self.assertEqual(im.getpixel((160, 100)), (0xff, 0x4d, 0x4d))     # 고른 넷은 첫 색
        self.assertEqual(im.getpixel((160, 160)), (0x4a, 0x50, 0x58))     # 나머지는 회색
        self.assertEqual(im.getpixel((80, 100)), (0xff, 0x20, 0x20))      # 표시 테두리


if __name__ == "__main__":
    unittest.main()
