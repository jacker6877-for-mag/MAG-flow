"""회로 검증 판정 파일(sch_verdict.yaml) 검사. 근거·파일 해시·판정 일관성을 기계로 확인한다.
사용: python scripts/sch_verdict.py hash <KiCad 프로젝트 폴더> [-o <hashes.json>]
      python scripts/sch_verdict.py check <sch_verdict.yaml> --base <projects/<p>> [--project-dir <KiCad 프로젝트 폴더>]
             [--sent <hashes.json>] [--scope all|nets] [--blocks <blocks.yaml>] [--fp <footprints.json>]
             [--pins <pin_candidates.yaml>] [--rules <sch_check.json>]
             [--conds <sch_verify_conditions.yaml>]
      python scripts/sch_verdict.py fp list|req|cmp …   풋프린트 랜드 패턴 대조 (scripts/sch_fp.py 머리말)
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
RESULTS, KINDS = ("pass", "fail", "unknown"), ("typical", "rating", "calc", "spice", "pin", "erc", "rule", "footprint")
NEED_BASIS = ("typical", "rating", "calc", "pin", "spice")
DS_KINDS = ("typical", "rating", "calc")  # 데이터시트로 판정하는 항목
DS_DIR = "02-PCB/05-Datasheet"
_PAGE = re.compile(r"^[\d,\s-]*\d[\d,\s-]*$")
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


def _page_ok(pg):
    """PDF 쪽 번호(1부터): 정수 또는 "7, 12"·"12-13" 같은 문자열."""
    if isinstance(pg, int) and not isinstance(pg, bool):
        return pg >= 1
    return isinstance(pg, str) and bool(_PAGE.match(pg)) and all(int(n) >= 1 for n in re.findall(r"\d+", pg))


def _ds_pdf(base, f):
    """f가 base/02-PCB/05-Datasheet 아래의 실제 PDF인가."""
    return _inside(base, f) and f.lower().endswith(".pdf") and (base / f).resolve().is_relative_to((base / DS_DIR).resolve())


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
            x = it.get(k)
            if _blank(x) and (isinstance(x, bool) or not isinstance(x, (int, float))):
                out.append(f"{tag}: {k}가 비었음")
    fp = it.get("fp")
    if kind == "footprint" and fp is not None:  # 부품 하나(품번 + 풋프린트)의 랜드 패턴 항목. fp가 없으면 2패드 수동 소자 묶음 항목
        if not isinstance(fp, dict) or _blank(fp.get("mpn")) or _blank(fp.get("footprint")):
            out.append(f"{tag}: fp에 mpn·footprint가 있어야 함")
            fp = None
        elif fp.get("sha256") and not (isinstance(fp["sha256"], str) and _SHA.match(fp["sha256"])):
            out.append(f"{tag}: fp.sha256이 sha256(64자리 16진수)이 아님")
        elif not fp.get("sha256") and result == "pass":
            out.append(f"{tag}: fp.sha256(풋프린트 파일 해시) 없이 pass")
    # 풋프린트 파일이 있는(sha256) 부품 항목은 데이터시트 랜드 패턴 쪽이 근거다
    if (kind in NEED_BASIS or (kind == "footprint" and isinstance(fp, dict) and fp.get("sha256"))) and result in ("pass", "fail"):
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
                if not _page_ok(pg):
                    out.append(f"{tag}: basis[{i}].page가 PDF 쪽 번호(1 이상 정수 또는 \"7, 12\"·\"12-13\")가 아님: {pg!r}")
                f = b.get("file")
                if not _ds_pdf(base, f):
                    out.append(f"{tag}: basis[{i}].file이 {DS_DIR} 아래의 실제 PDF가 아님: {f!r}")
    if kind in ("spice", "erc", "rule", "footprint"):
        files = it.get("files")
        if not isinstance(files, list) or not files:
            out.append(f"{tag}: {kind}인데 files가 비었음")
        else:
            out += [f"{tag}: files에 없는 파일: {f!r}" for f in files if not _inside(base, f)]
    return out


def check(verdict, base, project_dir=None, blocks=None, scope=None, sent=None, fp=None, pins=None, rules=None, conds=None):
    """문제 목록(빈 목록 = 정상). 알 수 없는 추가 키(예: notes)는 문제로 보지 않는다.
    blocks: 블록 이름(blocks.yaml의 id) 목록, 블록마다 typical·rating·calc 항목이 있어야 한다.
    scope: 요청한 범위, 판정 파일의 scope와 같아야 한다. sent: 요청 쪽이 보낸 해시, hashes.before와 같아야 한다.
    fp: `fp list`가 낸 묶음 목록(footprints.json의 groups). 묶음마다 풋프린트 항목이 있어야 한다.
    pins: pin_candidates.yaml의 넷 이름 목록. 핀 항목은 넷마다 하나(`net` 키)여야 한다.
    rules: sch_check.json의 items. 줄마다 판정 항목 하나(ERC 줄은 erc, 나머지는 rule), 줄이 없는 쪽은 pass 항목 하나.
    conds: 필수 검사 조건 id 목록. 조건마다 `cond`가 그 id인 항목 또는 최상위 conds_na[{id, why}]가 있어야 한다."""
    if not isinstance(verdict, dict):
        return ["판정 파일 최상위가 매핑이 아님"]
    base = Path(base)
    out = [f"최상위 필수 키 없음: {k}" for k in TOP if k not in verdict]
    want_scope, scope = scope, verdict.get("scope")
    if "scope" in verdict and scope not in ("all", "nets"):
        out.append(f"scope가 all|nets가 아님: {scope!r}")
    if want_scope is not None and scope != want_scope:
        out.append(f"요청한 scope는 {want_scope}인데 판정 파일은 {scope!r}")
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
    ds_items = [it for it in items if isinstance(it, dict) and it.get("kind") in DS_KINDS] if isinstance(items, list) else []
    for name in blocks or []:
        if not any(it.get("block") == name for it in ds_items):
            out.append(f"블록 {name}: typical·rating·calc 항목이 없음")

    if fp is not None:
        fitems = [it for it in items if isinstance(it, dict) and it.get("kind") == "footprint"] if isinstance(items, list) else []
        for g in fp:
            if g.get("cls") not in ("datasheet", "missing"):
                continue
            hit = [it for it in fitems if isinstance(it.get("fp"), dict) and (it["fp"].get("mpn"), it["fp"].get("footprint")) == (g["mpn"], g["footprint"])]
            name = f"풋프린트 {g['mpn']} ({g['footprint']})"
            if not hit:
                out.append(f"{name}: 항목이 없음")
            elif g["cls"] == "missing" and any(it.get("result") != "fail" for it in hit):
                out.append(f"{name}: 풋프린트 파일이 없는데 fail이 아님")
            elif g["cls"] == "datasheet" and any((it["fp"].get("sha256") or None) != g.get("sha256") for it in hit):
                out.append(f"{name}: fp.sha256이 지금 풋프린트 파일과 다름 (이전 판정을 다시 쓸 수 없음)")
        passive = [g for g in fp if g.get("cls") == "passive"]
        group = [it for it in fitems if it.get("fp") is None]
        if passive and not group:
            out.append("2패드 수동 소자 풋프린트 항목(fp 없는 kind: footprint)이 없음")
        if any(g.get("size_ok") is False for g in passive) and any(it.get("result") != "fail" for it in group):
            out.append("passives.yaml 크기와 풋프린트 이름이 다른 소자가 있는데 수동 소자 항목이 fail이 아님")

    if pins is not None:
        got = [it.get("net") for it in items if isinstance(it, dict) and it.get("kind") == "pin"] if isinstance(items, list) else []
        out += [f"핀 항목의 net이 pin_candidates에 없음: {n!r}" for n in dict.fromkeys(got) if n not in pins]
        out += [f"핀 후보 넷 {n}: 핀 항목이 {got.count(n)}개 (넷마다 하나)" for n in pins if got.count(n) > 1]
        if scope == "all":  # scope nets는 바뀐 넷만 보므로 빠진 넷을 문제로 보지 않는다
            out += [f"핀 후보 넷 {n}: 핀 항목이 없음" for n in pins if n not in got]

    if rules is not None:
        kinds = [it.get("kind") for it in items if isinstance(it, dict)] if isinstance(items, list) else []
        n_erc = sum(1 for r in rules if r.get("rule") == "ERC")
        for kind, want in (("erc", n_erc), ("rule", len(rules) - n_erc)):
            if kinds.count(kind) != max(want, 1):
                out.append(f"{kind} 항목이 {kinds.count(kind)}개인데 sch_check.json의 줄은 {want}개 (줄마다 하나, 0줄이면 pass 항목 하나)")

    if conds is not None:
        got = {it.get("cond") for it in items if isinstance(it, dict) and it.get("cond") is not None} if isinstance(items, list) else set()
        na = verdict.get("conds_na") or []
        na = {d.get("id"): d.get("why") for d in na if isinstance(d, dict)} if isinstance(na, list) else {}
        out += [f"없는 검사 조건 id: {c!r}" for c in sorted(got | set(na), key=str) if c not in conds]
        out += [f"검사 조건 {c}: conds_na에 why가 비었음" for c in conds if c in na and not na[c]]
        out += [f"검사 조건 {c}: 항목이 있는데 conds_na에도 있음" for c in conds if c in na and c in got]
        if scope == "all":  # scope nets는 바뀐 넷의 블록만 본다
            out += [f"검사 조건 {c}: 항목(cond)도 conds_na도 없음" for c in conds if c not in got and c not in na]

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
        if verdict["verdict"] == "pass" and not any(it.get("result") == "pass" for it in ds_items):
            out.append("verdict가 pass인데 데이터시트 근거 항목(typical·rating·calc pass)이 없음")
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
            out += [f"검증 중 파일이 바뀜: {k}" for k in sorted(set(b) | set(a), key=str) if b.get(k) != a.get(k)]
            if project_dir is not None:
                d = hashes(project_dir)
                out += [f"검증 뒤 디스크의 파일이 after와 다름: {k}" for k in sorted(set(d) | set(a), key=str) if d.get(k) != a.get(k)]
            if sent is not None:
                s = sent if isinstance(sent, dict) else {}
                out += [f"보낸 해시와 hashes.before가 다름: {k}" for k in sorted(set(s) | set(b), key=str) if s.get(k) != b.get(k)]
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["fp"]:
        sys.path.insert(0, str(Path(__file__).parent))
        import sch_fp
        return sch_fp.main(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("hash", help="KiCad 파일 해시를 JSON으로 출력")
    s.add_argument("project_dir", type=Path)
    s.add_argument("-o", type=Path, help="JSON을 이 파일에 쓴다 (없으면 표준 출력)")
    s = sub.add_parser("check", help="판정 파일 검사")
    s.add_argument("verdict", type=Path)
    s.add_argument("--base", type=Path, required=True)
    s.add_argument("--project-dir", type=Path)
    s.add_argument("--sent", type=Path, help="요청 쪽이 보낸 해시 JSON (hash -o의 출력)")
    s.add_argument("--scope", choices=("all", "nets"))
    s.add_argument("--blocks", type=Path, help="blocks.yaml (계약 2절)")
    s.add_argument("--fp", type=Path, help="fp list가 낸 footprints.json (묶음마다 풋프린트 항목이 있는지 본다)")
    s.add_argument("--pins", type=Path, help="pin_candidates.yaml (핀 항목이 넷마다 하나인지 본다)")
    s.add_argument("--rules", type=Path, help="sch_check.json (erc·rule 항목이 줄마다 하나인지 본다)")
    s.add_argument("--conds", type=Path, help="필수 검사 조건 목록 (shared/contracts/sch_verify_conditions.yaml)")
    args = ap.parse_args(argv)
    if args.cmd == "hash":
        if not args.project_dir.is_dir():
            print(f"KiCad 프로젝트 폴더가 아님: {args.project_dir}")
            return 2
        text = json.dumps(hashes(args.project_dir), ensure_ascii=False, indent=2)
        if args.o:
            args.o.write_text(text, encoding="utf-8")
        else:
            print(text)
        return 0
    try:
        verdict = yaml.safe_load(args.verdict.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        print(f"판정 파일을 읽을 수 없음: {e}")
        return 2
    sent = blocks = fp = pins = rules = conds = None
    try:
        if args.sent:
            sent = json.loads(args.sent.read_text(encoding="utf-8"))
        if args.blocks:
            blocks = [b["id"] for b in yaml.safe_load(args.blocks.read_text(encoding="utf-8"))["blocks"]]
        if args.fp:
            fp = json.loads(args.fp.read_text(encoding="utf-8"))["groups"]
        if args.pins:
            pins = [n["net"] for n in yaml.safe_load(args.pins.read_text(encoding="utf-8"))["nets"]]
        if args.rules:
            rules = [dict(r) for r in json.loads(args.rules.read_text(encoding="utf-8"))["items"]]
        if args.conds:
            conds = [c["id"] for c in yaml.safe_load(args.conds.read_text(encoding="utf-8"))["conditions"]]
    except (OSError, ValueError, yaml.YAMLError, TypeError, KeyError) as e:
        print(f"--sent·--blocks·--fp·--pins·--rules·--conds 파일을 읽을 수 없음: {e}")
        return 2
    problems = check(verdict, args.base, args.project_dir, blocks=blocks, scope=args.scope, sent=sent, fp=fp, pins=pins, rules=rules, conds=conds)
    print("\n".join(problems) if problems else "정상")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
