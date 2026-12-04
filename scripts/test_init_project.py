"""init_project 시험: 새 폴더(02-Input, 03-PCB/parts)가 만들어지는지."""
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import init_project  # noqa: E402


class InitProjectTest(unittest.TestCase):
    def test_tree_has_input_and_parts(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(init_project, "PROJECTS", Path(d)):
                init_project.main("t")
            root = Path(d) / "t"
            self.assertTrue((root / "00-Spec" / "02-Input").is_dir())
            self.assertTrue((root / "01-Case" / "03-PCB" / "parts").is_dir())


if __name__ == "__main__":
    unittest.main()
