"""회로도 부품 풋프린트의 랜드 패턴 대조 도구 (sch-verify). `python scripts/sch_verdict.py fp …`로 부른다.
  fp list <netlist.xml> --base <projects/<p>> --project-dir <KiCad 프로젝트 폴더> [--passives <passives.yaml>] -o <T>/fp/footprints.json
      (품번, 풋프린트)마다 한 묶음: 풋프린트 파일·sha256·패드 수·분류(cls)·데이터시트 PDF·이전 판정(reuse).
      cls: datasheet = 데이터시트 랜드 패턴과 대조, passive = passives.yaml 크기 코드와 이름 대조(size_ok),
           missing = 풋프린트 파일 없음, skip = 풋프린트 빈칸·TBD-·패드 1개 이하(시험점).
  fp req <footprints.json> <품번> --base <projects/<p>> --datasheet <프로젝트 기준 PDF> --pages <쪽[,쪽]>
      그 풋프린트의 패드를 같은 폴더의 <품번>.dims.yaml로 쓴다 (fp cmp의 기준, codex.footprint의 입력).
  fp cmp <dims.yaml> <pads.yaml> [-o <out.json>]
      풋프린트(dims) ↔ 데이터시트에서 읽은 패드(pads.yaml의 pads: [{name,x,y,w,h}], Y 위 +) 대조.
      도면 방향이 달라도 되게 0·90·180·270° 가운데 가장 맞는 방향으로 돌려 본다.
      풋프린트 패드가 더 작거나(0.01 초과) 중심이 0.05 mm 넘게 다르거나 이름이 한쪽에만 있으면 fail, 더 크기만 하면 pass.
      manual = 도구가 판정하지 않은 패드(같은 이름의 개수가 다름 — EP 분할 등, custom 모양 패드 — 중심 맞춤에서도 뺀다).
      종료 코드: 0 = pass·manual, 1 = fail.
좌표는 footprint.py와 같다(mm, Y 위 +).
"""
import argparse
import hashlib
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import footprint as F  # noqa: E402

DS_DIR = "02-PCB/05-Datasheet"
POS_TOL, SIZE_TOL = 0.05, 0.01
EPS = 1e-6  # 1.1 − 1.05 = 0.05000000000000004 같은 부동소수 오차 — 정확히 0.05는 '넘게'가 아니다


def lib_dirs(project_dir):
    """프로젝트 fp-lib-table의 {라이브러리 이름: 폴더}. 표에 없는 이름은 KiCad 설치 라이브러리에서 찾는다."""
    f = Path(project_dir) / "fp-lib-table"
    if not f.is_file():
        return {}
    out = {}
    for lib in F._all(F._sexpr(f.read_text(encoding="utf-8")), "lib"):
        name, uri = F._get(lib, "name"), F._get(lib, "uri")
        if name and uri:
            out[name[1]] = Path(uri[1].replace("${KIPRJMOD}", str(Path(project_dir))))
    return out


def read_pads(path):
    """.kicad_mod의 이름 있는 패드 (KiCad 원점 그대로, Y 위 +). custom 모양은 size가 기준 도형이라 custom: true."""
    pads = []
    for n in F._all(F._sexpr(Path(path).read_text(encoding="utf-8")), "pad"):
        p = F._pad(n)
        if not str(p["name"]):
            continue  # 이름 없는 패드(페이스트 조각·기구 구멍)는 랜드 패턴 대조 대상이 아님
        if n[3] == "custom":
            p["custom"] = True
        pads.append(p)
    return pads


def previous(base, skip=None):
    """이전 판정 파일들의 풋프린트 항목 {(품번, 풋프린트, sha256): {req_id, item}}. 새 파일이 먼저."""
    out = {}
    files = sorted(Path(base).glob("02-PCB/_temp/*/sch_verdict.yaml"), key=lambda f: f.stat().st_mtime, reverse=True)
    for f in files:
        if skip and f.parent.resolve() == Path(skip).resolve():
            continue  # 지금 요청의 판정 파일은 자기 자신의 근거가 될 수 없다
        try:
            v = yaml.safe_load(f.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError, UnicodeDecodeError):
            continue
        for it in (v.get("items") if isinstance(v, dict) else None) or []:
            fp = it.get("fp") if isinstance(it, dict) else None
            if it.get("kind") == "footprint" and isinstance(fp, dict) and fp.get("sha256") and it.get("result") in ("pass", "fail"):
                out.setdefault((fp.get("mpn"), fp.get("footprint"), fp["sha256"]), {"req_id": v.get("req_id"), "item": it})
    return out


