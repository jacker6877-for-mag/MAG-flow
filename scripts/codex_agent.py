"""Codex 실행 래퍼. 실행: python codex_agent.py <project> <req_id> <task_id>

codex exec로 부품 후보를 독립 탐색시켜 02-PCB/_temp/<부모 req_id>/codex_candidates.yaml 로 저장하고
99-Agent/<task_id>.json 결과를 쓴다. stdout은 {"total_cost_usd": null} 한 줄뿐이다.
codex.parts_compare(설계 18.1): Claude 값을 지운 빈 비교표를 주고 같은 PDF에서 독립 추출시켜
codex_compare.yaml로 저장한 뒤 ds_figure.diff로 대조해 diff.json을 남긴다.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

import bus_core
import bus_flow
import ds_figure
import footprint

TIMEOUT = 900


def build_prompt(req: dict, pre: str) -> str:
    inputs = "\n".join(f"- {pre}/{i['path']}" for i in req.get("inputs", []))
    return (
        f"목표: {req['goal']}\n입력 파일(spec 등):\n{inputs}\n\n"
        "위 파일을 읽고 부품 후보를 독립적으로 탐색한다. 웹 검색으로 데이터시트를 직접 확인한다.\n"
        "- 후보는 2~4개.\n"
        "- 후보마다 mpn, manufacturer, reason, specs[{name, value, unit, source{url, loc, date}}]를 쓴다.\n"
        "- 후보마다 order_mpn(구매 때 입력하는 주문 품번), part_class(LDO·Buck·MCU 같은 분류), datasheet_url, "
        "purchase{eleparts, lcsc, digikey, mouser}(아는 구매 링크만, 모르면 생략)도 쓴다.\n"
        "- 찾지 못한 값은 value: null 과 unresolved: true 로 표시한다. 추측 금지.\n"
        "- 주문 금지: 구매·결제·주문을 하지 않는다.\n"
        "출력은 ```yaml 블록 하나이며 최상위 키는 candidates: (목록)이다. 다른 설명은 블록 밖에 짧게만 쓴다.\n"
    )


def _figure_paths(r: dict, base) -> dict:
    """도면 그림 값 칸(figure)의 그림 조각 경로 {mpn: 경로}. Codex(cwd=저장소)가 열 수 있게 저장소 기준으로 준다. Claude 값은 넣지 않는다."""
    out = {}
    for m, c in (r.get("cells") or {}).items():
        f = ds_figure._find_file(base, c["figure"], True) if (c or {}).get("figure") else None
        if f:
            f = f.resolve()
            out[m] = f.relative_to(bus_flow.REPO).as_posix() if f.is_relative_to(bus_flow.REPO) else str(f)
    return out


def blank_compare(cmp: dict, base=None) -> dict:
    """Codex에게 줄 빈 표: 부품·PDF·항목 ID만. Claude가 채운 값·문구·쪽은 넣지 않는다 (독립 추출).
    figure 칸은 그림 조각 경로(figures)만 준다."""
    lab = ds_figure._lab(cmp)  # 중분류·조합 항목 라벨도 찾는다
    rows = []
    for r in cmp.get("rows", []):
        if (lab.get(r["id"]) or {}).get("figure") or any((c or {}).get("from") == "purchase" or (c or {}).get("image")
                                                         for c in (r.get("cells") or {}).values()):
            continue
        row = {"id": r["id"], "label": r.get("label") or (lab.get(r["id"]) or {}).get("label") or r["id"]}
        if _figure_paths(r, base):
            row["figures"] = _figure_paths(r, base)
        rows.append(row)
    out = {"part_class": cmp.get("part_class"), "conditions": cmp.get("conditions")}
    if cmp.get("pair"):  # 조합 그룹: 열은 조합 id, 근거 PDF는 members(출처 부품)
        out["parts"] = [{"mpn": p["mpn"]} for p in cmp.get("parts", [])]
        out["members"] = [{"mpn": m["mpn"], "pdf": _pdf(m)} for m in cmp.get("members") or []]
    else:
        out["parts"] = [{"mpn": p["mpn"], "pdf": _pdf(p)} for p in cmp.get("parts", [])]
    out["rows"] = rows
    return out


def _pdf(p: dict) -> str:
    if not p.get("pdf"):
        raise ValueError(f"{p.get('mpn')}: pdf 경로 없음 (compare.yaml parts·members에 pdf 필요)")
    return p["pdf"]


def build_compare_prompt(blank: dict) -> str:
    return (
        "부품 데이터시트 비교표의 빈 칸을 채운다. 아래 부품마다 주어진 PDF(저장소 기준 경로)만 근거로 쓴다. 웹 검색 금지.\n"
        "PDF 쪽 텍스트는 `python -X utf8 scripts/ds_figure.py text <pdf> <쪽>`, 문구 위치는 "
        "`python -X utf8 scripts/ds_figure.py find <pdf> <문구>`로 읽는다.\n"
        "- 칸 형식: {min, typ, max, unit, cond, page, loc, quote} 중 데이터시트에 있는 것만. 숫자는 표에 쓰인 그대로(단위 변환·반올림 금지).\n"
        "- quote는 그 쪽 텍스트에서 그대로 복사한 문구(값이 들어 있는 줄). 문자 값(패키지 이름 등)은 value에.\n"
        "- 시험 조건이 여럿이면 conditions에 가장 가까운 조건의 값을 쓰고 cond에 조건을 적는다.\n"
        "- 행에 figures: {<mpn>: 그림 경로}가 있으면 그 칸은 문구가 없는 도면 그림이다: 그 그림 파일을 열어 치수를 읽고 "
        "{min|typ|max|value, unit: mm}로 쓴다(quote 없음). 그림에 inch로만 있으면 원문 inch를 inch 필드에, value는 ×25.4 mm로.\n"
        "- 찾지 못하면 {unresolved: true, note}. 추측 금지.\n"
        + ("- 조합 표: parts의 mpn은 조합 id이고 PDF는 members(출처 부품)의 것이다. 칸 키는 조합 id, 칸마다 mpn: <그 값을 읽은 members의 mpn>을 반드시 적는다.\n"
           if blank.get("members") else "")
        +
        "출력은 ```yaml 블록 하나, 최상위 키 rows: [{id, cells: {<mpn>: 칸}}] (아래 항목 id 전부).\n\n"
        + yaml.safe_dump(blank, allow_unicode=True, sort_keys=False)
    )


def parse_compare(text: str):
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", text, re.S)
    try:
        data = yaml.safe_load(blocks[-1]) if blocks else None
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("rows"), list) else None


def parse_output(text: str):
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", text, re.S)
    if not blocks:
        return None
    try:
        data = yaml.safe_load(blocks[-1])
    except yaml.YAMLError:
        return None
    if isinstance(data, dict) and isinstance(data.get("candidates"), list):
        return data
    return None


def CODEX_CMD(prompt: str, last_msg: Path, images=()) -> list:
    """codex exec 명령. 프롬프트는 stdin(마지막 "-")으로 준다. images: 첫 프롬프트에 붙일 그림(도면 쪽)."""
    exe = bus_flow.codex_exe()
    if exe is None:
        raise FileNotFoundError("codex 실행 파일 없음")
    return [exe, "exec", "--skip-git-repo-check", "-s", "read-only", "--ephemeral", "--strict-config",
            "-c", 'web_search="live"', "-o", str(last_msg), *[a for i in images for a in ("-i", str(i))], "-"]


def _write(project: Path, task_id: str, status: str, summary: str, artifacts=None) -> None:
    res = {"task_id": task_id, "agent": "codex", "status": status, "summary": summary,
           "created": bus_core._now()}
    if artifacts:
        res["artifacts"] = artifacts
    out = project / "99-Agent" / f"{task_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")


def _run(project: Path, req: dict, work: Path, prompt=None, parse=None, images=()):
    """(결과 dict, 실패 사유). 성공이면 사유 None. 로그·마지막 메시지는 요청마다 따로 (같은 폴더 동시 실행이 서로 덮어씀, 2026-12-08 실측)."""
    rid = req.get("req_id") or "codex"
    last_msg, log_f = work / f"codex_{rid}_last.txt", work / f"codex_{rid}.log"
    last_msg.unlink(missing_ok=True)
    prompt = prompt or build_prompt(req, bus_flow._prefix(project))
    try:
        cmd = CODEX_CMD(prompt, last_msg, *([images] if images else []))
        with open(log_f, "w", encoding="utf-8", errors="replace") as log:
            proc = subprocess.run(cmd, input=prompt, text=True, encoding="utf-8", stdout=log,
                                  stderr=subprocess.STDOUT, cwd=bus_flow.REPO, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"codex 시간 초과({TIMEOUT}초)"
    except OSError as e:
        return None, str(e)
    if proc.returncode != 0:
        return None, f"codex 종료 코드 {proc.returncode} (로그: {log_f})"
    try:
        text = last_msg.read_text(encoding="utf-8", errors="replace")  # 깨진 바이트 하나로 결과 전체를 잃지 않는다
    except OSError:
        return None, "codex 마지막 메시지 파일 없음"
    data = (parse or parse_output)(text)
    if data:
        return data, None
    # Codex가 yaml은 냈는데 내용이 비었으면 그 note가 진짜 사유다 (2026-12-22 J5: pads: [] + note를 "yaml 못 읽음"으로 적어 원인을 가렸다)
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", text, re.S)
    try:
        note = (yaml.safe_load(blocks[-1]) or {}).get("note") if blocks else None
    except (yaml.YAMLError, AttributeError):
        note = None
    return None, (f"codex 결과가 비어 있음 — codex note: {note}" if note else "codex 출력에서 yaml 블록을 읽지 못함")


def build_footprint_prompt(dims: dict, pdf: str) -> str:
    """pdf: Codex(cwd=저장소)가 열 수 있는 경로. dims의 datasheet는 프로젝트 기준이라 그대로 주면 못 연다 (2026-12-08 실측)."""
    pages = sorted({p.get("p") for p in dims.get("pads") or [] if p.get("p")})
    blank = {"mpn": dims["mpn"], "pdf": pdf, "pages": pages, "pads": [p["name"] for p in dims.get("pads") or []]}
    return (
        "부품 데이터시트의 권장 랜드 패턴(Recommended PCB Layout / Land Pattern)에서 패드를 독립적으로 읽는다. 주어진 PDF만 근거로 쓴다. 웹 검색 금지.\n"
        "PDF 쪽 텍스트는 `python -X utf8 scripts/ds_figure.py text <pdf> <쪽>`으로 본다. 그림은 첨부한 것을 쓴다(읽기 전용이라 crop은 못 쓴다).\n"
        "- 패드마다 {name, x, y, w, h, shape: rect|roundrect|circle|oval, rot, drill: {dia}|{w,h}(관통일 때)}. 단위 mm, 좌표는 위에서 본(Top view) 기준 Y 위쪽 +.\n"
        "- 원점은 아무 곳이나 좋다(대조할 때 랜드 패턴 중심으로 옮긴다). w는 x 방향, h는 y 방향 크기.\n"
        "- 치수가 패드 중심 간인지 바깥끝인지 도면 화살표로 확인한다. 직접 표기가 없는 값은 계산식(예: 피치 × 개수)을 note에 쓴다. 추측 금지, 못 읽으면 그 패드는 빼고 note.\n"
        "- w·h가 직접 표기되지 않아도 도면의 다른 치수로 계산되면(예: 전체 5.6 − 3.9 = 패드 길이 1.7) 계산한 값을 쓰고 식을 note에 적는다. 계산도 안 되는 패드만 뺀다.\n"
        "- 핀 수가 다른 대표 도면(물결선으로 생략)이면 주어진 pads의 핀 수에 맞춰 피치로 위치를 계산한다.\n"
        "랜드 패턴 쪽 그림(200 dpi)을 첨부했다. 패드 위치는 그림의 치수선으로 읽는다. 위치를 못 읽은 패드는 x·y를 0으로 쓰지 말고 빼고 note에 적는다.\n"
        "출력은 ```yaml 블록 하나, 최상위 키 pads: [...].\n\n"
        + yaml.safe_dump(blank, allow_unicode=True, sort_keys=False)
    )


def parse_footprint(text: str):
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", text, re.S)
    try:
        data = yaml.safe_load(blocks[-1]) if blocks else None
    except yaml.YAMLError:
        return None
    ok = isinstance(data, dict) and isinstance(data.get("pads"), list) and data["pads"] and \
        all(isinstance(p, dict) and {"name", "x", "y", "w", "h"} <= p.keys() for p in data["pads"])
    return data if ok else None  # 빈 pads(PDF를 못 연 경우 등)는 실패 — 대조한 척하지 않는다


def _page_images(pdf: Path, dims: dict, out: Path) -> list:
    """랜드 패턴 쪽(패드 p)을 PNG로 — Codex는 PDF 글자만 읽고 도면 그림은 못 봐서 위치를 비웠다(2026-12-08 실측). 못 그리면 빈 목록."""
    pages = sorted({p.get("p") for p in dims.get("pads") or [] if p.get("p")})
    try:
        import pymupdf
        doc = pymupdf.open(pdf)
        out.mkdir(parents=True, exist_ok=True)
        got = []
        for n in pages:
            f = out / (re.sub(r"[^\w.-]", "-", dims["mpn"]) + f"_p{n}.png")
            doc[int(n) - 1].get_pixmap(dpi=200).save(str(f))
            got.append(f)
        return got
    except Exception:
        return []


def _footprint(project: Path, req: dict):
    """codex.footprint: 데이터시트로 만든 dims.yaml의 패드를 Codex가 따로 읽고 대조해 <mpn>.fp_diff.json을 dims 옆에 쓴다."""
    given = next((i["path"] for i in req.get("inputs") or [] if i.get("kind") == "dims"), None)
    src = (project / given) if given else None
    if not src or not src.is_file():
        return None, None, f"dims 없음: {given}"
    if not src.resolve().is_relative_to(project.resolve()):
        return None, None, f"프로젝트 밖 경로: {given}"
    dims = yaml.safe_load(src.read_text(encoding="utf-8"))
    pdf = (project / dims["datasheet"]).resolve()
    if not pdf.is_file():
        return None, None, f"데이터시트 없음: {dims['datasheet']}"
    pdf = pdf.relative_to(bus_flow.REPO).as_posix() if pdf.is_relative_to(bus_flow.REPO) else pdf.as_posix()
    full = Path(pdf) if Path(pdf).is_absolute() else bus_flow.REPO / pdf
    data, why = _run(project, req, src.parent, build_footprint_prompt(dims, pdf), parse_footprint,
                     _page_images(full, dims, src.parent / "_codex"))
    if why:
        return None, None, why
    mpn = dims["mpn"]
    (src.parent / f"{mpn}.codex_fp.yaml").write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    d = footprint.diff(dims["pads"], data["pads"])
    out = src.parent / f"{mpn}.fp_diff.json"
    out.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return f"Codex 랜드 패턴 대조: 같음 {d['same']}, 불일치 {len(d['mismatch'])}, 미추출 {len(d['missing'])}", out, None


def _compare(project: Path, req: dict, work: Path):
    """codex.parts_compare: (결과 요약, 산출물 경로, 실패 사유)."""
    # 요청 inputs의 compare 경로(분류별 그룹 폴더). 없으면 고정 경로 (단일 비교표 하위 호환)
    given = next((i["path"] for i in req.get("inputs") or [] if i.get("kind") == "compare"), None)
    src = project / given if given else work / "compare.yaml"
    if not src.is_file():
        return None, None, f"compare.yaml 없음: {src.relative_to(project).as_posix() if src.is_relative_to(project) else src}"
    if not src.resolve().is_relative_to(project.resolve()):
        return None, None, f"프로젝트 밖 경로: {given}"
    work = src.parent
    cmp = ds_figure.load(src)
    data, why = _run(project, req, work, build_compare_prompt(blank_compare(cmp, work)), parse_compare)
    if why:
        return None, None, why
    out = work / "codex_compare.yaml"
    data = {"parts": cmp["parts"], "part_class": cmp.get("part_class"), "rows": data["rows"]}
    out.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    d = ds_figure.diff(src, out)
    return (f"Codex 독립 추출 대조: 같음 {d['same']}, 불일치 {len(d['mismatch'])}, Codex 미추출 {len(d['codex_missing'])} "
            f"(diff.json)", out, None)


def main(project: Path, req_id: str, task_id: str) -> int:
    try:  # 요청 파일이 깨져도 결과 JSON은 남긴다
        req = bus_core.load(project, req_id)
        work = project / "02-PCB" / "_temp" / (req.get("parent") or req_id)
        work.mkdir(parents=True, exist_ok=True)
        if req.get("topic") in ("codex.parts_compare", "codex.footprint"):
            fp = req["topic"] == "codex.footprint"
            summary, out, why = _footprint(project, req) if fp else _compare(project, req, work)
            if not why:
                _write(project, task_id, "done", summary, [{"type": "fp_diff_json" if fp else "codex_compare_yaml",
                                                            "path": out.relative_to(project).as_posix(), "summary": summary}])
            data = None
        else:
            data, why = _run(project, req, work)
    except (Exception, SystemExit) as e:  # ds_figure는 경로 위반 등을 SystemExit로 알린다
        data, why = None, f"요청 처리 오류: {e!r}"
    if why:
        _write(project, task_id, "failed", why)
    elif data is not None:
        cand = work / "codex_candidates.yaml"
        cand.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        _write(project, task_id, "done", f"Codex 후보 {len(data['candidates'])}개",
               [{"type": "codex_candidates_yaml", "path": cand.relative_to(project).as_posix(),
                 "summary": "Codex 독립 탐색 후보"}])
    print(json.dumps({"total_cost_usd": None}))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2], sys.argv[3]))
