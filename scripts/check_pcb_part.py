"""부품 치수 파일(<mpn>.dims.yaml, shared/contracts/pcb_part.md) 검사와 공용 라이브러리.
사용: python scripts/check_pcb_part.py <dims.yaml> [<part.dxf>]   종료 코드: 0 = 통과, 1 = 오류
"""
import shutil
import sys
from pathlib import Path

import ezdxf
import yaml

try:
    from scripts import mech_dxf
except ImportError:  # python scripts/check_pcb_part.py 로 직접 실행
    import mech_dxf

LIB = Path(__file__).resolve().parent.parent / "shared" / "mech" / "parts"  # 시험에서 바꿀 수 있음
TOL = 0.005  # 패드 중심·원점 허용 오차(mm)


def _pad_centers_dxf(dxf):
    out = []
    for e in ezdxf.readfile(dxf).modelspace():
        if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "PADS":
            v = [p[:2] for p in e.get_points()]
            out.append((sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v)))
    return out


def check(dims, dxf=None):
    errs = []
    for k in ("mpn", "datasheet"):
        if not dims.get(k):
            errs.append(f"{k} 없음")
    pads = dims.get("pads") or []
    for i, b in enumerate(dims.get("body") or []):
        if not b.get("p"):
            errs.append(f"body[{i}]: 출처 쪽 없음")
    for p in pads:
        if not p.get("p"):
            errs.append(f"pads[{p['name']}]: 출처 쪽 없음")
    for i, h in enumerate(dims.get("holes") or []):
        if not h.get("p"):
            errs.append(f"holes[{i}]: 출처 쪽 없음")
    if not pads:
        return errs + ["pads 없음"]
    cx = (min(p["x"] - p["w"] / 2 for p in pads) + max(p["x"] + p["w"] / 2 for p in pads)) / 2
    cy = (min(p["y"] - p["h"] / 2 for p in pads) + max(p["y"] + p["h"] / 2 for p in pads)) / 2
    if abs(cx) > TOL or abs(cy) > TOL:
        errs.append(f"패드 패턴 중심이 원점 아님 ({cx + 0:.3f}, {cy + 0:.3f})")
    if dims.get("pin1") not in {p["name"] for p in pads}:
        errs.append(f"pin1 {dims.get('pin1')} 패드 없음")
    if dxf is not None:
        if not Path(dxf).is_file():
            return errs + ["dxf 파일 없음"]
        ents = {e.dxf.layer for e in ezdxf.readfile(dxf).modelspace()}
        if missing := set(mech_dxf.LAYERS) - {"HOLES"} - ents:
            errs.append(f"dxf 레이어 없음: {sorted(missing)}")
        got = _pad_centers_dxf(dxf)
        for p in pads:
            if not any(abs(p["x"] - g[0]) <= TOL and abs(p["y"] - g[1]) <= TOL for g in got):
                errs.append(f"pads[{p['name']}]: dxf와 좌표 불일치")
    return errs


def _files(mpn, folder):
    return [Path(folder) / f"{mpn}{s}" for s in (".step", ".dxf", ".dims.yaml")]


def _valid(mpn, folder):
    step, dxf, dy = _files(mpn, folder)
    if not all(f.is_file() for f in (step, dxf, dy)):
        return False
    return not check(yaml.safe_load(dy.read_text(encoding="utf-8")), dxf)


def find_library(mpn):
    """세 파일이 모두 있고 check를 통과할 때만 폴더 경로, 아니면 None."""
    folder = LIB / mpn
    return folder if _valid(mpn, folder) else None


def register(mpn, src_dir):
    """src_dir의 세 파일을 검사 후 공용 라이브러리로 복사. 검사 실패 시 ValueError."""
    if not _valid(mpn, src_dir):
        raise ValueError(f"{mpn}: 세 파일이 없거나 검사 실패")
    dst = LIB / mpn
    dst.mkdir(parents=True, exist_ok=True)
    for f in _files(mpn, src_dir):
        shutil.copy2(f, dst / f.name)
    return dst


if __name__ == "__main__":
    e = check(yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2] if len(sys.argv) > 2 else None)
    print("\n".join(e) or "통과")
    sys.exit(1 if e else 0)
