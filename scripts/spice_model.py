"""데이터시트로 만든 SPICE 모델(shared/spice/<mpn>/ds/) 도구.
사용: python scripts/spice_model.py lint <ds 폴더>
      python scripts/spice_model.py check <ds 폴더> --work <폴더>
      python scripts/spice_model.py status <ds 폴더> [--class rail,threshold] [--accept-limits id1,id2]
      python scripts/spice_model.py crosscheck <ds 폴더> --work <폴더>
lint: 모델의 모든 값이 쪽 번호 있는 추출 줄에서 왔는지 기계로 확인한다.
check: checks.yaml의 데이터시트 시험 조건을 ngspice로 돌려 표 값과 대조하고 분류별로 model.yaml에 기록한다.
status: 검수 기록이 지금 파일과 맞는지(none|pass|fail|stale)와 분류별 상태.
crosscheck: 같은 회로를 공식 모델로도 돌려 차이와 공식 모델 쪽 불일치를 낸다(판정에 영향 없음).
종료 코드: lint·check 0 = 정상, 1 = 문제·실패, 2 = 폴더·파일을 못 읽음. status는 pass면 0 아니면 1. crosscheck는 0(못 읽으면 2).
"""
import argparse
import ast
import hashlib
import math
import operator
import re
import shutil
import sys
from datetime import date
from pathlib import Path

import yaml

try:
    from scripts import spice_run
except ImportError:  # python scripts/spice_model.py 로 직접 실행
    import spice_run

TABLES = ("abs_max", "recommended", "electrical", "thermal", "pin")
VALS = ("min", "typ", "max")
FILES = {"extract": "extract.yaml", "model": "model.yaml", "checks": "checks.yaml"}
CLASSES = ("rating", "rail", "startup", "threshold", "protection", "setting", "budget", "power", "signal")
KINDS = ("ds_conflict", "undefined_spec", "known_limit")  # on_mismatch.kind = 미리 선언하는 불일치 성격
LIMIT_TOL_PCT = 0.1  # le·ge에서 한계 쪽으로 넘어가도 되는 고정 폭


