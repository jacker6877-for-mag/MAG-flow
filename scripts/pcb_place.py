"""PCB 배치 도구 (pcb 에이전트). 설계: docs/superpowers/specs/2026-12-17-pcb-agent-design.md

  python scripts/pcb_place.py load  <netlist.xml> <board.kicad_pcb>
  python scripts/pcb_place.py fixed <interface.yaml> <board.kicad_pcb> [--board main] [--map LED1=D501,LED2=D502]

load  : 넷리스트(kicad-cli sch export netlist --format kicadxml)의 풋프린트·넷을 PCB에 올린다.
        이미 있는 부품은 자리를 지키고 넷만 갱신한다. 새 부품은 보드 오른쪽에 줄지어 놓는다.
fixed : interface.yaml의 외곽·조립 홀·고정 부품을 놓고 잠근다. 부품 번호가 회로도와 다르면 품번으로 잇고,
        같은 품번이 여럿이면 ambiguous로 알린다(--map <interface 번호>=<회로도 번호>로 정한다).
좌표  : interface(Y 위 +, 원점 = PCB 좌하단) → KiCad (ORIGIN.x + x, ORIGIN.y − y). 회전은 둘 다 반시계.
        고정 부품의 위치 = 랜드 패턴(패드) 바깥 사각형 중심 (shared/contracts/interface.md).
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
        }
    pins = {}   # (ref, pin) → net
    for n in root.iter("net"):
        for node in n.iter("node"):
            pins[(node.get("ref"), node.get("pin"))] = n.get("name")
    return comps, pins


def cmd_load(netlist, pcb):
    check_lock(pcb)
    comps, pins = read_netlist(netlist)
    board = pcbnew.LoadBoard(pcb)
    libs = fp_libs(pcb)
    on_board = {f.GetReference(): f for f in board.GetFootprints()}
    by_path = {f.GetPath().AsString(): f for f in board.GetFootprints() if f.GetPath().AsString()}
    out = {"added": [], "replaced": [], "kept": 0, "no_footprint": [],
           "not_in_netlist": sorted(r for r, f in on_board.items() if r not in comps and not f.IsBoardOnly())}
    nets = {}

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
        if old is not None and old.GetFPIDAsString() == c["footprint"]:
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


def place(fp, x, y, rot):
    """패드 바깥 사각형 중심이 interface (x, y)에 오게 놓는다. rot 반시계(도)"""
    cx, cy = pad_center(fp)
    a = math.radians(rot)
    ux, uy = cx, -cy                                   # Y 위 기준으로 바꿔 반시계로 돌린다
    ox, oy = ux * math.cos(a) - uy * math.sin(a), ux * math.sin(a) + uy * math.cos(a)
    t = pt(x, y)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(round(t.x - ox)), int(round(t.y + oy))))


def cmd_fixed(interface, pcb, board_id="main", ref_map=None):
    check_lock(pcb)
    spec = yaml.safe_load(Path(interface).read_text(encoding="utf-8"))
    bd = next((b for b in spec["boards"] if b["id"] == board_id), None)
    if bd is None:
        raise SystemExit(f"interface.yaml에 보드 {board_id} 없음")
    board = pcbnew.LoadBoard(pcb)
    ref_map = dict(ref_map or {})
    out = {"outline": 0, "holes": 0, "placed": [], "missing": [], "unsupported": [], "ambiguous": {}, "mpn_mismatch": {}}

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
    board.GetDesignSettings().SetAuxOrigin(pt(0, 0))
    pcbnew.SaveBoard(pcb, board)
    print(json.dumps(out, ensure_ascii=False, indent=1))


def main(argv):
    if len(argv) >= 3 and argv[0] == "load":
        cmd_load(argv[1], argv[2])
    elif len(argv) >= 3 and argv[0] == "fixed":
        opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
        cmd_fixed(argv[1], argv[2], opt("--board", "main"),
                  dict(kv.split("=") for kv in opt("--map", "").split(",") if kv))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
