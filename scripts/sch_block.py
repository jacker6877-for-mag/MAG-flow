"""회로도 블록 찍기: 작은 .kicad_sch 블록을 대상 시트에 원문 글자 그대로 복사해 넣는다.

S-식을 파싱해 다시 쓰지 않고, 괄호 깊이 스캔으로 항목 위치만 찾아 잘라 붙인다(KiCad 서식 보존).

사용:
  python scripts/sch_block.py stamp --block <이름|경로> --target <sch> --root <root sch> --at X,Y [--set K=V ...]
  python scripts/sch_block.py register --src <sch> --name <이름> --purpose <용도> [--var K=설명 ...] [--source <출처>]
  python scripts/sch_block.py power --name <넷 이름>
  python scripts/sch_block.py list
출력은 JSON 한 줄. 실패하면 {"error": ...}와 종료 코드 1.
"""
import argparse
import json
import math
import os
import re
import sys
import time
import uuid
from datetime import date
from pathlib import Path

import yaml

KICAD_CLI = Path("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
BLOCKS = Path("shared/kicad/blocks")
POWER_LIB = Path("shared/kicad/hw_power.kicad_sym")
KICAD_POWER = KICAD_CLI.parents[1] / "share/kicad/symbols/power.kicad_sym"
GRID = 1.27
KINDS = {"symbol", "wire", "junction", "label", "global_label", "hierarchical_label", "no_connect"}
VAR = re.compile(r"(?<![$~^])\{([A-Z][A-Z0-9_]*)\}")  # ${...}·~{...}(윗줄)·^{...}(위첨자)·{slash} 등 KiCad 글자 문법은 제외
PIN_NAME = re.compile(r'\(name "[^"]*"')  # 핀 이름의 _{...}는 아래첨자(V_{DD})라 변수로 세지 않는다. VDD_{NAME}은 변수


def var_names(text):
    return {m[1] for m in VAR.finditer(PIN_NAME.sub("", text))}


COORD = re.compile(r"\((at|xy) (-?[\d.]+) (-?[\d.]+)")
REF_PROP = re.compile(r'\(property "Reference" "([^"]*)"')
LABEL = re.compile(r'\((?:global_label|hierarchical_label|label) "([^"]*)"\s*(?:\(shape \w+\)\s*)?'
                   r'\(at (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)')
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
    if sheet_file == Path(root_sch).name:  # 단일 시트 프로젝트: 최상위 파일 자신
        return f"/{root_uuid}"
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


def _shift(text: str, dx: float, dy: float) -> str:
    return COORD.sub(lambda m: f"({m[1]} {_num(float(m[2]) + dx)} {_num(float(m[3]) + dy)}", text)


def _safe(what: str, value: str) -> None:
    if '"' in value or "\\" in value:
        raise BlockError(f'{what} 값에 " 또는 \\ 사용 불가: {value}')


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
    if block_sch.is_dir():  # 블록 폴더 → <폴더>/<이름>.kicad_sch, 겹침 영역은 block.yaml size(라벨 글자 포함)
        if size is None and (meta := block_sch / "block.yaml").exists():
            size = (yaml.safe_load(meta.read_text(encoding="utf-8")) or {}).get("size")  # 없으면 좌표로 계산
        block_sch = block_sch / f"{block_sch.name}.kicad_sch"
    locks = sorted(p.name for p in target_sch.parent.glob("~*.lck"))
    if locks:
        raise BlockError(f"KiCad에서 열려 있음({', '.join(locks)}). KiCad를 닫고 다시 실행")
    if any(abs(v / GRID - round(v / GRID)) > 1e-6 for v in at):
        raise BlockError(f"격자 {GRID}mm 배수가 아닌 좌표: at={list(at)}")

    btext = block_sch.read_text(encoding="utf-8")
    picked = [(t, btext[s:e]) for t, s, e in items(btext) if t in KINDS]
    bls = _item(btext, "lib_symbols")
    defs = [btext[s:e] for t, s, e in (_children(btext, bls[0]) if bls else []) if t == "symbol"]

    # 1~2. 변수 치환(전원 심볼 정의 이름에도 변수가 있다), 빠진 변수·깨지는 글자는 쓰기 전에 거부
    for k, v in subs.items():
        _safe(k, v)
    sub = lambda p: VAR.sub(lambda m: subs.get(m[1], m[0]), p)
    picked = [(t, sub(p)) for t, p in picked]
    defs = [sub(d) for d in defs]
    missing = sorted(set().union(*map(var_names, [p for _, p in picked] + defs)))
    if missing:
        raise BlockError("변수 없음: " + ", ".join(missing))

    # 3. 좌표 이동 (lib_symbols 정의는 picked에 없으므로 옮기지 않는다)
    dx, dy = at
    picked = [(t, _shift(p, dx, dy)) for t, p in picked]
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
    refs, seen, out = {}, {}, []
    for t, p in picked:
        p = UUID.sub(lambda m: f'(uuid "{uuid.uuid4()}")', p)
        if t == "symbol" and (m := REF_PROP.search(p)):
            old = m[1]
            if old in seen:  # 다중 유닛 부품: 같은 옛 번호는 같은 새 번호
                new = seen[old]
            else:
                prefix = (re.match(r"^(.*?)(\d+)$", old) or [None, old])[1]
                fmt = "{}{:02d}" if prefix.startswith("#") else "{}{}"
                n = 1
                while fmt.format(prefix, n) in taken:
                    n += 1
                new = seen[old] = fmt.format(prefix, n)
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

    tls = _item(ttext, "lib_symbols")
    if tls is None:
        raise BlockError(f"대상에 lib_symbols 없음: {target_sch}")
    name = lambda body: re.match(r'\(symbol "([^"]*)"', body)[1]
    have = {name(ttext[s:e]) for t, s, e in _children(ttext, tls[0]) if t == "symbol"}
    defs = [d for d in defs if name(d) not in have]
    if defs:
        close = tls[1] - 1
        pos = ttext.rfind("\n", tls[0], close)
        ins = "".join("\n\t\t" + d for d in defs)
        ttext = ttext[:pos] + ins + ttext[pos:] if pos != -1 else ttext[:close] + ins + "\n\t" + ttext[close:]

    _write(target_sch, ttext)
    return {"refs": refs, "added": len(out), "bbox": bbox}


def power_symbol(name: str, lib: Path = POWER_LIB) -> str:
    """lib에 name 전원 심볼이 없으면 KiCad 표준 power:VDD 원문을 복사해 이름·Value만 바꿔 넣는다."""
    lib = Path(lib)
    _safe("전원 심볼 이름", name)
    text = lib.read_text(encoding="utf-8") if lib.exists() else \
        '(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "hw")\n)\n'
    if f'(symbol "{name}"' not in text:
        if not KICAD_POWER.exists():
            raise BlockError(f"KiCad 표준 전원 심볼 라이브러리 없음: {KICAD_POWER}")
        std = KICAD_POWER.read_text(encoding="utf-8")
        vdd = next(std[s:e] for t, s, e in items(std) if t == "symbol" and std[s:e].startswith('(symbol "VDD"'))
        # "VDD", "VDD_0_1", "VDD_1_1", 설명 속 \"VDD\"
        sym = re.sub(r'(?<=")VDD(?=(_\d+_\d+)?\\?")', lambda _: name, vdd)
        close = text.rstrip().rfind(")")
        text = text[:close].rstrip() + "\n\t" + sym + "\n" + text[close:]
        _write(lib, text)
    return f"{lib.stem}:{name}"


def register(src_sch: Path, name: str, purpose: str, vars: dict[str, str], source: str = "") -> Path:
    """src_sch를 블록 폴더(BLOCKS/name)로 등록. 부품 좌표는 왼쪽 위가 (0,0) 근처(격자 유지)가 되게 옮긴다."""
    src_sch = Path(src_sch)
    out = BLOCKS / name
    if out.exists():
        raise BlockError(f"이미 있는 블록: {out}")
    text = src_sch.read_text(encoding="utf-8")
    undeclared = sorted(var_names(text) - set(vars))
    if undeclared:
        raise BlockError("block.yaml vars에 없는 변수: " + ", ".join(undeclared))
    its = [(s, e) for t, s, e in items(text) if t in KINDS]
    pts = [c for s, e in its for c in _coords(text[s:e])]
    # 라벨 글자는 연결점에서 각도 방향으로 뻗는다. shortcut: 글자 폭을 글자당 1.27mm로 어림, 실제 폭이 필요하면 kicad-cli 출력으로 잰다
    for m in LABEL.finditer("".join(text[s:e] for s, e in its)):
        n, x, y, a = len(m[1]) * GRID + 2 * GRID, float(m[2]), float(m[3]), int(float(m[4])) % 360
        pts.append({0: (x + n, y), 90: (x, y - n), 180: (x - n, y), 270: (x, y + n)}.get(a, (x, y)))
    if not pts:
        raise BlockError(f"블록으로 옮길 항목 없음: {src_sch}")
    # 격자 배수만큼만 옮겨야 핀이 격자 위에 남는다
    dx, dy = (-math.floor(min(v) / GRID + 1e-6) * GRID for v in zip(*pts))
    for s, e in reversed(its):
        text = text[:s] + _shift(text[s:e], dx, dy) + text[e:]
    size = [round(math.ceil((max(v) + d) / GRID - 1e-6) * GRID, 4) for v, d in zip(zip(*pts), (dx, dy))]
    out.mkdir(parents=True)
    _write(out / f"{name}.kicad_sch", text)
    meta = {"name": name, "purpose": purpose, "status": "신규", "size": size, "vars": dict(vars),
            "source": source or f"{src_sch.as_posix()} ({date.today().isoformat()})"}
    _write(out / "block.yaml", yaml.safe_dump(meta, allow_unicode=True, sort_keys=False))
    return out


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
    rg = sub.add_parser("register")
    rg.add_argument("--src", required=True)
    rg.add_argument("--name", required=True)
    rg.add_argument("--purpose", required=True)
    rg.add_argument("--var", action="append", default=[])
    rg.add_argument("--source", default="")
    pw = sub.add_parser("power")
    pw.add_argument("--name", required=True)
    sub.add_parser("list")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            res = {"blocks": sorted(p.parent.name for p in BLOCKS.glob("*/block.yaml"))}
        elif a.cmd == "power":
            res = {"lib_id": power_symbol(a.name)}
        elif a.cmd == "register":
            try:
                vs = dict(kv.split("=", 1) for kv in a.var)
            except ValueError:
                raise BlockError("인자 형식 오류: --var K=설명")
            res = {"block": register(Path(a.src), a.name, a.purpose, vs, a.source).as_posix()}
        else:
            blk = Path(a.block)
            if not blk.exists():
                blk = BLOCKS / a.block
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
