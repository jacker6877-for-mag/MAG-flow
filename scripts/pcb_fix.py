"""배선 뒤 보조 도구 (pcb 에이전트). GND 리턴 비아(PCB-E07)·스티칭(PCB-E08)·외층 Pour(PCB-E51), 구역 읽기, 서멀·막다른 배선 정리.

  python scripts/pcb_fix.py scan   <pcb> <층> <x0> <y0> <x1> <y1>      상자를 지나는 배선(끝점이 밖이어도)·비아·패드를 좌표와 함께 낸다. 손배선 전에 읽는다
  python scripts/pcb_fix.py retvia <pcb> <routing.yaml> [--avoid REF,…]  중요 넷(USB·Clock·Analog) 비아 1.0 안에 GND 비아가 없으면 옆에 놓는다
  python scripts/pcb_fix.py stitch <pcb> [--pitch 4] [--avoid REF,…]     격자점 2.5 안에 GND 비아가 없으면 가까운 빈자리에 놓는다
  python scripts/pcb_fix.py pour   <pcb> [--clearance 0.3]               F.Cu·B.Cu에 GND Pour(섬 제거)를 만든다. 이미 있으면 그대로 둔다
  python scripts/pcb_fix.py solid  <pcb> REF.PAD …                       그 패드의 Zone 연결을 통째로 바꾼다(DRC starved_thermal: 서멀 스포크가 1개뿐인 패드)
  python scripts/pcb_fix.py prune  <pcb> --work <폴더>                    DRC가 track_dangling으로 낸 배선을 하나씩 지워 보고 미연결·간격 위반이 없을 때만 받아들인다
  python scripts/pcb_fix.py selftest

--avoid : 밑에 비아를 두지 않을 부품 번호 머리글자(모듈·마이크·커넥터 등). 스위치·엔코더 밑은 패드 간격만 지키면 된다.
비아는 다른 넷 구리와 0.2 이상, 패드와 0.3 이상, 다른 비아와 중심 0.9 이상, 외곽과 0.5 이상 떨어진 자리에만 놓는다.
단락이 나면 KiCad가 저장할 때 비아 넷을 바꾸므로(pcb_route.py edit 주석) 넣기 전에 기하로 거르고, 저장 뒤 넷을 다시 읽어 확인한다.
보드를 쓰는 명령이다. 사본에서 먼저 돌리고, 넣은 뒤 `pcb_route.py edit <pcb> <빈 목록 json>`으로 Zone 채우기와 DRC를 돌린다. 백업은 부르는 쪽이 한다.
prune 주의: 끝이 떠 있어도 가운데에 T로 물린 연결을 나르는 배선은 남긴다. KiCad 10 파이썬은 Remove·BuildConnectivity 뒤 연결 검사를 부를 수 없어
           (GetTracks·GetConnectivity가 SwigPyObject를 돌려줌, 2026-12-21) 검증된 edit 명령을 반복한다. 하나에 약 20초.
shortcut: 패드는 회전을 무시한 경계 상자로 본다(보수적). 자리가 모자라면 실제 패드 모양으로 바꾼다.
"""
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

KICAD_PY = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")
try:
    import pcbnew
except ImportError:  # 일반 파이썬으로 불렸으면 KiCad에 딸린 파이썬으로 다시 실행
    if Path(sys.executable).resolve() == KICAD_PY.resolve() or not KICAD_PY.exists():
        sys.exit("pcbnew를 불러올 수 없음: KiCad 10 파이썬이 필요하다 (" + str(KICAD_PY) + ")")
    sys.exit(subprocess.run([str(KICAD_PY), __file__, *sys.argv[1:]]).returncode)

MM, FM = pcbnew.ToMM, pcbnew.FromMM
VIA_R, COPPER_GAP, PAD_GAP, VIA_PITCH, EDGE_GAP = 0.3, 0.2, 0.3, 0.9, 0.5


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def box_dist(px, py, x0, y0, x1, y1):
    return math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1))


