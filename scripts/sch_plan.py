"""회로도 계획 파일(sch_plan.yaml) 형식 검사와 KiCad 상위 시트 검사.

사용:
  python scripts/sch_plan.py check <plan.yaml> [--root-sch <root.kicad_sch>]
  python scripts/sch_plan.py inputs <plan.yaml> <sheet id> --specs <dir> [--ds shared/ds]
종료 코드: 0 문제 없음(inputs는 없음 줄이 있어도 0), 1 문제 있음, 2 사용법·파일 없음.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

try:
    from scripts import sch_block as sb
except ImportError:  # python scripts/sch_plan.py 로 직접 실행
    import sch_block as sb

KINDS = {"power", "data"}
CLASSES = {"clock", "fast", "slow", "analog"}


def load_plan(path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def _list(plan, key, out):
    """plan[key]의 매핑 항목만 돌려주고, 목록이 아니거나 매핑이 아닌 항목은 문제로 적는다."""
    v = plan.get(key)
    if v is None:
        return []
    if not isinstance(v, list):
        out.append(f"{key}는 목록이어야 함")
        return []
    ok = [x for x in v if isinstance(x, dict)]
    out += [f"{key} 항목이 매핑이 아님: {x}" for x in v if not isinstance(x, dict)]
    return ok


def _missing(out, what, item, keys):
    miss = [k for k in keys if not item.get(k)]
    out += [f"{what}에 {k} 없음: {item}" for k in miss]
    return not miss


def _parts_problem(s) -> str | None:
    """sheets[].parts는 없거나, 비어 있지 않은 글자들의 목록."""
    v = s.get("parts")
    if v is None or (isinstance(v, list) and all(isinstance(x, str) and x for x in v)):
        return None
    return f"시트 {s.get('id')}의 parts는 품번 글자 목록이어야 함: {v}"


def check_plan(plan) -> list[str]:
    if not isinstance(plan, dict):
        return ["계획 파일 최상위가 매핑이 아님"]
    out = []
    for k in ("project", "root", "sheets"):
        if not plan.get(k):
            out.append(f"필수 키 없음: {k}")
    sheets = _list(plan, "sheets", out)
    for s in sheets:
        _missing(out, "시트", s, ("id", "file"))
        if why := _parts_problem(s):
            out.append(why)
    ids = [s.get("id") for s in sheets]
    files = [s.get("file") for s in sheets]
    for what, vals in (("id", ids), ("file", files)):
        out += [f"시트 {what} 중복: {v}" for v in sorted({v for v in vals if v and vals.count(v) > 1})]
    linked = set()
    for l in _list(plan, "links", out):
        _missing(out, "links", l, ("from", "to", "kind", "nets"))
        a, b = l.get("from"), l.get("to")
        for end in (a, b):
            if end and end not in ids:
                out.append(f"links가 없는 시트를 가리킴: {end}")
        if a and a == b:
            out.append(f"links의 from과 to가 같음: {a}")
        if l.get("kind") and l["kind"] not in KINDS:
            out.append(f"links kind는 power|data: {l['kind']}")
        n = l.get("nets")
        if n and not (isinstance(n, list) and all(isinstance(x, str) and x for x in n)):
            out.append(f"links nets는 글자 목록이어야 함: {n}")
        linked |= {a, b}
    out += [f"어떤 links에도 안 나오는 시트: {i}" for i in ids if i and i not in linked]
    refs = []
    for c in _list(plan, "connectors", out):
        _missing(out, "connectors", c, ("ref", "sheet"))
        if c.get("sheet") and c["sheet"] not in ids:
            out.append(f"connectors가 없는 시트를 가리킴: {c.get('ref')} -> {c['sheet']}")
        refs.append(c.get("ref"))
    out += [f"커넥터 ref 중복: {r}" for r in sorted({r for r in refs if r and refs.count(r) > 1})]
    for s in _list(plan, "signals", out):
        if _missing(out, "signals", s, ("net", "class")) and s["class"] not in CLASSES:
            out.append(f"signals class는 clock|fast|slow|analog: {s['net']} -> {s['class']}")
    return out


def check_root(plan: dict, root_text: str) -> list[str]:
    out = check_plan(plan)
    if out:
        return out
    boxes = {}  # Sheetfile -> 시트 핀 이름 집합
    for t, s, e in sb.items(root_text):
        body = root_text[s:e]
        if t == "sheet":
            f = re.search(r'\(property "Sheetfile" "([^"]*)"', body)
            pins = {m[1] for _, ps, pe in sb._children(root_text, s) if _ == "pin"
                    for m in [re.match(r'\(pin "([^"]*)"', root_text[ps:pe])]}
            boxes[f[1] if f else None] = pins
        elif t == "symbol":
            lib = re.search(r'\(lib_id "([^"]*)"', body)
            if not (lib and lib[1].startswith(("power:", "hw_power:"))):
                out.append(f"상위 시트에 부품 심볼이 있음: {lib[1] if lib else body[:30]}")
    by_id = {s["id"]: s for s in plan.get("sheets") or []}
    for s in by_id.values():
        if s["file"] not in boxes:
            out.append(f"상위 시트에 시트 상자 없음(Sheetfile): {s['file']}")
    for l in plan.get("links") or []:
        for end in (l["from"], l["to"]):
            f = by_id[end]["file"]
            for n in l["nets"]:
                if f in boxes and n not in boxes[f]:
                    out.append(f"시트 {end}({f}) 상자에 시트 핀 없음: {n}")
    texts = " ".join(root_text[s:e] for t, s, e in sb.items(root_text) if t in ("text", "text_box"))
    for c in plan.get("connectors") or []:
        if c.get("external") and not re.search(rf"(?<![\w-]){re.escape(c['ref'])}(?![\w-])", texts):
            out.append(f"외부 커넥터 {c['ref']} 표시 글자가 상위 시트에 없음")
    return out


def sheet_inputs(plan: dict, sheet_id: str, specs_dir, ds_dir) -> list[str]:
    sheets = plan.get("sheets") if isinstance(plan, dict) else None
    if not isinstance(sheets, list):
        raise ValueError("sheets가 없거나 목록이 아님")
    sheet = next((s for s in sheets if isinstance(s, dict) and s.get("id") == sheet_id), None)
    if sheet is None:
        raise ValueError(f"계획에 없는 시트: {sheet_id}")
    if why := _parts_problem(sheet):
        raise ValueError(why)
    parts = sheet.get("parts") or []
    out = []
    for mpn in parts:
        # 사양 요약 파일 이름은 ds_figure.write_specs와 같은 규칙(글자·숫자·._- 밖은 -)
        for p in (Path(specs_dir) / (re.sub(r"[^\w.-]", "-", mpn) + ".yaml"), Path(ds_dir) / mpn / "ref.yaml"):
            out.append(str(p) if p.exists() else f"없음: {p}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("plan")
    c.add_argument("--root-sch")
    i = sub.add_parser("inputs")
    i.add_argument("plan")
    i.add_argument("sheet")
    i.add_argument("--specs", required=True)
    i.add_argument("--ds", default="shared/ds")
    a = ap.parse_args(argv)
    try:
        plan = load_plan(a.plan)
        if a.cmd == "inputs":
            lines = sheet_inputs(plan, a.sheet, a.specs, a.ds)
            print("\n".join(lines))
            return 0
        probs = check_plan(plan)
        if a.root_sch and not probs:
            probs += check_root(plan, Path(a.root_sch).read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as ex:
        print(f"읽을 수 없음: {ex}")
        return 2
    print("\n".join(probs) if probs else "문제 없음")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
