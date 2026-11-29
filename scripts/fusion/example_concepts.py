"""Fusion 360 API 스크립트 — Fusion MCP(fusion_mcp_execute, featureType=script)로 실행.
예시: test-product(T-REQ-003) 콘셉트 A·B·C2a를 새 문서에 컴포넌트 단위로 모델링(스케치·돌출·필렛·쉘·컷, 타임라인 유지). 새 프로젝트는 이 파일을 복사해 형상 함수만 바꾼다.
CONCEPT / MODE 는 실행 전에 run_fusion.py가 치환한다. 단위: 입력 mm → Fusion 내부 cm.
"""
import json
import math

import adsk.core
import adsk.fusion

PARAMS = r"__PARAMS__"
CONCEPT = "__CONCEPT__"   # A | B | C2a
MODE = "__MODE__"         # build | explode
HISTORY = "__HISTORY__" == "1"  # 0: 시안(직접 모델링, 타임라인 없음 → 빠름) / 1: 확정안(파라메트릭 히스토리)
STEP = r"__STEP__"          # 비어 있지 않으면 실행 후 이 경로로 STEP 내보내기

NEW = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
CUT = adsk.fusion.FeatureOperations.CutFeatureOperation


def V(mm):
    return adsk.core.ValueInput.createByReal(mm / 10)


def P3(x, y, z):
    return adsk.core.Point3D.create(x / 10, y / 10, z / 10)


class Builder:
    def __init__(self, root):
        self.root = root
        self.app = adsk.core.Application.get()
        libs = self.app.materialLibraries  # UI 언어에 따라 이름이 달라 첫 번째(모양 라이브러리)를 기본으로
        self.lib = libs.itemByName("Fusion Appearance Library") or libs.itemByName("Fusion 모양 라이브러리") or libs.item(0)

    def comp(self, name):
        occ = self.root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ.component.name = name
        return occ

    def plane(self, c, base, off):
        if abs(off) < 1e-9:
            return base
        pi = c.constructionPlanes.createInput()
        pi.setByOffset(base, V(off))
        pl = c.constructionPlanes.add(pi)
        pl.isLightBulbOn = False
        return pl

    def extrude(self, c, sk, dist, op=NEW, target=None):
        prof = max((sk.profiles.item(i) for i in range(sk.profiles.count)), key=lambda p: p.areaProperties().area)
        ei = c.features.extrudeFeatures.createInput(prof, op)
        ei.setDistanceExtent(False, V(dist))
        if target is not None:
            ei.participantBodies = [target]
        return c.features.extrudeFeatures.add(ei)

    def sketch_z(self, c, z):
        sk = c.sketches.add(self.plane(c, c.xYConstructionPlane, z))
        sk.isVisible = False
        return sk

    def box(self, c, x0, y0, z0, x1, y1, z1, op=NEW, target=None):
        sk = self.sketch_z(c, z0)
        sk.sketchCurves.sketchLines.addTwoPointRectangle(sk.modelToSketchSpace(P3(x0, y0, z0)), sk.modelToSketchSpace(P3(x1, y1, z0)))
        return self.extrude(c, sk, z1 - z0, op, target)

    def cyl_z(self, c, x, y, z0, z1, r, op=NEW, target=None):
        sk = self.sketch_z(c, z0)
        sk.sketchCurves.sketchCircles.addByCenterRadius(sk.modelToSketchSpace(P3(x, y, z0)), r / 10)
        return self.extrude(c, sk, z1 - z0, op, target)

    def cyl_x(self, c, y, z, x0, x1, r, op=NEW, target=None):
        sk = c.sketches.add(self.plane(c, c.yZConstructionPlane, x0))
        sk.isVisible = False
        sk.sketchCurves.sketchCircles.addByCenterRadius(sk.modelToSketchSpace(P3(x0, y, z)), r / 10)
        return self.extrude(c, sk, x1 - x0, op, target)

    def fillet(self, c, body, r, pred):
        edges = adsk.core.ObjectCollection.create()
        for e in body.edges:
            if pred(e):
                edges.add(e)
        if edges.count == 0:
            return
        fi = c.features.filletFeatures.createInput()
        fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, V(r), True)
        c.features.filletFeatures.add(fi)

    def look(self, body, keywords):
        if not self.lib:
            return
        aps = self.lib.appearances
        for kw in keywords:
            for i in range(aps.count):
                if kw.lower() in aps.item(i).name.lower():
                    body.appearance = aps.item(i)
                    return


def vertical(e):
    g = e.geometry
    return isinstance(g, adsk.core.Line3D) and abs(g.startPoint.x - g.endPoint.x) < 1e-6 and abs(g.startPoint.y - g.endPoint.y) < 1e-6


def at_z(zmm):
    return lambda e: all(abs(v.geometry.z - zmm / 10) < 1e-6 for v in (e.startVertex, e.endVertex))