def load(ds_dir):
    """{"extract","model","checks"}: 없는 파일은 None. YAML 오류는 파일 이름을 넣은 ValueError."""
    out = {}
    for key, name in FILES.items():
        p = Path(ds_dir) / name
        if not p.is_file():
            out[key] = None
            continue
        try:
            out[key] = yaml.safe_load(p.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
            raise ValueError(f"{name}을 읽을 수 없음: {e}") from e
    return out


def _blank(x):
    return not isinstance(x, str) or not x.strip()


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _page_ok(pg):
    return isinstance(pg, int) and not isinstance(pg, bool) and pg >= 1


def _extract_problems(ex):
    """(문제 목록, {id: 줄 또는 곡선}, 표 줄 id 집합)"""
    if not isinstance(ex, dict):
        return ["extract.yaml 최상위가 매핑이 아님"], {}, set()
    out, ids, rows = [], {}, set()
    if _blank(ex.get("mpn")):
        out.append("extract: mpn 없음")
    ds = ex.get("datasheet")
    for k in ("doc", "file"):
        if not isinstance(ds, dict) or _blank(ds.get(k)):
            out.append(f"extract: datasheet.{k} 없음")
    rl = ex.get("rows")
    if not isinstance(rl, list) or not rl:
        out.append("extract: rows가 비었거나 목록이 아님")
        rl = []
    for n, r in enumerate(rl):
        tag = f"rows[{n}]"
        if not isinstance(r, dict):
            out.append(f"extract: {tag}가 매핑이 아님")
            continue
        rid = r.get("id")
        if _blank(rid):
            out.append(f"extract: {tag}에 id 없음")
        else:
            tag = rid
            if rid in ids:
                out.append(f"extract: id 중복: {rid}")
            ids[rid] = r
            rows.add(rid)
        if r.get("table") not in TABLES:
            out.append(f"extract: {tag}.table이 {'|'.join(TABLES)}이 아님: {r.get('table')!r}")
        if not _page_ok(r.get("page")):
            out.append(f"extract: {tag}.page가 1 이상의 정수가 아님: {r.get('page')!r}")
        if _blank(r.get("unit")):
            out.append(f"extract: {tag}.unit이 비었음 (단위 없는 값은 \"-\")")
        if "undefined" in r and _blank(r["undefined"]):
            out.append(f"extract: {tag}.undefined는 비어 있지 않은 사유 문자열이어야 함: {r['undefined']!r}")
        vals = [r.get(k) for k in VALS]
        if all(v is None for v in vals):
            out.append(f"extract: {tag}의 min·typ·max가 모두 null")
        out += [f"extract: {tag}.{k}가 숫자가 아님: {v!r}" for k, v in zip(VALS, vals) if v is not None and not _num(v)]
    cl = ex.get("curves")
    if cl is not None and not isinstance(cl, list):
        out.append("extract: curves가 목록이 아님")
        cl = []
    for n, c in enumerate(cl or []):
        tag = f"curves[{n}]"
        if not isinstance(c, dict):
            out.append(f"extract: {tag}가 매핑이 아님")
            continue
        cid = c.get("id")
        if _blank(cid):
            out.append(f"extract: {tag}에 id 없음")
        else:
            tag = cid
            if cid in ids:
                out.append(f"extract: id 중복: {cid}")
            ids[cid] = c
        if not _page_ok(c.get("page")):
            out.append(f"extract: {tag}.page가 1 이상의 정수가 아님: {c.get('page')!r}")
        pts = c.get("points")
        if not (isinstance(pts, list) and len(pts) >= 2 and all(isinstance(p, list) and len(p) == 2 and all(_num(v) for v in p) for p in pts)):
            out.append(f"extract: {tag}.points가 숫자 쌍 2개 이상이 아님")
    return out, ids, rows


def _param_problems(name, p, ids, rowids):
    if not isinstance(p, dict):
        return [f"model: {name}이 매핑이 아님"]
    out, rows = [], p.get("rows")
    if not isinstance(rows, list) or not rows:
        return [f"model: {name}.rows가 비었음 (근거 줄 없는 값)"]
    out += [f"model: {name}이 extract에 없는 id를 가리킴: {r!r}" for r in rows if not (isinstance(r, str) and r in ids)]
    vals = {k: p.get(k) for k in VALS}
    if all(v is None for v in vals.values()):
        out.append(f"model: {name}의 min·typ·max가 모두 없음")
    out += [f"model: {name}.{k}가 유한한 숫자가 아님: {v!r}" for k, v in vals.items() if v is not None and not _num(v)]
    if "derive" in p:
        if _blank(p["derive"]):
            out.append(f"model: {name}.derive는 비어 있지 않은 문자열이어야 함: {p['derive']!r}")
        return out
    if len(rows) != 1:
        return out + [f"model: {name}은 derive가 없으므로 rows가 하나여야 함"]
    if not (isinstance(rows[0], str) and rows[0] in rowids):
        # 없는 id는 위에서 이미 보고했고, 곡선은 값 대조가 불가능하다
        if isinstance(rows[0], str) and rows[0] in ids:
            out.append(f"model: {name}은 derive 없이 곡선 {rows[0]}을 가리킴 (표 줄만 가능)")
        return out
    row = ids[rows[0]]
    for k, v in vals.items():
        b = row.get(k)
        if v is None or not _num(v):
            continue
        if not (_num(b) and abs(v - b) <= 1e-9 * max(1, abs(b))):
            out.append(f"model: {name}.{k}={v!r}이 줄 {rows[0]}의 {k}={b!r}과 다름")
    return out


def _lib_problems(text, model):
    sub = model.get("subckt")
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        t = ln.split()
        if len(t) >= 2 and t[0].lower() == ".subckt" and t[1].lower() == str(sub).lower():
            toks = ln.split(";")[0].split()  # ';' 뒤는 주석
            for nxt in lines[i + 1:]:
                if not nxt.lstrip().startswith("+"):
                    break
                toks += nxt.lstrip()[1:].split(";")[0].split()
            break
    else:
        return [f"model.lib: .subckt {sub} 줄이 없음"]
    line = " ".join(toks[2:])
    head, _, tail = re.split(r"(params:)", line, maxsplit=1, flags=re.I) if re.search("params:", line, re.I) else (line, "", "")
    out = []
    pins = model.get("pins")
    if len(head.split()) != (len(pins) if isinstance(pins, list) else -1):
        out.append(f"model.lib: .subckt 핀 {len(head.split())}개, model.yaml pins {len(pins) if isinstance(pins, list) else 0}개")
    defaults = {n.lower(): v for n, v in re.findall(r"(\w+)\s*=\s*(\S+)", tail)}
    have = set(defaults)
    params = model.get("params") if isinstance(model.get("params"), dict) else {}
    want = {str(n).lower() for n in params}
    out += [f"model.lib: params에 {n}= 이 없음" for n in sorted(want - have)]
    out += [f"model.lib: .subckt에만 있는 파라미터 {n} (model.yaml에 없음)" for n in sorted(have - want)]
    for n, pr in params.items():
        v = defaults.get(str(n).lower())
        if v is None or not isinstance(pr, dict):
            continue
        try:
            d = float(v)
            if not math.isfinite(d):
                raise ValueError
        except ValueError:
            out.append(f"model.lib: {n}의 기본값 {v!r}이 숫자가 아님 (식·중괄호·SI 접미사 불가)")
            continue
        ref = [pr.get("typ")] if pr.get("typ") is not None else [pr.get("min"), pr.get("max")]
        if not any(_num(r) and abs(d - r) <= 1e-9 * max(1, abs(r)) for r in ref):
            out.append(f"model.lib: {n}의 기본값 {v}이 model.yaml의 {'typ' if pr.get('typ') is not None else 'min·max'}와 다름")
    return out


def lint(ds_dir):
    """문제 목록(빈 목록 = 정상). 모양이 어긋난 입력에도 예외를 내지 않는다."""
    ds_dir = Path(ds_dir)
    try:
        d = load(ds_dir)
    except ValueError as e:
        return [str(e)]
    lib = ds_dir / "model.lib"
    out = [f"{FILES[k]} 없음" for k in ("extract", "model") if d[k] is None]
    if not lib.is_file():
        out.append("model.lib 없음")
    if d["extract"] is None or d["model"] is None:
        return out
    p, ids, rowids = _extract_problems(d["extract"])
    out += p
    m = d["model"]
    if not isinstance(m, dict):
        return out + ["model.yaml 최상위가 매핑이 아님"]
    if isinstance(d["extract"], dict) and m.get("mpn") != d["extract"].get("mpn"):
        out.append(f"model: mpn {m.get('mpn')!r}이 extract의 {d['extract'].get('mpn')!r}과 다름")
    out += [f"model: {k} 없음" for k in ("subckt", "file") if _blank(m.get(k))]
    if not _blank(m.get("file")) and m["file"] != "model.lib":
        out.append(f"model: file은 model.lib여야 함: {m['file']!r}")
    if not isinstance(m.get("pins"), list) or not m["pins"]:
        out.append("model: pins가 비었음")
    params = m.get("params")
    if not isinstance(params, dict):
        out.append("model: params가 매핑이 아님")
    else:
        low = [str(n).lower() for n in params]
        out += [f"model: params 이름이 대소문자만 다르게 중복: {n}" for n in sorted(set(low)) if low.count(n) > 1]
        for name, pr in params.items():
            out += _param_problems(name, pr, ids, rowids)
    if "limits" not in m:
        out.append("model: limits 키 없음 (없으면 빈 목록)")
    elif not isinstance(m["limits"], list):
        out.append("model: limits가 목록이 아님")
    else:
        lids = []
        for n, lm in enumerate(m["limits"]):
            if not isinstance(lm, dict) or _blank(lm.get("id")) or _blank(lm.get("text")):
                out.append(f"model: limits[{n}]가 {{id: 문자열, text: 비어 있지 않은 문자열}}이 아님: {lm!r}")
            elif lm["id"] in lids:
                out.append(f"model: limits id 중복: {lm['id']}")
            else:
                lids.append(lm["id"])
    if lib.is_file() and not _blank(m.get("subckt")):
        try:
            out += _lib_problems(lib.read_text(encoding="utf-8"), m)
        except (OSError, UnicodeDecodeError) as e:
            return out + [f"model.lib를 읽을 수 없음: {e}"]
    return out


def corner(model, pick):
    """{파라미터: 값}. pick이 "min"|"typ"|"max"면 모두 그 칸, dict면 적힌 것만 그 칸이고 나머지는 typ. 빈 칸은 typ로."""
    return {name: _pick(name, p, pick if isinstance(pick, str) else pick.get(name, "typ")) for name, p in model["params"].items()}


def _pick(name, p, col):
    v = p.get(col) if p.get(col) is not None else p.get("typ")
    if v is None:
        raise ValueError(f"{name}: {col} 칸과 typ가 모두 없음")
    return v


BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
FUNCS = {"min": min, "max": max, "abs": abs}


def _formula(expr, names):
    """허용 문법(숫자, 이름, + - * / **, 단항 -, 괄호, min max abs)만 계산한다. 그 밖은 ValueError."""
    if not isinstance(expr, str):
        raise ValueError(f"formula가 문자열이 아님: {expr!r}")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"식 문법 오류: {e.msg}") from None
    except (RecursionError, MemoryError):
        raise ValueError("식이 너무 깊거나 큼") from None

    def ev(n):
        if isinstance(n, ast.Constant) and _num(n.value):
            return float(n.value)  # 정수 거듭제곱이 끝없이 커지지 않게
        if isinstance(n, ast.Name):
            if n.id not in names:
                raise ValueError(f"이름 {n.id}이 rows·consts에 없음")
            return float(names[n.id])
        if isinstance(n, ast.BinOp) and type(n.op) in BINOPS:
            v = BINOPS[type(n.op)](ev(n.left), ev(n.right))
            if isinstance(v, complex):  # 음수의 분수 거듭제곱 — abs()로 실수가 되어도 거부
                raise ValueError(f"식 중간값이 복소수: {ast.unparse(n)}")
            return v
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and n.args and not n.keywords:
            return FUNCS[n.func.id](*map(ev, n.args))
        raise ValueError(f"허용하지 않는 식: {ast.unparse(n)}")
    try:
        v = ev(tree.body)
    except (ArithmeticError, TypeError) as e:
        raise ValueError(f"식 계산 실패: {e}") from None
    except (RecursionError, MemoryError):
        raise ValueError("식이 너무 깊거나 큼") from None
    if not _num(v):
        raise ValueError(f"식 값이 유한한 실수가 아님: {v!r}")
    return v


