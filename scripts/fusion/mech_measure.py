# Fusion 스크립트 템플릿: 조립체 측정 → "MEASURE:<json>" 한 줄 출력 (단위 mm, 부피 mm³; Fusion 내부는 cm).
# __STEPS_JSON__ 이 [{"name","step"}...] 이면 새 에이전트 문서에 STEP을 import하고(끝나면 닫음, 저장 안 함),
# 빈 목록 "[]" 이면 지금 열린 문서를 그대로 측정한다.
# 컴포넌트 이름 접두: CASE_ PCB_ PART_ MOVE_ BOLT_M<d>x<l>_<규격>.
import adsk.core, adsk.fusion, json, math
# __LIB:agent_doc__

STEPS = json.loads(r'''__STEPS_JSON__''')
NEAR_MM = 1.0        # 바운딩 박스 간격이 이 이하인 쌍만 measureMinimumDistance
MAX_PTS = 200        # 벽 두께 표본점: 몸체당 상한 (면 수가 많으면 면을 건너뛰며 중심 1점씩)
IN_CM = 0.001        # 광선 시작점을 면 안쪽으로 0.01mm 밀어 시작 면을 다시 맞히지 않게 한다


def mm(v):
    return [round(c * 10, 4) for c in v]


def comp_of(ent):
    """최상위 occurrence의 컴포넌트 이름 (STEP 안 하위 컴포넌트도 가져온 이름 접두를 따른다)."""
    occ = ent.assemblyContext
    if occ is None:
        return ent.parentComponent.name
    while occ.assemblyContext is not None:
        occ = occ.assemblyContext
    return occ.component.name


def box_gap_mm(b1, b2):
    d = 0.0
    for lo1, hi1, lo2, hi2 in ((b1.minPoint.x, b1.maxPoint.x, b2.minPoint.x, b2.maxPoint.x),
                               (b1.minPoint.y, b1.maxPoint.y, b2.minPoint.y, b2.maxPoint.y),
                               (b1.minPoint.z, b1.maxPoint.z, b2.minPoint.z, b2.maxPoint.z)):
        d += max(0.0, lo2 - hi1, lo1 - hi2) ** 2
    return math.sqrt(d) * 10


def wall_samples(body):
    faces = [body.faces.item(i) for i in range(body.faces.count)]
    if len(faces) > MAX_PTS:
        faces = faces[::math.ceil(len(faces) / MAX_PTS)]
    k = max(1, int(math.sqrt(MAX_PTS // max(1, len(faces)))))
    pts = []
    for f in faces:
        ev = f.evaluator
        rng = ev.parametricRange()
        for i in range(k):
            for j in range(k):
                u = rng.minPoint.x + (rng.maxPoint.x - rng.minPoint.x) * (i + 0.5) / k
                v = rng.minPoint.y + (rng.maxPoint.y - rng.minPoint.y) * (j + 0.5) / k
                p2 = adsk.core.Point2D.create(u, v)
                if not ev.isParameterOnFace(p2):
                    continue
                ok, p = ev.getPointAtParameter(p2)
                ok2, n = ev.getNormalAtPoint(p) if ok else (False, None)
                if ok and ok2:
                    pts.append((p, n))
    return pts[:MAX_PTS]


def wall_min(root, body):
    """면 표본점에서 법선 반대 방향 광선 → 같은 몸체에 맞은 가장 가까운 점까지 거리 = 국소 벽 두께. (최소 mm, 위치 mm)."""
    best = None
    for p, n in wall_samples(body):
        n.normalize()
        o = adsk.core.Point3D.create(p.x - n.x * IN_CM, p.y - n.y * IN_CM, p.z - n.z * IN_CM)
        pts = adsk.core.ObjectCollection.create()  # hitPoints: 맞은 면과 같은 순서의 점
        faces = root.findBRepUsingRay(o, adsk.core.Vector3D.create(-n.x, -n.y, -n.z), adsk.fusion.BRepEntityTypes.BRepFaceEntityType, -1.0, False, pts)
        for i in range(faces.count):
            if faces.item(i).body.entityToken == body.entityToken:
                d = (pts.item(i).distanceTo(o) + IN_CM) * 10
                if best is None or d < best[0]:
                    best = (d, mm([p.x, p.y, p.z]))
    return best


def measure(design):
    root = design.rootComponent
    bodies = []
    for occ in root.allOccurrences:
        for i in range(occ.bRepBodies.count):
            bodies.append(occ.bRepBodies.item(i))
    out = {"bodies": [{"comp": comp_of(b), "name": b.name} for b in bodies], "overlaps": [], "gaps": [], "walls": [],
           "std_parts": sorted({comp_of(b) for b in bodies if comp_of(b).startswith("BOLT_")})}
    mgr = adsk.core.Application.get().measureManager
    for i in range(len(bodies)):
        for j in range(i + 1, len(bodies)):
            if comp_of(bodies[i]) == comp_of(bodies[j]) or box_gap_mm(bodies[i].boundingBox, bodies[j].boundingBox) > NEAR_MM:
                continue
            if box_gap_mm(bodies[i].boundingBox, bodies[j].boundingBox) < 0.02:  # 상자가 겹치는 쌍만 간섭 해석 (결과 entity는 occurrence 경로가 없어 쌍 단위로 이름을 확정)
                ents = adsk.core.ObjectCollection.create()
                ents.add(bodies[i])
                ents.add(bodies[j])
                inp = design.createInterferenceInput(ents)
                inp.areCoincidentFacesInterference = False
                res = design.analyzeInterference(inp)
                vol = sum(res.item(k).interferenceBody.volume for k in range(res.count)) * 1000
                if vol > 0:
                    out["overlaps"].append({"a": comp_of(bodies[i]), "b": comp_of(bodies[j]), "volume_mm3": round(vol, 4)})
            m = mgr.measureMinimumDistance(bodies[i], bodies[j])
            out["gaps"].append({"a": comp_of(bodies[i]), "b": comp_of(bodies[j]), "d": round(m.value * 10, 4),
                                "p1": mm([m.positionOne.x, m.positionOne.y, m.positionOne.z]),
                                "p2": mm([m.positionTwo.x, m.positionTwo.y, m.positionTwo.z])})
    per = {}
    for b in bodies:
        if comp_of(b).startswith("CASE_"):
            w = wall_min(root, b)
            if w and (comp_of(b) not in per or w[0] < per[comp_of(b)][0]):
                per[comp_of(b)] = w
    out["walls"] = [{"comp": c, "min_mm": round(w[0], 4), "at": w[1]} for c, w in per.items()]
    return out


def run(_context):
    if not STEPS:
        design = adsk.core.Application.get().activeDocument.products.itemByProductType("DesignProductType")
        print("MEASURE:" + json.dumps(measure(design)))
        return
    doc = new_agent_doc()
    try:
        design = doc.products.itemByProductType("DesignProductType")
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        root = design.rootComponent
        im = adsk.core.Application.get().importManager
        for s in STEPS:
            before = {root.occurrences.item(i).entityToken for i in range(root.occurrences.count)}
            im.importToTarget(im.createSTEPImportOptions(s["step"]), root)
            for i in range(root.occurrences.count):
                if root.occurrences.item(i).entityToken not in before:
                    root.occurrences.item(i).component.name = s["name"]
        print("MEASURE:" + json.dumps(measure(design)))
    finally:
        doc.close(False)
