"""승인된 부품의 데이터시트를 02-PCB/05-Datasheet/에 내려받고 datasheets.json에 기록한다."""
import datetime
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

import yaml

DS_DIR = "02-PCB/05-Datasheet"
MAX_BYTES = 50_000_000


def _urllib_get(url: str) -> bytes:
    if not str(url).lower().startswith(("http://", "https://")):  # file:// 등으로 로컬 파일을 읽지 않는다
        raise ValueError(f"허용 안 된 URL: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "hw-agent-datasheet/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"파일이 너무 큼 ({MAX_BYTES} B 초과)")
    return body


DEFAULT_GET = _urllib_get  # 시험은 이것을 가짜로 바꿔 네트워크를 막는다


def _safe(s) -> str:
    return re.sub(r'[\/:*?"<>|\s\x00-\x1f]', "_", str(s))


def fetch_approved(project, rel, get=None) -> dict:
    """판정 파일(rel)의 승인 부품 데이터시트를 받아 {mpn: {file, sha256, url, date, error}}를 돌려준다."""
    get = get or DEFAULT_GET
    root = Path(project)
    data = yaml.safe_load((root / rel).read_text(encoding="utf-8"))
    d = root / DS_DIR
    index_f = d / "datasheets.json"
    index = json.loads(index_f.read_text(encoding="utf-8")) if index_f.is_file() else {}
    got = {}
    for p in data.get("parts") or []:
        ap = p.get("approval") or {}
        url = (p.get("datasheet") or {}).get("url")
        if p.get("verdict") == "fail" or not url or not (ap.get("by") == "agent" or ap.get("decision") == "approved"):
            continue
        mpn = str(p.get("mpn"))
        name = f"{_safe(p.get('manufacturer'))}_{_safe(mpn)}.pdf"
        if (d / name).resolve().parent != d.resolve():
            got[mpn] = {"file": None, "sha256": None, "url": url, "date": datetime.date.today().isoformat(),
                        "error": "파일 이름이 05-Datasheet 밖을 가리킴"}
            continue
        old = index.get(mpn) or {}
        if old.get("url") == url and not old.get("error") and (d / name).is_file():
            got[mpn] = old
            continue
        ent = {"file": None, "sha256": None, "url": url, "date": datetime.date.today().isoformat(), "error": None}
        try:
            body = get(url)
            if not body.startswith(b"%PDF"):
                ent["error"] = "PDF 아님"
            else:
                d.mkdir(parents=True, exist_ok=True)
                (d / name).write_bytes(body)
                ent["file"], ent["sha256"] = f"{DS_DIR}/{name}", hashlib.sha256(body).hexdigest()
        except Exception as e:  # 네트워크·형식 오류는 항목에 기록하고 계속한다
            ent["error"] = f"내려받기 실패: {e}"
        got[mpn] = ent
    if got:
        index.update(got)
        d.mkdir(parents=True, exist_ok=True)
        tmp = index_f.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, index_f)
    return got
