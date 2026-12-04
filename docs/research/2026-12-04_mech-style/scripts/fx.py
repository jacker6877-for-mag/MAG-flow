"""Fusion MCP로 스크립트 파일 실행: python fx.py <script.py> [timeout]"""
import sys, json
sys.path.insert(0, r"C:/Users/Jacker_Desk/Desktop/Project/00. Claude Agents/scripts/fusion")
import fmcp
sys.stdout.reconfigure(encoding="utf-8")
src = open(sys.argv[1], encoding="utf-8").read()
sid = fmcp.session()
res, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": src}}}, sid=sid, timeout=int(sys.argv[2]) if len(sys.argv) > 2 else 300)
r = res.get("result", res)
for c in r.get("content", []):
    print(c.get("text", ""))
if r.get("isError"): sys.exit(1)
