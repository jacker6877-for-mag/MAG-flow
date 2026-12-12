"""사용자가 Fusion에 열어 둔 기존 모델의 구조·단면 추출 (읽기 전용) — 2026-12-11.
대화형 검토·인터뷰용. mech 에이전트 파이프라인 도구가 아니다(에이전트는 자기 STEP을 section.py·measure.py로 본다, D23).
사용:
  python model_review.py structure [--out f.json]
      활성 문서의 부품(위치·크기·표시 여부), 피처(돌출 거리·홀 지름), 스케치 치수·원(구성선 구분)을 JSON으로.
  python model_review.py section --axis x|y|z --at <mm> [--match 이름1,이름2] [--out f.json]
      축에 수직인 평면(축 값 = at)으로 잘라 부품별 단면 선을 mm 2D 좌표로. 숨긴 부품도 포함한다.
      좌표: axis x → (y, z), y → (x, z), z → (x, y). --match는 부품 이름 앞부분 일치(쉼표 구분).
  python model_review.py plot <section.json> <out.png> [--xlim a b] [--ylim c d] [--title 제목]
      단면 JSON을 그림으로 (matplotlib, Fusion 불필요).
  --dry : structure/section에서 Fusion에 보낼 스크립트만 출력.
Fusion MCP(127.0.0.1:27182)는 fmcp.py로 부른다. 스크립트는 readOnly로 실행돼 모델을 바꾸지 않는다.
"""
import argparse
import json
import sys
from pathlib import Path

MARK = "@@SECTION_JSON@@"  # Fusion 스크립트 출력 표식

COMMON = r'''
import adsk.core, adsk.fusion, json

def _design():
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    if d is None:
        raise RuntimeError("활성 문서가 Fusion 디자인이 아님")
    return d

def _bb(o):
    b = o.boundingBox
    return [round(b.minPoint.x*10, 3), round(b.minPoint.y*10, 3), round(b.minPoint.z*10, 3),
            round(b.maxPoint.x*10, 3), round(b.maxPoint.y*10, 3), round(b.maxPoint.z*10, 3)]
'''

STRUCTURE = COMMON + r'''
def run(_context: str):
    d = _design()
    out = {"document": adsk.core.Application.get().activeDocument.name,
           "parametric": d.designType == adsk.fusion.DesignTypes.ParametricDesignType,
           "user_params": [], "occurrences": [], "components": {}}
    if out["parametric"]:  # 직접 모델링 문서는 사용자 파라미터가 없음 (접근하면 RuntimeError 3)
        out["user_params"] = [[p.name, p.expression, p.comment] for p in d.userParameters]
    for occ in d.rootComponent.allOccurrences:
        c = occ.component
        out["occurrences"].append({"path": occ.fullPathName, "component": c.name, "visible": occ.isVisible,
                                   "leaf": occ.childOccurrences.count == 0, "bbox_mm": _bb(occ)})
        if c.name in out["components"]:
            continue
        feats = []
        for f in c.features:
            item = {"name": f.name, "type": type(f).__name__}
            if isinstance(f, adsk.fusion.ExtrudeFeature):
                e1 = f.extentOne
                if hasattr(e1, "distance"):
                    item["distance"] = e1.distance.expression
                item["operation"] = f.operation
            elif isinstance(f, adsk.fusion.HoleFeature):
                item["diameter"] = f.holeDiameter.expression
                item["hole_type"] = f.holeType
                if f.holeType == 2:
                    item["countersink"] = [f.countersinkDiameter.expression, f.countersinkAngle.expression]
            feats.append(item)
        sks = []
        for sk in c.sketches:
            sks.append({"name": sk.name,
                        "dims": [[x.parameter.name, x.parameter.expression] for x in sk.sketchDimensions if x.parameter] if out["parametric"] else [],
                        "circles_mm": sorted(set(round(x.radius*20, 3) for x in sk.sketchCurves.sketchCircles if not x.isConstruction)),
                        "construction_circles_mm": sorted(set(round(x.radius*20, 3) for x in sk.sketchCurves.sketchCircles if x.isConstruction))})
        out["components"][c.name] = {"features": feats, "sketches": sks}
    print("@@SECTION_JSON@@" + json.dumps(out, ensure_ascii=False))
'''

