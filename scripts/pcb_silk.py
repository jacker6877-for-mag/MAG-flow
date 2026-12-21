"""부품 번호 실크 정리 (pcb 에이전트). 구리·부품 자리는 건드리지 않는다.

사용: python scripts/pcb_silk.py <pcb> [--gap 0.15]     (KiCad 파이썬으로 다시 실행된다)
방식: 부품마다 번호 글자를 courtyard 둘레(위·아래·왼쪽·오른쪽, 0°/90°)의 후보 자리에 놓아 보고,
      패드·다른 부품 courtyard·실크 그림·이미 놓은 글자·보드 외곽과 겹치지 않는 첫 자리에 둔다.
      자리가 없으면 그 번호를 숨긴다(사용자 결정 2026-12-21). 큰 부품부터 놓는다.
출력: {"placed": N, "hidden": [...]} — 확인은 DRC의 silk_overlap·silk_over_copper·silk_edge_clearance 건수로 한다.
"""
import json, os, subprocess, sys

KP = r"C:\Program Files\KiCad\10.0\bin\python.exe"
try:
    import pcbnew
except ImportError:
    sys.exit(subprocess.call([KP, os.path.abspath(__file__)] + sys.argv[1:]))


def main():
    path = sys.argv[1]; gap = float(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else 0.15
    b = pcbnew.LoadBoard(path); G = pcbnew.FromMM(gap); mm = pcbnew.FromMM
    outline = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(outline, True)
    outline.Deflate(mm(0.3), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.01))  # 외곽에서 0.3 안쪽만
    fps = [f for f in b.GetFootprints() if f.GetLayer() == pcbnew.F_Cu]
    pads = [p for f in b.GetFootprints() for p in f.Pads() if p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.F_Mask)]
    silk = [g for f in fps for g in f.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() == "PCB_SHAPE"]
    silk += [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS]
    court = {f.GetReference(): f.GetCourtyard(pcbnew.F_CrtYd) for f in fps}
    cbox = {r: c.BBox() for r, c in court.items() if c.OutlineCount()}
    done = []  # 이미 놓은 글자 상자

    def free(box, me):
        big = pcbnew.BOX2I(box.GetPosition(), box.GetSize()); big.Inflate(G)
        pts = [pcbnew.VECTOR2I(x, y) for x in range(big.GetLeft(), big.GetRight() + 1, mm(0.2)) for y in range(big.GetTop(), big.GetBottom() + 1, mm(0.2))]
        pts += [pcbnew.VECTOR2I(big.GetRight(), big.GetBottom()), pcbnew.VECTOR2I(big.GetRight(), big.GetTop()), pcbnew.VECTOR2I(big.GetLeft(), big.GetBottom())]
        if not all(outline.Contains(p) for p in pts): return False
        if any(big.Intersects(d) for d in done): return False
        if any(p.GetBoundingBox().Intersects(big) and p.HitTest(big, False, 0) for p in pads): return False
        if any(g.GetBoundingBox().Intersects(big) and g.HitTest(big, False, 0) for g in silk): return False
        for r, bb in cbox.items():  # 다른 부품 몸체 아래에 글자를 두지 않는다 (자기 몸체 아래도)
            if bb.Intersects(big) and any(court[r].Contains(p) for p in pts): return False
        return True

    placed, hidden = 0, []
    for f in sorted(fps, key=lambda f: -(cbox[f.GetReference()].GetWidth() * cbox[f.GetReference()].GetHeight()) if f.GetReference() in cbox else 0):
        t = f.Reference(); r = f.GetReference()
        if t.GetLayer() != pcbnew.F_SilkS: continue
        if r not in cbox: t.SetVisible(False); hidden.append(r); continue  # courtyard 없는 것(고정 구멍 등)은 둘 자리 기준이 없다
        bb = cbox[r]; cx, cy = bb.GetCenter().x, bb.GetCenter().y; ok = False
        t.SetVisible(True); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); t.SetKeepUpright(True)
        for ang in (0, 90):
            t.SetTextAngleDegrees(ang); t.SetPosition(pcbnew.VECTOR2I(cx, cy)); tb = t.GetBoundingBox(); w, h = tb.GetWidth(), tb.GetHeight()
            ys, xs = bb.GetTop() - h // 2 - G, bb.GetRight() + w // 2 + G
            cand = [(cx + s, y) for y in (ys, bb.GetBottom() + h // 2 + G) for s in (0, -w // 3, w // 3, -w // 2, w // 2)]
            cand += [(x, cy + s) for x in (xs, bb.GetLeft() - w // 2 - G) for s in (0, -h // 3, h // 3, -h // 2, h // 2)]
            for x, y in cand:
                t.SetPosition(pcbnew.VECTOR2I(int(x), int(y))); tb = t.GetBoundingBox()
                if free(tb, r): done.append(tb); ok = True; break
            if ok: break
        if ok: placed += 1
        else: t.SetVisible(False); hidden.append(r)
    b.Save(path)
    print(json.dumps({"placed": placed, "hidden": sorted(hidden)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
