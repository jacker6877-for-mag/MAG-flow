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
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = "CASE_rib"
    P = adsk.core.Point3D.create
    for pts in (f["outer"], f["inner"]):
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            sk.sketchCurves.sketchLines.addByTwoPoints(P(p[0] / 10, p[1] / 10, 0), P(q[0] / 10, q[1] / 10, 0))
    ring = [pr for pr in sk.profiles if pr.profileLoops.count == 2]
    ext = comp.features.extrudeFeatures
    ins = ext.createInput(ring[0], adsk.fusion.FeatureOperations.JoinFeatureOperation)
    ins.setDistanceExtent(False, adsk.core.ValueInput.createByReal((z1 - z0) / 10))
    ext.add(ins)


def apply_features(comp, features):
    """boss: 원기둥 합치기 + Ø hole 구멍 컷. opening: 벽 관통 컷(face ±x/±y는 at 좌표 ±2mm, top은 at 위 5mm). pcb_rib: 외곽 오프셋 링 돌출. pocket: 상자 컷."""
    for f in features:
        k = f["kind"]
        if k == "boss":
            z0, z1 = f["z"]
            _join(comp, _tcyl(f["x"], f["y"], z0, z1, f["od"]))
            _cut(comp, _tcyl(f["x"], f["y"], z0, z1, f["hole"]))
        elif k == "opening":
            u0, v0, u1, v1 = f["rect"]
            a = f["at"]
            fc = f["face"]
            if fc in ("+x", "-x"):
                _cut(comp, _tbox(a - 2, u0, v0, a + 2, u1, v1))
            elif fc in ("+y", "-y"):
                _cut(comp, _tbox(u0, a - 2, v0, u1, a + 2, v1))
            else:
                _cut(comp, _tbox(u0, v0, a, u1, v1, a + 5))
        elif k == "pcb_rib":
            _rib(comp, f)
        elif k == "pocket":
            (x0, y0, z0), (x1, y1, z1) = f["box"]
            _cut(comp, _tbox(x0, y0, z0, x1, y1, z1))
