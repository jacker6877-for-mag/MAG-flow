"""부품 치수 파일(<mpn>.dims.yaml, shared/contracts/pcb_part.md) 검사와 공용 라이브러리.
사용: python scripts/check_pcb_part.py <dims.yaml> [<part.dxf>]   종료 코드: 0 = 통과, 1 = 오류
     python scripts/check_pcb_part.py find <mpn>              라이브러리 폴더 경로 출력, 없으면 exit 1
     python scripts/check_pcb_part.py register <mpn> <src_dir>  검사 후 라이브러리에 등록(실패 exit 1)
"""
import json
import math
import shutil
from datetime import datetime
import sys
from pathlib import Path

import ezdxf
import yaml

try:
    from scripts import footprint, mech_dxf
except ImportError:  # python scripts/check_pcb_part.py 로 직접 실행
    import footprint
    import mech_dxf

LIB = Path(__file__).resolve().parent.parent / "shared" / "mech" / "parts"  # 시험에서 바꿀 수 있음
TOL = 0.005  # 패드 중심·원점 허용 오차(mm)


def _pad_centers_dxf(dxf):
    """PADS 레이어 도형 중심: 폴리라인은 꼭짓점 바운딩 박스 중심, 원은 중심."""
    out = []
    for e in ezdxf.readfile(dxf).modelspace():
        if e.dxf.layer != "PADS":
            continue
        if e.dxftype() == "LWPOLYLINE":
            v = [p[:2] for p in e.get_points()]
            out.append(((min(p[0] for p in v) + max(p[0] for p in v)) / 2, (min(p[1] for p in v) + max(p[1] for p in v)) / 2))
        elif e.dxftype() == "CIRCLE":
            out.append(tuple(e.dxf.center)[:2])
    return out


def _holes_dxf(dxf, layer="HOLES"):
    return [(*tuple(e.dxf.center)[:2], e.dxf.radius) for e in ezdxf.readfile(dxf).modelspace()
            if e.dxftype() == "CIRCLE" and e.dxf.layer == layer]


SHAPES = {"rect", "roundrect", "circle", "oval"}
KINDS = {"kicad", "vendor", "datasheet"}  # 원본 우선순위: KiCad 설치 라이브러리 → 제조사 파일 → 데이터시트 제작(+Codex 대조)
REF_TOL = 0.01  # 원본·Codex 대조 허용 오차(mm)


def _fields(dims):
    """필수 필드 검사. 형식이 틀리면 오류 목록, 맞으면 []."""
    if not isinstance(dims, dict):
        return ["dims 형식 오류 (매핑 아님)"]
    errs = [f"{k} 없음" for k in ("mpn", "datasheet") if not dims.get(k)]
    need = {"body": (), "pads": ("name", "x", "y", "w", "h"), "holes": ("x", "y", "dia"), "openings": ("x", "y", "dia")}
    for sec, keys in need.items():
        items = dims.get(sec) or []
        if not isinstance(items, list):
            errs.append(f"{sec}: 목록 아님")
            continue
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                errs.append(f"{sec}[{i}]: 형식 오류")
                continue
            label = it.get("name", i) if sec == "pads" else i
            miss = [k for k in keys if k not in it]
            if sec == "body" and not ({"box", "cyl"} & it.keys()):
                miss = ["box|cyl"]
            errs += [f"{sec}[{label}]: 필드 없음 {k}" for k in miss]
            if sec == "pads" and not miss:
                if it.get("shape", "rect") not in SHAPES:
                    errs.append(f"pads[{label}]: shape {it.get('shape')} (rect|roundrect|circle|oval)")
                if it.get("type", "smd") in ("tht", "npth") and not isinstance(it.get("drill"), dict):
                    errs.append(f"pads[{label}]: 관통 패드인데 drill 없음")
            if sec == "openings" and not miss and not (isinstance(it["dia"], (int, float)) and it["dia"] > 0):
                errs.append(f"openings[{i}]: dia > 0 이어야 함")
    return errs


