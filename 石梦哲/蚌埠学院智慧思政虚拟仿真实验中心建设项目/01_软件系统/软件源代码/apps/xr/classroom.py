"""Shared state for the classroom and mock hearing."""

from datetime import timedelta
from math import isfinite

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from .models import SceneRoom
from .permissions import can_manage_scene, can_view_scene

LESSON = (
    {"title": "提出问题", "text": "选择一个公共议题，写下你想核实的问题。"},
    {"title": "核对依据", "text": "找出材料的作者、时间与出处，区分事实、观点和推测。"},
    {"title": "形成结论", "text": "用一条可复核的证据支持结论，并说明当前材料的局限。"},
)


COURT_LESSON = (
    {"title": "说明课堂议题", "text": "民事教学模拟。双方说明对虚构书籍交付纠纷的主张。"},
    {"title": "讨论纸质借阅单", "text": "材料 A。课堂借阅单写有书名和归还日期。请指出可核对的信息。"},
    {"title": "讨论聊天记录", "text": "材料 B。课堂聊天摘录中出现交还时间，请观察它是否足以说明交付。"},
    {"title": "总结待核实事项", "text": "记录双方同意的事实、仍需核对的内容和可能补充的材料。"},
)


def classroom_lessons(scene):
    return COURT_LESSON if scene.base_asset.source_scene_id == "SE-SCENE-007" else LESSON


def classroom_config(scene):
    if scene.base_asset.source_scene_id not in {"SE-SCENE-007","SE-SCENE-008"}:
        return None
    gallery = scene.definition.get("environment", {}).get("party_history")
    return gallery if gallery and gallery.get("seats") else None


def classroom_state(room):
    return room.state.get("classroom", {"status": "ready", "page": 0, "version": 0})


@transaction.atomic
def classroom_action(*, room_id, actor, data):
    room = SceneRoom.objects.select_for_update().select_related("scene__base_asset").get(pk=room_id)
    config = classroom_config(room.scene)
    if not config or room.status != SceneRoom.Status.ACTIVE or not can_view_scene(actor, room.scene):
        raise PermissionDenied("当前账号无权操作该课堂。")
    presence = room.presences.select_for_update().filter(
        user=actor, last_seen_at__gte=timezone.now()-timedelta(seconds=45),
    ).first()
    if not presence:
        raise ValidationError("请先加入课堂房间。")
    command = data.get("action")
    if not isinstance(command, str):
        raise ValidationError("课堂操作无效。")
    if command in {"seat", "stand", "leave"}:
        if command == "leave":
            presence.delete()
            return {"seat_id": ""}
        if actor.role != User.Role.STUDENT:
            raise PermissionDenied("请选择学生账号入座。")
        seat_id = data.get("seat_id") if command == "seat" else ""
        if command == "seat":
            if not isinstance(seat_id, str) or not any(row["id"] == seat_id for row in config["seats"]):
                raise ValidationError("此座位不存在。")
            other = room.presences.filter(seat_id=seat_id).exclude(pk=presence.pk)
            if other.filter(last_seen_at__gte=timezone.now()-timedelta(seconds=45)).exists():
                raise ValidationError("此座位正在使用，请选择其他座位。")
            other.update(seat_id=None)
        presence.seat_id = seat_id or None
        presence.save(update_fields=["seat_id"])
        return {"seat_id": seat_id}

    host = room.host_id == actor.pk and can_manage_scene(actor, room.scene)
    state = classroom_state(room)
    if command == "draw":
        stroke = data.get("stroke")
        if not isinstance(stroke, dict) or stroke.get("color") not in ("#18344e","#ab3430","#26755f","erase"):
            raise ValidationError("笔迹颜色无效。")
        points = stroke.get("points")
        if not isinstance(points,list) or not 2<=len(points)<=160 or any(
            not isinstance(point,list) or len(point)!=2
            or any(type(value) not in (int,float) or not 0<=value<=1 or not isfinite(value) for value in point)
            for point in points
        ):
            raise ValidationError("笔迹坐标无效。")
        board = state.get("board",[])
        if len(board)>=120:
            raise ValidationError("白板已满，请先撤销或由主持教师清空。")
        state = {**state,"board":[*board,{"color":stroke["color"],"points":points,"author":presence.pk}]}
    elif command == "undo":
        board = list(state.get("board",[]))
        index = next((i for i in reversed(range(len(board))) if board[i]["author"]==presence.pk), None)
        if index is None:
            raise ValidationError("没有可撤销的笔迹。")
        board.pop(index)
        state = {**state,"board":board}
    elif not host:
        raise PermissionDenied("只有房间主持教师可控制课堂。")
    elif command == "clear":
        state = {**state,"board":[]}
    elif command == "start":
        state = {**state,"status":"active","page":0}
    elif command == "finish":
        state = {**state,"status":"ended"}
    elif command == "page":
        page = data.get("page")
        if state["status"]!="active" or type(page) is not int or not 0<=page<len(classroom_lessons(room.scene)):
            raise ValidationError("当前无法切换到该课件页。")
        state = {**state,"page":page}
    else:
        raise ValidationError("课堂操作无效。")
    room.version += 1
    state = {**state,"version":room.version}
    room.state = {**room.state,"classroom":state}
    room.save(update_fields=["state","version","updated_at"])
    return {"classroom":state}
