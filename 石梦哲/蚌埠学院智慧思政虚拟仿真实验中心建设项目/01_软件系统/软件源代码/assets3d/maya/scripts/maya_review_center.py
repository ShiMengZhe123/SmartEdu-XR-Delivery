"""Chinese review center in the live Maya 2025 editor."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import maya.api.OpenMaya as om
import maya.cmds as c
import maya.mel as mel

ROOT = Path(__file__).resolve().parents[3]
DELIVERY = ROOT / "delivery/3d"
VIEWS = {
    "CAM_Entrance": ("入口视角", "01_入口效果图.png"),
    "CAM_InteriorWide": ("室内广角", "02_室内广角效果图.png"),
    "CAM_KeyExhibit": ("重点展区", "03_重点展区效果图.png"),
    "CAM_FeatureExhibit": ("特色展品", "04_特色展品效果图.png"),
    "CAM_Digital": ("数字互动区", "05_数字互动区效果图.png"),
    "CAM_TopStructure": ("整体建筑俯视", "06_整体建筑俯视图.png"),
}
HUMAN_VIEW = "DH_CAM_Portrait"
HUMAN_CLIP_TITLES = {"idle": "待机", "walk": "行走", "talk": "讲解手势", "lip_flap": "基础口型"}
STATE = {"scene": None, "ceiling": None}
WINDOW = "smartEduMayaReviewCenter"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def scene_records():
    catalog = read(DELIVERY / "catalog.json")
    entries = []
    for record in catalog["scenes"]:
        advanced = record.get("final") or record.get("advanced")
        if advanced:
            path = ROOT / advanced["folder"]
            manifest = read(path / "reports/animation-manifest.json")
            source = manifest["model"]["file"]
        else:
            path = ROOT / record["folder"]
            manifest = read(path / "reports/asset-manifest.json")
            source = manifest["source"]
        entries.append({
            "id": record["scene_id"], "title": record["title"],
            "path": path, "source": path / source,
            "cameras": [camera["name"] for camera in manifest["cameras"]],
            "previews": path / "viewport-previews",
            "clips": manifest.get("clips", []),
        })
    path = DELIVERY / "SE-DIGITAL-HUMAN-001"
    manifest = read(path / "reports/digital-human-manifest.json")
    clips = [
        {"title": HUMAN_CLIP_TITLES[key], "start_frame": frames["start"], "end_frame": frames["end"],
         "teaching": frames["description"], "loop": key in {"idle", "walk"}}
        for key, frames in manifest["animations"].items()
    ]
    entries.append({"id": manifest["id"], "title": "AI 数字人 · 思政课堂",
                    "path": path, "source": path / manifest["sourcePath"],
                    "cameras": [HUMAN_VIEW], "previews": path / "renders", "clips": clips})
    return entries


def visible_model_panel():
    visible = c.getPanel(visiblePanels=True) or []
    model_panels = c.getPanel(type="modelPanel") or []
    candidates = [name for name in visible if name in model_panels] or model_panels
    if not candidates:
        raise RuntimeError("没有可用的 Maya 模型视口。")
    return candidates[0]


def configure_viewport(panel):
    c.setFocus(panel)
    c.select(clear=True)
    c.modelEditor(
        panel, edit=True, rendererName="vp2Renderer", displayAppearance="smoothShaded",
        displayTextures=True, grid=False, headsUpDisplay=False, wireframeOnShaded=False,
        locators=False, lights=False, cameras=False, joints=False, ikHandles=False,
        selectionHiliteDisplay=False,
    )
    try:
        c.modelEditor(panel, edit=True, displayLights="all", shadows=True,
                      ssaoEnable=True, ssaoAmount=1.2, ssaoRadius=.35)
    except (RuntimeError, TypeError):
        c.modelEditor(panel, edit=True, displayLights="default")


def resolve_textures(record):
    folder = record["path"] / "textures"
    missing, resolved = [], []
    modified = c.file(query=True, modified=True)
    for node in c.ls(type="file") or []:
        attr = node + ".fileTextureName"
        original = c.getAttr(attr)
        if not original:
            continue
        candidate = folder / Path(original).name
        if candidate.is_file():
            if Path(original) != candidate:
                c.setAttr(attr, str(candidate).replace("\\", "/"), type="string")
            resolved.append(candidate.name)
        elif Path(original).is_file():
            resolved.append(Path(original).name)
        else:
            missing.append(original)
    if not modified:
        c.file(modified=False)
    return {"resolved": sorted(set(resolved)), "missing": missing}


def ceiling_view(top):
    dirty = c.file(query=True, modified=True)
    previous = STATE["ceiling"]
    if top and previous is None:
        groups = c.ls("GRP_CEILING", type="transform", long=True) or []
        if groups:
            attr = groups[0] + ".visibility"
            STATE["ceiling"] = (attr, c.getAttr(attr))
            c.setAttr(attr, False)
    elif not top and previous is not None:
        attr, value = previous
        if c.objExists(attr):
            c.setAttr(attr, value)
        STATE["ceiling"] = None
    if not dirty:
        c.file(modified=False)


def set_camera(camera, panel=None):
    panel = panel or visible_model_panel()
    if c.objExists(camera):
        ceiling_view(camera == "CAM_TopStructure")
        c.modelEditor(panel, edit=True, camera=camera)
        configure_viewport(panel)
        c.refresh(force=True)
    else:
        raise RuntimeError(f"Maya 文件缺少相机 {camera}")
    return panel


def open_scene(record, camera=None, interactive=True):
    current = c.file(query=True, sceneName=True)
    if not current or Path(current).resolve() != record["source"].resolve():
        if interactive and c.file(query=True, modified=True):
            choice = c.confirmDialog(title="保护未保存的修改", message="当前 Maya 文件有未保存的修改。",
                                     button=["保存后打开", "放弃修改", "取消"],
                                     defaultButton="保存后打开", cancelButton="取消", dismissString="取消")
            if choice == "取消":
                return None
            if choice == "保存后打开":
                ceiling_view(False)
                mel.eval("SaveScene;")
                if c.file(query=True, modified=True):
                    return None
        if not record["source"].is_file():
            raise RuntimeError(f"缺少 Maya 文件 {record['source']}")
        STATE["ceiling"] = None
        c.file(str(record["source"]), open=True, force=True)
    STATE["scene"] = record
    result = resolve_textures(record)
    set_camera(camera or record["cameras"][0])
    return result


def play_scene_clip(record, clip, loop):
    c.play(state=False)
    camera = "CAM_FeatureExhibit" if "CAM_FeatureExhibit" in record["cameras"] else record["cameras"][0]
    if open_scene(record, camera) is None:
        return False
    c.playbackOptions(minTime=clip["start_frame"], maxTime=clip["end_frame"],
                      loop="continuous" if loop else "once", playbackSpeed=1)
    c.currentTime(clip["start_frame"], update=True)
    c.play(forward=True)
    return True


def launch():
    entries = scene_records()
    if c.window(WINDOW, exists=True):
        c.deleteUI(WINDOW)
    win = c.window(WINDOW, title="SmartEdu XR · 三维模型查看中心", widthHeight=(540, 700),
                   sizeable=True)
    form = c.columnLayout(adjustableColumn=True, rowSpacing=8, columnAttach=("both", 12))
    c.text(label="智慧思政教育教学中心平台", align="left", height=34)
    selected = c.textScrollList(append=[item["title"] for item in entries], selectIndexedItem=1, height=216)
    status = c.text(label="选择场景后打开模型或切换视角。", align="left", height=40, wordWrap=True)
    clip_menu = c.optionMenu(label="动画片段")
    loop = c.checkBox(label="循环播放", value=False)

    def record():
        index = (c.textScrollList(selected, query=True, selectIndexedItem=True) or [1])[0]
        return entries[index - 1]

    def show_status(message):
        c.text(status, edit=True, label=message)

    def choose_clips(*_):
        for item in c.optionMenu(clip_menu, q=True, itemListLong=True) or []:
            c.deleteUI(item)
        clips = record().get("clips", [])
        for clip in clips:
            c.menuItem(label=clip["title"], parent=clip_menu)
        if not clips:
            c.menuItem(label="独立数字人使用原文件时间轴", parent=clip_menu)
        c.optionMenu(clip_menu, edit=True, enable=bool(clips))

    def selected_clip():
        clips = record().get("clips", [])
        if not clips:
            return None
        return clips[c.optionMenu(clip_menu, q=True, select=True) - 1]

    def focus_clip(*_):
        clip = selected_clip()
        if not clip:
            return
        if not clip.get("focus"):
            open_view()
            return
        if open_scene(record(), "CAM_FeatureExhibit") is None:
            return
        focus = clip["focus"]
        eye = om.MVector(focus["position"])
        direction = (om.MVector(focus["target"]) - eye).normal()
        right = (direction ^ om.MVector(0, 1, 0)).normal()
        up = right ^ direction
        values = [[*v, 0] for v in (right, up, -direction)] + [[0, 0, 0, 1]]
        rotation = om.MTransformationMatrix(om.MMatrix(values)).rotation()
        dirty = c.file(q=True, modified=True)
        c.xform("persp", ws=True, translation=tuple(eye),
                rotation=tuple(math.degrees(a) for a in rotation))
        c.modelEditor(visible_model_panel(), edit=True, camera="persp")
        if not dirty:
            c.file(modified=False)
        show_status(clip["title"] + " · " + clip["teaching"])

    def play_clip(*_):
        clip = selected_clip()
        if clip and play_scene_clip(record(), clip, c.checkBox(loop, q=True, value=True)):
            show_status(clip["title"] + " · " + clip["teaching"])

    def open_static():
        c.play(state=False)
        open_view()
        if c.file(q=True, sceneName=True) and Path(c.file(q=True, sceneName=True)).resolve() == record()["source"].resolve():
            c.currentTime(1, update=True)

    def open_view(camera=None):
        try:
            entry = record()
            if entry["id"] == "SE-DIGITAL-HUMAN-001":
                camera = HUMAN_VIEW
            result = open_scene(entry, camera)
            if result is not None:
                show_status(f"{entry['title']} · 贴图可读 {len(result['resolved'])} 张，缺失 {len(result['missing'])} 张")
        except (RuntimeError, OSError) as error:
            show_status(str(error))

    def check_textures():
        if STATE["scene"] is None or STATE["scene"]["id"] != record()["id"]:
            open_view()
            if STATE["scene"] is None or STATE["scene"]["id"] != record()["id"]:
                return
        result = resolve_textures(record())
        summary = f"可读 {len(result['resolved'])} 张，缺失 {len(result['missing'])} 张。"
        if result["missing"]:
            summary += "\n" + "\n".join(result["missing"])
        c.confirmDialog(title="贴图检查", message=summary, button=["确定"])

    c.rowLayout(numberOfColumns=3, adjustableColumn=3, columnWidth3=(162, 162, 162))
    c.button(label="播放选中片段", width=157, height=33, command=play_clip)
    c.button(label="暂停", width=157, height=33, command=lambda *_: c.play(state=False))
    c.button(label="复原静态", width=157, height=33, command=lambda *_: open_static())
    c.setParent(form)
    c.button(label="定位选中片段的展品", height=33, command=focus_clip)
    c.button(label="打开可编辑 Maya 原件", height=36, command=lambda *_: open_view())
    c.textScrollList(selected, edit=True, selectCommand=choose_clips)
    choose_clips()
    c.textScrollList(selected, edit=True, doubleClickCommand=lambda *_: open_view())
    for pair in (list(VIEWS.items())[:3], list(VIEWS.items())[3:]):
        c.rowLayout(numberOfColumns=3, adjustableColumn=3, columnWidth3=(162, 162, 162))
        for camera, (label, _) in pair:
            c.button(label=label, width=157, height=33, command=lambda *_, value=camera: open_view(value))
        c.setParent(form)
    c.rowLayout(numberOfColumns=3, adjustableColumn=3, columnWidth3=(162, 162, 162))
    c.button(label="检查贴图", width=157, height=35, command=lambda *_: check_textures())
    c.button(label="打开 FBX 目录", width=157, height=35, command=lambda *_: os.startfile(record()["path"] / "fbx"))
    c.button(label="查看效果图", width=157, height=35, command=lambda *_: os.startfile(record()["previews"]))
    c.setParent(form)
    c.showWindow(win)
    return win
