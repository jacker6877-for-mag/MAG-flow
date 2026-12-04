# Fusion 스크립트 템플릿 (make_part.py가 __DIMS_JSON__, __STEP__ 치환). 단위: dims mm → Fusion cm.
import adsk.core, adsk.fusion, json
# __LIB:agent_doc__

DIMS = json.loads(r'''__DIMS_JSON__''')
STEP = r"__STEP__"


def run(_context):
    doc = new_agent_doc()
    design = doc.products.itemByProductType("DesignProductType")
    design.designType = adsk.fusion.DesignTypes.DirectDesignType
    tbm = adsk.fusion.TemporaryBRepManager.get()
    P = adsk.core.Point3D.create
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
    occ = design.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = "PART_" + DIMS["mpn"]
    occ.component.bRepBodies.add(body)
    bb = design.rootComponent.boundingBox
    em = design.exportManager
    if not em.execute(em.createSTEPExportOptions(STEP, design.rootComponent)):
        raise RuntimeError("STEP 내보내기 실패: " + STEP)
    lo, hi = bb.minPoint, bb.maxPoint
    print("BBOX:" + json.dumps([[lo.x * 10, lo.y * 10, lo.z * 10], [hi.x * 10, hi.y * 10, hi.z * 10]]))
    doc.close(False)
