"""Fusion API 스크립트를 Fusion MCP로 실행하고 등각 스크린샷 PNG + STEP을 저장.
사용: python run_fusion.py <script.py> <params.json> <concept> <build|explode> <출력png> [--history] [--views]
  기본(시안): 직접 모델링(타임라인 없음)으로 빠르게 만들고 png와 같은 이름의 .step을 내보낸다.
  --history  : 확정안 전용. 파라메트릭 히스토리로 만든다 (STEP도 함께 내보냄).
  --views    : 등각(<out>.png)에 더해 같은 폴더에 <out 이름>_top|bottom|front|back|left|right|iso.png 7장을 저장한다 (MECH-S14).
Fusion이 멈추거나 닫을 수 없어 포기하면 화면을 fusion_hang_<YYMMDD-HHMMSS>.png로 저장하고 경로를 출력한다.
스크립트 안의 __PARAMS__ / __CONCEPT__ / __MODE__ / __HISTORY__ / __STEP__ 를 치환한다 (예: example_concepts.py).
Fusion MCP(127.0.0.1:27182)가 응답하지 않으면 Fusion을 직접 실행하고 연결될 때까지 기다린다.
문서는 새로 만들고 저장하지 않는다.
"""
import base64
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import fmcp

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:  # 진행 보고(환경 변수가 없으면 아무 일도 하지 않는다). 못 가져와도 래퍼는 그대로 동작한다
    import bus_core  # noqa: E402
except Exception:
    import types
    bus_core = types.SimpleNamespace(report=lambda **kw: False)

WAIT_S = 300  # Fusion 기동 + MCP 애드인 로드 대기 한도
CALL_S = 240  # 스크립트 1회 실행 한도 (시안 약 5초, 히스토리 약 40초~2분)
HANG_S = 60   # 실행 중인데 MCP가 응답하지 않을 때 멈춤으로 판단하기까지 대기
VIEWS = {"top": "top", "bottom": "bottom", "front": "front", "back": "back", "left": "left", "right": "right", "iso": "iso-top-right"}
SHOT_DIR = None  # main이 출력 png 폴더로 정함. 멈춤 캡처의 저장 위치 (모르면 현재 폴더)

# 읽기만 한다: Fusion 창 위치를 조회해 그 영역(없으면 전체 화면)을 복사. 창을 닫거나 포커스를 옮기지 않는다.
_PS_SHOT = r"""param($p)
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public struct RC { public int L, T, R, B; } public static class G { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RC r); }'
[void][G]::SetProcessDPIAware()
$r = [System.Windows.Forms.SystemInformation]::VirtualScreen
$h = (Get-Process Fusion360 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1).MainWindowHandle
if ($h) {
  $w = New-Object RC
  if ([G]::GetWindowRect($h, [ref]$w) -and ($w.R - $w.L) -gt 100 -and $w.L -gt -30000) { $r = New-Object System.Drawing.Rectangle $w.L, $w.T, ($w.R - $w.L), ($w.B - $w.T) }
}
$bmp = New-Object System.Drawing.Bitmap $r.Width, $r.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, $bmp.Size)
$bmp.Save($p, [System.Drawing.Imaging.ImageFormat]::Png)
"""


def capture_fusion_screen(out_dir=None):
    """Fusion 창(없으면 전체 화면)을 fusion_hang_<YYMMDD-HHMMSS>.png로 저장하고 경로를 돌려준다. 실패해도 예외 없이 None (원래 오류를 가리지 않음)."""
    try:
        d = Path(out_dir or SHOT_DIR or ".").resolve()
        d.mkdir(parents=True, exist_ok=True)
        png = d / f"fusion_hang_{datetime.datetime.now():%y%m%d-%H%M%S}.png"
        ps = "& {" + _PS_SHOT + "} '" + str(png).replace("'", "''") + "'"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
        if png.exists() and png.stat().st_size > 0:
            print("Fusion 화면 캡처:", png)
            return png
        print("Fusion 화면 캡처 실패(파일 없음)")
    except Exception as e:
        print(f"Fusion 화면 캡처 실패: {e}")
    return None


def mcp_up():
    try:
        fmcp.session()
        return True
    except OSError:
        return False