def _curve_at(curves, src):
    """src = {curve, x} → 그 x에서의 y, {curve, y} → 곡선이 그 y가 되는 x. points 사이 직선 보간, 범위 밖·여러 해는 ValueError."""
    keys = [k for k in ("x", "y") if k in src]
    if not _in(src.get("curve"), curves) or len(keys) != 1 or not _num(src[keys[0]]):
        raise ValueError(f"curve가 extract 곡선 id가 아니거나 x·y 중 숫자 하나가 아님: {src!r}")
    at, pts = src[keys[0]], sorted(curves[src["curve"]]["points"])
    if keys[0] == "x":
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= at <= x1:
                return y0 if x1 == x0 else y0 + (y1 - y0) * (at - x0) / (x1 - x0)
        raise ValueError(f"x={at}이 곡선 {src['curve']}의 points 범위 밖 (외삽 안 함)")
    xs = set()
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if y0 == y1 == at:
            raise ValueError(f"곡선 {src['curve']}이 y={at}에서 평평함 (x가 하나로 정해지지 않음)")
        if min(y0, y1) <= at <= max(y0, y1):  # 꼭짓점은 정확히 그 x로 (이웃 두 구간이 같은 해를 내게)
            xs.add(x0 if at == y0 else x1 if at == y1 else x0 + (x1 - x0) * (at - y0) / (y1 - y0))
    if len(xs) != 1:
        raise ValueError(f"곡선 {src['curve']}이 y={at}을 {'지나지 않음' if not xs else '여러 번 지남'}")
    return xs.pop()


def _in(x, d):
    return isinstance(x, str) and x in d


def _cell(rows, rid, col):
    if not _in(rid, rows) or col not in VALS:
        raise ValueError(f"row가 extract 표 줄이 아니거나 col이 min|typ|max가 아님: {rid!r}.{col!r}")
    if not _num(rows[rid].get(col)):
        raise ValueError(f"칸 {rid}.{col}이 비었음")
    return rows[rid][col]


