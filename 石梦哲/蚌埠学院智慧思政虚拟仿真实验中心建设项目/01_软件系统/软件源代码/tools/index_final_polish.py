"""Index only fully generated final-review assets, preserving the V3 and V4 entries."""
from pathlib import Path
from build_scene_catalog import read, ROOT
import hashlib
import json

path=ROOT/"delivery/3d/catalog.json"
catalog=read(path)
for row in catalog["scenes"]:
    folder=ROOT/"delivery/3d/final"/row["scene_id"]
    manifest=read(folder/"reports/animation-manifest.json")
    view=read(folder/"reports/viewport-manifest.json")
    current=any((folder/"reports"/name).is_file() for name in
                ("party-history-gallery.json","local-history-gallery.json","rural-village-gallery.json","classroom-gallery.json","teaching-wing-gallery.json"))
    shots=sorted(view["previews"], key=lambda frame: frame["camera"]!="CAM_Entrance") if current else view["previews"]
    previews=[folder/x["path"] for x in shots]
    assert len(previews)>=7 and all(p.is_file() and p.stat().st_size>10000 for p in previews)
    row["final"]={"folder":folder.relative_to(ROOT).as_posix(),"version":5,"status":"current" if current else "review-candidate",
                  "clips":len(manifest["clips"]),"previews":[p.relative_to(ROOT).as_posix() for p in previews],
                  "preview_sha256":[hashlib.sha256(p.read_bytes()).hexdigest() for p in previews]}
path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"Ten indexed scenes, {sum(len(row['final']['previews']) for row in catalog['scenes'])} Maya views")