def fusion_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Fusion360.exe"], capture_output=True, text=True).stdout
    return "Fusion360.exe" in out


def launcher_path():
    """시작 메뉴 바로가기가 가리키는 런처. 앱 폴더(Fusion360.exe가 있는 폴더)의 런처는 단독 실행 시 멈춘다 (2026-11-27 시험)."""
    lnk = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Autodesk/Autodesk Fusion.lnk"
    if lnk.exists():
        ps = f"(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}').TargetPath"
        target = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
        if target and Path(target).exists():
            return Path(target)
    root = Path(os.environ["LOCALAPPDATA"]) / "Autodesk" / "webdeploy" / "production"
    stubs = [p for p in root.glob("*/FusionLauncher.exe") if not (p.parent / "Fusion360.exe").exists()]
    if not stubs:
        sys.exit(f"Fusion 런처를 찾지 못함: {lnk} / {root}")
    return max(stubs, key=lambda p: p.stat().st_mtime)


def launch_fusion():
    exe = launcher_path()
    print("Fusion 실행:", exe)
    os.startfile(exe)  # 바로가기 더블클릭과 같은 방식 (Start-Process로 확인한 경로)


def kill_fusion():
    # 사용자 지시(2026-11-28): Fusion이 멈추면 강제 종료 후 재실행. 저장 안 한 문서는 모두 사라진다.
    print("Fusion 강제 종료 (저장 안 한 문서는 사라짐)")
    for im in ("Fusion360.exe", "FusionLauncher.exe"):
        subprocess.run(["taskkill", "/F", "/T", "/IM", im], capture_output=True)
    for _ in range(12):  # 프로세스가 완전히 내려갈 때까지 최대 60초
        if not fusion_running():
            return
        time.sleep(5)


LIST_DOCS = """import adsk.core, json
def run(_context):
    ds = adsk.core.Application.get().documents
    print("HWDOCS:" + json.dumps([{"name": d.name, "agent": d.attributes.itemByName("hw-agent", "owner") is not None, "saved": bool(d.isSaved), "modified": bool(d.isModified)} for d in (ds.item(i) for i in range(ds.count))]))
"""


def is_foreign(d):
    """에이전트 소유 표시가 없고, 저장된 적이 있거나 수정된 문서만 사용자 문서 (갓 실행된 빈 Untitled는 지킬 작업이 없음)."""
    return not d["agent"] and (d["saved"] or d["modified"])


def reply_text(res):
    """MCP 응답 content의 text를 합친다. 실제 Fusion은 {"message": <print 출력>, "success": ..} JSON으로 감싸 돌려주므로 message를 꺼낸다 (2026-12-05 실측)."""
    text = chr(10).join(c.get("text", "") for c in res["result"]["content"])
    try:
        msg = json.loads(text).get("message")
    except (ValueError, AttributeError):
        return text
    return msg if isinstance(msg, str) else text


def parse_docs(text):
    """`HWDOCS:` 접두 줄만 해석한다. 없거나 깨졌으면 None(알 수 없음)."""
    for line in text.splitlines():
        if line.startswith("HWDOCS:"):
            try:
                return [d["name"] for d in json.loads(line[7:]) if is_foreign(d)]
            except (ValueError, KeyError, TypeError):
                return None
    return None


def foreign_docs():
    """사용자 문서 이름 목록. 확인 못 하면 None(알 수 없음)."""
    try:
        res, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": LIST_DOCS}}},
                          sid=fmcp.session(), timeout=30)
        return parse_docs(reply_text(res))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def guard():
    """사용자 문서가 열려 있거나 확인할 수 없으면 실행하지 않는다 (D23, 종료 코드 3)."""
    docs = foreign_docs()
    if docs is None:
        print("Fusion 문서 목록을 확인하지 못함(멈춤 가능). 사용자 문서를 지킬 수 없어 중단: Fusion 화면 확인 후 다시 실행")
        capture_fusion_screen()
        sys.exit(3)
    if docs:
        print(f"Fusion에 사용자 문서가 열려 있음: {', '.join(docs)}. 저장 후 다시 실행")
        capture_fusion_screen()
        sys.exit(3)