class Board:
    def __init__(self, path, avoid=()):
        self.b = b = pcbnew.LoadBoard(path)
        self.tracks = [(MM(t.GetStart().x), MM(t.GetStart().y), MM(t.GetEnd().x), MM(t.GetEnd().y), MM(t.GetWidth()) / 2)
                       for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() != "GND"]
        self.vias = [(MM(t.GetPosition().x), MM(t.GetPosition().y), t.GetNetname()) for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
        self.pads, self.keep = [], []
        for fp in b.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                self.pads.append((MM(bb.GetLeft()), MM(bb.GetTop()), MM(bb.GetRight()), MM(bb.GetBottom())))
            if avoid and fp.GetReference().startswith(tuple(avoid)):
                bb = fp.GetBoundingBox(False)
                self.keep.append((MM(bb.GetLeft()), MM(bb.GetTop()), MM(bb.GetRight()), MM(bb.GetBottom())))
        ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False); self.outline = ps
        o = ps.Outline(0)
        self.edge = [(MM(o.CPoint(i).x), MM(o.CPoint(i).y)) for i in range(o.PointCount())]
        self.added = []

    def free(self, x, y):
        if not self.outline.Contains(pcbnew.VECTOR2I(FM(x), FM(y))): return False
        n = len(self.edge)
        if any(seg_dist(x, y, *self.edge[i], *self.edge[(i + 1) % n]) < VIA_R + EDGE_GAP for i in range(n)): return False
        if any(seg_dist(x, y, ax, ay, bx, by) - h < VIA_R + COPPER_GAP for ax, ay, bx, by, h in self.tracks): return False
        if any(box_dist(x, y, *p) < VIA_R + PAD_GAP for p in self.pads): return False
        if any(box_dist(x, y, *k) == 0 for k in self.keep): return False
        return all(math.hypot(x - vx, y - vy) >= VIA_PITCH for vx, vy, _ in self.vias)

    def add(self, x, y):
        b = self.b; ds = b.GetDesignSettings(); v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y))); v.SetNet(b.FindNet("GND")); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, ds.GetCurrentViaSize()); v.SetDrill(ds.GetCurrentViaDrill()); b.Add(v)
        self.vias.append((x, y, "GND")); self.added.append((round(x, 3), round(y, 3)))

    def gnd_near(self, x, y):
        return min((math.hypot(x - vx, y - vy) for vx, vy, n in self.vias if n == "GND"), default=99)

    def around(self, x, y, radii, steps=24):
        for r in radii:
            for k in range(steps):
                a = 2 * math.pi * k / steps; cx, cy = x + r * math.cos(a), y + r * math.sin(a)
                if self.free(cx, cy): return cx, cy

    def save(self, path):
        pcbnew.SaveBoard(path, self.b)
        chk = {(round(MM(t.GetPosition().x), 3), round(MM(t.GetPosition().y), 3)): t.GetNetname()
               for t in pcbnew.LoadBoard(path).GetTracks() if t.GetClass() == "PCB_VIA"}
        bad = [p for p in self.added if chk.get(p) != "GND"]
        if bad: sys.exit(f"넣은 비아의 넷이 GND가 아님(단락): {bad} — 이 파일은 버린다")


def retvia(path, routing, avoid=()):
    import yaml
    rt = yaml.safe_load(open(routing, encoding="utf-8")); B = Board(path, avoid)
    crit = {n for c in rt["classes"] if c["name"] in ("USB", "Clock", "Analog") for n in c["nets"]}
    todo = [(x, y, n) for x, y, n in B.vias if n in crit and B.gnd_near(x, y) > 1.0]
    left = []
    for x, y, n in todo:
        if B.gnd_near(x, y) <= 1.0: continue          # 방금 넣은 비아가 이웃 비아도 덮었다
        c = B.around(x, y, (0.92, 0.98))             # 1.0 밖에 놓으면 목표를 못 채우고 비아만 는다
        if c: B.add(*c)
        if B.gnd_near(x, y) > 1.0: left.append((n, round(x, 2), round(y, 2), round(B.gnd_near(x, y), 2)))
    B.save(path); print(f"리턴 비아 대상 {len(todo)}, 추가 {len(B.added)}, 1.0 밖에 남음 {len(left)}: {left}")


