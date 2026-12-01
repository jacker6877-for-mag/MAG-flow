"""KiCad 풋프린트 이름 목록 생성. 실행: python scripts/kicad_footprints.py [root]"""
import sys
from datetime import date
from pathlib import Path

DEFAULT_ROOT = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
OUT = Path(__file__).resolve().parent.parent / "shared" / "kicad" / "footprints.txt"


def list_footprints(root: Path) -> list[str]:
    """<root>/<lib>.pretty/<name>.kicad_mod -> "<lib>:<name>" 정렬 목록."""
    return sorted(f"{p.parent.name[:-len('.pretty')]}:{p.stem}"
                  for p in Path(root).glob("*.pretty/*.kicad_mod"))


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else DEFAULT_ROOT
    if not root.is_dir():
        print(f"풋프린트 폴더가 없습니다: {root}", file=sys.stderr)
        return 1
    names = list_footprints(root)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    header = f"# KiCad {root} {date.today().isoformat()} {len(names)}"
    OUT.write_text("\n".join([header, *names]) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(names)}개 기록: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
