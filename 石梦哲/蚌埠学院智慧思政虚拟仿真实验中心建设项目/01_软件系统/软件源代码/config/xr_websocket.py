"""Small ASGI WebSocket transport for multi-user XR rooms.

Local broadcasts are immediate. Shared database reconciliation can be enabled
for rooms spread across ASGI workers.
"""

from __future__ import annotations

import asyncio
import json
from http.cookies import SimpleCookie
from importlib import import_module
from urllib.parse import parse_qs
from uuid import uuid4

from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth import get_user
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError
from django.http import HttpRequest

from apps.api.client_workspace import client_session_is_active
from apps.xr.classroom import classroom_action, classroom_config, classroom_state
from apps.xr.models import SceneRoom, SceneRoomMessage
from apps.xr.permissions import can_view_scene
from apps.xr import room_voice
from apps.xr.services import (
    join_scene_room,
    post_room_message,
    room_members,
    run_with_sqlite_retry,
    room_message_payload,
    update_room_presence,
    update_room_animation,
)


class _RoomPeer:
    def __init__(self, *, room_code, user, presence, send):
        self.room_code = room_code
        self.user = user
        self.presence = presence
        self._send = send
        self.closed = False
        self.last_snapshot = None
        self.voice_joined = False
        self.voice_muted = False
        self._send_lock = asyncio.Lock()

    async def send_json(self, payload):
        if self.closed:
            return
        if payload.get("type") == "members":
            payload = {
                **payload,
                "members": [
                    {**member, "is_self": member["member_id"] == str(self.presence.pk)}
                    for member in payload["members"]
                ],
            }
        encoded = json.dumps(payload, ensure_ascii=False)
        async with self._send_lock:
            if self.closed:
                return
            if payload.get("type") == "members":
                if encoded == self.last_snapshot:
                    return
                self.last_snapshot = encoded
            await self._send({"type": "websocket.send", "text": encoded})

    async def close(self, code=1000):
        if self.closed:
            return
        self.closed = True
        await self._send({"type": "websocket.close", "code": code})


class _RoomHub:
    def __init__(self):
        self._rooms: dict[str, set[_RoomPeer]] = {}
        self._lock = asyncio.Lock()

    async def add(self, peer):
        async with self._lock:
            self._rooms.setdefault(peer.room_code, set()).add(peer)

    async def remove(self, peer):
        async with self._lock:
            peers = self._rooms.get(peer.room_code)
            if not peers:
                return False
            peers.discard(peer)
            if not peers:
                self._rooms.pop(peer.room_code, None)
            return not any(other.user.pk == peer.user.pk for other in peers)

    async def voice(self, peer, payload):
        kind, target = payload.get("kind"), payload.get("target")
        if not isinstance(kind, str) or kind not in {
            "join", "leave", "present", "offer", "answer", "candidate", "mute",
        } or not isinstance(target, str):
            return
        directed = kind in {"present", "offer", "answer", "candidate"}
        if directed != bool(target) or len(target) > 20 or (target and not target.isdecimal()):
            return
        async with self._lock:
            participants = self._rooms.get(peer.room_code, ())
            if kind == "join":
                if sum(other.voice_joined for other in participants) >= 8 and not peer.voice_joined:
                    recipients = None
                else:
                    peer.voice_joined = True
                    peer.voice_muted = False
                    recipients = [other for other in participants if other is not peer and other.voice_joined]
            elif not peer.voice_joined:
                return
            else:
                if kind == "leave":
                    peer.voice_joined = False
                if kind == "mute":
                    peer.voice_muted = payload.get("muted") is True
                recipients = [
                    other for other in participants
                    if other is not peer and other.voice_joined and (not target or str(other.presence.pk) == target)
                ]
        if recipients is None:
            await peer.send_json({"type": "voice-error", "message": "当前房间已达到语音人数上限。"})
            return
        message = {
            "type": "voice", "kind": kind, "target": target,
            "from": str(peer.presence.pk), "name": peer.presence.display_name, "muted": peer.voice_muted,
        }
        if kind in {"offer", "answer"}:
            description = payload.get("description")
            if (not isinstance(description, dict) or description.get("type") != kind
                    or not isinstance(description.get("sdp"), str) or len(description["sdp"]) > 16000):
                return
            message["description"] = {"type": kind, "sdp": description["sdp"]}
        elif kind == "candidate":
            candidate = payload.get("candidate")
            if not isinstance(candidate, dict) or not isinstance(candidate.get("candidate"), str):
                return
            if len(candidate["candidate"]) > 2048:
                return
            message["candidate"] = {
                "candidate": candidate["candidate"],
                "sdpMid": candidate.get("sdpMid"), "sdpMLineIndex": candidate.get("sdpMLineIndex"),
            }
        if recipients:
            await asyncio.gather(*(other.send_json(message) for other in recipients), return_exceptions=True)

    async def broadcast(self, room_code, payload, *, exclude=None):
        async with self._lock:
            peers = list(self._rooms.get(room_code, set()))
        stale = []
        for peer in peers:
            if peer is exclude:
                continue
            try:
                await peer.send_json(payload)
            except Exception:
                stale.append(peer)
        for peer in stale:
            await self.remove(peer)


