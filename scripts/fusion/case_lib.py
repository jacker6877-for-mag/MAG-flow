"""Fusion 스크립트에 인라인되는 조각 (`# __LIB:case_lib__`). scripts/case_features.py 항목을 케이스 컴포넌트에 적용한다.
전제: 직접 모델링(DirectDesignType) 문서. 벽은 셸이 아니라 돌출로 만든 본체를 comp에 넣어 둔 상태. 단위 mm → Fusion cm.
"""
import adsk.core, adsk.fusion


def _cut(comp, tool):
    """tool(임시 BRep)을 comp 본체에서 뺀다."""
    body = comp.bRepBodies.add(tool)
    ins = comp.features.combineFeatures.createInput(comp.bRepBodies.item(0), adsk.core.ObjectCollection.createWithArray([body]))
    ins.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
    comp.features.combineFeatures.add(ins)


def _join(comp, tool):
    body = comp.bRepBodies.add(tool)
    ins = comp.features.combineFeatures.createInput(comp.bRepBodies.item(0), adsk.core.ObjectCollection.createWithArray([body]))
    ins.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
    comp.features.combineFeatures.add(ins)


def _tbox(x0, y0, z0, x1, y1, z1):
    P = adsk.core.Point3D.create
    V = adsk.core.Vector3D.create
    box = adsk.core.OrientedBoundingBox3D.create(P((x0 + x1) / 20, (y0 + y1) / 20, (z0 + z1) / 20), V(1, 0, 0), V(0, 1, 0),
                                                 (x1 - x0) / 10, (y1 - y0) / 10, (z1 - z0) / 10)
    return adsk.fusion.TemporaryBRepManager.get().createBox(box)


def _tcyl(x, y, z0, z1, d):
    P = adsk.core.Point3D.create
    return adsk.fusion.TemporaryBRepManager.get().createCylinderOrCone(P(x / 10, y / 10, z0 / 10), d / 20, P(x / 10, y / 10, z1 / 10), d / 20)


def _rib(comp, f):
    z0, z1 = f["z"]
    pl = comp.constructionPlanes.createInput()
    pl.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(z0 / 10))
    sk = comp.sketches.add(comp.constructionPlanes.add(pl))
    sk.name = "CASE_rib"
    P = adsk.core.Point3D.create
    for pts in (f["outer"], f["inner"]):
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            sk.sketchCurves.sketchLines.addByTwoPoints(P(p[0] / 10, p[1] / 10, 0), P(q[0] / 10, q[1] / 10, 0))
    ring = [pr for pr in sk.profiles if pr.profileLoops.count == 2]  # 링 = 바깥·안쪽 두 루프를 가진 유일한 프로파일
    if len(ring) != 1:
        raise RuntimeError("리브 링 프로파일이 정확히 1개가 아님: %d" % len(ring))
    ext = comp.features.extrudeFeatures
    ins = ext.createInput(ring[0], adsk.fusion.FeatureOperations.JoinFeatureOperation)
    ins.setDistanceExtent(False, adsk.core.ValueInput.createByReal((z1 - z0) / 10))
    ext.add(ins)


def apply_features(comp, features, floor_z, wall=1.0):
    """features: scripts/case_features.case_features 결과(케이스 좌표 mm). 적용 순서는 목록 순서와 무관하게
    boss → pcb_rib → opening → pocket (컷을 마지막에).
    floor_z: 케이스 바닥 윗면 z. 보스는 floor_z부터 PCB 윗면(boss.z_top)까지 PCB 홀을 지나고, 십자 리브(rest_r·rest_w)가 PCB 아래면(rest_z)을 받친다.
    wall: 케이스 벽 두께 (기본 1.0, MECH-S04). 개구부 컷 깊이 = (외곽에서 벽 안쪽면까지 opening.depth) + wall + 1.0.
    boss: 원기둥 합치기 + Ø hole 구멍 컷. pcb_rib: 외곽 오프셋 링을 [z0,z1]에 돌출. pocket: 상자 컷."""
    order = {"boss": 0, "pcb_rib": 1, "opening": 2, "pocket": 3}
    for f in sorted(features, key=lambda f: order[f["kind"]]):
        k = f["kind"]
        if k == "boss":
            _join(comp, _tcyl(f["x"], f["y"], floor_z, f["z_top"], f["od"]))
            if f.get("rest_z"):  # MECH-S19 옆면 거치 리브 4개 (PCB 아래면까지)
                r, w = f["rest_r"], f["rest_w"]
                _join(comp, _tbox(f["x"] - r, f["y"] - w / 2, floor_z, f["x"] + r, f["y"] + w / 2, f["rest_z"]))
                _join(comp, _tbox(f["x"] - w / 2, f["y"] - r, floor_z, f["x"] + w / 2, f["y"] + r, f["rest_z"]))
            _cut(comp, _tcyl(f["x"], f["y"], floor_z, f["z_top"], f["hole"]))
        elif k == "opening":
            u0, v0, u1, v1 = f["rect"]
            a = f["at"]
            reach = f["depth"] + wall + 1.0  # shortcut: +1.0 여유는 벽 바깥면 위치를 몰라서 둔 값, 벽 바깥면 z/좌표를 받으면 제거
            fc = f["face"]
            if fc == "+x":
                _cut(comp, _tbox(a, u0, v0, a + reach, u1, v1))
            elif fc == "-x":
                _cut(comp, _tbox(a - reach, u0, v0, a, u1, v1))
            elif fc == "+y":
                _cut(comp, _tbox(u0, a, v0, u1, a + reach, v1))
            elif fc == "-y":
                _cut(comp, _tbox(u0, a - reach, v0, u1, a, v1))
            else:
                _cut(comp, _tbox(u0, v0, a, u1, v1, a + wall + 1.0))  # shortcut: top 벽은 부품 윗면 바로 위에 있다고 가정
        elif k == "pcb_rib":
            _rib(comp, f)
        elif k == "pocket":
            (x0, y0, z0), (x1, y1, z1) = f["box"]
            _cut(comp, _tbox(x0, y0, z0, x1, y1, z1))
