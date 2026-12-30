import tempfile
from asgiref.sync import async_to_sync
from asgiref.testing import ApplicationCommunicator
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TransactionTestCase, override_settings

from apps.accounts.models import User
from apps.courses.models import ClassMembership, TeachingClass
from apps.xr.models import SceneAsset, SceneProject, SceneRoom, SceneRoomMessage
from apps.xr.room_voice import pending, signal
from apps.xr.services import create_scene_room, join_scene_room


class XRWebSocketIntegrationTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        cls.media_dir = tempfile.TemporaryDirectory()
        cls.media_override = override_settings(MEDIA_ROOT=cls.media_dir.name)
        cls.media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.media_override.disable()
        cls.media_dir.cleanup()

    def setUp(self):
        self.admin = User.objects.create_user(
            username="ws-admin",
            password="StrongPass123!",
            role=User.Role.ADMIN,
            display_name="协同管理员",
        )
        self.teacher = User.objects.create_user(
            username="ws-teacher",
            password="StrongPass123!",
            role=User.Role.TEACHER,
            display_name="协同教师",
        )
        self.student = User.objects.create_user(
            username="ws-student",
            password="StrongPass123!",
            role=User.Role.STUDENT,
            display_name="协同学生",
        )
        self.classroom = TeachingClass.objects.create(
            name="WebSocket教学班",
            code="WS-01",
            teacher=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.classroom,
            student=self.student,
            added_by=self.teacher,
        )
        asset = SceneAsset.objects.create(
            name="WebSocket测试场景",
            slug="websocket-test-scene",
            source_fbx=SimpleUploadedFile(
                "scene.fbx",
                b"Kaydara FBX Binary  \x00\x1a\x00",
            ),
            runtime_glb=SimpleUploadedFile(
                "scene.glb",
                b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00",
            ),
            created_by=self.admin,
        )
        self.scene = SceneProject.objects.create(
            title="WebSocket测试场景",
            slug="websocket-test-scene",
            base_asset=asset,
            owner=self.teacher,
            status=SceneProject.Status.PUBLISHED,
            definition={"schema": 1, "objects": [], "hotspots": [], "environment": {}},
        )
        self.scene.classes.set([self.classroom])
        self.room = create_scene_room(scene=self.scene, host=self.teacher)
        self.client = Client()
        self.client.force_login(self.student)
        self.session_key = self.client.cookies["sessionid"].value

    def test_shared_classroom_voice_moderation_checks_role(self):
        asset = self.scene.base_asset
        asset.source_scene_id = "SE-SCENE-008"
        asset.save(update_fields=["source_scene_id"])
        teacher = str(join_scene_room(room=self.room, user=self.teacher).pk)
        student = str(join_scene_room(room=self.room, user=self.student).pk)

        def send(member, kind, target=""):
            return signal(self.room.pk, member, member, member, {"kind": kind, "target": target})

        self.assertTrue(send(teacher, "join")[0])
        joined, cursor = send(student, "join")
        self.assertTrue(joined)
        self.assertFalse(send(student, "mute-class")[0])
        self.assertTrue(send(teacher, "mute-class")[0])
        self.assertTrue(send(student, "request-floor")[0])
        self.assertFalse(send(student, "allow-floor", student)[0])
        self.assertTrue(send(teacher, "allow-floor", student)[0])
        states = [event["roster"] for event in pending(self.room.pk, student, student, cursor)[1]
                  if event["kind"] == "floor-state"]
        self.assertTrue(any(entry["restricted"] and entry["requesting"]
                            for state in states for entry in state if entry["id"] == student))
        self.assertFalse(next(entry for entry in states[-1] if entry["id"] == student)["restricted"])

    def test_authenticated_websocket_sends_members_and_persists_chat(self):
        from config.asgi import application

        async def run():
            communicator = ApplicationCommunicator(
                application,
                {
                    "type": "websocket",
                    "path": f"/ws/xr/rooms/{self.room.code}/",
                    "query_string": b"",
                    "headers": [
                        (b"cookie", f"sessionid={self.session_key}".encode())
                    ],
                    "client": ("127.0.0.1", 54321),
                    "server": ("127.0.0.1", 8000),
                    "subprotocols": [],
                },
            )
            await communicator.send_input({"type": "websocket.connect"})
            accepted = await communicator.receive_output(timeout=2)
            self.assertEqual(accepted["type"], "websocket.accept")
            ready = await communicator.receive_output(timeout=2)
            self.assertIn(ready["type"], {"websocket.send", "websocket.accept"})
            if ready["type"] == "websocket.send":
                import json

                self.assertEqual(json.loads(ready["text"])["type"], "ready")
            await communicator.send_input(
                {
                    "type": "websocket.receive",
                    "text": '{"type":"chat","text":"请大家准备课堂分享。"}',
                }
            )
            import json

            chat_event = None
            for _ in range(3):
                candidate = await communicator.receive_output(timeout=2)
                if candidate["type"] != "websocket.send":
                    continue
                if json.loads(candidate["text"]).get("type") == "chat":
                    chat_event = candidate
                    break
            self.assertIsNotNone(chat_event)
            self.assertEqual(chat_event["type"], "websocket.send")
            self.assertEqual(json.loads(chat_event["text"])["type"], "chat")
            await communicator.send_input({"type": "websocket.disconnect"})
            await communicator.wait(timeout=2)

        async_to_sync(run)()
        self.assertEqual(
            SceneRoomMessage.objects.get(room=self.room).content,
            "请大家准备课堂分享。",
        )

    def test_websocket_without_session_is_rejected(self):
        from config.asgi import application

        async def run():
            communicator = ApplicationCommunicator(
                application,
                {
                    "type": "websocket",
                    "path": f"/ws/xr/rooms/{self.room.code}/",
                    "query_string": b"",
                    "headers": [],
                    "client": ("127.0.0.1", 54322),
                    "server": ("127.0.0.1", 8000),
                    "subprotocols": [],
                },
            )
            await communicator.send_input({"type": "websocket.connect"})
            rejected = await communicator.receive_output(timeout=2)
            self.assertEqual(rejected["type"], "websocket.close")
            self.assertEqual(rejected["code"], 4403)

        async_to_sync(run)()
        self.assertFalse(
            SceneRoomMessage.objects.filter(room=self.room).exists()
        )