HUB = _RoomHub()


def _headers(scope):
    return {
        key.decode("latin-1").lower(): value.decode("latin-1")
        for key, value in scope.get("headers", [])
    }


def _session_user(scope):
    headers = _headers(scope)
    cookie = SimpleCookie()
    try:
        cookie.load(headers.get("cookie", ""))
    except Exception:
        return AnonymousUser()
    session_cookie = cookie.get(settings.SESSION_COOKIE_NAME)
    if not session_cookie:
        return AnonymousUser()
    try:
        engine = import_module(settings.SESSION_ENGINE)
        session = engine.SessionStore(session_cookie.value)
        request = HttpRequest()
        request.session = session
        request.user = AnonymousUser()
        request.META["REMOTE_ADDR"] = (
            scope.get("client", ("", 0))[0] or ""
        )
        user = get_user(request)
    except Exception:
        return AnonymousUser()
    return user if user and user.is_active and client_session_is_active(session, user) else AnonymousUser()


def _room_code(scope):
    path = scope.get("path", "")
    prefix = "/ws/xr/rooms/"
    if not path.startswith(prefix) or not path.endswith("/"):
        return ""
    code = path[len(prefix) : -1]
    return code.upper() if code and "/" not in code else ""


def _prepare_room(user, code):
    if not user or not user.is_authenticated:
        raise PermissionError("请先登录。")
    try:
        room = SceneRoom.objects.select_related("scene__base_asset", "host").get(code=code)
    except SceneRoom.DoesNotExist as error:
        raise LookupError("房间不存在。") from error
    if not can_view_scene(user, room.scene):
        raise PermissionError("当前账号无权访问该房间。")
    presence = run_with_sqlite_retry(lambda: join_scene_room(room=room, user=user))
    return room, presence


def _state(room, user):
    members = []
    for item in room_members(room=room):
        members.append(
            {
                "member_id": str(item.pk),
                "is_self": item.user_id == user.pk,
                "name": item.display_name,
                "position": item.position,
                "heading": item.heading,
                "actor_motion": item.position.get("actor_motion", "idle"),
                "seat_id": item.seat_id,
            }
        )
    messages = [
        room_message_payload(message)
        for message in room.messages.select_related("sender")[:50][::-1]
    ]
    room.refresh_from_db(fields=["state"])
    return {"type": "members", "members": members, "messages": messages,
            "animation": room.state.get("animation"), "classroom": classroom_state(room)}


def _shared_state(scope, room_id, user_id):
    user = _session_user(scope)
    room = SceneRoom.objects.select_related("scene").filter(pk=room_id, status=SceneRoom.Status.ACTIVE).first()
    if not room or user.pk != user_id or not can_view_scene(user, room.scene):
        raise PermissionDenied
    return _state(room, user)


async def _reconcile(scope, room, peer, seconds):
    while not peer.closed:
        await asyncio.sleep(seconds)
        try:
            state = await sync_to_async(_shared_state)(scope, room.pk, peer.user.pk)
            await peer.send_json(state)
        except PermissionDenied:
            await peer.close(4403)
        except OperationalError:
            continue


