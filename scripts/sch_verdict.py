"""회로 검증 판정 파일(sch_verdict.yaml) 검사. 근거·파일 해시·판정 일관성을 기계로 확인한다.
사용: python scripts/sch_verdict.py hash <KiCad 프로젝트 폴더>
      python scripts/sch_verdict.py check <sch_verdict.yaml> --base <projects/<p>> [--project-dir <KiCad 프로젝트 폴더>]
종료 코드(check): 0 = 정상, 1 = 문제 있음, 2 = 파일을 못 읽음·YAML 오류
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

TOP = ("req_id", "root", "scope", "hashes", "items", "summary", "verdict")
RESULTS, KINDS = ("pass", "fail", "unknown"), ("typical", "rating", "calc", "spice", "pin", "erc", "rule")
NEED_BASIS = ("typical", "rating", "calc", "pin")
_SHA = re.compile(r"^[0-9a-f]{64}$")
PATTERNS = ("*.kicad_sch", "*.kicad_pcb", "*.kicad_pro", "sym-lib-table")


def hashes(project_dir):
    """KiCad 파일의 {상대 경로(슬래시): sha256}. 바이트 그대로 해시."""
    root = Path(project_dir)
    files = {p for pat in PATTERNS for p in root.rglob(pat) if p.is_file()}
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def _inside(base, f):
    """f가 base 아래에 있는 실제 파일인가 (절대 경로·`..`로 base 밖을 가리키면 거짓)."""
    if _blank(f):
        return False
    p = (base / f).resolve()
    return p.is_relative_to(base.resolve()) and p.is_file()


def _blank(x):
    return not isinstance(x, str) or not x.strip()


def _item_problems(it, base, tag):
    out = []
    if not isinstance(it, dict):
        return [f"{tag}: 항목이 매핑이 아님"]
    kind, result = it.get("kind"), it.get("result")
    if kind not in KINDS:
        out.append(f"{tag}: kind가 {'|'.join(KINDS)}이 아님: {kind!r}")
    if result not in RESULTS:
        out.append(f"{tag}: result가 {'|'.join(RESULTS)}이 아님: {result!r}")
    if result == "unknown":
        if _blank(it.get("need")):
            out.append(f"{tag}: result가 unknown인데 need(필요한 자료)가 비었음")
    else:
        for k in ("expected", "actual"):
            if _blank(it.get(k)):
                out.append(f"{tag}: {k}가 비었음")
    if kind in NEED_BASIS and result in ("pass", "fail"):
        basis = it.get("basis")
        if not isinstance(basis, list) or not basis:
            out.append(f"{tag}: {result}인데 basis(데이터시트 근거)가 비었음")
        else:
            for i, b in enumerate(basis):
                if not isinstance(b, dict):
                    out.append(f"{tag}: basis[{i}]가 매핑이 아님")
                    continue
                if _blank(b.get("doc")):
                    out.append(f"{tag}: basis[{i}]에 doc(문서 번호)가 없음")
                pg = b.get("page")
                if isinstance(pg, bool) or not (isinstance(pg, int) or (isinstance(pg, str) and pg.strip())):
                    out.append(f"{tag}: basis[{i}]에 page(쪽 번호)가 없음")
                f = b.get("file")
                if not _inside(base, f):
                    out.append(f"{tag}: basis[{i}].file이 base 아래에 없음: {f!r}")
    if kind in ("spice", "erc", "rule"):
        files = it.get("files")
        if not isinstance(files, list) or not files:
            out.append(f"{tag}: {kind}인데 files가 비었음")
        else:
            out += [f"{tag}: files에 없는 파일: {f!r}" for f in files if not _inside(base, f)]
    return out


def check(verdict, base, project_dir=None):
    """문제 목록(빈 목록 = 정상). 알 수 없는 추가 키(예: notes)는 문제로 보지 않는다."""
    if not isinstance(verdict, dict):
        return ["판정 파일 최상위가 매핑이 아님"]
    base = Path(base)
    out = [f"최상위 필수 키 없음: {k}" for k in TOP if k not in verdict]
    scope = verdict.get("scope")
    if "scope" in verdict and scope not in ("all", "nets"):
        out.append(f"scope가 all|nets가 아님: {scope!r}")
    if scope == "nets" and not verdict.get("nets"):
        out.append("scope가 nets인데 nets가 비었음")
    if "verdict" in verdict and verdict["verdict"] not in ("pass", "fail"):
        out.append(f"verdict가 pass|fail이 아님: {verdict['verdict']!r}")

    items = verdict.get("items")
    results, seen = [], set()
    if "items" in verdict:
        if not isinstance(items, list) or not items:
            out.append("items가 비었거나 목록이 아님")
        else:
            for n, it in enumerate(items):
                iid = it.get("id") if isinstance(it, dict) and isinstance(it.get("id"), (str, int)) else None
                tag = str(iid) if iid else f"items[{n}]"
                if iid is not None and iid in seen:
                    out.append(f"{tag}: id 중복")
                seen.add(iid)
                out += _item_problems(it, base, tag)
                if isinstance(it, dict):
                    results.append(it.get("result"))

    summ = verdict.get("summary")
    if "summary" in verdict:
        if not isinstance(summ, dict):
            out.append("summary가 매핑이 아님")
        elif isinstance(items, list) and items:
            for r in RESULTS:
                if summ.get(r) != results.count(r):
                    out.append(f"summary.{r}={summ.get(r)!r}인데 items에는 {results.count(r)}개")
    if verdict.get("verdict") in ("pass", "fail") and isinstance(items, list) and items:
        bad = any(r in ("fail", "unknown") for r in results)
        if verdict["verdict"] == "pass" and bad:
            out.append("verdict가 pass인데 fail 또는 unknown 항목이 있음")
        if verdict["verdict"] == "fail" and not bad:
            out.append("fail·unknown 항목이 없는데 verdict가 fail")

    h = verdict.get("hashes")
    if "hashes" in verdict:
        if not isinstance(h, dict) or not isinstance(h.get("before"), dict) or not isinstance(h.get("after"), dict):
            out.append("hashes에 before·after 매핑이 있어야 함")
        else:
            b, a = h["before"], h["after"]
            for name, d in (("before", b), ("after", a)):
                if not d:
                    out.append(f"hashes.{name}가 비었음 (아무것도 증명하지 못함)")
                out += [f"hashes.{name}[{k}]가 sha256(64자리 16진수)이 아님" for k, v in d.items() if not _SHA.match(v) ] if all(isinstance(v, str) for v in d.values()) else [f"hashes.{name}에 문자열이 아닌 값이 있음"]
            out += [f"검증 중 파일이 바뀜: {k}" for k in sorted(set(b) | set(a)) if b.get(k) != a.get(k)]
            if project_dir is not None:
                d = hashes(project_dir)
                out += [f"검증 뒤 디스크의 파일이 after와 다름: {k}" for k in sorted(set(d) | set(a)) if d.get(k) != a.get(k)]
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("hash", help="KiCad 파일 해시를 JSON으로 출력")
    s.add_argument("project_dir", type=Path)
    s = sub.add_parser("check", help="판정 파일 검사")
    s.add_argument("verdict", type=Path)
    s.add_argument("--base", type=Path, required=True)
    s.add_argument("--project-dir", type=Path)
    args = ap.parse_args(argv)
    if args.cmd == "hash":
        if not args.project_dir.is_dir():
            print(f"KiCad 프로젝트 폴더가 아님: {args.project_dir}")
            return 2
        print(json.dumps(hashes(args.project_dir), ensure_ascii=False, indent=2))
        return 0
    try:
        verdict = yaml.safe_load(args.verdict.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        print(f"판정 파일을 읽을 수 없음: {e}")
        return 2
    problems = check(verdict, args.base, args.project_dir)
    print("\n".join(problems) if problems else "정상")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
