"""PCB 검증 도구 (pcb-verify 에이전트). 설계: docs/superpowers/specs/2026-12-18-pcb-verify-design.md

  python scripts/pcb_verify.py rules [<fab.yaml>] -o <이름.kicad_dru> [--capability <yaml>]
  python scripts/pcb_verify.py drc <board.kicad_pcb> --work <작업 폴더> [--fab <fab.yaml>] [--reasons <placement.yaml>] [-o drc.json]
  python scripts/pcb_verify.py footprint <board.kicad_pcb> --parts <01-Case/03-PCB/parts> [-o footprint.json]
  python scripts/pcb_verify.py fpreq <board.kicad_pcb> <ref> --base <프로젝트 폴더> --datasheet <프로젝트 기준 PDF> --pages <쪽[,쪽]> -o <작업 폴더>/fp
  python scripts/pcb_verify.py measure <board.kicad_pcb> [--nets A,B] [--current NET=암페어,…] [--fab <fab.yaml>] [-o measure.json]
  python scripts/pcb_verify.py emc <board.kicad_pcb> --routing <routing.yaml> [-o emc.json]
  python scripts/pcb_verify.py hash <KiCad 프로젝트 폴더>
  python scripts/pcb_verify.py check <pcb_verdict.yaml> --base <프로젝트 폴더> --project-dir <KiCad 프로젝트 폴더>

rules : shared/pcb/jlcpcb_capability.yaml + 제작 사양(fab.yaml: layers, outer_copper_oz. 없으면 기본 4층 1oz)으로
        KiCad 설계 규칙 파일을 만든다. pcb와 pcb-verify가 같이 쓴다.
drc   : 프로젝트 폴더를 <작업 폴더>/drc/에 복사하고, 복사본에 위 규칙 파일을 붙여 kicad-cli DRC를 돌린다.
        원본은 읽기만 한다. 위반을 종류별로 세어 JSON으로 낸다. 실크·글자는 L2, 라이브러리 비교는 정보, 나머지는 L1. L1이 없으면 종료 0, 있으면 1.
        실크 규칙은 사용자가 넣은 글자·그림에만 건다(풋프린트 안의 실크는 KiCad 표준이 0.1이라 뺀다, 사용자 결정 2026-12-18).
        --reasons의 deviations[{id: <위반 종류>, target: <설명에 든 글자>, reason}]에 사유가 있는 회로 불일치·L2는 waived로 센다.
footprint : 보드의 풋프린트 패드를 기구의 <품번>.dims.yaml(데이터시트 랜드 패턴)과 대조한다. 품번 = 풋프린트 Value.
        dims가 없는 부품은 no_dims로 낸다(pcb-verify가 데이터시트로 직접 본다). 어긋남이 있으면 종료 1.
fpreq : 보드의 <ref> 패드를 codex.footprint 입력(<품번>.dims.yaml)으로 -o 폴더에 쓴다. Codex가 --pages의 랜드 패턴 쪽을 따로 읽어
        같은 폴더에 <품번>.fp_diff.json을 낸다(ours = 보드, codex = 데이터시트). 기구의 parts 폴더에는 쓰지 않는다.
measure : 넷별 최소 선폭·길이·비아 수·레이어. --current를 주면 IPC-2221 식으로 필요한 폭과 비교한다(PCB-S03).
        이름이 _P/_N, +/-, DP/DM으로 끝나는 쌍은 길이 차를 낸다. pcbnew가 필요해 KiCad 파이썬으로 다시 실행한다.
emc   : 배선 규칙(rules/pcb-emc-rules.md) 측정. 내층 배선 수(E02), 전원 클래스의 좁은 구간(E13), 중요 넷(USB·Clock·Analog)이
        전원 넷과 2.1 안에서 나란한 구간(E11)·USB 3W(E24), 중요 넷 비아–GND 비아 거리(E07), GND 비아가 없는 가장 큰 빈 원(E08).
        같은 층 배선끼리만 잰다(패드·Zone 구리는 안 봄). pour_fits 줄에는 gnd_between(두 배선 사이 가운데 점 가운데 채워진 GND Zone 안인 비율)·gnd_via_max(그 점들에서 GND 비아까지 가장 먼 거리)·at을 붙인다. E11의 pour_fits는 간격이 0.85 이상이라 사이에 GND Pour가 들어갈 수 있다는 뜻일 뿐,
        실제 구리·비아 유무는 그림으로 확인한다. 측정만 하고 종료 코드는 0(판정은 pcb-verify).
        routing.yaml에 pair_paths[{name, max_skew, p: [[넷, 시작 패드, 끝 패드], …], n: […]}]가 있으면 쌍의 실제 신호 경로(패드→패드 최단)를
        방향마다 재어 길이 차를 낸다. 넷 길이 합계는 커넥터 반대쪽 열의 가지까지 더해 경로 길이가 아니다. 평면 길이(비아 길이 0).
spacing : PCBA 부품 간격. 같은 면 부품끼리 바깥 끝(패드와 Fab층 몸체 중 더 나온 쪽, 외접 사각형) 사이 거리를 재어
        공정 능력 파일 assembly.part_to_part 표(풋프린트 이름으로 나눈 종류 쌍)와 비교한다. 재는 법은 JLCPCB 그림
        (smd-component-spacing-measurement-method.png: 리드 쪽은 패드 끝, 리드 없는 쪽은 몸체 끝). 표에 없는 종류(커넥터·모듈·스위치 등)는
        unclassified로 내고 판정하지 않는다. 미달이 있으면 종료 1.
hash  : KiCad 파일의 {상대 경로: sha256} (sch_verdict.py와 같은 값).
check : 판정 파일(shared/contracts/pcb.md) 형식·근거·해시 검사. 문제가 없으면 종료 0, 있으면 문장을 내고 1.
"""
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CAPABILITY = ROOT / "shared" / "pcb" / "jlcpcb_capability.yaml"
KICAD_CLI = Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")

