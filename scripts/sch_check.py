"""회로도 규칙 검사. kicad-cli의 넷리스트(XML)·ERC(JSON)를 읽어 SCH-S02·S08·S09·S13·정격을 판정한다.
사용: python scripts/sch_check.py <root.kicad_sch> --approved <specs 폴더> [--passives passives.yaml]
      [--rail NAME=전압 ...] [--plan sch_plan.yaml] [--blocks blocks.yaml] -o <결과.json>   종료 코드: 0 = 통과(L1·L2 없음), 1 = 실패, 2 = 파일 없음
"""
import argparse
import json
import math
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
    from scripts.sch_plan import check_plan, load_plan
except ImportError:  # python scripts/sch_check.py 로 직접 실행할 때
    from sch_block import KICAD_CLI
    from sch_plan import check_plan, load_plan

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
    pintypes = {(o.get("ref"), o.get("pin")): o.get("pintype", "") for o in root.iterfind("./nets/net/node")}
    return {"parts": parts, "nets": nets, "pintypes": pintypes}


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


def load_classes(specs_dir):
    """{mpn: part_class} — mpn·order_mpn 모두."""
    out = {}
    for f in Path(specs_dir).glob("*.yaml"):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        out |= {d[k]: str(d.get("part_class") or "") for k in ("mpn", "order_mpn") if d.get(k)}
    return out


def prefix_of(ref):
    return re.sub(r"\d+$", "", ref)


def item(rule, status, msg, refs):
    return {"rule": rule, "status": status, "msg": msg, "refs": refs}


def evaluate(net, erc, approved, passives=None, rails=None, plan=None, blocks=None, classes=None):
    passives, rails = list(passives or []), rails or {}
    items = []
    parts = {r: p for r, p in net["parts"].items() if not r.startswith("#")}  # 전원 심볼·PWR_FLAG 제외

    vs = [v for s in (erc or {}).get("sheets", []) for v in s.get("violations", [])]
    errs = [v for v in vs if v.get("severity") == "error"]
    warns = sum(v.get("severity") == "warning" for v in vs)
    if erc is None:
        items.append(item("ERC", "L1", "ERC 결과가 없음 (검사를 못 돌림)", []))
    elif "sheets" not in erc:
        items.append(item("ERC", "L1", "ERC 결과 형식 이상", []))
    elif errs:
        items.append(item("ERC", "L1", f"ERC 오류 {len(errs)}건", sorted({v.get("type", "?") for v in errs})))
    if warns:
        items.append(item("ERC", "info", f"ERC 경고 {warns}건", []))
    if not parts:
        items.append(item("NET", "L1", "넷리스트에 부품이 없음", []))

    # TBD- 임시 심볼은 승인 뒤 풋프린트가 정해진다 (SCH-S08 info로 따로 나옴)
    no_fp = sorted(r for r, p in parts.items() if not p["footprint"] and not p["value"].startswith("TBD-"))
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
            if short not in rails:
                items.append(item("RATING", "L2", "레일 전압 미지정", [name]))

    groups = defaultdict(list)
    for ref, p in parts.items():
        groups[(prefix_of(ref), p["value"])].append(ref)
    for (pre, val), refs in sorted(groups.items()):
        fps = {parts[r]["footprint"] for r in refs}
        if len(fps) > 1:
            items.append(item("SCH-S09", "L2", f"{pre} {val}: 풋프린트 {len(fps)}종", sorted(refs)))
        elif len(refs) == 1 and pre in ("R", "C") and not NC_RE.match(val):
            items.append(item("SCH-S09", "info", f"{pre} {val}: 한 번만 쓰인 값", refs))

    for p in passives:
        if "size" in p and not isinstance(p["size"], str):
            raise ValueError(f"passives.yaml의 size는 따옴표로 감싼 문자열이어야 함: {p['size']}")
    rating = {(p.get("value"), p.get("size")): str(p.get("rating") or "") for p in passives}
    for name, volt in rails.items():
        for rname, pins in net["nets"].items():
            if rname.rsplit("/", 1)[-1] != name:
                continue
            for ref in sorted({r for r, _ in pins if r in parts and prefix_of(r) == "C"
                               and not parts[r]["value"].startswith("N.C")}):
                m = SIZE_RE.search(parts[ref]["footprint"])
                rt = RATING_RE.search(rating.get((parts[ref]["value"], m[1] if m else ""), ""))
                if not rt:
                    items.append(item("RATING", "L2", "정격 미확인", [ref]))
                elif float(rt[1]) < volt * 2:
                    items.append(item("RATING", "L2", f"{ref}: 정격 {rt[1]}V < 레일 {name} {volt}V x2", [ref]))

    if plan is not None or blocks is not None:  # 새 검사는 계획·장부가 있을 때만
        items += _emi(net, parts, approved, passives, plan, blocks, classes or {})
    return {"pass": not any(i["status"] in ("L1", "L2") for i in items), "items": items}