def _expected(ex, model, rows, curves):
    """scale 적용 전 기대값. 형식이 틀리면 ValueError."""
    if not isinstance(ex, dict):
        raise ValueError("매핑이 아님")
    if set(ex) == {"row", "col"}:
        return _cell(rows, ex["row"], ex["col"])
    if "value" in ex:
        raise ValueError("value는 x 또는 y로 바꿀 것 (곡선 값은 도구가 points에서 읽음)")
    if set(ex) in ({"curve", "x"}, {"curve", "y"}):
        return _curve_at(curves, ex)
    if "formula" not in ex or not set(ex) <= {"formula", "rows", "consts"}:
        raise ValueError(f"formula | {{row, col}} | {{curve, x|y}} 중 하나가 아님: {ex!r}")
    rs, cs = ex.get("rows", {}), ex.get("consts", {})
    if not isinstance(rs, dict) or not isinstance(cs, dict):
        raise ValueError("rows·consts가 매핑이 아님")
    names = {}
    for k, r in rs.items():
        if isinstance(r, dict) and set(r) == {"row", "col"}:
            names[k] = _cell(rows, r["row"], r["col"])
        elif isinstance(r, dict) and set(r) == {"param", "corner"} and _in(r["param"], model["params"]) and r["corner"] in VALS:
            names[k] = _pick(r["param"], model["params"][r["param"]], r["corner"])
        else:
            raise ValueError(f"rows.{k}가 {{row, col}} 또는 {{param, corner}}가 아님: {r!r}")
    for k, v in cs.items():
        if not _num(v) or k in names:
            raise ValueError(f"consts.{k}가 숫자가 아니거나 rows와 이름이 겹침: {v!r}")
        names[k] = v
    return _formula(ex["formula"], names)


# 줄 머리만 본다: 제목 줄(Circuit: * …)의 글자나, 동적 gmin만 실패하고 다음 단계가 성공한 경우는 걸리지 않게
DC_FAIL = re.compile(r"(?im)^\s*(warning:\s*source stepping failed|note:\s*transient op started)")
INCLUDE = re.compile(r"^\.(include|inc|lib)\b\s*(\S*)", re.I)


def _deck_problems(tag, key, rel, ds_dir):
    """회로 틀은 checks/ 안에만(해시 대상), {MODEL}·{PARAMS} 필수, 포함 줄은 {MODEL}만."""
    if _blank(rel) or Path(rel).is_absolute() or Path(rel).drive or ".." in Path(rel).parts:
        return [f"{tag}: {key}는 checks/ 아래 상대 경로여야 함: {rel!r}"]
    p = (Path(ds_dir) / rel).resolve()
    if not p.is_relative_to((Path(ds_dir) / "checks").resolve()):
        return [f"{tag}: {key}는 checks/ 아래 상대 경로여야 함: {rel!r}"]
    if not p.is_file():
        return [f"{tag}: {key} 파일 없음: {rel!r}"]
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [f"{tag}: {key}를 읽을 수 없음: {e}"]
    out = [f"{tag}: {key}에 {ph} 자리가 없음" for ph in ("{MODEL}", "{PARAMS}") if ph not in text]
    for ln in text.splitlines():
        m = INCLUDE.match(ln.lstrip())
        if m and m.group(2).strip("\"'") != "{MODEL}":
            out.append(f"{tag}: {key}의 포함 줄은 {{MODEL}}만 가리켜야 함: {ln.strip()}")
    return out


def _validate(ds_dir, work):
    """(문제 목록, load 결과, checks 목록, 표 줄, 곡선). 문제가 있으면 아무것도 실행하지 않는다."""
    ds_dir = Path(ds_dir)
    if Path(work).resolve().is_relative_to(ds_dir.resolve()):
        return [f"work 폴더가 ds 폴더 안에 있음 (해시 대상을 더럽힘): {work}"], None, None, None, None
    problems = lint(ds_dir)
    if problems:
        return problems, None, None, None, None
    d = load(ds_dir)
    cl = d["checks"].get("checks") if isinstance(d["checks"], dict) else None
    if not isinstance(cl, list) or not cl:
        return ["checks.yaml이 없거나 checks가 비었음"], d, None, None, None
    rows = {r["id"]: r for r in d["extract"]["rows"]}
    curves = {c["id"]: c for c in d["extract"].get("curves") or []}
    seen = set()
    for n, c in enumerate(cl):
        problems += _item_problems(n, c, ds_dir, d["model"], rows, curves, seen)
    return problems, d, cl, rows, curves


def _om_problems(tag, om, ex, model, rows, curves):
    """on_mismatch는 근거(표 줄·곡선·한계 id)가 실제로 있어야 한다."""
    if not isinstance(om, dict) or om.get("kind") not in KINDS:
        return [f"{tag}: on_mismatch.kind가 {'|'.join(KINDS)}가 아님: {om!r}"]
    if om["kind"] == "known_limit":
        ids = [lm["id"] for lm in model["limits"]]
        return [] if _in(om.get("limit"), ids) else [f"{tag}: on_mismatch.limit이 model.yaml limits의 id가 아님: {om.get('limit')!r}"]
    row_ex = isinstance(ex, dict) and set(ex) == {"row", "col"}
    curve_ex = isinstance(ex, dict) and set(ex) in ({"curve", "x"}, {"curve", "y"})
    if om["kind"] == "undefined_spec":
        # 정의 없음은 추출 줄에 적힌 사실이어야 한다 (note는 보지 않음)
        if not row_ex or om.get("row") != ex["row"]:
            return [f"{tag}: on_mismatch: undefined_spec은 expect가 {{row, col}}이고 on_mismatch.row가 그 줄일 때만"]
        if _in(ex["row"], rows) and _blank(rows[ex["row"]].get("undefined")):
            return [f"{tag}: on_mismatch: 정의 없는 규격은 extract.yaml의 그 줄에 undefined 사유가 있어야 함"]
        return []
    out = [f"{tag}: on_mismatch.curve_value는 없앰 (곡선 값은 도구가 curve의 x|y로 points에서 읽음)"] if "curve_value" in om else []
    try:
        if row_ex:
            if om.get("row") != ex["row"] or om.get("col", ex["col"]) != ex["col"]:
                out.append(f"{tag}: on_mismatch.row·col이 expect의 줄·칸과 다름")
            _curve_at(curves, om)
        elif curve_ex:
            if om.get("curve") != ex["curve"] or any(k in om and om[k] != ex.get(k) for k in ("x", "y")):
                out.append(f"{tag}: on_mismatch.curve·x·y가 expect의 곡선과 다름")
            _cell(rows, om.get("row"), om.get("col"))
        else:
            out.append(f"{tag}: on_mismatch: ds_conflict는 expect가 {{row, col}} 또는 {{curve, x|y}}일 때만 (식은 안 됨)")
    except ValueError as e:
        out.append(f"{tag}: on_mismatch: {e}")
    return out


