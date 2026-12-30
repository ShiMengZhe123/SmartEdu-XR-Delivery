# -*- coding: utf-8 -*-
"""V4 GLB material correction. Non-destructive, preserves geometry, skins, animation,
textures, node names and all non-JSON chunks. Python standard library only.
Unknown materials and textured metallic/roughness maps are left untouched.
"""
import argparse, json, re, struct, hashlib
from pathlib import Path

# Explicit material families from actual V4 assets; conservative physically based defaults.
PROFILES = {
    "floor": (0.0, .63), "wall": (0.0, .82), "wood": (0.0, .55),
    "ceiling": (0.0, .85), "black": (0.0, .68), "red": (0.0, .65),
    "blue": (0.0, .58), "white": (0.0, .62), "green": (0.0, .66),
    "orange": (0.0, .56), "brass": (.85, .34), "bronze": (.70, .48),
    "steel": (.85, .37), "stone": (0.0, .72), "tile": (0.0, .49),
    "paper": (0.0, .88), "ink": (0.0, .81), "clay": (0.0, .82),
    "porcelain": (0.0, .23), "light": (0.0, .48), "timeline": (0.0, .74),
    "board": (0.0, .78), "oak": (0.0, .58), "ivory": (0.0, .65),
    "hero": (0.0, .74),
    "ceilingwarm": (0.0, .85), "ceilingbaffle": (0.0, .85),
    "porcelainblue": (0.0, .33),
}
# Do not change glass, water, screens, skin/hair, unknown metallic parts or texture maps.
def family(name):
    m = re.fullmatch(r"MAT_board_\d+(?:_\d{3})?", name, re.I)
    if m: return "board"
    m = re.fullmatch(r"MAT_([a-z]+)(?:_\d{3})?", name, re.I)
    if m: return m[1].lower()
    m = re.fullmatch(
        r"ADV_M_(Brass|Black|Oak|Ivory|Stone|CeilingWarm|CeilingBaffle|PorcelainBlue|Paper|Red|Blue|Green|Light|Board)",
        name,re.I,
    )
    return m[1].lower() if m else None

def chunks(blob):
    if len(blob)<20 or struct.unpack_from("<4sII",blob)!=(b"glTF",2,len(blob)):
        raise ValueError("Invalid GLB 2.0 header")
    off=12; result=[]
    while off<len(blob):
        if off+8>len(blob): raise ValueError("Truncated chunk")
        n,kind=struct.unpack_from("<I4s",blob,off); off+=8
        if n%4 or off+n>len(blob): raise ValueError("Invalid chunk length")
        result.append((kind,blob[off:off+n])); off+=n
    if not result or result[0][0]!=b"JSON": raise ValueError("Missing JSON")
    return result

def polish(blob):
    ch=chunks(blob)
    doc=json.loads(ch[0][1])
    changes=[]; skipped=[]
    for i,mat in enumerate(doc.get("materials",[])):
        name=mat.get("name",""); key=family(name)
        pbr=mat.get("pbrMetallicRoughness")
        # Preserve special surfaces and physical extension semantics.
        if key not in PROFILES or not isinstance(pbr,dict) or "metallicRoughnessTexture" in pbr or mat.get("extensions") or mat.get("alphaMode","OPAQUE")!="OPAQUE":
            skipped.append(name); continue
        old=[pbr.get("metallicFactor",1),pbr.get("roughnessFactor",1)]
        new=list(PROFILES[key])
        if old!=new:
            pbr["metallicFactor"],pbr["roughnessFactor"]=new
            changes.append({"index":i,"name":name,"before":old,"after":new})
    if not changes: return blob,changes,skipped
    raw=json.dumps(doc,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")
    raw+=b" "*((-len(raw))%4)
    updated=[(b"JSON",raw)]+ch[1:]
    body=b"".join(struct.pack("<I4s",len(data),kind)+data for kind,data in updated)
    result=struct.pack("<4sII",b"glTF",2,12+len(body))+body
    # Verify every field except the two intended material scalars is unchanged.
    before=json.loads(ch[0][1]); after=json.loads(chunks(result)[0][1])
    for row in changes:
        i=row["index"]
        for field in ("metallicFactor", "roughnessFactor"):
            before["materials"][i]["pbrMetallicRoughness"][field]=after["materials"][i]["pbrMetallicRoughness"][field]
    if before!=after or chunks(result)[1:]!=ch[1:]:
        raise RuntimeError("Unexpected non-material change")
    return result,changes,skipped

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("source",type=Path); ap.add_argument("output",type=Path)
    args=ap.parse_args()
    if not args.source.is_file() or args.source.resolve()==args.output.resolve() or args.output.exists():
        raise SystemExit("Use an existing source and a NEW output path.")
    report=args.output.with_suffix(".material-review.json")
    if report.exists(): raise SystemExit("Report path already exists.")
    data=args.source.read_bytes(); updated,changes,skipped=polish(data)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("xb") as f: f.write(updated)
    record={"source":str(args.source),"output":str(args.output),
            "before_sha256":hashlib.sha256(data).hexdigest(),
            "after_sha256":hashlib.sha256(updated).hexdigest(),
            "changes":changes,"unmodified_materials":skipped}
    with report.open("x",encoding="utf-8") as f: json.dump(record,f,ensure_ascii=False,indent=2)
    print(f"{len(changes)} corrected materials; original untouched. {report}")
if __name__=="__main__": main()