CLOSE_AGENT_DOCS = """import adsk.core
def run(_context):
    ds = adsk.core.Application.get().documents
    for d in [ds.item(i) for i in range(ds.count)]:
        if d.attributes.itemByName("hw-agent", "owner") is not None:  # D23: 에이전트 소유 문서만 닫는다
            d.close(False)
"""


def close_agent_docs():
    """새 모델을 만들기 전에 지난 실행의 에이전트 문서를 닫아 쌓이지 않게 한다. 실패해도 실행은 계속 (닫기는 덤)."""
    try:
        fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": CLOSE_AGENT_DOCS}}},
                 sid=fmcp.session(), timeout=30)
    except (OSError, ValueError, KeyError, TypeError):
        print("지난 에이전트 문서 닫기 실패 (계속 진행)")


def kill_if_safe():
    """강제 종료는 사용자 문서가 없다고 확인됐을 때만 (D23). 알 수 없으면 종료하지 않는다."""
    docs = foreign_docs()
    if docs != []:
        print("Fusion 강제 종료 보류: " + (f"사용자 문서 열림 ({', '.join(docs)})" if docs else "문서 목록 확인 불가") + ". 저장하거나 Fusion을 직접 확인한 뒤 다시 실행")
        capture_fusion_screen()
        sys.exit(3)
    kill_fusion()


def inline_libs(src):
    """`# __LIB:<name>__` 한 줄을 scripts/fusion/<name>.py 내용으로 바꾼다."""
    return re.sub(r"^# __LIB:(\w+)__[ 	]*$", lambda m: (Path(__file__).parent / f"{m[1]}.py").read_text(encoding="utf-8"), src, flags=re.M)


def wait_mcp(limit):
    t0 = time.time()
    while time.time() - t0 < limit:
        time.sleep(5)
        if mcp_up():
            print(f"MCP 연결됨 ({time.time() - t0:.0f}s)")
            return True
    return False


def ensure_fusion(restarted=False):
    """MCP가 응답하게 만든다. 실행 중인데 응답이 없으면(멈춤·대화상자) 잠깐 기다린 뒤 강제 종료하고 다시 실행한다 (1회)."""
    if mcp_up():
        return
    if fusion_running():
        print(f"Fusion은 실행 중이나 MCP 응답 없음 → {HANG_S}s 대기")
        if wait_mcp(HANG_S):
            return
        if restarted:
            capture_fusion_screen()
            sys.exit("재실행 후에도 Fusion MCP 응답 없음: Fusion 화면(로그인·업데이트 안내 등)과 MCP 애드인 자동 시작 설정 확인 필요")
        kill_if_safe()
    launch_fusion()
    if not wait_mcp(WAIT_S):
        capture_fusion_screen()
        sys.exit("Fusion MCP 연결 실패: Fusion에서 MCP 애드인이 켜져 있는지(자동 시작) 확인 필요")


def run_script(src):
    """Fusion 스크립트 한 번 실행하고 print 출력 텍스트를 돌려준다. 스크립트 오류면 RuntimeError."""
    try:
        res, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": src}}},
                          sid=fmcp.session(), timeout=CALL_S)
    except OSError:  # 타임아웃 포함. 호출자(make_part·measure)는 종료 코드 2로 처리하므로 여기서 한 번만 캡처 (main은 run_script를 쓰지 않음)
        capture_fusion_screen()
        raise
    text = reply_text(res)
    try:
        failed = json.loads(chr(10).join(c.get("text", "") for c in res["result"]["content"])).get("success") is False
    except (ValueError, AttributeError):
        failed = False
    if res["result"].get("isError") or failed:
        raise RuntimeError(text[:3000])
    return text


def save_shot(shot, out):
    """screenshot 응답의 이미지를 out에 쓴다. 이미지가 없으면 False."""
    for item in shot["result"]["content"]:
        data = item.get("data") or item.get("base64Data")
        if not data and item.get("type") == "text":
            try:
                data = json.loads(item["text"]).get("base64Data")
            except (ValueError, AttributeError):
                data = None
        if data:
            Path(out).write_bytes(base64.b64decode(data))
            return True
    return False


def take_shot(sid, direction):
    return fmcp.rpc("tools/call", {"name": "fusion_mcp_read", "arguments": {
        "queryType": "screenshot", "direction": direction, "width": 1600, "height": 1200, "transparentBackground": False}}, sid=sid, timeout=60)[0]