WHITE, GREY, DARK = ["플라스틱 - 무광(흰색)", "Plastic - Matte (White)"], ["플라스틱 - 무광(회색)", "Plastic - Matte (Gray)"], ["플라스틱 - 무광(검은색)", "Plastic - Matte (Black)"]
GREEN, GOLD, METAL = ["페인트 - 에나멜 광택(녹색)", "Paint - Enamel Glossy (Green)"], ["금 - 연마", "Gold - Polished"], ["알루미늄 - 새틴", "Aluminum - Satin"]
YELLOW = ["플라스틱 - 반투명 광택(노란색)", "Plastic - Translucent Glossy (Yellow)"]


def build(P):
    app = adsk.core.Application.get()
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)  # 새 문서, 기존 파일은 건드리지 않음
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType if HISTORY else adsk.fusion.DesignTypes.DirectDesignType
    B = Builder(design.rootComponent)
    CX, CY, CZ = P["case"]["x"], P["case"]["y"], P["case"]["z"]
    pg = P["pogo"]

    if CONCEPT == "A":
        a = P["A"]
        c = B.comp("하부 케이스").component
        bot = B.box(c, 0, 0, 0, CX, CY, a["split_z"]).bodies.item(0)
        B.fillet(c, bot, 2, vertical)
        B.look(bot, GREY)
        c = B.comp("상부 커버").component
        top = B.box(c, 0, 0, a["split_z"], CX, CY, CZ).bodies.item(0)
        B.fillet(c, top, 2, vertical)
        s = a["slots"]
        for i in range(s["n"]):
            y = s["y0"] + i * s["pitch"]
            B.box(c, s["x0"], y, CZ - 1.5, s["x1"], y + s["w"], CZ, CUT, top)
        for x, y in a["screws"]:
            B.cyl_z(c, x, y, CZ - 0.6, CZ, a["screw_r"], CUT, top)
        B.cyl_z(c, *a["led"], CZ - 1.5, CZ, a["led_r"], CUT, top)
        B.look(top, WHITE)
        c = B.comp("포고핀").component
        for i in range(pg["n"]):
            B.look(B.cyl_x(c, pg["y0"] + i * pg["pitch"], pg["z"], CX, CX + 1, pg["r"]).bodies.item(0), GOLD)

    elif CONCEPT == "B":
        b = P["B"]
        t, bx = b["cap_t"], b["body_x"]
        c = B.comp("슬리브").component
        sl = B.box(c, 0, t, 0, bx, CY - t, CZ).bodies.item(0)
        B.box(c, 1.5, t, 1.5, bx - 1.5, CY - t, CZ - 1.5, CUT, sl)
        s = b["slots"]
        for i in range(s["n"]):
            x = s["x0"] + i * s["pitch"]
            B.box(c, x, s["y0"], CZ - 2, x + s["w"], s["y1"], CZ, CUT, sl)
        B.look(sl, GREY)
        c = B.comp("도브테일 레일").component
        sk = c.sketches.add(c.xZConstructionPlane)
        sk.isVisible = False
        pts = [sk.modelToSketchSpace(P3(x, 0, z)) for x, z in b["rail"]]
        for i in range(len(pts)):
            sk.sketchCurves.sketchLines.addByTwoPoints(pts[i], pts[(i + 1) % len(pts)])
        ext = B.extrude(c, sk, CY)
        if ext.bodies.item(0).boundingBox.maxPoint.y < 0.01:  # XZ 평면 법선이 -Y면 반대로 다시 돌출
            ext.deleteMe()
            ext = B.extrude(c, sk, -CY)
        B.look(ext.bodies.item(0), METAL)
        for nm, y0, y1 in (("엔드캡 뒤", 0, t), ("엔드캡 앞", CY - t, CY)):
            c = B.comp(nm).component
            cap = B.box(c, 0, y0, 0, bx, y1, CZ).bodies.item(0)
            B.fillet(c, cap, 0.8, vertical)
            B.look(cap, DARK)
        lb = b["ledbar"]
        c = B.comp("LED 라이트바").component
        B.look(B.box(c, lb["x0"], CY, lb["z0"], lb["x1"], CY + 0.3, lb["z1"]).bodies.item(0), YELLOW)
        c = B.comp("포고핀").component
        for i in range(pg["n"]):
            B.look(B.cyl_x(c, pg["y0"] + i * pg["pitch"], 10, CX, CX + 1, 0.7).bodies.item(0), GOLD)

    else:  # C2a
        cc, wall = P["C2a"], P["case"]["wall"]
        c = B.comp("상부 쉘").component
        sh = B.box(c, 0, 0, cc["plate_t"], CX, CY, CZ).bodies.item(0)
        B.fillet(c, sh, cc["corner_r"], vertical)
        B.fillet(c, sh, cc["top_fillet"], at_z(CZ))
        bottom = min((f for f in sh.faces), key=lambda f: f.pointOnFace.z)
        faces = adsk.core.ObjectCollection.create()
        faces.add(bottom)
        si = c.features.shellFeatures.createInput(faces, False)
        si.insideThickness = V(wall)
        c.features.shellFeatures.add(si)
        gx, gy = cc["grille_c"]
        for r, n in cc["grille_rings"]:
            for k in range(n):
                a = 2 * math.pi * k / n
                B.cyl_z(c, gx + r * math.cos(a), gy + r * math.sin(a), CZ - 3, CZ, cc["grille_hole_r"], CUT, sh)
        tx, ty = cc["th_vent"]
        ts = cc["th_slots"]
        for i in range(ts["n"]):
            y = ty - 2 + i * ts["pitch"]
            B.box(c, tx - ts["w"] / 2, y, CZ - 3, tx + ts["w"] / 2, y + ts["h"], CZ, CUT, sh)
        B.cyl_z(c, *cc["led"], CZ - 3, CZ, cc["led_r"], CUT, sh)
        for i in range(pg["n"]):
            B.cyl_x(c, pg["y0"] + i * pg["pitch"], pg["z"], -1, CX + 1, pg["r"] + 0.2, CUT, sh)
        pc = cc["pcb"]
        o, z0 = pc["x0"], pc["z0"]
        zt = z0 + pc["t"]
        for hx, hy in cc["holes_pcb"]:
            boss = B.cyl_z(c, o + hx, o + hy, zt, CZ - P["case"]["top"], 2.2).bodies.item(0)
            B.cyl_z(c, o + hx, o + hy, zt, CZ - P["case"]["top"], 0.8, CUT, boss)
        B.look(sh, WHITE)
        m = cc["magnets"]
        for y in m["y"]:
            for x0 in (wall, CX - wall - m["t"]):
                B.look(B.cyl_x(c, y, m["z"], x0, x0 + m["t"], m["r"]).bodies.item(0), METAL)
        ins = cc["plate_inset"]
        c = B.comp("하판").component
        pl = B.box(c, ins, ins, 0, CX - ins, CY - ins, cc["plate_t"]).bodies.item(0)
        B.fillet(c, pl, cc["corner_r"] - ins, vertical)
        for hx, hy in cc["holes_pcb"]:
            B.cyl_z(c, o + hx, o + hy, 0, cc["plate_t"], cc["hole_r"], CUT, pl)
        B.look(pl, DARK)
        c = B.comp("PCB 조립").component
        pcb = B.box(c, o, o, z0, o + pc["size"], o + pc["size"], zt).bodies.item(0)
        B.fillet(c, pcb, pc["r"], vertical)
        for hx, hy in cc["holes_pcb"]:
            B.cyl_z(c, o + hx, o + hy, z0, zt, cc["hole_r"], CUT, pcb)
        B.look(pcb, GREEN)
        for key, q in cc["parts_pcb"].items():
            if "c" in q:
                x0, x1, y0, y1 = q["c"][0] - q["w"] / 2, q["c"][0] + q["w"] / 2, q["c"][1] - q["d"] / 2, q["c"][1] + q["d"] / 2
            else:
                (x0, x1), (y0, y1) = q["x"], q["y"]
            bd = B.box(c, o + x0, o + y0, zt, o + x1, o + y1, zt + q["h"]).bodies.item(0)
            bd.name = q["label"]
            B.look(bd, {"mcu": METAL, "led": YELLOW, "pogoL": GOLD, "pogoR": GOLD}.get(key, DARK))
        for x0, x1 in ((o + 37.0, CX + pg["len"]), (-pg["len"], o + 3.0)):
            for i in range(pg["n"]):
                B.look(B.cyl_x(c, pg["y0"] + i * pg["pitch"], pg["z"], x0, x1, pg["r"]).bodies.item(0), GOLD)
        c = B.comp("도광 기둥").component
        B.look(B.cyl_z(c, *cc["led"], zt + 1.0, CZ, 1.2).bodies.item(0), YELLOW)
        c = B.comp("M2 나사").component
        for hx, hy in cc["holes_pcb"]:
            B.look(B.cyl_z(c, o + hx, o + hy, -0.6, zt + 4, 0.8).bodies.item(0), METAL)
    app.activeViewport.fit()
    print("built", CONCEPT, "components:", design.rootComponent.occurrences.count, "timeline:", design.timeline.count if HISTORY else "없음(시안)")


def explode(P):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    e = P["C2a"]["explode"]
    name_map = {"상부 쉘": "shell", "하판": "plate", "PCB 조립": "pcb", "도광 기둥": "lightpipe", "M2 나사": "screws"}
    moved = []
    for occ in design.rootComponent.occurrences:
        g = name_map.get(occ.component.name)
        if g is None:
            continue
        m = adsk.core.Matrix3D.create()
        m.translation = adsk.core.Vector3D.create(0, 0, e.get(g, 0) / 10)
        occ.transform2 = m
        moved.append((occ.component.name, e.get(g, 0)))
    app.activeViewport.fit()
    print("exploded", moved)


def run(_context: str):
    P = json.load(open(PARAMS, encoding="utf-8"))
    build(P) if MODE == "build" else explode(P)
    if STEP:
        design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
        em = design.exportManager
        if not em.execute(em.createSTEPExportOptions(STEP, design.rootComponent)):
            raise RuntimeError("STEP 내보내기 실패: " + STEP)
        print("step", STEP)
