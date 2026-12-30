"""Short-lived WebRTC signaling for rooms shared across service processes."""

from django.db import transaction
from django.utils import timezone

from .models import SceneRoom, SceneRoomPresence, SceneRoomVoice
from .services import run_with_sqlite_retry


LEASE_SECONDS = 30
RETENTION_SECONDS = 20
MAX_EVENTS = 512
CLASSROOM_COMMANDS = {"request-floor", "allow-floor", "revoke-floor", "mute-class"}


def clean_signal(payload):
    kind, target = payload.get("kind"), payload.get("target")
    directed = {"present", "offer", "answer", "candidate", "allow-floor", "revoke-floor"}
    if not isinstance(kind, str) or kind not in directed | CLASSROOM_COMMANDS | {"join", "leave", "mute"}:
        return None
    if (not isinstance(target, str) or (kind in directed) != bool(target) or
            len(target) > 20 or (target and not target.isdecimal())):
        return None
    message = {"kind": kind, "target": target}
    if kind == "mute":
        message["muted"] = payload.get("muted") is True
    if kind in {"offer", "answer"}:
        description = payload.get("description")
        if (not isinstance(description, dict) or description.get("type") != kind
                or not isinstance(description.get("sdp"), str) or len(description["sdp"]) > 16000):
            return None
        message["description"] = {"type": kind, "sdp": description["sdp"]}
    elif kind == "candidate":
        candidate = payload.get("candidate")
        if not isinstance(candidate, dict) or not isinstance(candidate.get("candidate"), str):
            return None
        value, mid, index = (candidate.get(key) for key in ("candidate", "sdpMid", "sdpMLineIndex"))
        if len(value) > 2048 or (mid is not None and (not isinstance(mid, str) or len(mid) > 128)):
            return None
        if index is not None and (type(index) is not int or not 0 <= index <= 65535):
            return None
        message["candidate"] = {"candidate": value, "sdpMid": mid, "sdpMLineIndex": index}
    return message


def signal(room_id, member_id, connection, name, message):
    return run_with_sqlite_retry(lambda: _signal(room_id, member_id, connection, name, message))


@transaction.atomic
def _signal(room_id, member_id, connection, name, message):
    room = SceneRoom.objects.select_related("scene__base_asset", "host").filter(
        pk=room_id, status=SceneRoom.Status.ACTIVE,
    ).first()
    if not room:
        return False, 0
    voice, _ = SceneRoomVoice.objects.select_for_update().get_or_create(room_id=room_id)
    now = timezone.now().timestamp()
    state = voice.state
    moderated = room.scene.base_asset.source_scene_id == "SE-SCENE-008"
    policy = state.get("policy", {"class_muted": False})
    participants = {key: entry for key, entry in state.get("participants", {}).items()
                    if entry["expires"] > now}
    events = [event for event in state.get("events", []) if event["expires"] > now]
    sequence = state.get("sequence", 0)
    cursor = sequence

    def publish(sender, sender_name, signal, recipients):
        nonlocal sequence
        sequence += 1
        events.append({"sequence": sequence, "expires": now + RETENTION_SECONDS,
                       "recipients": recipients,
                       "message": {"type": "voice", "from": sender, "name": sender_name, **signal}})

    for key, expired in state.get("participants", {}).items():
        if key not in participants:
            publish(key, expired["name"], {"kind": "leave", "target": ""}, list(participants))
    member = participants.get(member_id)
    kind, target = message["kind"], message["target"]
    if kind == "join":
        if member or len(participants) >= 8:
            return False, cursor
        cursor = sequence
        presence = SceneRoomPresence.objects.select_related("user").get(pk=member_id, room=room)
        is_student = presence.user.role == "student"
        participants[member_id] = {
            "connection": connection, "muted": False, "name": name, "expires": now + LEASE_SECONDS,
            "student": is_student, "may_moderate": presence.user_id == room.host_id and room.host.role in {"teacher", "admin"},
            "restricted": moderated and is_student and policy["class_muted"], "requesting": False,
        }
    elif not member or member["connection"] != connection:
        return False, cursor
    elif kind == "leave":
        del participants[member_id]
    elif kind == "mute":
        member["muted"] = message["muted"]
    elif kind == "renew":
        member["expires"] = now + LEASE_SECONDS
    elif kind in CLASSROOM_COMMANDS:
        if not moderated:
            return False, cursor
        if kind == "request-floor":
            if not member.get("student"):
                return False, cursor
            member["requesting"] = True
        elif not member.get("may_moderate") or room.host.role not in {"teacher", "admin"}:
            return False, cursor
        elif kind == "mute-class":
            policy["class_muted"] = True
            for entry in participants.values():
                if entry.get("student"):
                    entry["restricted"] = True
                    entry["requesting"] = False
        elif target in participants and participants[target].get("student"):
            participants[target]["restricted"] = kind == "revoke-floor"
            participants[target]["requesting"] = False
        else:
            return False, cursor
    if kind not in CLASSROOM_COMMANDS | {"renew"}:
        recipients = [key for key in participants if key != member_id and (not target or key == target)]
        publish(member_id, name, {**message, "muted": participants.get(member_id, {}).get("muted", False)},
                recipients)
    if moderated and kind in CLASSROOM_COMMANDS | {"join", "leave", "mute"}:
        roster = [{key: entry.get(key) for key in ("name", "student", "muted", "restricted", "requesting")}
                  | {"id": key} for key, entry in participants.items()]
        publish("", "", {"kind": "floor-state", "target": "", "roster": roster}, list(participants))
    voice.state = {"sequence": sequence, "participants": participants,
                   "events": events[-MAX_EVENTS:] if participants else [], "policy": policy}
    voice.save(update_fields=["state"])
    return True, cursor


def pending(room_id, member_id, connection, cursor):
    now = timezone.now().timestamp()
    state = SceneRoomVoice.objects.filter(room_id=room_id).values_list("state", flat=True).first() or {}
    member = state.get("participants", {}).get(member_id)
    if not member or member["connection"] != connection or member["expires"] <= now:
        return None
    return state["sequence"], [
        event["message"] for event in state["events"] if event["sequence"] > cursor
        and event["expires"] > now and member_id in event["recipients"]
    ]