SECTION = COMMON + r'''
AXIS = "__AXIS__"
AT_MM = __AT__
MATCH = __MATCH__

def run(_context: str):
    d = _design()
    tbm = adsk.fusion.TemporaryBRepManager.get()
    at = AT_MM / 10.0 + 1e-6
    i = "xyz".index(AXIS)
    n = [0, 0, 0]; n[i] = 1
    p = [0, 0, 0]; p[i] = at
    plane = adsk.core.Plane.create(adsk.core.Point3D.create(*p), adsk.core.Vector3D.create(*n))
    uv = [k for k in range(3) if k != i]
    parts, skipped = {}, []
    for occ in d.rootComponent.allOccurrences:
        # 하위 부품이 있어도 자기 바디(예: PCB_MAIN의 기판)는 자른다. occ.bRepBodies는 자기 바디만 돌려줌
        name = occ.component.name
        if MATCH and not any(name.startswith(m) for m in MATCH):
            continue
        segs = []
        for b in occ.bRepBodies:
            bb = b.boundingBox
            lo = [bb.minPoint.x, bb.minPoint.y, bb.minPoint.z][i]
            hi = [bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z][i]
            if lo > at or hi < at:
                continue
            try:
                w = tbm.planeIntersection(tbm.copy(b), plane)
            except RuntimeError:
                skipped.append(name + "/" + b.name)
                continue
            if not w:
                continue
            for e in w.edges:
                ok, s, t = e.evaluator.getParameterExtents()
                ok, pts = e.evaluator.getStrokes(s, t, 0.001)
                segs.append([[round([q.x, q.y, q.z][uv[0]]*10, 3), round([q.x, q.y, q.z][uv[1]]*10, 3)] for q in pts])
        if segs:
            key = name if name not in parts else occ.fullPathName
            parts[key] = {"visible": occ.isVisible, "segments": segs}
    out = {"document": adsk.core.Application.get().activeDocument.name, "axis": AXIS, "at_mm": AT_MM,
           "coords": ["xyz"[uv[0]], "xyz"[uv[1]]], "parts": parts, "skipped": skipped}
    print("@@SECTION_JSON@@" + json.dumps(out, ensure_ascii=False))
'''


def build_section(axis, at, match):
    return (SECTION.replace("__AXIS__", axis).replace("__AT__", repr(float(at)))
            .replace("__MATCH__", json.dumps(match, ensure_ascii=False)))


def run_in_fusion(src):
    sys.path.insert(0, str(Path(__file__).parent))
    import fmcp
    sid = fmcp.session()
    res, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_execute",
                                     "arguments": {"featureType": "script", "object": {"script": src, "readOnly": True}}},
                      sid=sid, timeout=240)
    text = json.dumps(res, ensure_ascii=False)
    if MARK not in text:
        raise SystemExit("Fusion 응답에 결과가 없음:\n" + text[:3000])
    for c in res.get("result", {}).get("content", []):
        data = parse_message(c.get("text", ""))
        if data is not None:
            return data
    raise SystemExit("결과 JSON을 해석하지 못함:\n" + text[:3000])


def parse_message(t):
    """도구 응답 텍스트({"message": "...@@SECTION_JSON@@{...}", "success": true})에서 결과 JSON을 꺼낸다."""
    for _ in range(3):  # message가 다시 JSON 문자열로 감싸인 경우까지
        try:
            obj = json.loads(t)
        except (json.JSONDecodeError, TypeError):
            break
        if not (isinstance(obj, dict) and "message" in obj):
            break
        t = obj["message"]
    if MARK not in t:
        return None
    return json.loads(t.split(MARK, 1)[1].splitlines()[0])


def plot(sec, out, xlim=None, ylim=None, title=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("C:/Windows/Fonts/malgun.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if Path(f).exists():
            font_manager.fontManager.addfont(f)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(9, 7))
    cmap = plt.get_cmap("tab10")
    for k, (name, part) in enumerate(sec["parts"].items()):
        for j, s in enumerate(part["segments"]):
            ax.plot([q[0] for q in s], [q[1] for q in s], color=cmap(k % 10), lw=2,
                    ls="-" if part.get("visible", True) else "--", label=name if j == 0 else None)
    if xlim:
        ax.set_xlim(*xlim)
    if ylim:
        ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.grid(alpha=0.25)
    u, v = sec["coords"]
    ax.set_xlabel(f"{u} (mm)")
    ax.set_ylabel(f"{v} (mm)")
    ax.set_title(title or f"{sec.get('document', '')} — {sec['axis']} = {sec['at_mm']} mm 단면 (점선: 숨긴 부품)")
    ax.legend(fontsize=7, loc="best")
    fig.tight_layout()
    fig.savefig(out, dpi=150)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s1 = sub.add_parser("structure")
    s1.add_argument("--out")
    s1.add_argument("--dry", action="store_true")
    s2 = sub.add_parser("section")
    s2.add_argument("--axis", choices=["x", "y", "z"], required=True)
    s2.add_argument("--at", type=float, required=True, help="mm")
    s2.add_argument("--match", default="")
    s2.add_argument("--out")
    s2.add_argument("--dry", action="store_true")
    s3 = sub.add_parser("plot")
    s3.add_argument("section_json")
    s3.add_argument("out_png")
    s3.add_argument("--xlim", nargs=2, type=float)
    s3.add_argument("--ylim", nargs=2, type=float)
    s3.add_argument("--title")
    a = ap.parse_args()

    if a.cmd == "plot":
        plot(json.loads(Path(a.section_json).read_text(encoding="utf-8")), a.out_png, a.xlim, a.ylim, a.title)
        print(a.out_png)
        return
    src = STRUCTURE if a.cmd == "structure" else build_section(a.axis, a.at, [m for m in a.match.split(",") if m])
    if a.dry:
        print(src)
        return
    data = run_in_fusion(src)
    txt = json.dumps(data, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
        print(a.out)
    else:
        print(txt)


if __name__ == "__main__":
    main()
