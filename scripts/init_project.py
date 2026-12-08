"""프로젝트 폴더 트리 생성. 이미 있는 폴더는 건드리지 않고 빠진 폴더만 만든다.
사용: python scripts/init_project.py <프로젝트명>
트리 정의는 CLAUDE.md '프로젝트 폴더 트리'와 같게 유지한다.
"""
import re
import sys
from pathlib import Path

TREE = {
    "00-Spec": ["01-Concept", "02-Input"],
    "01-Case": ["01-Backup", "02-STEP", "03-PCB", "04-Components", "05-Assembly"],
    "02-PCB": ["01-Backup", "02-견적", "03-BOM", "04-Project", "05-Datasheet",
               "06-JLCPCB 전달자료", "07-Reference"],
    "03-Firmware": [],
    "04-Application": [],
    "98-Bus": ["01-Open", "02-Claimed", "03-Waiting", "04-Closed"],
    "99-Agent": [],
}
# 관리용 폴더 (CLAUDE.md '작업 파일 관리'): 작업 폴더마다 _archive(완료 작업 zip), 프로젝트에 _trash(삭제 대신 이동)
EXTRA = ["01-Case/03-PCB/parts"]  # 03-PCB 아래 하위 폴더 (부품 STEP·DXF)
PROJECTS = Path(__file__).resolve().parent.parent / "projects"
ARCHIVE_IN = ["00-Spec", "01-Case", "02-PCB", "03-Firmware", "04-Application"]


def main(name: str) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        sys.exit(f"프로젝트명은 영문 소문자·숫자·하이픈만: {name!r}")
    root = PROJECTS / name
    made = []
    paths = [p for top, subs in TREE.items() for p in [root / top] + [root / top / s for s in subs]]
    paths += [root / e for e in EXTRA]
    paths += [root / t / "_archive" for t in ARCHIVE_IN] + [root / "_trash"]
    for p in paths:
        if not p.exists():
            p.mkdir(parents=True)
            made.append(p.relative_to(root))
    print(f"{root}: 새로 만든 폴더 {len(made)}개")
    for p in made:
        print(f"  {p}")


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):  # Windows 콘솔 기본 cp949라 한글이 깨짐
        s.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
