import os
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import spice_run as sr


def py(code):
    return [sys.executable, "-c", code]


class SpiceRun(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        base = Path(self._t.name)
        self.deck, self.out, self.root = base / "a.cir", base / "out", base / "spice"
        self.deck.write_text("* deck\n.end\n")
        self.lib_file = base / "m.lib"
        self.lib_file.write_text("* model\n")

    def test_success(self):
        r = sr.run(self.deck, self.out, cmd=py("open('v.csv','w').write('1'); open('run.log','w').write('done')"))
        self.assertTrue(r["ok"], r)
        self.assertEqual([Path(p).name for p in r["outputs"]], ["v.csv"])

    def test_nonempty_out_dir_refused(self):  # Review Focus 4
        self.out.mkdir()
        (self.out / "old.csv").write_text("x")
        r = sr.run(self.deck, self.out, cmd=py("pass"))
        self.assertFalse(r["ok"])
        self.assertIn("비어 있지 않음", r["errors"][0])

    def test_spiceinit_only_dir_counts_as_empty(self):
        self.out.mkdir()
        (self.out / ".spiceinit").write_text("set ngbehavior=ps")
        r = sr.run(self.deck, self.out, cmd=py("open('v.csv','w').write('1')"))
        self.assertTrue(r["ok"], r)
        self.assertEqual([Path(p).name for p in r["outputs"]], ["v.csv"])  # .spiceinit은 산출물 아님

    def test_error_in_log_fails_even_with_exit_0(self):
        r = sr.run(self.deck, self.out, cmd=py(
            "open('v.csv','w').write('1'); open('run.log','w').write('Error: unknown subckt: x1')"))
        self.assertFalse(r["ok"])

    def test_no_output_fails(self):
        self.assertFalse(sr.run(self.deck, self.out, cmd=py("open('run.log','w').write('ok')"))["ok"])

    def test_nonzero_exit_fails(self):
        self.assertFalse(sr.run(self.deck, self.out, cmd=py("import sys; sys.exit(3)"))["ok"])

    def test_timeout_fails(self):
        r = sr.run(self.deck, self.out, cmd=py("import time; time.sleep(30)"), timeout=1)
        self.assertFalse(r["ok"])
        self.assertIn("시간 초과", r["errors"])

    def test_missing_command_fails(self):
        r = sr.run(self.deck, self.out, cmd=["no-such-ngspice-xyz"])
        self.assertFalse(r["ok"])

    def test_run_relative_out_dir(self):  # 상대 경로 -o: cwd가 out_dir로 바뀌어도 로그·산출물이 같은 곳에 있어야 한다
        old = os.getcwd()
        os.chdir(self._t.name)
        self.addCleanup(os.chdir, old)
        r = sr.run(self.deck, "sim/a/01", cmd=py("open('v.csv','w').write('1'); open('run.log','w').write('done')"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["log"], "done")
        self.assertTrue(all(Path(p).is_absolute() for p in r["outputs"]), r["outputs"])
        self.assertTrue((Path(self._t.name) / "sim/a/01/v.csv").exists())

    def test_register_and_find(self):
        sr.register_model("TLV9042", self.lib_file, "https://www.ti.com/x", True, "set ngbehavior=ps", root=self.root)
        m = sr.find_model("TLV9042", root=self.root)
        self.assertEqual((m["official"], m["spiceinit"]), (True, "set ngbehavior=ps"))
        self.assertTrue((self.root / "TLV9042" / "m.lib").exists())
        self.assertIsNone(sr.find_model("NOPE", root=self.root))

    def test_find_datasheet_kind(self):
        ds = self.root / "X1" / "ds"
        ds.mkdir(parents=True)
        (ds / "model.yaml").write_text("mpn: X1\nsubckt: X1_DS\nfile: model.lib\n", encoding="utf-8")
        (ds / "model.lib").write_text("* ds\n")
        m = sr.find_model("X1", self.root, kind="datasheet")
        self.assertEqual(m["subckt"], "X1_DS")
        self.assertEqual(Path(m["path"]).name, "model.lib")
        self.assertEqual(Path(m["dir"]).name, "ds")
        self.assertIsNone(sr.find_model("X1", self.root))  # source.yaml 없음

    def test_find_official_unchanged(self):
        sr.register_model("TLV9042", self.lib_file, "https://www.ti.com/x", True, "", root=self.root)
        a = sr.find_model("TLV9042", self.root)
        self.assertEqual(a, sr.find_model("TLV9042", self.root, kind="official"))
        self.assertIsNone(sr.find_model("TLV9042", self.root, kind="datasheet"))

    @unittest.skipUnless(Path(sr.NGSPICE).exists(), "ngspice 없음")
    def test_real_rc_divider(self):  # 10V, 10K/10K -> out 5V
        self.deck.write_text(
            "rc divider\nV1 in 0 DC 10\nR1 in out 10K\nR2 out 0 10K\n.control\nop\n"
            "wrdata out.csv v(out)\n.endc\n.end\n")
        r = sr.run(self.deck, self.out)
        self.assertTrue(r["ok"], r)
        v = float((self.out / "out.csv").read_text().split()[-1])
        self.assertTrue(4.99 < v < 5.01, v)


if __name__ == "__main__":
    unittest.main()
