import adsk.core, json
OUT = r"C:/Users/Jacker_Desk/AppData/Local/Temp/claude/s/260717662112/scratchpad/fstyle/files.json"
def run(_context: str):
    app = adsk.core.Application.get()
    rows = []
    for hub in app.data.dataHubs:
        for p in hub.dataProjects:
            def walk(f, path):
                for df in f.dataFiles:
                    rows.append({"project": p.name, "folder": path, "name": df.name, "ext": df.fileExtension, "id": df.id,
                                 "ver": df.versionNumber, "created": df.dateCreated, "modified": df.dateModified})
                for sf in f.dataFolders:
                    walk(sf, path + "/" + sf.name)
            walk(p.rootFolder, "")
    open(OUT, "w", encoding="utf-8").write(json.dumps(rows, ensure_ascii=False, indent=1))
    print(len(rows))
