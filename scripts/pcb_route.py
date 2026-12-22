"""PCB 배선 도구 (pcb 에이전트). 규칙: rules/pcb-emc-rules.md, 방식: 단계별 Freerouting + 에이전트 수정 (사용자 결정 2026-12-19)

  python scripts/pcb_route.py setup  <board.kicad_pcb> --fab <fab.yaml> --routing <routing.yaml>
  python scripts/pcb_route.py route  <board.kicad_pcb> --routing <routing.yaml> --work <폴더> --stage <n> [--passes 30] [--unlock [--fix <넷,넷>]]
  python scripts/pcb_route.py status <board.kicad_pcb>
  python scripts/pcb_route.py edit   <board.kicad_pcb> <edits.json> --work <폴더>

setup : 보드를 fab.yaml의 층수로 바꾸고, stackup이 gnd인 내층을 전원면 + GND Zone으로 만들고, Pour–외곽 이격을 넣고,
        routing.yaml의 넷 클래스를 .kicad_pro에 쓴다. 다시 돌려도 Zone은 늘지 않는다.
route : routing.yaml에서 stage ≤ n인 넷만 남긴 DSN을 만들어 Freerouting을 돌리고 결과를 보드에 가져온 뒤 모든 배선을 잠근다.
        앞 단계의 배선은 잠겨 있어(protect) 다음 단계가 건드리지 않는다. stage가 없는 넷은 마지막 단계에 들어간다.
        --unlock: 기존 배선의 잠금을 풀고 이어서 배선한다(남은 미배선 줄이기, 끝나도 잠그지 않음).
        --fix: --unlock일 때 이 넷들의 배선만 잠가 둔다(에이전트가 손으로 그린 USB 쌍·전원 줄기를 자동 배선이 못 건드리게).
status: 층별 배선 수·비아 수·미연결 수. 내층에 배선이 있으면 종료 코드 1.
주의  : 클래스 clearance는 패드에도 적용된다. 키우면 좁은 핀에서 못 빠져나온다(0.3 → 클록 15/18 미배선, 2026-12-19 시험).
        자동 배선에서는 간격을 최소값으로 통일하고 3W·전원 이격은 배선 뒤 검사 + 에이전트 수정으로 맞춘다.
edit  : 에이전트 수정. edits.json은 [{move: {ref, dx, dy, rot}}, {del: {net|"*", box:[x0,y0,x1,y1], layer?, touch?}}, {track: {net, layer, width, pts:[[x,y],...]}}, {via: {net, at:[x,y]}}] (mm).
        그 밖에 {nudge: {net, at:[x,y], d:[dx,dy]}}(그 넷의 마디 = at에서 0.01 안의 배선 끝·비아를 d만큼 옮긴다),
        {width: {net, from, to, box?}}(폭이 from인 배선을 to로). 순서: move → nudge·width → 나머지(적힌 순서).
        del은 양 끝이 box 안에 있는(touch면 한 끝이라도) 그 넷의 배선·비아를 지운다. 적용 뒤 Zone을 채우고 DRC를 돌려 미연결·간격·단락을 출력한다.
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
    # 보드 최소값을 공정 한계로 맞춘다. KiCad 기본값(선폭 0.2, 구멍 0.3)이 남으면 0.15 배선·0.2 구멍이 위반으로 나온다
    cap = read_yaml(Path(__file__).resolve().parent.parent / "shared" / "pcb" / "jlcpcb_capability.yaml")
    lim = {**cap["common"], **cap["profiles"][f"{'2layer' if n <= 2 else 'multilayer'}_{fab.get('outer_copper_oz', 1):g}oz"]}
    d["board"]["design_settings"]["rules"].update(min_track_width=lim["track_width"], min_through_hole_diameter=lim["via_hole"],
                                                  min_via_diameter=lim["via_diameter"], min_via_annular_width=lim["via_annular"])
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


def cmd_route(pcb, routing, work, stage, passes, unlock=False, fix=()):
    check_lock(pcb)
    if not FREEROUTING.exists():
        sys.exit("Freerouting이 없음: " + str(FREEROUTING))
    rt = read_yaml(routing)
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    b = pcbnew.LoadBoard(str(pcb))
    for t in b.GetTracks() if unlock else []:  # 잠금을 풀면 Freerouting이 기존 배선을 뜯어 고치며 이어서 배선한다
        t.SetLocked(t.GetNetname() in fix)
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
        t.SetLocked(not unlock or t.GetNetname() in fix)
    pcbnew.SaveBoard(str(pcb), b)
    text = log.read_text(encoding="utf-8", errors="replace")
    m = re.findall(r"Auto-routing stage completed.*?\((\d+) unrouted and (\d+) violations\)", text)
    left = re.findall(r"^\s+- (\S+)\s+->\s+(\S+)", text.split("could not be routed")[-1], re.M) if "could not be routed" in text else []
    res = dict(status(b), stage=stage, nets=len(keep), freerouting_unrouted=int(m[-1][0]) if m else None,
               unrouted_pins=[list(x) for x in left][:60], log=str(log))
    print(json.dumps(res, ensure_ascii=False, indent=1))


KICAD_CLI = KICAD_PY.with_name("kicad-cli.exe")


def cmd_edit(pcb, edits, work):
    check_lock(pcb)
    b = pcbnew.LoadBoard(str(pcb))
    net = lambda n: b.FindNet(n) or sys.exit("넷 없음: " + n)
    pt = lambda xy: pcbnew.VECTOR2I(pcbnew.FromMM(xy[0]), pcbnew.FromMM(xy[1]))
    ds = b.GetDesignSettings()
    mm = pcbnew.ToMM  # 보드를 고친 뒤에는 pcbnew 객체 읽기가 깨질 수 있어, 지울 후보는 먼저 값으로 떠 둔다
    tracks = [(t, mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), t.GetNetname(),
               None if t.GetClass() == "PCB_VIA" else b.GetLayerName(t.GetLayer())) for t in b.GetTracks()]
    ops = json.loads(Path(edits).read_text(encoding="utf-8"))
    # move → nudge·width → 나머지 순서: 배선을 지운(Remove) 뒤에는 부품·배선 읽기가 깨진다
    for e in sorted(ops, key=lambda e: 0 if "move" in e or "padzone" in e else 1 if "nudge" in e or "width" in e else 2):
        if "nudge" in e:  # 그 넷의 마디(at에서 0.01 mm 안의 배선 끝·비아)를 d만큼 옮긴다. 붙어 있던 배선이 함께 따라온다
            d = e["nudge"]; p, dv = pt(d["at"]), pt(d["d"])
            near = lambda q: abs(q.x - p.x) <= 10000 and abs(q.y - p.y) <= 10000
            for t in (r[0] for r in tracks if r[5] == d["net"]):
                if t.GetClass() == "PCB_VIA":
                    if near(t.GetPosition()): t.SetPosition(t.GetPosition() + dv)
                else:
                    if near(t.GetStart()): t.SetStart(t.GetStart() + dv)
                    if near(t.GetEnd()): t.SetEnd(t.GetEnd() + dv)
            continue
        if "width" in e:  # 그 넷에서 폭이 from인 배선을 to로. box가 있으면 양 끝이 그 안에 있는 것만
            d = e["width"]; x0, y0, x1, y1 = d.get("box", [-1e9, -1e9, 1e9, 1e9])
            inside = lambda q: x0 <= mm(q.x) <= x1 and y0 <= mm(q.y) <= y1
            for t in (r[0] for r in tracks if r[5] == d["net"] and r[6]):
                if abs(mm(t.GetWidth()) - d["from"]) < 1e-3 and inside(t.GetStart()) and inside(t.GetEnd()):
                    t.SetWidth(pcbnew.FromMM(d["to"]))
            continue
        if "del" in e:
            d = e["del"]; x0, y0, x1, y1 = d["box"]
            for r in list(tracks):
                t, sx, sy, ex, ey, name, layer = r
                a, c = x0 <= sx <= x1 and y0 <= sy <= y1, x0 <= ex <= x1 and y0 <= ey <= y1
                if d["net"] in ("*", name) and ((a or c) if d.get("touch") else (a and c)) and \
                        (layer is None or "layer" not in d or layer == d["layer"]):
                    b.Remove(t); tracks.remove(r)
        elif "move" in e:  # 작은 부품(R·C·비드)을 조금 옮기거나 돌린다. 붙어 있던 배선은 del로 따로 지운다. 적힌 순서와 상관없이 move가 먼저 적용된다.
            d = e["move"]; fp = b.FindFootprintByReference(d["ref"]) or sys.exit("부품 없음: " + d["ref"])
            fp.SetPosition(fp.GetPosition() + pt([d.get("dx", 0), d.get("dy", 0)]))
            fp.SetOrientationDegrees(fp.GetOrientationDegrees() + d.get("rot", 0))
        elif "padzone" in e:  # 그 패드만 Zone 연결 방식을 바꾼다 (none: 배선·비아로만 이음, solid, thermal). Pour 가닥이 모자란 자리(starved_thermal)에 쓴다
            d = e["padzone"]; fp = b.FindFootprintByReference(d["ref"]) or sys.exit("부품 없음: " + d["ref"])
            conn = {"none": pcbnew.ZONE_CONNECTION_NONE, "solid": pcbnew.ZONE_CONNECTION_FULL, "thermal": pcbnew.ZONE_CONNECTION_THERMAL}[d["conn"]]
            hit = [q.SetLocalZoneConnection(conn) for q in fp.Pads() if q.GetNumber() == str(d["pad"])] or sys.exit("패드 없음: " + str(d))
        elif "track" in e:
            d = e["track"]
            for a, c in zip(d["pts"], d["pts"][1:]):
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(pt(a)); t.SetEnd(pt(c)); t.SetWidth(pcbnew.FromMM(d["width"]))
                t.SetLayer(b.GetLayerID(d["layer"])); t.SetNet(net(d["net"])); b.Add(t)
        elif "via" in e:
            d = e["via"]; v = pcbnew.PCB_VIA(b)
            v.SetPosition(pt(d["at"])); v.SetNet(net(d["net"])); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            # size·drill은 표준 비아가 안 들어가는 자리에만 준다(제작 한계는 DRC가 본다)
            v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(d["size"]) if "size" in d else ds.GetCurrentViaSize())
            v.SetDrill(pcbnew.FromMM(d["drill"]) if "drill" in d else ds.GetCurrentViaDrill()); b.Add(v)
        else:
            sys.exit("모르는 수정: " + str(e))
    # 새 배선이 다른 넷과 단락되면 SaveBoard가 그 덩어리에 붙은 비아의 넷을 바꿔 저장한다(확인 2026-12-21).
    # 출력에 shorting_items가 있으면 그 파일은 버리고 깨끗한 사본에서 다시 적용한다.
    pcbnew.SaveBoard(str(pcb), b)
    out = Path(work) / "drc.json"
    subprocess.run([str(KICAD_CLI), "pcb", "drc", "--refill-zones", "--save-board", "--format", "json", "--severity-all",
                    "-o", str(out), str(pcb)], capture_output=True)
    d = json.loads(out.read_text(encoding="utf-8"))
    show = lambda x: " | ".join(i["description"] + str(i["pos"]) for i in x["items"])
    bad = [v for v in d["violations"] if v["type"] in ("clearance", "shorting_items", "tracks_crossing", "hole_clearance",
                                                         "copper_edge_clearance", "courtyards_overlap", "solder_mask_bridge",
                                                         "track_dangling", "via_dangling")]
    print(json.dumps({"unconnected": [show(x) for x in d.get("unconnected_items", [])],
                      "copper": [v["type"] + ": " + show(v) for v in bad]}, ensure_ascii=False, indent=1))


def main(argv):
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    if len(argv) >= 2 and argv[0] == "setup" and "--fab" in argv and "--routing" in argv:
        cmd_setup(argv[1], opt("--fab"), opt("--routing"))
    elif len(argv) >= 2 and argv[0] == "route" and all(k in argv for k in ("--routing", "--work", "--stage")):
        cmd_route(argv[1], opt("--routing"), opt("--work"), int(opt("--stage")), int(opt("--passes", 30)), "--unlock" in argv,
                  set(opt("--fix", "").split(",")) - {""})
    elif len(argv) >= 3 and argv[0] == "edit" and "--work" in argv:
        cmd_edit(argv[1], argv[2], opt("--work"))
    elif len(argv) >= 2 and argv[0] == "status":
        s = status(pcbnew.LoadBoard(argv[1]))
        print(json.dumps(s, ensure_ascii=False))
        sys.exit(1 if s["inner_tracks"] else 0)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
