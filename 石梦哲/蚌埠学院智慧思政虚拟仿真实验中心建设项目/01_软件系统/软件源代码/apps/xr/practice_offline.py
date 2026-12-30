"""Issue and redeem offline classroom practice records for authorized galleries."""

import hashlib
import json
from dataclasses import asdict
from uuid import UUID

from django.core import signing
from django.db import transaction
from django.utils import timezone

from .models import ScenePracticeAttempt, ScenePracticeReceipt
from .permissions import can_view_scene
from .practice_catalog import BY_ID, GALLERY_SLUGS
from .practice_sources import SOURCE_TASKS, SourceTask, assess_source_step, source_items
from .practice_tasks import MOTION_TASKS, ObjectiveTask, assess_step

SALT = "xr.offline-practice"
MAX_RECORD_BYTES = 100_000
REDEEM_DAYS = 7
OFFLINE_TASKS = {task.id: task for task in MOTION_TASKS + SOURCE_TASKS}


def _revision(task):
    return hashlib.sha256(json.dumps(asdict(task), sort_keys=True).encode()).hexdigest()


def package_practices(scene, user):
    if user.role != "student":
        return {}
    available = {clip["id"] for clip in scene.base_asset.animation_clips}
    boards = {row["id"] for row in scene.definition.get("environment", {}).get("party_history", {}).get("boards", [])}
    items = []
    revisions = {}
    for task in OFFLINE_TASKS.values():
        if GALLERY_SLUGS[task.scene] != scene.slug:
            continue
        item = {"id": task.id, "title": task.title, "goal": task.goal, "observe": task.observe,
                "question": task.question, "options": task.options}
        if isinstance(task, SourceTask):
            sources = source_items(task, scene)
            if len(sources) != len(task.sources) or (task.scene != "008" and not set(sources) <= boards):
                continue
            item["sources"] = [
                {"id": number, "name": hotspot["label"], "text": hotspot.get("content", ""),
                 "image": f"files/board-{number}.png" if task.scene != "008" else ""}
                for number, hotspot in sorted(sources.items())
            ]
            item["ordered"] = task.ordered
        elif task.clip in available:
            item.update(clip=task.clip, mode=task.mode)
            if isinstance(task, ObjectiveTask):
                item.update(objective=True, observe=task.checkpoint)
        else:
            continue
        items.append(item)
        revisions[task.id] = _revision(task)
    return {"items": items, "scope": f"{user.pk}:{scene.pk}",
            "grant": signing.dumps({"student": user.pk, "scene": scene.pk, "tasks": revisions},
                                   salt=SALT, compress=True)}


def _judge(task, operations, authored_duration):
    answer = operations.get("answer")
    if type(answer) is not str or answer not in {"0", "1", "2"}:
        return False, "答题记录不完整。"
    if isinstance(task, SourceTask):
        ok, feedback = assess_source_step(task, "sources", operations)
        return assess_source_step(task, "identify", operations) if ok else (False, feedback)
    for step in ("observe", "restore"):
        snapshot = operations.get(step)
        if not isinstance(snapshot, dict):
            return False, "没有完整的观察和复原记录。"
        ok, feedback = assess_step(task, step, snapshot, authored_duration=authored_duration)
        if not ok:
            return False, feedback
    return (True, task.feedback) if answer == str(task.correct) else (
        False, getattr(task, "correction", "判断有误，请复查展项后重做。"))


def validate_record(raw, student, scene_lookup):
    if not isinstance(raw, str) or not raw or len(raw.encode()) > MAX_RECORD_BYTES:
        raise ValueError("记录为空或超过大小限制。")
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError
        nonce = UUID(payload["id"])
        grant = signing.loads(payload["grant"], salt=SALT, max_age=REDEEM_DAYS * 86400)
        task = OFFLINE_TASKS.get(payload["task"])
        operations = payload["operations"]
        if task is None or not isinstance(operations, dict):
            raise ValueError
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ValueError("离线练习记录格式无效。") from error
    except signing.SignatureExpired as error:
        raise ValueError("离线记录已超过七天补交期限。") from error
    except signing.BadSignature as error:
        raise ValueError("离线场馆授权校验失败。") from error
    if student.role != "student" or grant["student"] != student.pk:
        raise ValueError("请用下载离线练习的学生账号同步。")
    scene = scene_lookup(grant["scene"])
    if not scene or scene.slug != GALLERY_SLUGS[task.scene] or not can_view_scene(student, scene):
        raise ValueError("当前班级或场馆授权无效。")
    downloaded_revision = grant["tasks"].get(task.id)
    # A previously issued offline package already checked playback and reset.
    # Keep accepting its signed version until its normal expiry.
    previous = BY_ID.get(task.id)
    if isinstance(task, ObjectiveTask) and previous and downloaded_revision == _revision(previous):
        task = previous
    if not scene.base_asset.is_active or downloaded_revision != _revision(task):
        raise ValueError("题目版本已更新，请重新下载场馆后作答。")
    if isinstance(task, SourceTask):
        if len(source_items(task, scene)) != len(task.sources):
            raise ValueError("练习使用的展陈材料已调整。")
    elif not any(clip["id"] == task.clip for clip in scene.base_asset.animation_clips):
        raise ValueError("练习使用的动画已调整。")
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return nonce, fingerprint, task, scene, operations


@transaction.atomic
def redeem_record(student, nonce, fingerprint, task, scene, operations):
    receipt, created = ScenePracticeReceipt.objects.get_or_create(
        student=student, nonce=nonce, defaults={"fingerprint": fingerprint},
    )
    if not created:
        if receipt.fingerprint != fingerprint:
            raise ValueError("同一记录签名已提交其他内容，请重新导出本次练习。")
        return receipt.passed, receipt.feedback, True
    authored_duration = next((clip.get("duration_seconds") for clip in scene.base_asset.animation_clips
                              if clip["id"] == task.clip), None)
    passed, feedback = _judge(task, operations, authored_duration)
    receipt.passed = passed
    receipt.feedback = feedback
    receipt.save(update_fields=["passed", "feedback"])
    attempt, _ = ScenePracticeAttempt.objects.select_for_update().get_or_create(
        student=student, activity_id=task.id, defaults={"scene": scene},
    )
    attempt.attempts += 1
    fields = ["attempts", "updated_at"]
    # Do not overwrite the current steps of a possibly unrelated online attempt.
    if passed and attempt.passed_at is None:
        attempt.passed_at = timezone.now()
        fields.append("passed_at")
    attempt.save(update_fields=fields)
    return passed, feedback, False
