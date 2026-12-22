"""PCB 배치 도구 (pcb 에이전트). 설계: docs/superpowers/specs/2026-12-17-pcb-agent-design.md

  python scripts/pcb_place.py load  <netlist.xml> <board.kicad_pcb>
  python scripts/pcb_place.py fixed <interface.yaml> <board.kicad_pcb> [--board main] [--map LED1=D501,LED2=D502]

  python scripts/pcb_place.py apply <placement.yaml> <board.kicad_pcb>
  python scripts/pcb_place.py check <board.kicad_pcb> [--blocks blocks.yaml] [--interface interface.yaml]
                                    [--placement placement.yaml] [--board main] [--limits <yaml>]
                                    [-o place_check.json] [--svg 배치.svg]
  python scripts/pcb_place.py pinmap <netlist.xml> <MCU 부품 번호> -o <pinmap.yaml>
  python scripts/pcb_place.py pins <board.kicad_pcb> --candidates <pin_candidates.yaml> [-o pin_proposal.yaml] [--min-gain 1.0]

load  : 넷리스트(kicad-cli sch export netlist --format kicadxml)의 풋프린트·넷을 PCB에 올린다.
        이미 있는 부품은 자리를 지키고 넷만 갱신한다. 새 부품은 보드 오른쪽에 줄지어 놓는다.
fixed : interface.yaml의 외곽·조립 홀·고정 부품을 놓고 잠근다. 풋프린트에 3D 모델 파일이 없으면 기구의 부품 STEP을 단다. 부품 번호가 회로도와 다르면 품번으로 잇고,
        같은 품번이 여럿이면 ambiguous로 알린다(--map <interface 번호>=<회로도 번호>로 정한다).
좌표  : interface(Y 위 +, 원점 = PCB 좌하단) → KiCad (ORIGIN.x + x, ORIGIN.y − y). 회전은 둘 다 반시계.
        고정 부품의 위치 = 랜드 패턴(패드) 바깥 사각형 중심 (shared/contracts/interface.md).
apply : placement.yaml(덩어리 = 기준 부품 + 상대 좌표, 낱개)의 좌표를 적용한다. 잠긴 부품은 옮기지 않는다.
check : 배치 검사(겹침·외곽·고정 부품 대조·금지 영역 L1, 간격·place_near·블록 뭉침·회전·면 L2)와 연결선 지표.
        부품 간 0.5mm는 둘 다 큰 부품(패드 3개 이상·홀)이고 다른 블록일 때만, 나머지는 겹치지만 않으면 통과.
        --placement의 deviations에 사유가 적힌 L2 위반은 통과로 친다. 기준값은
        shared/pcb/place_limits.yaml. 통과하면 종료 코드 0, 아니면 1. --svg로 배치 그림(위반은 빨강).
pins  : 핀 재배정 제안. pin_candidates.yaml({ref, nets: [{net, candidates: [핀 번호…]}]})의 후보 안에서
        핀 → 상대 부품 거리 합이 줄어드는 자리 바꿈만 낸다. 보드도 회로도도 고치지 않는다(반영은 sch.revise 요청).
결과는 JSON으로 출력한다. 잠금 파일(~*.lck)이 있으면 쓰지 않고 종료 코드 2.
"""
import json
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

KICAD_PY = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")
try:
    import pcbnew
except ImportError:  # 일반 파이썬으로 불렸으면 KiCad에 딸린 파이썬으로 다시 실행
    if Path(sys.executable).resolve() == KICAD_PY.resolve() or not KICAD_PY.exists():
        sys.exit("pcbnew를 불러올 수 없음: KiCad 10 파이썬이 필요하다 (" + str(KICAD_PY) + ")")
    sys.exit(subprocess.run([str(KICAD_PY), __file__, *sys.argv[1:]]).returncode)
import yaml

ORIGIN = (100.0, 100.0)   # interface (0,0)이 놓이는 KiCad 좌표 mm. 보드의 드릴/배치 원점도 여기
PARK_DX, PARK_PITCH, PARK_COLS = 80.0, 6.0, 12   # 새 부품을 줄 세우는 자리 (보드 오른쪽)
STOCK_FP = KICAD_PY.parent.parent / "share" / "kicad" / "footprints"

mm = pcbnew.FromMM


def pt(x, y):
    """interface 좌표 → KiCad 좌표"""
    return pcbnew.VECTOR2I(mm(ORIGIN[0] + x), mm(ORIGIN[1] - y))


def check_lock(pcb):
    locks = [p.name for p in Path(pcb).parent.glob("~*.lck")]
    if locks:
        print(json.dumps({"blocked": "KiCad에서 열려 있음", "locks": locks}, ensure_ascii=False))
        sys.exit(2)


def fp_libs(pcb):
    """프로젝트 fp-lib-table의 이름 → 폴더"""
    table = Path(pcb).parent / "fp-lib-table"
    libs = {}
    if table.exists():
        import re
        for name, uri in re.findall(r'\(name "([^"]+)"\).*?\(uri "([^"]+)"\)', table.read_text(encoding="utf-8")):
            libs[name] = uri.replace("${KIPRJMOD}", str(Path(pcb).parent))
    return libs


def load_fp(libs, fpid):
    lib, name = fpid.split(":", 1)
    folder = libs.get(lib) or str(STOCK_FP / f"{lib}.pretty")
    fp = pcbnew.FootprintLoad(folder, name) if Path(folder).is_dir() else None
    if fp is None:
        raise SystemExit(f"풋프린트 없음: {fpid} ({folder})")
    fp.SetFPIDAsString(fpid)
    return fp


