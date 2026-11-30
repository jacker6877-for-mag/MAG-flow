"""Agent Bus 입력 파일 색인 (설계 13.1). LLM 없이 크기·줄 수·목차를 결정적으로 만든다.

색인은 탐색용 지도다. 수치·핀·정격·규칙 판단은 반드시 원본 해당 부분을 직접 읽어 확인한다.
색인 파일에는 경로를 넣지 않고 내용 해시로만 저장한다 (98-Bus/index/<sha256>.json).
"""
import hashlib
import json
import re
from pathlib import Path

import bus_core

_KICAD = re.compile(r"^(?:\t| {2})\((\w+)", re.M)
_KICAD_KINDS = {"kicad_sch", "kicad_pcb"}


def _ranges(starts: list[tuple[str, int]], total: int) -> list[dict]:
    """(제목, 시작줄[1부터]) 목록 → 다음 항목 시작 − 1까지의 줄 범위 (마지막은 파일 끝)."""
    out = []
    for i, (title, a) in enumerate(starts):
        b = starts[i + 1][1] - 1 if i + 1 < len(starts) else total
        out.append({"title": title, "lines": f"L{a}-{b}"})
    return out


def _md(lines: list[str]) -> list[dict]:
    starts, fence = [], None
    for i, ln in enumerate(lines, 1):
        m = re.match(r"\s{0,3}(```|~~~)", ln)
        if m:
            fence = None if fence == m.group(1) else (fence or m.group(1))
        elif fence is None and ln.startswith("#"):
            starts.append((ln, i))
    return _ranges(starts, len(lines))


def _yaml(lines: list[str]) -> list[dict]:
    # shortcut: 최상위 키만(들여쓰기 없는 'key:' 줄), 블록 스칼라 안의 같은 모양 줄은 못 거름
    starts = []
    for i, ln in enumerate(lines, 1):
        if ln[:1] in ("", " ", "\t", "#", "-") or ":" not in ln:
            continue
        starts.append((ln.split(":", 1)[0], i))
    return _ranges(starts, len(lines))


def _json(text: str, lines: list[str]) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    found: list[tuple[str, int]] = []
    toc: dict[str, dict] = {}
    for key in data:
        pat = re.compile(r'^(\s*)' + re.escape(json.dumps(key, ensure_ascii=False)) + r'\s*:')
        hits = [(len(m.group(1)), i) for i, ln in enumerate(lines, 1) if (m := pat.match(ln))]
        if hits:
            line = min(hits)[1]  # 최소 들여쓰기 중 가장 앞 줄
            if not found or line > found[-1][1]:  # 한 줄 압축 JSON 등은 줄 범위 없이
                found.append((key, line))
        toc[key] = {"title": key}
    for item in _ranges(found, len(lines)):
        toc[item["title"]] = item
    return list(toc.values())


def _kicad(text: str) -> list[dict]:
    counts: dict[str, int] = {}
    for name in _KICAD.findall(text):
        counts[name] = counts.get(name, 0) + 1
    return [{"title": f"{k} ×{n}"} for k, n in counts.items()]


def index_file(path: Path) -> dict:
    path = Path(path)
    raw = path.read_bytes()
    kind = path.suffix.lstrip(".").lower()
    r = {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw), "lines": None, "kind": kind, "toc": []}
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return r
    lines = text.split("\n")  # splitlines()는 \x0c·\x85 등도 줄바꿈으로 세 Read 줄 번호와 어긋난다
    if lines[-1] == "":
        lines.pop()
    lines = [x[:-1] if x.endswith("\r") else x for x in lines]
    r["lines"] = len(lines)
    if not lines:
        return r
    if kind == "md":
        r["toc"] = _md(lines)
    elif kind in ("yaml", "yml"):
        r["toc"] = _yaml(lines)
    elif kind == "json":
        r["toc"] = _json(text, lines)
    elif kind in _KICAD_KINDS:
        r["toc"] = _kicad(text)
    return r


def _valid(c, sha) -> bool:
    return (isinstance(c, dict) and c.get("sha256") == sha and isinstance(c.get("size"), int)
            and (c.get("lines") is None or isinstance(c["lines"], int)) and isinstance(c.get("kind"), str)
            and isinstance(c.get("toc"), list))


def ensure_index(project: Path, path: Path):
    """색인 파일을 보장하고 (프로젝트 기준 상대경로, 색인 dict)를 돌려준다. 실패하면 None."""
    try:
        idx = index_file(path)
        rel = f"98-Bus/index/{idx['sha256']}.json"
        dest = Path(project) / rel
        if dest.exists():
            try:
                c = json.loads(dest.read_text(encoding="utf-8"))
                if _valid(c, idx["sha256"]):
                    return rel, c
            except ValueError:
                pass  # 깨진 캐시는 아래에서 다시 만든다
        dest.parent.mkdir(parents=True, exist_ok=True)
        bus_core._write_json(dest, idx)
        return rel, idx
    except (OSError, ValueError):
        return None
