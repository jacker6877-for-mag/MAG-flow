"""부품 랜드 패턴 원본 가져오기 (원칙: 원본 라이브러리 우선, 2026-12-08 사용자).
사용: python scripts/footprint.py find <검색어>                       KiCad 설치 라이브러리에서 풋프린트 이름 찾기
     python scripts/footprint.py kicad <.kicad_mod 경로|라이브러리:이름> <dims.yaml>
         dims.yaml의 pads·holes·silk·pin1·source·origin_shift를 원본으로 채운다 (mpn·datasheet·body는 그대로 둔다).
좌표: KiCad(Y 아래 +) → dims(Y 위 +). 원점 = 랜드 패턴(패드·드릴·구멍) 가장 바깥 사각형의 정가운데.
"""
import math
import re
import sys
from datetime import date
from pathlib import Path

import yaml

KICAD_FP = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")  # 시험에서 바꿀 수 있음
SILK_W = 0.2  # 실크 선폭 (사용자 원칙)


# ---- s-expression ----

def _sexpr(text):
    tokens = re.findall(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()"]+', text)
    stack, cur = [], []
    for t in tokens:
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1] if t.startswith('"') else t)
    return cur[0]


def _get(node, key):
    return next((c for c in node if isinstance(c, list) and c and c[0] == key), None)


