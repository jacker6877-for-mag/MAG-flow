"""회로도 규칙 검사. kicad-cli의 넷리스트(XML)·ERC(JSON)를 읽어 SCH-S02·S08·S09·S13·정격을 판정한다.
사용: python scripts/sch_check.py <root.kicad_sch> --approved <specs 폴더> [--passives passives.yaml]
      [--rail NAME=전압 ...] -o <결과.json>   종료 코드: 0 = 통과(L1·L2 없음), 1 = 실패
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import yaml

try:
    from scripts.sch_block import KICAD_CLI
except ImportError:  # python scripts/sch_check.py 로 직접 실행할 때
    from sch_block import KICAD_CLI

PREFIXES = {"R", "C", "L", "D", "Q", "U", "J", "B", "MIC"}
APPROVED_PREFIXES = {"U", "J", "L", "MIC", "D", "Q"}  # 승인 목록(또는 passives mpn)에 있어야 하는 접두어
R_RE = re.compile(r"^\d+(\.\d+)?[RKM]$")
C_RE = re.compile(r"^\d+(\.\d+)?[pnu]F$")
NC_RE = re.compile(r"^N\.C(\(.+\))?$")
RATING_RE = re.compile(r"(\d+(?:\.\d+)?)V")
SIZE_RE = re.compile(r"_(\d{4})_")


def export(root_sch, out_dir):
    """kicad-cli로 넷리스트와 ERC를 낸다. (netlist.xml, erc.json) 경로를 돌려준다."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    xml, erc = out_dir / "netlist.xml", out_dir / "erc.json"
    for args in (["sch", "export", "netlist", "--format", "kicadxml", "-o", str(xml)],
                 ["sch", "erc", "--format", "json", "--severity-all", "-o", str(erc)]):
        subprocess.run([str(KICAD_CLI), *args, str(root_sch)], check=True, capture_output=True)
    return xml, erc


def load_netlist(xml):
    root = ET.parse(xml).getroot()
    parts = {}
    for c in root.iterfind("./components/comp"):
        lib = c.find("libsource")
        parts[c.get("ref")] = {"value": c.findtext("value", ""), "footprint": c.findtext("footprint", ""),
                               "lib": lib.get("lib", "") if lib is not None else ""}
    nets = {n.get("name"): [(o.get("ref"), o.get("pin")) for o in n.iterfind("node")]
            for n in root.iterfind("./nets/net")}
    return {"parts": parts, "nets": nets}


def load_erc(path):
    """ERC JSON. 파일이 없으면 None (evaluate가 L1로 처리)."""
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def load_approved(specs_dir):
    out = set()
    for f in Path(specs_dir).glob("*.yaml"):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        out |= {d[k] for k in ("mpn", "order_mpn") if d.get(k)}
    return out


def prefix_of(ref):
    return re.sub(r"\d+$", "", ref)


def item(rule, status, msg, refs):
    return {"rule": rule, "status": status, "msg": msg, "refs": refs}


