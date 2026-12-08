# Fusion 스크립트 템플릿 (make_part.py가 __DIMS_JSON__, __LAND_JSON__, __MODEL__, __STEP__ 치환). 단위: dims mm → Fusion cm.
# 원본 STEP(__MODEL__)이 있으면 가져와 랜드 패턴 원점으로 옮기고, 없으면 dims body로 만든다(openings는 뺀다).
# 어느 쪽이든 PCB 접촉면(z=0)에 랜드 패턴 스케치 LAND_<mpn>(패드·드릴·구멍·실크)를 넣는다 (2026-12-08 사용자 결정: 스케치).
# Fusion STEP 내보내기는 스케치를 빼므로(2026-12-08 실측) 같은 모양을 두께 0 면(패치)으로 컴포넌트 LAND_<mpn>에도 넣는다 (사용자 결정).
import adsk.core, adsk.fusion, json
# __LIB:agent_doc__

DIMS = json.loads(r'''__DIMS_JSON__''')
LAND = json.loads(r'''__LAND_JSON__''')
MODEL = r"__MODEL__"
STEP = r"__STEP__"


def _body(tbm, P):
    body = None
    for it in DIMS["body"]:
        if "box" in it:
            b = it["box"]
            (x0, x1), (y0, y1), (z0, z1) = b["x"], b["y"], b["z"]
            box = adsk.core.OrientedBoundingBox3D.create(
                P((x0 + x1) / 20, (y0 + y1) / 20, (z0 + z1) / 20), adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0),
                (x1 - x0) / 10, (y1 - y0) / 10, (z1 - z0) / 10)
            piece = tbm.createBox(box)
        else:
            c = it["cyl"]
            z0, z1 = c["z"]
            piece = tbm.createCylinderOrCone(P(c["x"] / 10, c["y"] / 10, z0 / 10), c["r"] / 10, P(c["x"] / 10, c["y"] / 10, z1 / 10), c["r"] / 10)
        if body is None:
            body = piece
        elif not tbm.booleanOperation(body, piece, adsk.fusion.BooleanTypes.UnionBooleanType):
            raise RuntimeError("body 합치기 실패")
    zs = [z for it in DIMS["body"] for z in (it.get("box") or it.get("cyl"))["z"]]
    for o in DIMS.get("openings") or []:  # 부품 안 빈 관통 구멍 (링 엔코더 가운데 등): 3D에서도 비운다
        hole = tbm.createCylinderOrCone(P(o["x"] / 10, o["y"] / 10, (min(zs) - 1) / 10), o["dia"] / 20,
                                        P(o["x"] / 10, o["y"] / 10, (max(zs) + 1) / 10), o["dia"] / 20)
        if not tbm.booleanOperation(body, hole, adsk.fusion.BooleanTypes.DifferenceBooleanType):
            raise RuntimeError("opening 빼기 실패")
    return body


def _sketch(root):
    P = adsk.core.Point3D.create
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.name = "LAND_" + DIMS["mpn"]
    c = sk.sketchCurves
    for kind in ("pads", "drill", "holes", "silk"):
        g = LAND[kind]
        for x1, y1, x2, y2 in g["lines"]:
            c.sketchLines.addByTwoPoints(P(x1 / 10, y1 / 10, 0), P(x2 / 10, y2 / 10, 0))
        for x1, y1, xm, ym, x2, y2 in g["arcs"]:
            c.sketchArcs.addByThreePoints(P(x1 / 10, y1 / 10, 0), P(xm / 10, ym / 10, 0), P(x2 / 10, y2 / 10, 0))
        for x, y, r in g["circles"]:
            c.sketchCircles.addByCenterRadius(P(x / 10, y / 10, 0), r / 10)
    return sk


def _faces(root):
    """랜드 패턴(패드·드릴·구멍 + 실크 띠)을 두께 0 면으로: 컴포넌트 LAND_<mpn>. 부품 bbox 측정에는 넣지 않는다."""
    P = adsk.core.Point3D.create
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = "LAND_" + DIMS["mpn"]
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = "LANDFACE_" + DIMS["mpn"]
    c = sk.sketchCurves
    sk.isComputeDeferred = True
    for kind in ("pads", "drill", "holes"):
        g = LAND[kind]
        for x1, y1, x2, y2 in g["lines"]:
            c.sketchLines.addByTwoPoints(P(x1 / 10, y1 / 10, 0), P(x2 / 10, y2 / 10, 0))
        for x1, y1, xm, ym, x2, y2 in g["arcs"]:
            c.sketchArcs.addByThreePoints(P(x1 / 10, y1 / 10, 0), P(xm / 10, ym / 10, 0), P(x2 / 10, y2 / 10, 0))
        for x, y, r in g["circles"]:
            c.sketchCircles.addByCenterRadius(P(x / 10, y / 10, 0), r / 10)
    for q in LAND.get("silk_area") or []:
        for i in range(4):
            (x1, y1), (x2, y2) = q[i], q[(i + 1) % 4]
            c.sketchLines.addByTwoPoints(P(x1 / 10, y1 / 10, 0), P(x2 / 10, y2 / 10, 0))
    sk.isComputeDeferred = False
    pf = comp.features.patchFeatures
    for i in range(sk.profiles.count):
        pf.add(pf.createInput(sk.profiles.item(i), adsk.fusion.FeatureOperations.NewBodyFeatureOperation))
    return comp


def run(_context):
    doc = new_agent_doc()
    try:
        design = doc.products.itemByProductType("DesignProductType")
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        root = design.rootComponent
        if MODEL:
            occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            occ.component.name = "PART_" + DIMS["mpn"]
            im = adsk.core.Application.get().importManager
            if not im.importToTarget(im.createSTEPImportOptions(MODEL), occ.component):
                raise RuntimeError("원본 STEP 가져오기 실패: " + MODEL)
            dx, dy = DIMS.get("origin_shift") or [0, 0]  # 원본 원점 → 랜드 패턴 원점
            m = adsk.core.Matrix3D.create()
            m.translation = adsk.core.Vector3D.create(dx / 10, dy / 10, 0)
            occ.transform2 = m
            bodies = [b for o in [occ] + list(occ.component.allOccurrences) for b in
                      (occ.bRepBodies if o is occ else o.createForAssemblyContext(occ).bRepBodies)]
        else:
            tbm = adsk.fusion.TemporaryBRepManager.get()
            occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            occ.component.name = "PART_" + DIMS["mpn"]
            occ.component.bRepBodies.add(_body(tbm, adsk.core.Point3D.create))
            bodies = [occ.bRepBodies.item(i) for i in range(occ.bRepBodies.count)]
        _sketch(root)
        _faces(root)
        em = design.exportManager
        if not em.execute(em.createSTEPExportOptions(STEP, root)):
            raise RuntimeError("STEP 내보내기 실패: " + STEP)
        # boundingBox는 면마다 0.01mm 여유가 붙어 부정확 → 세계 축 정렬 최소 상자로 정확히 잰다 (바디 전체 합집합)
        mm = adsk.core.Application.get().measureManager
        lo, hi = [1e9] * 3, [-1e9] * 3
        for b in bodies:
            ob = mm.getOrientedBoundingBox(b, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0))
            c, half = ob.centerPoint, [ob.length / 2, ob.width / 2, ob.height / 2]
            for i, v in enumerate((c.x, c.y, c.z)):
                lo[i], hi[i] = min(lo[i], (v - half[i]) * 10), max(hi[i], (v + half[i]) * 10)
        print("BBOX:" + json.dumps([lo, hi]))
    finally:
        doc.close(False)