def _other(c, rows, curves):
    """ds_conflict의 다른 출처 값(scale 전): expect가 표 칸이면 곡선, 곡선이면 표 칸."""
    ex, om = c["expect"], c["on_mismatch"]
    return _curve_at(curves, om) if set(ex) == {"row", "col"} else _cell(rows, om["row"], om["col"])


def _item_problems(n, c, ds_dir, model, rows, curves, seen):
    if not isinstance(c, dict):
        return [f"checks[{n}]가 매핑이 아님"]
    cid = c.get("id")
    tag = cid if isinstance(cid, str) else f"checks[{n}]"
    out = []
    if not (isinstance(cid, str) and re.fullmatch(r"[\w.-]+", cid)):
        out.append(f"{tag}: id가 폴더 이름으로 쓸 수 있는 글자가 아님: {cid!r}")
    elif cid in seen:
        out.append(f"{tag}: id 중복")
    seen.add(cid)
    if c.get("kind") not in ("input", "behavior"):
        out.append(f"{tag}: kind가 input|behavior가 아님: {c.get('kind')!r}")
    if c.get("class") not in CLASSES:
        out.append(f"{tag}: class가 {'|'.join(CLASSES)}가 아님: {c.get('class')!r}")
    if "graph" in c:
        out.append(f"{tag}: graph는 expect.curve로 바꿀 것")
    out += _deck_problems(tag, "deck", c.get("deck"), ds_dir)
    if "official_deck" in c:
        out += _deck_problems(tag, "official_deck", c["official_deck"], ds_dir)
    if not (isinstance(c.get("measure"), str) and re.fullmatch(r"\w+", c["measure"])):
        out.append(f"{tag}: measure가 이름이 아님: {c.get('measure')!r}")
    if c.get("compare") not in ("eq", "le", "ge"):
        out.append(f"{tag}: compare가 eq|le|ge가 아님: {c.get('compare')!r}")
    else:
        key, other = ("tol_pct", "band_pct") if c["compare"] == "eq" else ("band_pct", "tol_pct")
        if other in c:
            out.append(f"{tag}: {other}는 {'le|ge' if other == 'band_pct' else 'eq'}에만 ({c['compare']}는 {key})")
        if not (_num(c.get(key)) and 0 < c[key] <= 100):
            out.append(f"{tag}: {key}가 0보다 크고 100 이하인 숫자가 아님 (필수): {c.get(key)!r}")
    if not (_num(c.get("scale", 1)) and c.get("scale", 1) > 0):  # 음수면 le/ge가 뒤집힌다
        out.append(f"{tag}: scale이 0보다 큰 유한한 숫자가 아님: {c.get('scale')!r}")
    vs = c.get("vars", {})
    if not isinstance(vs, dict):
        out.append(f"{tag}: vars가 매핑이 아님")
    else:
        out += [f"{tag}: vars의 {k!r}는 이름(문자열)에 숫자 또는 문자열 값이어야 함: {v!r}"
                for k, v in vs.items() if not (isinstance(k, str) and re.fullmatch(r"\w+", k) and (_num(v) or isinstance(v, str)))]
    pick = c.get("corner", "typ")
    if not (pick in VALS or isinstance(pick, dict) and all(k in model["params"] and v in VALS for k, v in pick.items())):
        out.append(f"{tag}: corner가 min|typ|max 또는 {{파라미터: min|typ|max}}가 아님: {pick!r}")
    else:
        try:
            corner(model, pick)
        except ValueError as e:
            out.append(f"{tag}: corner: {e}")
    ex = c.get("expect")
    try:
        _expected(ex, model, rows, curves)
        if c.get("kind") == "behavior" and "formula" in ex:
            # 이름 하나뿐인 식은 입력을 되돌려 보는 것이라 동작 증명이 아니다
            used = {n.id for n in ast.walk(ast.parse(ex["formula"], mode="eval")) if isinstance(n, ast.Name)}
            if len(used & set(ex.get("rows") or {})) < 2:
                out.append(f"{tag}: expect: behavior 식은 추출 줄·파라미터를 둘 이상 써야 함")
    except ValueError as e:
        out.append(f"{tag}: expect: {e}")
    if isinstance(ex, dict) and isinstance(ex.get("consts"), dict) and isinstance(vs, dict):
        # 식과 회로가 다른 조건을 쓰지 않게
        out += [f"{tag}: expect.consts의 {k}={v!r}이 vars의 {vs[k]!r}과 다름" for k, v in ex["consts"].items() if k in vs and vs[k] != v]
    if "on_mismatch" in c:
        out += _om_problems(tag, c["on_mismatch"], ex, model, rows, curves)
    return out