def evaluate(net, erc, approved, passives=None, rails=None):
    passives, rails = list(passives or []), rails or {}
    items = []
    parts = {r: p for r, p in net["parts"].items() if not r.startswith("#")}  # 전원 심볼·PWR_FLAG 제외

    errs = [v for s in (erc or {}).get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "error"]
    if erc is None:
        items.append(item("ERC", "L1", "ERC 결과가 없음 (검사를 못 돌림)", []))
    elif errs:
        items.append(item("ERC", "L1", f"ERC 오류 {len(errs)}건", sorted({v.get("type", "?") for v in errs})))
    if not parts:
        items.append(item("NET", "L1", "넷리스트에 부품이 없음", []))

    no_fp = sorted(r for r, p in parts.items() if not p["footprint"])
    if no_fp:
        items.append(item("FP", "L1", "풋프린트가 비어 있음", no_fp))

    mpns = {p.get("mpn") for p in passives if p.get("mpn")}
    for ref, p in sorted(parts.items()):
        pre, val = prefix_of(ref), p["value"]
        if val.startswith("TBD-"):
            items.append(item("SCH-S08", "info", f"{val}: 승인 대기", [ref]))
        elif pre in APPROVED_PREFIXES and val not in approved and not (pre in ("D", "Q") and val in mpns):
            items.append(item("SCH-S08", "L2", f"{val}: 승인된 부품(specs)에 없음", [ref]))
        if pre not in PREFIXES and not pre.startswith("TP-"):
            items.append(item("SCH-S13", "L2", f"허용되지 않는 부품 번호 접두어 {pre}", [ref]))
        elif (pre == "R" and not R_RE.match(val)) or (pre == "C" and not C_RE.match(val)):
            if not (NC_RE.match(val) or val.startswith("TBD-")):
                items.append(item("SCH-S13", "L2", f"값 표기 형식 위반: {val}", [ref]))

    for name, pins in sorted(net["nets"].items()):
        short = name.rsplit("/", 1)[-1]
        if short.startswith("VDD_") or short in ("VBUS", "+BAT"):
            caps = {r for r, _ in pins if r in parts and prefix_of(r) == "C" and not NC_RE.match(parts[r]["value"])}
            if len(caps) < 3:
                items.append(item("SCH-S02", "L2", f"{name}: 캐패시터 {len(caps)}개 (3개 이상 필요)", [name]))

    groups = defaultdict(list)
    for ref, p in parts.items():
        groups[(prefix_of(ref), p["value"])].append(ref)
    for (pre, val), refs in sorted(groups.items()):
        fps = {parts[r]["footprint"] for r in refs}
        if len(fps) > 1:
            items.append(item("SCH-S09", "L2", f"{pre} {val}: 풋프린트 {len(fps)}종", sorted(refs)))
        elif len(refs) == 1 and pre in ("R", "C") and not NC_RE.match(val):
            items.append(item("SCH-S09", "info", f"{pre} {val}: 한 번만 쓰인 값", refs))

    rating = {(p.get("value"), str(p.get("size"))): p.get("rating", "") for p in passives}
    for name, volt in rails.items():
        for rname, pins in net["nets"].items():
            if rname.rsplit("/", 1)[-1] != name:
                continue
            for ref in sorted({r for r, _ in pins if r in parts and prefix_of(r) == "C"}):
                m = SIZE_RE.search(parts[ref]["footprint"])
                rt = RATING_RE.search(rating.get((parts[ref]["value"], m[1] if m else ""), ""))
                if rt and float(rt[1]) < volt * 2:
                    items.append(item("RATING", "L2", f"{ref}: 정격 {rt[1]}V < 레일 {name} {volt}V x2", [ref]))

    return {"pass": not any(i["status"] in ("L1", "L2") for i in items), "items": items}


def parse_rail(text):
    """`VBUS=5.0` -> ("VBUS", 5.0). 형식이 틀리면 argparse 오류."""
    name, sep, volt = text.partition("=")
    try:
        if not sep or not name:
            raise ValueError
        return name, float(volt)
    except ValueError:
        raise argparse.ArgumentTypeError(f"--rail은 NAME=전압(숫자) 형식이어야 함: {text!r}")


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--approved", required=True)
    ap.add_argument("--passives")
    ap.add_argument("--rail", action="append", type=parse_rail, default=[], help="NAME=전압, 반복 가능")
    ap.add_argument("-o", required=True)
    a = ap.parse_args(argv)
    passives = yaml.safe_load(Path(a.passives).read_text(encoding="utf-8")) if a.passives else []
    with tempfile.TemporaryDirectory() as d:
        xml, erc = export(a.root, d)
        res = evaluate(load_netlist(xml), load_erc(erc), load_approved(a.approved), passives or [],
                       dict(a.rail))
    Path(a.o).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in res["items"]:
        print(i["status"], i["rule"], i["msg"], i["refs"])
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
