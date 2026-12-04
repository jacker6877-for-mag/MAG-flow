import json, glob, collections, statistics as st, sys
sys.stdout.reconfigure(encoding="utf-8")
files = json.load(open("files.json", encoding="utf-8"))
R = {}
for p in glob.glob("out/*.json"):
    i = int(p[-7:-5]); R[i] = json.load(open(p, encoding="utf-8")); R[i]["meta"] = files[i]
def kind(m):
    f = m["folder"]; n = m["name"]
    if "assembly" in n.lower() or n in ("Full_Package",): return "assy"
    if "기구" in f or n.startswith("Case"): return "case"
    if "PCB" in f and ("PCB" in n): return "pcb"
    return "part"
G = collections.defaultdict(list)
for i, r in R.items(): G[kind(r["meta"])].append(i)
print({k: len(v) for k, v in G.items()}, "errors:", [R[i]["meta"]["name"] for i in R if "error" in R[i]])
def agg(ids, key):
    out = []
    for i in ids: out += [x for x in R[i].get(key, []) if x]
    return out
for k in ("case", "part", "pcb", "assy"):
    ids = G[k]
    print(f"\n===== {k} ({len(ids)}) =====")
    tl = collections.Counter()
    for i in ids: tl.update(R[i].get("timeline", {}))
    print("timeline:", tl.most_common(25))
    print("designType:", collections.Counter(R[i].get("designType") for i in ids))
    for key in ("fillets", "chamfers", "extrudes", "webs", "ribs"):
        v = agg(ids, key)
        if v: print(key, len(v), "common:", collections.Counter(v).most_common(12))
    sh = agg(ids, "shell")
    if sh: print("shell(in,out):", collections.Counter(map(tuple, sh)).most_common(10))
    ho = agg(ids, "holes")
    if ho: print("holes:", collections.Counter((h["dia"], h["type"], h["csk_dia"], h["cb_dia"]) for h in ho).most_common(12))
    th = agg(ids, "threads")
    if th: print("threads:", collections.Counter(th).most_common())
    sk = collections.Counter()
    for i in ids: sk.update(R[i].get("sketches", {}))
    print("sketches:", dict(sk))
    mats = collections.Counter(b.get("mat") for i in ids for b in R[i].get("bodies", []))
    print("materials:", mats.most_common(8))
    apps = collections.Counter(b.get("app") for i in ids for b in R[i].get("bodies", []))
    print("appearances:", apps.most_common(8))
    up = [(R[i]["meta"]["name"], R[i]["userParams"]) for i in ids if R[i].get("userParams")]
    print("userParams:", up[:15])
    rn = collections.Counter(n for i in ids for n in R[i].get("renamed", []))
    print("renamed features:", rn.most_common(40))
    j = collections.Counter()
    for i in ids: j.update(R[i].get("joints", {}))
    print("joints:", dict(j))
for i in sorted(G["case"] + G["assy"]):
    r = R[i]; m = r["meta"]
    big = sorted(r.get("bodies", []), key=lambda b: -b["vol_cm3"])[:4]
    print(f"\n[{i}] {m['project']}/{m['name']} v{m['ver']} tl={r.get('timeline_len')} comps={r.get('components')} occ={r.get('occurrences')} xref={r.get('xref_occ')}")
    print("   comps:", r.get("comp_names", [])[:25])
    for b in big: print("   body", b["comp"], b["name"], b["size"], b["vol_cm3"], b["mat"])