async def _shared_voice_poll(scope, room, peer, connection, cursor):
    member = str(peer.presence.pk)
    loop = asyncio.get_running_loop()
    renew_at = loop.time() + 8
    while not peer.closed:
        await asyncio.sleep(.30)
        try:
            if loop.time() >= renew_at:
                await sync_to_async(_shared_state)(scope, room.pk, peer.user.pk)
                await sync_to_async(room_voice.signal)(
                    room.pk, member, connection, peer.presence.display_name, {"kind": "renew", "target": ""},
                )
                renew_at = loop.time() + 8
            pending = await sync_to_async(room_voice.pending)(room.pk, member, connection, cursor)
        except PermissionDenied:
            await peer.close(4403)
            return
        except OperationalError:
            continue
        if pending is None:
            await peer.send_json({"type": "voice-error", "message": "语音连接已失效，请重新加入。"})
            return
        cursor, messages = pending
        for message in messages:
            await peer.send_json(message)


async def _stop_shared_voice(task, room, peer, connection):
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        try:
            await sync_to_async(room_voice.signal)(
                room.pk, str(peer.presence.pk), connection, peer.presence.display_name,
                {"kind": "leave", "target": ""},
            )
        except OperationalError:
            pass  # An unavailable shared store falls back to the membership lease.


