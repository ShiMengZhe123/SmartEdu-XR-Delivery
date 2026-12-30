import io
import uuid
import wave
from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from .models import RoomDiscussion, SceneProject, SceneRoomVoice
from .services import create_scene_room, join_scene_room
from .tests import XRSceneTestBase


class RoomDiscussionTests(XRSceneTestBase):
    def setUp(self):
        super().setUp()
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=["status"])
        self.room = create_scene_room(scene=self.scene, host=self.teacher)
        self.host = join_scene_room(room=self.room, user=self.teacher)
        self.member = join_scene_room(room=self.room, user=self.student)
        self.url = reverse("xr:room_discussion", args=[self.room.code])
        self.client.force_login(self.teacher)
        self.student_client = Client()
        self.student_client.force_login(self.student)
        self.voice = SceneRoomVoice.objects.create(room=self.room, state={"participants": {
            str(item.pk): {"expires": timezone.now().timestamp() + 60, "muted": False, "restricted": False}
            for item in (self.host, self.member)
        }})
        self.discussion = self.client.post(self.url, {"action":"start", "title":"研讨测试"}).json()["discussion"]

    def chunk(self, client, nonce, payload=None):
        data = io.BytesIO()
        with wave.open(data, "wb") as recording:
            recording.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            recording.writeframes(bytes(16000))
        return client.post(self.url, {"action":"chunk", "discussion":self.discussion,
                                      "nonce":str(nonce), "age_ms":"500",
                                      "audio":SimpleUploadedFile("live.wav", payload or data.getvalue(), content_type="audio/wav")})

    def test_voice_consent_floor_and_authoritative_identity(self):
        key = uuid.uuid4()
        self.assertEqual(self.chunk(self.student_client, key).status_code, 403)
        self.student_client.post(self.url, {"action":"consent", "enabled":"1"})
        self.assertEqual(self.chunk(self.student_client, key, b"untrusted").status_code, 400)
        self.voice.state["participants"][str(self.member.pk)]["muted"] = True
        self.voice.save(update_fields=["state"])
        self.assertEqual(self.chunk(self.student_client, key).status_code, 403)
        self.voice.state["participants"][str(self.member.pk)]["muted"] = False
        self.voice.save(update_fields=["state"])
        with patch("apps.xr.discussion.recognize", return_value="两份材料需要对照。") as actual:
            self.assertEqual(self.chunk(self.student_client, key).status_code, 200)
            self.assertEqual(self.chunk(self.student_client, key).status_code, 200)
            actual.assert_called_once()
        line, = self.client.get(self.url).json()["timeline"]
        self.assertEqual((line["speaker"], line["speaker_id"], line["duration"]),
                         (self.member.display_name, self.student.pk, 500))
        self.student_client.post(self.url, {"action":"consent", "enabled":"0"})
        self.assertEqual(self.chunk(self.student_client, uuid.uuid4()).status_code, 403)
        self.scene.classes.clear()
        self.assertEqual(self.student_client.get(self.url).status_code, 403)

    def test_only_host_can_generate_archive_and_export(self):
        self.assertEqual(self.student_client.post(self.url, {"action":"finish"}).status_code, 403)
        self.assertEqual(self.client.post(self.url, {"action":"start"}).status_code, 409)
        self.student_client.post(self.url, {"action":"consent", "enabled":"1"})
        with patch("apps.xr.discussion.recognize", return_value="两份材料需要对照。"):
            self.chunk(self.student_client, uuid.uuid4())
        self.client.post(self.url, {"action":"finish"})
        self.assertEqual(self.client.post(self.url, {"action":"compose"}).status_code, 409)
        RoomDiscussion.objects.filter(pk=self.discussion).update(ended_at=timezone.now() - timedelta(seconds=13))
        with patch("apps.xr.discussion._local_minutes", return_value="按成员整理的草稿") as generate:
            generated = self.client.post(self.url, {"action":"compose"}).json()
            self.assertEqual(generated["draft"], "按成员整理的草稿")
            self.assertEqual(generate.call_args.args[0][0]["speaker_id"], self.student.pk)
        self.assertEqual(self.client.post(self.url, {"action":"archive", "draft":"校对稿", "revision":"0"}).status_code, 409)
        result = self.client.post(self.url, {"action":"archive", "draft":"校对稿", "revision":generated["revision"]})
        self.assertEqual(result.json()["status"], "archived")
        scope = {"action":"download", "discussion":self.discussion}
        self.assertContains(self.client.get(self.url, scope), "校对稿")
        self.assertContains(self.client.get(self.url, scope), "两份材料需要对照。")
        self.assertEqual(self.student_client.get(self.url, scope).status_code, 403)
