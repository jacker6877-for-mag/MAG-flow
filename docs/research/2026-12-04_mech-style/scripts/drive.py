import json, subprocess, sys, os
D = r"C:/Users/Jacker_Desk/AppData/Local/Temp/claude/s/260717662112/scratchpad/fstyle"
files = json.load(open(D + "/files.json", encoding="utf-8"))
tpl = open(D + "/extract.py", encoding="utf-8").read()
only = sys.argv[1:]  # 선택: 인덱스
for i, f in enumerate(files):
    if only and str(i) not in only: continue
    out = f"{D}/out/{i:02d}.json"
    if os.path.exists(out): continue
    open(D + "/_run.py", "w", encoding="utf-8").write(tpl.replace("__ID__", f["id"]).replace("__OUT__", out))
    r = subprocess.run([sys.executable, D + "/fx.py", D + "/_run.py", "300"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(i, f["name"], "|", (r.stdout.strip().replace("\n", " ")[-160:]), r.stderr[-200:], flush=True)