def _required_problems(model, checks, excluded, curves):
    """파라미터의 min·max 코너마다, 파라미터가 가리키는 곡선마다 항목이 있거나 사유 있는 제외가 있어야 한다."""
    need = []
    for name, p in model["params"].items():
        need += [("param", name, k) for k in ("min", "max") if p.get(k) is not None]
        need += [("curve", r) for r in p["rows"] if r in curves and ("curve", r) not in need]

    def covers(c, t):
        if not isinstance(c, dict):
            return False
        if t[0] == "curve":
            return isinstance(c.get("expect"), dict) and c["expect"].get("curve") == t[1]
        pick = c.get("corner", "typ")
        return pick == t[2] or isinstance(pick, dict) and pick.get(t[1]) == t[2]

    def label(t):
        return f"곡선 {t[1]}" if t[0] == "curve" else f"{t[1]} {t[2]}"
    if excluded is None:
        excluded = []
    if not isinstance(excluded, list):
        return ["excluded가 목록이 아님"]
    out, ex_t = [], []
    for n, e in enumerate(excluded):
        keys = set(e) if isinstance(e, dict) else None
        t = (("curve", e["curve"]) if keys == {"curve", "reason"} else
             ("param", e["param"], e["corner"]) if keys == {"param", "corner", "reason"} else None)
        if t is None:
            out.append(f"excluded[{n}]가 {{param, corner, reason}} 또는 {{curve, reason}}이 아님: {e!r}")
            continue
        if _blank(e["reason"]):
            out.append(f"excluded[{n}]: reason이 비었음")
        if t not in need:
            out.append(f"excluded[{n}]: 제외 대상이 필수 항목이 아님: {t[1:]!r}")
        elif any(covers(c, t) for c in checks):
            out.append(f"excluded[{n}]: 이미 항목이 있는 대상을 제외로 적음: {label(t)}")
        ex_t.append(t)
    out += [f"필수 항목 없음: {label(t)}" for t in need if t not in ex_t and not any(covers(c, t) for c in checks)]
    return out


def _new_dir(work, name):
    d, n = Path(work) / name, 2
    while d.exists():
        d, n = Path(work) / f"{name}_{n}", n + 1
    d.mkdir(parents=True)
    return d


def _run_one(run, work, name, tpl, lib, params, vars_, spiceinit, measure):
    """(측정값 또는 None, 오류 설명 또는 None, 실행 폴더). lib을 폴더에 복사하고 {MODEL}은 ../<이름>."""
    d = _new_dir(work, name)
    if not Path(tpl).is_file():
        return None, f"회로 틀 없음: {tpl}", d
    shutil.copy2(lib, d / Path(lib).name)
    text = Path(tpl).read_text(encoding="utf-8").replace("{MODEL}", f"../{Path(lib).name}").replace("{PARAMS}", params)
    for k, v in (vars_ or {}).items():
        if "{" + str(k) + "}" not in text:
            return None, f"회로 틀에 {{{k}}} 자리가 없음", d
        text = text.replace("{" + str(k) + "}", str(v))
    (d / "deck.cir").write_text(text, encoding="utf-8")
    if spiceinit and spiceinit.strip():
        (d / "out").mkdir()
        (d / "out" / spice_run.SPICEINIT).write_text(spiceinit + "\n", encoding="utf-8")
    r = run(d / "deck.cir", d / "out")
    if not r["ok"]:
        return None, "; ".join(r["errors"]) or "실행 실패", d
    # ngspice는 DC 수렴에 실패해도 transient op로 넘어가 틀린 값을 낸다(spice_run은 ok로 본다)
    bad = next((ln.strip() for ln in r["log"].splitlines() if DC_FAIL.search(ln)), None)
    if bad:
        return None, f"DC 수렴 실패(로그: {bad})", d
    found =re.findall(rf"(?im)^\s*{re.escape(str(measure))}\s*=\s*([-+0-9.eE]+)", r["log"])
    try:
        return float(found[-1]), None, d
    except (IndexError, ValueError):
        return None, "측정값 없음", d


def _matches(m, e, how, pct):
    """eq: |m-e| ≤ |e|·pct%. le·ge: 한계 쪽은 LIMIT_TOL_PCT, 반대쪽은 band(pct)% — 고장 난 모델이 한쪽 비교로 통과하지 않게."""
    band, fix = abs(e) * pct / 100, abs(e) * LIMIT_TOL_PCT / 100  # 음수 기대값에서도 뜻이 맞게 절대 폭으로
    if how == "eq":
        return abs(m - e) <= band
    return e - band <= m <= e + fix if how == "le" else e - fix <= m <= e + band


def _pct(c):
    return c["tol_pct"] if c["compare"] == "eq" else c["band_pct"]


def _item_status(c, v, e, rows, curves):
    """match | mismatch | ds_conflict | undefined_spec | known_limit | error. 선언은 어긋났을 때만 쓰인다."""
    if v is None:
        return "error"
    pct = _pct(c)
    if _matches(v, e, c["compare"], pct):
        return "match"
    om = c.get("on_mismatch")
    if om is None:
        return "mismatch"
    if om["kind"] != "ds_conflict":
        return om["kind"]
    # 두 출처(표 칸·곡선)가 실제로 서로 다르고, 측정값이 다른 출처와 맞을 때만 데이터시트 불일치로 인정
    other = _other(c, rows, curves) * c.get("scale", 1)
    real = not _matches(other, e, "eq", pct) and _matches(v, other, "eq", pct)
    return "ds_conflict" if real else "mismatch"


def _class_status(k):
    if k["mismatch"] + k["error"]:
        return "fail"
    if k["known_limit"]:
        return "limited"
    return "input_only" if k["behavior"]["match"] == 0 else "pass"


def _sha(b):
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


SUMMARY = ("result", "classes", "excluded")


def _hashes(ds_dir, model):
    ds_dir = Path(ds_dir)
    rels = ["extract.yaml", "model.lib", "checks.yaml"]
    if (ds_dir / "checks").is_dir():
        rels += sorted(p.relative_to(ds_dir).as_posix() for p in (ds_dir / "checks").rglob("*") if p.is_file())
    out = {r: _sha((ds_dir / r).read_bytes()) for r in rels if (ds_dir / r).is_file()}
    body = {k: v for k, v in model.items() if k != "check"}
    out["model.yaml#body"] = _sha(yaml.safe_dump(body, sort_keys=True, allow_unicode=True).encode("utf-8"))
    rec = model.get("check") if isinstance(model.get("check"), dict) else {}
    # 판정·개수만 손으로 고쳐도 stale이 되게 묶는다
    out["check#summary"] = _sha(yaml.safe_dump({k: rec.get(k) for k in SUMMARY}, sort_keys=True).encode("utf-8"))
    return out


def _params_text(vals):
    return " ".join(f"{n}={v}" for n, v in vals.items())