def stitch(path, pitch=4.0, avoid=()):
    B = Board(path, avoid); xs = [p[0] for p in B.edge]; ys = [p[1] for p in B.edge]; miss = 0
    y = min(ys) + pitch / 2
    while y < max(ys):
        x = min(xs) + pitch / 2
        while x < max(xs):
            if B.outline.Contains(pcbnew.VECTOR2I(FM(x), FM(y))) and B.gnd_near(x, y) > 2.5:
                c = (x, y) if B.free(x, y) else B.around(x, y, (0.5, 1.0, 1.5, 2.0))
                if c: B.add(*c)
                else: miss += 1
            x += pitch
        y += pitch
    B.save(path); print(f"스티칭 비아 추가 {len(B.added)}, 자리 없음 {miss}, GND 비아 합계 {sum(n == 'GND' for *_, n in B.vias)}")


def pour(path, clearance=0.3):
    b = pcbnew.LoadBoard(path); gnd = b.FindNet("GND")
    ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False); ol = ps.Outline(0)
    have = {z.GetLayer() for z in b.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()}; made = []
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if layer in have: continue
        z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNetCode(gnd.GetNetCode())
        z.SetLocalClearance(FM(clearance)); z.SetMinThickness(FM(0.25))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # 비아로 묶이지 않는 섬은 없앤다 (PCB-E51)
        o = z.Outline(); o.NewOutline()
        for i in range(ol.PointCount()): o.Append(ol.CPoint(i))
        b.Add(z); made.append(b.GetLayerName(layer))
    pcbnew.SaveBoard(path, b); print("GND Pour 추가:", made, "(채우기는 DRC --refill-zones에서)")


def scan(path, layer, x0, y0, x1, y1):
    b = pcbnew.LoadBoard(path)
    hit = lambda sx, sy, ex, ey: any(x0 <= sx + (ex - sx) * i / 300 <= x1 and y0 <= sy + (ey - sy) * i / 300 <= y1 for i in range(301))
    for t in b.GetTracks():
        s, e = t.GetStart(), t.GetEnd()
        if t.GetClass() == "PCB_VIA":
            if hit(MM(s.x), MM(s.y), MM(s.x), MM(s.y)): print(f"VIA {t.GetNetname():26s} ({MM(s.x):.3f},{MM(s.y):.3f})")
        elif t.GetLayerName() == layer and hit(MM(s.x), MM(s.y), MM(e.x), MM(e.y)) and MM(t.GetLength()) > 0.2:
            print(f"TRK {t.GetNetname():26s} ({MM(s.x):.3f},{MM(s.y):.3f})-({MM(e.x):.3f},{MM(e.y):.3f}) w{MM(t.GetWidth()):.2f}")
    for fp in b.GetFootprints():
        for p in fp.Pads():
            c, bb = p.GetPosition(), p.GetBoundingBox()
            if hit(MM(c.x), MM(c.y), MM(c.x), MM(c.y)) and (p.HasHole() or p.GetLayerName() == layer):
                print(f"PAD {fp.GetReference()}.{p.GetNumber():3s} {p.GetNetname():22s} ({MM(c.x):.3f},{MM(c.y):.3f}) {MM(bb.GetWidth()):.2f}x{MM(bb.GetHeight()):.2f}{' TH' if p.HasHole() else ''}")


def solid(path, names):
    b = pcbnew.LoadBoard(path); done = []
    for name in names:
        ref, num = name.split(".")
        for p in b.FindFootprintByReference(ref).Pads():
            if p.GetNumber() == num:
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL); done.append(name)
    pcbnew.SaveBoard(path, b); print("통째 연결:", sorted(set(done)))