def _real_caps(parts, pins):
    return {r for r, _ in pins if r in parts and prefix_of(r) == "C" and not NC_RE.match(parts[r]["value"])}


def _emi(net, parts, approved, passives, plan, blocks, classes):
    """EMI 점검(EMI-ESD·DEC·FILT·SER)과 블록 장부 대조(REPORT). 장부의 deviations에 사유가 있으면 info로 내린다."""
    out, nets, pintypes = [], net["nets"], net.get("pintypes", {})
    short = lambda n: n.rsplit("/", 1)[-1]
    esd_mpns = {p.get("mpn") for p in passives or [] if str(p.get("class", "")).lower() in ("esd", "tvs")}
    prot = {r for r, p in parts.items()
            if p["value"] in esd_mpns or (p["value"] in approved and re.search("ESD|TVS", classes.get(p["value"], ""), re.I))}
    if plan is not None:
        for c in plan.get("connectors") or []:
            if not c.get("external"):
                continue
            for name, pins in sorted(nets.items()):
                if any(r == c["ref"] for r, _ in pins) and not short(name).endswith("GND") \
                        and not any(r in prot for r, _ in pins):
                    out.append(item("EMI-ESD", "L2", f"{name}: 외부 커넥터 {c['ref']}의 신호 넷에 보호 소자(ESD·TVS)가 없음",
                                    [name, c["ref"]]))
        for s in plan.get("signals") or []:
            if s.get("class") not in ("clock", "fast"):
                continue
            hit = [pins for name, pins in nets.items() if s["net"] in (name, short(name))]
            if not hit:
                out.append(item("EMI-SER", "L2", f"{s['net']}: 계획의 넷이 회로도에 없음", [s["net"]]))
            elif not any(r in parts and prefix_of(r) == "R" and not NC_RE.match(parts[r]["value"])
                         for pins in hit for r, _ in pins):
                out.append(item("EMI-SER", "L2", f"{s['net']}: {s['class']} 신호 넷에 직렬 저항이 없음", [s["net"]]))
    if not pintypes:
        out.append(item("EMI-DEC", "L2", "넷리스트에 핀 종류가 없어 검사하지 못함", []))
    for name, pins in sorted(nets.items()):
        if short(name).endswith("GND"):
            continue
        n = len({p for p in pins if pintypes.get(p) == "power_in" and prefix_of(p[0]) == "U"})
        if n and len(_real_caps(parts, pins)) < n:
            out.append(item("EMI-DEC", "L2", f"{name}: 전원 입력 핀 {n}개에 캐패시터 {len(_real_caps(parts, pins))}개", [name]))
        if short(name).startswith("VDD_") and not any(prefix_of(r) in ("B", "L") for r, _ in pins):
            out.append(item("EMI-FILT", "L2", f"{name}: 비드·인덕터가 없음", [name]))
    if blocks is not None:
        listed = {}
        for b in blocks.get("blocks") or []:
            for p in b.get("parts") or []:
                listed[p.get("ref")] = listed.get(p.get("ref")) or all(str(p.get(k) or "").strip() for k in ("role", "why"))
        for ref in sorted(parts):
            if ref not in listed:
                out.append(item("REPORT", "L2", f"{ref}: 블록 장부 parts에 없음", [ref]))
            elif not listed[ref]:
                out.append(item("REPORT", "L2", f"{ref}: 블록 장부 role·why가 비었음", [ref]))
        for b in blocks.get("blocks") or []:
            for pn in b.get("place_near") or []:
                if not str(pn.get("near") or "").strip():
                    out.append(item("REPORT", "L2", "place_near에 near 없음", [str(pn.get("part"))]))
                for ref in (pn.get("part"), str(pn.get("near") or "").split(".")[0]):
                    if ref and ref not in parts:
                        out.append(item("REPORT", "L2", f"place_near의 {ref}가 넷리스트에 없음", [str(ref)]))
    devs = [d for b in (blocks or {}).get("blocks") or [] for d in b.get("deviations") or []]
    for i in out:
        keys = set(i["refs"]) | {short(r) for r in i["refs"]}
        for d in devs:
            if d.get("rule") == i["rule"] and d.get("target") in keys and str(d.get("reason") or "").strip():
                i["status"], i["msg"] = "info", f"{i['msg']} (사유: {str(d['reason']).strip()})"
                break
    return out


