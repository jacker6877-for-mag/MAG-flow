"""승인된 부품의 데이터시트를 02-PCB/05-Datasheet/<order_mpn>/에 내려받고 datasheets.json에 기록한다 (부품명 폴더, 2026-12-08 사용자)."""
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
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", str(s))


def file_name(p) -> tuple[str, str | None]:
    """<part_class>_<제조사 공백 제거>_<order_mpn>.pdf (설계 17장 2). 빠진 값이 있으면 note."""
    miss = [k for k in ("part_class", "order_mpn") if not p.get(k)]
    maker = re.sub(r"\s", "", str(p.get("manufacturer")))
    name = f"{_safe(p.get('part_class') or 'Other')}_{_safe(maker)}_{_safe(p.get('order_mpn') or p.get('mpn'))}.pdf"
    return name, (f"{', '.join(miss)} 없음: 대체 이름 사용" if miss else None)


def _download(get, url, path):
    body = get(url)
    if not body.startswith(b"%PDF"):
        raise ValueError("PDF 아님")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return hashlib.sha256(body).hexdigest()


def fetch_approved(project, rel, get=None) -> dict:
    """판정 파일(rel)의 승인 부품 데이터시트를 받아 {order_mpn: {file, sha256, url, date, error, copy?, note?}}를 돌려준다.
    공식 url이 실패하면 copy_url(유통사 사본)로 받고 파일명 끝에 _copy를 붙인다."""
    get = get or DEFAULT_GET
    root = Path(project)
    data = yaml.safe_load((root / rel).read_text(encoding="utf-8"))
    d = root / DS_DIR
    index_f = d / "datasheets.json"
    index = json.loads(index_f.read_text(encoding="utf-8")) if index_f.is_file() else {}
    got = {}
    for p in data.get("parts") or []:
        ap = p.get("approval") or {}
        ds = p.get("datasheet") or {}
        url, copy_url = ds.get("url"), ds.get("copy_url")
        if p.get("verdict") == "fail" or not (url or copy_url) or not (ap.get("by") == "agent" or ap.get("decision") == "approved"):
            continue
        key = str(p.get("order_mpn") or p.get("mpn"))
        name, note = file_name(p)
        ent = {"file": None, "sha256": None, "url": url, "date": datetime.date.today().isoformat(), "error": None}
        if note:
            ent["note"] = note
        sub = _safe(key)  # 부품명 폴더
        if sub in (".", "..") or (d / sub / name).resolve().parent.parent != d.resolve():
            got[key] = {**ent, "error": "파일 이름이 05-Datasheet 밖을 가리킴"}
            continue
        old = index.get(key) or {}
        if old.get("url") == url and not old.get("error") and old.get("file") and (root / old["file"]).is_file():
            got[key] = old
            continue
        errs = []
        for u, n, is_copy in ((url, name, False), (copy_url, name[:-4] + "_copy.pdf", True)):
            if not u:
                continue
            try:  # 네트워크·형식 오류는 기록하고 다음 주소로
                ent["sha256"] = _download(get, u, d / sub / n)
                ent["file"] = f"{DS_DIR}/{sub}/{n}"
                if is_copy:
                    ent.update(copy=True, copy_url=u)
                break
            except Exception as e:
                errs.append(f"{'사본' if is_copy else '공식'} 실패: {e}")
        if not ent["file"]:
            ent["error"] = "; ".join(errs)
        got[key] = ent
    if got:
        index.update(got)
        d.mkdir(parents=True, exist_ok=True)
        tmp = index_f.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, index_f)
    return got


def missing(project) -> list[str]:
    """datasheets.json에서 받지 못한 항목: ["<order_mpn>: <오류>"]."""
    f = Path(project) / DS_DIR / "datasheets.json"
    index = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    return [f"{k}: {v['error']}" for k, v in index.items() if isinstance(v, dict) and v.get("error")]
