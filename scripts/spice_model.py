"""데이터시트로 만든 SPICE 모델(shared/spice/<mpn>/ds/) 도구.
사용: python scripts/spice_model.py lint <ds 폴더>
lint: 모델의 모든 값이 쪽 번호 있는 추출 줄에서 왔는지 기계로 확인한다.
종료 코드(lint): 0 = 정상, 1 = 문제 있음, 2 = 폴더·파일을 못 읽음
"""
import argparse
import math
import re
import sys
from pathlib import Path

import yaml

TABLES = ("abs_max", "recommended", "electrical", "thermal", "pin")
VALS = ("min", "typ", "max")
FILES = {"extract": "extract.yaml", "model": "model.yaml", "checks": "checks.yaml"}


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
    if lib.is_file() and not _blank(m.get("subckt")):
        try:
            out += _lib_problems(lib.read_text(encoding="utf-8"), m)
        except (OSError, UnicodeDecodeError) as e:
            return out + [f"model.lib를 읽을 수 없음: {e}"]
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lint", help="모델 값이 추출 줄에서 왔는지 검사")
    s.add_argument("ds_dir", type=Path)
    args = ap.parse_args(argv)
    if not args.ds_dir.is_dir():
        print(f"ds 폴더가 아님: {args.ds_dir}")
        return 2
    try:
        load(args.ds_dir)
    except ValueError as e:
        print(e)
        return 2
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
