# Fusion 스크립트 템플릿 (section.py가 __STEP__, __AXIS__, __OFFSET__, __OUT__ 치환). 단면 = 단면 평면과 각 솔리드의 교선.
# 이름은 루트 바로 아래 컴포넌트(부품 ref: ENC1, BATTERY, PCB_MAIN …). LAND_(두께 0 면)는 뺀다.
import adsk.core, adsk.fusion, json
# __LIB:agent_doc__

STEP = r"__STEP__"
AXIS = "__AXIS__"          # y: XZ 평면(정면 단면), x: YZ 평면(측면 단면)
OFFSET = float("__OFFSET__")  # mm, 평면 위치
OUT = r"__OUT__"


def _top(occ, skip):
    """부품 ref = 래퍼를 지난 첫 컴포넌트 이름. skip = 건너뛸 래퍼 단계 수 (STEP 가져오기·조립 STEP 재가져오기로 겹친 래퍼)."""
    names = [n.split(":")[0] for n in occ.fullPathName.split("+")]
    return names[min(skip, len(names) - 1)]


def run(_context):
    app = adsk.core.Application.get()
    doc = new_agent_doc()
    try:
        design = doc.products.itemByProductType("DesignProductType")
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        root = design.rootComponent
        im = app.importManager
        if not im.importToTarget(im.createSTEPImportOptions(STEP), root):
            raise RuntimeError("STEP 가져오기 실패: " + STEP)
        P, V = adsk.core.Point3D.create, adsk.core.Vector3D.create
        if AXIS == "x":
            plane, pick = adsk.core.Plane.create(P(OFFSET / 10, 0, 0), V(1, 0, 0)), lambda p: [p.y * 10, p.z * 10]
        else:
            plane, pick = adsk.core.Plane.create(P(0, OFFSET / 10, 0), V(0, 1, 0)), lambda p: [p.x * 10, p.z * 10]
        tbm = adsk.fusion.TemporaryBRepManager.get()
        out = {}
        skip, comp = 0, root  # 자식이 하나뿐인 단계 = 가져온 STEP 전체를 감싼 래퍼 (겹칠 수 있음)
        while comp.occurrences.count == 1:
            skip, comp = skip + 1, comp.occurrences.item(0).component
        bodies = [(b, None) for b in root.bRepBodies] + \
                 [(b, o) for o in root.allOccurrences for b in o.bRepBodies]
        for body, occ in bodies:
            if not body.isSolid:
                continue
            comp = occ.component.name if occ else root.name
            if comp.startswith("LAND_"):
                continue
            name = _top(occ, skip) if occ else body.name
            try:  # 평면이 지나지 않는 바디는 InternalValidationError
                wire = tbm.planeIntersection(tbm.copy(body), plane)
            except RuntimeError:
                continue
            if not wire:
                continue
            for e in wire.edges:
                ev = e.evaluator
                ok, s, t = ev.getParameterExtents()
                ok2, pts = ev.getStrokes(s, t, 0.002)
                if ok and ok2 and len(pts) >= 2:
                    out.setdefault(name, {"comp": comp, "lines": []})["lines"].append([[round(v, 3) for v in pick(p)] for p in pts])
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(out, f)
        print("SECTION:%d" % len(out))
    finally:
        doc.close(False)
