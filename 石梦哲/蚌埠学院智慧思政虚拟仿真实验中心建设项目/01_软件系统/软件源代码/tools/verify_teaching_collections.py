"""Audit existing exercises, their actual model data, and provisional course placements."""

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import file_digest
from pathlib import Path
import json
import re
import struct

from audit_procurement_resources import ROOT, read_json, resource_inventory, validate_activities
from apps.xr.anhui_spaces import SPACE_ROOT, SPACES
from apps.xr.practice_sources import SOURCE_TASKS, SourceTask, assess_source_step
from apps.xr.practice_tasks import MOTION_TASKS, OBJECTIVE_TASKS, ObjectiveTask, assess_step
from apps.xr.teaching_collections import ANHUI_SOURCES, ANHUI_TOPICS, THREE_D_RESOURCES, course_mapping
from apps.xr.teaching_models import MODELS, TOPIC_MODELS


def glb_clip_ids(path):
    with path.open("rb") as handle:
        magic, version, size, json_size, chunk_type = struct.unpack("<4sIIII", handle.read(20))
        if (magic, version, size, chunk_type) != (b"glTF", 2, path.stat().st_size, 0x4E4F534A):
            raise ValueError(f"运行模型不是完整 GLB：{path}")
        model = json.loads(handle.read(json_size))
    if not model.get("meshes"):
        raise ValueError(f"运行模型不包含真实网格：{path}")
    return {clip["name"] for clip in model.get("animations", ()) if clip["channels"]}


def inspect_model_packs(venues):
    folder = ROOT / "delivery/3d/teaching/models"
    manifest = read_json(folder / "manifest.json")
    if set(manifest["exhibits"]) != set(MODELS):
        raise ValueError("Independent model manifest differs from catalog")
    for key, specification in MODELS.items():
        row = manifest["exhibits"][key]
        venue = venues[specification.scene]
        path = folder / row["file"]
        with path.open("rb") as source:
            digest = file_digest(source, "sha256").hexdigest()
        if (digest != row["sha256"] or path.stat().st_size != row["bytes"]
                or row["source_sha256"] != venue["sha256"] or row["source_maya"] != venue["source"]
                or glb_clip_ids(path) != set(specification.clips)):
            raise ValueError(f"Model pack does not match runtime manifest: {key}")
    if len({row["sha256"] for row in manifest["exhibits"].values()}) != len(MODELS):
        raise ValueError("Independent models have exact duplicate payloads")
    return manifest["exhibits"]


def assert_task_assessment(activity):
    wrong = str((activity.correct + 1) % len(activity.options))
    right = str(activity.correct)
    if isinstance(activity, SourceTask):
        if (len(set(activity.sources)) != len(activity.sources) or len(activity.sources) < 2
                or not assess_source_step(activity, "sources", {
                    "source_first": str(activity.sources[0]), "source_second": str(activity.sources[1]),
                })[0] or assess_source_step(activity, "sources", {
                    "source_first": str(activity.sources[0]), "source_second": str(activity.sources[0]),
                })[0]):
            raise ValueError(f"Invalid material selection: {activity.id}")
        evaluate = assess_source_step
    else:
        checkpoints = {
            "play": (20, "playing", 1), "mid": (50, "paused", 1),
            "slow": (25, "playing", .5), "end": (100, "paused", 1),
        }
        seconds, status, speed = checkpoints[activity.mode]
        state = {"clip": activity.clip, "object": "base-scene", "seconds": seconds,
                 "status": status, "speed": speed, "duration": 100, "finished": "1", "played": "1",
                 "continuous": "1"}
        reset = state | {"seconds": 0, "status": "stopped", "restored": "1"}
        if (not assess_step(activity, "observe", state, authored_duration=100)[0]
                or assess_step(activity, "observe", state | {"object": "wrong"}, authored_duration=100)[0]
                or not assess_step(activity, "restore", reset, authored_duration=100)[0]
                or assess_step(activity, "restore", reset | {"restored": "0"}, authored_duration=100)[0]):
            raise ValueError(f"Invalid motion assessment: {activity.id}")
        if isinstance(activity, ObjectiveTask) and assess_step(
            activity, "observe", state | {"played": "0"}, authored_duration=100
        )[0]:
            raise ValueError(f"Playback is required: {activity.id}")
        evaluate = assess_step
    if not evaluate(activity, "identify", {"answer": right})[0] or evaluate(activity, "identify", {"answer": wrong})[0]:
        raise ValueError(f"Invalid answer grading: {activity.id}")
    return "核对材料后答题" if isinstance(activity, SourceTask) else f"{activity.mode} 动作检查、判断、复位"