def check(ds_dir, work, run=spice_run.run, write=True):
    """checks.yaml의 항목을 돌려 기대값과 대조하고 분류별로 모은다. 항목 status는 _item_status."""
    ds_dir = Path(ds_dir)
    problems, d, cl, rows, curves = _validate(ds_dir, work)
    if cl is not None:
        problems += _required_problems(d["model"], cl, d["checks"].get("excluded"), curves)
    if problems:
        return {"ok": False, "result": "fail", "results": [], "classes": {}, "excluded": 0, "problems": problems}
    model = d["model"]
    results, classes = [], {}
    for c in cl:
        expected = _expected(c["expect"], model, rows, curves) * c.get("scale", 1)
        params = _params_text(corner(model, c.get("corner", "typ")))
        v, detail, rd = _run_one(run, work, c["id"], ds_dir / c["deck"], ds_dir / "model.lib", params,
                                 c.get("vars"), model.get("spiceinit"), c["measure"])
        st = _item_status(c, v, expected, rows, curves)
        r = {"id": c["id"], "class": c["class"], "kind": c["kind"], "status": st, "measured": v,
             "expected": expected, "compare": c["compare"], "pct": _pct(c), "dir": str(rd)}
        if detail:
            r["detail"] = detail
        results.append(r)
        k = classes.setdefault(c["class"], {"status": None, "behavior": {"total": 0, "match": 0}, "input": {"total": 0, "match": 0},
                                            **{s: 0 for s in KINDS + ("mismatch", "error")}, "limits": []})
        k[c["kind"]]["total"] += 1
        if st == "match":
            k[c["kind"]]["match"] += 1
        else:
            k[st] += 1
        if st == "known_limit":
            k["limits"] = sorted(set(k["limits"]) | {c["on_mismatch"]["limit"]})
    for k in classes.values():
        k["status"] = _class_status(k)
    result = "fail" if any(k["status"] == "fail" for k in classes.values()) else "pass"
    excluded = len(d["checks"].get("excluded") or [])
    if write:
        model["check"] = {"date": date.today().isoformat(), "result": result, "classes": classes, "excluded": excluded}
        model["check"]["sha256"] = _hashes(ds_dir, model)
        (ds_dir / "model.yaml").write_text(yaml.safe_dump(model, allow_unicode=True, sort_keys=False), encoding="utf-8")
    ok = result == "pass" and any(k["status"] == "pass" for k in classes.values())
    return {"ok": ok, "result": result, "results": results, "classes": classes, "excluded": excluded, "problems": []}


def status(ds_dir, classes=None, accept_limits=()):
    """{"status": none|stale|pass|fail, "classes": {분류: 기록된 상태}, "limits": {분류: [한계 id]}}.
    none = 기록 없음, stale = 기록 뒤 파일이 바뀜 또는 기록을 일관되게 읽을 수 없음.
    limited 분류는 그 limits가 모두 accept_limits 안에 있을 때만 pass로 센다.
    classes를 주면 그 분류가 모두 pass일 때만 pass(기록에 없는 분류는 none), 안 주면 fail 분류 없이 pass 분류가 1개 이상일 때 pass."""
    def out(s, per=None, lim=None):
        return {"status": s, "classes": per or {}, "limits": lim or {}}
    p = Path(ds_dir) / "model.yaml"
    if not p.is_file():
        return out("none")
    try:
        m = yaml.safe_load(p.read_text(encoding="utf-8"))
        rec = m.get("check") if isinstance(m, dict) else "bad"
        if rec is None:
            return out("none")
        if not isinstance(rec, dict) or rec.get("result") not in ("pass", "fail") or rec.get("sha256") != _hashes(ds_dir, m):
            return out("stale")
        # 기록 안의 분류 상태·판정이 개수와 맞아야 한다
        per = {n: k["status"] for n, k in rec["classes"].items()}
        lim = {n: list(k["limits"]) for n, k in rec["classes"].items()}
        if any(_class_status(k) != k["status"] or not isinstance(k["limits"], list) or bool(k["limits"]) != bool(k["known_limit"])
               for k in rec["classes"].values()) or rec["result"] != ("fail" if "fail" in per.values() else "pass"):
            return out("stale")
    except (OSError, UnicodeDecodeError, yaml.YAMLError, AttributeError, KeyError, TypeError):
        return out("stale")
    if classes:
        per, lim = {n: per.get(n, "none") for n in classes}, {n: lim.get(n, []) for n in classes}
    # 받아들인 한계만 걸린 limited 분류는 통과로 센다 (기록된 상태는 그대로 보여 준다)
    eff = ["pass" if s == "limited" and set(lim[n]) <= set(accept_limits) else s for n, s in per.items()]
    ok = all(s == "pass" for s in eff) if classes else "fail" not in eff and "pass" in eff
    return out("pass" if ok else "fail", per, lim)


