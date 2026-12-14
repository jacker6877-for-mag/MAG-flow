"""회로도 블록 찍기: 작은 .kicad_sch 블록을 대상 시트에 원문 글자 그대로 복사해 넣는다.

S-식을 파싱해 다시 쓰지 않고, 괄호 깊이 스캔으로 항목 위치만 찾아 잘라 붙인다(KiCad 서식 보존).

사용:
  python scripts/sch_block.py stamp --block <이름|경로> --target <sch> --root <root sch> --at X,Y [--set K=V ...]
  python scripts/sch_block.py list
출력은 JSON 한 줄. 실패하면 {"error": ...}와 종료 코드 1.
"""
import argparse
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

KICAD_CLI = Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
BLOCKS = Path("shared/kicad/blocks")
GRID = 1.27
KINDS = {"symbol", "wire", "junction", "label", "global_label", "hierarchical_label", "no_connect"}
VAR = re.compile(r"(?<!\$)\{([^{}]+)\}")  # ${...}는 KiCad 글자 변수라 제외
COORD = re.compile(r"\((at|xy) (-?[\d.]+) (-?[\d.]+)")
REF_PROP = re.compile(r'\(property "Reference" "([^"]*)"')
UUID = re.compile(r'\(uuid\s+"?[0-9a-fA-F-]{36}"?\)')


class BlockError(Exception):
    pass


def _children(text: str, lo: int) -> list[tuple[str, int, int]]:
    """text[lo]의 '('로 시작하는 목록의 직계 자식마다 (태그, 시작, 끝). 문자열 안 괄호는 세지 않는다."""
    out, depth, instr, s, i = [], 0, False, 0, lo
    while i < len(text):
        ch = text[i]
        if instr:
            if ch == "\\":
                i += 1
            elif ch == '"':
                instr = False
        elif ch == '"':
            instr = True
        elif ch == "(":
            depth += 1
            if depth == 2:
                s = i
        elif ch == ")":
            if depth == 2:
                out.append((re.match(r'\(([^\s()"]*)', text[s:])[1], s, i + 1))
            depth -= 1
            if depth == 0:
                break
        i += 1
    return out


def items(text: str) -> list[tuple[str, int, int]]:
    return _children(text, text.index("("))


def _item(text: str, tag: str):
    return next(((s, e) for t, s, e in items(text) if t == tag), None)


def sheet_path(root_sch: Path, sheet_file: str) -> str:
    text = Path(root_sch).read_text(encoding="utf-8")
    s, e = _item(text, "uuid")
    root_uuid = text[s:e].split()[1].strip('")')
    for t, s, e in items(text):
        body = text[s:e]
        if t == "sheet" and f'(property "Sheetfile" "{sheet_file}"' in body:
            return f"/{root_uuid}/{re.search(r'\(uuid \"?([0-9a-fA-F-]{36})', body)[1]}"
    raise BlockError(f"최상위 회로도에 시트 파일이 없음: {sheet_file}")


def _refs(project_dir: Path) -> set[str]:
    out = set()
    for f in Path(project_dir).glob("*.kicad_sch"):
        text = f.read_text(encoding="utf-8")
        for t, s, e in items(text):
            if t == "symbol":  # 최상위 symbol = 배치된 부품 (lib_symbols 정의는 제외)
                out |= set(REF_PROP.findall(text[s:e])) | set(re.findall(r'\(reference "([^"]*)"\)', text[s:e]))
    return out


def used_refs(project_dir: Path) -> set[str]:
    return {r for r in _refs(project_dir) if not r.startswith("#")}


def _num(v: float) -> str:
    return f"{round(v, 4) + 0.0:.4f}".rstrip("0").rstrip(".")


def _coords(text: str) -> list[tuple[float, float]]:
    return [(float(m[2]), float(m[3])) for m in COORD.finditer(text)]


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    for i in range(3):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 2:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.5)


