"""시험용 STEP 만들기. 사용: python scripts/fusion/make_test_steps.py <out_dir>
box.step = 상자 하나(10x10x10, 0..10), nested.step = 하위 컴포넌트 안에 상자가 든 조립체(x 5..15). 운영 코드 아님.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_fusion  # noqa: E402

SRC = '''import adsk.core, adsk.fusion
# __LIB:agent_doc__
def box(tbm, x):
    P = adsk.core.Point3D.create
    return tbm.createBox(adsk.core.OrientedBoundingBox3D.create(P((x[0] + x[1]) / 20, 0.5, 0.5), adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0), (x[1] - x[0]) / 10, 1, 1))
def export(design, path):
    em = design.exportManager
    if not em.execute(em.createSTEPExportOptions(path, design.rootComponent)):
        raise RuntimeError("STEP 실패 " + path)
def run(_context):
    tbm = adsk.fusion.TemporaryBRepManager.get()
    for kind, x in (("box", (0, 10)), ("nested", (5, 15))):
        doc = new_agent_doc()
        try:
            design = doc.products.itemByProductType("DesignProductType")
            design.designType = adsk.fusion.DesignTypes.DirectDesignType
            root = design.rootComponent
            top = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            top.component.name = "TOP_" + kind
            holder = top.component
            if kind == "nested":
                sub = holder.occurrences.addNewComponent(adsk.core.Matrix3D.create())
                sub.component.name = "SUB_child"
                holder = sub.component
            holder.bRepBodies.add(box(tbm, x))
            export(design, r"__OUT__/" + kind + ".step")
        finally:
            doc.close(False)
    print("OK")
'''


def main(out_dir):
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    run_fusion.ensure_fusion()
    run_fusion.guard()
    run_fusion.run_script(run_fusion.inline_libs(SRC).replace("__OUT__", out.as_posix()))
    print("OK", out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