# (규칙 이름, 기준값 키, 조건, 제약). 뒤에 오는 규칙이 앞의 것보다 우선한다 (KiCad 사용자 규칙)
RULES = [
    ("track width", "track_width", "A.Type == 'track'", "track_width"),
    ("clearance", "clearance", None, "clearance"),
    ("pad to track", "pad_to_track", "A.Type == 'pad' && B.Type == 'track'", "clearance"),
    ("smd pad to pad", "smd_pad_to_pad", "A.Type == 'pad' && B.Type == 'pad' && A.Pad_Type == 'SMD' && B.Pad_Type == 'SMD'", "clearance"),
    ("copper to edge", "copper_to_edge", None, "edge_clearance"),
    ("zone to edge", "zone_to_edge", "A.Type == 'zone'", "edge_clearance"),
    ("via hole", "via_hole", "A.Type == 'via'", "hole_size"),
    ("via diameter", "via_diameter", "A.Type == 'via'", "via_diameter"),
    ("pth annular", "pth_annular", "A.Type == 'pad'", "annular_width"),
    ("via annular", "via_annular", "A.Type == 'via'", "annular_width"),
    ("hole to hole", "via_hole_to_hole", None, "hole_to_hole"),
    ("pad hole to hole", "pad_hole_to_hole", "A.Type == 'pad' && B.Type == 'pad'", "hole_to_hole"),
    ("hole to track", "via_hole_to_track", None, "hole_clearance"),
    ("pth hole to track", "pth_hole_to_track", "A.Type == 'pad' && A.Pad_Type == 'Through-hole'", "hole_clearance"),
    ("silk to pad", "silk_to_pad", "A.Layer == '?.Silkscreen' && !A.memberOfFootprint('*') && B.Type == 'pad'", "silk_clearance"),
    ("silk text height", "silk_height", "A.Layer == '?.Silkscreen' && !A.memberOfFootprint('*')", "text_height"),
    ("silk text thickness", "silk_line", "A.Layer == '?.Silkscreen' && !A.memberOfFootprint('*')", "text_thickness"),
]


# 제작 불량으로 이어지지 않는 종류: 실크·글자(L2), 라이브러리 비교(정보). 그 밖의 위반·미연결·회로 불일치는 L1
L2_TYPES = {"silk_overlap", "silk_over_copper", "silk_edge_clearance", "text_height", "text_thickness"}
INFO_TYPES = {"lib_footprint_issues", "lib_footprint_mismatch", "footprint_filters_mismatch"}
level = lambda t: "L2" if t in L2_TYPES else "info" if t in INFO_TYPES else "L1"


def limits(fab=None, capability=CAPABILITY):
    """제작 사양에 맞는 기준값 한 벌과 고른 프로필 이름"""
    cap = yaml.safe_load(Path(capability).read_text(encoding="utf-8"))
    f = {**cap["defaults"], **(yaml.safe_load(Path(fab).read_text(encoding="utf-8")) if fab else {})}
    key = f"{'2layer' if f['layers'] <= 2 else 'multilayer'}_{f['outer_copper_oz']:g}oz"
    if key not in cap["profiles"]:
        raise SystemExit(f"공정 능력 파일에 {key} 없음")
    return {**cap["common"], **cap["profiles"][key], **cap["user_hard"]}, key, cap["source"]


def rules_text(fab=None, capability=CAPABILITY):
    lim, key, src = limits(fab, capability)
    out = ["(version 1)", f"# pcb_verify.py rules가 만듦. 고치지 말 것. 기준: {Path(capability).name} {key} ({src['url']}, 조회 {src['checked']})"]
    for name, k, cond, cons in RULES:
        if lim.get(k) is None:
            continue
        c = f'\n  (condition "{cond}")' if cond else ""
        out.append(f'(rule "JLC {name} {lim[k]:g}"{c}\n  (constraint {cons} (min {lim[k]:g}mm)))')
    return "\n".join(out) + "\n", key


def cmd_rules(fab, out, capability):
    text, key = rules_text(fab, capability)
    Path(out).write_text(text, encoding="utf-8")
    print(json.dumps({"out": str(out), "profile": key, "rules": text.count("(rule ")}, ensure_ascii=False))