def stamp(block_sch: Path, target_sch: Path, root_sch: Path, at: tuple[float, float],
          subs: dict[str, str], size: tuple[float, float] | None = None) -> dict:
    block_sch, target_sch, root_sch = Path(block_sch), Path(target_sch), Path(root_sch)
    locks = sorted(p.name for p in target_sch.parent.glob("~*.lck"))
    if locks:
        raise BlockError(f"KiCad에서 열려 있음({', '.join(locks)}). KiCad를 닫고 다시 실행")
    if any(abs(v / GRID - round(v / GRID)) > 1e-6 for v in at):
        raise BlockError(f"격자 {GRID}mm 배수가 아닌 좌표: at={list(at)}")

    btext = block_sch.read_text(encoding="utf-8")
    picked = [(t, btext[s:e]) for t, s, e in items(btext) if t in KINDS]

    # 1~2. 변수 치환, 빠진 변수는 쓰기 전에 거부
    picked = [(t, VAR.sub(lambda m: subs.get(m[1], m[0]), p)) for t, p in picked]
    missing = sorted({m[1] for _, p in picked for m in VAR.finditer(p)})
    if missing:
        raise BlockError("변수 없음: " + ", ".join(missing))

    # 3. 좌표 이동 (lib_symbols 정의는 picked에 없으므로 옮기지 않는다)
    dx, dy = at
    picked = [(t, COORD.sub(lambda m: f"({m[1]} {_num(float(m[2]) + dx)} {_num(float(m[3]) + dy)}", p))
              for t, p in picked]
    if size:
        bbox = [dx, dy, dx + size[0], dy + size[1]]
    else:
        pts = [c for _, p in picked for c in _coords(p)]
        bbox = [min(x for x, _ in pts), min(y for _, y in pts), max(x for x, _ in pts), max(y for _, y in pts)]

    ttext = target_sch.read_bytes().decode("utf-8")
    titems = items(ttext)
    eps = 1e-6
    hits = [(t, x, y) for t, s, e in titems if t != "lib_symbols" for x, y in _coords(ttext[s:e])
            if bbox[0] - eps <= x <= bbox[2] + eps and bbox[1] - eps <= y <= bbox[3] + eps]
    if hits:
        t, x, y = hits[0]
        raise BlockError(f"겹침: 영역 {[_num(v) for v in bbox]} 안에 기존 좌표 {len(hits)}개 (예: {t} {_num(x)},{_num(y)})")

    # 4~6. uuid 새로, 부품 번호, instances 프로젝트·경로
    try:
        rel = target_sch.resolve().relative_to(root_sch.resolve().parent).as_posix()
    except ValueError:
        raise BlockError(f"대상 시트가 최상위 회로도 폴더 밖에 있음: {target_sch}")
    spath = sheet_path(root_sch, rel)
    taken = _refs(target_sch.parent)
    refs, out = {}, []
    for t, p in picked:
        p = UUID.sub(lambda m: f'(uuid "{uuid.uuid4()}")', p)
        if t == "symbol" and (m := REF_PROP.search(p)):
            old = m[1]
            prefix = (re.match(r"^(.*?)(\d+)$", old) or [None, old])[1]
            fmt = "{}{:02d}" if prefix.startswith("#") else "{}{}"
            n = 1
            while fmt.format(prefix, n) in taken:
                n += 1
            new = fmt.format(prefix, n)
            taken.add(new)
            p = p.replace(f'(property "Reference" "{old}"', f'(property "Reference" "{new}"')
            p = p.replace(f'(reference "{old}")', f'(reference "{new}")')
            if not old.startswith("#"):
                refs[old] = new
            p = re.sub(r'\(project "[^"]*"', lambda _: f'(project "{root_sch.stem}"', p)
            p = re.sub(r'\(path "[^"]*"', lambda _: f'(path "{spath}"', p)
        out.append(p)

    # 7. 대상에 넣기: 뒤쪽(항목)부터 넣어야 앞쪽(lib_symbols) 위치가 그대로다
    si = next((s for t, s, _ in titems if t == "sheet_instances"), None)
    if si is None:
        si = len(ttext.rstrip()) - 1  # 마지막 ')'
    pos = ttext.rfind("\n", 0, si)
    ins = "".join("\n\t" + p for p in out)
    ttext = ttext[:pos] + ins + ttext[pos:] if pos != -1 else ttext[:si] + ins.lstrip("\n") + "\n" + ttext[si:]

    bls = _item(btext, "lib_symbols")
    tls = _item(ttext, "lib_symbols")
    if tls is None:
        raise BlockError(f"대상에 lib_symbols 없음: {target_sch}")
    name = lambda body: re.match(r'\(symbol "([^"]*)"', body)[1]
    have = {name(ttext[s:e]) for t, s, e in _children(ttext, tls[0]) if t == "symbol"}
    defs = [btext[s:e] for t, s, e in (_children(btext, bls[0]) if bls else []) if t == "symbol"]
    defs = [d for d in defs if name(d) not in have]
    if defs:
        close = tls[1] - 1
        pos = ttext.rfind("\n", tls[0], close)
        ins = "".join("\n\t\t" + d for d in defs)
        ttext = ttext[:pos] + ins + ttext[pos:] if pos != -1 else ttext[:close] + ins + "\n\t" + ttext[close:]

    _write(target_sch, ttext)
    return {"refs": refs, "added": len(out), "bbox": bbox}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="회로도 블록 찍기")
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("stamp")
    st.add_argument("--block", required=True)
    st.add_argument("--target", required=True)
    st.add_argument("--root", required=True)
    st.add_argument("--at", required=True)
    st.add_argument("--set", action="append", default=[])
    sub.add_parser("list")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            res = {"blocks": sorted(p.stem for p in BLOCKS.glob("*.kicad_sch"))}
        else:
            blk = Path(a.block)
            if not blk.exists():
                blk = BLOCKS / f"{a.block}.kicad_sch"
            if not blk.exists():
                raise BlockError(f"블록 없음: {a.block}")
            try:
                x, y = (float(v) for v in a.at.split(","))
                subs = dict(kv.split("=", 1) for kv in a.set)
            except ValueError:
                raise BlockError("인자 형식 오류: --at X,Y / --set K=V")
            res = stamp(blk, Path(a.target), Path(a.root), (x, y), subs)
    except BlockError as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
