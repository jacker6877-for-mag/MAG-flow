"""Fusion MCP(로컬 127.0.0.1:27182) 최소 클라이언트 — 표준 라이브러리만.
사용: python fmcp.py list            → 도구 목록
      python fmcp.py call <tool> <json-args 파일 또는 JSON 문자열>
"""
import json
import sys
import urllib.request

URL = "http://127.0.0.1:27182/mcp"
H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


def rpc(method, params=None, sid=None, notify=False, timeout=600):
    """timeout(초)을 넘기면 OSError(socket.timeout)를 낸다 — Fusion 대화상자가 떠 있으면 응답이 멈추므로 호출자가 짧게 잡는다."""
    body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if not notify:
        body["id"] = 1
    h = dict(H, **({"MCP-Session-Id": sid} if sid else {}))
    req = urllib.request.Request(URL, json.dumps(body).encode(), h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        sid = r.headers.get("MCP-Session-Id", sid)
        txt = r.read().decode("utf-8", "replace")
    if notify or not txt.strip():
        return None, sid
    if txt.lstrip().startswith("data:") or "\ndata:" in txt:  # SSE 응답
        txt = [l[5:] for l in txt.splitlines() if l.startswith("data:")][-1]
    return json.loads(txt), sid


def session(timeout=15):
    _, sid = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "hw-agent", "version": "0.1"}}, timeout=timeout)
    rpc("notifications/initialized", sid=sid, notify=True, timeout=timeout)
    return sid


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sid = session()
    if sys.argv[1] == "list":
        res, _ = rpc("tools/list", sid=sid)
        for t in res["result"]["tools"]:
            print("==", t["name"], "\n", t.get("description", "")[:600], "\n  args:", json.dumps(t.get("inputSchema", {}).get("properties", {}), ensure_ascii=False)[:600])
    else:
        arg = sys.argv[3]
        args = json.loads(open(arg, encoding="utf-8").read() if arg.endswith(".json") else arg)
        res, _ = rpc("tools/call", {"name": sys.argv[2], "arguments": args}, sid=sid)
        print(json.dumps(res, ensure_ascii=False, indent=1)[:8000])