def cmd_drc(pcb, work, fab, out, reasons=None):
    pcb = Path(pcb)
    dst = Path(work) / "drc"
    shutil.copytree(pcb.parent, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*-backups", "~*", "*.lck", "_*"))
    text, key = rules_text(fab)
    (dst / pcb.with_suffix(".kicad_dru").name).write_text(text, encoding="utf-8")   # 복사본의 규칙만 바꾼다
    raw = dst / "drc_raw.json"
    r = subprocess.run([str(KICAD_CLI), "pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity",
                        "--refill-zones", "-o", str(raw), str(dst / pcb.name)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not raw.exists():
        raise SystemExit("kicad-cli DRC 실패: " + (r.stdout + r.stderr)[-800:])
    d = json.loads(raw.read_text(encoding="utf-8"))
    dev = (yaml.safe_load(Path(reasons).read_text(encoding="utf-8")) or {}).get("deviations") or [] if reasons else []
    count, l1 = {}, []
    for sec in ("violations", "unconnected_items", "schematic_parity"):
        for v in d.get(sec) or []:
            t = v.get("type", "")
            text = v.get("description", "") + " " + " ".join(i.get("description", "") for i in v.get("items") or [])
            lv = level(t)
            if (sec == "schematic_parity" or lv == "L2") and any(x.get("id") == t and str(x.get("target")) in text and x.get("reason") for x in dev):
                lv = "waived"   # 공정 한계(L1 위반)는 사유로 통과시키지 않는다
            if lv == "L1":
                l1.append({"section": sec, "type": t, "text": text[:240]})
            k = (sec, t, v.get("severity", ""), lv)
            count[k] = count.get(k, 0) + 1
    res = {"board": pcb.name, "profile": key, "raw": str(raw), "kicad": d.get("kicad_version"),
           "total": {sec: len(d.get(sec) or []) for sec in ("violations", "unconnected_items", "schematic_parity")},
           "by_type": [{"section": s, "type": t, "severity": sv, "level": lv, "count": n}
                       for (s, t, sv, lv), n in sorted(count.items(), key=lambda x: -x[1])],
           "l1": l1[:200],
           "log": (r.stdout + r.stderr).strip()[-600:]}
    res["levels"] = {lv: sum(b["count"] for b in res["by_type"] if b["level"] == lv) for lv in ("L1", "L2", "waived", "info")}
    if out:
        Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if res["levels"]["L1"] else 0


# ---------- footprint ----------

def cmd_fpreq(pcb, ref, base, datasheet, pages, out):
    fps, _ = board_footprints(pcb)
    f = next((f for f in fps if f["ref"] == ref and f["pads"]), None)
    if not f:
        sys.exit(f"패드 있는 풋프린트 없음: {ref}")
    if not (Path(base) / datasheet).is_file():
        sys.exit(f"데이터시트 없음(프로젝트 기준 경로로 준다): {datasheet}")
    pg = [int(n) for n in pages.split(",")]
    # codex_agent는 패드의 p를 모아 그 쪽 그림을 Codex에 붙인다 — 쪽이 여럿이면 패드에 돌아가며 적어 모두 붙게 한다
    pads = [{**{k: v for k, v in p.items() if k != "custom" or v}, "p": pg[i % len(pg)]} for i, p in enumerate(f["pads"])]
    dst = Path(out) / f"{f['value']}.dims.yaml"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(yaml.safe_dump({"mpn": f["value"], "datasheet": Path(datasheet).as_posix(), "pads": pads,
                                   "source": {"kind": "board", "ref": ref, "footprint": f["fpid"]}},
                                  allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps({"dims": str(dst), "mpn": f["value"], "pads": len(pads), "pages": pg}, ensure_ascii=False))
    return 0


def board_footprints(pcb):
    """보드 파일에서 풋프린트별 {ref, value, fpid, pads}. 패드는 풋프린트 좌표(Y 위 +, 풋프린트 회전을 뺀 값)"""
    sys.path.insert(0, str(Path(__file__).parent))
    import footprint as F
    out = []
    for n in F._sexpr(Path(pcb).read_text(encoding="utf-8"))[1:]:
        if not (isinstance(n, list) and n and n[0] == "footprint"):
            continue
        prop = {q[1].strip('"'): q[2].strip('"') for q in n if isinstance(q, list) and q[0] == "property" and len(q) > 2}
        at = F._get(n, "at")
        rot = float(at[3]) if at and len(at) > 3 else 0.0
        pads = []
        for q in F._all(n, "pad"):
            p = F._pad(q)
            p["name"], p["rot"] = str(p["name"]).strip('"'), (p["rot"] - rot) % 360
            p["custom"] = q[3] == "custom"   # 사용자 정의 모양은 size가 기준 도형 크기라 w·h를 비교하지 않는다
            if p["name"]:
                pads.append(p)
        out.append({"ref": prop.get("Reference", ""), "value": prop.get("Value", ""), "fpid": str(n[1]).strip('"'), "pads": pads})
    return out, F


def cmd_footprint(pcb, parts_dir, out):
    fps, F = board_footprints(pcb)
    res = {"board": Path(pcb).name, "items": [], "no_dims": []}
    for f in fps:
        dims = Path(parts_dir) / f"{f['value']}.dims.yaml"
        if not dims.exists() or not f["pads"]:
            res["no_dims"].append({"ref": f["ref"], "value": f["value"], "footprint": f["fpid"]})
            continue
        d = yaml.safe_load(dims.read_text(encoding="utf-8"))
        want = [{**q, "name": str(q["name"])} for q in d.get("pads") or []]
        df = F.diff(f["pads"], want)
        extra = sorted({q["name"] for q in want if q["name"]} - {q["name"] for q in f["pads"]})   # dims에만 있는 패드
        custom = {q["name"] for q in f["pads"] if q["custom"]}
        df["mismatch"] = [m for m in df["mismatch"] if not (m["name"] in custom and m["key"] in ("w", "h"))]
        codex = dims.with_name(f"{f['value']}.fp_diff.json")
        res["items"].append({"ref": f["ref"], "mpn": f["value"], "footprint": f["fpid"], "dims": dims.name,
                             "dims_source": (d.get("source") or {}).get("kind"), "codex_checked": codex.exists(),
                             "same": df["same"], "custom_pads": sorted(custom), "missing_in_dims": df["missing"], "missing_on_board": extra,
                             "mismatch": [{"pad": m["name"], "key": m["key"], "board": m["ours"], "dims": m["codex"]} for m in df["mismatch"]],
                             "pass": not (df["mismatch"] or df["missing"] or extra)})
    res["summary"] = {"checked": len(res["items"]), "fail": sum(not i["pass"] for i in res["items"]), "no_dims": len(res["no_dims"])}
    if out:
        Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if res["summary"]["fail"] else 0


# ---------- measure ----------

def ipc2221_width(amps, oz=1.0, temp_rise=10.0, inner=False):
    """IPC-2221: I = k · ΔT^0.44 · A^0.725 (A mil², k 외층 0.048 / 내층 0.024) → 필요한 선폭 mm"""
    area = (amps / ((0.024 if inner else 0.048) * temp_rise ** 0.44)) ** (1 / 0.725)
    return area / (1.378 * oz) * 0.0254


def cmd_measure(pcb, nets, currents, fab, out):
    try:
        import pcbnew
    except ImportError:   # 일반 파이썬이면 KiCad에 딸린 파이썬으로 다시 실행
        kp = KICAD_CLI.with_name("python.exe")
        return subprocess.run([str(kp), __file__, *sys.argv[1:]]).returncode
    cap = yaml.safe_load(CAPABILITY.read_text(encoding="utf-8"))
    f = {**cap["defaults"], **(yaml.safe_load(Path(fab).read_text(encoding="utf-8")) if fab else {})}
    board = pcbnew.LoadBoard(str(pcb))
    rows = {}
    for t in board.GetTracks():
        r = rows.setdefault(t.GetNetname(), {"min_width": None, "length": 0.0, "vias": 0, "layers": set(), "inner": False})
        if t.Type() == pcbnew.PCB_VIA_T:
            r["vias"] += 1
            continue
        w = pcbnew.ToMM(t.GetWidth())
        r["min_width"] = w if r["min_width"] is None else min(r["min_width"], w)
        r["length"] += pcbnew.ToMM(t.GetLength())
        r["layers"].add(board.GetLayerName(t.GetLayer()))
        r["inner"] |= t.GetLayer() not in (pcbnew.F_Cu, pcbnew.B_Cu)
    items = []
    for net, r in sorted(rows.items()):
        if nets and net not in nets and net not in currents:
            continue
        it = {"net": net, "min_width": r["min_width"], "length": round(r["length"], 2), "vias": r["vias"], "layers": sorted(r["layers"])}
        if net in currents:
            oz = f["inner_copper_oz"] if r["inner"] else f["outer_copper_oz"]
            need = ipc2221_width(currents[net], oz, cap["power"]["temp_rise_c"], r["inner"])
            it.update(current_a=currents[net], need_width=round(need, 3), copper_oz=oz, inner=r["inner"],
                      **{"pass": r["min_width"] is not None and r["min_width"] >= need})
        items.append(it)
    for net in currents:
        if net not in rows:   # 배선이 없는 전원 넷(Pour로만 이었거나 미배선)은 폭을 잴 수 없다
            items.append({"net": net, "current_a": currents[net], "min_width": None, "pass": None, "note": "선(track) 없음"})
    pairs = []
    for net in rows:
        m = re.match(r"(.*?)(_P|\+|DP)$", net)
        other = m and next((m.group(1) + s for s in ("_N", "-", "DM") if m.group(1) + s in rows), None)
        if other:
            pairs.append({"p": net, "n": other, "length_p": round(rows[net]["length"], 2), "length_n": round(rows[other]["length"], 2),
                          "skew": round(abs(rows[net]["length"] - rows[other]["length"]), 2)})
    res = {"board": Path(pcb).name, "temp_rise_c": cap["power"]["temp_rise_c"], "nets": items, "pairs": pairs}
    if out:
        Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if any(i.get("pass") is False for i in items) else 0


# ---------- emc ----------

CRIT, POWER = ("USB", "Clock", "Analog"), ("PowerHi", "PowerLo")


def seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L = dx * dx + dy * dy
    u = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
    return math.hypot(px - x0 - u * dx, py - y0 - u * dy)


def emc_rows(segs, vias, routing, step=0.25, near=2.1, pour_gap=0.85):
    """segs {층: [(넷, x0, y0, x1, y1, 폭)]}, vias [(넷, x, y)] → E13·E11·E24·E07 측정값. 표본을 step마다 찍어 가장자리 간격을 잰다"""
    cls = {n: c for c in routing.get("classes") or [] for n in c["nets"]}
    kind = lambda n: cls[n]["name"] if n in cls else ""
    stem = lambda n: n.rstrip(")").rstrip("PN+-")
    mate = {n: next((m for m in c["nets"] if m != n and stem(m) == stem(n)), None) for n, c in cls.items() if "dp_width" in c}
    neck, rows = {}, {}
    for layer, ss in segs.items():
        for n, x0, y0, x1, y1, w in ss:
            L = math.hypot(x1 - x0, y1 - y0)
            if kind(n) in POWER and w < cls[n]["width"] - 1e-6:
                neck[n] = neck.get(n, 0) + L
            if kind(n) not in CRIT:
                continue
            k = max(1, round(L / step))
            for i in range(k):
                px, py = x0 + (i + 0.5) / k * (x1 - x0), y0 + (i + 0.5) / k * (y1 - y0)
                g = {}
                near_pt = {}
                for o, a0, b0, a1, b1, ow in ss:
                    if o not in (n, mate.get(n)):
                        d = seg_dist(px, py, a0, b0, a1, b1) - w / 2 - ow / 2
                        if d < g.get(o, 99):
                            t = max(0, min(1, ((px - a0) * (a1 - a0) + (py - b0) * (b1 - b0)) / ((a1 - a0) ** 2 + (b1 - b0) ** 2 or 1)))
                            g[o], near_pt[o] = d, (a0 + t * (a1 - a0), b0 + t * (b1 - b0))
                for o, d in g.items():
                    rule = ("E11" if kind(o) in POWER and o != "GND" and d < near and g.get("GND", 99) >= d
                            else "E24" if kind(n) == "USB" and o != "GND" and d < 3 * w else None)
                    if rule:
                        r = rows.setdefault((rule, n, o, layer), [0.0, 99.0, []])
                        r[0] += L / k
                        r[1] = min(r[1], d)
                        r[2].append(((px + near_pt[o][0]) / 2, (py + near_pt[o][1]) / 2))   # 두 배선 사이 가운데 점
    out = {"E13": [{"net": n, "narrow_mm": round(v, 2), "class_width": cls[n]["width"]} for n, v in sorted(neck.items())], "E11": [], "E24": []}
    for (rule, n, o, layer), (L, d, mid) in sorted(rows.items(), key=lambda kv: -kv[1][0]):
        m = rows.get((rule, mate.get(n), o, layer))
        if rule == "E11" and m and m[1] < d:   # 쌍의 짝이 그 전원 넷에 더 가까우면 짝이 사이에 있는 것 — 짝의 줄만 남긴다
            continue
        if L >= 1:   # 1 mm 미만의 스침은 뺀다
            # between: 두 배선 사이 띠 안을 지나는 같은 층의 다른 넷 — GND가 안 채워진 까닭을 설명하는 참고값(판정은 gnd_between)
            btw = sorted({q for mx, my in mid for q, a0, b0, a1, b1, qw in segs[layer] if q not in (n, o, "GND")
                          and seg_dist(mx, my, a0, b0, a1, b1) - qw / 2 < d / 2}) if rule == "E11" else []
            out[rule].append({"net": n, "other": o, "layer": layer, "parallel_mm": round(L, 1), "min_gap": round(d, 2),
                              **({"pour_fits": d >= pour_gap, "between": btw, "_mid": mid} if rule == "E11" else {})})
    gv = [(x, y) for n, x, y in vias if n == "GND"]
    out["E07"] = [{"net": n, "at": [round(x, 2), round(y, 2)], "gnd_via": round(min((math.hypot(x - a, y - b) for a, b in gv), default=99), 2)}
                  for n, x, y in sorted(vias) if kind(n) in CRIT]
    return out


def path_len(segs, pads, a, c):
    """한 넷의 배선 [(x0, y0, x1, y1)]과 패드 {이름: (cx, cy, 안에 있나(x, y))}에서 패드 a→c 최단 경로 길이. 길이 없으면 None.
    shortcut: 층을 안 본다(비아 길이 0, 사용자 결정 2026-12-22) — 다른 층 배선이 비아 없이 같은 점에서 만나도 이어진 것으로 본다, DRC 미연결 0인 보드에만 쓴다"""
    import heapq
    g, key = {}, lambda x, y: (round(x, 3), round(y, 3))
    def link(u, v, w):
        g.setdefault(u, []).append((v, w)); g.setdefault(v, []).append((u, w))
    for x0, y0, x1, y1 in segs:
        s, e = key(x0, y0), key(x1, y1)
        link(s, e, math.dist(s, e))
    ends = [(u, v) for u in list(g) for v, _ in g[u] if u < v]
    for q in list(g):                       # 배선 중간에 붙은 가지(T 접합)
        for u, v in ends:
            if q not in (u, v) and 0 < math.dist(q, u) and 0 < math.dist(q, v) and seg_dist(*q, *u, *v) < 0.02:
                link(q, u, math.dist(q, u)); link(q, v, math.dist(q, v))
    for n, (cx, cy, inside) in pads.items():   # 패드 안에서 끝난 배선은 패드 중심까지 이은 것으로 본다
        for q in [q for q in g if isinstance(q, tuple)]:
            if inside(*q):
                link(n, q, math.dist((cx, cy), q))
    d, h = {a: 0}, [(0, a, a)]
    while h:
        w, _, u = heapq.heappop(h)
        if u == c:
            return w
        for v, x in g.get(u, []):
            if w + x < d.get(v, 1e9):
                d[v] = w + x
                heapq.heappush(h, (w + x, str(v), v))
    return None


def pair_rows(pairs, net_segs, net_pads):
    """routing.yaml의 pair_paths → 방향별 경로 길이와 차. 경로가 끊겨 있으면 길이·pass가 None"""
    def total(legs):
        ls = [path_len(net_segs.get(n, []), net_pads.get(n, {}), a, c) for n, a, c in legs]
        return None if None in ls else round(sum(ls), 2)
    rows = []
    for pr in pairs or []:
        P, N = total(pr["p"]), total(pr["n"])
        skew = None if None in (P, N) else round(abs(P - N), 2)
        rows.append({"name": pr["name"], "p_mm": P, "n_mm": N, "skew_mm": skew, "max_skew": pr.get("max_skew"),
                     "pass": None if skew is None or pr.get("max_skew") is None else skew <= pr["max_skew"], "legs": {"p": pr["p"], "n": pr["n"]}})
    return rows


def cmd_emc(pcb, routing, out):
    try:
        import pcbnew
    except ImportError:
        return subprocess.run([str(KICAD_CLI.with_name("python.exe")), __file__, *sys.argv[1:]]).returncode
    b = pcbnew.LoadBoard(str(pcb))
    mm, segs, vias = pcbnew.ToMM, {}, []
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            vias.append((t.GetNetname(), mm(t.GetPosition().x), mm(t.GetPosition().y)))
        else:
            segs.setdefault(b.GetLayerName(t.GetLayer()), []).append(
                (t.GetNetname(), mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth())))
    rt = yaml.safe_load(Path(routing).read_text(encoding="utf-8"))
    res = {"board": Path(pcb).name, "inner_tracks": sum(len(v) for k, v in segs.items() if k not in ("F.Cu", "B.Cu")),
           **emc_rows(segs, vias, rt)}
    if rt.get("pair_paths"):
        V, net_segs, net_pads = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), {}, {}
        for ss in segs.values():
            for n, *xy, _ in ss:
                net_segs.setdefault(n, []).append(xy)
        for f in b.GetFootprints():
            for p in f.Pads():
                net_pads.setdefault(p.GetNetname(), {})[f"{f.GetReference()}.{p.GetNumber()}"] = (
                    mm(p.GetPosition().x), mm(p.GetPosition().y), lambda x, y, p=p: p.HitTest(V(x, y)))
        res["pair_paths"] = pair_rows(rt["pair_paths"], net_segs, net_pads)
    V2 = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
    gz, gvia = [z for z in b.Zones() if z.GetNetname() == "GND"], [(x, y) for n, x, y in vias if n == "GND"]
    for r in res["E11"]:   # 사이 가운데 점마다: 그 층의 채워진 GND Zone 안인가, 가장 가까운 GND 비아까지 거리
        mid, lid = r.pop("_mid"), b.GetLayerID(r["layer"])
        if r["pour_fits"]:
            r["gnd_between"] = round(sum(any(z.IsOnLayer(lid) and z.HitTestFilledArea(lid, V2(x, y)) for z in gz) for x, y in mid) / len(mid), 2)
            r["gnd_via_max"] = round(max(min((math.hypot(x - a, y - c) for a, c in gvia), default=99) for x, y in mid), 2)
            r["at"] = [round(v, 2) for v in mid[len(mid) // 2]]
    ps = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(ps, False)
    bb, gv, void = ps.BBox(), [(x, y) for n, x, y in vias if n == "GND"], (0.0, None)
    for ix in range(int(mm(bb.GetWidth())) + 1):          # 1 mm 격자로 GND 비아에서 가장 먼 보드 안의 점을 찾는다 (E08)
        for iy in range(int(mm(bb.GetHeight())) + 1):
            x, y = mm(bb.GetX()) + ix, mm(bb.GetY()) + iy
            if ps.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))):
                d = min((math.hypot(x - a, y - c) for a, c in gv), default=99)
                void = max(void, (d, [round(x, 1), round(y, 1)]))
    res["E08"] = {"gnd_vias": len(gv), "largest_void_radius": round(void[0], 2), "at": void[1]}
    res["summary"] = {"inner_tracks": res["inner_tracks"], "E13_nets": len(res["E13"]), "E11": len(res["E11"]),
                      "E11_no_room_for_pour": sum(not r["pour_fits"] for r in res["E11"]), "E24": len(res["E24"]),
                      "E07_over_1.0": sum(v["gnd_via"] > 1.0 for v in res["E07"]), "E07_over_5.08": sum(v["gnd_via"] > 5.08 for v in res["E07"])}
    if out:
        Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


PKG_KINDS = (("BGA", r"BGA|WLCSP|WLP"), ("QFP", r"QFP"), ("QFN", r"QFN|DFN|SON|LGA"), ("SOP", r"SOIC|SOP"), ("SOT", r"SOT|SC-70"))


def pkg_kind(fp):
    """풋프린트 이름 → JLCPCB 간격 표의 종류. 표에 없으면 None. 리드 없는 패키지(DFN·SON·LGA)는 QFN 줄로 본다"""
    m = re.match(r"[RCLD]_(0201|0402|0603|0805|1206)_|LED_(0201|0402|0603|0805|1206)_", fp)
    if m:
        return "chip_" + (m.group(1) or m.group(2))
    return next((k for k, pat in PKG_KINDS if re.search(pat, fp.upper())), None)


def spacing_rows(parts, table, reach=2.5):
    """parts [{ref, fp, side, rects [(x0, y0, x1, y1)]}] → 같은 면 종류 쌍의 간격과 표 미달. reach 밖의 쌍은 보지 않는다"""
    need = lambda a, b: (table.get(a) or {}).get(b, (table.get(b) or {}).get(a))
    gap = lambda p, q: min(math.hypot(max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0)) for a in p["rects"] for b in q["rects"])
    kinds = {p["ref"]: pkg_kind(p["fp"]) for p in parts}
    fail, closest, checked = [], {}, 0
    for i, p in enumerate(parts):
        for q in parts[i + 1:]:
            ka, kb = kinds[p["ref"]], kinds[q["ref"]]
            if p["side"] != q["side"] or not ka or not kb or need(ka, kb) is None:
                continue
            g = round(gap(p, q), 3)
            if g > reach:
                continue
            checked += 1
            key = "–".join(sorted((ka, kb)))
            if key not in closest or g < closest[key]["gap"]:
                closest[key] = {"a": p["ref"], "b": q["ref"], "gap": g, "need": need(ka, kb)}
            if g < need(ka, kb) - 1e-6:
                fail.append({"a": p["ref"], "b": q["ref"], "kinds": [ka, kb], "gap": g, "need": need(ka, kb)})
    return {"pairs_checked": checked, "fail": sorted(fail, key=lambda r: r["gap"] - r["need"]), "closest": closest,
            "unclassified": sorted(f"{p['ref']} ({p['fp']})" for p in parts if not kinds[p["ref"]])}