def prune(path, work):
    pcb, work = Path(path), Path(work)
    def edit(js):
        (work / "stub.json").write_text(json.dumps(js), encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(__file__).with_name("pcb_route.py")), "edit", str(pcb), str(work / "stub.json"), "--work", str(work)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        o = r.stdout[r.stdout.index("{"):]; return json.loads(o[:o.rindex("}") + 1])
    bad = lambda r: r["unconnected"] or [c for c in r["copper"] if not c.startswith("courtyards_overlap")]   # 코트야드 겹침은 배선과 무관하게 있을 수 있다
    tried, gone, kept = set(), [], []
    if bad(edit([])): sys.exit("시작 상태에 미연결·간격 위반이 있음: 먼저 고친다")
    while True:
        b = pcbnew.LoadBoard(str(pcb))
        tr = [(t.GetNetname(), b.GetLayerName(t.GetLayer()), MM(t.GetStart().x), MM(t.GetStart().y), MM(t.GetEnd().x), MM(t.GetEnd().y), MM(t.GetLength()))
              for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]
        pick = None
        for v in json.loads((work / "drc.json").read_text(encoding="utf-8"))["violations"]:
            m = v["type"] == "track_dangling" and re.match(r".*\[(.+)\] on (\S+), \S+ ([\d.e+-]+) mm", v["items"][0]["description"])
            if not m or m.group(1) == "GND": continue          # GND는 Pour로 이어질 수 있다
            pick = next((k[:6] for k in tr if k[0] == m.group(1) and k[1] == m.group(2) and abs(k[6] - float(m.group(3))) < 1e-3 and k[:6] not in tried), None)
            if pick: break
        if not pick: break
        tried.add(pick); n, l, x0, y0, x1, y1 = pick
        shutil.copy(pcb, work / "stub_before.kicad_pcb")
        box = [min(x0, x1) - 0.005, min(y0, y1) - 0.005, max(x0, x1) + 0.005, max(y0, y1) + 0.005]
        # del은 상자 안의 그 넷 비아도 지운다 → 토막 끝의 비아는 다시 놓는다(안 그러면 "연결을 나른다"로 잘못 남는다)
        back = [{"via": {"net": n, "at": [MM(t.GetPosition().x), MM(t.GetPosition().y)]}} for t in b.GetTracks() if t.GetClass() == "PCB_VIA"
                and t.GetNetname() == n and box[0] <= MM(t.GetPosition().x) <= box[2] and box[1] <= MM(t.GetPosition().y) <= box[3]]
        if bad(edit([{"del": {"net": n, "layer": l, "box": box}}] + back)):
            shutil.copy(work / "stub_before.kicad_pcb", pcb); edit([]); kept.append(pick)
        else: gone.append(pick)
    print(json.dumps({"removed": gone, "kept_carries_connection": kept}, ensure_ascii=False, indent=1))


def selftest():
    assert abs(seg_dist(0, 1, -1, 0, 1, 0) - 1) < 1e-9 and abs(seg_dist(3, 0, -1, 0, 1, 0) - 2) < 1e-9
    assert box_dist(0.5, 0.5, 0, 0, 1, 1) == 0 and abs(box_dist(2, 2, 0, 0, 1, 1) - math.sqrt(2)) < 1e-9
    print("selftest ok")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    avoid = [r for r in (opt("--avoid") or "").split(",") if r]
    if a[:1] == ["scan"] and len(a) == 7: scan(a[1], a[2], *map(float, a[3:7]))
    elif a[:1] == ["retvia"] and len(a) >= 3: retvia(a[1], a[2], avoid)
    elif a[:1] == ["stitch"] and len(a) >= 2: stitch(a[1], float(opt("--pitch", 4)), avoid)
    elif a[:1] == ["pour"] and len(a) >= 2: pour(a[1], float(opt("--clearance", 0.3)))
    elif a[:1] == ["solid"] and len(a) > 2: solid(a[1], a[2:])
    elif a[:1] == ["prune"] and "--work" in a: prune(a[1], opt("--work"))
    elif a[:1] == ["selftest"]: selftest()
    else: sys.exit(__doc__)
