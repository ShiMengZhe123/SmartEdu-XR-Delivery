"""生成中文交付副本，不改动运行资产、数据库、Maya内部节点或历史版本。
Python 3.12 标准库。默认仅预检；--apply 创建新目录。
"""
import argparse, csv, hashlib, json, re, shutil
from pathlib import Path
from collections import Counter

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()

def label(key):
    direct={"full":"完整场景","architecture":"建筑结构","exhibition":"展陈组合",
            "furniture":"家具组合","central":"中心艺术装置","ceiling":"吊顶及灯具",
            "floor":"地面","walls":"墙体","foyer-feature":"序厅主题组合","open-book":"书页艺术装置",
            "digital-console":"数字互动台"}
    if key.lower() in direct:return direct[key.lower()]
    zones={"achievement":"建设成就区","digital":"数字互动区","history":"历史发展区","special":"专题教育区"}
    if key.startswith("zone-") and key[5:] in zones:return zones[key[5:]]+"_展区组合"
    m=re.fullmatch(r"(achievement|digital|history|special)-(bench|cabinet|panel)(?:-(\d+))?",key)
    if m:
        return zones[m[1]]+"_"+{"bench":"长椅","cabinet":"展柜","panel":"展板"}[m[2]]+("_"+m[3].zfill(2) if m[3] else "")
    raise ValueError("未登记模型键，禁止猜测："+key)