def read_netlist(path):
    root = ET.parse(path).getroot()
    comps = {}
    for c in root.iter("comp"):
        sheet = c.find("sheetpath")
        comps[c.get("ref")] = {
            "value": c.findtext("value") or "", "footprint": c.findtext("footprint") or "",
            "path": (sheet.get("tstamps") if sheet is not None else "/") + (c.findtext("tstamps") or ""),
            "fields": {f.get("name"): f.text or "" for f in c.iter("field") if f.get("name") != "Footprint"},
            "props": {q.get("name") for q in c.findall("property")},
        }
    pins = {}   # (ref, pin) → net
    for n in root.iter("net"):
        for node in n.iter("node"):
            pins[(node.get("ref"), node.get("pin"))] = esc_net(n.get("name"))
    return comps, pins


def esc_net(name):
    """핀 이름에서 온 자동 넷 이름(Net-(U4-TS/MR))의 '/'는 KiCad 안에서 {slash}다. XML 넷리스트는 풀어서 적으므로 되돌린다"""
    return name.replace("/", "{slash}") if name.startswith("Net-(") else name


def cmd_load(netlist, pcb, refresh=()):   # refresh: 이름은 같지만 라이브러리에서 고쳐진 풋프린트를 다시 읽을 부품 번호
    check_lock(pcb)
    comps, pins = read_netlist(netlist)
    board = pcbnew.LoadBoard(pcb)
    libs = fp_libs(pcb)
    on_board = {f.GetReference(): f for f in board.GetFootprints()}
    by_path = {f.GetPath().AsString(): f for f in board.GetFootprints() if f.GetPath().AsString()}
    out = {"added": [], "replaced": [], "kept": 0, "no_footprint": [],
           "not_in_netlist": sorted(r for r, f in on_board.items() if r not in comps and not f.IsBoardOnly())}
    nets = {}
    for n in board.GetNetInfo().NetsByName().values():   # 이전에 '/'로 올린 자동 넷 이름을 회로도 표기로(배선은 그 넷에 그대로 붙어 있다)
        if esc_net(str(n.GetNetname())) != str(n.GetNetname()):
            n.SetNetname(esc_net(str(n.GetNetname())))

    def net(name):
        if name not in nets:
            nets[name] = board.FindNet(name)
            if nets[name] is None:
                nets[name] = pcbnew.NETINFO_ITEM(board, name)
                board.Add(nets[name])
        return nets[name]

    for i_new, (ref, c) in enumerate(sorted(comps.items())):
        if not c["footprint"]:
            out["no_footprint"].append(ref)
            continue
        old = by_path.get(c["path"]) or on_board.get(ref)   # 회로도 UUID 먼저, 없으면 부품 번호
        if old is not None and old.GetFPIDAsString() == c["footprint"] and ref not in refresh:
            fp = old
            out["kept"] += 1
        else:
            fp = load_fp(libs, c["footprint"])
            if old is not None:   # 풋프린트가 바뀜: 자리·회전·잠금을 이어받는다
                fp.SetPosition(old.GetPosition())
                fp.SetOrientationDegrees(old.GetOrientationDegrees())
                fp.SetLocked(old.IsLocked())
                board.Delete(old)
                out["replaced"].append(ref)
            else:
                k = len(out["added"])
                fp.SetPosition(pcbnew.VECTOR2I(mm(ORIGIN[0] + PARK_DX + (k % PARK_COLS) * PARK_PITCH),
                                               mm(ORIGIN[1] - 60 + (k // PARK_COLS) * PARK_PITCH)))
                out["added"].append(ref)
            board.Add(fp)
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        for k, v in c["fields"].items():   # 회로도 필드(Description·Datasheet·MPN…)를 풋프린트에 — DRC 회로 대조가 본다
            if fp.HasField(k):
                fp.GetField(k).SetText(v)
            elif v:
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)
        a = fp.GetAttributes() & ~(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_DNP)
        fp.SetAttributes(a | (pcbnew.FP_EXCLUDE_FROM_BOM if "exclude_from_bom" in c["props"] else 0) | (pcbnew.FP_DNP if "dnp" in c["props"] else 0))
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        for pad in fp.Pads():
            name = pins.get((ref, pad.GetNumber()))
            pad.SetNetCode(net(name).GetNetCode() if name else 0)
    board.GetDesignSettings().SetAuxOrigin(pt(0, 0))
    pcbnew.SaveBoard(pcb, board)
    out.update(parts=len(comps), nets=len(nets))
    print(json.dumps(out, ensure_ascii=False, indent=1))


def pad_center(fp):
    """회전 0일 때 패드 바깥 사각형 중심 − 풋프린트 원점 (KiCad 좌표, nm)"""
    rot = fp.GetOrientationDegrees()
    fp.SetOrientationDegrees(0)
    # BOX2I.Merge는 넘침 대화상자를 띄우며 멈춘 적이 있어 숫자로 직접 합친다
    bs = [pad.GetBoundingBox() for pad in fp.Pads()]
    xs = [v for b in bs for v in (b.GetLeft(), b.GetRight())]
    ys = [v for b in bs for v in (b.GetTop(), b.GetBottom())]
    o = fp.GetPosition()
    c = ((min(xs) + max(xs)) / 2 - o.x, (min(ys) + max(ys)) / 2 - o.y)
    fp.SetOrientationDegrees(rot)
    return c


def land_offset(fp, rot):
    """풋프린트 원점 → 패드 바깥 사각형 중심 (Y 위 기준 nm), rot만큼 반시계로 돌린 값"""
    cx, cy = pad_center(fp)
    a = math.radians(rot)
    ux, uy = cx, -cy
    return ux * math.cos(a) - uy * math.sin(a), ux * math.sin(a) + uy * math.cos(a)


def place(fp, x, y, rot):
    """패드 바깥 사각형 중심이 interface (x, y)에 오게 놓는다. rot 반시계(도)"""
    ox, oy = land_offset(fp, rot)
    t = pt(x, y)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(round(t.x - ox)), int(round(t.y + oy))))


def back(x, y):
    """KiCad nm → interface mm"""
    return pcbnew.ToMM(int(x)) - ORIGIN[0], ORIGIN[1] - pcbnew.ToMM(int(y))


def land_xy(fp):
    """지금 놓인 자리의 패드 바깥 사각형 중심 (interface mm)"""
    ox, oy = land_offset(fp, fp.GetOrientationDegrees())
    p = fp.GetPosition()
    return back(p.x + ox, p.y - oy)


MODEL_DIR = KICAD_PY.parent.parent / "share" / "kicad" / "3dmodels"


def link_model(fp, step, root, pcb_dir):
    """풋프린트에 쓸 수 있는 3D 모델이 없으면 기구의 부품 STEP(interface.yaml의 step)을 단다.
    기구 STEP의 원점 = 패드 바깥 사각형 중심(shared/contracts/interface.md)이라 그만큼 옮겨 단다."""
    import os, re
    for m in fp.Models():
        f = re.sub(r"\$\{KICAD\d+_3DMODEL_DIR\}", str(MODEL_DIR).replace("\\", "/"), m.m_Filename).replace("${KIPRJMOD}", str(pcb_dir))
        if any(Path(f).with_suffix(e).exists() for e in (".step", ".stp", ".wrl")):
            return False
    if not step or not (root / step).exists():
        return False
    cx, cy = pad_center(fp)
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = "${KIPRJMOD}/" + os.path.relpath(root / step, pcb_dir).replace("\\", "/")
    m.m_Offset = pcbnew.VECTOR3D(pcbnew.ToMM(int(cx)), -pcbnew.ToMM(int(cy)), 0)   # 모델 오프셋의 y는 위가 +
    fp.Models().clear()
    fp.Add3DModel(m)
    return True


def cmd_fixed(interface, pcb, board_id="main", ref_map=None):
    check_lock(pcb)
    spec = yaml.safe_load(Path(interface).read_text(encoding="utf-8"))
    bd = next((b for b in spec["boards"] if b["id"] == board_id), None)
    if bd is None:
        raise SystemExit(f"interface.yaml에 보드 {board_id} 없음")
    board = pcbnew.LoadBoard(pcb)
    ref_map = dict(ref_map or {})
    out = {"outline": 0, "holes": 0, "placed": [], "missing": [], "unsupported": [], "ambiguous": {}, "mpn_mismatch": {}, "models": []}
    root = Path(interface).resolve().parents[2]   # <P>/01-Case/03-PCB/interface.yaml → <P>

    # shortcut: Edge.Cuts 그림을 전부 지우고 다시 그린다. 사용자가 외곽에 손으로 그린 것이 생기면 우리가 그린 것만 지우게 바꾼다
    for d in list(board.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts:
            board.Delete(d)   # Remove는 뒤이은 GetFootprints를 깨뜨린다 (KiCad 10.0.0에서 확인)
    for seg in bd["outline"]:
        s = pcbnew.PCB_SHAPE(board)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        if "line" in seg:
            (x0, y0), (x1, y1) = seg["line"]
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pt(x0, y0))
            s.SetEnd(pt(x1, y1))
        else:
            arc = seg["arc"]
            (cx, cy), r = arc["center"], arc["r"]
            p = lambda deg: pt(cx + r * math.cos(math.radians(deg)), cy + r * math.sin(math.radians(deg)))
            s.SetShape(pcbnew.SHAPE_T_ARC)
            s.SetArcGeometry(p(arc["start_deg"]), p((arc["start_deg"] + arc["end_deg"]) / 2), p(arc["end_deg"]))
        board.Add(s)
        out["outline"] += 1

    fps = {f.GetReference(): f for f in board.GetFootprints()}
    for i, h in enumerate(bd.get("mounting_holes") or [], 1):
        ref = f"H{i}"
        fp = fps.get(ref)
        if fp is None:   # 도금 없는 구멍 하나짜리 보드 전용 풋프린트
            fp = pcbnew.FOOTPRINT(board)
            fp.SetReference(ref)
            fp.SetValue(f"{h.get('screw', '')} hole {h['dia']}")
            fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
            pad = pcbnew.PAD(fp)
            pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
            pad.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
            fp.Add(pad)
            board.Add(fp)
        pad = fp.Pads()[0]
        pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(h["dia"]), mm(h["dia"])))
        pad.SetDrillSize(pcbnew.VECTOR2I(mm(h["dia"]), mm(h["dia"])))
        fp.SetPosition(pt(h["x"], h["y"]))
        fp.SetLocked(True)
        out["holes"] += 1

    # interface의 부품 번호 → 회로도의 부품 번호. 번호와 품번이 같으면 그대로, 아니면 품번이 하나뿐일 때만 잇는다
    parts = bd.get("fixed_parts") or []
    same = {p["ref"] for p in parts if p["ref"] in fps and fps[p["ref"]].GetValue() == str(p.get("mpn"))}
    for p in parts:
        ref = p["ref"]
        if ref in ref_map or ref in same:
            continue
        cand = [r for r, f in fps.items() if f.GetValue() == str(p.get("mpn")) and r not in same
                and r not in ref_map.values()]
        if len(cand) == 1 and sum(q.get("mpn") == p.get("mpn") and q["ref"] not in same for q in parts) == 1:
            ref_map[ref] = cand[0]
        elif cand:
            out["ambiguous"][ref] = sorted(cand)   # 같은 품번이 여럿: --map으로 정해 준다
        elif ref in fps:
            out["mpn_mismatch"][ref] = [str(p.get("mpn")), fps[ref].GetValue()]   # 번호는 같고 품번이 다름: 놓되 알린다
    out["ref_map"] = ref_map

    for p in parts:
        if p["ref"] in out["ambiguous"]:
            continue
        fp = fps.get(ref_map.get(p["ref"], p["ref"]))
        if fp is None:
            out["missing"].append(p["ref"])
        elif p.get("side", "top") != "top":
            # shortcut: 아래면 고정 부품은 놓지 않는다. 아래면 부품이 있는 보드를 다루게 되면 뒤집기(x 반전 → 회전)를 넣는다
            out["unsupported"].append(p["ref"])
        else:
            fp.SetLocked(False)
            place(fp, p["x"], p["y"], p.get("rot", 0))
            fp.SetLocked(True)
            out["placed"].append(p["ref"])
            if link_model(fp, p.get("step"), root, Path(pcb).parent):
                out["models"].append(p["ref"])
    # 자유 부품: 3D 모델 파일이 없으면 기구가 만든 parts/<품번>.step을 단다 (interface.yaml에 없는 부품, 예: LDO)
    for ref, fp in fps.items():
        if ref not in out["models"] and link_model(fp, f"01-Case/03-PCB/parts/{fp.GetValue()}.step", root, Path(pcb).parent):
            out["models"].append(ref)
    board.GetDesignSettings().SetAuxOrigin(pt(0, 0))
    pcbnew.SaveBoard(pcb, board)
    print(json.dumps(out, ensure_ascii=False, indent=1))