def groups(netlist, base, project_dir, passives=(), skip=None):
    base, libs, prev = Path(base), lib_dirs(project_dir), previous(base, skip)
    sizes = {str(p.get("value")): str(p.get("size") or "") for p in passives or []}
    by = {}
    for c in ET.parse(netlist).getroot().iterfind("./components/comp"):
        by.setdefault((c.findtext("value", ""), c.findtext("footprint", "")), []).append(c.get("ref"))
    out = []
    for (mpn, fp), refs in sorted(by.items()):
        g = {"mpn": mpn, "footprint": fp, "refs": sorted(refs)}
        out.append(g)
        lib, _, name = fp.partition(":")
        f = libs.get(lib, F.KICAD_FP / f"{lib}.pretty") / f"{name}.kicad_mod"
        if not fp or mpn.startswith("TBD-"):
            g.update(cls="skip", why="풋프린트 빈칸" if not fp else "승인 대기 자리표시자")
            continue
        if not f.is_file():
            g.update(cls="missing", file=f.as_posix(), sha256=None)
            continue
        pads = read_pads(f)
        g.update(file=f.as_posix(), sha256=hashlib.sha256(f.read_bytes()).hexdigest(), pads=len(pads))
        value = re.sub(r"^N\.C\((.*)\)$", r"\1", mpn)
        if value in sizes and len(pads) <= 2:
            g.update(cls="passive", size=sizes[value], size_ok=bool(sizes[value]) and f"_{sizes[value]}_" in name)
        elif len(pads) <= 1:
            g.update(cls="skip", why="패드 1개 이하")
        else:
            ds = base / DS_DIR
            dirs = [d for d in ds.iterdir() if d.is_dir() and (d.name.startswith(mpn) or mpn.startswith(d.name))] if ds.is_dir() else []
            g.update(cls="datasheet", pdfs=sorted(p.relative_to(base).as_posix() for d in dirs for p in d.glob("*.pdf")))
            if hit := prev.get((mpn, fp, g["sha256"])):
                g["reuse"] = hit
    return out


def cmd_list(a):
    passives = yaml.safe_load(a.passives.read_text(encoding="utf-8")) if a.passives else []
    gs = groups(a.netlist, a.base, a.project_dir, passives, skip=a.o.parent.parent)
    cls = Counter(g["cls"] for g in gs)
    res = {"groups": gs, "summary": {**cls, "reuse": sum("reuse" in g for g in gs),
                                     "passive_mismatch": sum(g.get("size_ok") is False for g in gs)}}
    a.o.parent.mkdir(parents=True, exist_ok=True)
    a.o.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in gs:  # 화면에는 한 줄씩 — 전체는 파일에
        extra = {"datasheet": "재사용 " + str(g["reuse"]["req_id"]) if "reuse" in g else "pdf " + str(len(g.get("pdfs", []))),
                 "passive": f"size {g.get('size')} {'ok' if g.get('size_ok') else '불일치'}", "missing": "파일 없음", "skip": g.get("why", "")}[g["cls"]]
        print(f"{g['cls']:9} {g['mpn']} | {g['footprint']} | {','.join(g['refs'][:4])}{'…' if len(g['refs']) > 4 else ''} | 패드 {g.get('pads', '-')} | {extra}")
    print(json.dumps(res["summary"], ensure_ascii=False))
    return 0


def stem(mpn):
    return re.sub(r"[^\w.()+-]", "-", mpn)  # 파일 이름에 못 쓰는 글자(예: MCP1700T-3302E/TT의 /)


