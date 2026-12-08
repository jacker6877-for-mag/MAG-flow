"""부품 dims.yaml → Fusion에서 STEP 생성. 사용: python scripts/fusion/make_part.py <dims.yaml> <out.step>
원본 STEP(dims `step_source` 또는 KiCad 풋프린트의 3D 모델)이 있으면 그것을 랜드 패턴 원점으로 옮겨 쓰고(원칙: 원본 우선),
없으면 dims body로 만든다. 어느 쪽이든 z=0 면에 랜드 패턴 스케치 LAND_<mpn>을 넣는다.
종료 코드: 0 = 통과, 1 = 바운딩 박스가 dims body 합집합과 다름 (제작 0.01mm, 원본 STEP 0.1mm 넘게),
  2 = Fusion/생성 실패(메시지는 stderr), 3 = 사용자 문서 열림(guard)
"""
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import mech_dxf  # noqa: E402
import run_fusion  # noqa: E402

TOL = 0.01
MODEL_TOL = 0.1  # 원본 STEP은 데이터시트 외형(dims body)과 모따기·리드만큼 다를 수 있다
KICAD_3D = Path("C:/Program Files/KiCad/10.0/share/kicad/3dmodels")


def model_path(dims, base):
    """원본 STEP 경로 또는 None. dims `step_source`(상대 경로는 dims 폴더 기준) → KiCad 모델(.wrl이면 같은 이름 .step)."""
    if dims.get("step_source"):
        f = Path(dims["step_source"])
        f = f if f.is_absolute() else Path(base) / f
        return f if f.is_file() else None
    m = (dims.get("source") or {}).get("model")
    if not m:
        return None
    f = Path(m.replace("${KICAD10_3DMODEL_DIR}", str(KICAD_3D)).replace("${KICAD9_3DMODEL_DIR}", str(KICAD_3D))).with_suffix(".step")
    return f if f.is_file() else None


def expected_bbox(dims):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for it in dims["body"]:
        if "box" in it:
            b = it["box"]
            r = [b["x"], b["y"], b["z"]]
        else:
            c = it["cyl"]
            r = [[c["x"] - c["r"], c["x"] + c["r"]], [c["y"] - c["r"], c["y"] + c["r"]], list(c["z"])]
        for i in range(3):
            lo[i], hi[i] = min(lo[i], r[i][0]), max(hi[i], r[i][1])
    return [lo, hi]


def build(dims_path, step_out):
    dims = yaml.safe_load(Path(dims_path).read_text(encoding="utf-8"))
    step = Path(step_out).resolve()
    step.parent.mkdir(parents=True, exist_ok=True)
    step.unlink(missing_ok=True)
    run_fusion.ensure_fusion()
    run_fusion.guard()
    src = run_fusion.inline_libs((Path(__file__).parent / "pcb_part_build.py").read_text(encoding="utf-8"))
    model = model_path(dims, Path(dims_path).parent)
    src = (src.replace("__DIMS_JSON__", json.dumps(dims)).replace("__LAND_JSON__", json.dumps(mech_dxf.land_prims(dims)))
           .replace("__MODEL__", str(model or "")).replace("__STEP__", str(step)))
    out = run_fusion.run_script(src)
    line = next((l for l in out.splitlines() if l.startswith("BBOX:")), None)
    if line is None or not step.exists() or step.stat().st_size == 0:
        raise RuntimeError("BBOX 줄 또는 STEP 파일 없음: " + out[:500])
    return {"bbox": json.loads(line[5:]), "model": model}


def main(dims_path, step_out):
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        res = build(dims_path, step_out)
        got = res["bbox"]
    except SystemExit as e:  # run_fusion은 실패를 sys.exit("문자열")(코드 1)로 끝내므로 bbox 불일치(1)와 구분
        if e.code == 3:
            raise
        print(f"Fusion 실패: {e.code}", file=sys.stderr)
        return 2
    except (RuntimeError, OSError, KeyError, ValueError) as e:
        print(f"Fusion/생성 실패: {e}", file=sys.stderr)
        return 2
    want = expected_bbox(yaml.safe_load(Path(dims_path).read_text(encoding="utf-8")))
    diff = max(abs(g - w) for gr, wr in zip(got, want) for g, w in zip(gr, wr))
    tol = MODEL_TOL if res["model"] else TOL
    print(f"{'원본 STEP ' + str(res['model']) if res['model'] else 'dims로 제작'} | bbox {got} 기대 {want} 최대차 {diff:.4f}mm (허용 {tol})")
    return 0 if diff <= tol else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