def blocks_problems(b):
    """blocks.yaml 형식 문제 한 줄(없으면 None)."""
    if not isinstance(b, dict):
        return "blocks 파일 최상위가 매핑이 아님"
    if not isinstance(b.get("blocks"), list):
        return "blocks가 목록이 아님"
    for e in b["blocks"]:
        if not isinstance(e, dict):
            return "blocks 항목이 매핑이 아님"
        for k in ("parts", "place_near", "deviations"):
            v = e.get(k)
            if v is not None and not (isinstance(v, list) and all(isinstance(x, dict) for x in v)):
                return f"blocks의 {k}가 매핑 목록이 아님"
    return None


def parse_rail(text):
    """`VBUS=5.0` -> ("VBUS", 5.0). 형식이 틀리면 argparse 오류."""
    name, sep, volt = text.partition("=")
    try:
        if not sep or not name or not math.isfinite(v := float(volt)):
            raise ValueError
        return name, v
    except ValueError:
        raise argparse.ArgumentTypeError(f"--rail은 NAME=전압(숫자) 형식이어야 함: {text!r}")


def failed(rule, msg):
    """실패 결과. 어떤 실패든 -o를 이것으로 덮어써 이전 회차의 통과 파일이 남지 않게 한다."""
    return {"pass": False, "items": [item(rule, "L1", msg, [])]}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--approved", required=True)
    ap.add_argument("--passives")
    ap.add_argument("--rail", action="append", type=parse_rail, default=[], help="NAME=전압, 반복 가능")
    ap.add_argument("--plan", help="sch_plan.yaml (EMI-ESD·SER 검사)")
    ap.add_argument("--blocks", help="blocks.yaml (REPORT 검사, 사유 deviations)")
    ap.add_argument("-o", required=True)
    a = ap.parse_args(argv)
    for f in (a.plan, a.blocks):
        if f and not Path(f).is_file():
            print(f"파일이 없음: {f}")
            return 2
    passives = yaml.safe_load(Path(a.passives).read_text(encoding="utf-8")) if a.passives else []
    try:
        plan = load_plan(a.plan) if a.plan else None
        blocks = yaml.safe_load(Path(a.blocks).read_text(encoding="utf-8")) if a.blocks else None
    except (OSError, yaml.YAMLError) as e:
        print(f"읽을 수 없음: {str(e).splitlines()[0] if str(e) else e}")
        return 2
    if plan is not None and (probs := check_plan(plan)):
        print(f"--plan 문제: {'; '.join(probs)}")
        return 2
    if a.blocks and (msg := blocks_problems(blocks)):
        print(f"--blocks 문제: {msg}")
        return 2
    try:
        with tempfile.TemporaryDirectory() as d:
            xml, erc = export(a.root, d)
            res = evaluate(load_netlist(xml), load_erc(erc), load_approved(a.approved), passives or [],
                           dict(a.rail), plan, blocks, load_classes(a.approved))
    except (subprocess.CalledProcessError, OSError) as e:
        err = e.stderr.decode("utf-8", "replace") if isinstance(getattr(e, "stderr", None), bytes) else str(e)
        res = failed("ERC", f"kicad-cli 실패: {err.strip()[-300:]}")
    except (ValueError, ET.ParseError) as e:  # size 따옴표 없음, 깨진 ERC JSON·넷리스트 XML
        res = failed("INPUT", str(e))
    Path(a.o).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in res["items"]:
        print(i["status"], i["rule"], i["msg"], i["refs"])
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