def _match(ours, ref, keys=("x", "y", "w", "h")):
    """이름별로 가장 가까운 원본 패드와 값 비교 → 불일치 문구 목록."""
    errs, pool = [], list(ref)
    for p in ours:
        cand = [q for q in pool if q["name"] == p["name"]]
        if not cand:
            errs.append(f"pads[{p['name']}]: 원본에 없음")
            continue
        q = min(cand, key=lambda q: math.dist((p["x"], p["y"]), (q["x"], q["y"])))
        pool.remove(q)
        bad = [k for k in keys if abs(float(p[k]) - float(q[k])) > REF_TOL]
        if p.get("shape", "rect") != q.get("shape", "rect"):
            bad.append("shape")
        if abs(float(p.get("rot", 0)) - float(q.get("rot", 0))) % 180 > REF_TOL:
            bad.append("rot")
        if bad:
            errs.append(f"pads[{p['name']}]: 원본과 다름 {', '.join(bad)} (우리 {[p.get(k) for k in bad]}, 원본 {[q.get(k) for k in bad]})")
    errs += [f"pads[{q['name']}]: 원본에는 있는데 빠짐" for q in pool]
    return errs


def _source(dims, base):
    """원본 출처 검사. kicad|vendor(.kicad_mod)는 원본 파일을 다시 읽어 패드를 대조, datasheet는 Codex 대조 기록(fp_diff.json) 필수."""
    src = dims.get("source")
    if not isinstance(src, dict) or src.get("kind") not in KINDS:
        return ["source 없음: {kind: kicad|vendor|datasheet, file, date} 필요 (원본 우선: KiCad 라이브러리 → 제조사 파일 → 데이터시트)"]
    if src["kind"] in ("kicad", "vendor") and str(src.get("file", "")).endswith(".kicad_mod"):
        f = Path(src["file"])
        if not f.is_absolute() and base is not None:
            f = Path(base) / f
        if not f.is_file():
            return [f"source.file 없음: {src.get('file')}"]
        return _match(dims.get("pads") or [], footprint.from_kicad(f)["pads"])
    errs = []
    if src["kind"] == "datasheet":
        for p in dims.get("pads") or []:
            if not p.get("p"):
                errs.append(f"pads[{p['name']}]: 출처 쪽 없음")
        for i, h in enumerate(dims.get("holes") or []):
            if not h.get("p"):
                errs.append(f"holes[{i}]: 출처 쪽 없음")
    if base is not None and src["kind"] != "kicad":  # 손으로 옮긴 값: Codex 독립 판독과 같아야 통과
        f = Path(base) / f"{dims['mpn']}.fp_diff.json"
        if not f.is_file():
            errs.append(f"Codex 대조 기록 없음: {f.name} (codex.footprint 요청)")
        else:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return errs + [f"{f.name} 읽기 실패"]
            errs += _unresolved(d, f.name)
    return errs


def _unresolved(d, name):
    """불일치·미추출마다 판정 기록 resolved[{name, key(미추출이면 생략), why}]이 있어야 통과.
    why에는 도면 치수 계산식(예: (5.2+3.1)/4 = 2.075, p2)을 쓴다. Codex 쪽이 맞으면 dims를 고치고 codex.footprint를 다시 한다.
    판정은 부품 모델 승인 카드에서 사용자가 최종 확인한다 (2026-12-08 사용자 결정: Codex 판독도 틀림 — SKRP 실측)."""
    done = {(str(r.get("name")), r.get("key")) for r in d.get("resolved") or [] if str(r.get("why") or "").strip()}
    left = [f"{m['name']}.{m['key']}" for m in d.get("mismatch") or [] if (str(m["name"]), m["key"]) not in done]
    left += [f"{n}(미추출)" for n in d.get("missing") or [] if (str(n), None) not in done]
    return [f"Codex 대조 미판정 {len(left)}건: {', '.join(left[:8])} — {name} resolved[]에 근거(why) 기록"] if left else []


