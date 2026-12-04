"""조립체 측정. 사용: python scripts/fusion/measure.py <steps.json> <out measure.json>   (steps.json: [{"name": "CASE_TOP", "step": "<경로>"}, ...])
         python scripts/fusion/measure.py --open <out measure.json>   (열려 있는 에이전트 문서를 그대로 측정)
종료 코드: 0 = 성공, 2 = Fusion/측정 실패(메시지는 stderr), 3 = 사용자 문서 열림(guard)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_fusion  # noqa: E402


def measure(steps):
    run_fusion.ensure_fusion()
    run_fusion.guard()
    steps = [{"name": s["name"], "step": str(Path(s["step"]).resolve())} for s in steps]
    src = run_fusion.inline_libs((Path(__file__).parent / "mech_measure.py").read_text(encoding="utf-8"))
    out = run_fusion.run_script(src.replace("__STEPS_JSON__", json.dumps(steps)))
    line = next((l for l in out.splitlines() if l.startswith("MEASURE:")), None)
    if line is None:
        raise RuntimeError("MEASURE 줄 없음: " + out[:500])
    return json.loads(line[8:])


def main(steps_path, out_path):
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        steps = [] if steps_path == "--open" else json.loads(Path(steps_path).read_text(encoding="utf-8"))
        res = measure(steps)
        Path(out_path).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    except SystemExit as e:  # run_fusion은 실패를 sys.exit("문자열")로 끝냄
        if e.code == 3:
            raise
        print(f"Fusion 실패: {e.code}", file=sys.stderr)
        return 2
    except (RuntimeError, OSError, KeyError, ValueError) as e:
        print(f"Fusion/측정 실패: {e}", file=sys.stderr)
        return 2
    print(f"bodies {len(res['bodies'])} overlaps {len(res['overlaps'])} gaps {len(res['gaps'])} walls {len(res['walls'])}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
