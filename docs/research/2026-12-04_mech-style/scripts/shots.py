import json, sys, base64
sys.path.insert(0, r"C:/Users/Jacker_Desk/Desktop/Project/00. Claude Agents/scripts/fusion")
import fmcp
D = r"C:/Users/Jacker_Desk/AppData/Local/Temp/claude/s/260717662112/scratchpad/fstyle"
files = json.load(open(D + "/files.json", encoding="utf-8"))
def ex(src, t=300):
    res, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_execute", "arguments": {"featureType": "script", "object": {"script": src}}}, sid=fmcp.session(), timeout=t)
    return res
for i in map(int, sys.argv[1:]):
    fid = files[i]["id"]
    ex(f'''import adsk.core
def run(_c):
    app = adsk.core.Application.get()
    app.documents.open(app.data.findFileById("{fid}"), True)
    app.activeViewport.fit()
''')
    for d in ("iso-top-right", "iso-bottom-left"):
        shot, _ = fmcp.rpc("tools/call", {"name": "fusion_mcp_read", "arguments": {"queryType": "screenshot", "direction": d, "width": 1200, "height": 900, "transparentBackground": False}}, sid=fmcp.session(), timeout=120)
        for it in shot["result"]["content"]:
            data = it.get("data") or it.get("base64Data")
            if not data and it.get("type") == "text":
                try: data = json.loads(it["text"]).get("base64Data")
                except Exception: data = None
            if data:
                open(f"{D}/shot_{i:02d}_{d}.png", "wb").write(base64.b64decode(data)); break
    ex('''import adsk.core
def run(_c):
    adsk.core.Application.get().activeDocument.close(False)
''')
    print("done", i, files[i]["name"], flush=True)