def check(dims, dxf=None, base=None):
    """base = dims.yaml이 있는 폴더 (원본 상대 경로·Codex 대조 기록을 찾는다). None이면 대조 기록 검사는 건너뛴다."""
    if errs := _fields(dims):
        return errs
    pads = dims.get("pads") or []
    for i, b in enumerate(dims.get("body") or []):
        if not b.get("p"):
            errs.append(f"body[{i}]: 출처 쪽 없음")
    for i, o in enumerate(dims.get("openings") or []):
        if not o.get("p"):
            errs.append(f"openings[{i}]: 출처 쪽 없음")
    if not pads:
        return errs + ["pads 없음"]
    errs += _source(dims, base)
    holes = dims.get("holes") or []
    x0, y0, x1, y1 = footprint.land_extent(pads, holes)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if abs(cx) > TOL or abs(cy) > TOL:
        errs.append(f"원점이 랜드 패턴 바깥 사각형 중심 아님 ({cx + 0:.3f}, {cy + 0:.3f})")
    if dims.get("pin1") not in {p["name"] for p in pads}:
        errs.append(f"pin1 {dims.get('pin1')} 패드 없음")
    if not dims.get("silk"):
        errs.append("silk 없음: 실크(외형선, 선폭 0.2)를 넣는다")
    if dxf is not None:
        if not Path(dxf).is_file():
            return errs + ["dxf 파일 없음"]
        ents = {e.dxf.layer for e in ezdxf.readfile(dxf).modelspace()}
        want = {"BODY", "PADS", "CENTER", "PIN1", "SILK"} | ({"HOLES"} if holes else set()) \
            | ({"DRILL"} if any(p.get("drill") for p in pads) else set()) | ({"OPENING"} if dims.get("openings") else set())
        if missing := (want - ents):
            errs.append(f"dxf 레이어 없음: {sorted(missing)}")
        near = lambda x, y, pts: any(abs(x - g[0]) <= TOL and abs(y - g[1]) <= TOL for g in pts)
        got = _pad_centers_dxf(dxf)
        for p in pads:
            if not near(p["x"], p["y"], got):
                errs.append(f"pads[{p['name']}]: dxf와 좌표 불일치")
        got = _holes_dxf(dxf)
        for i, h in enumerate(holes):
            if not near(h["x"], h["y"], got):
                errs.append(f"holes[{i}]: dxf와 좌표 불일치")
        got = _holes_dxf(dxf, "OPENING")
        for i, o in enumerate(dims.get("openings") or []):  # I2: 겹침 예외를 주는 원은 dims와 정확히 같아야 한다
            if not any(abs(o["x"] - g[0]) <= TOL and abs(o["y"] - g[1]) <= TOL and abs(o["dia"] / 2 - g[2]) <= TOL for g in got):
                errs.append(f"openings[{i}]: dxf OPENING 원과 불일치")
    return errs


def _files(mpn, folder):
    return [Path(folder) / f"{mpn}{s}" for s in (".step", ".dxf", ".dims.yaml")]


def _valid(mpn, folder):
    step, dxf, dy = _files(mpn, folder)
    if not all(f.is_file() for f in (step, dxf, dy)):
        return False
    try:
        return not check(yaml.safe_load(dy.read_text(encoding="utf-8")), dxf, base=folder)
    except (yaml.YAMLError, ezdxf.DXFError, OSError, KeyError, TypeError, AttributeError, ValueError, IndexError):
        return False


def find_library(mpn):
    """세 파일이 모두 있고 check를 통과할 때만 폴더 경로, 아니면 None."""
    folder = LIB / mpn
    return folder if _valid(mpn, folder) else None


def register(mpn, src_dir):
    """src_dir의 세 파일을 검사 후 공용 라이브러리로 복사. 검사 실패 시 ValueError."""
    if not _valid(mpn, src_dir):
        raise ValueError(f"{mpn}: 세 파일이 없거나 검사 실패")
    dst = LIB / mpn
    if Path(src_dir).resolve() == dst.resolve():
        return dst
    if dst.exists():  # 덮어쓰기 전 백업: 삭제 대신 _trash로 이동
        trash = LIB / "_trash"
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst), str(trash / f"{mpn}_{datetime.now():%y%m%d-%H%M%S}"))
    dst.mkdir(parents=True, exist_ok=True)
    for f in _files(mpn, src_dir) + [Path(src_dir) / f"{mpn}.fp_diff.json"]:
        if f.is_file():
            shutil.copy2(f, dst / f.name)
    return dst


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["find"] and len(a) == 2:
        f = find_library(a[1])
        print(f or "없음")
        sys.exit(0 if f else 1)
    if a[:1] == ["register"] and len(a) == 3:
        try:
            print(register(a[1], a[2]))
        except ValueError as ex:
            print(ex)
            sys.exit(1)
        sys.exit(0)
    e = check(yaml.safe_load(Path(a[0]).read_text(encoding="utf-8")), a[1] if len(a) > 1 else None, base=Path(a[0]).parent)
    print(chr(10).join(e) or "통과")
    sys.exit(1 if e else 0)