def preview_name(name):
    mapping={
        "01-CAM_Entrance.png":"入口视角.png",
        "02-CAM_InteriorWide.png":"室内广角.png",
        "03-CAM_KeyExhibit.png":"重点展陈.png",
        "04-CAM_TopStructure.png":"俯视结构.png",
        "05-CAM_Digital.png":"数字互动展区.png",
        "digital-human-portrait.png":"数字人角色预览.png",
    }
    return mapping.get(name,name)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--project",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--apply",action="store_true")
    a=p.parse_args(); root=a.project.resolve(); dest=a.output.resolve()
    if dest.exists():raise SystemExit("输出目录必须不存在，避免覆盖历史交付。")
    if not (root/"README.md").is_file():raise SystemExit("缺少项目根 README.md")
    catalog=json.loads((root/"delivery/3d/catalog.json").read_text(encoding="utf-8"))
    scenes=catalog["scenes"]
    if len(scenes)!=10 or len({s["scene_id"] for s in scenes})!=10:raise SystemExit("场景目录并非十个唯一场景")
    plan=[]
    def add(src,rel,kind,asset_id,display_name=""):
        if not src.is_file() or src.is_symlink() or not src.resolve().is_relative_to(root):
            raise ValueError("缺失或不安全路径："+str(src))
        if src.stat().st_size==0:raise ValueError("空文件："+str(src))
        if src.suffix.lower() in {".fbx",".glb",".ma",".mb"}:
            with src.open("rb") as f: head=f.read(128)
            if head.startswith(b"version https://git-lfs.github.com/spec/"):raise ValueError("LFS 指针："+str(src))
        plan.append((src,Path(rel),kind,asset_id,display_name))
    for s in scenes:
        sid=s["scene_id"]; title=s["title"]
        if not re.fullmatch(r"SE-SCENE-\d{3}",sid) or re.search(r'[\\/:*?"<>|]',title):raise ValueError("不安全场景名称")
        folder=root/Path(s["folder"].replace("\\","/"))
        target=Path("三维模型")/(sid[-3:]+"_"+title)
        fbx=sorted((folder/"fbx").glob("*.fbx"))
        glb=sorted((folder/"glb").glob("*.glb"))
        if len(fbx)!=s["exports"] or {x.stem for x in fbx}!={x.stem for x in glb}:raise ValueError("FBX/GLB 配对或数量异常："+sid)
        prefix=sid+("-V21" if sid.endswith("001") else "")+"-"
        for f in fbx+glb:
            if not f.stem.startswith(prefix):raise ValueError(f.name)
            key=f.stem[len(prefix):]; new=title+"_"+label(key)
            sub="FBX三维模型" if f.suffix==".fbx" else "GLB运行模型"
            add(f,target/sub/(new+f.suffix),"model",sid+":"+key,new)
            # 保留原始 .fbm 文件夹，同时提供中文同名伴随贴图目录，兼容两类引用。
            if f.suffix==".fbx":
                companion=f.with_suffix(".fbm")
                if companion.is_dir():
                    for t in companion.rglob("*"):
                        if t.is_file():
                            for name in {companion.name,new+".fbm"}:
                                add(t,target/sub/name/t.relative_to(companion),"texture",sid+":"+key,new)
        for f in (folder/"model-source").glob("*"):
            if f.is_file():
                source_name=f"{title}_模型原件{f.suffix}" if f.suffix.lower() in {".ma",".mb"} else f.name
                add(f,target/"模型原件"/source_name,"source",sid,f"{title}_模型原件")
        for sub,cn in [("textures","贴图及材质"),("reports","原始验证报告"),("viewport-previews","效果图")]:
            for f in (folder/sub).rglob("*"):
                if f.is_file():
                    rel=f.relative_to(folder/sub)
                    if sub=="viewport-previews":
                        rel=rel.with_name(preview_name(rel.name))
                    add(f,target/cn/rel,sub,sid,preview_name(f.name) if sub=="viewport-previews" else "")
    # 数字人名称依据现有 manifest；不改骨骼及动画名。
    dh=root/"delivery/3d/SE-DIGITAL-HUMAN-001"
    for sub,cn in [("fbx","FBX三维模型"),("glb","GLB运行模型"),("model-source","模型原件"),("textures","贴图及材质"),("reports","原始验证报告"),("renders","效果图")]:
        for f in (dh/sub).rglob("*"):
            if f.is_file():
                name=f.name
                if f.parent==dh/sub and f.suffix.lower() in {".fbx",".glb"}:
                    if f.stem!="SE-DIGITAL-HUMAN-001-Full":raise ValueError("未知数字人导出："+f.name)
                    name="思政课堂数字人_完整角色"+f.suffix
                elif sub=="model-source" and f.suffix.lower() in {".ma",".mb"}:
                    name="思政课堂数字人_模型原件"+f.suffix
                elif sub=="renders":
                    name=preview_name(name)
                add(f,Path("三维模型/011_思政课堂数字人")/cn/f.relative_to(dh/sub).parent/name,sub,"SE-DH-001",name)
    if not any(x[3]=="SE-DH-001" and x[0].suffix==".fbx" for x in plan):raise ValueError("缺少数字人FBX")
    keys=[str(x[1]).casefold() for x in plan]
    if len(keys)!=len(set(keys)):raise ValueError("交付路径冲突")
    print("预检通过，文件数",len(plan),"模型格式统计",dict(Counter(x[0].suffix for x in plan if x[2]=="model")))
    if not a.apply:return
    dest.mkdir(parents=True)
    records=[]
    for src,rel,kind,aid,display_name in plan:
        to=dest/rel;to.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,to)
        digest=sha(src)
        if sha(to)!=digest:raise IOError("复制校验失败："+str(to))
        records.append(dict(asset_id=aid,kind=kind,display_name=display_name,runtime_source=src.relative_to(root).as_posix(),delivery_path=rel.as_posix(),sha256=digest,bytes=src.stat().st_size))
    with (dest/"模型名称与路径对照表.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    (dest/"模型资产清单.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
    (dest/"README.md").write_text("# 中文模型交付目录\n\n本目录是原始运行资产的校验副本。FBX/GLB、Maya交付副本、效果图和数字人预览采用中文命名；原始内部ID、骨骼和动画名称不变，程序仍使用工程内稳定路径。原始验证报告保留原名以便追溯。Maya跨机器打开需重新定位贴图。所有场景仍按实际验收状态管理，必须实际重导入中文FBX并检查贴图后再签收。\n",encoding="utf-8")
    print("已完成复制及SHA256核验：",dest)
if __name__=="__main__":main()
