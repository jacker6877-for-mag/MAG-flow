"""ngspice 실행기와 SPICE 모델 등록. 실패한 실행을 성공으로 보고하지 않는다(이전 결과 오인 방지).
사용: python scripts/spice_run.py run <deck> -o <out_dir> [--spiceinit "<한 줄>"] [--timeout 초]
      python scripts/spice_run.py register --mpn M --file F --url U [--official] [--spiceinit "<한 줄>"]
      python scripts/spice_run.py find <mpn>
결과는 JSON 한 줄, 실패(또는 못 찾음)면 종료 코드 1.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:  # 진행 보고(환경 변수가 없으면 아무 일도 하지 않는다). 못 가져와도 래퍼는 그대로 동작한다
    import bus_core  # noqa: E402
except Exception:
    import types
    bus_core = types.SimpleNamespace(report=lambda **kw: False)

NGSPICE = os.environ.get("NGSPICE", "C:/Users/Jacker_Desk/tools/ngspice-47/Spice64/bin/ngspice_con.exe")
ROOT = Path(__file__).resolve().parent.parent / "shared" / "spice"
LOG_ERR = re.compile(r"(?i)\b(error|singular matrix|timestep too small|no such|unknown subckt)\b")
SPICEINIT = ".spiceinit"


def run(deck, out_dir, cmd=None, timeout=600):
    out_dir, deck = Path(out_dir).resolve(), Path(deck).resolve()
    log = out_dir / "run.log"
    t0 = time.time()

    def result(ok, errors, outputs=()):
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        return {"ok": ok, "errors": errors, "log": text, "outputs": [str(p) for p in outputs],
                "seconds": round(time.time() - t0, 3)}

    if out_dir.exists() and any(p.name != SPICEINIT for p in out_dir.iterdir()):
        return {"ok": False, "errors": ["출력 폴더가 비어 있지 않음"], "log": "", "outputs": [], "seconds": 0.0}
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = cmd or [NGSPICE, "-b", "-o", str(log), str(deck)]
    errors = []
    bus_core.report(program="ngspice", note="실행")
    try:
        proc = subprocess.run(cmd, cwd=out_dir, timeout=timeout, capture_output=True, text=True, errors="replace")
        if proc.returncode != 0:
            errors.append(f"종료 코드 {proc.returncode}: {(proc.stderr or '').strip()[-300:]}")
    except subprocess.TimeoutExpired:
        errors.append("시간 초과")
    except OSError as e:
        errors.append(f"실행 실패: {e}")

    bus_core.report(program="ngspice", note="끝")
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    errors += [f"로그 오류: {ln.strip()}" for ln in text.splitlines() if LOG_ERR.search(ln)][:5]
    # out_dir은 실행 전에 비어 있음이 강제됐으므로 로그·.spiceinit을 뺀 파일이 곧 이번 실행의 산출물이다
    outputs = sorted(p for p in out_dir.iterdir() if p.is_file() and p.name not in ("run.log", SPICEINIT))
    if not outputs and not errors:
        errors.append("산출물 없음")
    return result(not errors, errors, outputs)


def register_model(mpn, model_file, url, official, spiceinit="", root=ROOT):
    model_file = Path(model_file)
    d = Path(root) / mpn
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(model_file, d / model_file.name)
    meta = {"mpn": mpn, "file": model_file.name, "url": url, "official": bool(official),
            "fetched": date.today().isoformat(), "spiceinit": spiceinit, "check": None}
    (d / "source.yaml").write_text(yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return d


def find_model(mpn, root=ROOT, kind="official"):
    if kind == "datasheet":  # 데이터시트로 직접 만든 모델: <mpn>/ds/model.yaml
        ds = Path(root) / mpn / "ds"
        if not (ds / "model.yaml").exists():
            return None
        meta = yaml.safe_load((ds / "model.yaml").read_text(encoding="utf-8")) or {}
        meta["path"] = str((ds / "model.lib").resolve())
        meta["dir"] = str(ds.resolve())
        return meta
    src = Path(root) / mpn / "source.yaml"
    if not src.exists():
        return None
    meta = yaml.safe_load(src.read_text(encoding="utf-8")) or {}
    meta["path"] = str(src.parent / meta.get("file", ""))
    return meta


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("deck")
    r.add_argument("-o", required=True)
    r.add_argument("--spiceinit", default="")
    r.add_argument("--timeout", type=int, default=600)
    g = sub.add_parser("register")
    g.add_argument("--mpn", required=True)
    g.add_argument("--file", required=True)
    g.add_argument("--url", required=True)
    g.add_argument("--official", action="store_true")
    g.add_argument("--spiceinit", default="")
    f = sub.add_parser("find")
    f.add_argument("mpn")
    f.add_argument("--kind", choices=["official", "datasheet"], default="official")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        out = Path(a.o)
        if a.spiceinit:  # 에이전트가 따로 파일을 만들 필요 없게 실행 전에 써 준다
            out.mkdir(parents=True, exist_ok=True)
            (out / SPICEINIT).write_text(a.spiceinit + "\n", encoding="utf-8")
        res = run(a.deck, out, timeout=a.timeout)
        ok = res["ok"]
    elif a.cmd == "register":
        res = {"path": str(register_model(a.mpn, a.file, a.url, a.official, a.spiceinit))}
        ok = True
    else:
        res = find_model(a.mpn, kind=a.kind)
        ok = res is not None
    print(json.dumps(res, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