def distinct_values(samples, field):
    return len({re.sub(r"[\W_]+", "", getattr(row, field).casefold()) for row in samples})


def inspect():
    venues = resource_inventory()
    validate_activities(venues)
    baseline = read_json(ROOT / "docs/product-v1/采购物项及教学资源清单.json")
    historical = {row["id"]: row for row in baseline["internal_practice_activities"]}
    samples = MOTION_TASKS + SOURCE_TASKS
    clip_catalog = {row["id"][-3:]: glb_clip_ids(ROOT / row["file"]) for row in venues}
    venues_by_scene = {row["id"][-3:]: row for row in venues}
    packs = inspect_model_packs(venues_by_scene)
    uniqueness = {field: distinct_values(samples, field) for field in ("title", "goal", "question", "observe")}
    if set(uniqueness.values()) != {len(samples)}:
        raise ValueError(f"Duplicate teaching text needs review: {uniqueness}")
    exercises = {}
    for activity in samples:
        previous = historical[activity.id]
        venue = venues_by_scene[activity.scene]
        if not isinstance(activity, SourceTask) and activity.clip not in clip_catalog[activity.scene]:
            raise ValueError(f"{activity.id} 动画未出现在实际 GLB 中")
        if not (ROOT / venue["thumbnail"]).is_file():
            raise ValueError(f"{activity.id} 预览文件缺失")
        if any(previous[key] != getattr(activity, key) for key in ("scene", "title", "goal", "question", "clip")):
            raise ValueError(f"{activity.id} 教学目标或现有判分入口与上一份清单不一致")
        course, reason = course_mapping(activity)
        if len(set(activity.options)) != len(activity.options) or not 0 <= activity.correct < len(activity.options):
            raise ValueError(f"Invalid exercise choices: {activity.id}")
        exercises[activity.id] = {
            "id": activity.id, "title": activity.title, "theme": activity.category,
            "venue": venue["id"], "entry": previous["entry"],
            "kind": "展陈材料研习" if isinstance(activity, SourceTask) else "三维操作与观察",
            "runtime_glb": venue["file"], "maya": venue["source"],
            "runtime_sha256": venue["sha256"], "preview": venue["thumbnail"],
            "clip": activity.clip or None,
            "materials": list(activity.sources) if isinstance(activity, SourceTask) else [],
            "goal": activity.goal, "course_proposed": course,
            "interaction_and_grading": assert_task_assessment(activity),
            "mapping_basis": reason, "course_reviewed_by_school": False,
            "historical_pc_playwright": previous["pc_tested"],
            "android_device_verified": False, "vr_device_verified": False,
            "rights_verified": False, "content_reviewed": False, "procurement_signed_off": False,
        }
    catalogs = {
        "three_d_library": [{
            "title": item.title, "theme": item.theme, "path": f"/learning/xr/resources/{item.key}/",
            "exercise": item.exercise, "venue": exercises[item.exercise]["venue"],
            "clip": exercises[item.exercise]["clip"],
            "model_package": packs[item.key],
            "viewer": f"/learning/xr/models/catalog/{item.key}/{item.key}/",
        } for item in THREE_D_RESOURCES],
        "anhui_topics": [asdict(topic) | {
            "path": f"/learning/xr/anhui/{topic.key}/",
            "models": [packs[key] | {"viewer": f"/learning/xr/models/anhui/{topic.key}/{key}/"}
                       for key in TOPIC_MODELS[topic.key]],
            "original_sources": [source[1] for source in ANHUI_SOURCES[topic.key]],
        }
                         for topic in ANHUI_TOPICS],
    }
    assert len(exercises) == 200 and len({row["entry"] for row in exercises.values()}) == 200
    assert len({item["exercise"] for item in catalogs["three_d_library"]}) == 15
    assert all(key in exercises for topic in ANHUI_TOPICS for key in topic.exercises)
    panorama_path = ROOT / "delivery/3d/final/SE-SCENE-002/panorama"
    panorama = read_json(panorama_path / "manifest.json")
    for item in (*panorama["nodes"], panorama["video"]):
        with (panorama_path / item["file"]).open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"{item['file']} 全景文件校验不一致")
    if panorama["source_sha256"] != venues_by_scene["002"]["sha256"]:
        raise ValueError("全景素材的正式场馆来源已经变化，请复核")
    topic_path = ROOT / "delivery/3d/teaching/anhui"
    topic_media = read_json(topic_path / "manifest.json")
    for topic in ANHUI_TOPICS:
        clip = topic_media["topics"][topic.key]
        scene = exercises[topic.exercises[0]]["venue"][-3:]
        if (clip["source_glb_sha256"] != venues_by_scene[scene]["sha256"]
                or not (topic_path / clip["subtitle"]).is_file()):
            raise ValueError(f"{topic.key} 专题视频与正式场馆来源或字幕不一致")
        with (topic_path / clip["file"]).open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != clip["sha256"]:
                raise ValueError(f"{topic.key} 专题视频校验不一致")
    space_folder = ROOT / SPACE_ROOT
    space_manifest = read_json(space_folder / "manifest.json")
    if set(space_manifest["spaces"]) != set(SPACES):
        raise ValueError("六套专题空间和清单不一致")
    for key, info in space_manifest["spaces"].items():
        for asset in info["files"].values():
            path = space_folder / asset["file"]
            with path.open("rb") as source:
                if path.stat().st_size != asset["bytes"] or file_digest(source, "sha256").hexdigest() != asset["sha256"]:
                    raise ValueError(f"{key} 专题空间模型校验不一致")
    return {
        "scope": "文件与教学目标静态核验，历史浏览器与硬件签收分开记录",
        "tender_items": [4, 5, 10],
        "physical_assets": {
            "virtual_venues": len(venues),
            "panoramic_videos": 1,
            "interactive_panorama_venues": 1,
            "interactive_panorama_nodes": len(panorama["nodes"]),
            "standalone_simulation_model_packs": len(THREE_D_RESOURCES),
            "separate_topic_exhibits": len(packs) - len(THREE_D_RESOURCES),
            "independent_anhui_teaching_spaces": len(space_manifest["spaces"]),
            "simulation_clips_used_by_exercises": len({
                (row["venue"], row["clip"]) for row in exercises.values() if row["clip"]
            }),
        },
        "panorama": panorama | {"tour_entry": "/learning/xr/panorama/"},
        "anhui_media": topic_media,
        "anhui_spaces": space_manifest,
        "internal_exercises": len(exercises),
        "internal_exercise_modes": Counter(row["kind"] for row in exercises.values()),
        "historical_pc_count": sum(row["historical_pc_playwright"] for row in exercises.values()),
        "quality": {
            "unique_normalized_texts": uniqueness,
            "unique_animation_pairs": len({(row.scene, row.clip) for row in MOTION_TASKS}),
            "unique_board_combinations": len({(row.scene, tuple(sorted(row.sources))) for row in SOURCE_TASKS}),
            "task_modes": Counter(row.mode for row in MOTION_TASKS),
            "self_confirmed_observation_only": 0,
            "multistep_motion_and_grading": len(MOTION_TASKS),
            "converted_objective_checkpoints": len(OBJECTIVE_TASKS),
            "multistep_sources_and_grading": len(SOURCE_TASKS),
            "course_review_note": "通用映射和示意模型需课纲审查。相同场馆模型及模板不能重复计为正式采购资源。",
        },
        "provisional_course_mapping": Counter(row["course_proposed"] for row in exercises.values()),
        "authorized_and_accepted_procurement_resources": 0,
        "exercises": list(exercises.values()),
    } | catalogs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = inspect()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{result['internal_exercises']} practices, {len(result['three_d_library'])} library resources, "
          f"{len(result['anhui_topics'])} Anhui topics")
