# 시험 전용: 합성 형상(겹친 CASE_A·PART_X, 0.1mm 틈 CASE_B·CASE_C)을 만들고 mech_measure를 그대로 호출한다. 운영 코드 아님.
import adsk.core, adsk.fusion, json
# __LIB:agent_doc__
# __LIB:mech_measure__


def box(tbm, x, y, z):
    P = adsk.core.Point3D.create
    return tbm.createBox(adsk.core.OrientedBoundingBox3D.create(
        P((x[0] + x[1]) / 20, (y[0] + y[1]) / 20, (z[0] + z[1]) / 20), adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0),
        (x[1] - x[0]) / 10, (y[1] - y[0]) / 10, (z[1] - z[0]) / 10))


def run(_context):
    doc = new_agent_doc()
    try:
        design = doc.products.itemByProductType("DesignProductType")
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        tbm = adsk.fusion.TemporaryBRepManager.get()
        for name, x, y, z in (("CASE_A", (0, 10), (0, 10), (0, 10)), ("PART_X", (5, 15), (0, 10), (0, 10)),
                              ("CASE_B", (20, 30), (0, 10), (0, 0.8)), ("CASE_C", (30.1, 40), (0, 10), (0, 0.8))):
            occ = design.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            occ.component.name = name
            occ.component.bRepBodies.add(box(tbm, x, y, z))
        print("MEASURE:" + json.dumps(measure(design)))
    finally:
        doc.close(False)