async def _handle_room(scope, receive, send):
    code = _room_code(scope)
    headers = _headers(scope)
    origin = headers.get("origin")
    host = headers.get("host")
    if origin and origin not in {f"http://{host}", f"https://{host}"}:
        await send({"type": "websocket.close", "code": 4403})
        return
    user = await sync_to_async(_session_user, thread_sensitive=True)(scope)
    if not code:
        await send({"type": "websocket.close", "code": 4404})
        return
    try:
        room, presence = await sync_to_async(
            _prepare_room,
            thread_sensitive=True,
        )(user, code)
    except PermissionError:
        await send({"type": "websocket.close", "code": 4403})
        return
    except OperationalError:
        await send({"type": "websocket.close", "code": 1013})
        return
    except ValidationError:
        await send({"type": "websocket.close", "code": 4403})
        return
    except LookupError:
        await send({"type": "websocket.close", "code": 4404})
        return
    await send({"type": "websocket.accept"})
    peer = _RoomPeer(
        room_code=code,
        user=user,
        presence=presence,
        send=send,
    )
    await HUB.add(peer)
    seconds = settings.SMARTEDU_ROOM_RECONCILE_SECONDS
    reconcile = asyncio.create_task(_reconcile(scope, room, peer, seconds)) if seconds else None
    voice_connection = uuid4().hex
    voice_poll = None
    try:
        await peer.send_json(
            {
                "type": "ready",
                "room": code,
                "member_id": str(presence.pk),
                "is_host": room.host_id == user.pk,
                "voice_moderated": bool(reconcile and room.scene.base_asset.source_scene_id == "SE-SCENE-008"),
            }
        )
        await HUB.broadcast(
            code,
            await sync_to_async(_state, thread_sensitive=True)(room, user),
        )
        while True:
            event = await receive()
            if event["type"] == "websocket.disconnect":
                break
            if event["type"] != "websocket.receive":
                continue
            raw = event.get("text") or event.get("bytes") or ""
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            if len(raw) > 32 * 1024:
                await peer.send_json(
                    {"type": "error", "code": "message_too_large", "message": "消息过大。"}
                )
                continue
            try:
                payload = json.loads(raw)
            except (TypeError, json.JSONDecodeError):
                await peer.send_json(
                    {"type": "error", "code": "invalid_message", "message": "消息格式无效。"}
                )
                continue
            if not isinstance(payload, dict):
                await peer.send_json(
                    {"type": "error", "code": "invalid_message", "message": "消息格式无效。"}
                )
                continue
            action = payload.get("type")
            if action in {"presence", "move"}:
                try:
                    await sync_to_async(update_room_presence, thread_sensitive=True)(
                        room=room,
                        presence=peer.presence,
                        position=payload.get("position", {}),
                        heading=payload.get("heading", 0),
                        actor_motion=payload.get("actor_motion"),
                    )
                    await HUB.broadcast(
                        code,
                        await sync_to_async(_state, thread_sensitive=True)(room, user),
                    )
                except Exception as error:
                    await peer.send_json(
                        {
                            "type": "error",
                            "code": "presence_rejected",
                            "message": str(error)[:200],
                        }
                    )
            elif action == "voice":
                try:
                    await sync_to_async(_shared_state)(scope, room.pk, peer.user.pk)
                    message = room_voice.clean_signal(payload)
                    if message is None:
                        continue
                    if not reconcile:
                        if message["kind"] not in room_voice.CLASSROOM_COMMANDS:
                            await HUB.voice(peer, message)
                        continue
                    if message["kind"] == "leave":
                        await _stop_shared_voice(voice_poll, room, peer, voice_connection)
                        voice_poll = None
                        continue
                    accepted, cursor = await sync_to_async(room_voice.signal)(
                        room.pk, str(peer.presence.pk), voice_connection, peer.presence.display_name, message,
                    )
                    if message["kind"] in room_voice.CLASSROOM_COMMANDS and not accepted:
                        await peer.send_json({"type": "error", "code": "voice_floor_denied",
                                              "message": "当前账号无权执行该语音管理操作。"})
                    if message["kind"] == "join":
                        if not accepted:
                            await peer.send_json({"type": "voice-error",
                                                  "message": "账号已加入语音或房间语音人数已满。"})
                        else:
                            voice_poll = asyncio.create_task(
                                _shared_voice_poll(scope, room, peer, voice_connection, cursor),
                            )
                except PermissionDenied:
                    await peer.close(4403)
                    break
                except OperationalError:
                    await peer.send_json({"type": "voice-error", "message": "房间状态暂时繁忙，请重试。"})
                    continue
            elif action == "classroom":
                try:
                    result = await sync_to_async(run_with_sqlite_retry, thread_sensitive=True)(
                        lambda: classroom_action(room_id=room.pk, actor=peer.user, data=payload),
                    )
                except (PermissionDenied, ValidationError) as error:
                    await peer.send_json({"type": "classroom-result", "message": str(error),
                                          "request_id": payload.get("request_id")})
                except (IntegrityError, OperationalError):
                    await peer.send_json({"type": "classroom-result", "message": "房间状态暂时繁忙，请稍后重试。",
                                          "request_id": payload.get("request_id")})
                else:
                    await peer.send_json({"type": "classroom-result", **result,
                                          "request_id": payload.get("request_id")})
                    await HUB.broadcast(code, await sync_to_async(_state, thread_sensitive=True)(room, user))
            elif action == "animation":
                try:
                    state = await sync_to_async(update_room_animation, thread_sensitive=True)(
                        room_id=room.pk, actor=peer.user, data=payload,
                    )
                except Exception as error:
                    await peer.send_json({"type": "error", "code": "animation_rejected",
                                          "message": str(error)[:200]})
                else:
                    await HUB.broadcast(code, {"type": "animation", "animation": state})
            elif action == "chat":
                try:
                    message = await sync_to_async(
                        post_room_message,
                        thread_sensitive=True,
                    )(
                        room=room,
                        sender=peer.user,
                        text=payload.get("text", ""),
                        kind=SceneRoomMessage.Kind.CHAT,
                    )
                    await HUB.broadcast(
                        code,
                        {
                            "type": "chat",
                            "message": await sync_to_async(
                                room_message_payload,
                                thread_sensitive=True,
                            )(message),
                        },
                    )
                except Exception as error:
                    await peer.send_json(
                        {
                            "type": "error",
                            "code": "chat_rejected",
                            "message": str(error)[:200],
                        }
                    )
            else:
                await peer.send_json(
                    {"type": "error", "code": "unknown_action", "message": "不支持的操作。"}
                )
    finally:
        if reconcile:
            reconcile.cancel()
            await asyncio.gather(reconcile, return_exceptions=True)
        if reconcile:
            await _stop_shared_voice(voice_poll, room, peer, voice_connection)
        else:
            await HUB.voice(peer, {"kind": "leave", "target": ""})
        disconnected = await HUB.remove(peer)
        # Across workers, expire presence normally. Another connection may own the same presence.
        if disconnected and not reconcile and await sync_to_async(classroom_config, thread_sensitive=True)(room.scene):
            await sync_to_async(run_with_sqlite_retry, thread_sensitive=True)(
                room.presences.filter(pk=presence.pk).delete,
            )
            await HUB.broadcast(code, await sync_to_async(_state, thread_sensitive=True)(room, user))


class XRWebSocketApplication:
    """Route room WebSockets and delegate every other scope to Django."""

    def __init__(self, django_application):
        self.django_application = django_application

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "websocket" and _room_code(scope):
            await _handle_room(scope, receive, send)
            return
        await self.django_application(scope, receive, send)