def shot_dir(params, mode):
    """조립 순서 그림(stepN)은 params steps[N-1].view로 카메라 방향을 고른다 (bottom → 아래 등각). 없으면 위 등각."""
    if not mode.startswith("step") or not mode[4:].isdigit():
        return "iso-top-right"
    v = json.loads(Path(params).read_text(encoding="utf-8"))["steps"][int(mode[4:]) - 1].get("view", "")
    return {"bottom": "iso-bottom-right", "": "iso-top-right"}.get(v, v)


def main(script, params, concept, mode, out, history=False, views=False):
    global SHOT_DIR
    sys.stdout.reconfigure(encoding="utf-8")
    SHOT_DIR = Path(out).resolve().parent
    ensure_fusion()
    guard()
    if mode == "build":  # explode는 열린 모델을 쓰므로 build 때만 닫는다 (문서는 최대 1개 남음)
        close_agent_docs()
    step = str(Path(out).with_suffix(".step").resolve())
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    src = inline_libs(Path(script).read_text(encoding="utf-8"))
    for k, v in {"__PARAMS__": str(Path(params).resolve()), "__CONCEPT__": concept, "__MODE__": mode,
                 "__HISTORY__": "1" if history else "0", "__STEP__": step}.items():
        src = src.replace(k, v)
    t0 = time.time()
    bus_core.report(program="fusion", note=mode)
    for attempt in (1, 2):  # 멈추면 강제 종료·재실행 후 1회 재시도 (사용자 지시 2026-11-28)
        try:
            sid = fmcp.session()
            res, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": src}}},
                              sid=sid, timeout=CALL_S)
            if res.get("result", {}).get("isError"):  # 스크립트 오류는 재시도해도 같으므로 바로 종료
                print(json.dumps(res.get("result", res), ensure_ascii=False)[:3000])
                sys.exit(1)
            shot = take_shot(sid, shot_dir(params, mode))
            break
        except OSError as e:  # 타임아웃 포함
            if attempt == 2:
                capture_fusion_screen()
                sys.exit(f"재실행 후에도 Fusion 응답 없음 ({e}): Fusion 화면(로그인·업데이트 안내 등) 확인 필요")
            print(f"Fusion 멈춤 ({e}) → 강제 종료 후 재실행해 다시 시도")
            kill_if_safe()
            ensure_fusion(restarted=True)
            if mode != "build":  # 분해도는 열린 모델을 옮기는 모드 → 재실행 후 모델부터 다시 만든다
                rebuild = src.replace(f'MODE = "{mode}"', 'MODE = "build"').replace(f'STEP = r"{step}"', 'STEP = r""')
                fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": rebuild}}},
                         sid=fmcp.session(), timeout=CALL_S)
    bus_core.report(program="fusion", note="끝")
    print(json.dumps(res.get("result", res), ensure_ascii=False)[:3000])
    if save_shot(shot, out):
        if views:  # 카메라 방향을 바꿔 가며 같은 모델의 6면 + 등각을 <out 이름>_<뷰>.png로 저장
            o = Path(out)
            for name, direction in VIEWS.items():
                dst = o.with_name(f"{o.stem}_{name}.png")
                if direction == "iso-top-right":  # 이미 저장한 등각은 복사
                    dst.write_bytes(o.read_bytes())
                else:
                    try:
                        ok = save_shot(take_shot(sid, direction), dst)
                    except OSError as e:
                        capture_fusion_screen()
                        sys.exit(f"{name} 뷰 스크린샷 시간 초과/연결 오류 ({e}): Fusion 화면 확인 필요")
                    if not ok:
                        sys.exit(f"{name} 뷰 스크린샷 응답에 이미지 없음")
        print("saved", out, "| step", step, "exists" if Path(step).exists() else "MISSING", f"| {time.time() - t0:.0f}s")
        return
    print("스크린샷 응답에 이미지 없음:", json.dumps(shot, ensure_ascii=False)[:1500])
    sys.exit(1)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a not in ("--history", "--views")]
    if len(args) != 5:
        sys.exit(__doc__)
    main(*args, history="--history" in sys.argv, views="--views" in sys.argv)
