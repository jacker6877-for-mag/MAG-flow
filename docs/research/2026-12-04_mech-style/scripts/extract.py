import adsk.core, adsk.fusion, json, collections, traceback, re
FID = "__ID__"
OUT = r"__OUT__"
def mm(v): return round(v * 10, 3)
def safe(f, d=None):
    try: return f()
    except Exception: return d
def run(_context: str):
    app = adsk.core.Application.get()
    df = app.data.findFileById(FID)
    doc = app.documents.open(df, False)
    R = {"id": FID}
    try:
        des = adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
        R["designType"] = "parametric" if des.designType == adsk.fusion.DesignTypes.ParametricDesignType else "direct"
        R["units"] = des.unitsManager.defaultLengthUnits
        root = des.rootComponent
        comps = list(des.allComponents)
        R["components"] = len(comps)
        R["comp_names"] = [c.name for c in comps][:60]
        occs = list(root.allOccurrences)
        R["occurrences"] = len(occs)
        R["xref_occ"] = sum(1 for o in occs if safe(lambda: o.isReferencedComponent, False))
        R["xref_names"] = sorted({o.component.name for o in occs if safe(lambda: o.isReferencedComponent, False)})[:60]
        R["joints"] = collections.Counter()
        for c in comps:
            for j in c.joints:
                R["joints"][safe(lambda: j.jointMotion.objectType.split("::")[-1], "?")] += 1
            R["joints"]["AsBuilt"] += c.asBuiltJoints.count
            R["joints"]["Rigid"] += c.rigidGroups.count
        R["userParams"] = [(p.name, p.expression) for p in des.userParameters]
        bodies = []
        for c in comps:
            for b in c.bRepBodies:
                bb = b.boundingBox
                bodies.append({"comp": c.name, "name": b.name, "solid": b.isSolid,
                               "size": [mm(bb.maxPoint.x - bb.minPoint.x), mm(bb.maxPoint.y - bb.minPoint.y), mm(bb.maxPoint.z - bb.minPoint.z)],
                               "vol_cm3": round(safe(lambda: b.volume, 0), 3), "faces": b.faces.count,
                               "mat": safe(lambda: b.material.name), "app": safe(lambda: b.appearance.name)})
        R["bodies"] = bodies
        tl = collections.Counter(); renamed = []
        fil, cha, shell, holes, thr, ext, webs, ribs, pats, mirs = [], [], [], [], [], [], [], [], 0, 0
        for c in comps:
            for f in c.features:
                t = f.objectType.split("::")[-1]; tl[t] += 1
                nm = safe(lambda: f.name, "")
                if nm and not re.fullmatch(r"\D+\d+", nm):
                    renamed.append(nm)
                if t == "FilletFeature":
                    for es in f.edgeSets:
                        r = safe(lambda: es.radius.value)
                        if r is not None: fil.append(mm(r))
                elif t == "ChamferFeature":
                    for es in safe(lambda: f.edgeSets, []) or []:
                        d = safe(lambda: es.distance.value)
                        if d is not None: cha.append(mm(d))
                elif t == "ShellFeature":
                    shell.append([mm(safe(lambda: f.insideThickness.value, 0) or 0), mm(safe(lambda: f.outsideThickness.value, 0) or 0)])
                elif t == "HoleFeature":
                    holes.append({"dia": mm(safe(lambda: f.holeDiameter.value, 0)), "type": safe(lambda: int(f.holeType)),
                                  "csk_dia": mm(safe(lambda: f.countersinkDiameter.value, 0) or 0), "cb_dia": mm(safe(lambda: f.counterboreDiameter.value, 0) or 0)})
                elif t == "ThreadFeature":
                    thr.append(safe(lambda: f.threadInfo.threadDesignation))
                elif t == "ExtrudeFeature":
                    d = safe(lambda: f.extentOne.distance.value)
                    if d is not None: ext.append(mm(d))
                elif t == "WebFeature":
                    webs.append(mm(safe(lambda: f.thickness.value, 0)))
                elif t == "RibFeature":
                    ribs.append(mm(safe(lambda: f.thickness.value, 0)))
        R.update(timeline=tl, renamed=renamed[:80], fillets=fil, chamfers=cha, shell=shell, holes=holes, threads=thr, extrudes=ext, webs=webs, ribs=ribs)
        sk = {"count": 0, "fully": 0, "dims": 0, "constraints": 0}
        for c in comps:
            for s in c.sketches:
                sk["count"] += 1; sk["fully"] += 1 if safe(lambda: s.isFullyConstrained, False) else 0
                sk["dims"] += s.sketchDimensions.count; sk["constraints"] += s.geometricConstraints.count
        R["sketches"] = sk
        R["timeline_len"] = safe(lambda: des.timeline.count)
    except Exception:
        R["error"] = traceback.format_exc()[-1500:]
    finally:
        doc.close(False)
    open(OUT, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False))
    print("ok", R.get("error", "")[:200])
