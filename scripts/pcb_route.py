"""PCB 배선 도구 (pcb 에이전트). 규칙: rules/pcb-emc-rules.md, 방식: 단계별 Freerouting + 에이전트 수정 (사용자 결정 2026-12-19)

  python scripts/pcb_route.py setup  <board.kicad_pcb> --fab <fab.yaml> --routing <routing.yaml>
  python scripts/pcb_route.py route  <board.kicad_pcb> --routing <routing.yaml> --work <폴더> --stage <n> [--passes 30]
  python scripts/pcb_route.py status <board.kicad_pcb>

setup : 보드를 fab.yaml의 층수로 바꾸고, stackup이 gnd인 내층을 전원면 + GND Zone으로 만들고, Pour–외곽 이격을 넣고,
        routing.yaml의 넷 클래스를 .kicad_pro에 쓴다. 다시 돌려도 Zone은 늘지 않는다.
route : routing.yaml에서 stage ≤ n인 넷만 남긴 DSN을 만들어 Freerouting을 돌리고 결과를 보드에 가져온 뒤 모든 배선을 잠근다.
        앞 단계의 배선은 잠겨 있어(protect) 다음 단계가 건드리지 않는다. stage가 없는 넷은 마지막 단계에 들어간다.
status: 층별 배선 수·비아 수·미연결 수. 내층에 배선이 있으면 종료 코드 1.
주의  : 클래스 clearance는 패드에도 적용된다. 키우면 좁은 핀에서 못 빠져나온다(0.3 → 클록 15/18 미배선, 2026-12-19 시험).
        자동 배선에서는 간격을 최소값으로 통일하고 3W·전원 이격은 배선 뒤 검사 + 에이전트 수정으로 맞춘다.
routing.yaml: {default: {width, clearance}, classes: [{name, stage, width, clearance, nets: [...], dp_width, dp_gap}]}
결과는 JSON으로 출력한다. 보드 백업은 부르는 쪽이 먼저 한다(scripts/backup.py). 잠금 파일(~*.lck)이 있으면 쓰지 않고 종료 코드 2.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

KICAD_PY = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")
FREEROUTING = Path.home() / "tools" / "freerouting" / "cli" / "freerouting-cli.exe"
try:
    import pcbnew
except ImportError:  # 일반 파이썬으로 불렸으면 KiCad에 딸린 파이썬으로 다시 실행
    if Path(sys.executable).resolve() == KICAD_PY.resolve() or not KICAD_PY.exists():
        sys.exit("pcbnew를 불러올 수 없음: KiCad 10 파이썬이 필요하다 (" + str(KICAD_PY) + ")")
    sys.exit(subprocess.run([str(KICAD_PY), __file__, *sys.argv[1:]]).returncode)
import yaml

mm = pcbnew.FromMM


def check_lock(pcb):
    if list(Path(pcb).parent.glob("~*.lck")):
        print(json.dumps({"error": "KiCad가 프로젝트를 열고 있음(잠금 파일). 닫고 다시 실행"}, ensure_ascii=False))
        sys.exit(2)


def read_yaml(p):
    return yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}


def status(board):
    cu = {}
    vias = 0
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            vias += 1
        else:
            n = board.GetLayerName(t.GetLayer())
            cu[n] = cu.get(n, 0) + 1
    board.BuildConnectivity()
    return {"tracks": cu, "vias": vias, "unconnected": board.GetConnectivity().GetUnconnectedCount(True),
            "inner_tracks": sum(v for k, v in cu.items() if k not in ("F.Cu", "B.Cu"))}


def cmd_setup(pcb, fab, routing):
    check_lock(pcb)
    fab, rt = read_yaml(fab), read_yaml(routing)
    b = pcbnew.LoadBoard(str(pcb))
    n = int(fab["layers"])
    b.SetCopperLayerCount(n)
    inner = [pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu][:n - 2]
    kinds = list(fab["stackup"].values())[1:-1]
    gnd = b.FindNet("GND")
    ps = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(ps, False)
    ol = ps.Outline(0)
    have = {z.GetLayer() for z in b.Zones() if z.GetNetname() == "GND"}
    made = []
    for layer, kind in zip(inner, kinds):
        if kind != "gnd":
            continue
        b.SetLayerType(layer, pcbnew.LT_POWER)
        if layer in have:
            continue
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNetCode(gnd.GetNetCode())
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)   # 내층 면은 비아에 통째로 붙인다 (리턴 경로, PCB-E01)
        o = z.Outline()
        o.NewOutline()
        for i in range(ol.PointCount()):
            o.Append(ol.CPoint(i))
        b.Add(z)
        made.append(b.GetLayerName(layer))
    b.GetDesignSettings().m_CopperEdgeClearance = mm(float(fab.get("zone_to_edge", 0.3)))
    pcbnew.SaveBoard(str(pcb), b)

    pro = Path(pcb).with_suffix(".kicad_pro")
    d = json.loads(pro.read_text(encoding="utf-8"))
    ns = d["net_settings"]
    base = next(c for c in ns["classes"] if c["name"] == "Default")
    base.update(track_width=rt["default"]["width"], clearance=rt["default"]["clearance"])
    classes, patterns = [base], []
    for i, c in enumerate(rt.get("classes") or []):
        k = dict(base, name=c["name"], track_width=c.get("width", base["track_width"]),
                 clearance=c.get("clearance", base["clearance"]), priority=i)
        if "dp_width" in c:
            k.update(diff_pair_width=c["dp_width"], diff_pair_gap=c["dp_gap"])
        classes.append(k)
        patterns += [{"netclass": c["name"], "pattern": net} for net in c["nets"]]
    ns["classes"], ns["netclass_patterns"] = classes, patterns
    pro.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"layers": n, "gnd_zones_added": made, "classes": [c["name"] for c in classes],
                      "nets_classed": len(patterns)}, ensure_ascii=False))


def keep_nets(dsn, keep):
    """DSN의 (network)에서 keep에 없는 넷과 그 클래스 소속을 뺀다. 핀은 넷 없는 장애물로 남는다."""
    out, skip, depth = [], False, 0
    for line in dsn.splitlines():
        m = re.match(r'\s*\(net\s+("[^"]*"|\S+)', line)
        if m and not skip and m.group(1).strip('"') not in keep:
            skip, depth = True, 0
        if skip:
            depth += line.count("(") - line.count(")")
            if depth <= 0:
                skip = False
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def cmd_route(pcb, routing, work, stage, passes):
    check_lock(pcb)
    if not FREEROUTING.exists():
        sys.exit("Freerouting이 없음: " + str(FREEROUTING))
    rt = read_yaml(routing)
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    b = pcbnew.LoadBoard(str(pcb))
    last = max([c.get("stage", 0) for c in rt.get("classes") or []] + [0]) + 1
    later = {net for c in rt.get("classes") or [] if c.get("stage", last) > stage for net in c["nets"]}
    names = {p.GetNetname() for fp in b.GetFootprints() for p in fp.Pads()} - {""}
    keep = names - later if stage >= last else {net for c in rt["classes"] if c.get("stage", last) <= stage for net in c["nets"]}
    dsn, ses, log = work / f"s{stage}.dsn", work / f"s{stage}.ses", work / f"s{stage}.log"
    if not pcbnew.ExportSpecctraDSN(b, str(dsn)):
        sys.exit("DSN 내보내기 실패")
    dsn.write_text(keep_nets(dsn.read_text(encoding="utf-8"), keep), encoding="utf-8")
    if ses.exists():
        ses.rename(ses.with_suffix(f".ses.old{len(list(work.glob(ses.name + '.old*')))}"))
    with open(log, "w", encoding="utf-8") as f:
        subprocess.run([str(FREEROUTING), "-de", str(dsn), "-do", str(ses), "-mp", str(passes), "-l", "en"],
                       stdout=f, stderr=subprocess.STDOUT)
    if not ses.exists():
        sys.exit("Freerouting이 결과를 내지 않음: " + str(log))
    if not pcbnew.ImportSpecctraSES(b, str(ses)):
        sys.exit("SES 가져오기 실패")
    for t in b.GetTracks():
        t.SetLocked(True)
    pcbnew.SaveBoard(str(pcb), b)
    text = log.read_text(encoding="utf-8", errors="replace")
    m = re.findall(r"Auto-routing stage completed.*?\((\d+) unrouted and (\d+) violations\)", text)
    left = re.findall(r"^\s+- (\S+)\s+->\s+(\S+)", text.split("could not be routed")[-1], re.M) if "could not be routed" in text else []
    res = dict(status(b), stage=stage, nets=len(keep), freerouting_unrouted=int(m[-1][0]) if m else None,
               unrouted_pins=[list(x) for x in left][:60], log=str(log))
    print(json.dumps(res, ensure_ascii=False, indent=1))


def main(argv):
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    if len(argv) >= 2 and argv[0] == "setup" and "--fab" in argv and "--routing" in argv:
        cmd_setup(argv[1], opt("--fab"), opt("--routing"))
    elif len(argv) >= 2 and argv[0] == "route" and all(k in argv for k in ("--routing", "--work", "--stage")):
        cmd_route(argv[1], opt("--routing"), opt("--work"), int(opt("--stage")), int(opt("--passes", 30)))
    elif len(argv) >= 2 and argv[0] == "status":
        s = status(pcbnew.LoadBoard(argv[1]))
        print(json.dumps(s, ensure_ascii=False))
        sys.exit(1 if s["inner_tracks"] else 0)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