def _all(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def _f(v):
    return float(v)


# ---- KiCad → dims ----

def _pad(node):
    name, kind, shape = node[1], node[2], node[3]
    at = _get(node, "at")
    size = _get(node, "size")
    pad = {"name": name, "x": _f(at[1]), "y": -_f(at[2]), "w": _f(size[1]), "h": _f(size[2]),
           "shape": {"roundrect": "roundrect", "circle": "circle", "oval": "oval"}.get(shape, "rect"),
           "rot": _f(at[3]) if len(at) > 3 else 0.0,
           "type": {"smd": "smd", "thru_hole": "tht", "np_thru_hole": "npth"}.get(kind, kind)}
    if pad["shape"] == "roundrect" and (rr := _get(node, "roundrect_rratio")):
        pad["rratio"] = _f(rr[1])
    if d := _get(node, "drill"):
        vals = [v for v in d[1:] if not isinstance(v, list)]
        pad["drill"] = {"w": _f(vals[1]), "h": _f(vals[2])} if vals[0] == "oval" else {"dia": _f(vals[0])}
    return pad


def _silk(node):
    """F.SilkS 그림 하나 → {line|circle|arc|poly}. 다른 레이어는 None."""
    lay = _get(node, "layer")
    if not lay or lay[1] != "F.SilkS":
        return None
    p = lambda k: (_f(_get(node, k)[1]), -_f(_get(node, k)[2]))
    t = node[0]
    if t == "fp_line":
        return {"line": [list(p("start")), list(p("end"))]}
    if t == "fp_rect":
        (x0, y0), (x1, y1) = p("start"), p("end")
        return {"poly": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "closed": True}
    if t == "fp_circle":
        (cx, cy), (ex, ey) = p("center"), p("end")
        return {"circle": {"x": cx, "y": cy, "r": math.dist((cx, cy), (ex, ey))}}
    if t == "fp_arc":
        return {"arc": {"start": list(p("start")), "mid": list(p("mid")), "end": list(p("end"))}}
    if t == "fp_poly":
        pts = [[_f(q[1]), -_f(q[2])] for q in _get(node, "pts") if isinstance(q, list) and q[0] == "xy"]
        return {"poly": pts, "closed": True}
    return None


def pad_extent(pad):
    """패드(회전 포함)·드릴의 바깥 사각형 (x0, y0, x1, y1)."""
    w, h = pad["w"], pad["h"]
    if d := pad.get("drill"):
        w, h = max(w, d.get("w", d.get("dia", 0))), max(h, d.get("h", d.get("dia", 0)))
    t = math.radians(pad.get("rot", 0))
    ew = abs(w * math.cos(t)) + abs(h * math.sin(t))
    eh = abs(w * math.sin(t)) + abs(h * math.cos(t))
    return pad["x"] - ew / 2, pad["y"] - eh / 2, pad["x"] + ew / 2, pad["y"] + eh / 2


def land_extent(pads, holes=()):
    boxes = [pad_extent(p) for p in pads] + [(h["x"] - h["dia"] / 2, h["y"] - h["dia"] / 2, h["x"] + h["dia"] / 2, h["y"] + h["dia"] / 2) for h in holes]
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


def _shift(item, dx, dy):
    if "x" in item:
        item["x"], item["y"] = round(item["x"] + dx, 4), round(item["y"] + dy, 4)
    for k in ("line", "poly"):
        if k in item:
            item[k] = [[round(a + dx, 4), round(b + dy, 4)] for a, b in item[k]]
    if "circle" in item:
        c = item["circle"]
        c["x"], c["y"] = round(c["x"] + dx, 4), round(c["y"] + dy, 4)
    if "arc" in item:
        item["arc"] = {k: [round(v[0] + dx, 4), round(v[1] + dy, 4)] for k, v in item["arc"].items()}


def pin1_name(names):
    for cand in ("1", "A1"):
        if cand in names:
            return cand
    return None


def pin1_mark(pads, pin1):
    """1번 핀 표시: 패드 1 바깥쪽(원점 반대 방향) 0.4mm에 Ø0.6 원 (실크 선폭 0.2)."""
    p = next(q for q in pads if q["name"] == pin1)
    x0, y0, x1, y1 = pad_extent(p)
    vx, vy = (p["x"], p["y"]) if (p["x"], p["y"]) != (0, 0) else (-1.0, 0.0)
    if abs(vx) >= abs(vy):
        return {"x": round((x0 - 0.7) if vx < 0 else (x1 + 0.7), 4), "y": p["y"], "r": 0.3}
    return {"x": p["x"], "y": round((y0 - 0.7) if vy < 0 else (y1 + 0.7), 4), "r": 0.3}


def from_kicad(path):
    """.kicad_mod → {pads, holes, silk, pin1, pin1_mark, origin_shift, source}. 원점은 랜드 패턴 바깥 사각형 중심."""
    path = Path(path)
    root = _sexpr(path.read_text(encoding="utf-8"))
    pads, holes = [], []
    for n in _all(root, "pad"):
        p = _pad(n)
        if p["type"] == "npth" and p["shape"] == "circle":
            holes.append({"x": p["x"], "y": p["y"], "dia": p.get("drill", {}).get("dia", p["w"])})
        else:
            pads.append(p)
    silk = [s for n in root[1:] if isinstance(n, list) and (s := _silk(n))]
    x0, y0, x1, y1 = land_extent(pads, holes)
    dx, dy = -(x0 + x1) / 2, -(y0 + y1) / 2
    for it in pads + holes + silk:
        _shift(it, dx, dy)
    pin1 = pin1_name({p["name"] for p in pads})
    out = {"pads": pads, "holes": holes, "silk": silk, "pin1": pin1,
           "origin_shift": [round(dx, 4), round(dy, 4)],  # KiCad 원점 → 우리 원점 (Y 위 기준). KiCad 3D 모델도 이만큼 옮긴다
           "source": {"kind": "kicad", "file": path.as_posix(), "footprint": root[1], "date": date.today().isoformat()}}
    if pin1:
        out["pin1_mark"] = pin1_mark(pads, pin1)
    model = _get(root, "model")
    if model:
        out["source"]["model"] = model[1]
    return out


def _eff(p):
    """회전을 반영한 x·y 방향 크기 (90°·270°면 w↔h)."""
    if round(float(p.get("rot") or 0)) % 180 == 90:
        return {**p, "w": p["h"], "h": p["w"]}
    return p


def diff(ours, theirs, tol=0.01):
    """두 패드 목록 대조 (각자 랜드 패턴 중심으로 옮긴 뒤 이름별 가장 가까운 것끼리). {same, mismatch[], missing[]}."""
    def centered(pads):
        x0, y0, x1, y1 = land_extent(pads)
        return [{**p, "x": p["x"] - (x0 + x1) / 2, "y": p["y"] - (y0 + y1) / 2} for p in pads]
    a, pool = centered(ours), centered(theirs) if theirs else []
    out = {"same": 0, "mismatch": [], "missing": []}
    for p in a:
        cand = [q for q in pool if str(q.get("name")) == str(p["name"])]
        if not cand:
            out["missing"].append(p["name"])
            continue
        q = min(cand, key=lambda q: math.dist((p["x"], p["y"]), (q["x"], q["y"])))
        pool.remove(q)
        p, q = _eff(p), _eff(q)  # 회전 90°인 w×h와 회전 0인 h×w는 같은 패드 (Espressif 원본 대조, 2026-12-08)
        bad = [k for k in ("x", "y", "w", "h") if abs(float(p[k]) - float(q[k])) > tol]
        if bad:
            out["mismatch"] += [{"name": p["name"], "key": k, "ours": round(p[k], 4), "codex": round(float(q[k]), 4)} for k in bad]
        else:
            out["same"] += 1
    return out


def resolve(ref):
    """'라이브러리:이름' 또는 파일 경로 → .kicad_mod 경로."""
    if Path(ref).is_file():
        return Path(ref)
    lib, _, name = ref.partition(":")
    f = KICAD_FP / f"{lib}.pretty" / f"{name}.kicad_mod"
    if not f.is_file():
        raise FileNotFoundError(f"풋프린트 없음: {ref}")
    return f


def find(query):
    """설치 라이브러리에서 이름에 검색어(대소문자 무시, 공백으로 나눈 모든 단어)가 들어간 풋프린트 '라이브러리:이름' 목록."""
    words = [w.lower() for w in query.split()]
    return sorted(f"{f.parent.stem}:{f.stem}" for f in KICAD_FP.glob("*.pretty/*.kicad_mod")
                  if all(w in f.stem.lower() for w in words))


def apply(dims, fp):
    """dims에 원본 값을 덮어쓴다. 데이터시트 쪽 번호(p)는 원본 파일이 출처이므로 넣지 않는다."""
    keep = {k: v for k, v in dims.items() if k not in ("pads", "holes", "silk", "pin1", "pin1_mark", "source", "origin_shift")}
    return {**keep, **fp}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["find"] and len(a) >= 2:
        hits = find(" ".join(a[1:]))
        print("\n".join(hits) or "없음")
        sys.exit(0 if hits else 1)
    if a[:1] == ["kicad"] and len(a) == 3:
        dy = Path(a[2])
        dims = yaml.safe_load(dy.read_text(encoding="utf-8")) if dy.is_file() else {}
        new = apply(dims or {}, from_kicad(resolve(a[1])))
        dy.write_text(yaml.safe_dump(new, allow_unicode=True, sort_keys=False), encoding="utf-8")
        print(f"쓴 파일: {dy} (패드 {len(new['pads'])}, 구멍 {len(new['holes'])}, 실크 {len(new['silk'])})")
        sys.exit(0)
    sys.exit(__doc__)
