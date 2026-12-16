"""회로도 계획 파일(sch_plan.yaml) 형식 검사와 KiCad 상위 시트 검사.

사용:
  python scripts/sch_plan.py check <plan.yaml> [--root-sch <root.kicad_sch>]
  python scripts/sch_plan.py inputs <plan.yaml> <sheet id> --specs <dir> [--ds shared/ds]
종료 코드: 0 문제 없음, 1 문제 있음, 2 사용법·파일 없음.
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


def check_plan(plan: dict) -> list[str]:
    out = []
    for k in ("project", "root", "sheets"):
        if not plan.get(k):
            out.append(f"필수 키 없음: {k}")
    sheets = plan.get("sheets") or []
    ids, files = [], []
    for s in sheets:
        for k in ("id", "file"):
            if not s.get(k):
                out.append(f"시트에 {k} 없음: {s}")
        ids.append(s.get("id"))
        files.append(s.get("file"))
    for what, vals in (("id", ids), ("file", files)):
        out += [f"시트 {what} 중복: {v}" for v in sorted({v for v in vals if vals.count(v) > 1})]
    linked = set()
    for l in plan.get("links") or []:
        a, b = l.get("from"), l.get("to")
        for end in (a, b):
            if end not in ids:
                out.append(f"links가 없는 시트를 가리킴: {end}")
        if a == b:
            out.append(f"links의 from과 to가 같음: {a}")
        if l.get("kind") not in KINDS:
            out.append(f"links kind는 power|data: {l.get('kind')}")
        if not l.get("nets"):
            out.append(f"links nets가 비었음: {a}->{b}")
        linked |= {a, b}
    out += [f"어떤 links에도 안 나오는 시트: {i}" for i in ids if i and i not in linked]
    refs = []
    for c in plan.get("connectors") or []:
        if c.get("sheet") not in ids:
            out.append(f"connectors가 없는 시트를 가리킴: {c.get('ref')} -> {c.get('sheet')}")
        refs.append(c.get("ref"))
    out += [f"커넥터 ref 중복: {r}" for r in sorted({r for r in refs if refs.count(r) > 1})]
    for s in plan.get("signals") or []:
        if s.get("class") not in CLASSES:
            out.append(f"signals class는 clock|fast|slow|analog: {s.get('net')} -> {s.get('class')}")
    return out


def check_root(plan: dict, root_text: str) -> list[str]:
    out = []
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
    sheet = next(s for s in plan["sheets"] if s["id"] == sheet_id)
    out = []
    for mpn in sheet.get("parts") or []:
        for p in (Path(specs_dir) / f"{mpn}.yaml", Path(ds_dir) / mpn / "ref.yaml"):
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
            return 1 if any(x.startswith("없음:") for x in lines) else 0
        probs = check_plan(plan)
        if a.root_sch and not probs:
            probs += check_root(plan, Path(a.root_sch).read_text(encoding="utf-8"))
    except (OSError, StopIteration, yaml.YAMLError) as ex:
        print(f"읽을 수 없음: {ex}")
        return 2
    print("\n".join(probs) if probs else "문제 없음")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