def cmd_spacing(pcb, capability, out):
    try:
        import pcbnew
    except ImportError:
        return subprocess.run([str(KICAD_CLI.with_name("python.exe")), __file__, *sys.argv[1:]]).returncode
    b, mm, parts = pcbnew.LoadBoard(str(pcb)), pcbnew.ToMM, []
    # Fab 도형은 선 가운데가 몸체 외곽이라 선 굵기 절반을 뺀다 (바깥 사각형에는 굵기가 들어 있다)
    box = lambda o, s=0: (lambda r: (mm(r.GetLeft()) + s, mm(r.GetTop()) + s, mm(r.GetRight()) - s, mm(r.GetBottom()) - s))(o.GetBoundingBox())
    outline, edge = pcbnew.SHAPE_POLY_SET(), []
    b.GetBoardPolygonOutlines(outline, False)
    for f in b.GetFootprints():
        fab = pcbnew.F_Fab if f.GetLayer() == pcbnew.F_Cu else pcbnew.B_Fab
        rects = [box(p) for p in f.Pads()] + [box(g, mm(g.GetWidth()) / 2) for g in f.GraphicalItems() if g.GetLayer() == fab and g.GetClass() == "PCB_SHAPE"]
        if rects:
            parts.append({"ref": f.GetReference(), "fp": str(f.GetFPID().GetLibItemName()), "side": b.GetLayerName(f.GetLayer()), "rects": rects})
            # 부품–외곽: 사각형 꼭짓점에서 보드 외곽선까지 가장 짧은 거리, 꼭짓점이 보드 밖이면 음수
            pts = [pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)) for x0, y0, x1, y1 in rects for x in (x0, x1) for y in (y0, y1)]
            d = min((1 if outline.Contains(q) else -1) * mm(outline.Outline(0).Distance(q, True)) for q in pts)
            if d < 1.5:
                edge.append({"ref": f.GetReference(), "d": round(d, 2), "locked": f.IsLocked()})
    table = (yaml.safe_load(Path(capability).read_text(encoding="utf-8")).get("assembly") or {}).get("part_to_part") or {}
    res = {"board": Path(pcb).name, "method": "패드·Fab 몸체 외접 사각형 사이 거리 (JLCPCB smd-component-spacing-measurement-method)", **spacing_rows(parts, table),
           "edge": sorted(edge, key=lambda e: e["d"])}
    if out:
        Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if res["fail"] else 0