def cmd_req(a):
    gs = [g for g in json.loads(a.footprints.read_text(encoding="utf-8"))["groups"] if g["mpn"] == a.mpn and g["cls"] == "datasheet"]
    if len(gs) != 1:
        print(f"{a.mpn}: 데이터시트 대조 묶음이 {len(gs)}개 (하나여야 함)")
        return 2
    if not (a.base / a.datasheet).is_file():
        print(f"데이터시트 없음(프로젝트 기준 경로로 준다): {a.datasheet}")
        return 2
    g, pg = gs[0], [int(n) for n in a.pages.split(",")]
    # codex_agent는 패드의 p를 모아 그 쪽 그림을 Codex에 붙인다 — 쪽이 여럿이면 패드에 돌아가며 적는다
    pads = [{**p, "p": pg[i % len(pg)]} for i, p in enumerate(read_pads(g["file"]))]
    dst = a.footprints.parent / f"{stem(a.mpn)}.dims.yaml"
    dst.write_text(yaml.safe_dump({"mpn": stem(a.mpn), "datasheet": Path(a.datasheet).as_posix(), "pads": pads,
                                   "source": {"kind": "library", "part": a.mpn, "footprint": g["footprint"], "file": g["file"], "sha256": g["sha256"]}},
                                  allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps({"dims": dst.as_posix(), "pads": len(pads), "pages": pg}, ensure_ascii=False))
    return 0


def _centred(pads):
    """패드 중심들의 바깥 사각형 가운데를 원점으로 (패드 크기가 달라도 원점이 안 흔들리게 중심만 쓴다)."""
    xs, ys = [p["x"] for p in pads], [p["y"] for p in pads]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return [{**p, "x": p["x"] - cx, "y": p["y"] - cy} for p in pads]


def _rot(p, deg):
    t = math.radians(deg)
    q = {**p, "x": p["x"] * math.cos(t) - p["y"] * math.sin(t), "y": p["x"] * math.sin(t) + p["y"] * math.cos(t)}
    if deg % 180 == 90:
        q["w"], q["h"] = p["h"], p["w"]
    return q


def _pairs(a, b):
    pool, out = list(b), []
    for p in a:
        q = min((q for q in pool if q["name"] == p["name"]), key=lambda q: math.dist((p["x"], p["y"]), (q["x"], q["y"])))
        pool.remove(q)
        out.append((p, q))
    return out, sum(math.dist((p["x"], p["y"]), (q["x"], q["y"])) for p, q in out)


def cmp(ours, theirs):
    """ours = 풋프린트 패드, theirs = 데이터시트에서 읽은 패드. {rot, same, larger, smaller, moved, missing_in_ds, extra_in_ds, manual, verdict}."""
    norm = lambda pads: [{**F._eff(p), "name": str(p["name"]), **{k: float(p[k]) for k in ("x", "y")}} for p in pads]
    ours, theirs = norm(ours), norm(theirs)
    no, nt = Counter(p["name"] for p in ours), Counter(p["name"] for p in theirs)
    res = {"rot": 0, "same": 0, "larger": [], "smaller": [], "moved": [],
           "missing_in_ds": sorted(set(no) - set(nt)), "extra_in_ds": sorted(set(nt) - set(no)),
           "manual": [f"{n}: 풋프린트 {no[n]}개, 데이터시트 {nt[n]}개" for n in sorted(set(no) & set(nt)) if no[n] != nt[n]]}
    custom = {p["name"] for p in ours if p.get("custom")}  # size·at이 기준 도형 값이라 크기도 중심도 믿을 수 없다 (IM73A135 링 패드)
    res["manual"] += [f"{n}: custom 모양 — 위치·크기를 그림과 .kicad_mod로 확인" for n in sorted(custom & set(nt))]
    ok = {n for n in set(no) & set(nt) if no[n] == nt[n]} - custom
    a, b = [p for p in ours if p["name"] in ok], [p for p in theirs if p["name"] in ok]
    if a:
        a, b = _centred(a), _centred(b)
        cost, res["rot"], pairs = min(((c, r, pr) for r in (0, 90, 180, 270) for pr, c in [_pairs(a, [_rot(q, r) for q in b])]),
                                      key=lambda t: (round(t[0], 6), t[1]))
        for p, q in pairs:
            dx, dy, bad = p["x"] - q["x"], p["y"] - q["y"], False
            if abs(dx) > POS_TOL + EPS or abs(dy) > POS_TOL + EPS:
                res["moved"].append({"name": p["name"], "dx": round(dx, 4), "dy": round(dy, 4)})
                bad = True
            for k in ("w", "h"):
                d = float(p[k]) - float(q[k])
                if abs(d) > SIZE_TOL + EPS:
                    res["larger" if d > 0 else "smaller"].append({"name": p["name"], "key": k, "fp": round(float(p[k]), 4), "ds": round(float(q[k]), 4)})
                    bad = True
            res["same"] += not bad
    fail = res["smaller"] or res["moved"] or res["missing_in_ds"] or res["extra_in_ds"] or not a
    res["verdict"] = "fail" if fail else "manual" if res["manual"] else "pass"
    return res


def cmd_cmp(a):
    try:
        ours = yaml.safe_load(a.dims.read_text(encoding="utf-8"))["pads"]
        theirs = yaml.safe_load(a.pads.read_text(encoding="utf-8"))["pads"]
        res = cmp(ours, theirs)
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError) as e:
        print(f"패드 목록을 읽을 수 없음(pads: [{{name, x, y, w, h}}]): {e!r}")
        return 2
    text = json.dumps(res, ensure_ascii=False, indent=1)
    if a.o:
        a.o.write_text(text, encoding="utf-8")
    print(text)
    return 1 if res["verdict"] == "fail" else 0


def main(argv):
    ap = argparse.ArgumentParser(prog="sch_verdict.py fp", description="풋프린트 랜드 패턴 대조")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list")
    s.add_argument("netlist", type=Path)
    s.add_argument("--base", type=Path, required=True)
    s.add_argument("--project-dir", type=Path, required=True)
    s.add_argument("--passives", type=Path)
    s.add_argument("-o", type=Path, required=True)
    s = sub.add_parser("req")
    s.add_argument("footprints", type=Path)
    s.add_argument("mpn")
    s.add_argument("--base", type=Path, required=True)
    s.add_argument("--datasheet", required=True)
    s.add_argument("--pages", required=True)
    s = sub.add_parser("cmp")
    s.add_argument("dims", type=Path)
    s.add_argument("pads", type=Path)
    s.add_argument("-o", type=Path)
    a = ap.parse_args(argv)
    return {"list": cmd_list, "req": cmd_req, "cmp": cmd_cmp}[a.cmd](a)
