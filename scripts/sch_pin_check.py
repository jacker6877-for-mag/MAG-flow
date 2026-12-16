"""심볼 핀을 데이터시트 핀 표(근거 묶음 ref.yaml의 pinmap)와 대조한다.
사용: python scripts/sch_pin_check.py --symlib <lib.kicad_sym> --symbol <이름> --ref <ref.yaml>
종료 코드: 0 일치, 1 불일치, 2 사용법·파일·심볼·pinmap 없음.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml


def _block(text, name):
    """`(symbol "name"` 으로 시작하는 괄호 덩어리 글자. 없으면 KeyError."""
    m = re.search(r'\(symbol\s+"' + re.escape(name) + r'"', text)
    if not m:
        raise KeyError(name)
    depth, i, q = 0, m.start(), False
    while i < len(text):
        c = text[i]
        if q:
            if c == "\\":
                i += 1
            elif c == '"':
                q = False
        elif c == '"':
            q = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[m.start():i + 1]
        i += 1
    raise KeyError(name)


def read_pins(symlib, symbol):
    """[(핀 번호, 핀 이름)] — 심볼 블록의 (pin … (name "…") … (number "…"))."""
    block = _block(Path(symlib).read_text(encoding="utf-8"), symbol)
    out = []
    for chunk in re.split(r"\(pin\s+\w+\s+\w+", block)[1:]:
        n, num = re.search(r'\(name\s+"([^"]*)"', chunk), re.search(r'\(number\s+"([^"]*)"', chunk)
        if n and num:
            out.append((num[1], n[1]))
    return out


def _norm(s):
    return re.sub(r"[^A-Z0-9]", "", str(s).upper().replace("+", "P").replace("-", "N"))


def _key(n):
    return [int(t) if t.isdigit() else t for t in re.findall(r"\d+|\D+", n)]


def compare(symbol_pins, pinmap):
    sym, out = {}, []
    for num, name in symbol_pins:
        sym.setdefault(num, []).append(name)
    for num in sorted(sym, key=_key):
        if len({_norm(x) for x in sym[num]}) > 1:
            out.append(f"심볼의 {num}번 핀 이름이 여럿: {', '.join(sym[num])}")
    sym = {n: v[0] for n, v in sym.items()}
    ds = {str(p["num"]): p["name"] for p in pinmap}
    if only := sorted(set(sym) - set(ds), key=_key):
        out.append("심볼에만 있음: " + ", ".join(only))
    if only := sorted(set(ds) - set(sym), key=_key):
        out.append("데이터시트에만 있음: " + ", ".join(only))
    for num in sorted(set(sym) & set(ds), key=_key):
        if _norm(sym[num]) not in {_norm(x) for x in str(ds[num]).split("/")}:
            out.append(f"핀 {num}: 이름이 다름 (심볼 {sym[num]}, 데이터시트 {ds[num]})")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("--symlib", "--symbol", "--ref"):
        ap.add_argument(k, required=True)
    a = ap.parse_args(argv)
    try:
        pinmap = (yaml.safe_load(Path(a.ref).read_text(encoding="utf-8")) or {}).get("pinmap")
        if not pinmap:
            print(f"{a.ref}에 pinmap이 없음")
            return 2
        probs = compare(read_pins(a.symlib, a.symbol), pinmap)
    except (OSError, yaml.YAMLError, AttributeError) as e:
        print(f"읽을 수 없음: {e}")
        return 2
    except KeyError:
        print(f"심볼이 없음: {a.symbol}")
        return 2
    print("\n".join(probs) if probs else "문제 없음")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
