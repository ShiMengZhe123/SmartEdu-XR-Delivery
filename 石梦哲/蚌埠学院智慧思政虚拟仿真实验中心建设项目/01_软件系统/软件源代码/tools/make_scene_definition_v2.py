"""Resolve actual authorized asset ID to a scene definition JSON; never writes DB."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--output",required=True)
p.add_argument("--asset-id",type=int,required=True)
p.add_argument("--destination",required=True)
a=p.parse_args()
if a.asset_id<=0: raise SystemExit("Use a real SceneAsset ID")
out=Path(a.output)
t=json.loads((out/"reports"/"scene-binding-template.json").read_text(encoding="utf-8"))
manifest=json.loads((out/"reports"/"asset-manifest.json").read_text(encoding="utf-8"))
environment=t["environment"]
environment["collision_proxies"]=manifest.get("collision_proxies",[])
version=manifest.get("version","V2")
base_id="scene-base-"+version.lower().replace(".","-")
hotspots=[dict(item,owner_object_id=base_id) for item in t["hotspots"]]
data={"schema":1,"objects":[{"id":base_id,"name":"党史教育展馆 "+version,"asset_id":a.asset_id,
 "transform":t["transform"],"material_color":t["material_color"],"visible":True,
 "collision_proxies":manifest.get("collision_proxies",[])}],
 "hotspots":hotspots,"environment":environment}
dest=Path(a.destination)
with dest.open("x",encoding="utf-8") as f: json.dump(data,f,ensure_ascii=False,indent=2)
print("Definition generated; validate authorization and save via existing XR service:",dest)
