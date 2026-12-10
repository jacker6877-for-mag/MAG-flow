"""작업 폴더 백업·보관 (CLAUDE.md 작업 파일 관리). 에이전트가 압축 명령 없이 쓴다.
  backup  <작업 폴더> <이름> <경로...>  → <작업 폴더>/01-Backup/YYMMDD_<이름>.zip (있으면 _2, _3 …). 원본은 그대로.
  archive <작업 폴더> <task 폴더>       → <작업 폴더>/_archive/YYMMDD_<task>.zip 후 task 폴더를 <작업 폴더>/_trash/로 옮김.
예: python scripts/backup.py backup projects/p/01-Case Case 05-Assembly 04-Components
    python scripts/backup.py archive projects/p/01-Case _temp/R-20261209-0008.1
압축이 열리고 파일 수가 맞을 때만 성공(종료 코드 0). 지우지 않는다.
"""
import shutil
import sys
import zipfile
from datetime import date
from pathlib import Path


def _free(path):
    n, p = 1, path
    while p.exists():
        n += 1
        p = path.with_name(f"{path.stem}_{n}{path.suffix}")
    return p


def _zip(base, rels, out):
    files = [f for r in rels for f in ([base / r] if (base / r).is_file() else sorted((base / r).rglob("*"))) if f.is_file()]
    if not files:
        raise FileNotFoundError(f"압축할 파일 없음: {rels}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(base))
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None or len(z.namelist()) != len(files):
            raise RuntimeError(f"압축 확인 실패: {out}")
    return out, len(files)


def backup(work, name, rels):
    work = Path(work)
    return _zip(work, rels, _free(work / "01-Backup" / f"{date.today():%y%m%d}_{name}.zip"))


def archive(work, task_dir):
    work, task = Path(work), Path(task_dir)
    src = work / task
    out, n = _zip(src.parent, [src.name], _free(work / "_archive" / f"{date.today():%y%m%d}_{src.name}.zip"))
    dst = _free(work / "_trash" / f"{date.today():%y%m%d}_{src.name}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return out, n


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, *args = sys.argv[1:] or ["-h"]
    if cmd == "backup" and len(args) >= 3:
        out, n = backup(args[0], args[1], args[2:])
    elif cmd == "archive" and len(args) == 2:
        out, n = archive(*args)
    else:
        sys.exit(__doc__)
    print(f"{out} (파일 {n}개)")