# ---------- 판정 파일 ----------

KINDS = ("drc", "parity", "place", "footprint", "power", "critical", "assembly", "silk")
NEED_FILES = ("drc", "parity", "place", "power", "assembly", "silk")   # 도구 출력으로 판정하는 항목
NEED_BASIS = ("critical",)                                             # 데이터시트 쪽으로 판정하는 항목


def verdict_problems(v, base, project_dir):
    """판정 파일의 문제 문장 목록 (없으면 통과)"""
    sys.path.insert(0, str(Path(__file__).parent))
    import sch_verdict as SV
    base, out = Path(base), []
    for k in ("req_id", "board", "fab", "hashes", "items", "summary", "verdict"):
        if k not in v:
            out.append(f"{k} 없음")
    items = v.get("items") if isinstance(v.get("items"), list) else []
    for i, it in enumerate(items):
        tag = f"items[{i}] {it.get('id', '')}"
        kind, res = it.get("kind"), it.get("result")
        if kind not in KINDS:
            out.append(f"{tag}: kind가 {'|'.join(KINDS)}이 아님: {kind!r}")
        if res not in ("pass", "fail", "unknown"):
            out.append(f"{tag}: result가 pass|fail|unknown이 아님: {res!r}")
        if it.get("level") not in ("L1", "L2"):
            out.append(f"{tag}: level이 L1|L2가 아님")
        for k in ("target", "expected", "actual"):
            if res in ("pass", "fail") and not str(it.get(k) or "").strip():
                out.append(f"{tag}: {k} 비었음")
        if res == "unknown" and not str(it.get("need") or "").strip():
            out.append(f"{tag}: unknown인데 need가 비었음")
        files = it.get("files") or []
        for f in files:
            if not (base / f).is_file():
                out.append(f"{tag}: files의 파일이 없음: {f}")
        if res in ("pass", "fail"):
            if kind in NEED_FILES and not files:
                out.append(f"{tag}: {kind}인데 files가 비었음")
            basis = it.get("basis") or []
            if (kind in NEED_BASIS or (kind == "footprint" and not files)) and not basis:
                out.append(f"{tag}: {kind}인데 basis(데이터시트 쪽)가 비었음")
            for b in basis:
                if not (b.get("doc") and SV._page_ok(b.get("page")) and b.get("file") and (base / b["file"]).is_file()):
                    out.append(f"{tag}: basis가 온전하지 않음(doc·page·실제 file): {b}")
        if it.get("level") == "L1" and res == "pass" and it.get("waived"):
            out.append(f"{tag}: L1은 사유로 통과시킬 수 없음")
    n = {r: sum(1 for it in items if it.get("result") == r) for r in ("pass", "fail", "unknown")}
    if v.get("summary") != n:
        out.append(f"summary가 항목 수와 다름: {v.get('summary')} ≠ {n}")
    want = "fail" if n["fail"] or n["unknown"] or not items else "pass"
    if v.get("verdict") != want:
        out.append(f"verdict가 {want}여야 함")
    missing = [k for k in KINDS if not any(it.get("kind") == k for it in items)]
    if missing:
        out.append("항목이 없는 kind: " + ", ".join(missing) + " (볼 것이 없으면 unknown + need로 적는다)")
    h = v.get("hashes") or {}
    if not h.get("before") or h.get("before") != h.get("after"):
        out.append("검증 중 파일이 바뀜: hashes.before ≠ after (또는 비었음)")
    elif project_dir and SV.hashes(project_dir) != h["after"]:
        out.append("검증 뒤 디스크의 파일이 after와 다름")
    return out


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")   # Windows 기본(cp949)으로 내면 받는 쪽이 못 읽는다
    sys.stderr.reconfigure(encoding="utf-8")   # sys.exit("…") 오류 문구도 같은 이유
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    if argv[:1] == ["rules"] and "-o" in argv:
        fab = argv[1] if len(argv) > 1 and not argv[1].startswith("-") else None
        cmd_rules(fab, opt("-o"), opt("--capability", CAPABILITY))
    elif argv[:1] == ["drc"] and len(argv) >= 4 and "--work" in argv:
        sys.exit(cmd_drc(argv[1], opt("--work"), opt("--fab"), opt("-o"), opt("--reasons")))
    elif argv[:1] == ["footprint"] and len(argv) >= 4 and "--parts" in argv:
        sys.exit(cmd_footprint(argv[1], opt("--parts"), opt("-o")))
    elif argv[:1] == ["fpreq"] and len(argv) >= 3 and all(k in argv for k in ("--base", "--datasheet", "--pages", "-o")):
        sys.exit(cmd_fpreq(argv[1], argv[2], opt("--base"), opt("--datasheet"), opt("--pages"), opt("-o")))
    elif argv[:1] == ["measure"] and len(argv) >= 2:
        cur = {k: float(v) for k, v in (kv.rsplit("=", 1) for kv in (opt("--current") or "").split(",") if kv)}
        sys.exit(cmd_measure(argv[1], set(filter(None, (opt("--nets") or "").split(","))), cur, opt("--fab"), opt("-o")))
    elif argv[:1] == ["emc"] and len(argv) >= 4 and "--routing" in argv:
        sys.exit(cmd_emc(argv[1], opt("--routing"), opt("-o")))
    elif argv[:1] == ["spacing"] and len(argv) >= 2:
        sys.exit(cmd_spacing(argv[1], opt("--capability", CAPABILITY), opt("-o")))
    elif argv[:1] == ["hash"] and len(argv) == 2:
        sys.path.insert(0, str(Path(__file__).parent))
        import sch_verdict
        print(json.dumps(sch_verdict.hashes(argv[1]), ensure_ascii=False, indent=1))
    elif argv[:1] == ["check"] and len(argv) >= 4 and "--base" in argv:
        probs = verdict_problems(yaml.safe_load(Path(argv[1]).read_text(encoding="utf-8")) or {}, opt("--base"), opt("--project-dir"))
        print(json.dumps({"ok": not probs, "problems": probs}, ensure_ascii=False, indent=1))
        sys.exit(1 if probs else 0)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
