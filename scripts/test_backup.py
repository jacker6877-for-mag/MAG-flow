"""backup.py 시험. 실행: python -m unittest scripts.test_backup"""
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import backup


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.w = Path(self.d.name)
        (self.w / "05-Assembly").mkdir()
        (self.w / "05-Assembly" / "a.step").write_text("x")

    def tearDown(self):
        self.d.cleanup()

    def test_backup_keeps_source_and_numbers(self):
        a, n = backup.backup(self.w, "Case", ["05-Assembly"])
        b, _ = backup.backup(self.w, "Case", ["05-Assembly"])
        self.assertEqual(n, 1)
        self.assertNotEqual(a, b)
        self.assertTrue(b.stem.endswith("_2"))
        self.assertTrue((self.w / "05-Assembly" / "a.step").is_file())
        self.assertEqual(zipfile.ZipFile(a).namelist(), ["05-Assembly/a.step"])

    def test_archive_moves_to_trash(self):
        t = self.w / "_temp" / "T-1"
        t.mkdir(parents=True)
        (t / "f.txt").write_text("y")
        out, n = backup.archive(self.w, "_temp/T-1")
        self.assertEqual(n, 1)
        self.assertFalse(t.exists())
        self.assertEqual(len(list((self.w / "_trash").iterdir())), 1)
        self.assertIn("T-1/f.txt", zipfile.ZipFile(out).namelist())

    def test_empty_raises(self):
        with self.assertRaises(FileNotFoundError):
            backup.backup(self.w, "Case", ["없음"])


if __name__ == "__main__":
    unittest.main()