def crosscheck(ds_dir, work, root=spice_run.ROOT, run=spice_run.run):
    """official_deck이 있는 항목을 데이터시트 모델(typ)과 공식 모델로 돌려 비교한다. 판정에는 쓰지 않는다.
    official_status는 공식 모델 측정값을 그 항목의 expect·compare와 비교한 것(match|mismatch|error)."""
    ds_dir = Path(ds_dir)
    d = load(ds_dir)
    model = d["model"] if isinstance(d["model"], dict) else {}
    off = spice_run.find_model(model.get("mpn"), root, kind="official") if not _blank(model.get("mpn")) else None
    if not off or not Path(off["path"]).is_file():
        return {"skipped": "공식 모델 없음", "results": [], "problems": [], "official_mismatch": []}
    problems, d, cl, rows, curves = _validate(ds_dir, work)
    if problems:
        return {"skipped": None, "results": [], "problems": problems, "official_mismatch": []}
    results = []
    for c in cl:
        if not c.get("official_deck"):
            continue
        r = {"id": c["id"], "ds": None, "official": None, "diff_pct": None, "official_status": "error"}
        try:
            params = _params_text(corner(model, "typ"))
        except ValueError as e:
            r["detail"] = f"데이터시트 모델 typ 코너: {e}"
            results.append(r)
            continue
        r["ds"], e1, _ = _run_one(run, work, f"{c['id']}_ds", ds_dir / c["deck"], ds_dir / "model.lib",
                                  params, c.get("vars"), model.get("spiceinit"), c["measure"])
        r["official"], e2, _ = _run_one(run, work, f"{c['id']}_official", ds_dir / c["official_deck"], off["path"],
                                        "", c.get("vars"), off.get("spiceinit"), c["measure"])
        pick = c.get("corner", "typ")
        if pick != "typ" and not (isinstance(pick, dict) and all(v == "typ" for v in pick.values())):
            r["official_status"] = "n/a"  # 두 모델 모두 typ로 도므로 코너 한계 기대와의 비교는 뜻이 없음
        elif r["official"] is not None:
            e = _expected(c["expect"], model, rows, curves) * c.get("scale", 1)
            r["official_status"] = "match" if _matches(r["official"], e, c["compare"], _pct(c)) else "mismatch"
        if e1 or e2:
            r["detail"] = "; ".join(f"{k}: {e}" for k, e in (("ds", e1), ("official", e2)) if e)
        elif r["official"] == 0:
            r["detail"] = "공식 모델 값이 0"
        else:
            r["diff_pct"] = (r["ds"] - r["official"]) / r["official"] * 100
        results.append(r)
    return {"skipped": None, "results": results, "problems": [],
            "official_mismatch": [r["id"] for r in results if r["official_status"] == "mismatch"]}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")  # argparse 사용법 오류(한국어)도 utf-8로
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lint", help="모델 값이 추출 줄에서 왔는지 검사")
    s.add_argument("ds_dir", type=Path)
    for name, hlp in (("check", "데이터시트 시험 조건 검수"), ("crosscheck", "공식 모델과 비교")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("ds_dir", type=Path)
        s.add_argument("--work", type=Path, required=True)
    s = sub.add_parser("status", help="검수 기록 상태 (분류별)")
    s.add_argument("ds_dir", type=Path)
    s.add_argument("--class", dest="classes", help="이 분류들이 모두 pass일 때만 pass (쉼표로 구분)")
    s.add_argument("--accept-limits", default="", help="받아들이는 한계 id (쉼표로 구분). 그 한계만 걸린 limited 분류는 pass로 셈")
    args = ap.parse_args(argv)
    if not args.ds_dir.is_dir():
        print(f"ds 폴더가 아님: {args.ds_dir}")
        return 1 if args.cmd == "status" else 2
    if args.cmd == "status":
        want = None if args.classes is None else [c.strip() for c in args.classes.split(",") if c.strip()]
        if want == []:
            ap.error("--class에 분류 이름이 없음")  # 종료 코드 2
        accept = [x.strip() for x in args.accept_limits.split(",") if x.strip()]
        try:
            m = yaml.safe_load((args.ds_dir / "model.yaml").read_text(encoding="utf-8"))
            known = {lm["id"] for lm in m["limits"]}
        except (OSError, UnicodeDecodeError, yaml.YAMLError, TypeError, KeyError):
            known = set()
        bad = [x for x in accept if x not in known]
        if bad:
            ap.error(f"--accept-limits에 model.yaml limits에 없는 id: {', '.join(bad)}")  # 오타를 잡는다
        st = status(args.ds_dir, want, accept)
        print(st["status"])
        for n, s in st["classes"].items():
            print(f"{n}: {s}" + (f" ({', '.join(st['limits'][n])})" if st["limits"].get(n) else ""))
        return 0 if st["status"] == "pass" else 1
    try:
        load(args.ds_dir)
    except ValueError as e:
        print(e)
        return 2
    if args.cmd != "lint" and args.work.resolve().is_relative_to(args.ds_dir.resolve()):
        print(f"work 폴더가 ds 폴더 안에 있음: {args.work}")
        return 2
    if args.cmd == "check":
        res = check(args.ds_dir, args.work)
        for p in res["problems"]:
            print(f"문제: {p}")
        if res["results"]:
            print("id\tclass\tkind\tstatus\tmeasured\texpected\tdetail")
        for r in res["results"]:
            print("\t".join(str(r[k]) for k in ("id", "class", "kind", "status", "measured", "expected")) + f"\t{r.get('detail', '')}")
        for n, k in res["classes"].items():
            counts = " ".join(f"{s} {k[s]}" for s in KINDS + ("mismatch", "error"))
            print(f"{n}: {k['status']} (behavior {k['behavior']['match']}/{k['behavior']['total']}, "
                  f"input {k['input']['match']}/{k['input']['total']}, {counts})")
        print(f"결과: {res['result']}, 제외 {res['excluded']}개")
        return 0 if res["ok"] else 1
    if args.cmd == "crosscheck":
        res = crosscheck(args.ds_dir, args.work)
        if res["skipped"]:
            print(f"건너뜀: {res['skipped']}")
        for p in res["problems"]:
            print(f"문제: {p}")
        print("id\tds\tofficial\tdiff_pct\tofficial_status\tdetail")
        for r in res["results"]:
            print(f"{r['id']}\t{r['ds']}\t{r['official']}\t{r['diff_pct']}\t{r['official_status']}\t{r.get('detail', '')}")
        if res["official_mismatch"]:
            print(f"공식 모델 쪽 불일치: {', '.join(res['official_mismatch'])}")
        return 0
    try:
        (args.ds_dir / "model.lib").is_file() and (args.ds_dir / "model.lib").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"model.lib를 읽을 수 없음: {e}")
        return 2
    problems = lint(args.ds_dir)
    print("\n".join(problems) if problems else "정상")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