def cmd_pinmap(netlist, ref, out):
    """넷리스트에서 부품 하나의 핀 → 넷 목록 (지금 회로도의 핀 배정)"""
    pins = []
    for n in ET.parse(netlist).getroot().iter("net"):
        for node in n.iter("node"):
            if node.get("ref") == ref and not n.get("name").startswith("unconnected-"):
                pins.append({"pin": node.get("pin"), "name": node.get("pinfunction") or "", "net": n.get("name")})
    if not pins:
        raise SystemExit(f"넷리스트에 {ref} 없음")
    pins.sort(key=lambda p: (len(p["pin"]), p["pin"]))
    Path(out).write_text(yaml.safe_dump({"ref": ref, "source": Path(netlist).name, "pins": pins}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps({"ref": ref, "pins": len(pins), "out": str(out)}, ensure_ascii=False))


def cmd_pins(pcb, cand_path, out_path=None, min_gain=1.0):
    """핀 재배정 제안 (설계 4분할 7장): 후보 안에서 핀 → 상대 부품 거리 합을 줄이는 이동·맞바꿈"""
    spec = yaml.safe_load(Path(cand_path).read_text(encoding="utf-8"))
    ref = spec["ref"]
    _, parts = snapshot(pcbnew.LoadBoard(str(pcb)))
    if ref not in parts:
        raise SystemExit(f"보드에 {ref} 없음")
    live = lambda n: bool(n) and not n.startswith("unconnected-")
    pad_xy = {num: (x, y) for num, x, y, _ in parts[ref]["pads"]}
    owner = {num: net for num, _, _, net in parts[ref]["pads"] if live(net)}   # 핀 → 넷
    by_net = {}
    for r, p in parts.items():
        for _, x, y, net in p["pads"]:
            by_net.setdefault(net, []).append((r, x, y))

    def targets(net):
        pts = [t for t in by_net.get(net, []) if t[0] != ref]
        if len(pts) == 1 and len(parts[pts[0][0]]["pads"]) == 2:
            # 직렬 저항은 핀을 따라 옮겨질 부품이라 그 너머를 본다. 너머가 전원처럼 넓은 넷(패드 5개 이상)이면 그대로 둔다
            r = pts[0][0]
            far = [t for _, _, _, n in parts[r]["pads"] if n != net and live(n) for t in by_net[n] if t[0] not in (r, ref)]
            if 0 < len(far) <= 4:
                pts = far
        return [(x, y) for _, x, y in pts]

    cands, outside = {}, []
    for n in spec.get("nets") or []:
        c = [str(x) for x in n.get("candidates") or [] if str(x) in pad_xy]
        cur = next((k for k, v in owner.items() if v == n["net"]), None)
        if cur is None:
            continue
        if cur not in c:
            outside.append({"net": n["net"], "pin": cur})   # 지금 핀이 후보 밖: 건드리지 않고 알린다
        elif len(c) > 1:
            cands[n["net"]] = c
    tg = {net: targets(net) for net in cands}
    cost = lambda net, pin: min((math.dist(pad_xy[pin], t) for t in tg[net]), default=0.0)
    pin_of = {net: next(k for k, v in owner.items() if v == net) for net in cands}
    first = dict(pin_of)
    improved = True
    while improved:   # 합이 매번 줄어드니 끝난다
        improved = False
        for net, cs in cands.items():
            for c in cs:
                cur, other = pin_of[net], owner.get(c)
                if c == cur:
                    continue
                if other is None:
                    gain = cost(net, cur) - cost(net, c)
                elif other in cands and cur in cands[other]:
                    gain = cost(net, cur) + cost(other, c) - cost(net, c) - cost(other, cur)
                else:
                    continue
                if gain >= min_gain:   # 작은 이득(기본 1mm 미만)으로 회로도를 고치게 하지 않는다
                    owner.pop(cur)
                    if other is not None:
                        owner[cur], pin_of[other] = other, cur
                    owner[c], pin_of[net] = net, c
                    improved = True
    total = lambda m: round(sum(cost(n, m[n]) for n in cands), 2)
    out = {"ref": ref, "board": Path(pcb).name, "candidates": Path(cand_path).name,
           "min_gain_mm": min_gain, "sum_before_mm": total(first), "sum_after_mm": total(pin_of), "outside_candidates": outside,
           "proposals": [{"net": n, "from": first[n], "to": pin_of[n],
                          "why": f"상대 부품까지 {cost(n, first[n]):.1f} → {cost(n, pin_of[n]):.1f} mm"}
                         for n in cands if first[n] != pin_of[n]],
           "note": "거리 합만 본 제안이다. 반영 뒤 다시 배치하고 check의 연결선 지표로 전후를 비교한다"}
    if out_path:
        Path(out_path).write_text(yaml.safe_dump(out, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


# ---------- apply ----------

def cmd_apply(placement, pcb):
    """placement.yaml → PCB. 좌표는 interface mm, 부품 위치 = 패드 바깥 사각형 중심.
    groups: [{name, anchor: U5, x, y, rot, parts: {C1: {dx, dy, rot}}}]  덩어리: 기준 부품 + 상대 좌표(덩어리 rot 0일 때)
    parts:  {R9: {x, y, rot}}                                            낱개
    deviations: [{id, target, reason}]                                   일부러 어긴 L2 (check --placement가 읽는다)
    잠긴(기구 고정) 부품은 옮기지 않고 locked로 알린다. 단, 덩어리의 기준 부품이 잠겨 있으면 그 자리를 기준으로 쓴다."""
    check_lock(pcb)
    plan = yaml.safe_load(Path(placement).read_text(encoding="utf-8")) or {}
    board = pcbnew.LoadBoard(pcb)
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    want = {r: (v["x"], v["y"], v.get("rot", 0)) for r, v in (plan.get("parts") or {}).items()}
    for g in plan.get("groups") or []:
        anchor = fps.get(g["anchor"])
        if anchor is not None and anchor.IsLocked():   # 기구 고정 부품이 기준: 그 자리·회전을 그대로 쓴다
            (gx, gy), gr = land_xy(anchor), anchor.GetOrientationDegrees()
        else:
            gx, gy, gr = g["x"], g["y"], g.get("rot", 0)
            want[g["anchor"]] = (gx, gy, gr)
        a = math.radians(gr)
        for r, v in (g.get("parts") or {}).items():
            want[r] = (gx + v["dx"] * math.cos(a) - v["dy"] * math.sin(a),
                       gy + v["dx"] * math.sin(a) + v["dy"] * math.cos(a), (gr + v.get("rot", 0)) % 360)
    out = {"moved": 0, "locked": [], "missing": []}
    for ref, (x, y, rot) in want.items():
        fp = fps.get(ref)
        if fp is None:
            out["missing"].append(ref)
        elif fp.IsLocked():
            out["locked"].append(ref)
        else:
            place(fp, x, y, rot)
            out["moved"] += 1
    pcbnew.SaveBoard(pcb, board)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if out["locked"] or out["missing"]:
        sys.exit(1)


# ---------- check ----------

LIMITS = Path(__file__).resolve().parent.parent / "shared" / "pcb" / "place_limits.yaml"


def _pts(chain):
    return [back(chain.CPoint(i).x, chain.CPoint(i).y) for i in range(chain.PointCount())]


def snapshot(board):
    """검사·그림에 쓰는 기하 (interface mm). 외곽 다각형과 부품별 courtyard·패드"""
    ps = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(ps, False)
    outline = _pts(ps.Outline(0)) if ps.OutlineCount() else []
    parts = {}
    for f in board.GetFootprints():
        f.BuildCourtyardCaches()
        top = f.GetLayer() == pcbnew.F_Cu
        cy = f.GetCourtyard(pcbnew.F_CrtYd if top else pcbnew.B_CrtYd)
        polys = [_pts(cy.Outline(i)) for i in range(cy.OutlineCount())]
        no_cy = not polys
        if no_cy:   # courtyard가 없으면 글자를 뺀 바깥 사각형
            b = f.GetBoundingBox(False)
            polys = [[back(x, y) for x, y in ((b.GetLeft(), b.GetTop()), (b.GetRight(), b.GetTop()),
                                              (b.GetRight(), b.GetBottom()), (b.GetLeft(), b.GetBottom()))]]
        parts[f.GetReference()] = {
            "value": f.GetValue(), "top": top, "rot": f.GetOrientationDegrees() % 360, "locked": f.IsLocked(),
            "hole": f.IsBoardOnly(), "no_courtyard": no_cy and not f.IsBoardOnly(), "polys": polys, "xy": land_xy(f),
            "pads": [(p.GetNumber(), *back(p.GetPosition().x, p.GetPosition().y), p.GetNetname()) for p in f.Pads()]}
    return outline, parts


def _edges(poly):
    return zip(poly, poly[1:] + poly[:1])


def inside(p, poly):
    x, y, ins = p[0], p[1], False
    for (x1, y1), (x2, y2) in _edges(poly):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            ins = not ins
    return ins


def seg_d(a, b, c, d):
    """선분 ab와 cd 사이 최소 거리 (만나면 0)"""
    cr = lambda o, p, q: (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if cr(a, b, c) * cr(a, b, d) < 0 and cr(c, d, a) * cr(c, d, b) < 0:
        return 0.0

    def pd(p, s, e):
        vx, vy = e[0] - s[0], e[1] - s[1]
        n = vx * vx + vy * vy
        t = 0 if n == 0 else max(0, min(1, ((p[0] - s[0]) * vx + (p[1] - s[1]) * vy) / n))
        return math.hypot(p[0] - s[0] - t * vx, p[1] - s[1] - t * vy)
    return min(pd(a, c, d), pd(b, c, d), pd(c, a, b), pd(d, a, b))


def poly_d(P, Q):
    """다각형 사이 간격 (겹치거나 한쪽이 안에 있으면 0)"""
    if inside(P[0], Q) or inside(Q[0], P):
        return 0.0
    return min(seg_d(a, b, c, d) for a, b in _edges(P) for c, d in _edges(Q))


def _box(polys):
    xs, ys = [p[0] for q in polys for p in q], [p[1] for q in polys for p in q]
    return min(xs), min(ys), max(xs), max(ys)


def mst(points):
    """연결선: 점들을 잇는 최소 길이 나무의 변 목록 (Prim)"""
    if len(points) < 2:
        return []
    best = {i: (math.dist(points[0], points[i]), 0) for i in range(1, len(points))}
    out = []
    while best:
        i = min(best, key=lambda k: best[k][0])
        out.append((points[best.pop(i)[1]], points[i]))
        for k in best:
            d = math.dist(points[i], points[k])
            if d < best[k][0]:
                best[k] = (d, i)
    return out


def cap_value(text):
    """'100nF', '4.7uF', '10u' → 패럿. 못 읽으면 None"""
    import re
    m = re.match(r"\s*([\d.]+)\s*([pnuµm]?)", str(text))
    return float(m.group(1)) * {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1}[m.group(2)] if m else None


def run_check(outline, parts, blocks, iface_parts, lim, deviations=(), keepouts=()):
    """→ (items, summary). item = {id, level, target, value, limit, pass}. 통과한 것은 개수만 센다"""
    items, counts = [], {}
    why = {(d.get("id"), d.get("target")): d.get("reason") for d in deviations if d.get("reason")}
    block_of = {r: b.get("id") for b in blocks for r in b.get("refs") or []}
    big = lambda r: parts[r]["hole"] or len(parts[r]["pads"]) > lim["small_max_pads"]

    def add(cid, level, target, value, limit, ok, **more):
        if not ok and level == "L2" and (cid, target) in why:   # 사유를 적은 L2 위반은 통과 (placement.yaml deviations)
            ok, more = True, {**more, "reason": why[(cid, target)]}
        counts.setdefault(cid, [0, 0])[0 if ok else 1] += 1
        if not ok or more:
            items.append({"id": cid, "level": level, "target": target, "value": value, "limit": limit, "pass": ok, **more})

    free = {r for r, p in parts.items() if not p["locked"]}
    # 아직 안 놓은 부품(외곽 밖에 줄 서 있는 것)은 다른 검사에서 뺀다
    unplaced = sorted(r for r in free if not outline or not inside(parts[r]["xy"], outline))
    for r in unplaced:
        add("PL-UNPLACED", "L1", r, "외곽 밖", "외곽 안", False)
    live = [r for r in parts if r not in unplaced]

    # 고정 부품: interface.yaml과 같은 자리·회전·잠금
    for p in iface_parts:
        q = parts.get(p["ref"])
        if q is None:
            add("PL-FIXED", "L1", p["ref"], "PCB에 없음", "있음", False)
            continue
        d = math.dist(q["xy"], (p["x"], p["y"]))
        dr = abs((q["rot"] - p.get("rot", 0) + 180) % 360 - 180)
        add("PL-FIXED", "L1", p["ref"], round(d, 3), lim["fixed_tol"], d <= lim["fixed_tol"] and dr < 0.01 and q["locked"])

    # 부품 간 간격: 고정 부품끼리는 기구 쪽 검사(part_spacing.py) 몫이라 뺀다
    boxes = {r: _box(parts[r]["polys"]) for r in live}
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if (a not in free and b not in free) or parts[a]["top"] != parts[b]["top"]:
                continue
            A, B = boxes[a], boxes[b]
            if max(A[0] - B[2], B[0] - A[2], A[1] - B[3], B[1] - A[3]) > lim["gap_target"]:
                continue
            d = round(min(poly_d(P, Q) for P in parts[a]["polys"] for Q in parts[b]["polys"]), 3)
            t = f"{a}-{b}"
            if d <= 0:
                add("PL-OVERLAP", "L1", t, 0.0, ">0", False)
            elif not (big(a) and big(b)) or (block_of.get(a) and block_of.get(a) == block_of.get(b)):
                add("PL-GAP", "L2", t, d, ">0 (작은 부품·같은 블록)", True)   # 겹치지만 않으면 통과 (사용자 2026-12-17)
            elif d < lim["gap_min"]:
                add("PL-GAP", "L2", t, d, lim["gap_min"], False)
            elif d < lim["gap_target"]:
                add("PL-GAP", "L2", t, d, lim["gap_min"], True, below_target=lim["gap_target"])
            else:
                add("PL-GAP", "L2", t, d, lim["gap_min"], True)

    # 외곽: 자유 부품만 (고정 부품의 외곽 간격·돌출은 기구가 정한 것)
    for r in live:
        if r not in free:
            continue
        pts = [p for q in parts[r]["polys"] for p in q]
        if not all(inside(p, outline) for p in pts):
            add("PL-OUTSIDE", "L1", r, "외곽 밖으로 나감", "외곽 안", False)
            continue
        d = round(min(poly_d(q, outline) if not inside(q[0], outline) else
                      min(seg_d(a, b, c, e) for a, b in _edges(q) for c, e in _edges(outline))
                      for q in parts[r]["polys"]), 3)
        ok = d >= lim["edge_min"]
        add("PL-EDGE", "L2", r, d, lim["edge_min"], ok, **({"below_target": lim["edge_target"]} if ok and d < lim["edge_target"] else {}))

    # 금지 영역(interface.yaml keepouts): 자유 부품의 courtyard가 닿으면 안 된다
    for k in keepouts:
        for r in live:
            if r in free and k.get("layers") in ("all", "top" if parts[r]["top"] else "bottom"):
                hit = any(poly_d(q, k["polygon"]) == 0 for q in parts[r]["polys"])
                add("PL-KEEPOUT", "L1", f"{r}@{k.get('name')}", "영역 안" if hit else "밖", "밖", not hit)

    # 블록 뭉침(PCB-S10): 가장 가까운 이웃 N개 중 같은 블록 부품이 하나도 없으면 떨어져 나온 것
    def box_d(a, b):   # 바깥 사각형 사이 거리 (큰 부품 옆에 붙은 작은 부품을 가깝다고 보려고 중심이 아니라 테두리로 잰다)
        A, B = boxes[a], boxes[b]
        return math.hypot(max(A[0] - B[2], B[0] - A[2], 0), max(A[1] - B[3], B[1] - A[3], 0))
    for r in live:
        mates = [m for m in live if m != r and block_of.get(m) == block_of.get(r)]
        if r in free and block_of.get(r) and mates:
            near = sorted((m for m in live if m != r and not parts[m]["hole"]), key=lambda m: box_d(r, m))[:lim["block_neighbors"]]
            add("PL-BLOCK", "L2", r, "이웃 " + ",".join(near), f"가까운 {lim['block_neighbors']}개 중 같은 블록({block_of[r]}) 하나 이상",
                any(block_of.get(m) == block_of[r] for m in near))

    for r in live:
        if r in free:
            p = parts[r]
            add("PL-ROT", "L2", r, p["rot"], f"{lim['rot_step']}도 단위", min(p["rot"] % lim["rot_step"], lim["rot_step"] - p["rot"] % lim["rot_step"]) < 1e-3)
            add("PL-SIDE", "L2", r, "top" if p["top"] else "bottom", "top (PCB-S08)", p["top"])
        if parts[r]["no_courtyard"]:
            add("PL-NOCY", "L2", r, "courtyard 없음", "바깥 사각형으로 대신 검사", True, note="풋프린트에 courtyard를 넣을 것")

    # place_near: 부품의 패드와 상대(부품 또는 핀) 패드의 중심 간 최소 거리
    near_d = {}
    for b in blocks:
        for pn in b.get("place_near") or []:
            ref, _, pin = str(pn["near"]).partition(".")
            if pn["part"] not in parts or ref not in parts or pn["part"] in unplaced or ref in unplaced:
                continue
            tgt = [x for x in parts[ref]["pads"] if not pin or x[0] == pin]
            if not tgt:
                add("PL-NEAR", "L2", f"{pn['part']}→{pn['near']}", "핀 없음", lim["near_max"], False)
                continue
            d = round(min(math.dist(a[1:3], t[1:3]) for a in parts[pn["part"]]["pads"] for t in tgt), 3)
            near_d.setdefault(pn["near"], []).append((pn["part"], d))
            add("PL-NEAR", "L2", f"{pn['part']}→{pn['near']}", d, lim["near_max"], d <= lim["near_max"])
    # PCB-S10: 같은 핀에 붙는 캡은 작은 값이 더 가깝다
    for near, lst in near_d.items():
        caps = sorted((cap_value(parts[r]["value"]), d, r) for r, d in lst if r[0] == "C" and cap_value(parts[r]["value"]))
        for (v1, d1, r1), (v2, d2, r2) in zip(caps, caps[1:]):
            if v1 < v2:
                add("PL-DECAP", "L2", f"{r1}<{r2}@{near}", round(d1 - d2, 3), "작은 값이 더 가깝게 (PCB-S10)", d1 <= d2 + 1e-6)

    # 연결선 지표 (기준 없음, 숫자만). GND는 Pour로 이을 것이라 뺀다
    nets = {}
    for r in live:
        for num, x, y, net in parts[r]["pads"]:
            if net and net != "GND" and not net.startswith("unconnected-"):
                nets.setdefault(net, []).append((x, y))
    lines = {n: mst(sorted(set(p))) for n, p in nets.items()}
    flat = [(n, a, b) for n, es in lines.items() for a, b in es]
    cross = sum(1 for i, (n1, a, b) in enumerate(flat) for n2, c, d in flat[i + 1:]
                if n1 != n2 and seg_d(a, b, c, d) == 0.0)
    fail = lambda lv: sum(1 for it in items if it["level"] == lv and not it["pass"])
    summary = {"pass": fail("L1") == 0 and fail("L2") == 0, "l1_fail": fail("L1"), "l2_fail": fail("L2"),
               "parts": len(parts), "unplaced": len(unplaced),
               "ratsnest": {"length_mm": round(sum(math.dist(a, b) for _, a, b in flat), 1), "crossings": cross,
                            "nets": len(lines), "note": "GND 제외"},
               "counts": {k: {"pass": v[0], "fail": v[1]} for k, v in sorted(counts.items())}}
    return items, summary, flat


def cmd_check(pcb, argv):
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    lim = yaml.safe_load(Path(opt("--limits") or LIMITS).read_text(encoding="utf-8"))
    blocks = (yaml.safe_load(Path(opt("--blocks")).read_text(encoding="utf-8")) or {}).get("blocks", []) if opt("--blocks") else []
    iface, keep = [], []
    if opt("--interface"):
        spec = yaml.safe_load(Path(opt("--interface")).read_text(encoding="utf-8"))
        bd = next(b for b in spec["boards"] if b["id"] == (opt("--board") or "main"))
        iface = [p for p in bd.get("fixed_parts") or [] if p.get("side", "top") == "top"]
        keep = bd.get("keepouts") or []
    outline, parts = snapshot(pcbnew.LoadBoard(pcb))
    dev = (yaml.safe_load(Path(opt("--placement")).read_text(encoding="utf-8")) or {}).get("deviations") or [] if opt("--placement") else []
    items, summary, flat = run_check(outline, parts, blocks, iface, lim, dev, keep)
    result = {"summary": summary, "limits": lim, "items": items}
    if opt("-o"):
        Path(opt("-o")).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    if opt("--svg"):
        draw_svg(opt("--svg"), outline, parts, flat, items)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for it in [i for i in items if not i["pass"]][:40]:
        print(f"  {it['level']} {it['id']} {it['target']}: {it['value']} (기준 {it['limit']})", file=sys.stderr)
    sys.exit(0 if summary["pass"] else 1)


def draw_svg(path, outline, parts, flat, items):
    """배치 그림: 외곽, courtyard(고정 회색·자유 파랑·위반 빨강), 부품 번호, 연결선"""
    bad = {r for it in items if not it["pass"] for r in str(it["target"]).replace("→", "-").split("-")}
    pts = outline + [p for q in parts.values() for poly in q["polys"] for p in poly]
    x0, y0, x1, y1 = min(p[0] for p in pts) - 2, min(p[1] for p in pts) - 2, max(p[0] for p in pts) + 2, max(p[1] for p in pts) + 2
    P = lambda poly: " ".join(f"{x - x0:.2f},{y1 - y:.2f}" for x, y in poly)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x1 - x0:.1f} {y1 - y0:.1f}" width="{(x1 - x0) * 12:.0f}">',
         '<rect width="100%" height="100%" fill="white"/>', f'<polygon points="{P(outline)}" fill="#f4f7f4" stroke="black" stroke-width="0.15"/>']
    for a, b in ((a, b) for _, a, b in flat):
        o.append(f'<line x1="{a[0] - x0:.2f}" y1="{y1 - a[1]:.2f}" x2="{b[0] - x0:.2f}" y2="{y1 - b[1]:.2f}" stroke="#d08a00" stroke-width="0.06"/>')
    for r, q in sorted(parts.items()):
        col = "#d00000" if r in bad else ("#777" if q["locked"] else "#0050c0")
        for poly in q["polys"]:
            o.append(f'<polygon points="{P(poly)}" fill="none" stroke="{col}" stroke-width="0.1"/>')
        b = _box(q["polys"])
        o.append(f'<text x="{(b[0] + b[2]) / 2 - x0:.2f}" y="{y1 - (b[1] + b[3]) / 2 + 0.3:.2f}" font-size="0.9" text-anchor="middle" fill="{col}">{r}</text>')
    Path(path).write_text("\n".join(o + ["</svg>"]), encoding="utf-8")


def main(argv):
    if len(argv) >= 3 and argv[0] == "load":
        cmd_load(argv[1], argv[2], argv[argv.index("--refresh") + 1].split(",") if "--refresh" in argv else ())
    elif len(argv) >= 3 and argv[0] == "fixed":
        opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
        cmd_fixed(argv[1], argv[2], opt("--board", "main"),
                  dict(kv.split("=") for kv in opt("--map", "").split(",") if kv))
    elif len(argv) >= 3 and argv[0] == "apply":
        cmd_apply(argv[1], argv[2])
    elif len(argv) >= 5 and argv[0] == "pinmap" and argv[3] == "-o":
        cmd_pinmap(argv[1], argv[2], argv[4])
    elif len(argv) >= 4 and argv[0] == "pins" and argv[2] == "--candidates":
        cmd_pins(argv[1], argv[3], argv[argv.index("-o") + 1] if "-o" in argv else None,
                 float(argv[argv.index("--min-gain") + 1]) if "--min-gain" in argv else 1.0)
    elif len(argv) >= 2 and argv[0] == "check":
        cmd_check(argv[1], argv)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
