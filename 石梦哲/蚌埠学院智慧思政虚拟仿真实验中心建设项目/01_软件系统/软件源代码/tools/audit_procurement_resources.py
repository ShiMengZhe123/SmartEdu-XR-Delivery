"""Refresh the technical inventory from the live scene catalog and tender extract."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.xr.anhui_spaces import SPACE_ROOT, SPACE_TITLES, SPACES  # noqa: E402
from apps.xr.practice_catalog import GALLERY_SLUGS  # noqa: E402
from apps.xr.practice_sources import SOURCE_TASKS, SourceTask  # noqa: E402
from apps.xr.practice_tasks import MOTION_TASKS, OBJECTIVE_TASKS, ObjectiveTask  # noqa: E402
from apps.xr.teaching_collections import ANHUI_TOPICS, THREE_D_RESOURCES, course_mapping  # noqa: E402
from apps.xr.teaching_models import MODELS, TOPIC_MODELS  # noqa: E402

PRACTICE_TARGETS = (20, 20, 20, 20, 30, 25, 15, 10, 25, 15)


def validate_activities(resources):
    clips = {}
    for resource in resources:
        folder = ROOT / resource["file"]
        manifest = read_json(folder.parent.parent / "reports/animation-manifest.json")
        clips[resource["id"][-3:]] = {clip["id"]: clip for clip in manifest["clips"]}
    ids, questions, goals = set(), set(), set()
    for task in MOTION_TASKS + SOURCE_TASKS:
        clip = clips[task.scene].get(task.clip)
        if isinstance(task, SourceTask):
            if len(set(task.sources)) != 3 or any(not 1 <= n <= (8 if task.scene == "008" else 24) for n in task.sources):
                raise ValueError(f"{task.id} 研习材料组合无效")
            if task.scene != "008":
                runtime = next(resource["file"] for resource in resources if resource["id"].endswith(task.scene))
                textures = (ROOT / runtime).parent.parent / "textures"
                if any(not (textures / f"board_{n:02}.png").is_file() for n in task.sources):
                    raise ValueError(f"{task.id} 缺少研习展板")
        elif not clip or not clip.get("asset_id") or not clip.get("focus"):
            raise ValueError(f"{task.id} 无有效模型、动画或视角")
        if (not re.fullmatch(r"[a-z0-9-]+", task.id) or task.id in ids or
                task.question in questions or task.goal in goals):
            raise ValueError(f"{task.id} 独立教学目标、题目或 ID 重复或无效")
        if not all((task.goal, task.observe, task.question, task.feedback)) or (
                len(set(task.options)) != 3 or task.correct not in range(3)):
            raise ValueError(f"{task.id} 教学内容、反馈或评价条件不完整")
        if not isinstance(task, SourceTask) and (task.mode not in {"mid", "slow", "play", "end"} or not task.correction):
            raise ValueError(f"{task.id} 操作规则或错误反馈不完整")
        ids.add(task.id)
        questions.add(task.question)
        goals.add(task.goal)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def resource_inventory():
    catalog = read_json(ROOT / "delivery/3d/catalog.json")
    browser = read_json(ROOT / "docs/evidence/P12-proximity-playback.json")
    verified = {item["scene"] for item in browser["scenes"]}
    resources = []
    for entry in catalog["scenes"]:
        scene_id = entry["scene_id"]
        current = entry["final"]
        folder = ROOT / current["folder"]
        manifest = read_json(folder / "reports/animation-manifest.json")
        runtime = folder / manifest["runtime_glb"]
        with runtime.open("rb") as handle:
            checksum = hashlib.file_digest(handle, "sha256").hexdigest()
        if checksum != manifest["runtime_sha256"]:
            raise ValueError(f"{scene_id} 运行文件校验不一致")
        source = folder / manifest["model"]["file"]
        if not source.is_file():
            raise FileNotFoundError(source)
        resources.append({
            "id": scene_id,
            "name": entry["title"],
            "type": "三维虚拟教学场馆",
            "theme": entry["title"],
            "course": "待校方按课程大纲确认",
            "intro": entry.get("description") or f"使用{entry['title']}中的展陈及实践内容开展教学观察。",
            "objective": "按所选专题观察展陈并完成原场馆的教学实践。正式教学目标待审校。",
            "source": source.relative_to(ROOT).as_posix(),
            "file": runtime.relative_to(ROOT).as_posix(),
            "sha256": checksum,
            "thumbnail": current["previews"][0],
            "entry": f"/learning/xr/{entry['showcase_slug']}/",
            "usage": "在现有授权场景列表中打开，按场馆地图及互动说明使用。",
            "license": "工程已有原创技术资产，正式内容与素材授权待核",
            "pc": "已做桌面浏览器验证" if scene_id[-3:] in verified else "待验证",
            "android": "安卓真机待验证",
            "vr": "头显真机待验证",
            "test_record": "docs/evidence/P12-proximity-playback.json",
            "procurement_accepted": False,
        })
    return resources


def procurement_items():
    raw = (ROOT / "docs/招标文件/原始采购需求_文本提取件.txt").read_text(encoding="utf-8-sig")
    rows = []
    for line in raw.splitlines():
        match = re.match(r"^R(\d+): (\d+) \| ([^|]+) \|", line)
        if not match or not 2 <= int(match[1]) <= 39 or int(match[2]) != int(match[1]) - 1:
            continue
        if not rows and (match[2], match[3].strip()) != ("1", "思政教育教学中心平台"):
            continue
        item = int(match[2])
        if 1 <= item <= 38 and (not rows or item == rows[-1]["item"] + 1):
            rows.append({"item": item, "name": match[3].strip()})
    if len(rows) != 38:
        raise ValueError(f"提取件匹配到 {len(rows)} 个采购物项")
    statuses = {
        1: ("软件", "部分实现", "多端独立客户端、整班课堂、语音与正式部署待完善"),
        2: ("设备", "外部依赖", "待原厂规格、服务器实机与验收"),
        3: ("设备", "外部依赖", "待 GPU 主机、授权模型和实机推理压测"),
        4: ("资源", "部分实现", "200 项内部实训、十馆及 002 全景样板可核，正式采购资源仍须按独立载体、课程、终端和授权核定"),
        5: ("资源", "部分实现", "六个专题含教学页面、馆内实训、视频和字幕，实景、权威史料和校方审校待核"),
        6: ("软件与授权", "部分实现", "PDF 交互课与本机讲解已实测，数字人数量、克隆、实时语音和视频导出待交付"),
        7: ("设备与资源", "外部依赖", "骑行设备、协议和 20 种正式教学资源待核"),
        8: ("设备与资源", "外部依赖", "体感屏、摄像头 SDK 与教学资源待核"),
        9: ("设备与资源", "外部依赖", "Marker 沙盘实物、协议及课件待核"),
        10: ("资源", "部分实现", "15 项不同教学资源具备 Web 运行入口，正式主题口径、授权和校方验收待核"),
        11: ("软件", "部分实现", "门户可运行，校方内容、机构配置、运维和正式联调待验"),
        32: ("设备与资源", "外部依赖", "滑轨屏实物、接口和独立课程清单待核"),
        38: ("现场实施", "外部依赖", "现场布线、实机联调、培训、试运行和签收待验"),
    }
    for row in rows:
        kind, status, evidence = statuses.get(row["item"], (
            "设备或配套服务", "外部依赖", "待采购原件核定、供应商证明及现场验收",
        ))
        row.update(category=kind, status=status, evidence=evidence)
    return rows


def main():
    resources = resource_inventory()
    validate_activities(resources)
    closed_loops = {row["id"]: row["clip"] for row in
                    read_json(ROOT / "docs/evidence/practice-tasks.json")["verified"]}
    baseline_tasks = set(closed_loops)
    closeout = read_json(ROOT / "docs/evidence/practice-closeout.json")
    closed_loops.update({row["id"]: row["clip"] for row in closeout["animation"] if row["passedPersisted"]})
    objective_path = "docs/evidence/practice-objective.json"
    objective = read_json(ROOT / objective_path)["verified"]
    closed_loops.update({row["id"]: row["clip"] for row in objective if row["passedPersisted"]})
    reviewed_sources = {row["id"]: row["sources"] for row in closeout["sources"] if row["passedPersisted"]}
    by_scene = {item["id"][-3:]: item for item in resources}
    activities = []
    for item in MOTION_TASKS + SOURCE_TASKS:
        row = asdict(item)
        row.pop("correct")
        row.pop("feedback")
        row.pop("correction", None)
        row.pop("checkpoint", None)
        scene = by_scene[item.scene]
        is_source = isinstance(item, SourceTask)
        pc_result = (reviewed_sources.get(item.id) == list(item.sources) if is_source
                     else closed_loops.get(item.id) == item.clip)
        proposed_course, mapping_basis = course_mapping(item)
        row.update(entry=f"/learning/xr/practice/{item.id}/", thumbnail=scene["thumbnail"],
                   file=scene["file"], source=scene["source"], course=scene["course"], license=scene["license"],
                   course_proposed=proposed_course, course_mapping_basis=mapping_basis,
                   interaction_mode="材料核对与判分" if is_source else (
                       f"播放器检查点 {item.mode}、判分与复位"),
                   pc_tested=pc_result, windows_tested=False, android_tested=False, vr_tested=False,
                   rights_verified=False, content_reviewed=False, signed_off=False)
        row.update(steps=[label for _, label in item.steps],
                   test_record=(objective_path if isinstance(item, ObjectiveTask)
                                else "docs/evidence/practice-tasks.json" if item.id in baseline_tasks
                                else "docs/evidence/practice-closeout.json"))
        if is_source:
            row.update(media_entries=[f"/learning/xr/{GALLERY_SLUGS[item.scene]}/board/{n}/" for n in item.sources]
                       if item.scene != "008" else [f"/learning/xr/{GALLERY_SLUGS[item.scene]}/"])
        activities.append(row)
    manifest_ref = "delivery/3d/teaching/models/manifest.json"
    model_entries = read_json(ROOT / manifest_ref)["exhibits"]
    if set(model_entries) != set(MODELS):
        raise ValueError("独立模型目录和运行清单不一致")
    space_manifest = read_json(ROOT / SPACE_ROOT / "manifest.json")
    if set(space_manifest["spaces"]) != set(SPACES):
        raise ValueError("安徽专题空间目录与运行清单不一致")

    def space_reference(key):
        return {
            "title": SPACE_TITLES[key], "entry": f"/learning/xr/anhui/{key}/space/",
            "checkpoints": [stop.title for stop in SPACES[key]],
            "files": {kind: file | {"file": f"{SPACE_ROOT}/{file['file']}"}
                      for kind, file in space_manifest["spaces"][key]["files"].items()},
        }

    def model_reference(collection, key, model_key):
        row = model_entries[model_key]
        return {"asset": f"delivery/3d/teaching/models/{row['file']}", "sha256": row["sha256"],
                "viewer": f"/learning/xr/models/{collection}/{key}/{model_key}/"}

    targets = {resource["id"]: count for resource, count in zip(resources, PRACTICE_TARGETS, strict=True)}
    payload = {
        "source": "docs/招标文件/原始采购需求_文本提取件.txt",
        "procurement_original": "91  蚌埠学院智慧思政虚拟仿真实验中心建设项目.docx",
        "procurement_original_sha256": "a79b19965450ab9c557abff57978424eb7c2e5c78884cb81a491506efd3b9a24",
        "counts": {
            "vr_required": 200, "technical_scene_candidates": len(resources),
            "confirmed_procurement_resources": 0,
        },
        "vr_development_plan": {
            "status": "内部规划，按独立教学目标和采购口径复核后落实",
            "targets_by_scene": targets,
            "remaining_by_scene": {
                key: target - sum(row["scene"] == key[-3:] for row in activities)
                for key, target in targets.items()
            },
            "technical_pc_scene_tests": len(resources),
            "android_device_tests": 0,
            "vr_device_tests": 0,
            "verified_rights_and_content": 0,
            "development_frozen": True,
        },
        "resources": resources,
        "internal_practice_activities": activities,
        "internal_practice_count": len(activities),
        "internal_practice_pc_verified": sum(row["pc_tested"] for row in activities),
        "course_mapping": {
            "scope": "教学使用初步映射，待校方课纲审校",
            "counts": dict(Counter(row["course_proposed"] for row in activities)),
        },
        "runtime_resource_types": {
            "scope": "技术载体及样板。不同载体共享来源，不合计为独立采购资源",
            "virtual_venues": len(resources),
            "interactive_panorama_venues": 1,
            "panorama_video_count": 1,
            "panorama_entry": "/learning/xr/panorama/",
            "panorama_manifest": "delivery/3d/final/SE-SCENE-002/panorama/manifest.json",
            "standalone_simulation_model_packs": len(THREE_D_RESOURCES),
            "separate_anhui_exhibit_models": len(model_entries) - len(THREE_D_RESOURCES),
            "separate_anhui_teaching_spaces": len(space_manifest["spaces"]),
            "standalone_model_manifest": manifest_ref,
            "in_venue_clips": len({(row["scene"], row["clip"]) for row in activities if row["clip"]}),
        },
        "internal_quality_review": {
            "scope": "内部内容及交互分层核查，不能换算为正式采购数量",
            "original_items": len(activities),
            "confirmed_procurement_resources": 0,
            "unique_animation_references": len({(r.scene, r.clip) for r in MOTION_TASKS}),
            "unique_material_combinations": len({(r.scene, tuple(sorted(r.sources))) for r in SOURCE_TASKS}),
            "motion_state_and_grading": len(MOTION_TASKS),
            "material_review_and_grading": len(SOURCE_TASKS),
            "self_confirmed_observation_and_grading": 0,
            "converted_objective_checkpoints": len(OBJECTIVE_TASKS),
        },
        "independent_collections": [
            {"requirement": "3D 思政资源", "required": 15, "verified": 0, "scope": "采购条目 10",
             "local_runs": len(THREE_D_RESOURCES), "entry": "/learning/xr/resources/",
             "resources": [{"title": item.title, "theme": item.theme, "exercise": item.exercise,
                            "entry": f"/learning/xr/resources/{item.key}/",
                            "model": model_reference("catalog", item.key, item.key)}
                           for item in THREE_D_RESOURCES]},
            {"requirement": "安徽定制专题", "verified": 0, "scope": "采购条目 5",
             "local_runs": len(ANHUI_TOPICS), "entry": "/learning/xr/anhui/",
             "media_manifest": "delivery/3d/teaching/anhui/manifest.json",
             "space_manifest": f"{SPACE_ROOT}/manifest.json",
             "resources": [{"title": topic.title, "course_proposed": topic.course, "exercises": topic.exercises,
                            "entry": f"/learning/xr/anhui/{topic.key}/",
                            "space": space_reference(topic.key),
                            "exhibits": [model_reference("anhui", topic.key, key) for key in TOPIC_MODELS[topic.key]]}
                           for topic in ANHUI_TOPICS]},
            {"requirement": "VR 骑行内容", "required": 20, "verified": 0, "scope": "采购条目 7"},
            {"requirement": "AR 体感课件", "verified": 0, "scope": "采购条目 8"},
            {"requirement": "Marker 沙盘课件", "verified": 0, "scope": "采购条目 9"},
            {"requirement": "滑轨屏课件", "verified": 0, "scope": "采购条目 32"},
        ],
        "items": procurement_items(),
    }
    output = ROOT / "docs/product-v1/采购物项及教学资源清单.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(resources)} resource candidates; {len(payload['items'])} procurement items")


if __name__ == "__main__":
    main()
